"""Shared contract, metrics, state, palette harmony, and QPainter helpers for bespoke pet docks."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
)

from ..icons import IconName, draw_vector_icon

# Recommended sizing bounds so every dock looks lush & characterful without swallowing the pet.
MAX_RECOMMENDED_CANVAS_W = 232
MAX_RECOMMENDED_CANVAS_H = 78

DEFAULT_ACTION_IDS: tuple[str, ...] = (
    "toggle_pause",
    "exercise",
    "reset",
    "memo",
    "settings",
)


@dataclass(frozen=True)
class DockActionSpec:
    """Visual icon, emitted action ID, and Chinese tooltip for one dock slot."""

    icon_name: IconName
    action_id: str
    tooltip: str


DEFAULT_ACTION_SPECS: tuple[DockActionSpec, ...] = (
    DockActionSpec("pause", "toggle_pause", "暂停计时"),
    DockActionSpec("activity", "exercise", "工位活力操"),
    DockActionSpec("reset", "reset", "重置计时"),
    DockActionSpec("memo", "memo", "备忘事件"),
    DockActionSpec("sliders", "settings", "外观设置"),
)


def resolve_dock_actions(
    phase: str = "sitting",
    exercise_paused: bool = False,
) -> tuple[DockActionSpec, ...]:
    """Return the exact 5 dock actions matching `PetDockWidget` in canonical order."""
    if phase == "exercising":
        return (
            DockActionSpec("monitor", "summon_coach", "展开跟练窗"),
            DockActionSpec(
                "play" if exercise_paused else "pause",
                "toggle_pause",
                "继续跟练" if exercise_paused else "暂停跟练",
            ),
            DockActionSpec("skip_next", "next_exercise", "切换动作"),
            DockActionSpec("check", "finish_exercise", "完成跟练"),
            DockActionSpec("stop", "stop_exercise", "退出跟练"),
        )

    if phase == "breaking":
        first = DockActionSpec("check", "finish_break", "提前结束休息")
    elif phase == "away_resting":
        first = DockActionSpec("play", "wake_from_away", "结束联动休息")
    elif phase == "paused":
        first = DockActionSpec("play", "toggle_pause", "继续计时")
    else:
        first = DockActionSpec("pause", "toggle_pause", "暂停计时")

    return (
        first,
        DockActionSpec("activity", "exercise", "工位活力操"),
        DockActionSpec("reset", "reset", "重置计时"),
        DockActionSpec("memo", "memo", "备忘事件"),
        DockActionSpec("sliders", "settings", "外观设置"),
    )


@dataclass(frozen=True)
class DockMetrics:
    """Layout metrics for a bespoke pet dock canvas in logical pixels.

    Attributes:
        canvas_width: Full QWidget width including decoration padding (<= ~232px).
        canvas_height: Full QWidget height including decoration padding (<= ~78px).
        core_rect: Main visible dock body rect in canvas coordinates, used for
            non-overlapping anchoring against the pet and `visible_pill_rect_global()`.
        button_rects: Exactly 5 non-overlapping QRectF slots strictly inside canvas bounds.
        anchor_gap: Preferred vertical gap in logical px between pet bottom edge and `core_rect.top()`.
    """

    canvas_width: int
    canvas_height: int
    core_rect: QRectF
    button_rects: tuple[QRectF, ...]
    anchor_gap: int = 2


@dataclass
class DockState:
    """Live UI & animation state passed to a dock renderer on every frame."""

    pet_style: str = "juhuali_yise"
    theme: str = "light"  # "light" | "dark"
    phase: str = "sitting"
    is_paused: bool = False
    is_resting: bool = False
    exercise_paused: bool = False
    show_actions: bool = True
    active_alert_kind: str = ""  # "" | "stand" | "memo"
    remaining_text: str = "30:00"
    clock_text: str = "12:00"
    progress: float = 0.0
    accent_hex: str = "#10B981"
    hover_index: int = -1
    pressed_index: int = -1
    hover_progress: tuple[float, float, float, float, float] = (
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    )
    is_dock_hovered: bool = False
    anim_time: float = 0.0
    custom_avatar_path: str = ""
    custom_palette: tuple[str, ...] = ()
    dpr: float = 1.0

    @property
    def is_dark(self) -> bool:
        return self.theme == "dark"

    @property
    def actions(self) -> tuple[DockActionSpec, ...]:
        return resolve_dock_actions(self.phase, self.exercise_paused)

    @property
    def mode_label(self) -> str:
        if self.phase == "stand_alert" or self.active_alert_kind == "stand":
            return "该起身了"
        if self.active_alert_kind == "memo":
            return "有备忘"
        return self.remaining_text

    def hover_amount(self, index: int) -> float:
        """Return smoothed 0..1 hover amount for button slot `index`."""
        if 0 <= index < len(self.hover_progress):
            return max(0.0, min(1.0, float(self.hover_progress[index])))
        return 1.0 if self.hover_index == index else 0.0


class BasePetDockRenderer(ABC):
    """Abstract base class for every per-pet bespoke dock renderer."""

    style_key: str = "juhuali_yise"

    @abstractmethod
    def metrics(self) -> DockMetrics:
        """Return canvas size, anchoring core_rect, and default 5 button_rects."""

    def button_rects(self, state: DockState | None = None) -> list[QRectF]:
        """Return the 5 hit-testable button rects in canvas coordinates."""
        return list(self.metrics().button_rects)

    @abstractmethod
    def paint(self, painter: QPainter, state: DockState) -> None:
        """Render the complete bespoke dock (both action bar and clock bar modes)."""

    def hit_test(self, pos: QPointF, state: DockState | None = None) -> int:
        """Return action index 0..4 containing `pos`, or -1 on miss."""
        for idx, rect in enumerate(self.button_rects(state)):
            if rect.contains(pos):
                return idx
        return -1

    def action_at(self, pos: QPointF, state: DockState | None = None) -> str:
        """Return action ID at `pos`, or empty string if none."""
        idx = self.hit_test(pos, state)
        if idx < 0:
            return ""
        actions = (
            state.actions
            if state is not None
            else resolve_dock_actions("sitting", False)
        )
        return actions[idx].action_id if idx < len(actions) else ""

    def tooltip_for_index(self, index: int, state: DockState) -> str:
        """Return tooltip text for slot `index` under `state`."""
        actions = state.actions
        if 0 <= index < len(actions):
            return actions[index].tooltip
        return ""

    def update_custom_accent(
        self,
        avatar_path: str = "",
        palette: Sequence[str] = (),
    ) -> None:
        """Optional hook called when custom avatar image or palette changes."""
        return None

    def anchor_gap(self) -> int:
        """Return preferred vertical spacing between pet bottom and core_rect top."""
        return self.metrics().anchor_gap


# ---------------------------------------------------------------------------
# Color & Image-Harmony Helpers
# ---------------------------------------------------------------------------
def qc(color: str | QColor, alpha: int = 255) -> QColor:
    """Create a QColor from hex string or QColor with clamped 0..255 alpha."""
    c = QColor(color) if isinstance(color, str) else QColor(color)
    if not c.isValid():
        c = QColor("#64748B")
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def mix_color(c1: str | QColor, c2: str | QColor, t: float) -> QColor:
    """Linearly interpolate RGBA between `c1` and `c2` by `t` in [0, 1]."""
    a = qc(c1) if isinstance(c1, str) else QColor(c1)
    b = qc(c2) if isinstance(c2, str) else QColor(c2)
    u = max(0.0, min(1.0, float(t)))
    return QColor(
        round(a.red() + (b.red() - a.red()) * u),
        round(a.green() + (b.green() - a.green()) * u),
        round(a.blue() + (b.blue() - a.blue()) * u),
        round(a.alpha() + (b.alpha() - a.alpha()) * u),
    )


def lighten(color: str | QColor, amount: float = 0.22) -> QColor:
    """Blend `color` gently toward warm white."""
    return mix_color(color, QColor(255, 253, 248, qc(color).alpha() if isinstance(color, str) else color.alpha()), amount)


def darken(color: str | QColor, amount: float = 0.20) -> QColor:
    """Blend `color` gently toward warm espresso shadow rather than muddy black."""
    src_a = 255 if isinstance(color, str) else color.alpha()
    return mix_color(color, QColor(34, 24, 20, src_a), amount)


def relative_luminance(color: str | QColor) -> float:
    """Compute WCAG-like relative luminance (0.0 dark .. 1.0 bright)."""
    c = qc(color)
    def _lin(v: int) -> float:
        x = v / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * _lin(c.red()) + 0.7152 * _lin(c.green()) + 0.0722 * _lin(c.blue())


def contrast_ink(
    bg: str | QColor,
    dark_ink: str | QColor = "#3B2A20",
    light_ink: str | QColor = "#FFFDF8",
) -> QColor:
    """Pick whichever ink gives higher perceived contrast over `bg`."""
    return qc(dark_ink) if relative_luminance(bg) > 0.44 else qc(light_ink)


def extract_palette_from_image(
    image_path: str,
    max_colors: int = 4,
) -> list[str]:
    """Extract harmonious dominant hex accents from a custom pet avatar image.

    Returns an empty list if `image_path` is empty, missing, or unreadable.
    """
    if not image_path:
        return []
    p = Path(image_path)
    if not p.is_file():
        return []
    img = QImage(str(p))
    if img.isNull():
        return []

    scaled = img.scaled(
        48,
        48,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.FastTransformation,
    ).convertToFormat(QImage.Format.Format_ARGB32)

    # 12 hue buckets (30° each) storing weighted RGB sums.
    buckets: dict[int, list[float]] = {}
    neutral_sum = [0.0, 0.0, 0.0, 0.0]

    w, h = scaled.width(), scaled.height()
    for y in range(h):
        for x in range(w):
            c = scaled.pixelColor(x, y)
            a = c.alphaF()
            if a < 0.45:
                continue
            r, g, b = c.red(), c.green(), c.blue()
            hsv_h = c.hsvHue()
            hsv_s = c.hsvSaturationF()
            hsv_v = c.valueF()
            if hsv_v < 0.14 or (hsv_v > 0.96 and hsv_s < 0.08):
                continue
            if hsv_s < 0.16 or hsv_h < 0:
                weight = a * 0.55
                neutral_sum[0] += r * weight
                neutral_sum[1] += g * weight
                neutral_sum[2] += b * weight
                neutral_sum[3] += weight
                continue
            # Prefer vivid mid-tone pixels so sticker borders don't wash out accents.
            val_bonus = 1.0 - abs(hsv_v - 0.62) * 0.85
            weight = a * (0.4 + hsv_s * 1.6) * max(0.25, val_bonus)
            bidx = (hsv_h // 30) % 12
            entry = buckets.setdefault(bidx, [0.0, 0.0, 0.0, 0.0])
            entry[0] += r * weight
            entry[1] += g * weight
            entry[2] += b * weight
            entry[3] += weight

    ranked = sorted(buckets.items(), key=lambda kv: kv[1][3], reverse=True)
    result: list[str] = []
    chosen_buckets: list[int] = []
    for bidx, vals in ranked:
        if vals[3] <= 0.0:
            continue
        # Favor distinct hues first before pulling adjacent tones.
        if chosen_buckets and any(
            min(abs(bidx - prev), 12 - abs(bidx - prev)) < 2
            for prev in chosen_buckets
        ):
            continue
        col = QColor(
            round(vals[0] / vals[3]),
            round(vals[1] / vals[3]),
            round(vals[2] / vals[3]),
        )
        result.append(col.name().upper())
        chosen_buckets.append(bidx)
        if len(result) >= max_colors:
            break

    # Backfill from remaining chromatic buckets if we didn't reach max_colors.
    if len(result) < max_colors:
        for bidx, vals in ranked:
            if bidx in chosen_buckets or vals[3] <= 0.0:
                continue
            col = QColor(
                round(vals[0] / vals[3]),
                round(vals[1] / vals[3]),
                round(vals[2] / vals[3]),
            )
            hex_c = col.name().upper()
            if hex_c not in result:
                result.append(hex_c)
            if len(result) >= max_colors:
                break

    if not result and neutral_sum[3] > 0.0:
        col = QColor(
            round(neutral_sum[0] / neutral_sum[3]),
            round(neutral_sum[1] / neutral_sum[3]),
            round(neutral_sum[2] / neutral_sum[3]),
        )
        result.append(col.name().upper())

    return result[:max_colors]


def build_custom_theme_palette(
    palette_hexes: Sequence[str],
    is_dark: bool = False,
) -> dict[str, QColor]:
    """Derive cohesive surface/border/accent/ink tokens from 0..N custom hex colors."""
    valid = [qc(h) for h in palette_hexes if h and QColor(h).isValid()]
    primary = valid[0] if len(valid) >= 1 else QColor("#9D8BF4")
    secondary = valid[1] if len(valid) >= 2 else QColor.fromHsv(
        (primary.hsvHue() + 42) % 360 if primary.hsvHue() >= 0 else 210,
        max(80, min(200, primary.hsvSaturation())),
        max(150, min(240, primary.value())),
    )
    tertiary = valid[2] if len(valid) >= 3 else lighten(primary, 0.35)

    if is_dark:
        surface_top = mix_color(darken(primary, 0.72), "#1E1F2E", 0.55)
        surface_bot = mix_color(darken(secondary, 0.78), "#151622", 0.58)
        border = mix_color(lighten(primary, 0.30), "#FFFFFF", 0.25)
        ink = QColor("#F6F4FF")
        ink_muted = mix_color(lighten(primary, 0.55), "#CBD5E1", 0.45)
        shadow = QColor(8, 6, 18)
    else:
        surface_top = mix_color(lighten(primary, 0.88), "#FFFFFF", 0.45)
        surface_bot = mix_color(lighten(secondary, 0.84), "#FBF9FF", 0.40)
        border = mix_color(primary, "#FFFFFF", 0.32)
        ink = mix_color(darken(primary, 0.62), "#2E2640", 0.45)
        ink_muted = mix_color(darken(primary, 0.38), "#645C78", 0.48)
        shadow = mix_color(darken(primary, 0.65), "#2D2345", 0.45)

    return {
        "primary": primary,
        "secondary": secondary,
        "tertiary": tertiary,
        "surface_top": surface_top,
        "surface_bot": surface_bot,
        "border": border,
        "ink": ink,
        "ink_muted": ink_muted,
        "shadow": shadow,
    }


# ---------------------------------------------------------------------------
# Layout & Path Helpers
# ---------------------------------------------------------------------------
def centered_button_rects(
    core_rect: QRectF,
    count: int = 5,
    btn_size: float = 28.0,
    gap: float = 5.0,
    y_offset: float = 0.0,
) -> tuple[QRectF, ...]:
    """Compute `count` horizontally centered square button rects inside `core_rect`."""
    total_w = count * btn_size + max(0, count - 1) * gap
    start_x = core_rect.center().x() - total_w * 0.5
    top_y = core_rect.center().y() - btn_size * 0.5 + y_offset
    return tuple(
        QRectF(start_x + i * (btn_size + gap), top_y, btn_size, btn_size)
        for i in range(count)
    )


def rounded_pill_path(rect: QRectF, radius: float | None = None) -> QPainterPath:
    """Return a clean rounded rectangle QPainterPath (capsule if `radius` is None)."""
    r = rect.height() * 0.5 if radius is None else radius
    path = QPainterPath()
    path.addRoundedRect(rect, r, r)
    return path


def draw_soft_shadow(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    color_rgb: tuple[int, int, int] = (55, 32, 18),
    base_alpha: int = 24,
    offset_y: float = 2.0,
    layers: int = 3,
    spread_step: float = 1.6,
) -> None:
    """Paint a multi-layered airy drop shadow around `rect` without muddy edges."""
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(layers, 0, -1):
        spread = spread_step * i * 0.72
        dy = offset_y + i * 0.9
        alpha = max(3, int(round(base_alpha / (i * 0.85 + 0.35))))
        painter.setBrush(QBrush(QColor(color_rgb[0], color_rgb[1], color_rgb[2], alpha)))
        painter.drawRoundedRect(
            rect.adjusted(-spread, dy - spread * 0.35, spread, dy + spread * 0.65),
            radius + spread * 0.65,
            radius + spread * 0.65,
        )
    painter.restore()


# ---------------------------------------------------------------------------
# Organic Motif Primitives
# ---------------------------------------------------------------------------
def draw_four_point_sparkle(
    painter: QPainter,
    center: QPointF,
    radius: float,
    fill_color: QColor,
    rotation_deg: float = 0.0,
    stroke_color: QColor | None = None,
    stroke_w: float = 0.0,
) -> None:
    """Draw a crisp 4-point star sparkle."""
    if radius <= 0.3:
        return
    painter.save()
    painter.translate(center)
    if rotation_deg:
        painter.rotate(rotation_deg)
    k = radius * 0.24
    path = QPainterPath()
    path.moveTo(0.0, -radius)
    path.quadTo(k, -k, radius, 0.0)
    path.quadTo(k, k, 0.0, radius)
    path.quadTo(-k, k, -radius, 0.0)
    path.quadTo(-k, -k, 0.0, -radius)
    path.closeSubpath()
    painter.setBrush(QBrush(fill_color))
    if stroke_color is not None and stroke_w > 0.0:
        painter.setPen(QPen(stroke_color, stroke_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(path)
    painter.restore()


def draw_simple_leaf(
    painter: QPainter,
    base: QPointF,
    length: float,
    width: float,
    angle_deg: float,
    fill_color: QColor,
    vein_color: QColor | None = None,
    outline_color: QColor | None = None,
    outline_w: float = 1.2,
) -> None:
    """Draw a cute pointed botanical leaf growing from `base` along `angle_deg`."""
    painter.save()
    painter.translate(base)
    painter.rotate(angle_deg)
    path = QPainterPath()
    path.moveTo(0.0, 0.0)
    path.cubicTo(length * 0.28, -width, length * 0.72, -width * 0.85, length, 0.0)
    path.cubicTo(length * 0.72, width * 0.85, length * 0.28, width, 0.0, 0.0)
    path.closeSubpath()
    painter.setBrush(QBrush(fill_color))
    if outline_color is not None and outline_w > 0.0:
        painter.setPen(QPen(outline_color, outline_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(path)
    if vein_color is not None:
        painter.setPen(QPen(vein_color, max(0.7, outline_w * 0.65), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(length * 0.14, 0.0), QPointF(length * 0.82, 0.0))
    painter.restore()


def draw_cloud_puff(
    painter: QPainter,
    center: QPointF,
    rx: float,
    ry: float,
    fill_color: QColor,
    outline_color: QColor | None = None,
    outline_w: float = 1.2,
) -> None:
    """Draw a soft three-lobe cloud puff centered around `center`."""
    painter.save()
    path = QPainterPath()
    path.addEllipse(QPointF(center.x() - rx * 0.48, center.y() + ry * 0.14), rx * 0.48, ry * 0.68)
    l2 = QPainterPath()
    l2.addEllipse(QPointF(center.x(), center.y() - ry * 0.18), rx * 0.56, ry * 0.82)
    l3 = QPainterPath()
    l3.addEllipse(QPointF(center.x() + rx * 0.48, center.y() + ry * 0.14), rx * 0.46, ry * 0.66)
    base = QPainterPath()
    base.addRoundedRect(
        QRectF(center.x() - rx * 0.78, center.y() - ry * 0.05, rx * 1.56, ry * 0.82),
        ry * 0.4,
        ry * 0.4,
    )
    merged = path.united(l2).united(l3).united(base)
    painter.setBrush(QBrush(fill_color))
    if outline_color is not None and outline_w > 0.0:
        painter.setPen(QPen(outline_color, outline_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(merged)
    painter.restore()


def draw_scalloped_bar_path(
    rect: QRectF,
    top_bumps: int = 5,
    bottom_bumps: int = 0,
    amp: float = 2.8,
) -> QPainterPath:
    """Create a scalloped bar path with gentle petal/biscuit arcs along top/bottom edges."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    r = min(rect.height() * 0.42, 16.0)
    path = QPainterPath()
    path.moveTo(x0 + r, y0)
    if top_bumps > 0:
        seg = (x1 - x0 - 2 * r) / float(top_bumps)
        for i in range(top_bumps):
            sx = x0 + r + i * seg
            ex = sx + seg
            path.quadTo((sx + ex) * 0.5, y0 - amp, ex, y0)
    else:
        path.lineTo(x1 - r, y0)
    path.quadTo(x1, y0, x1, y0 + r)
    path.lineTo(x1, y1 - r)
    path.quadTo(x1, y1, x1 - r, y1)
    if bottom_bumps > 0:
        seg = (x1 - x0 - 2 * r) / float(bottom_bumps)
        for i in range(bottom_bumps):
            sx = x1 - r - i * seg
            ex = sx - seg
            path.quadTo((sx + ex) * 0.5, y1 + amp, ex, y1)
    else:
        path.lineTo(x0 + r, y1)
    path.quadTo(x0, y1, x0, y1 - r)
    path.lineTo(x0, y0 + r)
    path.quadTo(x0, y0, x0 + r, y0)
    path.closeSubpath()
    return path


