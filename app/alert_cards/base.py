"""Shared contract, palette specs, easing, and QPainter helpers for bespoke exercise alert cards.

Every card renders a purely visual, silky-animated vector scene designed for a canonical
208×116 logical-px rounded stage (`STAGE_WIDTH × STAGE_HEIGHT`), crisp at 1× and 2× DPR in
both Light and Dark themes. Keep the stage text-free (at most tiny symbolic marks like
`4·2·6`, `W`, or `∞` when inherent to the exercise).
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

# Canonical logical stage dimensions (208 × 116)
STAGE_WIDTH = 208
STAGE_HEIGHT = 116
STAGE_RADIUS = 14.0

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


# ---------------------------------------------------------------------------
# Public contract dataclasses & ABC
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExerciseCardSpec:
    """Immutable visual metadata and light/dark palette for one exercise card."""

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

    t: float = 0.0  # Continuous ambient loop time in seconds
    progress: float = 0.0  # Optional 0..1 normalized repetition progress
    is_dark: bool = False
    is_hovered: bool = False
    dpr: float = 1.0


class BaseExerciseCardRenderer(ABC):
    """Abstract base class for each bespoke animated exercise reminder illustration."""

    spec: ExerciseCardSpec

    @abstractmethod
    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        """Render the complete animated illustration clipped inside `rect`.

        Implementations should paint a rich theme-aware backdrop (`draw_stage_backdrop`)
        and scale vector artwork cleanly inside `rect` (canonical design space: 208×116).
        Do NOT draw paragraphs or duplicate the exercise title text inside the stage.
        """

    def render_clipped(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
        radius: float = STAGE_RADIUS,
    ) -> None:
        """Paint this card cleanly clipped to a rounded rect of radius `radius`."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        self.paint_stage(painter, rect, state)
        painter.restore()


# ---------------------------------------------------------------------------
# Color & math/easing utilities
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
    """Blend `color` toward crisp warm-white by `amount` (0..1)."""
    return mix_color(color, "#FFFFFF", amount)


def darken(color: QColor | str, amount: float = 0.2) -> QColor:
    """Blend `color` toward deep slate-indigo ink by `amount` (0..1)."""
    return mix_color(color, "#141826", amount)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def smoothstep(x: float) -> float:
    u = clamp01(x)
    return u * u * (3.0 - 2.0 * u)


def smootherstep(x: float) -> float:
    u = clamp01(x)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def ease_in_out(x: float) -> float:
    u = clamp01(x)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def ease_out_back(x: float, overshoot: float = 1.45) -> float:
    u = clamp01(x) - 1.0
    return 1.0 + (overshoot + 1.0) * u * u * u + overshoot * u * u


def cycle_phase(t: float, period: float, phase: float = 0.0) -> float:
    """Normalized periodic phase in [0, 1)."""
    p = max(0.05, float(period))
    return ((float(t) / p) + float(phase)) % 1.0


def osc(t: float, period: float, phase: float = 0.0) -> float:
    """Smooth sinusoidal oscillation in [-1, 1]."""
    return math.sin(2.0 * math.pi * cycle_phase(t, period, phase))


def ping_pong(t: float, period: float, phase: float = 0.0) -> float:
    """Smooth ease-in-out oscillation between 0 and 1."""
    return 0.5 - 0.5 * math.cos(2.0 * math.pi * cycle_phase(t, period, phase))


def ink_pen(
    color: QColor | str,
    width: float = 2.0,
    style: Qt.PenStyle = Qt.PenStyle.SolidLine,
    alpha: float = 1.0,
) -> QPen:
    """Round-cap, round-join pen for soft, crisp vector illustration outlines."""
    pen = QPen(qc(color, alpha), float(width), style)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


# ---------------------------------------------------------------------------
# Coordinate & backdrop helpers
# ---------------------------------------------------------------------------


