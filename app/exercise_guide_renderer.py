"""60 FPS GPU-accelerated 3D Studio Exercise Demonstration Engine.

Drop-in replacement for the legacy 2D FK renderer, powered by:
- ModernGL 3.3 Core offscreen 4x MSAA PBR studio renderer (`app.studio3d.renderer_gl`)
- Pure-NumPy glTF 2.0 rigged MakeHuman athlete (`assets/models/athlete.glb`, 53 joints)
- Analytical 2-Bone IK + character-space FK + real-time emissive muscle highlights
- Procedural studio cyclorama, armless ergonomic office chair, 3D motion ribbons & firefly orb
- Organic biomechanical choreography for all 18 seated circulation exercises
"""

from __future__ import annotations

from typing import Literal

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from .exercises import EXERCISE_CATEGORY_COLORS, SeatedExercise
from .studio3d.choreography import THUMB_SIGNATURE, evaluate_exercise_pose
from .studio3d.glb_loader import SpringPoseState
from .studio3d.pose_types import clamp
from .studio3d.renderer_gl import Studio3DRenderer
from .theme import normalize_theme

DetailLevel = Literal["full", "compact", "thumb"]

# Kept for backwards compatibility with any external references
RIG_W = 320.0
RIG_H = 220.0

_THUMB_CACHE: dict[tuple[str, int, str], QPixmap] = {}


def _alpha_color(color: QColor, alpha: int) -> QColor:
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


