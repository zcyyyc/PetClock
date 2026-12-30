"""Flagship Custom Live 2.5D Avatar Studio dialog (Smart Matting + Packaging + Live Preview)."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image
from PyQt6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QDragEnterEvent,
    QDropEvent,
    QImage,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .avatar_matting import (
    AvatarPackagingStyle,
    MattingEngineKind,
    MattingModelManager,
    compose_packaged_avatar,
    compute_raw_alpha,
    extract_accent_palette,
    has_meaningful_alpha,
    load_image_rgba,
)
from .chibi_renderer import ChibiRenderer, PetPose
from .icons import ToggleSwitch, make_icon
from .models import (
    AppState,
    custom_config_from_settings,
    get_app_root,
    get_custom_avatars_dir,
)
from .theme import build_panel_qss, get_tokens, hex_to_rgba, normalize_theme


def _pil_to_qimage(img: Image.Image) -> QImage:
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    return QImage(
        data,
        rgba.width,
        rgba.height,
        rgba.width * 4,
        QImage.Format.Format_RGBA8888,
    ).copy()


def _make_hairline() -> QFrame:
    line = QFrame()
    line.setObjectName("Hairline")
    return line


def _paint_dialog_shadow(
    painter: QPainter, rect: QRectF, radius: float, theme: str
) -> None:
    t = get_tokens(theme)
    sr, sg, sb = t["shadow_rgb"]
    alphas = (40, 24, 14, 6) if theme == "dark" else (18, 11, 6, 3)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    for idx, alpha in enumerate(alphas):
        spread = (idx + 1) * 2.5
        dy = (idx + 1) * 1.2
        sh_r = rect.adjusted(-spread, -spread * 0.55 + dy, spread, spread + dy)
        painter.setBrush(QBrush(QColor(sr, sg, sb, alpha)))
        painter.drawRoundedRect(sh_r, radius + spread * 0.5, radius + spread * 0.5)
    painter.restore()


# ---------------------------------------------------------------------------
# Background Matting & Model Download Worker (never blocks GUI!)
# ---------------------------------------------------------------------------
class _MattingWorker(QThread):
    progress = pyqtSignal(float, str)
    finished_ok = pyqtSignal(object, str)  # (raw_alpha np.ndarray, actual_engine)
    failed = pyqtSignal(str)

    def __init__(
        self,
        src_rgba: Image.Image,
        engine: MattingEngineKind,
        preserve_existing_alpha: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._src_rgba = src_rgba.copy()
        self._engine = engine
        self._preserve = preserve_existing_alpha
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            alpha, actual = compute_raw_alpha(
                self._src_rgba,
                engine=self._engine,
                preserve_existing_alpha=self._preserve,
                progress_cb=lambda frac, msg: self.progress.emit(float(frac), str(msg)),
                cancel_flag=lambda: self._cancelled,
            )
            if not self._cancelled:
                self.finished_ok.emit(alpha, actual)
        except InterruptedError:
            pass
        except Exception as exc:
            if not self._cancelled:
                self.failed.emit(str(exc))


# ---------------------------------------------------------------------------
# 60 FPS Live 2.5D Interactive Preview Stage (Drag & Drop + Gaze + Jelly Poke)
# ---------------------------------------------------------------------------
class _LiveAvatarPreviewWidget(QWidget):
    file_dropped = pyqtSignal(str)

    def __init__(self, theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self._backdrop: str = "checker"  # checker | light | dark
        self._pose: PetPose = "idle"
        self._pose_started: float = time.monotonic()
        self._start_t: float = time.monotonic()
        self._gaze_x: float = 0.0
        self._gaze_y: float = 0.0
        self._has_avatar: bool = False
        self._renderer = ChibiRenderer()

        self.setMinimumSize(280, 290)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def stop_timer(self) -> None:
        self._timer.stop()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_backdrop(self, mode: str) -> None:
        self._backdrop = mode
        self.update()

    def set_pose(self, pose: PetPose) -> None:
        self._pose = pose
        self._pose_started = time.monotonic()
        if pose == "joy_hop":
            self._renderer.trigger_pat_impulse()
        elif pose == "petting_bliss":
            self._renderer.emit_burst("heart", 130.0, 82.0, count=3)
        elif pose == "sneeze":
            self._renderer._sneeze_burst_done = False
        self.update()

    def set_preview_qimage(self, qimg: QImage, config: dict[str, Any]) -> None:
        self._renderer.set_custom_qimage(qimg, custom_config=config)
        self._has_avatar = True
        self.update()

    def set_preview_file(self, path: str, config: dict[str, Any]) -> None:
        self._renderer.set_style("custom", path, custom_config=config)
        self._has_avatar = self._renderer._style == "custom"
        self.update()

    def update_live_config(self, config: dict[str, Any]) -> None:
        self._renderer.set_custom_config(config)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                if u.isLocalFile() and u.toLocalFile().lower().endswith(
                    (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
                ):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        for u in event.mimeData().urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")):
                    self.file_dropped.emit(p)
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        nx = (pos.x() / max(1.0, float(self.width()))) * 2.0 - 1.0
        ny = (pos.y() / max(1.0, float(self.height()))) * 2.0 - 1.0
        self._gaze_x = max(-1.0, min(1.0, nx))
        self._gaze_y = max(-1.0, min(1.0, ny))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._gaze_x = 0.0
        self._gaze_y = 0.0
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._has_avatar:
            pos = event.position()
            u = max(0.08, min(0.92, pos.x() / max(1.0, float(self.width()))))
            v = max(0.08, min(0.92, 1.0 - pos.y() / max(1.0, float(self.height()))))
            self._renderer.trigger_poke_jiggle(u, v, strength=1.15)
            self._renderer.trigger_pat_impulse()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        clip = QPainterPath()
        clip.addRoundedRect(r, 14.0, 14.0)
        painter.save()
        painter.setClipPath(clip)

        # Stage background (checkerboard / light desktop / dark desktop)
        if self._backdrop == "light":
            bg = QLinearGradient(0, 0, 0, self.height())
            bg.setColorAt(0.0, QColor("#F8FAFC"))
            bg.setColorAt(1.0, QColor("#E2E8F0"))
            painter.fillRect(r, bg)
        elif self._backdrop == "dark":
            bg = QLinearGradient(0, 0, 0, self.height())
            bg.setColorAt(0.0, QColor("#0F172A"))
            bg.setColorAt(1.0, QColor("#1E293B"))
            painter.fillRect(r, bg)
        else:
            c1 = QColor("#1B2130") if self._theme == "dark" else QColor("#F3F5F8")
            c2 = QColor("#141925") if self._theme == "dark" else QColor("#E7EBF2")
            cell = 14
            for y in range(0, self.height(), cell):
                for x in range(0, self.width(), cell):
                    col = c1 if ((x // cell + y // cell) % 2 == 0) else c2
                    painter.fillRect(x, y, cell, cell, col)

        if self._has_avatar:
            now = time.monotonic()
            t = now - self._start_t
            act_prog = ((now - self._pose_started) / 2.2) % 1.0
            hop_phase = ((now - self._pose_started) / 0.85) % 1.0
            hop_arc = (
                math.sin(((hop_phase - 0.20) / 0.62) * math.pi)
                if (self._pose == "walk" and 0.20 <= hop_phase <= 0.82)
                else 0.0
            )
            pad = 10.0
            stage_rect = QRectF(pad, pad, self.width() - pad * 2, self.height() - pad * 2)
            self._renderer.render(
                painter,
                stage_rect,
                pose=self._pose,
                t=t,
                gaze_x=self._gaze_x,
                gaze_y=self._gaze_y,
                action_progress=act_prog,
                hop_arc=hop_arc,
                hop_phase=hop_phase,
                rest_nest_depth=0.92 if self._pose == "break_relax" else 0.0,
                use_live_gpu=True,
            )
            # Subtle bottom hint pill
            hint_col = QColor(255, 255, 255, 165) if self._backdrop == "dark" or (
                self._backdrop == "checker" and self._theme == "dark"
            ) else QColor(30, 41, 59, 145)
            painter.setPen(hint_col)
            font = painter.font()
            font.setPointSize(8)
            painter.setFont(font)
            painter.drawText(
                QRectF(0, self.height() - 22, self.width(), 18),
                Qt.AlignmentFlag.AlignCenter,
                "移动鼠标测试 3D 追视 · 点击任意部位测试果冻回弹 · 支持拖入图片",
            )
        else:
            t_tok = get_tokens(self._theme)
            ic = make_icon("image", t_tok["icon_muted"], 38, 1.5).pixmap(38, 38)
            painter.drawPixmap(
                int((self.width() - 38) * 0.5), int(self.height() * 0.36), ic
            )
            painter.setPen(QColor(t_tok["text_secondary"]))
            painter.drawText(
                QRectF(16, self.height() * 0.54, self.width() - 32, 44),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "点击右侧「选择照片 / 动图」\n或直接将图片拖入此处",
            )

        painter.restore()
        t_tok = get_tokens(self._theme)
        painter.setPen(QPen(QColor(t_tok["card_border"]), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(r, 14.0, 14.0)


# ---------------------------------------------------------------------------
# Interactive Matte Touch-Up Brush Canvas (Keep / Erase + Undo)
# ---------------------------------------------------------------------------
class _MaskBrushCanvas(QWidget):
    mask_edited = pyqtSignal()

    def __init__(self, theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self._src_rgba: Image.Image | None = None
        self._base_alpha: np.ndarray | None = None
        self._trimap: np.ndarray | None = None  # uint8: 0=neutral, 1=keep, 2=erase
        self._history: list[np.ndarray] = []
        self._brush_mode: int = 2  # 1=keep (green), 2=erase (red)
        self._brush_radius: int = 18
        self._drawing: bool = False
        self._last_img_pt: tuple[int, int] | None = None
        self._img_rect = QRectF()
        self._composite_pix: QPixmap | None = None
        self._hover_pos: QPointF | None = None

        self.setMinimumSize(280, 290)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_brush_mode(self, mode: int) -> None:
        self._brush_mode = 1 if mode == 1 else 2

    def set_brush_radius(self, radius: int) -> None:
        self._brush_radius = max(4, min(64, int(radius)))
        self.update()

    def set_source(
        self,
        src_rgba: Image.Image | None,
        base_alpha: np.ndarray | None,
        reset_trimap: bool = False,
    ) -> None:
        self._src_rgba = src_rgba
        self._base_alpha = base_alpha
        if src_rgba is None:
            self._trimap = None
            self._history.clear()
            self._composite_pix = None
            self.update()
            return
        w, h = src_rgba.size
        if reset_trimap or self._trimap is None or self._trimap.shape != (h, w):
            self._trimap = np.zeros((h, w), dtype=np.uint8)
            self._history.clear()
        self._rebuild_preview()
        self.update()

    @property
    def trimap(self) -> np.ndarray | None:
        return self._trimap

    def undo(self) -> None:
        if self._history:
            self._trimap = self._history.pop()
            self._rebuild_preview()
            self.update()
            self.mask_edited.emit()

    def reset_strokes(self) -> None:
        if self._trimap is not None:
            self._history.append(self._trimap.copy())
            self._trimap.fill(0)
            self._rebuild_preview()
            self.update()
            self.mask_edited.emit()

    def _rebuild_preview(self) -> None:
        if self._src_rgba is None:
            self._composite_pix = None
            return
        arr = np.asarray(self._src_rgba.convert("RGBA"), dtype=np.uint8)
        rgb = arr[:, :, :3].astype(np.float32)
        h, w = rgb.shape[:2]
        if self._base_alpha is not None and self._base_alpha.shape == (h, w):
            eff_a = self._base_alpha.copy()
        else:
            eff_a = arr[:, :, 3].astype(np.float32) / 255.0

        if self._trimap is not None and self._trimap.shape == (h, w):
            eff_a = np.where(self._trimap == 1, 1.0, eff_a)
            eff_a = np.where(self._trimap == 2, 0.0, eff_a)

        # Tint masked-out background in translucent rose-red so user clearly sees what gets removed
        bg_mask = np.clip(1.0 - eff_a, 0.0, 1.0)[:, :, None]
        tinted = rgb * (1.0 - 0.56 * bg_mask) + np.array([235.0, 68.0, 96.0], dtype=np.float32) * (
            0.56 * bg_mask
        )
        # Highlight painted keep strokes subtly in mint-green
        if self._trimap is not None:
            keep_m = (self._trimap == 1).astype(np.float32)[:, :, None]
            tinted = tinted * (1.0 - 0.25 * keep_m) + np.array([34.0, 211.0, 153.0], dtype=np.float32) * (
                0.25 * keep_m
            )
        out = np.clip(tinted, 0, 255).astype(np.uint8)
        qimg = QImage(out.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        self._composite_pix = QPixmap.fromImage(qimg)

    def _widget_to_image(self, pos: QPointF) -> tuple[int, int] | None:
        if self._src_rgba is None or self._img_rect.width() <= 1 or self._img_rect.height() <= 1:
            return None
        w, h = self._src_rgba.size
        fx = (pos.x() - self._img_rect.x()) / self._img_rect.width()
        fy = (pos.y() - self._img_rect.y()) / self._img_rect.height()
        if fx < -0.05 or fx > 1.05 or fy < -0.05 or fy > 1.05:
            return None
        ix = int(round(max(0.0, min(1.0, fx)) * (w - 1)))
        iy = int(round(max(0.0, min(1.0, fy)) * (h - 1)))
        return (ix, iy)

    def _paint_stroke(self, pt: tuple[int, int]) -> None:
        if self._trimap is None or self._src_rgba is None:
            return
        w = self._src_rgba.size[0]
        scale = w / max(1.0, self._img_rect.width())
        r_img = max(2, int(round(self._brush_radius * scale)))
        if self._last_img_pt is not None:
            cv2.line(self._trimap, self._last_img_pt, pt, int(self._brush_mode), thickness=r_img * 2)
        cv2.circle(self._trimap, pt, r_img, int(self._brush_mode), -1)
        self._last_img_pt = pt
        self._rebuild_preview()
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._trimap is not None:
            pt = self._widget_to_image(event.position())
            if pt is not None:
                self._history.append(self._trimap.copy())
                if len(self._history) > 16:
                    self._history.pop(0)
                self._drawing = True
                self._last_img_pt = pt
                self._paint_stroke(pt)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_pos = event.position()
        if self._drawing:
            pt = self._widget_to_image(event.position())
            if pt is not None:
                self._paint_stroke(pt)
        else:
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drawing:
            self._drawing = False
            self._last_img_pt = None
            self.mask_edited.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover_pos = None
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        r = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        clip = QPainterPath()
        clip.addRoundedRect(r, 14.0, 14.0)
        painter.save()
        painter.setClipPath(clip)
        t_tok = get_tokens(self._theme)
        painter.fillRect(r, QColor(t_tok["subcard_bg"]))

        if self._composite_pix is not None and not self._composite_pix.isNull():
            pw, ph = self._composite_pix.width(), self._composite_pix.height()
            pad = 12.0
            avail_w = max(10.0, self.width() - pad * 2)
            avail_h = max(10.0, self.height() - pad * 2)
            sc = min(avail_w / max(1, pw), avail_h / max(1, ph))
            dw, dh = pw * sc, ph * sc
            dx = (self.width() - dw) * 0.5
            dy = (self.height() - dh) * 0.5
            self._img_rect = QRectF(dx, dy, dw, dh)
            painter.drawPixmap(self._img_rect, self._composite_pix, QRectF(self._composite_pix.rect()))

            if self._hover_pos is not None and self._img_rect.contains(self._hover_pos):
                col = QColor("#10B981") if self._brush_mode == 1 else QColor("#F43F5E")
                painter.setPen(QPen(col, 1.8))
                painter.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 48)))
                painter.drawEllipse(self._hover_pos, float(self._brush_radius), float(self._brush_radius))
        else:
            painter.setPen(QColor(t_tok["text_muted"]))
            painter.drawText(r, Qt.AlignmentFlag.AlignCenter, "导入静态照片后可在此用画笔精修抠图边缘")

        painter.restore()
        painter.setPen(QPen(QColor(t_tok["card_border"]), 1.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(r, 14.0, 14.0)


# ---------------------------------------------------------------------------
# Main Flagship Dialog: Custom Avatar Studio
# ---------------------------------------------------------------------------
class CustomAvatarDialog(QDialog):
    """Frameless Bento Studio for turning any photo/GIF into a living 2.5D desktop pet."""

    def __init__(
        self,
        state: AppState,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self._theme = normalize_theme(theme)
        self._drag_pos: QPoint | None = None

        s = state.settings
        self._source_path: str = s.custom_source_path or s.custom_skin_path
        self._src_rgba: Image.Image | None = None
        self._is_animated: bool = False
        self._raw_alpha: np.ndarray | None = None
        self._has_orig_alpha: bool = False
        self._composed_pil: Image.Image | None = None
        self._palette: list[str] = list(s.custom_palette)

        self._avatar_style: AvatarPackagingStyle = (
            s.custom_avatar_style
            if s.custom_avatar_style in ("sticker", "acrylic", "cutout", "crystal_orb", "polaroid")
            else "sticker"
        )  # type: ignore[assignment]
        self._matting_engine: MattingEngineKind = (
            s.custom_matting_engine
            if s.custom_matting_engine in ("silueta", "u2netp", "grabcut", "none")
            else "silueta"
        )  # type: ignore[assignment]
        self._auto_matting: bool = self._matting_engine != "none"
        self._border_px: int = int(s.custom_border_px)
        self._border_color: str = s.custom_border_color or "#FFFFFF"
        self._edge_softness: float = float(s.custom_edge_softness)
        self._decontaminate: float = float(s.custom_decontaminate)
        self._jelly_strength: float = float(s.custom_jelly_strength)
        self._enable_3d_tilt: bool = bool(s.custom_enable_3d_tilt)
        self._auto_palette: bool = bool(s.custom_auto_palette)
        self._crop_zoom: float = float(s.custom_crop_zoom)
        self._crop_dx: float = float(s.custom_crop_dx)
        self._crop_dy: float = float(s.custom_crop_dy)

        self._worker: _MattingWorker | None = None
        self._recompose_timer = QTimer(self)
        self._recompose_timer.setSingleShot(True)
        self._recompose_timer.setInterval(45)
        self._recompose_timer.timeout.connect(self._recompose_now)

        self.setObjectName("CustomAvatarDialog")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("PetClock · 自定义活体形象工坊")
        self.setMinimumSize(780, 620)
        self.resize(820, 650)

        self._build_ui()
        self.setStyleSheet(self._build_dialog_qss())
        self._sync_ui_states()

        # Load existing source photo cleanly if present
        if self._source_path and Path(self._source_path).exists():
            QTimer.singleShot(40, lambda: self._load_source_file(self._source_path, initial=True))

    def _build_ui(self) -> None:
        t = get_tokens(self._theme)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        self.shell = QFrame(self)
        self.shell.setObjectName("DialogShell")
        root = QVBoxLayout(self.shell)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        # ---- Header ----
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        ic_lbl = QLabel()
        ic_lbl.setFixedSize(30, 30)
        ic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic_lbl.setStyleSheet(
            f"background-color: {t['accent_soft']}; border: 1px solid {t['accent_border']}; border-radius: 9px;"
        )
        ic_lbl.setPixmap(make_icon("sparkles", t["accent"], 16, 2.0).pixmap(16, 16))
        hdr.addWidget(ic_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        t_lbl = QLabel("自定义活体形象工坊")
        t_lbl.setObjectName("DialogTitle")
        sub_lbl = QLabel("本地智能抠图 · 贴纸/亚克力包装 · 60 FPS GPU 2.5D 果冻活体引擎")
        sub_lbl.setObjectName("MutedText")
        title_col.addWidget(t_lbl)
        title_col.addWidget(sub_lbl)
        hdr.addLayout(title_col)
        hdr.addStretch(1)

        close_btn = QPushButton()
        close_btn.setObjectName("WinCloseBtn")
        close_btn.setFixedSize(28, 28)
        close_btn.setIcon(make_icon("close", t["icon_muted"], 13, 2.0))
        close_btn.setIconSize(QSize(13, 13))
        close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn)
        root.addLayout(hdr)
        root.addWidget(_make_hairline())

        # ---- Main Two-Column Body ----
        body = QHBoxLayout()
        body.setSpacing(16)

        # === LEFT COLUMN: Interactive Stage ===
        left = QVBoxLayout()
        left.setSpacing(10)

        # Mode switch tabs (Live 2.5D Preview vs Brush Touch-up)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.btn_mode_live = QPushButton("活体实时预览")
        self.btn_mode_live.setObjectName("PresetBtn")
        self.btn_mode_live.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_live.clicked.connect(lambda: self._switch_stage_mode(0))

        self.btn_mode_brush = QPushButton("精修抠图画笔")
        self.btn_mode_brush.setObjectName("PresetBtn")
        self.btn_mode_brush.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_brush.clicked.connect(lambda: self._switch_stage_mode(1))

        mode_row.addWidget(self.btn_mode_live, 1)
        mode_row.addWidget(self.btn_mode_brush, 1)
        left.addLayout(mode_row)

        self.stage_stack = QStackedWidget()
        self.live_preview = _LiveAvatarPreviewWidget(self._theme)
        self.live_preview.file_dropped.connect(lambda p: self._load_source_file(p, initial=False))
        self.brush_canvas = _MaskBrushCanvas(self._theme)
        self.brush_canvas.mask_edited.connect(self._schedule_recompose)
        self.stage_stack.addWidget(self.live_preview)
        self.stage_stack.addWidget(self.brush_canvas)
        left.addWidget(self.stage_stack, 1)

        # Sub-toolbar stack (Live pose/backdrop controls vs Brush tools)
        self.subtool_stack = QStackedWidget()
        self.subtool_stack.setFixedHeight(78)

        # Page 0: Backdrop + Pose test pills
        p_live_tools = QWidget()
        ltl = QVBoxLayout(p_live_tools)
        ltl.setContentsMargins(0, 0, 0, 0)
        ltl.setSpacing(6)

        bg_row = QHBoxLayout()
        bg_row.setSpacing(6)
        bg_lbl = QLabel("背景预览")
        bg_lbl.setObjectName("MutedText")
        bg_row.addWidget(bg_lbl)
        self._bg_btns: dict[str, QPushButton] = {}
        for bk, bl in [("checker", "透明格"), ("light", "浅色桌面"), ("dark", "深色桌面")]:
            b = QPushButton(bl)
            b.setObjectName("PresetBtn")
            b.setFixedHeight(25)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _c=False, k=bk: self._set_backdrop(k))
            bg_row.addWidget(b)
            self._bg_btns[bk] = b
        bg_row.addStretch(1)
        ltl.addLayout(bg_row)

        pose_row = QHBoxLayout()
        pose_row.setSpacing(5)
        self._pose_btns: dict[str, QPushButton] = {}
        for pk, pl in [
            ("idle", "呼吸"),
            ("joy_hop", "蹦跳"),
            ("petting_bliss", "摸头"),
            ("remind_stand", "催促"),
            ("cry_pout", "委屈"),
            ("break_relax", "睡觉"),
            ("sneeze", "喷嚏"),
        ]:
            pb = QPushButton(pl)
            pb.setObjectName("PresetBtn")
            pb.setFixedHeight(26)
            pb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            pb.clicked.connect(lambda _c=False, k=pk: self._select_preview_pose(k))  # type: ignore[arg-type]
            pose_row.addWidget(pb, 1)
            self._pose_btns[pk] = pb
        ltl.addLayout(pose_row)
        self.subtool_stack.addWidget(p_live_tools)

        # Page 1: Brush keep/erase + radius + undo/reset
        p_brush_tools = QWidget()
        btl = QVBoxLayout(p_brush_tools)
        btl.setContentsMargins(0, 0, 0, 0)
        btl.setSpacing(6)

        b_row1 = QHBoxLayout()
        b_row1.setSpacing(6)
        self.btn_brush_keep = QPushButton("保留主体")
        self.btn_brush_keep.setObjectName("PresetBtn")
        self.btn_brush_keep.setFixedHeight(28)
        self.btn_brush_keep.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_brush_keep.clicked.connect(lambda: self._set_brush_mode(1))

        self.btn_brush_erase = QPushButton("擦除背景")
        self.btn_brush_erase.setObjectName("PresetBtn")
        self.btn_brush_erase.setFixedHeight(28)
        self.btn_brush_erase.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_brush_erase.clicked.connect(lambda: self._set_brush_mode(2))

        btn_undo = QPushButton("撤销")
        btn_undo.setObjectName("GhostBtn")
        btn_undo.setFixedHeight(28)
        btn_undo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_undo.clicked.connect(self.brush_canvas.undo)

        btn_reset = QPushButton("重置")
        btn_reset.setObjectName("GhostBtn")
        btn_reset.setFixedHeight(28)
        btn_reset.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_reset.clicked.connect(self.brush_canvas.reset_strokes)

        b_row1.addWidget(self.btn_brush_keep, 1)
        b_row1.addWidget(self.btn_brush_erase, 1)
        b_row1.addWidget(btn_undo)
        b_row1.addWidget(btn_reset)
        btl.addLayout(b_row1)

        b_row2 = QHBoxLayout()
        b_row2.setSpacing(8)
        bsz_lbl = QLabel("画笔大小")
        bsz_lbl.setObjectName("MutedText")
        self.brush_size_slider = QSlider(Qt.Orientation.Horizontal)
        self.brush_size_slider.setRange(6, 48)
        self.brush_size_slider.setValue(18)
        self.brush_size_slider.valueChanged.connect(self.brush_canvas.set_brush_radius)
        b_row2.addWidget(bsz_lbl)
        b_row2.addWidget(self.brush_size_slider, 1)
        btl.addLayout(b_row2)
        self.subtool_stack.addWidget(p_brush_tools)
        left.addWidget(self.subtool_stack)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.setMinimumWidth(340)
        body.addWidget(left_wrap, 10)

        # === RIGHT COLUMN: Scrollable Studio Controls ===
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(370)
        scroll.viewport().setObjectName("EventsContainer")

        ctrl_host = QWidget()
        ctrl_host.setObjectName("EventsContainer")
        ctrl = QVBoxLayout(ctrl_host)
        ctrl.setContentsMargins(2, 0, 8, 4)
        ctrl.setSpacing(12)

        # Section 1: Source Image Picker
        s1 = QFrame()
        s1.setObjectName("SubCard")
        s1l = QVBoxLayout(s1)
        s1l.setContentsMargins(14, 12, 14, 12)
        s1l.setSpacing(8)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(8)
        self.btn_pick_file = QPushButton(" 选择照片 / 动图")
        self.btn_pick_file.setObjectName("PrimaryBtn")
        self.btn_pick_file.setIcon(make_icon("image", t["primary_btn_text"], 14, 2.0))
        self.btn_pick_file.setIconSize(QSize(14, 14))
        self.btn_pick_file.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_pick_file.clicked.connect(self._on_pick_file)
        pick_row.addWidget(self.btn_pick_file)

        self.detect_badge = QLabel("未导入图片")
        self.detect_badge.setObjectName("MutedText")
        self.detect_badge.setWordWrap(True)
        pick_row.addWidget(self.detect_badge, 1)
        s1l.addLayout(pick_row)

        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        nl = QLabel("桌宠昵称")
        nl.setObjectName("FieldLabel")
        self.pet_name_edit = QLineEdit(self.state.settings.pet_name)
        self.pet_name_edit.setPlaceholderText("例如：小橘猫 / 我的桌宠")
        name_row.addWidget(nl)
        name_row.addWidget(self.pet_name_edit, 1)
        s1l.addLayout(name_row)
        ctrl.addWidget(s1)

        # Section 2: Packaging Style
        s2 = QFrame()
        s2.setObjectName("SubCard")
        s2l = QVBoxLayout(s2)
        s2l.setContentsMargins(14, 12, 14, 12)
        s2l.setSpacing(9)

        st_lbl = QLabel("形象包装风格")
        st_lbl.setObjectName("FieldLabel")
        s2l.addWidget(st_lbl)

        style_row1 = QHBoxLayout()
        style_row1.setSpacing(6)
        style_row2 = QHBoxLayout()
        style_row2.setSpacing(6)
        self._style_btns: dict[str, QPushButton] = {}
        style_defs = [
            ("sticker", "白边贴纸"),
            ("acrylic", "亚克力立牌"),
            ("cutout", "自由抠图"),
            ("crystal_orb", "魔法徽章"),
            ("polaroid", "拍立得立牌"),
        ]
        for idx, (sk, sl) in enumerate(style_defs):
            sb = QPushButton(sl)
            sb.setObjectName("PresetBtn")
            sb.setFixedHeight(30)
            sb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            sb.clicked.connect(lambda _c=False, k=sk: self._on_style_selected(k))  # type: ignore[arg-type]
            (style_row1 if idx < 3 else style_row2).addWidget(sb, 1)
            self._style_btns[sk] = sb
        s2l.addLayout(style_row1)
        s2l.addLayout(style_row2)

        # Contextual border controls (sticker / acrylic / crystal_orb / polaroid)
        self.border_wrap = QWidget()
        bwl = QVBoxLayout(self.border_wrap)
        bwl.setContentsMargins(0, 2, 0, 0)
        bwl.setSpacing(7)

        self.border_px_row_wrap = QWidget()
        bpr = QHBoxLayout(self.border_px_row_wrap)
        bpr.setContentsMargins(0, 0, 0, 0)
        bpr.setSpacing(8)
        bp_l = QLabel("描边厚度")
        bp_l.setObjectName("MutedText")
        self.border_slider = QSlider(Qt.Orientation.Horizontal)
        self.border_slider.setRange(0, 18)
        self.border_slider.setValue(self._border_px)
        self.border_slider.valueChanged.connect(self._on_border_px_changed)
        self.border_val_lbl = QLabel(f"{self._border_px}px")
        self.border_val_lbl.setObjectName("MutedText")
        self.border_val_lbl.setFixedWidth(34)
        bpr.addWidget(bp_l)
        bpr.addWidget(self.border_slider, 1)
        bpr.addWidget(self.border_val_lbl)
        bwl.addWidget(self.border_px_row_wrap)

        sw_row = QHBoxLayout()
        sw_row.setSpacing(7)
        sw_l = QLabel("边框色调")
        sw_l.setObjectName("MutedText")
        sw_row.addWidget(sw_l)
        self._swatch_btns: dict[str, QPushButton] = {}
        for hx, tip in [
            ("#FFFFFF", "纯白"),
            ("#FFF8EE", "奶白"),
            ("#FCE7F3", "樱花粉"),
            ("#E0F2FE", "冰川蓝"),
            ("#1E293B", "曜石黑"),
        ]:
            swb = QPushButton()
            swb.setFixedSize(22, 22)
            swb.setToolTip(tip)
            swb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            swb.clicked.connect(lambda _c=False, c=hx: self._on_border_color_selected(c))
            sw_row.addWidget(swb)
            self._swatch_btns[hx] = swb
        sw_row.addStretch(1)
        bwl.addLayout(sw_row)
        s2l.addWidget(self.border_wrap)

        # Contextual framing controls (crystal_orb / polaroid)
        self.crop_wrap = QWidget()
        cwl = QVBoxLayout(self.crop_wrap)
        cwl.setContentsMargins(0, 2, 0, 0)
        cwl.setSpacing(6)
        self.zoom_slider, self.zoom_lbl = self._make_slider_row(
            cwl, "画面缩放", 60, 220, int(round(self._crop_zoom * 100)), "%", self._on_crop_changed
        )
        self.dx_slider, self.dx_lbl = self._make_slider_row(
            cwl, "左右微调", -100, 100, int(round(self._crop_dx * 100)), "", self._on_crop_changed
        )
        self.dy_slider, self.dy_lbl = self._make_slider_row(
            cwl, "上下微调", -100, 100, int(round(self._crop_dy * 100)), "", self._on_crop_changed
        )
        s2l.addWidget(self.crop_wrap)
        ctrl.addWidget(s2)

        # Section 3: Smart Matting Engine
        self.matting_card = QFrame()
        self.matting_card.setObjectName("SubCard")
        ml = QVBoxLayout(self.matting_card)
        ml.setContentsMargins(14, 12, 14, 12)
        ml.setSpacing(8)

        m_hdr = QHBoxLayout()
        m_title = QLabel("智能本地去背（离线运行）")
        m_title.setObjectName("FieldLabel")
        self.matting_sw = ToggleSwitch(self._auto_matting, self._theme)
        self.matting_sw.toggled.connect(self._on_auto_matting_toggled)
        m_hdr.addWidget(m_title, 1)
        m_hdr.addWidget(self.matting_sw)
        ml.addLayout(m_hdr)

        eng_row = QHBoxLayout()
        eng_row.setSpacing(5)
        self._eng_btns: dict[str, QPushButton] = {}
        for ek, el in [
            ("silueta", "高清 Silueta"),
            ("u2netp", "轻量 U2NetP"),
            ("grabcut", "免下载离线"),
        ]:
            eb = QPushButton(el)
            eb.setObjectName("PresetBtn")
            eb.setFixedHeight(28)
            eb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            eb.clicked.connect(lambda _c=False, k=ek: self._on_engine_selected(k))  # type: ignore[arg-type]
            eng_row.addWidget(eb, 1)
            self._eng_btns[ek] = eb
        ml.addLayout(eng_row)

        self.matting_progress_bar = QProgressBar()
        self.matting_progress_bar.setRange(0, 100)
        self.matting_progress_bar.setFixedHeight(6)
        self.matting_progress_bar.setTextVisible(False)
        self.matting_progress_bar.setStyleSheet(
            f"QProgressBar {{ background: {t['track_bg']}; border: none; border-radius: 3px; }}"
            f"QProgressBar::chunk {{ background: {t['accent']}; border-radius: 3px; }}"
        )
        self.matting_progress_bar.hide()
        ml.addWidget(self.matting_progress_bar)

        self.matting_status_lbl = QLabel("首次使用高清模型将自动缓存到本地 data/models/")
        self.matting_status_lbl.setObjectName("MutedText")
        self.matting_status_lbl.setWordWrap(True)
        ml.addWidget(self.matting_status_lbl)

        self.soft_slider, self.soft_lbl = self._make_slider_row(
            ml, "边缘柔化", 0, 100, int(round(self._edge_softness * 100)), "%", self._on_matting_tune_changed
        )
        self.decontam_slider, self.decontam_lbl = self._make_slider_row(
            ml, "净边去杂色", 0, 100, int(round(self._decontaminate * 100)), "%", self._on_matting_tune_changed
        )
        ctrl.addWidget(self.matting_card)

        # Section 4: Live 2.5D Physics & Visual Feel
        s4 = QFrame()
        s4.setObjectName("SubCard")
        s4l = QVBoxLayout(s4)
        s4l.setContentsMargins(14, 12, 14, 12)
        s4l.setSpacing(8)

        l4 = QLabel("2.5D 活体动效引擎")
        l4.setObjectName("FieldLabel")
        s4l.addWidget(l4)

        self.jelly_slider, self.jelly_lbl = self._make_slider_row(
            s4l,
            "果冻弹性强度",
            0,
            150,
            int(round(self._jelly_strength * 100)),
            "%",
            self._on_motion_changed,
        )

        r3d = QHBoxLayout()
        l3d = QLabel("鼠标 3D 透视追视 & 扫光")
        l3d.setObjectName("RowSub")
        self.tilt_sw = ToggleSwitch(self._enable_3d_tilt, self._theme)
        self.tilt_sw.toggled.connect(self._on_motion_changed)
        r3d.addWidget(l3d, 1)
        r3d.addWidget(self.tilt_sw)
        s4l.addLayout(r3d)

        rpal = QHBoxLayout()
        rpal.setSpacing(6)
        lpal = QLabel("情绪粒子自动取色")
        lpal.setObjectName("RowSub")
        rpal.addWidget(lpal)
        self._pal_dots: list[QLabel] = []
        for _ in range(3):
            dot = QLabel()
            dot.setFixedSize(11, 11)
            dot.setStyleSheet("background-color: #CBD5E1; border-radius: 5px;")
            rpal.addWidget(dot)
            self._pal_dots.append(dot)
        rpal.addStretch(1)
        self.pal_sw = ToggleSwitch(self._auto_palette, self._theme)
        self.pal_sw.toggled.connect(self._on_motion_changed)
        rpal.addWidget(self.pal_sw)
        s4l.addLayout(rpal)
        ctrl.addWidget(s4)

        ctrl.addStretch(1)
        scroll.setWidget(ctrl_host)
        body.addWidget(scroll, 11)
        root.addLayout(body, 1)

        # ---- Footer ----
        root.addWidget(_make_hairline())
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.footer_tip = QLabel("纯本地处理，照片不会上传至任何服务器")
        self.footer_tip.setObjectName("MutedText")
        foot.addWidget(self.footer_tip, 1)

        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("GhostBtn")
        cancel_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        cancel_btn.clicked.connect(self.reject)

        self.apply_btn = QPushButton("应用并启用自定义形象")
        self.apply_btn.setObjectName("PrimaryBtn")
        self.apply_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.apply_btn.clicked.connect(self._on_apply)

        foot.addWidget(cancel_btn)
        foot.addWidget(self.apply_btn)
        root.addLayout(foot)

        outer.addWidget(self.shell)

    def _build_dialog_qss(self) -> str:
        t = get_tokens(self._theme)
        extra = f"""
        QPushButton#PresetBtn {{
            background-color: {t["card_bg"]};
            color: {t["text_secondary"]};
            border: 1px solid {t["card_border"]};
            border-radius: 8px;
            padding: 3px 8px;
            font-size: 11.5px;
            font-weight: 500;
        }}
        QPushButton#PresetBtn:hover {{
            border-color: {t["card_hover_border"]};
            color: {t["text_primary"]};
        }}
        QPushButton#PresetBtn[active="true"] {{
            background-color: {t["accent_soft"]};
            color: {t["accent"]};
            border: 1.5px solid {t["accent"]};
            font-weight: 600;
        }}
        QPushButton#PresetBtn:disabled {{
            background-color: {t["subcard_bg"]};
            color: {t["text_muted"]};
            border-color: {t["divider"]};
        }}
        """
        return build_panel_qss(self._theme) + extra

    def _make_slider_row(
        self,
        parent_lay: QVBoxLayout,
        label: str,
        lo: int,
        hi: int,
        val: int,
        suffix: str,
        slot,
    ) -> tuple[QSlider, QLabel]:
        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel(label)
        lbl.setObjectName("MutedText")
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(val)
        sl.valueChanged.connect(slot)
        vl = QLabel(f"{val}{suffix}")
        vl.setObjectName("MutedText")
        vl.setFixedWidth(40)
        vl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(lbl)
        row.addWidget(sl, 1)
        row.addWidget(vl)
        parent_lay.addLayout(row)
        return sl, vl

    # ------------------------------------------------------------------
    # State Sync & Styling Helpers
    # ------------------------------------------------------------------
    def _set_btn_active(self, btn: QPushButton, active: bool) -> None:
        btn.setProperty("active", active)
        st = btn.style()
        if st is not None:
            st.unpolish(btn)
            st.polish(btn)

    def _live_config_dict(self) -> dict[str, Any]:
        return {
            "avatar_style": self._avatar_style,
            "matting_engine": self._matting_engine if self._auto_matting else "none",
            "border_px": self._border_px,
            "border_color": self._border_color,
            "edge_softness": self._edge_softness,
            "decontaminate": self._decontaminate,
            "jelly_strength": self._jelly_strength,
            "enable_3d_tilt": self._enable_3d_tilt,
            "auto_palette": self._auto_palette,
            "palette": list(self._palette),
            "crop_zoom": self._crop_zoom,
            "crop_dx": self._crop_dx,
            "crop_dy": self._crop_dy,
        }

    def _sync_ui_states(self) -> None:
        t = get_tokens(self._theme)
        cur_stage = self.stage_stack.currentIndex()
        self._set_btn_active(self.btn_mode_live, cur_stage == 0)
        self._set_btn_active(self.btn_mode_brush, cur_stage == 1)

        can_brush = (
            self._src_rgba is not None
            and not self._is_animated
            and self._avatar_style in ("sticker", "acrylic", "cutout")
            and self._auto_matting
        )
        self.btn_mode_brush.setEnabled(can_brush)
        if not can_brush and cur_stage == 1:
            self._switch_stage_mode(0)

        for bk, b in self._bg_btns.items():
            self._set_btn_active(b, bk == self.live_preview._backdrop)
        for pk, pb in self._pose_btns.items():
            self._set_btn_active(pb, pk == self.live_preview._pose)
        self._set_btn_active(self.btn_brush_keep, self.brush_canvas._brush_mode == 1)
        self._set_btn_active(self.btn_brush_erase, self.brush_canvas._brush_mode == 2)

        for sk, sb in self._style_btns.items():
            self._set_btn_active(sb, sk == self._avatar_style)
            sb.setEnabled(not self._is_animated)

        show_border = not self._is_animated and self._avatar_style in (
            "sticker",
            "acrylic",
            "crystal_orb",
            "polaroid",
        )
        self.border_wrap.setVisible(show_border)
        self.border_px_row_wrap.setVisible(
            self._avatar_style in ("sticker", "acrylic", "crystal_orb")
        )
        self.crop_wrap.setVisible(
            not self._is_animated and self._avatar_style in ("crystal_orb", "polaroid")
        )
        self.matting_card.setVisible(
            not self._is_animated and self._avatar_style in ("sticker", "acrylic", "cutout")
        )

        for hx, swb in self._swatch_btns.items():
            selected = hx.upper() == self._border_color.upper()
            ring = t["accent"] if selected else t["card_border"]
            rw = "2.5px" if selected else "1.2px"
            swb.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border: {rw} solid {ring}; border-radius: 11px; }}"
            )

        for ek, eb in self._eng_btns.items():
            self._set_btn_active(eb, ek == self._matting_engine)
            eb.setEnabled(self._auto_matting)
        self.soft_slider.setEnabled(self._auto_matting)
        self.decontam_slider.setEnabled(self._auto_matting)

        for idx, dot in enumerate(self._pal_dots):
            col = self._palette[idx] if idx < len(self._palette) else "#CBD5E1"
            dot.setStyleSheet(
                f"background-color: {col}; border: 1px solid {t['card_border']}; border-radius: 5px;"
            )

        self.apply_btn.setEnabled(
            (self._composed_pil is not None) or (self._is_animated and bool(self._source_path))
        )

    # ------------------------------------------------------------------
    # Interactive Callbacks
    # ------------------------------------------------------------------
    def _switch_stage_mode(self, idx: int) -> None:
        self.stage_stack.setCurrentIndex(idx)
        self.subtool_stack.setCurrentIndex(idx)
        self._sync_ui_states()

    def _set_backdrop(self, mode: str) -> None:
        self.live_preview.set_backdrop(mode)
        self._sync_ui_states()

    def _select_preview_pose(self, pose: PetPose) -> None:
        self.live_preview.set_pose(pose)
        self._sync_ui_states()

    def _set_brush_mode(self, mode: int) -> None:
        self.brush_canvas.set_brush_mode(mode)
        self._sync_ui_states()

    def _on_pick_file(self) -> None:
        pics_dir = Path.home() / "Pictures"
        start_dir = (
            str(Path(self._source_path).parent)
            if self._source_path and Path(self._source_path).exists()
            else (str(pics_dir) if pics_dir.exists() else str(Path.home()))
        )
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择照片或透明动图",
            start_dir,
            "图片与动图 (*.png *.jpg *.jpeg *.webp *.gif *.bmp)",
        )
        if path:
            self._load_source_file(path, initial=False)

    def _load_source_file(self, path: str, initial: bool = False) -> None:
        try:
            src_rgba, is_anim = load_image_rgba(path, max_side=1280)
        except Exception as exc:
            if not initial:
                QMessageBox.warning(self, "无法读取图片", f"打开图片失败：\n{exc}")
            return

        self._cancel_worker()
        self._source_path = path
        self._src_rgba = src_rgba
        self._is_animated = is_anim
        self._raw_alpha = None
        self._composed_pil = None
        self._has_orig_alpha = has_meaningful_alpha(src_rgba)

        fname = Path(path).name
        short = fname if len(fname) <= 22 else fname[:19] + "…"
        if is_anim:
            self.detect_badge.setText(f"{short} · 动图（保留原帧动画 + 2.5D 果冻物理）")
            self._palette = extract_accent_palette(src_rgba)
            self.live_preview.set_preview_file(path, self._live_config_dict())
            self._sync_ui_states()
            return

        if self._has_orig_alpha:
            self.detect_badge.setText(f"{short} · 已识别透明底")
            # Preserve existing alpha immediately without downloading anything!
            arr = np.asarray(src_rgba, dtype=np.uint8)
            self._raw_alpha = arr[:, :, 3].astype(np.float32) / 255.0
            self.brush_canvas.set_source(src_rgba, self._raw_alpha, reset_trimap=True)
            self.matting_status_lbl.setText("已自动保留原图透明通道，可直接切换贴纸/亚克力风格")
            self._recompose_now()
            self._sync_ui_states()
            return

        self.detect_badge.setText(f"{short} · 普通照片（智能去背）")
        if self._avatar_style in ("crystal_orb", "polaroid") or not self._auto_matting:
            self.brush_canvas.set_source(src_rgba, None, reset_trimap=True)
            self._recompose_now()
            self._sync_ui_states()
        else:
            self._start_matting_job()

    def _cancel_worker(self) -> None:
        if self._worker is not None:
            if self._worker.isRunning():
                self._worker.cancel()
                self._worker.wait(800)
            self._worker = None

    def _start_matting_job(self) -> None:
        if self._src_rgba is None or self._is_animated:
            return
        self._cancel_worker()
        eng: MattingEngineKind = self._matting_engine if self._auto_matting else "none"
        if eng == "none":
            self._raw_alpha = np.ones((self._src_rgba.height, self._src_rgba.width), dtype=np.float32)
            self.brush_canvas.set_source(self._src_rgba, self._raw_alpha, reset_trimap=True)
            self._recompose_now()
            self._sync_ui_states()
            return

        self.matting_progress_bar.setValue(0)
        self.matting_progress_bar.show()
        ready = MattingModelManager.instance().is_model_ready(eng)
        self.matting_status_lbl.setText(
            "正在本地智能抠图..." if ready else "首次使用，正在自动缓存轻量抠图模型..."
        )
        self.apply_btn.setEnabled(False)

        worker = _MattingWorker(
            self._src_rgba,
            engine=eng,
            preserve_existing_alpha=self._has_orig_alpha,
            parent=self,
        )
        worker.progress.connect(self._on_matting_progress)
        worker.finished_ok.connect(self._on_matting_finished)
        worker.failed.connect(self._on_matting_failed)
        self._worker = worker
        worker.start()

    def _on_matting_progress(self, frac: float, msg: str) -> None:
        self.matting_progress_bar.setValue(max(0, min(100, int(round(frac * 100)))))
        self.matting_status_lbl.setText(msg)

    def _on_matting_finished(self, raw_alpha: object, actual_engine: str) -> None:
        self.matting_progress_bar.hide()
        if not isinstance(raw_alpha, np.ndarray):
            return
        self._raw_alpha = raw_alpha
        if actual_engine == "grabcut_fallback":
            self.matting_status_lbl.setText("网络暂不可达，已自动使用本地离线 GrabCut 完成抠图（可用画笔精修）")
        elif actual_engine == "keep_alpha":
            self.matting_status_lbl.setText("已保留原图透明背景")
        else:
            self.matting_status_lbl.setText(f"抠图完成（{actual_engine}）· 可切换「精修抠图画笔」微调发丝细节")
        self.brush_canvas.set_source(self._src_rgba, self._raw_alpha, reset_trimap=True)
        self._recompose_now()
        self._sync_ui_states()

    def _on_matting_failed(self, err: str) -> None:
        self.matting_progress_bar.hide()
        self.matting_status_lbl.setText(f"抠图遇到问题：{err}")
        self._sync_ui_states()

    def _on_style_selected(self, style: AvatarPackagingStyle) -> None:
        self._avatar_style = style
        self._sync_ui_states()
        if (
            self._src_rgba is not None
            and not self._is_animated
            and style in ("sticker", "acrylic", "cutout")
            and self._auto_matting
            and self._raw_alpha is None
        ):
            self._start_matting_job()
        else:
            self._schedule_recompose()

    def _on_border_px_changed(self, val: int) -> None:
        self._border_px = int(val)
        self.border_val_lbl.setText(f"{val}px")
        self._schedule_recompose()

    def _on_border_color_selected(self, hx: str) -> None:
        self._border_color = hx
        self._sync_ui_states()
        self._schedule_recompose()

    def _on_crop_changed(self) -> None:
        self._crop_zoom = self.zoom_slider.value() / 100.0
        self._crop_dx = self.dx_slider.value() / 100.0
        self._crop_dy = self.dy_slider.value() / 100.0
        self.zoom_lbl.setText(f"{self.zoom_slider.value()}%")
        self.dx_lbl.setText(str(self.dx_slider.value()))
        self.dy_lbl.setText(str(self.dy_slider.value()))
        self._schedule_recompose()

    def _on_auto_matting_toggled(self, checked: bool) -> None:
        self._auto_matting = checked
        self._sync_ui_states()
        if self._src_rgba is not None and not self._is_animated:
            if checked:
                self._start_matting_job()
            else:
                self._raw_alpha = np.ones((self._src_rgba.height, self._src_rgba.width), dtype=np.float32)
                self._recompose_now()

    def _on_engine_selected(self, eng: MattingEngineKind) -> None:
        self._matting_engine = eng
        self._sync_ui_states()
        if self._src_rgba is not None and not self._is_animated and self._auto_matting:
            # Force re-run even if original alpha existed only when user explicitly switches engine
            self._has_orig_alpha = False
            self._start_matting_job()

    def _on_matting_tune_changed(self) -> None:
        self._edge_softness = self.soft_slider.value() / 100.0
        self._decontaminate = self.decontam_slider.value() / 100.0
        self.soft_lbl.setText(f"{self.soft_slider.value()}%")
        self.decontam_lbl.setText(f"{self.decontam_slider.value()}%")
        self._schedule_recompose()

    def _on_motion_changed(self) -> None:
        self._jelly_strength = self.jelly_slider.value() / 100.0
        self.jelly_lbl.setText(f"{self.jelly_slider.value()}%")
        self._enable_3d_tilt = self.tilt_sw.isChecked()
        self._auto_palette = self.pal_sw.isChecked()
        self.live_preview.update_live_config(self._live_config_dict())

    def _schedule_recompose(self) -> None:
        self._recompose_timer.start()

    def _recompose_now(self) -> None:
        if self._src_rgba is None or self._is_animated:
            return
        res = compose_packaged_avatar(
            self._src_rgba,
            raw_alpha=self._raw_alpha,
            style=self._avatar_style,
            border_px=self._border_px,
            border_color=self._border_color,
            edge_softness=self._edge_softness,
            decontaminate=self._decontaminate,
            user_trimap=self.brush_canvas.trimap if self._auto_matting else None,
            crop_zoom=self._crop_zoom,
            crop_dx=self._crop_dx,
            crop_dy=self._crop_dy,
            apply_guided=self._auto_matting and not self._has_orig_alpha,
        )
        self._composed_pil = res.image
        self._palette = list(res.palette)
        qimg = _pil_to_qimage(res.image)
        self.live_preview.set_preview_qimage(qimg, self._live_config_dict())
        self._sync_ui_states()

    def _on_apply(self) -> None:
        s = self.state.settings
        if self._is_animated and self._source_path:
            s.custom_skin_path = self._source_path
        elif self._composed_pil is not None:
            out_path = get_custom_avatars_dir() / "active_avatar.png"
            self._composed_pil.save(out_path, format="PNG")
            s.custom_skin_path = str(out_path)
        else:
            QMessageBox.information(self, "提示", "请先导入一张照片或动图。")
            return

        s.custom_source_path = self._source_path
        s.custom_avatar_style = self._avatar_style
        s.custom_matting_engine = self._matting_engine if self._auto_matting else "none"
        s.custom_border_px = self._border_px
        s.custom_border_color = self._border_color
        s.custom_edge_softness = self._edge_softness
        s.custom_decontaminate = self._decontaminate
        s.custom_jelly_strength = self._jelly_strength
        s.custom_enable_3d_tilt = self._enable_3d_tilt
        s.custom_auto_palette = self._auto_palette
        s.custom_palette = list(self._palette)
        s.custom_crop_zoom = self._crop_zoom
        s.custom_crop_dx = self._crop_dx
        s.custom_crop_dy = self._crop_dy
        new_name = self.pet_name_edit.text().strip()
        if new_name:
            s.pet_name = new_name
        s.pet_style = "custom"
        self.state.save()
        self.accept()

    # ------------------------------------------------------------------
    # Frameless Window Painting & Dragging
    # ------------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        _paint_dialog_shadow(painter, QRectF(self.shell.geometry()), 16.0, self._theme)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 68:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def closeEvent(self, event) -> None:
        self._cancel_worker()
        self.live_preview.stop_timer()
        super().closeEvent(event)

    def done(self, result: int) -> None:
        self._cancel_worker()
        self.live_preview.stop_timer()
        super().done(result)