@contextmanager
def stage_space(
    painter: QPainter,
    rect: QRectF,
    design_w: float = float(STAGE_WIDTH),
    design_h: float = float(STAGE_HEIGHT),
    *,
    clip_radius: float | None = STAGE_RADIUS,
) -> Iterator[None]:
    """Map canonical 208×116 drawing coordinates uniformly & centered into `rect`."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if clip_radius is not None:
        clip = QPainterPath()
        clip.addRoundedRect(rect, clip_radius, clip_radius)
        painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
    scale = min(rect.width() / design_w, rect.height() / design_h)
    ox = rect.left() + (rect.width() - design_w * scale) * 0.5
    oy = rect.top() + (rect.height() - design_h * scale) * 0.5
    painter.translate(ox, oy)
    painter.scale(scale, scale)
    try:
        yield
    finally:
        painter.restore()


def draw_stage_backdrop(
    painter: QPainter,
    rect: QRectF,
    spec: ExerciseCardSpec,
    state: ExerciseCardState,
    *,
    top_color: QColor | str | None = None,
    bot_color: QColor | str | None = None,
    glow_center: tuple[float, float] = (0.5, 0.44),
    glow_radius: float = 0.68,
    glow_alpha: float | None = None,
    show_grid: bool = False,
    show_horizon: bool = False,
    horizon_y: float = 0.78,
    radius: float = STAGE_RADIUS,
) -> None:
    """Paint a rich layered gradient backdrop, luminous aura, subtle floor, and inner rim."""
    is_dark = state.is_dark
    base_bg = spec.bg(is_dark)
    accent = spec.accent()
    accent2 = spec.accent2()

    if top_color is not None:
        c_top = qc(top_color)
    else:
        c_top = lighten(base_bg, 0.08 if is_dark else 0.34)
    if bot_color is not None:
        c_bot = qc(bot_color)
    else:
        c_bot = mix_color(base_bg, accent2, 0.16 if is_dark else 0.10)

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    clip = QPainterPath()
    clip.addRoundedRect(rect, radius, radius)
    painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)

    # 1. Base vertical-diagonal gradient
    lin = QLinearGradient(rect.left(), rect.top(), rect.right() * 0.85, rect.bottom())
    lin.setColorAt(0.0, c_top)
    lin.setColorAt(1.0, c_bot)
    painter.fillRect(rect, QBrush(lin))

    # 2. Primary luminous radial aura (subtle breathing pulse on state.t)
    pulse = 1.0 + 0.045 * osc(state.t, 4.4)
    gcx = rect.left() + rect.width() * glow_center[0]
    gcy = rect.top() + rect.height() * glow_center[1]
    grad_r = max(rect.width(), rect.height()) * glow_radius * pulse
    g_alpha = (
        glow_alpha
        if glow_alpha is not None
        else (0.28 if is_dark else 0.24)
    )
    if state.is_hovered:
        g_alpha = min(0.45, g_alpha + 0.06)
    rg = QRadialGradient(QPointF(gcx, gcy), grad_r)
    rg.setColorAt(0.0, qc(accent, g_alpha))
    rg.setColorAt(0.55, qc(accent2, g_alpha * 0.38))
    rg.setColorAt(1.0, qc(accent2, 0.0))
    painter.fillRect(rect, QBrush(rg))

    # 3. Secondary soft diagonal accent wash for depth
    sec_x = rect.left() + rect.width() * (1.0 - glow_center[0])
    sec_y = rect.top() + rect.height() * 0.88
    rg2 = QRadialGradient(QPointF(sec_x, sec_y), max(rect.width(), rect.height()) * 0.50)
    rg2.setColorAt(0.0, qc(accent2, 0.16 if is_dark else 0.14))
    rg2.setColorAt(1.0, qc(accent2, 0.0))
    painter.fillRect(rect, QBrush(rg2))

    # 4. Optional subtle dot grid
    if show_grid:
        dot_col = qc("#FFFFFF" if is_dark else spec.ink_light_hex, 0.08 if is_dark else 0.06)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(dot_col))
        step = 18.0
        gx = rect.left() + 12.0
        while gx < rect.right() - 6.0:
            gy = rect.top() + 12.0
            while gy < rect.bottom() - 6.0:
                painter.drawEllipse(QPointF(gx, gy), 0.9, 0.9)
                gy += step
            gx += step

    # 5. Optional subtle studio floor band / horizon line
    if show_horizon:
        hy = rect.top() + rect.height() * horizon_y
        floor_rect = QRectF(rect.left(), hy, rect.width(), rect.bottom() - hy)
        fl_col = mix_color(base_bg, accent, 0.14 if is_dark else 0.10, 0.55)
        painter.fillRect(floor_rect, QBrush(fl_col))
        line_col = qc("#FFFFFF" if is_dark else accent, 0.10 if is_dark else 0.18)
        painter.setPen(ink_pen(line_col, 1.0))
        painter.drawLine(QPointF(rect.left() + 14.0, hy), QPointF(rect.right() - 14.0, hy))

    # 6. Delicate top specular sheen & border highlight
    rim_col = qc("#FFFFFF" if is_dark else "#FFFFFF", 0.10 if is_dark else 0.55)
    rim_rect = rect.adjusted(0.75, 0.75, -0.75, -0.75)
    painter.setPen(ink_pen(rim_col, 1.0))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(rim_rect, max(2.0, radius - 0.75), max(2.0, radius - 0.75))

    painter.restore()


# ---------------------------------------------------------------------------
# Atmospheric & motion VFX helpers
# ---------------------------------------------------------------------------


_DEFAULT_BOKEH: tuple[tuple[float, float, float, float], ...] = (
    (0.14, 0.24, 0.72, 0.1),
    (0.86, 0.20, 0.95, 0.35),
    (0.22, 0.78, 0.58, 0.62),
    (0.80, 0.72, 0.66, 0.81),
    (0.46, 0.16, 0.44, 0.48),
)


def draw_bokeh_dots(
    painter: QPainter,
    rect: QRectF,
    color: QColor | str,
    t: float,
    *,
    seeds: Sequence[tuple[float, float, float, float]] | None = None,
    max_radius: float = 13.0,
    alpha: float = 0.18,
) -> None:
    """Draw gentle drifting soft bokeh orbs inside `rect`.

    Each seed is `(norm_x, norm_y, size_ratio, phase_0_to_1)`.
    """
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for nx, ny, sr, ph in (seeds or _DEFAULT_BOKEH):
        drift_x = math.sin(2.0 * math.pi * (t / 7.5 + ph)) * 3.8
        drift_y = math.cos(2.0 * math.pi * (t / 6.2 + ph * 1.3)) * 3.2
        cx = rect.left() + rect.width() * nx + drift_x
        cy = rect.top() + rect.height() * ny + drift_y
        rad = max(2.2, max_radius * sr)
        a = alpha * (0.65 + 0.35 * math.sin(2.0 * math.pi * (t / 4.2 + ph)))
        rg = QRadialGradient(QPointF(cx, cy), rad)
        rg.setColorAt(0.0, qc(color, a))
        rg.setColorAt(0.65, qc(color, a * 0.4))
        rg.setColorAt(1.0, qc(color, 0.0))
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(cx, cy), rad, rad)
    painter.restore()


def draw_floor_shadow(
    painter: QPainter,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    color: QColor | str,
    *,
    alpha: float = 0.16,
) -> None:
    """Draw a soft feathered elliptical ground contact shadow."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.translate(cx, cy)
    painter.scale(max(1.0, rx), max(0.8, ry))
    rg = QRadialGradient(QPointF(0.0, 0.0), 1.0)
    rg.setColorAt(0.0, qc(color, alpha))
    rg.setColorAt(0.62, qc(color, alpha * 0.42))
    rg.setColorAt(1.0, qc(color, 0.0))
    painter.setBrush(QBrush(rg))
    painter.drawEllipse(QPointF(0.0, 0.0), 1.0, 1.0)
    painter.restore()