def draw_wood_grain_lines(
    painter: QPainter,
    rect: QRectF,
    color: QColor,
    count: int = 4,
    phase: float = 0.0,
) -> None:
    """Overlay subtle horizontal wood-grain waves clipped to `rect`."""
    painter.save()
    clip = rounded_pill_path(rect, min(10.0, rect.height() * 0.35))
    painter.setClipPath(clip)
    painter.setPen(QPen(color, 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(count):
        base_y = rect.top() + rect.height() * (0.2 + 0.62 * (i / max(1, count - 1)))
        wave = QPainterPath()
        steps = 8
        for s in range(steps + 1):
            u = s / float(steps)
            px = rect.left() + 4.0 + u * (rect.width() - 8.0)
            py = base_y + math.sin(u * math.pi * 2.2 + i * 1.9 + phase) * 1.4
            if s == 0:
                wave.moveTo(px, py)
            else:
                wave.lineTo(px, py)
        painter.drawPath(wave)
    painter.restore()


def draw_ribbon_tail(
    painter: QPainter,
    anchor: QPointF,
    length: float,
    width: float,
    side: int,
    fill_color: QColor,
    outline_color: QColor,
    notch_depth: float = 4.5,
    tilt_deg: float = 0.0,
    outline_w: float = 1.25,
) -> None:
    """Draw a swallow-tail ribbon end extending left (`side=-1`) or right (`side=1`)."""
    painter.save()
    painter.translate(anchor)
    painter.rotate(tilt_deg)
    s = -1.0 if side < 0 else 1.0
    hw = width * 0.5
    p = QPainterPath()
    p.moveTo(0.0, -hw)
    p.lineTo(s * length, -hw - 0.8)
    p.lineTo(s * (length - notch_depth), 0.0)
    p.lineTo(s * length, hw + 0.8)
    p.lineTo(0.0, hw)
    p.closeSubpath()
    painter.setBrush(QBrush(fill_color))
    painter.setPen(QPen(outline_color, outline_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(p)
    painter.restore()


# ---------------------------------------------------------------------------
# Icon, Typography & Shared Clock Layout Helpers
# ---------------------------------------------------------------------------
def dock_font(
    size_pt: float = 9.0,
    weight: QFont.Weight = QFont.Weight.DemiBold,
) -> QFont:
    """Create a crisp UI font tailored for compact desktop pet docks."""
    font = QFont("Segoe UI Variable Text")
    font.setPointSizeF(size_pt)
    font.setWeight(weight)
    return font


def draw_dock_icon(
    painter: QPainter,
    icon_name: IconName,
    rect: QRectF,
    color: QColor,
    stroke_width: float = 2.0,
    shadow_color: QColor | None = None,
    shadow_offset_y: float = 0.9,
) -> None:
    """Draw a crisp Lucide action glyph with optional embossed/drop-shadow pass."""
    if shadow_color is not None and shadow_color.alpha() > 0:
        draw_vector_icon(
            painter,
            icon_name,
            rect.translated(0.0, shadow_offset_y),
            shadow_color,
            stroke_width,
        )
    draw_vector_icon(painter, icon_name, rect, color, stroke_width)


def draw_progress_ring(
    painter: QPainter,
    rect: QRectF,
    progress: float,
    track_color: QColor,
    accent_color: QColor,
    width: float = 2.2,
) -> None:
    """Draw a crisp circular countdown progress ring."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(track_color, width))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(rect)
    prog = max(0.04, min(1.0, float(progress)))
    painter.setPen(QPen(accent_color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawArc(rect, 90 * 16, -int(round(prog * 360.0 * 16.0)))
    painter.restore()


def draw_clock_mode_layout(
    painter: QPainter,
    core_rect: QRectF,
    state: DockState,
    track_color: QColor,
    accent_color: QColor,
    time_color: QColor,
    clock_color: QColor,
    dot_color: QColor,
    ring_size: float = 15.0,
    pad_x: float = 13.0,
    y_offset: float = 0.0,
) -> None:
    """Render a harmonious countdown-ring + remaining time + wall-clock layout inside `core_rect`."""
    cy = core_rect.center().y() + y_offset
    ring_r = QRectF(core_rect.left() + pad_x, cy - ring_size * 0.5, ring_size, ring_size)
    prog = 1.0 if state.phase == "stand_alert" else max(0.05, state.progress)
    draw_progress_ring(painter, ring_r, prog, track_color, accent_color, width=2.2)

    painter.save()
    painter.setFont(dock_font(9.5, QFont.Weight.DemiBold))
    painter.setPen(time_color)
    cd_rect = QRectF(ring_r.right() + 7.0, cy - 11.0, max(54.0, core_rect.width() * 0.44), 22.0)
    painter.drawText(
        cd_rect,
        Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
        state.mode_label,
    )

    painter.setFont(dock_font(8.2, QFont.Weight.Medium))
    painter.setPen(clock_color)
    clk_rect = QRectF(core_rect.right() - pad_x - 38.0, cy - 10.0, 38.0, 20.0)
    painter.drawText(
        clk_rect,
        Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
        state.clock_text,
    )

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(dot_color))
    painter.drawEllipse(QPointF(clk_rect.left() - 5.0, cy), 1.4, 1.4)
    painter.restore()


__all__ = [
    "MAX_RECOMMENDED_CANVAS_W",
    "MAX_RECOMMENDED_CANVAS_H",
    "DEFAULT_ACTION_IDS",
    "DockActionSpec",
    "DEFAULT_ACTION_SPECS",
    "resolve_dock_actions",
    "DockMetrics",
    "DockState",
    "BasePetDockRenderer",
    "qc",
    "mix_color",
    "lighten",
    "darken",
    "relative_luminance",
    "contrast_ink",
    "extract_palette_from_image",
    "build_custom_theme_palette",
    "centered_button_rects",
    "rounded_pill_path",
    "draw_soft_shadow",
    "draw_four_point_sparkle",
    "draw_simple_leaf",
    "draw_cloud_puff",
    "draw_scalloped_bar_path",
    "draw_wood_grain_lines",
    "draw_ribbon_tail",
    "dock_font",
    "draw_dock_icon",
    "draw_progress_ring",
    "draw_clock_mode_layout",
]