class ExerciseGuideRenderer:
    """Renders 60 FPS Apple Fitness+ / Keep style 3D demonstrations for all 18 exercises."""

    def __init__(self) -> None:
        self._springs: dict[str, SpringPoseState] = {}
        self._phase_history: dict[str, tuple[str, str, str]] = {}  # detail -> (ex_id, cur_phase, prev_phase)

    def _get_spring(self, detail_level: DetailLevel) -> SpringPoseState:
        sp = self._springs.get(detail_level)
        if sp is None:
            sp = SpringPoseState()
            self._springs[detail_level] = sp
        return sp

    def _track_prev_phase(
        self,
        detail_level: DetailLevel,
        ex_id: str,
        step_phase: str,
        is_live: bool,
    ) -> str:
        if not is_live:
            return ""
        rec = self._phase_history.get(detail_level)
        if rec is None or rec[0] != ex_id:
            self._phase_history[detail_level] = (ex_id, step_phase, "")
            return ""
        _, last_cur, last_prev = rec
        if last_cur != step_phase:
            self._phase_history[detail_level] = (ex_id, step_phase, last_cur)
            return last_cur
        return last_prev

    # ------------------------------------------------------------------
    # Public Render Entry (100% Backwards-Compatible Signature)
    # ------------------------------------------------------------------
    def render(
        self,
        painter: QPainter,
        rect: QRectF,
        exercise: SeatedExercise,
        step_phase: str,
        step_progress: float,
        t: float = 0.0,
        theme: str = "light",
        paused: bool = False,
        frozen: bool = False,
        detail_level: DetailLevel = "full",
        draw_backdrop: bool = True,
    ) -> None:
        if rect.width() < 2.0 or rect.height() < 2.0:
            return

        norm_theme = normalize_theme(theme)
        is_dark = norm_theme == "dark"
        accent_hex = EXERCISE_CATEGORY_COLORS.get(exercise.category, "#10B981")
        p = clamp(float(step_progress), 0.0, 1.0)
        is_live = (not paused) and (not frozen) and (detail_level != "thumb")
        live_t = float(t) if is_live else 0.0

        prev_phase = self._track_prev_phase(detail_level, exercise.id, step_phase, is_live)
        raw_pose = evaluate_exercise_pose(
            exercise,
            step_phase,
            p,
            live_t,
            is_live,
            prev_phase=prev_phase,
        )
        spring = self._get_spring(detail_level)
        pose = spring.update(
            exercise.id,
            raw_pose,
            live_t,
            is_live=is_live,
            frozen=frozen,
            detail_level=detail_level,
        )

        # Determine crisp physical render dimensions (HiDPI aware, clamped inside Studio3DRenderer)
        dpr = 1.0
        dev = painter.device()
        if dev is not None:
            try:
                dpr = max(1.0, min(2.0, float(dev.devicePixelRatioF())))
            except Exception:
                dpr = 1.0
        if detail_level == "thumb":
            dpr = 1.0  # thumbnail QImage is already 2x pixel-sized

        rw = max(32, int(round(rect.width() * dpr)))
        rh = max(32, int(round(rect.height() * dpr)))

        img = Studio3DRenderer.instance().render_frame(
            pose=pose,
            width=rw,
            height=rh,
            theme=norm_theme,
            accent_hex=accent_hex,
            detail_level=detail_level,
        )

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rad = 12.0 if detail_level == "full" else (8.0 if detail_level == "compact" else 6.0)
        clip = QPainterPath()
        clip.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
        painter.setClipPath(clip)

        painter.drawImage(rect, img)

        # Minimal crisp studio overlays (no cluttered 2D callout boxes)
        if detail_level == "full":
            if exercise.mirror_mode:
                self._draw_corner_pill(
                    painter,
                    rect,
                    "镜面",
                    QColor(accent_hex),
                    is_dark=is_dark,
                    align_right=False,
                )
            if frozen:
                self._draw_corner_pill(
                    painter,
                    rect,
                    "定格",
                    QColor("#F59E0B"),
                    is_dark=is_dark,
                    align_right=True,
                )
            if exercise.anim_id == "ex_eye_track" and (step_phase == "close" or pose.scene_dim > 0.18):
                cap_alpha = int(clamp(max(pose.scene_dim * 2.1, 1.0 if step_phase == "close" else 0.0), 0.0, 1.0) * 235)
                if cap_alpha > 12:
                    self._draw_calm_caption(
                        painter,
                        rect,
                        "闭眼放松 · 听提示睁眼",
                        is_dark=is_dark,
                        alpha=cap_alpha,
                    )

        # Subtle crisp studio card hairline border
        if draw_backdrop:
            painter.setClipping(False)
            border_c = QColor(148, 163, 184, 42 if is_dark else 72)
            painter.setPen(QPen(border_c, 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)

        painter.restore()

    # ------------------------------------------------------------------
    # Minimal Frosted Studio Badges
    # ------------------------------------------------------------------
    @staticmethod
    def _draw_corner_pill(
        painter: QPainter,
        rect: QRectF,
        text: str,
        accent: QColor,
        is_dark: bool,
        align_right: bool = False,
    ) -> None:
        font = QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        tw = fm.horizontalAdvance(text)
        pw = tw + 22.0
        ph = 21.0
        px = (rect.right() - pw - 9.0) if align_right else (rect.left() + 9.0)
        py = rect.top() + 9.0
        pr = QRectF(px, py, pw, ph)

        bg = QColor(15, 23, 42, 182) if is_dark else QColor(255, 255, 255, 212)
        border = _alpha_color(accent, 115 if is_dark else 90)
        text_c = QColor("#E2E8F0") if is_dark else QColor("#1E293B")

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(pr, ph * 0.5, ph * 0.5)

        # Small category accent dot
        dot_x = px + 8.5
        dot_y = py + ph * 0.5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(accent))
        painter.drawEllipse(QRectF(dot_x - 2.6, dot_y - 2.6, 5.2, 5.2))

        painter.setPen(text_c)
        painter.drawText(
            QRectF(px + 14.0, py, pw - 18.0, ph),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            text,
        )

    @staticmethod
    def _draw_calm_caption(
        painter: QPainter,
        rect: QRectF,
        text: str,
        is_dark: bool,
        alpha: int,
    ) -> None:
        font = QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        tw = fm.horizontalAdvance(text)
        pw = min(rect.width() - 24.0, tw + 28.0)
        ph = 26.0
        px = rect.center().x() - pw * 0.5
        py = rect.bottom() - ph - 12.0
        pr = QRectF(px, py, pw, ph)

        bg = QColor(15, 23, 42, int(alpha * 0.68))
        fg = QColor(241, 245, 249, alpha)
        painter.setPen(QPen(QColor(148, 163, 184, int(alpha * 0.28)), 1.0))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(pr, ph * 0.5, ph * 0.5)
        painter.setPen(fg)
        painter.drawText(pr, Qt.AlignmentFlag.AlignCenter, text)


_SHARED_GUIDE_RENDERER = ExerciseGuideRenderer()


def render_exercise_thumbnail(
    exercise: SeatedExercise,
    size: int = 40,
    theme: str = "light",
) -> QPixmap:
    """Render and cache a crisp 2x HiDPI 3D pose thumbnail for an exercise card."""
    norm = normalize_theme(theme)
    key = (exercise.id, int(size), norm)
    cached = _THUMB_CACHE.get(key)
    if cached is not None:
        return cached

    px = max(16, int(size)) * 2
    img = QImage(px, px, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    phase, prog = THUMB_SIGNATURE.get(
        exercise.anim_id,
        (exercise.cycle_steps[0].anim_phase, 0.72),
    )
    _SHARED_GUIDE_RENDERER.render(
        painter,
        QRectF(0.0, 0.0, float(px), float(px)),
        exercise=exercise,
        step_phase=phase,
        step_progress=prog,
        t=0.0,
        theme=norm,
        paused=False,
        frozen=True,
        detail_level="thumb",
        draw_backdrop=True,
    )
    painter.end()

    pix = QPixmap.fromImage(img)
    pix.setDevicePixelRatio(2.0)
    _THUMB_CACHE[key] = pix
    return pix


# Backwards-compatible alias
make_exercise_thumbnail = render_exercise_thumbnail