def draw_pulse_rings(
    painter: QPainter,
    center: QPointF,
    base_r: float,
    max_r: float,
    count: int,
    color: QColor | str,
    t: float,
    *,
    period: float = 2.6,
    width: float = 1.6,
    alpha: float = 0.48,
) -> None:
    """Draw expanding translucent concentric wave rings emanating from `center`."""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    n = max(1, count)
    for i in range(n):
        u = cycle_phase(t, period, i / n)
        r = base_r + (max_r - base_r) * ease_in_out(u)
        fade = (1.0 - u) * math.sin(math.pi * min(1.0, u * 1.1))
        a = alpha * max(0.0, fade)
        if a <= 0.01:
            continue
        painter.setPen(ink_pen(color, width * (1.0 - 0.3 * u), alpha=a))
        painter.drawEllipse(center, r, r)
    painter.restore()


def draw_sparkle(
    painter: QPainter,
    center: QPointF,
    size: float,
    color: QColor | str,
    *,
    rotation_deg: float = 0.0,
    alpha: float = 1.0,
) -> None:
    """Draw a crisp 4-point star sparkle."""
    if size <= 0.4 or alpha <= 0.01:
        return
    painter.save()
    painter.translate(center)
    if rotation_deg:
        painter.rotate(rotation_deg)
    s = float(size)
    k = s * 0.23
    path = QPainterPath()
    path.moveTo(0.0, -s)
    path.quadTo(k, -k, s, 0.0)
    path.quadTo(k, k, 0.0, s)
    path.quadTo(-k, k, -s, 0.0)
    path.quadTo(-k, -k, 0.0, -s)
    path.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc(color, alpha)))
    painter.drawPath(path)
    painter.restore()


