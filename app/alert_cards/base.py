"""Shared contract, palette specs, and studio-lit 3D clay card renderer for PetClock alert cards.

Every exercise card displays a studio-lit 3D soft-matte clay figurine illustration loaded from
`assets/alert_cards/<exercise_id>.jpg` (resolved via `app.models.get_app_root()` so PyInstaller
bundles and dev runs share the exact same path). When an image is unavailable on disk, a calm
pastel studio gradient fallback is painted so the UI always stays graceful.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
    QRadialGradient,
)

from ..models import get_app_root

# Canonical full-bleed hero stage dimensions (matches 720×440 clay asset aspect ~1.636)
STAGE_WIDTH = 246
STAGE_HEIGHT = 154
STAGE_RADIUS = 19.0

# Exact 1-to-1 ownership map for all 18 seated exercises in app/exercises.py
LOWER_CARD_IDS: tuple[str, ...] = (
    "ankle_pump",
    "heel_raise",
    "ankle_circle",
    "leg_extend",
    "knee_march",
)
NECK_CARD_IDS: tuple[str, ...] = (
    "neck_tilt",
    "chin_tuck",
    "shoulder_roll",
    "shoulder_shrug",
)
BACK_CARD_IDS: tuple[str, ...] = (
    "glute_squeeze",
    "chest_open",
    "seated_twist",
    "seated_cat_cow",
)
UPPER_CARD_IDS: tuple[str, ...] = (
    "wrist_shake",
    "finger_spread",
    "overhead_reach",
    "belly_breath",
    "eye_track",
)

ALL_CARD_IDS: tuple[str, ...] = (
    *LOWER_CARD_IDS,
    *NECK_CARD_IDS,
    *BACK_CARD_IDS,
    *UPPER_CARD_IDS,
)

CARD_MODULE_MAP: dict[str, tuple[str, ...]] = {
    "lower": LOWER_CARD_IDS,
    "neck": NECK_CARD_IDS,
    "back": BACK_CARD_IDS,
    "upper": UPPER_CARD_IDS,
}

# Lightweight mtime-aware pixmap cache (never permanently caches missing files)
_PIXMAP_CACHE: dict[str, tuple[float, QPixmap]] = {}


# ---------------------------------------------------------------------------
# Color & math helpers
# ---------------------------------------------------------------------------


def qc(color: QColor | str, alpha: float = 1.0) -> QColor:
    """Build a QColor from hex string or QColor with clamped 0..1 alpha multiplier."""
    c = QColor(color) if isinstance(color, str) else QColor(color)
    a = max(0.0, min(1.0, float(alpha)))
    c.setAlphaF(c.alphaF() * a)
    return c


def mix_color(
    c1: QColor | str,
    c2: QColor | str,
    ratio: float,
    alpha: float | None = None,
) -> QColor:
    """Linearly interpolate between `c1` and `c2` by clamped `ratio` (0..1)."""
    a = QColor(c1) if isinstance(c1, str) else c1
    b = QColor(c2) if isinstance(c2, str) else c2
    u = max(0.0, min(1.0, float(ratio)))
    out = QColor.fromRgbF(
        a.redF() + (b.redF() - a.redF()) * u,
        a.greenF() + (b.greenF() - a.greenF()) * u,
        a.blueF() + (b.blueF() - a.blueF()) * u,
        a.alphaF() + (b.alphaF() - a.alphaF()) * u,
    )
    if alpha is not None:
        out.setAlphaF(max(0.0, min(1.0, float(alpha))))
    return out


def lighten(color: QColor | str, amount: float = 0.2) -> QColor:
    return mix_color(color, "#FFFFFF", amount)


def darken(color: QColor | str, amount: float = 0.2) -> QColor:
    return mix_color(color, "#141826", amount)


def rounded_top_rect_path(rect: QRectF, radius: float) -> QPainterPath:
    """Build a path rounded ONLY on the top-left and top-right corners."""
    r = max(0.0, min(float(radius), rect.width() * 0.5, rect.height() * 0.5))
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    p = QPainterPath()
    if r <= 0.01:
        p.addRect(rect)
        return p
    p.moveTo(x0, y1)
    p.lineTo(x0, y0 + r)
    p.quadTo(x0, y0, x0 + r, y0)
    p.lineTo(x1 - r, y0)
    p.quadTo(x1, y0, x1, y0 + r)
    p.lineTo(x1, y1)
    p.closeSubpath()
    return p


# ---------------------------------------------------------------------------
# Public asset loader & cache
# ---------------------------------------------------------------------------


def alert_card_image_path(exercise_id: str) -> Path:
    """Return the resolved path to `assets/alert_cards/<exercise_id>.jpg`."""
    eid = (exercise_id or "").strip()
    return get_app_root() / "assets" / "alert_cards" / f"{eid}.jpg"


def load_alert_card_pixmap(exercise_id: str) -> QPixmap | None:
    """Load and cache the studio clay pixmap for `exercise_id`, or `None` if absent."""
    eid = (exercise_id or "").strip()
    if not eid:
        return None
    path = alert_card_image_path(eid)
    if not path.is_file():
        return None
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None

    cached = _PIXMAP_CACHE.get(eid)
    if cached is not None and cached[0] == mtime and not cached[1].isNull():
        return cached[1]

    pm = QPixmap(str(path))
    if pm.isNull():
        return None
    _PIXMAP_CACHE[eid] = (mtime, pm)
    return pm


def clear_pixmap_cache() -> None:
    """Clear cached clay illustration pixmaps (useful for tests/hot-reload)."""
    _PIXMAP_CACHE.clear()


# ---------------------------------------------------------------------------
# Public contract dataclasses & ABC
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExerciseCardSpec:
    """Immutable metadata and refined muted palette for one exercise alert card."""

    exercise_id: str
    category: str
    accent_hex: str
    accent2_hex: str
    bg_light_hex: str
    bg_dark_hex: str
    ink_light_hex: str
    ink_dark_hex: str
    title_short: str
    duration_sec: int
    stealth: bool = False

    def accent(self, alpha: float = 1.0) -> QColor:
        return qc(self.accent_hex, alpha)

    def accent2(self, alpha: float = 1.0) -> QColor:
        return qc(self.accent2_hex, alpha)

    def bg(self, is_dark: bool, alpha: float = 1.0) -> QColor:
        return qc(self.bg_dark_hex if is_dark else self.bg_light_hex, alpha)

    def ink(self, is_dark: bool, alpha: float = 1.0) -> QColor:
        return qc(self.ink_dark_hex if is_dark else self.ink_light_hex, alpha)


@dataclass
class ExerciseCardState:
    """Per-frame animation and theme context passed to `paint_stage`."""

    t: float = 0.0
    progress: float = 0.0
    is_dark: bool = False
    is_hovered: bool = False
    dpr: float = 1.0


class BaseExerciseCardRenderer(ABC):
    """Abstract base class for every exercise reminder hero illustration renderer."""

    spec: ExerciseCardSpec

    @abstractmethod
    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        """Paint the full rounded stage clipped cleanly inside `rect`."""

    def render_clipped(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
        radius: float = STAGE_RADIUS,
        *,
        top_only: bool = False,
        bottom_fade_color: QColor | str | None = None,
        bottom_fade_px: float = 0.0,
    ) -> None:
        """Paint this card clipped with full rounding or top-only full-bleed corners."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if top_only:
            clip = rounded_top_rect_path(rect, radius)
        else:
            clip = QPainterPath()
            clip.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        self._paint_artwork(painter, rect, state)
        if bottom_fade_color is not None and bottom_fade_px > 0.5:
            self._paint_bottom_scrim(painter, rect, qc(bottom_fade_color), bottom_fade_px)
        painter.restore()

    def _paint_artwork(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        self.paint_stage(painter, rect, state)

    @staticmethod
    def _paint_bottom_scrim(
        painter: QPainter,
        rect: QRectF,
        fade_col: QColor,
        height_px: float,
    ) -> None:
        h = min(float(height_px), rect.height() * 0.65)
        y0 = rect.bottom() - h
        grad = QLinearGradient(0.0, y0, 0.0, rect.bottom())
        c0 = QColor(fade_col)
        c0.setAlphaF(0.0)
        c1 = QColor(fade_col)
        c1.setAlphaF(0.18)
        c2 = QColor(fade_col)
        c2.setAlphaF(0.58)
        c3 = QColor(fade_col)
        c3.setAlphaF(0.92)
        c4 = QColor(fade_col)
        c4.setAlphaF(1.0)
        grad.setColorAt(0.0, c0)
        grad.setColorAt(0.32, c1)
        grad.setColorAt(0.64, c2)
        grad.setColorAt(0.88, c3)
        grad.setColorAt(1.0, c4)
        painter.fillRect(QRectF(rect.left(), y0, rect.width(), h + 1.0), QBrush(grad))


class ClayImageCardRenderer(BaseExerciseCardRenderer):
    """Studio-lit 3D matte clay illustration renderer with silky breathing motion & dark glaze."""

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        clip = QPainterPath()
        clip.addRoundedRect(rect, STAGE_RADIUS, STAGE_RADIUS)
        painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        self._paint_artwork(painter, rect, state)
        painter.restore()

    def _paint_artwork(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = float(state.t)
        pm = load_alert_card_pixmap(self.spec.exercise_id)

        if pm is not None and not pm.isNull():
            # Soft ambient breathing zoom (1.015 ↔ 1.032) + subtle vertical float (±1.1px)
            # Starting above 1.015 guarantees zero blank edge gap while preserving wide margins!
            breathe = 0.5 - 0.5 * math.cos(2.0 * math.pi * (t / 6.2))
            hover_zoom = 0.020 if state.is_hovered else 0.0
            zoom = 1.015 + 0.017 * breathe + hover_zoom
            float_y = -1.1 * math.sin(2.0 * math.pi * (t / 5.4))

            base_scale = max(
                rect.width() / max(1.0, float(pm.width())),
                rect.height() / max(1.0, float(pm.height())),
            )
            eff_scale = base_scale * zoom
            draw_w = float(pm.width()) * eff_scale
            draw_h = float(pm.height()) * eff_scale
            dx = rect.center().x() - draw_w * 0.5
            dy = rect.center().y() - draw_h * 0.5 + float_y
            # Clamp cleanly so image always covers 100% of rect
            dx = min(rect.left(), max(rect.right() - draw_w, dx))
            dy = min(rect.top(), max(rect.bottom() - draw_h, dy))

            painter.drawPixmap(
                QRectF(dx, dy, draw_w, draw_h),
                pm,
                QRectF(0.0, 0.0, float(pm.width()), float(pm.height())),
            )

            if is_dark:
                # Cozy warm-obsidian glaze so pastel clay art glows softly at night
                painter.fillRect(rect, QBrush(QColor(14, 17, 24, 92)))
                vig = QRadialGradient(
                    rect.center(),
                    max(rect.width(), rect.height()) * 0.72,
                )
                vig.setColorAt(0.0, QColor(14, 17, 24, 0))
                vig.setColorAt(0.68, QColor(14, 17, 24, 24))
                vig.setColorAt(1.0, QColor(10, 12, 18, 96))
                painter.fillRect(rect, QBrush(vig))
            else:
                # Whisper top scrim for effortless frosted-overlay contrast + gentle corner warmth
                top_scrim = QLinearGradient(0.0, rect.top(), 0.0, rect.top() + 34.0)
                top_scrim.setColorAt(0.0, QColor(18, 22, 30, 26))
                top_scrim.setColorAt(1.0, QColor(18, 22, 30, 0))
                painter.fillRect(
                    QRectF(rect.left(), rect.top(), rect.width(), 34.0),
                    QBrush(top_scrim),
                )
                vig = QRadialGradient(
                    rect.center(),
                    max(rect.width(), rect.height()) * 0.78,
                )
                vig.setColorAt(0.0, QColor(0, 0, 0, 0))
                vig.setColorAt(0.76, QColor(0, 0, 0, 0))
                vig.setColorAt(1.0, QColor(24, 20, 18, 20))
                painter.fillRect(rect, QBrush(vig))
        else:
            self._paint_soft_fallback(painter, rect, state)

        # Diagonal studio light shimmer sweep (crisp on hover, subtle whisper at rest)
        self._paint_studio_shimmer(painter, rect, state)

    def _paint_soft_fallback(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        base = self.spec.bg(is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()

        c_top = lighten(base, 0.06 if is_dark else 0.36)
        c_bot = mix_color(base, accent2, 0.18 if is_dark else 0.14)
        lin = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        lin.setColorAt(0.0, c_top)
        lin.setColorAt(1.0, c_bot)
        painter.fillRect(rect, QBrush(lin))

        # Soft matte clay-like studio key-light orb breathing slowly
        pulse = 1.0 + 0.07 * math.sin(2.0 * math.pi * (state.t / 4.8))
        cx = rect.center().x()
        cy = rect.top() + rect.height() * 0.46
        rad = min(rect.width(), rect.height()) * 0.42 * pulse
        rg = QRadialGradient(QPointF(cx, cy), rad)
        rg.setColorAt(0.0, qc(accent, 0.30 if is_dark else 0.24))
        rg.setColorAt(0.55, qc(accent2, 0.12 if is_dark else 0.10))
        rg.setColorAt(1.0, qc(accent2, 0.0))
        painter.fillRect(rect, QBrush(rg))

        # Minimal soft matte pearl sphere placeholder (zero stick-figure clutter)
        orb_r = 21.0 + 1.8 * math.sin(2.0 * math.pi * (state.t / 4.8))
        sphere_cx = cx - orb_r * 0.28
        sphere_cy = cy - orb_r * 0.30
        sg = QRadialGradient(QPointF(sphere_cx, sphere_cy), orb_r * 1.45)
        if is_dark:
            sg.setColorAt(0.0, lighten(accent, 0.42))
            sg.setColorAt(0.65, mix_color(accent, "#262B38", 0.35))
            sg.setColorAt(1.0, mix_color(accent, "#151822", 0.72))
        else:
            sg.setColorAt(0.0, QColor("#FFFFFF"))
            sg.setColorAt(0.55, lighten(accent, 0.56))
            sg.setColorAt(1.0, mix_color(accent, accent2, 0.40))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(sg))
        painter.drawEllipse(QPointF(cx, cy), orb_r, orb_r)

    @staticmethod
    def _paint_studio_shimmer(
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        if not state.is_hovered:
            return
        # Graceful diagonal studio sheen sweeping left -> right on hover
        u = (state.t / 2.6) % 1.0
        span = rect.width() * 1.65
        sx = rect.left() - rect.width() * 0.42 + u * span
        bw = rect.width() * 0.36
        painter.save()
        painter.translate(sx, rect.top() - 20.0)
        painter.rotate(18.0)
        sh = QLinearGradient(0.0, 0.0, bw, 0.0)
        peak_a = 34 if state.is_dark else 52
        sh.setColorAt(0.0, QColor(255, 255, 255, 0))
        sh.setColorAt(0.5, QColor(255, 255, 255, peak_a))
        sh.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(QRectF(0.0, 0.0, bw, rect.height() + 90.0), QBrush(sh))
        painter.restore()


__all__ = [
    "STAGE_WIDTH",
    "STAGE_HEIGHT",
    "STAGE_RADIUS",
    "LOWER_CARD_IDS",
    "NECK_CARD_IDS",
    "BACK_CARD_IDS",
    "UPPER_CARD_IDS",
    "ALL_CARD_IDS",
    "CARD_MODULE_MAP",
    "ExerciseCardSpec",
    "ExerciseCardState",
    "BaseExerciseCardRenderer",
    "ClayImageCardRenderer",
    "alert_card_image_path",
    "load_alert_card_pixmap",
    "clear_pixmap_cache",
    "rounded_top_rect_path",
    "qc",
    "mix_color",
    "lighten",
    "darken",
]
