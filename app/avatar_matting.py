"""Local neural matting, guided edge refinement & artistic avatar packaging engine.

Designed for 100% offline-first usage on Windows (CPUExecutionProvider ONNX Runtime
+ OpenCV Guided Filter + Foreground Color Decontamination + Die-Cut Packaging).
"""

from __future__ import annotations

import math
import os
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .models import get_bundled_models_dir, get_models_dir

AvatarPackagingStyle = Literal["sticker", "acrylic", "cutout", "crystal_orb", "polaroid"]
MattingEngineKind = Literal["silueta", "u2netp", "grabcut", "none"]

AVATAR_CANVAS_SIZE = 560

_DEFAULT_PALETTE = ["#38BDF8", "#F472B6", "#FACC15"]


@dataclass(frozen=True)
class ModelSpec:
    key: str
    filename: str
    label: str
    size_mb: float
    input_size: int
    mean: tuple[float, float, float]
    std: tuple[float, float, float]
    min_bytes: int
    mirrors: tuple[str, ...]


MODEL_SPECS: dict[str, ModelSpec] = {
    "silueta": ModelSpec(
        key="silueta",
        filename="silueta.onnx",
        label="高清 Silueta (43MB)",
        size_mb=43.0,
        input_size=320,
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
        min_bytes=10_000_000,
        mirrors=(
            "https://hf-mirror.com/martintomov/comfy/resolve/main/rembg/silueta.onnx",
            "https://github.com/danielgatis/rembg/releases/download/v0.0.0/silueta.onnx",
            "https://huggingface.co/martintomov/comfy/resolve/main/rembg/silueta.onnx",
        ),
    ),
    "u2netp": ModelSpec(
        key="u2netp",
        filename="u2netp.onnx",
        label="轻量 U2NetP (4.7MB)",
        size_mb=4.7,
        input_size=320,
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
        min_bytes=2_000_000,
        mirrors=(
            "https://hf-mirror.com/edgetools/u2netp/resolve/main/u2netp.onnx",
            "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
            "https://huggingface.co/edgetools/u2netp/resolve/main/u2netp.onnx",
        ),
    ),
}


@dataclass
class PackagedAvatarResult:
    image: Image.Image
    palette: list[str]
    raw_alpha: np.ndarray


# ---------------------------------------------------------------------------
# Safe Image Loading (Unicode path safe + EXIF orientation safe)
# ---------------------------------------------------------------------------
def load_image_rgba(path: str | Path, max_side: int = 1280) -> tuple[Image.Image, bool]:
    """Load an image via PIL safely on Windows (handles Chinese paths & EXIF rotation).

    Returns (rgba_pil_image, is_animated).
    """
    p = Path(path)
    with Image.open(p) as raw:
        is_animated = bool(getattr(raw, "is_animated", False)) and int(
            getattr(raw, "n_frames", 1)
        ) > 1
        frame = raw.copy()
    if not is_animated:
        frame = ImageOps.exif_transpose(frame)
    rgba = frame.convert("RGBA")
    w, h = rgba.size
    longest = max(w, h)
    if longest > max_side:
        scale = max_side / float(longest)
        nw = max(1, int(round(w * scale)))
        nh = max(1, int(round(h * scale)))
        rgba = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
    return rgba, is_animated