def _draw_arrow_head(
    painter: QPainter,
    tip: QPointF,
    angle_rad: float,
    size: float,
    color: QColor | str,
    width: float,
    alpha: float,
) -> None:
    wing = math.radians(31.0)
    p1 = QPointF(
        tip.x() - math.cos(angle_rad - wing) * size,
        tip.y() - math.sin(angle_rad - wing) * size,
    )
    p2 = QPointF(
        tip.x() - math.cos(angle_rad + wing) * size,
        tip.y() - math.sin(angle_rad + wing) * size,
    )
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    head = QPainterPath()
    head.moveTo(p1)
    head.lineTo(tip)
    head.lineTo(p2)
    painter.drawPath(head)


def draw_motion_arrow(
    painter: QPainter,
    start: QPointF,
    end: QPointF,
    color: QColor | str,
    *,
    width: float = 2.2,
    head_size: float = 6.2,
    alpha: float = 1.0,
    glow: bool = True,
    dashed: bool = False,
    double_ended: bool = False,
) -> None:
    """Draw a sleek glowing straight directional arrow."""
    dx = end.x() - start.x()
    dy = end.y() - start.y()
    if abs(dx) < 1e-4 and abs(dy) < 1e-4:
        return
    ang = math.atan2(dy, dx)
    style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine

    painter.save()
    if glow:
        painter.setPen(ink_pen(color, width * 2.5, alpha=alpha * 0.24))
        painter.drawLine(start, end)
    painter.setPen(ink_pen(color, width, style=style, alpha=alpha))
    painter.drawLine(start, end)
    _draw_arrow_head(painter, end, ang, head_size, color, width, alpha)
    if double_ended:
        _draw_arrow_head(painter, start, ang + math.pi, head_size, color, width, alpha)
    painter.restore()


