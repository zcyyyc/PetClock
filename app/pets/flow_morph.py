"""Cached bidirectional DIS optical-flow morphing with cycle-consistency quality gate.

Computes smooth midpoint-ready RGBA32F UV flow fields between close plushie sprite
keyframes (e.g. walk strides, chewing, blinking, subtle sway) while rejecting large
pose cuts where optical flow would smear or tear the silhouette.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap

try:
    import cv2  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - optional dependency fallback
    cv2 = None  # type: ignore[assignment]

_WORK_SIZE = 192
_FLOW_SIZE = 128
_MAX_CACHE = 128
_MAD_EARLY_EXIT = 34.0
_MAD_SAFE_MAX = 33.0
_FB_MED_SAFE_MAX = 2.6
_FB_P90_SAFE_MAX = 6.0


@dataclass(frozen=True)
class FlowPairInfo:
    """Result of evaluating bidirectional optical flow between two sprite frames."""

    flow_map: np.ndarray | None
    mad: float
    fb_err_med: float
    fb_err_p90: float
    flow_safe: bool


_UNAVAILABLE = FlowPairInfo(None, 99.0, 99.0, 99.0, False)


def _pixmap_to_rgba_array(pix: QPixmap, size: int = _WORK_SIZE) -> np.ndarray | None:
    if pix is None or pix.isNull():
        return None
    img = pix.toImage().scaled(
        size,
        size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    if w <= 0 or h <= 0:
        return None
    ptr = img.constBits()
    ptr.setsize(img.sizeInBytes())
    bpl = img.bytesPerLine()
    raw = np.frombuffer(bytes(ptr), dtype=np.uint8).reshape(h, bpl)[:, : w * 4]
    return np.ascontiguousarray(raw.reshape(h, w, 4)).copy()


def _rgba_to_gray_on_white(rgba: np.ndarray) -> np.ndarray:
    a = rgba[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
    rgb = rgba[:, :, :3].astype(np.float32) * a + 255.0 * (1.0 - a)
    gray = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    return np.clip(gray, 0.0, 255.0).astype(np.uint8)


class FlowMorphCache:
    """Bounded LRU cache computing bidirectional DIS optical flow on plushie sprite pairs."""

    _cache: OrderedDict[tuple[str, str, int, str, int, bool], FlowPairInfo] = OrderedDict()
    _dis = None
    _grid_x: np.ndarray | None = None
    _grid_y: np.ndarray | None = None

    @classmethod
    def _ensure_dis(cls):
        if cv2 is None:
            return None
        if cls._dis is None:
            cls._dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
            ys, xs = np.mgrid[0:_WORK_SIZE, 0:_WORK_SIZE].astype(np.float32)
            cls._grid_x = xs
            cls._grid_y = ys
        return cls._dis

    @classmethod
    def make_flow_key(
        cls,
        style_key: str,
        prev_key: str,
        prev_ver: int,
        curr_key: str,
        curr_ver: int,
        flip_prev: bool,
    ) -> str:
        fp = 1 if flip_prev else 0
        return f"flow_{style_key}_{prev_key}@{prev_ver}_{curr_key}@{curr_ver}_f{fp}"

    @classmethod
    def get(
        cls,
        style_key: str,
        prev_key: str,
        prev_ver: int,
        prev_pix: QPixmap | None,
        curr_key: str,
        curr_ver: int,
        curr_pix: QPixmap | None,
        flip_prev: bool,
    ) -> FlowPairInfo:
        """Return cached or freshly computed `FlowPairInfo` for `prev -> curr`.

        `flip_prev=True` means `prev_pix` is mirrored relative to `curr_pix`.
        """
        if cv2 is None or prev_pix is None or curr_pix is None:
            return _UNAVAILABLE
        if prev_pix.isNull() or curr_pix.isNull():
            return _UNAVAILABLE
        if prev_key == curr_key and prev_ver == curr_ver and not flip_prev:
            return FlowPairInfo(None, 0.0, 0.0, 0.0, False)

        ck = (style_key, prev_key, int(prev_ver), curr_key, int(curr_ver), bool(flip_prev))
        hit = cls._cache.get(ck)
        if hit is not None:
            cls._cache.move_to_end(ck)
            return hit

        info = cls._compute(prev_pix, curr_pix, bool(flip_prev))
        cls._cache[ck] = info
        cls._cache.move_to_end(ck)
        while len(cls._cache) > _MAX_CACHE:
            cls._cache.popitem(last=False)
        return info

    @classmethod
    def _compute(
        cls,
        prev_pix: QPixmap,
        curr_pix: QPixmap,
        flip_prev: bool,
    ) -> FlowPairInfo:
        dis = cls._ensure_dis()
        if dis is None or cls._grid_x is None or cls._grid_y is None:
            return _UNAVAILABLE

        arr0 = _pixmap_to_rgba_array(prev_pix, _WORK_SIZE)
        arr1 = _pixmap_to_rgba_array(curr_pix, _WORK_SIZE)
        if arr0 is None or arr1 is None:
            return _UNAVAILABLE
        if flip_prev:
            arr0 = np.ascontiguousarray(arr0[:, ::-1, :])

        mad = float(np.abs(arr0.astype(np.float32) - arr1.astype(np.float32)).mean())
        if mad > _MAD_EARLY_EXIT:
            return FlowPairInfo(None, mad, 99.0, 99.0, False)

        fg = (arr0[:, :, 3] > 24) | (arr1[:, :, 3] > 24)
        if int(fg.sum()) < 64:
            return FlowPairInfo(None, mad, 99.0, 99.0, False)

        g0 = _rgba_to_gray_on_white(arr0)
        g1 = _rgba_to_gray_on_white(arr1)
        f01 = dis.calc(g0, g1, None)
        f10 = dis.calc(g1, g0, None)

        xs, ys = cls._grid_x, cls._grid_y
        f10_at_1 = cv2.remap(
            f10,
            xs + f01[:, :, 0],
            ys + f01[:, :, 1],
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        f01_at_0 = cv2.remap(
            f01,
            xs + f10[:, :, 0],
            ys + f10[:, :, 1],
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        err01 = np.linalg.norm(f01 + f10_at_1, axis=2)
        err10 = np.linalg.norm(f10 + f01_at_0, axis=2)

        fb_err_med = float(np.median(err01[fg]))
        fb_err_p90 = float(np.percentile(err01[fg], 90))
        flow_safe = (
            (mad <= _MAD_SAFE_MAX)
            and (fb_err_med <= _FB_MED_SAFE_MAX)
            and (fb_err_p90 <= _FB_P90_SAFE_MAX)
        )
        if not flow_safe:
            return FlowPairInfo(None, mad, fb_err_med, fb_err_p90, False)

        conf01 = np.clip(np.exp(-((err01 / 5.5) ** 2)), 0.15, 1.0).astype(np.float32)
        conf10 = np.clip(np.exp(-((err10 / 5.5) ** 2)), 0.15, 1.0).astype(np.float32)

        f01_w = np.clip(f01 * conf01[:, :, None], -28.0, 28.0).astype(np.float32)
        f10_w = np.clip(f10 * conf10[:, :, None], -28.0, 28.0).astype(np.float32)

        f01_w = cv2.GaussianBlur(f01_w, (7, 7), 1.6)
        f10_w = cv2.GaussianBlur(f10_w, (7, 7), 1.6)

        inv_s = np.float32(1.0 / float(_WORK_SIZE))
        f01_uv = cv2.resize(
            f01_w * inv_s,
            (_FLOW_SIZE, _FLOW_SIZE),
            interpolation=cv2.INTER_LINEAR,
        )
        f10_uv = cv2.resize(
            f10_w * inv_s,
            (_FLOW_SIZE, _FLOW_SIZE),
            interpolation=cv2.INTER_LINEAR,
        )
        flow_map = np.ascontiguousarray(
            np.concatenate([f01_uv, f10_uv], axis=2),
            dtype=np.float32,
        )
        return FlowPairInfo(flow_map, mad, fb_err_med, fb_err_p90, True)