def has_meaningful_alpha(img: Image.Image) -> bool:
    """Return True if the image already has a clean transparent cutout background."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    alpha = np.asarray(img.getchannel("A"), dtype=np.uint8)
    total = max(1, alpha.size)
    trans_ratio = float(np.count_nonzero(alpha < 20)) / total
    opaque_ratio = float(np.count_nonzero(alpha > 200)) / total
    return trans_ratio >= 0.05 and opaque_ratio >= 0.03


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    s = (hex_str or "#FFFFFF").strip().lstrip("#")
    if len(s) >= 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return (255, 255, 255)


# ---------------------------------------------------------------------------
# Local ONNX Model Manager (Multi-mirror atomic download + lazy CPU session)
# ---------------------------------------------------------------------------
class MattingModelManager:
    """Manages local ONNX matting models in data/models/ with CPUExecutionProvider."""

    _INSTANCE: MattingModelManager | None = None
    _LOCK = threading.Lock()

    def __init__(self) -> None:
        self._sessions: dict[str, object] = {}
        self._sess_lock = threading.Lock()

    @classmethod
    def instance(cls) -> MattingModelManager:
        if cls._INSTANCE is None:
            with cls._LOCK:
                if cls._INSTANCE is None:
                    cls._INSTANCE = cls()
        return cls._INSTANCE

    def model_path(self, engine: str) -> Path:
        spec = MODEL_SPECS.get(engine, MODEL_SPECS["silueta"])
        bundled = get_bundled_models_dir() / spec.filename
        if bundled.exists() and bundled.stat().st_size >= spec.min_bytes:
            return bundled
        user_path = get_models_dir() / spec.filename
        if user_path.exists() and user_path.stat().st_size >= spec.min_bytes:
            return user_path
        dev_path = Path(__file__).resolve().parent.parent / "data" / "models" / spec.filename
        if dev_path.exists() and dev_path.stat().st_size >= spec.min_bytes:
            return dev_path
        return user_path

    def is_model_ready(self, engine: str) -> bool:
        if engine not in MODEL_SPECS:
            return True
        spec = MODEL_SPECS[engine]
        p = self.model_path(engine)
        return p.exists() and p.stat().st_size >= spec.min_bytes

    def ensure_model(
        self,
        engine: str,
        progress_cb: Callable[[float, str], None] | None = None,
        cancel_flag: Callable[[], bool] | None = None,
    ) -> Path:
        """Ensure ONNX model exists locally; download cleanly from mirrors if missing."""
        if engine not in MODEL_SPECS:
            raise ValueError(f"Unknown neural matting engine: {engine}")
        spec = MODEL_SPECS[engine]
        target = self.model_path(engine)
        if target.exists() and target.stat().st_size >= spec.min_bytes:
            if progress_cb:
                progress_cb(1.0, f"已就绪：{spec.label}")
            return target

        target.parent.mkdir(parents=True, exist_ok=True)
        part_path = target.with_suffix(".onnx.part")
        last_err: Exception | None = None

        for idx, url in enumerate(spec.mirrors):
            if cancel_flag and cancel_flag():
                raise InterruptedError("已取消下载")
            if progress_cb:
                progress_cb(
                    0.0,
                    f"正在下载 {spec.label}（线路 {idx + 1}/{len(spec.mirrors)}）...",
                )
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "PetClockAvatarStudio/1.0 (Windows)",
                        "Accept": "*/*",
                    },
                )
                with urllib.request.urlopen(req, timeout=18) as resp:
                    total_hdr = resp.headers.get("Content-Length")
                    total_bytes = int(total_hdr) if (total_hdr and total_hdr.isdigit()) else int(
                        spec.size_mb * 1024 * 1024
                    )
                    downloaded = 0
                    with open(part_path, "wb") as f:
                        while True:
                            if cancel_flag and cancel_flag():
                                raise InterruptedError("已取消下载")
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress_cb and total_bytes > 0:
                                frac = min(0.99, downloaded / float(total_bytes))
                                mb_done = downloaded / (1024.0 * 1024.0)
                                mb_tot = total_bytes / (1024.0 * 1024.0)
                                progress_cb(
                                    frac,
                                    f"下载 {spec.label}：{mb_done:.1f} / {mb_tot:.1f} MB",
                                )

                if part_path.exists() and part_path.stat().st_size >= spec.min_bytes:
                    os.replace(part_path, target)
                    if progress_cb:
                        progress_cb(1.0, f"模型已缓存：{spec.label}")
                    return target
                raise OSError("下载文件大小异常，尝试下一个镜像")
            except InterruptedError:
                if part_path.exists():
                    try:
                        part_path.unlink()
                    except OSError:
                        pass
                raise
            except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
                last_err = exc
                if part_path.exists():
                    try:
                        part_path.unlink()
                    except OSError:
                        pass
                continue

        raise RuntimeError(f"模型下载失败（已尝试全部镜像）：{last_err}")

    def get_session(
        self,
        engine: str,
        progress_cb: Callable[[float, str], None] | None = None,
        cancel_flag: Callable[[], bool] | None = None,
    ):
        with self._sess_lock:
            if engine in self._sessions:
                return self._sessions[engine]

        model_file = self.ensure_model(engine, progress_cb=progress_cb, cancel_flag=cancel_flag)
        import onnxruntime as ort

        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = max(1, min(6, (os.cpu_count() or 4) // 2))
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        session = ort.InferenceSession(
            str(model_file),
            sess_options=sess_opts,
            providers=["CPUExecutionProvider"],
        )
        with self._sess_lock:
            self._sessions[engine] = session
        return session


# ---------------------------------------------------------------------------
# Neural Matting, Offline GrabCut Fallback, Guided Filter & Decontamination
# ---------------------------------------------------------------------------
def predict_neural_alpha(
    rgb_u8: np.ndarray,
    engine: str = "silueta",
    progress_cb: Callable[[float, str], None] | None = None,
    cancel_flag: Callable[[], bool] | None = None,
) -> np.ndarray:
    """Predict soft foreground alpha [H, W] float32 in [0, 1] using local ONNX model."""
    spec = MODEL_SPECS.get(engine, MODEL_SPECS["silueta"])
    session = MattingModelManager.instance().get_session(
        spec.key, progress_cb=progress_cb, cancel_flag=cancel_flag
    )
    if progress_cb:
        progress_cb(0.95, "正在进行智能主体抠图...")

    h, w = rgb_u8.shape[:2]
    sz = spec.input_size
    pil_small = Image.fromarray(rgb_u8, mode="RGB").resize((sz, sz), Image.Resampling.LANCZOS)
    arr = np.asarray(pil_small, dtype=np.float32)
    peak = float(arr.max())
    arr = arr / max(1.0, peak)

    mean = np.array(spec.mean, dtype=np.float32).reshape(1, 1, 3)
    std = np.array(spec.std, dtype=np.float32).reshape(1, 1, 3)
    arr = (arr - mean) / std
    inp = np.transpose(arr, (2, 0, 1))[None, :, :, :].astype(np.float32, copy=False)

    inp_name = session.get_inputs()[0].name
    ort_outs = session.run(None, {inp_name: inp})
    pred = np.asarray(ort_outs[0], dtype=np.float32)
    while pred.ndim > 2:
        pred = pred[0]

    ma = float(pred.max())
    mi = float(pred.min())
    if ma - mi > 1e-6:
        pred = (pred - mi) / (ma - mi)
    else:
        pred = np.zeros_like(pred, dtype=np.float32)

    alpha = cv2.resize(pred, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(alpha, 0.0, 1.0).astype(np.float32, copy=False)


def predict_grabcut_alpha(rgb_u8: np.ndarray) -> np.ndarray:
    """Instant 0 MB offline foreground segmentation (solid-bg floodfill + GrabCut)."""
    h, w = rgb_u8.shape[:2]
    work_max = 460
    scale = min(1.0, work_max / float(max(h, w)))
    nw = max(32, int(round(w * scale)))
    nh = max(32, int(round(h * scale)))
    small_rgb = cv2.resize(rgb_u8, (nw, nh), interpolation=cv2.INTER_AREA)

    # Case A: Detect uniform / solid-color background (robust even when subject touches bottom edge!)
    border_px = np.concatenate(
        [
            small_rgb[:2, :, :].reshape(-1, 3),
            small_rgb[-2:, :, :].reshape(-1, 3),
            small_rgb[:, :2, :].reshape(-1, 3),
            small_rgb[:, -2:, :].reshape(-1, 3),
        ],
        axis=0,
    ).astype(np.float32)
    border_med = np.median(border_px, axis=0)
    border_inlier_ratio = float(
        np.mean(np.max(np.abs(border_px - border_med), axis=1) <= 24.0)
    )

    if border_inlier_ratio >= 0.62:
        # Exterior border-connected flood fill keeps interior white skin/hair intact!
        # Slightly thicken hairline contours on a copy so 1px lineart gaps don't leak
        gray = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2GRAY)
        edges = cv2.Canny(gray, 55, 145)
        edges_closed = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)
        ff_mask = np.zeros((nh + 2, nw + 2), dtype=np.uint8)
        ff_mask[1:-1, 1:-1] = np.where(edges_closed > 0, 128, 0).astype(np.uint8)
        work_bgr = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2BGR)
        tol = (18, 18, 18)
        flags = 4 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE

        def _seed_if_bg(sx: int, sy: int) -> None:
            if ff_mask[sy + 1, sx + 1] != 0:
                return
            diff = np.abs(small_rgb[sy, sx].astype(np.float32) - border_med)
            if float(diff.max()) <= 26.0:
                cv2.floodFill(work_bgr, ff_mask, (sx, sy), 0, tol, tol, flags)

        for x in range(0, nw, 2):
            _seed_if_bg(x, 0)
            _seed_if_bg(x, nh - 1)
        for y in range(0, nh, 2):
            _seed_if_bg(0, y)
            _seed_if_bg(nw - 1, y)

        bg_ext = ff_mask[1:-1, 1:-1] == 255
        fg_bin = (~bg_ext).astype(np.float32)
        if 0.03 < float(fg_bin.mean()) < 0.98:
            fg_bin = cv2.morphologyEx(
                fg_bin, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            )
            fg_bin = cv2.GaussianBlur(fg_bin, (3, 3), 0.7)
            alpha = cv2.resize(fg_bin, (w, h), interpolation=cv2.INTER_CUBIC)
            return np.clip(alpha, 0.0, 1.0).astype(np.float32, copy=False)

    # Case B: Complex real-world photo -> mask-initialized GrabCut with center prior
    small_bgr = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2BGR)
    mask = np.full((nh, nw), cv2.GC_PR_FGD, dtype=np.uint8)
    mx = max(2, int(round(nw * 0.05)))
    my = max(2, int(round(nh * 0.05)))
    mask[:my, :] = cv2.GC_BGD
    mask[-my:, :] = cv2.GC_BGD
    mask[:, :mx] = cv2.GC_BGD
    mask[:, -mx:] = cv2.GC_BGD

    # Mark a small central core as definite FG if visually distinct from border median
    cy, cx = nh // 2, nw // 2
    core_rx, core_ry = max(4, int(nw * 0.14)), max(4, int(nh * 0.14))
    core_patch = small_rgb[
        max(0, cy - core_ry) : min(nh, cy + core_ry),
        max(0, cx - core_rx) : min(nw, cx + core_rx),
    ]
    if core_patch.size > 0:
        core_dist = float(np.linalg.norm(np.median(core_patch.reshape(-1, 3), axis=0) - border_med))
        if core_dist > 18.0:
            cv2.ellipse(mask, (cx, cy), (core_rx, core_ry), 0, 0, 360, int(cv2.GC_FGD), -1)

    bgd_model = np.zeros((1, 65), dtype=np.float64)
    fgd_model = np.zeros((1, 65), dtype=np.float64)
    try:
        cv2.grabCut(
            small_bgr, mask, None, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_MASK
        )
    except cv2.error:
        return np.ones((h, w), dtype=np.float32)

    fg_bin = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1.0, 0.0).astype(
        np.float32
    )
    if float(fg_bin.mean()) < 0.02:
        fg_bin = np.ones((nh, nw), dtype=np.float32)
    fg_bin = cv2.GaussianBlur(fg_bin, (5, 5), 0.9)
    alpha = cv2.resize(fg_bin, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(alpha, 0.0, 1.0).astype(np.float32, copy=False)


def guided_filter_alpha(
    rgb_u8: np.ndarray,
    alpha_f32: np.ndarray,
    radius: int = 6,
    eps: float = 1e-4,
) -> np.ndarray:
    """Fast edge-aware Guided Filter (He et al.) snapping soft alpha onto full-res edges."""
    guide = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    p = np.clip(alpha_f32.astype(np.float32, copy=False), 0.0, 1.0)
    ksize = (2 * radius + 1, 2 * radius + 1)

    mean_i = cv2.boxFilter(guide, cv2.CV_32F, ksize)
    mean_p = cv2.boxFilter(p, cv2.CV_32F, ksize)
    mean_ip = cv2.boxFilter(guide * p, cv2.CV_32F, ksize)
    cov_ip = mean_ip - mean_i * mean_p

    mean_ii = cv2.boxFilter(guide * guide, cv2.CV_32F, ksize)
    var_i = mean_ii - mean_i * mean_i

    a = cov_ip / (var_i + eps)
    b = mean_p - a * mean_i

    mean_a = cv2.boxFilter(a, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)
    q = mean_a * guide + mean_b
    return np.clip(q, 0.0, 1.0).astype(np.float32, copy=False)


def refine_alpha_mask(
    rgb_u8: np.ndarray,
    raw_alpha: np.ndarray,
    user_trimap: np.ndarray | None = None,
    edge_softness: float = 0.35,
    apply_guided: bool = True,
) -> np.ndarray:
    """Refine predicted alpha with guided filtering, island cleanup, softness & user brush."""
    alpha = np.clip(raw_alpha.astype(np.float32, copy=False), 0.0, 1.0)
    if apply_guided:
        r = max(3, int(round(min(rgb_u8.shape[:2]) * 0.009)))
        r = min(10, r)
        guided = guided_filter_alpha(rgb_u8, alpha, radius=r, eps=2e-4)
        # Preserve interior solid core and clean outer background, apply guided precision on transition band
        edge_band = np.clip(1.0 - np.abs(alpha * 2.0 - 1.0), 0.0, 1.0)
        edge_band = cv2.dilate(edge_band, np.ones((7, 7), np.uint8))
        alpha = alpha * (1.0 - 0.78 * edge_band) + guided * (0.78 * edge_band)

    # Edge softness / crispness curve
    soft = max(0.0, min(1.0, float(edge_softness)))
    lo = 0.08 + (1.0 - soft) * 0.14
    hi = 0.92 - (1.0 - soft) * 0.14
    if hi > lo + 0.05:
        alpha = np.clip((alpha - lo) / (hi - lo), 0.0, 1.0)

    # Remove tiny disconnected floating speckles (< 0.5% of largest foreground component)
    fg_bin = (alpha > 0.38).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
    if num_labels > 2:
        areas = stats[1:, cv2.CC_STAT_AREA]
        max_area = int(areas.max()) if areas.size > 0 else 0
        min_keep = max(24, int(max_area * 0.005))
        keep_mask = np.zeros_like(fg_bin)
        for lbl in range(1, num_labels):
            if stats[lbl, cv2.CC_STAT_AREA] >= min_keep:
                keep_mask[labels == lbl] = 1
        if keep_mask.any():
            dilated = cv2.dilate(keep_mask, np.ones((9, 9), np.uint8)).astype(np.float32)
            dilated = cv2.GaussianBlur(dilated, (7, 7), 1.4)
            alpha = alpha * np.clip(dilated * 1.35, 0.0, 1.0)

    if soft > 0.08:
        sigma = 0.35 + soft * 1.15
        alpha = cv2.GaussianBlur(alpha, (0, 0), sigmaX=sigma, sigmaY=sigma)

    # Apply interactive user touch-up brush mask (0=neutral, 1=keep, 2=erase)
    if user_trimap is not None and user_trimap.shape == alpha.shape:
        keep_strokes = (user_trimap == 1).astype(np.float32)
        erase_strokes = (user_trimap == 2).astype(np.float32)
        if keep_strokes.any():
            ks = cv2.GaussianBlur(keep_strokes, (0, 0), 1.3)
            alpha = np.maximum(alpha, np.clip(ks * 1.4, 0.0, 1.0))
        if erase_strokes.any():
            es = cv2.GaussianBlur(erase_strokes, (0, 0), 1.3)
            alpha = np.minimum(alpha, 1.0 - np.clip(es * 1.4, 0.0, 1.0))

    return np.clip(alpha, 0.0, 1.0).astype(np.float32, copy=False)


def decontaminate_foreground(
    rgb_u8: np.ndarray,
    alpha_f32: np.ndarray,
    strength: float = 0.85,
) -> np.ndarray:
    """Strip background color bleed from semi-transparent edge pixels via normalized convolution."""
    k = max(0.0, min(1.0, float(strength)))
    if k <= 0.01:
        return rgb_u8.copy()

    rgb_f = rgb_u8.astype(np.float32)
    core_w = np.clip((alpha_f32 - 0.72) / 0.24, 0.0, 1.0)
    if float(core_w.max()) < 0.1:
        return rgb_u8.copy()

    # Multi-scale outward foreground color bleed
    num = np.zeros_like(rgb_f)
    den = np.zeros_like(core_w)
    for sigma in (3.0, 7.5):
        w_b = cv2.GaussianBlur(core_w, (0, 0), sigmaX=sigma, sigmaY=sigma)
        for ch in range(3):
            num[:, :, ch] += cv2.GaussianBlur(
                rgb_f[:, :, ch] * core_w, (0, 0), sigmaX=sigma, sigmaY=sigma
            )
        den += w_b

    valid = den > 1e-4
    est = rgb_f.copy()
    for ch in range(3):
        est[:, :, ch] = np.where(valid, num[:, :, ch] / np.maximum(1e-4, den), rgb_f[:, :, ch])

    # Blend decontaminated RGB onto boundary fringe (0.01 < alpha < 0.96)
    fringe = np.clip((0.96 - alpha_f32) / 0.45, 0.0, 1.0) * (alpha_f32 > 0.008).astype(np.float32)
    blend = (fringe * k)[:, :, None]
    out = rgb_f * (1.0 - blend) + est * blend
    return np.clip(out, 0.0, 255.0).astype(np.uint8)


# ---------------------------------------------------------------------------
# Color Harmony Palette Extractor (for photo-matched particles & mood aura)
# ---------------------------------------------------------------------------
def extract_accent_palette(rgba: Image.Image) -> list[str]:
    """Extract 3 harmonious vibrant/pastel accent hex colors from opaque subject pixels."""
    arr = np.asarray(rgba.convert("RGBA"), dtype=np.uint8)
    mask = arr[:, :, 3] > 160
    if int(np.count_nonzero(mask)) < 32:
        return list(_DEFAULT_PALETTE)

    rgb = arr[mask][:, :3]
    # Subsample for speed
    if len(rgb) > 12000:
        step = max(1, len(rgb) // 12000)
        rgb = rgb[::step]

    hsv = cv2.cvtColor(rgb.reshape(-1, 1, 3), cv2.COLOR_RGB2HSV).reshape(-1, 3)
    h_vals = hsv[:, 0].astype(np.float32)  # 0..179
    s_vals = hsv[:, 1].astype(np.float32) / 255.0
    v_vals = hsv[:, 2].astype(np.float32) / 255.0

    # Weight saturated, mid-to-bright pixels so skin/pastel/accent colors shine
    weights = (s_vals ** 1.35) * np.clip(v_vals * 1.2, 0.15, 1.0) * (1.0 - np.abs(v_vals - 0.68) * 0.45)
    valid = (s_vals > 0.16) & (v_vals > 0.22)
    if int(np.count_nonzero(valid)) < 20:
        return list(_DEFAULT_PALETTE)

    hist, edges = np.histogram(h_vals[valid], bins=18, range=(0.0, 180.0), weights=weights[valid])
    picked_bins: list[int] = []
    for idx in np.argsort(hist)[::-1]:
        if hist[idx] <= 0:
            break
        if all(min(abs(idx - b), 18 - abs(idx - b)) >= 2 for b in picked_bins):
            picked_bins.append(int(idx))
        if len(picked_bins) == 3:
            break

    colors: list[str] = []
    for b in picked_bins:
        lo_h = edges[b]
        hi_h = edges[b + 1]
        in_bin = valid & (h_vals >= lo_h) & (h_vals < hi_h)
        if np.any(in_bin):
            med_h = float(np.median(h_vals[in_bin]))
            med_s = float(np.clip(np.median(s_vals[in_bin]) * 1.08, 0.36, 0.78))
            med_v = float(np.clip(np.median(v_vals[in_bin]) * 1.05, 0.68, 0.96))
            c_hsv = np.array([[[int(round(med_h)), int(round(med_s * 255)), int(round(med_v * 255))]]], dtype=np.uint8)
            c_rgb = cv2.cvtColor(c_hsv, cv2.COLOR_HSV2RGB)[0, 0]
            colors.append(f"#{int(c_rgb[0]):02X}{int(c_rgb[1]):02X}{int(c_rgb[2]):02X}")

    while len(colors) < 3:
        colors.append(_DEFAULT_PALETTE[len(colors)])
    return colors[:3]


# ---------------------------------------------------------------------------
# High-Craft Packaging Styles (Cutout / Die-Cut Sticker / Acrylic Standee / Orb / Polaroid)
# ---------------------------------------------------------------------------
def _crop_and_place_bottom_aligned(
    rgba_np: np.ndarray,
    canvas_size: int = AVATAR_CANVAS_SIZE,
    inner_w_ratio: float = 0.78,
    inner_h_ratio: float = 0.80,
    bottom_margin_ratio: float = 0.065,
) -> np.ndarray:
    """Tight-crop around non-transparent subject and place bottom-aligned on transparent canvas."""
    alpha = rgba_np[:, :, 3]
    ys, xs = np.nonzero(alpha > 10)
    if ys.size == 0 or xs.size == 0:
        return np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = rgba_np[y0:y1, x0:x1]
    ch, cw = crop.shape[:2]

    max_w = canvas_size * inner_w_ratio
    max_h = canvas_size * inner_h_ratio
    sc = min(max_w / max(1.0, float(cw)), max_h / max(1.0, float(ch)))
    nw = max(1, int(round(cw * sc)))
    nh = max(1, int(round(ch * sc)))

    resized = np.asarray(
        Image.fromarray(crop, mode="RGBA").resize((nw, nh), Image.Resampling.LANCZOS),
        dtype=np.uint8,
    )
    canvas = np.zeros((canvas_size, canvas_size, 4), dtype=np.uint8)
    dx = (canvas_size - nw) // 2
    dy = int(round(canvas_size * (1.0 - bottom_margin_ratio))) - nh
    dy = max(int(round(canvas_size * 0.05)), min(canvas_size - nh - 6, dy))
    canvas[dy : dy + nh, dx : dx + nw] = resized
    return canvas


def _alpha_over(dst_f: np.ndarray, src_f: np.ndarray) -> np.ndarray:
    """Porter-Duff source-over composite in straight RGBA float32 [0..1]."""
    sa = src_f[:, :, 3:4]
    da = dst_f[:, :, 3:4]
    out_a = sa + da * (1.0 - sa)
    safe_a = np.maximum(1e-6, out_a)
    out_rgb = (src_f[:, :, :3] * sa + dst_f[:, :, :3] * da * (1.0 - sa)) / safe_a
    out = np.concatenate([out_rgb, out_a], axis=2)
    return np.clip(out, 0.0, 1.0)


def _compose_sticker(
    subject_canvas: np.ndarray,
    border_px: int,
    border_color: str,
) -> Image.Image:
    """Silky Euclidean-distance die-cut vinyl sticker with crisp anti-aliased border & micro-shadow."""
    h, w = subject_canvas.shape[:2]
    subj_f = subject_canvas.astype(np.float32) / 255.0
    if border_px <= 0:
        return Image.fromarray(subject_canvas, mode="RGBA")

    # Smooth binary silhouette for exact Euclidean distance field
    sil = (subject_canvas[:, :, 3] > 90).astype(np.uint8)
    # Close tiny 3px pinholes inside silhouette so sticker border wraps cleanly
    sil_closed = cv2.morphologyEx(sil, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    outside = (1 - sil_closed).astype(np.uint8)
    dist = cv2.distanceTransform(outside, cv2.DIST_L2, 5)

    bw = float(max(2, min(22, border_px)))
    # Anti-aliased smoothstep outer edge over 1.7px
    border_a = np.clip((bw + 0.85 - dist) / 1.7, 0.0, 1.0)
    border_a = border_a * border_a * (3.0 - 2.0 * border_a)

    # Subtle outer drop shadow for tactile peel-off depth
    shadow_a = cv2.GaussianBlur(border_a, (0, 0), sigmaX=4.5, sigmaY=4.5)
    shadow_shift = np.zeros_like(shadow_a)
    sh_dy = 5
    shadow_shift[sh_dy:, :] = shadow_a[:-sh_dy, :]
    shadow_layer = np.zeros((h, w, 4), dtype=np.float32)
    shadow_layer[:, :, 0:3] = (15 / 255.0, 23 / 255.0, 42 / 255.0)
    shadow_layer[:, :, 3] = shadow_shift * 0.22

    # Subtle crisp outer hairline rim (1.2px) so white sticker pops even on white wallpapers!
    rim_band = np.clip(1.0 - np.abs(dist - (bw - 0.4)) / 1.35, 0.0, 1.0) * border_a
    br, bg, bb = _hex_to_rgb(border_color)
    border_layer = np.zeros((h, w, 4), dtype=np.float32)
    border_layer[:, :, 0] = br / 255.0
    border_layer[:, :, 1] = bg / 255.0
    border_layer[:, :, 2] = bb / 255.0
    # Mix delicate slate-gray contour on very outer rim
    rim_k = (rim_band * 0.14)[:, :, None]
    border_layer[:, :, :3] = border_layer[:, :, :3] * (1.0 - rim_k) + np.array([0.12, 0.18, 0.28], dtype=np.float32) * rim_k
    border_layer[:, :, 3] = border_a

    comp = _alpha_over(shadow_layer, border_layer)
    comp = _alpha_over(comp, subj_f)
    return Image.fromarray(np.clip(comp * 255.0, 0, 255).astype(np.uint8), mode="RGBA")


def _compose_acrylic(
    subject_canvas: np.ndarray,
    border_px: int,
    border_color: str,
) -> Image.Image:
    """Collectible crystal-clear acrylic standee with double bevel highlight & translucent base."""
    h, w = subject_canvas.shape[:2]
    subj_f = subject_canvas.astype(np.float32) / 255.0

    sil = (subject_canvas[:, :, 3] > 85).astype(np.uint8)
    sil_closed = cv2.morphologyEx(sil, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    dist = cv2.distanceTransform((1 - sil_closed).astype(np.uint8), cv2.DIST_L2, 5)

    bw = float(max(9, min(24, border_px + 4)))
    slab_a = np.clip((bw + 0.9 - dist) / 1.8, 0.0, 1.0)
    slab_a = slab_a * slab_a * (3.0 - 2.0 * slab_a)

    # 1. Translucent acrylic standee base oval anchored under subject feet
    ys, xs = np.nonzero(sil_closed > 0)
    base_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if ys.size > 0 and xs.size > 0:
        cx = int(round((xs.min() + xs.max()) * 0.5))
        foot_y = int(ys.max())
        base_rx = max(68, min(int(w * 0.34), int((xs.max() - xs.min()) * 0.42 + 26)))
        base_ry = max(16, int(round(base_rx * 0.22)))
        base_cy = min(h - base_ry - 8, foot_y + 4)

        draw = ImageDraw.Draw(base_img)
        # Base bottom thickness extrusion (4px crystal slab thickness)
        draw.ellipse(
            [cx - base_rx, base_cy - base_ry + 5, cx + base_rx, base_cy + base_ry + 5],
            fill=(185, 224, 245, 118),
            outline=(120, 175, 210, 130),
            width=2,
        )
        # Base top glossy acrylic plane
        draw.ellipse(
            [cx - base_rx, base_cy - base_ry, cx + base_rx, base_cy + base_ry],
            fill=(242, 250, 255, 142),
            outline=(255, 255, 255, 225),
            width=2,
        )
        # Inner socket slot highlight
        slot_rx = max(24, int(base_rx * 0.46))
        slot_ry = max(4, int(base_ry * 0.26))
        draw.ellipse(
            [cx - slot_rx, base_cy - slot_ry, cx + slot_rx, base_cy + slot_ry],
            fill=(170, 215, 240, 105),
            outline=(255, 255, 255, 170),
            width=1,
        )
        base_img = base_img.filter(ImageFilter.GaussianBlur(radius=0.35))

    base_f = np.asarray(base_img, dtype=np.float32) / 255.0

    # 2. Translucent crystal acrylic halo around silhouette with bevel specular rim
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    diag = (xx / float(w) * 0.65 + yy / float(h) * 0.35)
    br, bg, bb = _hex_to_rgb(border_color)
    # Mix chosen tint with icy crystal acrylic white-cyan
    tint = np.array([br / 255.0, bg / 255.0, bb / 255.0], dtype=np.float32)
    crystal_rgb = tint * 0.38 + np.array([0.90, 0.97, 1.0], dtype=np.float32) * 0.62

    outer_rim = np.clip(1.0 - np.abs(dist - (bw - 1.2)) / 2.2, 0.0, 1.0) * slab_a
    inner_bevel = np.clip(1.0 - np.abs(dist - (bw - 4.0)) / 2.0, 0.0, 1.0) * slab_a
    outer_shadow_rim = np.clip(1.0 - np.abs(dist - (bw - 0.1)) / 1.1, 0.0, 1.0) * slab_a

    slab_layer = np.zeros((h, w, 4), dtype=np.float32)
    slab_layer[:, :, 0] = crystal_rgb[0] * (0.94 + 0.06 * (1.0 - diag))
    slab_layer[:, :, 1] = crystal_rgb[1] * (0.95 + 0.05 * (1.0 - diag))
    slab_layer[:, :, 2] = crystal_rgb[2]
    slab_layer[:, :, 3] = slab_a * 0.38

    # Bright crystalline outer bevel + inner refractive line
    slab_layer[:, :, :3] = np.clip(
        slab_layer[:, :, :3] + outer_rim[:, :, None] * 0.45 + inner_bevel[:, :, None] * 0.20,
        0.0,
        1.0,
    )
    slab_layer[:, :, 3] = np.clip(
        slab_layer[:, :, 3] + outer_rim * 0.46 + inner_bevel * 0.22,
        0.0,
        0.92,
    )
    # Crisp glass edge hairline so it's readable on bright backgrounds
    slab_layer[:, :, :3] = slab_layer[:, :, :3] * (1.0 - 0.22 * outer_shadow_rim[:, :, None]) + (
        np.array([0.45, 0.68, 0.84], dtype=np.float32) * (0.22 * outer_shadow_rim[:, :, None])
    )

    # 3. Delicate drop shadow behind slab
    sh_a = cv2.GaussianBlur(slab_a, (0, 0), sigmaX=5.0, sigmaY=5.0)
    sh_shift = np.zeros_like(sh_a)
    sh_shift[5:, :] = sh_a[:-5, :]
    sh_layer = np.zeros((h, w, 4), dtype=np.float32)
    sh_layer[:, :, :3] = (15 / 255.0, 28 / 255.0, 48 / 255.0)
    sh_layer[:, :, 3] = sh_shift * 0.20

    comp = _alpha_over(sh_layer, base_f)
    comp = _alpha_over(comp, slab_layer)
    comp = _alpha_over(comp, subj_f)

    # 4. Ultra-subtle diagonal specular glass glint across the whole acrylic piece
    glint_band = np.exp(-(((xx / w * 0.8 + yy / h * 0.55) - 0.52) ** 2) / 0.012)
    glint_layer = np.zeros((h, w, 4), dtype=np.float32)
    glint_layer[:, :, :3] = 1.0
    glint_layer[:, :, 3] = glint_band * slab_a * 0.09
    comp = _alpha_over(comp, glint_layer)

    return Image.fromarray(np.clip(comp * 255.0, 0, 255).astype(np.uint8), mode="RGBA")


def _crop_framed_photo(
    src_rgba: Image.Image,
    out_w: int,
    out_h: int,
    crop_zoom: float = 1.0,
    crop_dx: float = 0.0,
    crop_dy: float = 0.0,
) -> Image.Image:
    """Cover-fit crop of source photo with smooth user zoom & pan."""
    sw, sh = src_rgba.size
    zoom = max(0.6, min(2.4, float(crop_zoom)))
    base_scale = max(out_w / max(1.0, float(sw)), out_h / max(1.0, float(sh)))
    scale = base_scale * zoom
    nw = max(1, int(round(sw * scale)))
    nh = max(1, int(round(sh * scale)))
    scaled = src_rgba.resize((nw, nh), Image.Resampling.LANCZOS)

    cx = nw * 0.5 - crop_dx * (out_w * 0.45)
    cy = nh * 0.5 - crop_dy * (out_h * 0.45)
    x0 = int(round(cx - out_w * 0.5))
    y0 = int(round(cy - out_h * 0.5))

    canvas = Image.new("RGBA", (out_w, out_h), (245, 247, 250, 255))
    canvas.paste(scaled, (-x0, -y0), scaled)
    return canvas


def _compose_crystal_orb(
    src_rgba: Image.Image,
    border_px: int,
    border_color: str,
    crop_zoom: float,
    crop_dx: float,
    crop_dy: float,
    canvas_size: int = AVATAR_CANVAS_SIZE,
) -> Image.Image:
    """Gleaming circular medallion / crystal badge — gorgeous on any raw portrait or scenery."""
    w = h = canvas_size
    cx = w // 2
    cy = int(round(h * 0.52))
    outer_r = int(round(w * 0.39))
    ring_w = max(8, min(22, border_px + 4))
    inner_r = outer_r - ring_w

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # Soft shadow disc
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse(
        [cx - outer_r, cy - outer_r + 10, cx + outer_r, cy + outer_r + 10],
        fill=(15, 23, 42, 68),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=11))
    out.alpha_composite(sh)

    # Outer pearlescent bezel ring
    br, bg, bb = _hex_to_rgb(border_color)
    bezel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bezel)
    bd.ellipse(
        [cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r],
        fill=(br, bg, bb, 255),
        outline=(203, 213, 225, 200),
        width=3,
    )
    out.alpha_composite(bezel)

    # Circular cropped photo
    photo_sz = inner_r * 2
    cropped = _crop_framed_photo(src_rgba, photo_sz, photo_sz, crop_zoom, crop_dx, crop_dy)
    mask = Image.new("L", (photo_sz, photo_sz), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([1, 1, photo_sz - 2, photo_sz - 2], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=0.7))
    photo_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    photo_layer.paste(cropped, (cx - inner_r, cy - inner_r), mask)
    out.alpha_composite(photo_layer)

    # Top-left curved glass dome specular sheen + inner rim
    gloss = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    gd.ellipse(
        [cx - int(inner_r * 0.72), cy - int(inner_r * 0.88), cx + int(inner_r * 0.42), cy - int(inner_r * 0.14)],
        fill=(255, 255, 255, 48),
    )
    gloss = gloss.filter(ImageFilter.GaussianBlur(radius=8))
    # Clip gloss inside inner circle
    g_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(g_mask).ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=255)
    gloss_clipped = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gloss_clipped.paste(gloss, (0, 0), g_mask)
    out.alpha_composite(gloss_clipped)

    rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(rim).ellipse(
        [cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
        outline=(255, 255, 255, 165),
        width=2,
    )
    out.alpha_composite(rim)
    return out


def _compose_polaroid(
    src_rgba: Image.Image,
    border_color: str,
    crop_zoom: float,
    crop_dx: float,
    crop_dy: float,
    canvas_size: int = AVATAR_CANVAS_SIZE,
) -> Image.Image:
    """Tactile rounded Polaroid desktop standee card with soft pastel top tape."""
    w = h = canvas_size
    card_w = int(round(w * 0.72))
    card_h = int(round(h * 0.80))
    cx = w // 2
    x0 = cx - card_w // 2
    y0 = int(round(h * 0.14))
    x1 = x0 + card_w
    y1 = y0 + card_h
    rad = 26

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # Ambient drop shadow
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [x0, y0 + 10, x1, y1 + 10], radius=rad, fill=(15, 23, 42, 64)
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=11))
    out.alpha_composite(sh)

    # Card paper body
    br, bg, bb = _hex_to_rgb(border_color)
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle(
        [x0, y0, x1, y1],
        radius=rad,
        fill=(br, bg, bb, 255),
        outline=(203, 213, 225, 195),
        width=2,
    )
    out.alpha_composite(card)

    # Inner photo window
    pad_side = 24
    pad_top = 24
    pad_bot = 74
    pw = card_w - pad_side * 2
    ph = card_h - pad_top - pad_bot
    px0 = x0 + pad_side
    py0 = y0 + pad_top
    cropped = _crop_framed_photo(src_rgba, pw, ph, crop_zoom, crop_dx, crop_dy)

    pmask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(pmask).rounded_rectangle([0, 0, pw - 1, ph - 1], radius=14, fill=255)
    p_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    p_layer.paste(cropped, (px0, py0), pmask)
    out.alpha_composite(p_layer)

    # Delicate inner frame hairline
    rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle(
        [px0, py0, px0 + pw, py0 + ph],
        radius=14,
        outline=(15, 23, 42, 26),
        width=2,
    )
    out.alpha_composite(rim)

    # Cute translucent pastel masking-tape tab at top center
    tape = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tw, th = 104, 28
    tx0, ty0 = cx - tw // 2, y0 - 11
    ImageDraw.Draw(tape).rounded_rectangle(
        [tx0, ty0, tx0 + tw, ty0 + th],
        radius=7,
        fill=(167, 243, 208, 175),
        outline=(255, 255, 255, 180),
        width=2,
    )
    tape = tape.rotate(-3.5, resample=Image.Resampling.BICUBIC, center=(cx, y0))
    out.alpha_composite(tape)
    return out


def compute_raw_alpha(
    src_rgba: Image.Image,
    engine: MattingEngineKind = "silueta",
    preserve_existing_alpha: bool = True,
    progress_cb: Callable[[float, str], None] | None = None,
    cancel_flag: Callable[[], bool] | None = None,
) -> tuple[np.ndarray, str]:
    """Compute base foreground alpha [H, W] float32. Returns (alpha, actual_engine_used)."""
    rgba_np = np.asarray(src_rgba.convert("RGBA"), dtype=np.uint8)
    rgb_u8 = rgba_np[:, :, :3]
    h, w = rgb_u8.shape[:2]

    if engine == "none":
        return rgba_np[:, :, 3].astype(np.float32) / 255.0, "none"

    if preserve_existing_alpha and has_meaningful_alpha(src_rgba):
        if progress_cb:
            progress_cb(1.0, "已识别透明底，直接保留原透明通道")
        return rgba_np[:, :, 3].astype(np.float32) / 255.0, "keep_alpha"

    if engine in ("silueta", "u2netp"):
        try:
            alpha = predict_neural_alpha(
                rgb_u8, engine=engine, progress_cb=progress_cb, cancel_flag=cancel_flag
            )
            return alpha, engine
        except InterruptedError:
            raise
        except Exception:
            # Graceful instant offline fallback to GrabCut!
            if progress_cb:
                progress_cb(0.85, "模型暂不可用，已自动切换本地离线 GrabCut 抠图...")
            return predict_grabcut_alpha(rgb_u8), "grabcut_fallback"

    if engine == "grabcut":
        if progress_cb:
            progress_cb(0.65, "正在运行离线 GrabCut 智能抠图...")
        return predict_grabcut_alpha(rgb_u8), "grabcut"

    return np.ones((h, w), dtype=np.float32), "none"


def compose_packaged_avatar(
    src_rgba: Image.Image,
    raw_alpha: np.ndarray | None = None,
    style: AvatarPackagingStyle = "sticker",
    border_px: int = 10,
    border_color: str = "#FFFFFF",
    edge_softness: float = 0.35,
    decontaminate: float = 0.85,
    user_trimap: np.ndarray | None = None,
    crop_zoom: float = 1.0,
    crop_dx: float = 0.0,
    crop_dy: float = 0.0,
    apply_guided: bool = True,
) -> PackagedAvatarResult:
    """Compose final crisp 560x560 RGBA packaged avatar & extract accent palette."""
    src_rgba = src_rgba.convert("RGBA")
    rgba_np = np.asarray(src_rgba, dtype=np.uint8)
    rgb_u8 = rgba_np[:, :, :3]
    h, w = rgb_u8.shape[:2]

    if raw_alpha is None or raw_alpha.shape != (h, w):
        raw_alpha = rgba_np[:, :, 3].astype(np.float32) / 255.0

    # Frame-based styles work directly on the full photo (or matted if alpha has cutout!)
    if style == "crystal_orb":
        img = _compose_crystal_orb(
            src_rgba,
            border_px=border_px,
            border_color=border_color,
            crop_zoom=crop_zoom,
            crop_dx=crop_dx,
            crop_dy=crop_dy,
        )
        return PackagedAvatarResult(
            image=img,
            palette=extract_accent_palette(img),
            raw_alpha=raw_alpha,
        )

    if style == "polaroid":
        img = _compose_polaroid(
            src_rgba,
            border_color=border_color,
            crop_zoom=crop_zoom,
            crop_dx=crop_dx,
            crop_dy=crop_dy,
        )
        return PackagedAvatarResult(
            image=img,
            palette=extract_accent_palette(img),
            raw_alpha=raw_alpha,
        )

    # Cutout-based styles: refine alpha + foreground color decontamination
    refined_a = refine_alpha_mask(
        rgb_u8,
        raw_alpha,
        user_trimap=user_trimap,
        edge_softness=edge_softness,
        apply_guided=apply_guided,
    )
    clean_rgb = decontaminate_foreground(rgb_u8, refined_a, strength=decontaminate)
    clean_rgba = np.dstack([clean_rgb, np.clip(refined_a * 255.0, 0, 255).astype(np.uint8)])

    if style == "cutout":
        placed = _crop_and_place_bottom_aligned(
            clean_rgba,
            canvas_size=AVATAR_CANVAS_SIZE,
            inner_w_ratio=0.84,
            inner_h_ratio=0.86,
            bottom_margin_ratio=0.055,
        )
        out_img = Image.fromarray(placed, mode="RGBA")
    elif style == "acrylic":
        placed = _crop_and_place_bottom_aligned(
            clean_rgba,
            canvas_size=AVATAR_CANVAS_SIZE,
            inner_w_ratio=0.74,
            inner_h_ratio=0.76,
            bottom_margin_ratio=0.10,
        )
        out_img = _compose_acrylic(placed, border_px=border_px, border_color=border_color)
    else:  # "sticker"
        placed = _crop_and_place_bottom_aligned(
            clean_rgba,
            canvas_size=AVATAR_CANVAS_SIZE,
            inner_w_ratio=0.77,
            inner_h_ratio=0.79,
            bottom_margin_ratio=0.075,
        )
        out_img = _compose_sticker(placed, border_px=border_px, border_color=border_color)

    palette = extract_accent_palette(Image.fromarray(clean_rgba, mode="RGBA"))
    return PackagedAvatarResult(image=out_img, palette=palette, raw_alpha=raw_alpha)