def draw_curved_arrow(
    painter: QPainter,
    start: QPointF,
    ctrl: QPointF,
    end: QPointF,
    color: QColor | str,
    *,
    width: float = 2.2,
    head_size: float = 6.2,
    alpha: float = 1.0,
    glow: bool = True,
    dashed: bool = False,
    double_ended: bool = False,
) -> None:
    """Draw a sleek quadratic-curve directional arrow with soft optional glow."""
    path = QPainterPath()
    path.moveTo(start)
    path.quadTo(ctrl, end)
    style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if glow:
        painter.setPen(ink_pen(color, width * 2.5, alpha=alpha * 0.22))
        painter.drawPath(path)
    painter.setPen(ink_pen(color, width, style=style, alpha=alpha))
    painter.drawPath(path)

    end_ang = math.atan2(end.y() - ctrl.y(), end.x() - ctrl.x())
    _draw_arrow_head(painter, end, end_ang, head_size, color, width, alpha)
    if double_ended:
        start_ang = math.atan2(start.y() - ctrl.y(), start.x() - ctrl.x())
        _draw_arrow_head(painter, start, start_ang, head_size, color, width, alpha)
    painter.restore()


def draw_arc_arrow(
    painter: QPainter,
    center: QPointF,
    rx: float,
    ry: float,
    start_deg: float,
    span_deg: float,
    color: QColor | str,
    *,
    width: float = 2.2,
    head_size: float = 5.8,
    alpha: float = 1.0,
    glow: bool = True,
    dashed: bool = False,
) -> None:
    """Draw an elliptical arc arrow using math degrees (0=right, 90=up, CCW positive)."""
    if abs(span_deg) < 1.0:
        return
    rect = QRectF(center.x() - rx, center.y() - ry, rx * 2.0, ry * 2.0)
    path = QPainterPath()
    path.arcMoveTo(rect, start_deg)
    path.arcTo(rect, start_deg, span_deg)
    style = Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if glow:
        painter.setPen(ink_pen(color, width * 2.6, alpha=alpha * 0.22))
        painter.drawPath(path)
    painter.setPen(ink_pen(color, width, style=style, alpha=alpha))
    painter.drawPath(path)

    end_rad = math.radians(start_deg + span_deg)
    tip = QPointF(
        center.x() + math.cos(end_rad) * rx,
        center.y() - math.sin(end_rad) * ry,
    )
    # Derivative of (rx cos t, -ry sin t) along increasing/decreasing t
    sign = 1.0 if span_deg >= 0 else -1.0
    tx = -math.sin(end_rad) * rx * sign
    ty = -math.cos(end_rad) * ry * sign
    ang = math.atan2(ty, tx)
    _draw_arrow_head(painter, tip, ang, head_size, color, width, alpha)
    painter.restore()


def draw_wave_ribbon(
    painter: QPainter,
    points: Sequence[QPointF],
    color: QColor | str,
    *,
    width: float = 2.4,
    alpha: float = 0.85,
    glow: bool = True,
) -> None:
    """Draw a silky smooth curve passing cleanly through `points` (Catmull-Rom midpoint)."""
    if len(points) < 2:
        return
    path = QPainterPath()
    path.moveTo(points[0])
    if len(points) == 2:
        path.lineTo(points[1])
    else:
        for i in range(1, len(points) - 1):
            mid = QPointF(
                (points[i].x() + points[i + 1].x()) * 0.5,
                (points[i].y() + points[i + 1].y()) * 0.5,
            )
            path.quadTo(points[i], mid)
        path.lineTo(points[-1])

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if glow:
        painter.setPen(ink_pen(color, width * 2.5, alpha=alpha * 0.22))
        painter.drawPath(path)
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.drawPath(path)
    painter.restore()


def draw_breath_mist(
    painter: QPainter,
    origin: QPointF,
    direction: float,
    color: QColor | str,
    t: float,
    *,
    count: int = 3,
    length: float = 24.0,
    spread: float = 11.0,
    alpha: float = 0.55,
) -> None:
    """Draw drifting airy breeze/exhale wisps flowing along `direction` radians."""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    dx = math.cos(direction)
    dy = math.sin(direction)
    nx = -dy
    ny = dx
    n = max(1, count)
    for i in range(n):
        u = cycle_phase(t, 2.2, i / n)
        travel = length * (0.25 + 0.95 * u)
        lat = ((i - (n - 1) * 0.5) / max(1.0, n - 1)) * spread if n > 1 else 0.0
        wave = math.sin(u * math.pi * 2.0 + i) * 3.0
        p0 = QPointF(
            origin.x() + dx * (travel * 0.30) + nx * (lat + wave * 0.35),
            origin.y() + dy * (travel * 0.30) + ny * (lat + wave * 0.35),
        )
        p1 = QPointF(
            origin.x() + dx * (travel * 0.68) + nx * (lat - wave * 0.55),
            origin.y() + dy * (travel * 0.68) + ny * (lat - wave * 0.55),
        )
        p2 = QPointF(
            origin.x() + dx * travel + nx * (lat + wave * 0.25),
            origin.y() + dy * travel + ny * (lat + wave * 0.25),
        )
        fade = math.sin(math.pi * u)
        a = alpha * fade
        if a <= 0.01:
            continue
        path = QPainterPath()
        path.moveTo(p0)
        path.quadTo(p1, p2)
        painter.setPen(ink_pen(color, 1.8 - 0.5 * u, alpha=a))
        painter.drawPath(path)
    painter.restore()


def draw_status_dot(
    painter: QPainter,
    center: QPointF,
    radius: float,
    fill_color: QColor | str,
    *,
    ring_color: QColor | str | None = None,
    alpha: float = 1.0,
) -> None:
    """Draw a crisp luminous dot with optional halo ring."""
    painter.save()
    if ring_color is not None:
        painter.setPen(ink_pen(ring_color, 1.4, alpha=alpha * 0.55))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, radius + 2.6, radius + 2.6)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc(fill_color, alpha)))
    painter.drawEllipse(center, radius, radius)
    painter.restore()


def draw_pill_badge(
    painter: QPainter,
    rect: QRectF,
    fill: QColor | str,
    border: QColor | str | None = None,
    border_w: float = 1.0,
) -> None:
    """Draw a smooth capsule pill container."""
    painter.save()
    r = rect.height() * 0.5
    painter.setBrush(QBrush(qc(fill)))
    painter.setPen(ink_pen(border, border_w) if border is not None else Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, r, r)
    painter.restore()


def draw_tiny_symbol(
    painter: QPainter,
    rect: QRectF,
    text: str,
    color: QColor | str,
    *,
    size_px: float = 10.0,
    bold: bool = True,
    alpha: float = 0.92,
) -> None:
    """Draw a crisp tiny symbolic glyph/numeral (e.g. `4·2·6`, `W`, `∞`) only when inherent."""
    painter.save()
    font = QFont("Segoe UI Variable Display")
    font.setStyleHint(QFont.StyleHint.SansSerif)
    font.setPixelSize(max(7, int(round(size_px))))
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.DemiBold)
    painter.setFont(font)
    painter.setPen(qc(color, alpha))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    painter.restore()


# ---------------------------------------------------------------------------
# Minimalist character / anatomy silhouette helpers
# ---------------------------------------------------------------------------


def draw_capsule_limb(
    painter: QPainter,
    p1: QPointF,
    p2: QPointF,
    thickness: float,
    fill: QColor | str,
    ink: QColor | str,
    *,
    outline_w: float = 2.0,
) -> None:
    """Draw a clean rounded limb segment with colored ink outline (no seam artifacts)."""
    painter.save()
    if outline_w > 0.0:
        painter.setPen(ink_pen(ink, thickness + outline_w * 2.0))
        painter.drawLine(p1, p2)
    painter.setPen(ink_pen(fill, thickness))
    painter.drawLine(p1, p2)
    painter.restore()


def draw_soft_torso(
    painter: QPainter,
    top_center: QPointF,
    width_top: float,
    width_bot: float,
    height: float,
    fill: QColor | str,
    ink: QColor | str,
    *,
    outline_w: float = 2.0,
) -> None:
    """Draw a rounded trapeze upper-body/torso silhouette anchored at shoulder midpoint."""
    tx, ty = top_center.x(), top_center.y()
    ht = width_top * 0.5
    hb = width_bot * 0.5
    by = ty + height

    path = QPainterPath()
    path.moveTo(tx - ht + 8.0, ty)
    path.lineTo(tx + ht - 8.0, ty)
    path.quadTo(tx + ht + 2.0, ty + 1.0, tx + ht, ty + 11.0)
    path.cubicTo(tx + ht, ty + height * 0.55, tx + hb + 1.0, by - 5.0, tx + hb, by)
    path.lineTo(tx - hb, by)
    path.cubicTo(tx - hb - 1.0, by - 5.0, tx - ht, ty + height * 0.55, tx - ht, ty + 11.0)
    path.quadTo(tx - ht - 2.0, ty + 1.0, tx - ht + 8.0, ty)
    path.closeSubpath()

    painter.save()
    painter.setBrush(QBrush(qc(fill)))
    painter.setPen(ink_pen(ink, outline_w) if outline_w > 0 else Qt.PenStyle.NoPen)
    painter.drawPath(path)
    painter.restore()


def draw_cute_head(
    painter: QPainter,
    center: QPointF,
    radius: float,
    fill: QColor | str,
    ink: QColor | str,
    *,
    tilt_deg: float = 0.0,
    profile: bool = False,
    facing: int = 1,
    eye_offset: tuple[float, float] = (0.0, 0.0),
    blink: float = 0.0,
    blush: bool = True,
    blush_color: str = "#FF8FA3",
    hair_tuft: bool = True,
    hair_color: QColor | str | None = None,
    smile: bool = True,
    outline_w: float = 2.0,
) -> None:
    """Draw a charming minimalist silhouette head in front or side-profile view."""
    r = float(radius)
    painter.save()
    painter.translate(center)
    if tilt_deg:
        painter.rotate(tilt_deg)
    if profile and facing < 0:
        painter.scale(-1.0, 1.0)

    # Subtle ear(s)
    ear_fill = mix_color(fill, ink, 0.06)
    painter.setBrush(QBrush(ear_fill))
    painter.setPen(ink_pen(ink, max(1.4, outline_w * 0.85)))
    if not profile:
        painter.drawEllipse(QPointF(-r * 0.96, r * 0.06), r * 0.22, r * 0.27)
        painter.drawEllipse(QPointF(r * 0.96, r * 0.06), r * 0.22, r * 0.27)

    # Head silhouette
    painter.setBrush(QBrush(qc(fill)))
    painter.setPen(ink_pen(ink, outline_w))
    if profile:
        head = QPainterPath()
        head.moveTo(-r * 0.15, -r * 0.98)
        head.cubicTo(r * 0.62, -r * 0.98, r * 0.96, -r * 0.44, r * 0.92, -r * 0.08)
        # Cute subtle nose bump
        head.quadTo(r * 1.16, r * 0.06, r * 0.90, r * 0.22)
        head.cubicTo(r * 0.88, r * 0.64, r * 0.52, r * 0.92, r * 0.08, r * 0.88)
        head.cubicTo(-r * 0.62, r * 0.88, -r * 1.00, r * 0.36, -r * 0.94, -r * 0.24)
        head.cubicTo(-r * 0.88, -r * 0.78, -r * 0.54, -r * 0.98, -r * 0.15, -r * 0.98)
        head.closeSubpath()
        painter.drawPath(head)
        # Inner ear dot
        painter.setBrush(QBrush(ear_fill))
        painter.setPen(ink_pen(ink, max(1.3, outline_w * 0.8)))
        painter.drawEllipse(QPointF(-r * 0.18, r * 0.10), r * 0.20, r * 0.25)
    else:
        painter.drawEllipse(QPointF(0.0, 0.0), r * 1.02, r * 0.96)

    # Playful hair tuft on crown
    if hair_tuft:
        h_col = qc(hair_color) if hair_color is not None else mix_color(fill, ink, 0.86)
        tuft = QPainterPath()
        if profile:
            tuft.moveTo(-r * 0.32, -r * 0.94)
            tuft.quadTo(-r * 0.18, -r * 1.28, r * 0.22, -r * 1.16)
            tuft.quadTo(r * 0.02, -r * 0.98, r * 0.18, -r * 0.92)
            tuft.quadTo(-r * 0.10, -r * 0.82, -r * 0.32, -r * 0.94)
        else:
            tuft.moveTo(-r * 0.22, -r * 0.90)
            tuft.quadTo(-r * 0.06, -r * 1.26, r * 0.26, -r * 1.12)
            tuft.quadTo(r * 0.10, -r * 0.94, r * 0.18, -r * 0.88)
            tuft.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(h_col))
        painter.drawPath(tuft)

    # Rosy cheeks
    if blush:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc(blush_color, 0.36)))
        if profile:
            painter.drawEllipse(QPointF(r * 0.42, r * 0.24), r * 0.22, r * 0.13)
        else:
            painter.drawEllipse(QPointF(-r * 0.56, r * 0.22), r * 0.20, r * 0.12)
            painter.drawEllipse(QPointF(r * 0.56, r * 0.22), r * 0.20, r * 0.12)

    # Eyes
    ex_off, ey_off = eye_offset
    eye_h = max(0.08, 1.0 - clamp01(blink))
    painter.setBrush(QBrush(qc(ink)))
    if profile:
        ep = QPointF(r * 0.46 + ex_off, -r * 0.06 + ey_off)
        if eye_h < 0.28:
            painter.setPen(ink_pen(ink, max(1.5, outline_w * 0.85)))
            painter.drawArc(
                QRectF(ep.x() - r * 0.13, ep.y() - r * 0.05, r * 0.26, r * 0.16),
                200 * 16,
                140 * 16,
            )
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(ep, r * 0.095, r * 0.115 * eye_h)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(
                QPointF(ep.x() + r * 0.03, ep.y() - r * 0.03 * eye_h),
                r * 0.035,
                r * 0.035,
            )
    else:
        for side in (-1.0, 1.0):
            ep = QPointF(side * r * 0.36 + ex_off, -r * 0.04 + ey_off)
            if eye_h < 0.28:
                painter.setPen(ink_pen(ink, max(1.5, outline_w * 0.85)))
                painter.drawArc(
                    QRectF(ep.x() - r * 0.13, ep.y() - r * 0.06, r * 0.26, r * 0.16),
                    200 * 16,
                    140 * 16,
                )
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(ink)))
                painter.drawEllipse(ep, r * 0.095, r * 0.115 * eye_h)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(
                    QPointF(ep.x() + r * 0.03, ep.y() - r * 0.035 * eye_h),
                    r * 0.035,
                    r * 0.035,
                )

    # Gentle smile
    if smile:
        painter.setPen(ink_pen(ink, max(1.4, outline_w * 0.78)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if profile:
            mp = QPainterPath()
            mp.moveTo(r * 0.62, r * 0.38)
            mp.quadTo(r * 0.76, r * 0.44, r * 0.84, r * 0.34)
            painter.drawPath(mp)
        else:
            painter.drawArc(
                QRectF(-r * 0.18, r * 0.14, r * 0.36, r * 0.22),
                205 * 16,
                130 * 16,
            )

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
    "qc",
    "mix_color",
    "lighten",
    "darken",
    "clamp01",
    "smoothstep",
    "smootherstep",
    "ease_in_out",
    "ease_out_back",
    "cycle_phase",
    "osc",
    "ping_pong",
    "ink_pen",
    "stage_space",
    "draw_stage_backdrop",
    "draw_bokeh_dots",
    "draw_floor_shadow",
    "draw_pulse_rings",
    "draw_sparkle",
    "draw_motion_arrow",
    "draw_curved_arrow",
    "draw_arc_arrow",
    "draw_wave_ribbon",
    "draw_breath_mist",
    "draw_status_dot",
    "draw_pill_badge",
    "draw_tiny_symbol",
    "draw_capsule_limb",
    "draw_soft_torso",
    "draw_cute_head",
]
