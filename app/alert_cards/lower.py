"""Bespoke animated vector reminder cards for the 5 lower-limb circulation exercises.

Canonical stage design space: 208×116 logical px (`STAGE_WIDTH × STAGE_HEIGHT`), crisp at
1× and 2× DPR in both Light and Dark themes. Zero text inside stages — pure expressive
motion, cozy rounded silhouettes, colored ink outlines, and layered atmospheric depth.
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QRadialGradient,
)

from .base import (
    STAGE_HEIGHT,
    STAGE_WIDTH,
    BaseExerciseCardRenderer,
    ExerciseCardSpec,
    ExerciseCardState,
    clamp01,
    cycle_phase,
    darken,
    draw_arc_arrow,
    draw_bokeh_dots,
    draw_curved_arrow,
    draw_floor_shadow,
    draw_motion_arrow,
    draw_pulse_rings,
    draw_sparkle,
    draw_stage_backdrop,
    draw_status_dot,
    draw_wave_ribbon,
    ease_in_out,
    ink_pen,
    lighten,
    mix_color,
    osc,
    ping_pong,
    qc,
    smootherstep,
    smoothstep,
    stage_space,
)

_STAGE_RECT = QRectF(0.0, 0.0, float(STAGE_WIDTH), float(STAGE_HEIGHT))


# ---------------------------------------------------------------------------
# Shared cozy lower-limb silhouette & surface helpers
# ---------------------------------------------------------------------------


def _outline_ink(spec: ExerciseCardSpec, is_dark: bool) -> QColor:
    """Crisp colored ink outline harmonized to each card's hue and theme."""
    if is_dark:
        return mix_color(darken(spec.bg_dark_hex, 0.46), spec.accent_hex, 0.14)
    return qc(spec.ink_light_hex)


def _skin_fill(is_dark: bool) -> QColor:
    return qc("#F4D4BE" if is_dark else "#FBE3D1")


def _skin_shade(is_dark: bool) -> QColor:
    return qc("#D9AA8F" if is_dark else "#ECC0A3")


def _draw_side_bare_foot(
    painter: QPainter,
    pivot: QPointF,
    angle_deg: float,
    skin_top: QColor,
    skin_bot: QColor,
    ink: QColor,
    *,
    alpha: float = 1.0,
    highlight_rim: QColor | None = None,
    sole_accent: QColor | None = None,
    scale: float = 1.0,
    draw_sock_heel: bool = False,
    sock_color: QColor | None = None,
    outline_w: float = 2.0,
) -> None:
    """Draw a charming rounded side-profile ankle-pivoted foot pointing right.

    `angle_deg < 0` tilts toes UP (dorsiflexion / 勾脚尖);
    `angle_deg > 0` tilts toes DOWN (plantarflexion / 绷脚尖).
    """
    painter.save()
    painter.translate(pivot)
    painter.rotate(angle_deg)
    painter.scale(scale, scale)
    if alpha < 0.999:
        painter.setOpacity(alpha)

    foot = QPainterPath()
    foot.moveTo(-10.5, -10.5)
    foot.cubicTo(-15.8, -3.2, -16.2, 9.2, -7.2, 13.0)
    foot.cubicTo(4.0, 14.8, 15.0, 12.2, 26.8, 12.0)
    foot.cubicTo(36.2, 12.0, 42.6, 12.5, 46.6, 9.2)
    foot.cubicTo(49.6, 6.2, 48.2, 0.4, 42.8, -1.2)
    foot.cubicTo(31.5, -3.8, 20.0, -6.5, 11.2, -13.0)
    foot.lineTo(-10.5, -10.5)
    foot.closeSubpath()

    grad = QLinearGradient(-10.0, -12.0, 44.0, 13.0)
    grad.setColorAt(0.0, skin_top)
    grad.setColorAt(1.0, skin_bot)

    painter.setBrush(QBrush(grad))
    painter.setPen(ink_pen(ink, outline_w) if outline_w > 0 else Qt.PenStyle.NoPen)
    painter.drawPath(foot)

    if sole_accent is not None and alpha > 0.55:
        sole = QPainterPath()
        sole.moveTo(-9.5, 10.6)
        sole.cubicTo(5.0, 13.4, 21.0, 10.8, 44.8, 9.8)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(ink_pen(sole_accent, 2.2, alpha=0.48))
        painter.drawPath(sole)

    if draw_sock_heel and sock_color is not None and alpha > 0.55:
        heel = QPainterPath()
        heel.moveTo(-12.5, -3.4)
        heel.cubicTo(-15.5, 3.8, -14.2, 10.8, -6.5, 12.8)
        heel.cubicTo(-4.8, 7.0, -6.6, 0.8, -12.5, -3.4)
        heel.closeSubpath()
        painter.setBrush(QBrush(sock_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(heel)

    if alpha > 0.55:
        painter.setPen(ink_pen(ink, 1.35, alpha=0.40))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        crease = QPainterPath()
        crease.moveTo(39.4, 3.2)
        crease.quadTo(41.4, 6.2, 38.8, 9.5)
        painter.drawPath(crease)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFFFFF", 0.36)))
        painter.drawEllipse(QPointF(-1.5, 0.4), 4.2, 3.0)

        if highlight_rim is not None:
            rim = QPainterPath()
            rim.moveTo(11.8, -11.4)
            rim.cubicTo(20.6, -5.2, 32.0, -2.5, 42.2, 0.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(highlight_rim, 1.45, alpha=0.68))
            painter.drawPath(rim)

    painter.restore()


def _draw_ribbed_cuff(
    painter: QPainter,
    center: QPointF,
    angle_deg: float,
    width: float,
    height: float,
    base_color: QColor,
    stripe_color: QColor,
    ink: QColor,
    *,
    outline_w: float = 1.9,
) -> None:
    """Draw a cute plush ribbed sock cuff tilted around `center`."""
    painter.save()
    painter.translate(center)
    painter.rotate(angle_deg)
    rect = QRectF(-width * 0.5, -height * 0.5, width, height)
    r = height * 0.42

    painter.setBrush(QBrush(base_color))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawRoundedRect(rect, r, r)

    # Cozy horizontal stripe band
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(stripe_color))
    painter.drawRoundedRect(
        QRectF(-width * 0.46, -height * 0.14, width * 0.92, height * 0.24),
        1.5,
        1.5,
    )

    # Subtle vertical knit ribs
    painter.setPen(ink_pen(ink, 1.0, alpha=0.22))
    for i in range(-2, 3):
        rx = i * (width * 0.17)
        painter.drawLine(QPointF(rx, -height * 0.35), QPointF(rx, height * 0.35))

    # Crisp top highlight edge
    painter.setPen(ink_pen("#FFFFFF", 1.1, alpha=0.35))
    painter.drawLine(
        QPointF(-width * 0.36, -height * 0.34),
        QPointF(width * 0.36, -height * 0.34),
    )
    painter.restore()


def _draw_side_sneaker(
    painter: QPainter,
    toe_pivot: QPointF,
    heel_lift_deg: float,
    body_top: QColor,
    body_bot: QColor,
    accent: QColor,
    sole_color: QColor,
    ink: QColor,
    *,
    scale: float = 1.0,
    outline_w: float = 1.9,
    alpha: float = 1.0,
    show_laces: bool = True,
    highlight_rim: QColor | None = None,
) -> None:
    """Draw a cute cushioned side-profile sneaker hinged cleanly at the ball of the foot.

    Foot points RIGHT; raising `heel_lift_deg > 0` lifts the HEEL upward while the toe
    box bends naturally flat along the ground plane!
    """
    painter.save()
    if alpha < 0.999:
        painter.setOpacity(alpha)
    painter.translate(toe_pivot)
    painter.scale(scale, scale)

    # Flexible midsole gusset connecting rear lifted sole smoothly to grounded toe sole
    if heel_lift_deg > 2.0:
        painter.save()
        painter.setBrush(QBrush(sole_color))
        painter.setPen(ink_pen(ink, outline_w * 0.92))
        painter.drawEllipse(QPointF(-1.5, -1.2), 5.6, 4.4)
        painter.restore()

    # Rear shoe upper + heel counter rotated UP around (0, 0) ball-of-foot pivot
    painter.save()
    painter.rotate(heel_lift_deg)

    upper = QPainterPath()
    upper.moveTo(-40.5, -18.0)
    upper.cubicTo(-43.6, -11.5, -45.0, -3.5, -41.5, 1.2)
    upper.lineTo(2.0, 1.4)
    upper.lineTo(1.2, -9.8)
    upper.cubicTo(-7.2, -11.2, -16.2, -14.8, -22.2, -21.2)
    upper.cubicTo(-25.8, -16.5, -34.0, -15.5, -40.5, -18.0)
    upper.closeSubpath()

    grad = QLinearGradient(-38.0, -20.0, 4.0, 2.0)
    grad.setColorAt(0.0, body_top)
    grad.setColorAt(1.0, body_bot)

    painter.setBrush(QBrush(grad))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawPath(upper)

    # Signature swoopy side stripe
    stripe = QPainterPath()
    stripe.moveTo(-36.5, -5.2)
    stripe.cubicTo(-26.5, -4.6, -16.0, -6.5, -5.2, -9.2)
    stripe.lineTo(-2.2, -5.2)
    stripe.cubicTo(-13.5, -2.0, -25.8, -0.5, -37.2, -1.6)
    stripe.closeSubpath()
    painter.setBrush(QBrush(accent))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(stripe)

    # Rounded heel counter patch
    heel_patch = QPainterPath()
    heel_patch.moveTo(-40.6, -15.5)
    heel_patch.cubicTo(-43.2, -10.5, -43.5, -4.2, -40.4, -1.6)
    heel_patch.lineTo(-33.5, -1.8)
    heel_patch.cubicTo(-34.2, -7.8, -36.2, -12.6, -40.6, -15.5)
    heel_patch.closeSubpath()
    painter.setBrush(QBrush(mix_color(accent, body_top, 0.25)))
    painter.drawPath(heel_patch)

    if show_laces:
        painter.setPen(ink_pen("#FFFFFF", 1.75, alpha=0.95))
        for lx, ly in ((-19.2, -16.2), (-14.8, -13.3), (-10.0, -10.8)):
            painter.drawLine(QPointF(lx, ly), QPointF(lx + 2.8, ly - 1.9))

    # Rear chunk rubber sole
    rear_sole = QRectF(-42.5, -2.4, 44.5, 5.8)
    painter.setBrush(QBrush(sole_color))
    painter.setPen(ink_pen(ink, outline_w * 0.92))
    painter.drawRoundedRect(rear_sole, 2.8, 2.8)

    if highlight_rim is not None:
        rim = QPainterPath()
        rim.moveTo(-21.2, -19.2)
        rim.cubicTo(-15.6, -13.6, -7.2, -10.4, 0.0, -9.2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(ink_pen(highlight_rim, 1.35, alpha=0.62))
        painter.drawPath(rim)

    painter.restore()

    # Grounded flat forefoot/toe box (stays pressed firmly on the floor!)
    toe_path = QPainterPath()
    toe_path.moveTo(-3.2, -9.8)
    toe_path.cubicTo(7.2, -10.4, 16.6, -7.2, 17.8, -1.6)
    toe_path.cubicTo(18.0, 0.4, 16.6, 1.6, 14.0, 1.6)
    toe_path.lineTo(-4.0, 1.6)
    toe_path.closeSubpath()

    t_grad = QLinearGradient(0.0, -10.0, 15.0, 2.0)
    t_grad.setColorAt(0.0, lighten(body_top, 0.14))
    t_grad.setColorAt(1.0, body_bot)
    painter.setBrush(QBrush(t_grad))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawPath(toe_path)

    toe_sole = QPainterPath()
    toe_sole.moveTo(-4.2, -1.8)
    toe_sole.lineTo(15.2, -1.8)
    toe_sole.cubicTo(17.6, -1.8, 18.0, 1.8, 15.4, 2.8)
    toe_sole.lineTo(-4.2, 3.0)
    toe_sole.closeSubpath()
    painter.setBrush(QBrush(sole_color))
    painter.setPen(ink_pen(ink, outline_w * 0.92))
    painter.drawPath(toe_sole)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc("#FFFFFF", 0.58)))
    painter.drawEllipse(QPointF(9.5, -5.6), 3.6, 1.6)

    painter.restore()


# ---------------------------------------------------------------------------
# 1. ankle_pump — 踝泵促循环
# ---------------------------------------------------------------------------


class AnklePumpCardRenderer(BaseExerciseCardRenderer):
    """Side-profile ankle smoothly flexing up-down with glowing rising venous droplets."""

    spec = ExerciseCardSpec(
        exercise_id="ankle_pump",
        category="下肢循环",
        accent_hex="#0D9488",
        accent2_hex="#38BDF8",
        bg_light_hex="#E6FAF7",
        bg_dark_hex="#0A2125",
        ink_light_hex="#124247",
        ink_dark_hex="#CEF6F0",
        title_short="踝泵促循环",
        duration_sec=48,
        stealth=True,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        ink = _outline_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        rim = lighten(accent2, 0.58) if is_dark else None

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.56, 0.56),
            glow_radius=0.72,
            show_horizon=True,
            horizon_y=0.80,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                _STAGE_RECT,
                accent2 if is_dark else accent,
                t,
                seeds=(
                    (0.18, 0.30, 0.65, 0.08),
                    (0.84, 0.34, 0.78, 0.36),
                    (0.76, 0.76, 0.55, 0.64),
                    (0.32, 0.78, 0.48, 0.85),
                ),
                max_radius=12.0,
                alpha=0.18 if is_dark else 0.13,
            )

            # Smooth dorsiflex (-30°) <-> plantarflex (+27°) pump cycle
            pump = ease_in_out(ping_pong(t, 3.2))  # 0 = dorsi(勾), 1 = plantar(绷)
            foot_angle = -30.0 + 57.0 * pump
            pivot = QPointF(94.0, 69.0)

            # Soft plush bolster pillow nestled directly under the ankle heel
            pad_rect = QRectF(59.0, 81.0, 56.0, 13.0)
            draw_floor_shadow(
                painter,
                92.0,
                95.5,
                46.0,
                5.2,
                darken(accent, 0.38),
                alpha=0.26 if is_dark else 0.15,
            )
            pad_grad = QLinearGradient(pad_rect.left(), pad_rect.top(), pad_rect.left(), pad_rect.bottom())
            pad_grad.setColorAt(0.0, mix_color("#D9F6F0" if not is_dark else "#287C86", accent2, 0.18))
            pad_grad.setColorAt(1.0, mix_color("#AEE5DA" if not is_dark else "#18535B", accent, 0.28))
            painter.setBrush(QBrush(pad_grad))
            painter.setPen(ink_pen(ink, 1.6, alpha=0.72))
            painter.drawRoundedRect(pad_rect, 6.5, 6.5)
            # Subtle bolster specular highlight line
            painter.setPen(ink_pen("#FFFFFF", 1.3, alpha=0.45 if not is_dark else 0.25))
            painter.drawLine(QPointF(68.0, 84.5), QPointF(106.0, 84.5))

            # Faint curved ghost range fan showing full flex sweep
            fan_rect = QRectF(pivot.x() - 48.0, pivot.y() - 48.0, 96.0, 96.0)
            fan = QPainterPath()
            fan.moveTo(pivot)
            fan.arcTo(fan_rect, -27.0, 57.0)
            fan.closeSubpath()
            fan_grad = QRadialGradient(pivot, 52.0)
            fan_grad.setColorAt(0.0, qc(accent2, 0.0))
            fan_grad.setColorAt(0.65, qc(accent, 0.12 if is_dark else 0.09))
            fan_grad.setColorAt(1.0, qc(accent2, 0.25 if is_dark else 0.18))
            painter.setBrush(QBrush(fan_grad))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(fan)

            # Ghost extreme-pose footprints
            _draw_side_bare_foot(
                painter,
                pivot,
                -30.0,
                qc(accent, 0.24),
                qc(accent2, 0.15),
                accent2 if is_dark else accent,
                alpha=0.25 if pump > 0.3 else 0.10,
                outline_w=1.2,
            )
            _draw_side_bare_foot(
                painter,
                pivot,
                27.0,
                qc(accent2, 0.24),
                qc(accent, 0.15),
                accent2,
                alpha=0.25 if pump < 0.7 else 0.10,
                outline_w=1.2,
            )

            # Subtle pulsing muscle wave ribbons trailing behind the calf belly
            squeeze = math.sin(math.pi * pump)
            wave_col = mix_color(accent, accent2, 0.45)
            wave_pts = [
                QPointF(38.0 - 2.4 * squeeze, 32.0),
                QPointF(45.0 - 4.0 * squeeze, 44.0),
                QPointF(56.0 - 3.0 * squeeze, 55.0),
                QPointF(68.0 - 1.5 * squeeze, 65.0),
            ]
            draw_wave_ribbon(
                painter,
                wave_pts,
                wave_col,
                width=2.1,
                alpha=0.38 + 0.40 * squeeze,
            )
            wave_pts2 = [QPointF(p.x() - 7.5, p.y() + 4.0) for p in wave_pts[0:3]]
            draw_wave_ribbon(
                painter,
                wave_pts2,
                lighten(accent2, 0.22) if is_dark else accent2,
                width=1.45,
                alpha=0.24 + 0.28 * squeeze,
            )

            # Plush organic calf + ankle silhouette (shifted down/right clear of top-left badge!)
            calf_bulge = 4.2 * squeeze
            shin = QPainterPath()
            shin.moveTo(64.0, 19.0)
            shin.cubicTo(77.0, 34.0, 91.0, 50.0, 102.0, 62.5)
            shin.lineTo(82.0, 71.5)
            shin.cubicTo(
                69.5 - calf_bulge * 0.55,
                60.0,
                48.0 - calf_bulge * 1.45,
                48.0,
                42.0 - calf_bulge * 0.35,
                27.0,
            )
            shin.closeSubpath()

            skin_t = _skin_fill(is_dark)
            skin_b = _skin_shade(is_dark)
            s_grad = QLinearGradient(50.0, 26.0, 94.0, 64.0)
            s_grad.setColorAt(0.0, skin_t)
            s_grad.setColorAt(1.0, skin_b)
            painter.setBrush(QBrush(s_grad))
            painter.setPen(ink_pen(ink, 2.0))
            painter.drawPath(shin)

            # Glowing venous-return flow path INSIDE calf (rising droplets -> knee!)
            vein_p0 = QPointF(83.5, 64.0)
            vein_p1 = QPointF(62.0 - calf_bulge * 0.65, 44.0)
            vein_p2 = QPointF(52.0, 23.0)
            vein = QPainterPath()
            vein.moveTo(vein_p0)
            vein.quadTo(vein_p1, vein_p2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(accent2, 5.8, alpha=0.18 if not is_dark else 0.30))
            painter.drawPath(vein)
            painter.setPen(
                ink_pen(lighten(accent2, 0.30), 1.45, style=Qt.PenStyle.DashLine, alpha=0.68)
            )
            painter.drawPath(vein)

            # Rising luminous teardrop venous-return droplets along the calf curve
            for i in range(4):
                u = cycle_phase(t, 1.80, i / 4.0)
                om = 1.0 - u
                dx = om * om * vein_p0.x() + 2 * om * u * vein_p1.x() + u * u * vein_p2.x()
                dy = om * om * vein_p0.y() + 2 * om * u * vein_p1.y() + u * u * vein_p2.y()
                fade = math.sin(math.pi * u)
                r = 3.3 + 1.4 * fade
                drop_col = mix_color(accent, lighten(accent2, 0.50), u)
                rg = QRadialGradient(QPointF(dx, dy), r * 2.6)
                rg.setColorAt(0.0, qc(drop_col, 0.72 * fade))
                rg.setColorAt(1.0, qc(drop_col, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(rg))
                painter.drawEllipse(QPointF(dx, dy), r * 2.6, r * 2.6)

                tx = 2 * om * (vein_p1.x() - vein_p0.x()) + 2 * u * (vein_p2.x() - vein_p1.x())
                ty = 2 * om * (vein_p1.y() - vein_p0.y()) + 2 * u * (vein_p2.y() - vein_p1.y())
                ang = math.degrees(math.atan2(ty, tx)) + 90.0
                painter.save()
                painter.translate(dx, dy)
                painter.rotate(ang)
                drop = QPainterPath()
                drop.moveTo(0.0, -r * 1.48)
                drop.cubicTo(r * 0.95, -r * 0.25, r * 0.92, r * 0.95, 0.0, r * 0.95)
                drop.cubicTo(-r * 0.92, r * 0.95, -r * 0.95, -r * 0.25, 0.0, -r * 1.48)
                drop.closeSubpath()
                painter.setBrush(QBrush(lighten(drop_col, 0.45)))
                painter.setPen(ink_pen("#FFFFFF", 0.85, alpha=0.88 * fade))
                painter.drawPath(drop)
                painter.restore()

            # Active hinged foot
            _draw_side_bare_foot(
                painter,
                pivot,
                foot_angle,
                skin_t,
                skin_b,
                ink,
                highlight_rim=rim,
                sole_accent=accent2 if is_dark else accent,
                draw_sock_heel=True,
                sock_color=(
                    mix_color("#FFFFFF", accent, 0.24)
                    if not is_dark
                    else mix_color("#2A848F", accent2, 0.32)
                ),
                outline_w=2.0,
            )

            # Luminous plush ribbed ankle cuff hiding seam cleanly
            cuff_col = qc("#FFFFFF" if not is_dark else "#237882")
            stripe_col = qc(lighten(accent2, 0.28) if is_dark else accent, 0.90)
            _draw_ribbed_cuff(
                painter,
                QPointF(89.0, 62.0),
                -26.0,
                31.0,
                14.0,
                cuff_col,
                stripe_col,
                ink,
            )

            # Cozy knee-band sock top tucked neatly near upper center-left
            _draw_ribbed_cuff(
                painter,
                QPointF(54.0, 24.5),
                -26.0,
                29.0,
                11.0,
                qc("#CCF5EE" if not is_dark else "#1F6D77"),
                qc(accent2 if is_dark else accent, 0.78),
                ink,
                outline_w=1.65,
            )

            # Glowing curved motion arrows right outside the toes
            draw_arc_arrow(
                painter,
                pivot,
                62.0,
                62.0,
                -24.0,
                50.0,
                lighten(accent, 0.38) if is_dark else accent,
                width=2.35,
                head_size=6.2,
                alpha=0.92 if pump < 0.5 else 0.40,
                glow=True,
            )
            draw_arc_arrow(
                painter,
                pivot,
                62.0,
                62.0,
                26.0,
                -50.0,
                lighten(accent2, 0.30) if is_dark else accent2,
                width=2.35,
                head_size=6.2,
                alpha=0.92 if pump >= 0.5 else 0.40,
                glow=True,
            )

            # Twinkling circulation sparkles lifting off the calf
            sp_u = cycle_phase(t, 2.3, 0.15)
            draw_sparkle(
                painter,
                QPointF(36.0 + 2.5 * math.sin(t * 2.1), 43.0 - 9.0 * sp_u),
                3.8 + 1.8 * math.sin(math.pi * sp_u),
                lighten(accent2, 0.40),
                rotation_deg=sp_u * 40.0,
                alpha=0.88 * math.sin(math.pi * sp_u),
            )
            sp_v = cycle_phase(t, 2.7, 0.62)
            draw_sparkle(
                painter,
                QPointF(44.0, 58.0 - 8.0 * sp_v),
                3.1 + 1.4 * math.sin(math.pi * sp_v),
                lighten(accent, 0.42),
                rotation_deg=-sp_v * 35.0,
                alpha=0.78 * math.sin(math.pi * sp_v),
            )


# ---------------------------------------------------------------------------
# 2. heel_raise — 坐姿提踵
# ---------------------------------------------------------------------------


def _draw_spring_coil(
    painter: QPainter,
    x: float,
    bottom_y: float,
    top_y: float,
    color: QColor,
    *,
    loops: int = 4,
    half_width: float = 7.5,
    alpha: float = 0.85,
) -> None:
    """Draw a springy vertical helix coil anchored to a tiny cushion pad."""
    span = max(6.0, bottom_y - top_y)
    step = span / loops
    path = QPainterPath()
    path.moveTo(x, bottom_y)
    for i in range(loops):
        y0 = bottom_y - i * step
        y_mid = y0 - step * 0.5
        y1 = y0 - step
        dir_x = half_width if (i % 2 == 0) else -half_width
        path.cubicTo(x + dir_x, y0 - step * 0.15, x + dir_x, y_mid + step * 0.12, x, y_mid)
        path.cubicTo(x - dir_x, y_mid - step * 0.15, x - dir_x, y1 + step * 0.12, x, y1)

    painter.save()
    # Tiny glowing anchor base cap
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc(color, alpha * 0.42)))
    painter.drawEllipse(QPointF(x, bottom_y + 0.5), half_width * 0.95, 2.2)

    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(color, 4.4, alpha=alpha * 0.25))
    painter.drawPath(path)
    painter.setPen(ink_pen(color, 2.0, alpha=alpha))
    painter.drawPath(path)
    painter.restore()


class HeelRaiseCardRenderer(BaseExerciseCardRenderer):
    """Side-profile dual sneakers rising on tiptoes with spring coils & ground ripples."""

    spec = ExerciseCardSpec(
        exercise_id="heel_raise",
        category="下肢循环",
        accent_hex="#059669",
        accent2_hex="#34D399",
        bg_light_hex="#E7FAF1",
        bg_dark_hex="#09231C",
        ink_light_hex="#134234",
        ink_dark_hex="#CBF6E6",
        title_short="坐姿提踵",
        duration_sec=45,
        stealth=True,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        ink = _outline_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        rim = lighten(accent2, 0.55) if is_dark else None

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.50, 0.58),
            glow_radius=0.72,
            show_horizon=True,
            horizon_y=0.79,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                _STAGE_RECT,
                accent2 if is_dark else accent,
                t,
                seeds=(
                    (0.16, 0.34, 0.62, 0.14),
                    (0.84, 0.30, 0.72, 0.44),
                    (0.50, 0.18, 0.42, 0.72),
                ),
                max_radius=12.0,
                alpha=0.17 if is_dark else 0.12,
            )

            # Raise smoothly, pause slightly at high tiptoe, lower softly
            ph = cycle_phase(t, 3.0)
            if ph < 0.40:
                lift = ease_in_out(ph / 0.40)
            elif ph < 0.60:
                lift = 1.0 - 0.03 * math.sin((ph - 0.40) / 0.20 * math.pi)
            else:
                lift = 1.0 - ease_in_out((ph - 0.60) / 0.40)

            heel_deg = 32.0 * lift
            heel_rise_px = 40.0 * math.sin(math.radians(heel_deg))

            floor_y = 93.0
            back_toe = QPointF(126.0, floor_y - 7.0)
            front_toe = QPointF(98.0, floor_y - 1.5)

            # Pulsing flat elliptical ground shadow waves under tiptoes
            for i in range(2):
                u = cycle_phase(t, 1.9, i * 0.5)
                rx = 20.0 + 38.0 * ease_in_out(u)
                ry = 4.2 + 5.8 * ease_in_out(u)
                fade = (1.0 - u) * math.sin(math.pi * min(1.0, u * 1.25))
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(
                    ink_pen(
                        lighten(accent2, 0.18) if is_dark else accent,
                        1.8 - 0.6 * u,
                        alpha=(0.60 if is_dark else 0.44) * fade * (0.55 + 0.45 * lift),
                    )
                )
                painter.drawEllipse(QPointF(112.0, floor_y + 1.5), rx, ry)
                painter.restore()

            # Soft contact shadows shrinking slightly under lifted heels
            draw_floor_shadow(
                painter,
                back_toe.x() - 12.0 + 8.0 * lift,
                back_toe.y() + 4.0,
                30.0 - 11.0 * lift,
                4.2,
                darken(accent, 0.45),
                alpha=0.18,
            )
            draw_floor_shadow(
                painter,
                front_toe.x() - 12.0 + 9.0 * lift,
                front_toe.y() + 4.2,
                34.0 - 12.0 * lift,
                5.0,
                darken(accent, 0.45),
                alpha=0.24,
            )

            # Springy rebound coils under both heels
            back_spring_top = back_toe.y() - heel_rise_px * 0.85 + 2.0
            _draw_spring_coil(
                painter,
                back_toe.x() - 31.0,
                back_toe.y() + 2.5,
                min(back_toe.y() - 3.5, back_spring_top),
                mix_color(accent, accent2, 0.55),
                loops=3,
                half_width=5.4,
                alpha=0.30 + 0.48 * lift,
            )
            front_spring_top = front_toe.y() - heel_rise_px + 2.5
            _draw_spring_coil(
                painter,
                front_toe.x() - 33.0,
                front_toe.y() + 3.0,
                min(front_toe.y() - 3.5, front_spring_top),
                lighten(accent2, 0.28) if is_dark else accent,
                loops=4,
                half_width=6.6,
                alpha=0.38 + 0.58 * lift,
            )

            # Compute rising ankle attachment points for the vertical lower legs
            b_rad = math.radians(heel_deg)
            back_ankle_x = back_toe.x() - 29.0 * math.cos(b_rad) * 0.90 + 14.0 * math.sin(b_rad) * 0.90
            back_ankle_y = back_toe.y() - 29.0 * math.sin(b_rad) * 0.90 - 15.0 * math.cos(b_rad) * 0.90
            front_ankle_x = front_toe.x() - 29.0 * math.cos(b_rad) + 14.0 * math.sin(b_rad)
            front_ankle_y = front_toe.y() - 29.0 * math.sin(b_rad) - 15.5 * math.cos(b_rad)

            # --- Back leg extending naturally past top edge (no harsh floating chop!) ---
            skin_back = mix_color(_skin_fill(is_dark), self.spec.bg(is_dark), 0.20)
            b_leg = QPainterPath()
            b_leg.moveTo(back_ankle_x - 11.0, -4.0)
            b_leg.lineTo(back_ankle_x + 12.0, -4.0)
            b_leg.cubicTo(
                back_ankle_x + 12.5,
                28.0,
                back_ankle_x + 10.2,
                back_ankle_y - 10.0,
                back_ankle_x + 9.0,
                back_ankle_y + 2.0,
            )
            b_leg.lineTo(back_ankle_x - 8.5, back_ankle_y + 2.0)
            b_leg.cubicTo(
                back_ankle_x - 14.5,
                back_ankle_y - 18.0,
                back_ankle_x - 16.0,
                24.0,
                back_ankle_x - 11.0,
                -4.0,
            )
            b_leg.closeSubpath()
            painter.setBrush(QBrush(skin_back))
            painter.setPen(ink_pen(ink, 1.65, alpha=0.76))
            painter.drawPath(b_leg)

            # Cozy jogger trouser hem band near top of back leg
            b_hem = QPainterPath()
            b_hem.moveTo(back_ankle_x - 14.2, -4.0)
            b_hem.lineTo(back_ankle_x + 13.8, -4.0)
            b_hem.lineTo(back_ankle_x + 13.2, 16.5)
            b_hem.quadTo(back_ankle_x, 20.0, back_ankle_x - 13.5, 16.5)
            b_hem.closeSubpath()
            painter.setBrush(QBrush(qc("#B8E6D2" if not is_dark else "#1B5E4A")))
            painter.setPen(ink_pen(ink, 1.6, alpha=0.80))
            painter.drawPath(b_hem)

            _draw_ribbed_cuff(
                painter,
                QPointF(back_ankle_x + 0.5, back_ankle_y - 3.0),
                0.0,
                22.0,
                11.0,
                mix_color("#E4F7EF" if not is_dark else "#1F6D56", accent, 0.22),
                qc(accent2 if is_dark else accent, 0.72),
                ink,
                outline_w=1.5,
            )
            _draw_side_sneaker(
                painter,
                back_toe,
                heel_deg,
                mix_color("#D8F5E8" if not is_dark else "#23785E", accent, 0.22),
                mix_color("#B4E5D0" if not is_dark else "#165240", accent, 0.24),
                lighten(accent2, 0.12) if is_dark else mix_color(accent, accent2, 0.35),
                qc("#FFFFFF" if not is_dark else "#D8F6EA"),
                ink,
                scale=0.90,
                outline_w=1.65,
                alpha=0.90,
                show_laces=False,
            )

            # --- Front hero leg extending seamlessly past top edge ---
            bulge = 3.8 * lift
            f_leg = QPainterPath()
            f_leg.moveTo(front_ankle_x - 12.5, -4.0)
            f_leg.lineTo(front_ankle_x + 13.0, -4.0)
            f_leg.cubicTo(
                front_ankle_x + 13.5,
                28.0,
                front_ankle_x + 10.8,
                front_ankle_y - 10.0,
                front_ankle_x + 9.5,
                front_ankle_y + 2.5,
            )
            f_leg.lineTo(front_ankle_x - 9.2, front_ankle_y + 2.5)
            f_leg.cubicTo(
                front_ankle_x - 16.5 - bulge * 0.5,
                front_ankle_y - 18.0,
                front_ankle_x - 19.0 - bulge * 1.15,
                24.0,
                front_ankle_x - 12.5,
                -4.0,
            )
            f_leg.closeSubpath()
            lg = QLinearGradient(front_ankle_x - 14.0, 22.0, front_ankle_x + 11.0, front_ankle_y)
            lg.setColorAt(0.0, _skin_fill(is_dark))
            lg.setColorAt(1.0, _skin_shade(is_dark))
            painter.setBrush(QBrush(lg))
            painter.setPen(ink_pen(ink, 2.0))
            painter.drawPath(f_leg)

            # Cozy rounded jogger/shorts cuff hem at top of front leg
            f_hem = QPainterPath()
            f_hem.moveTo(front_ankle_x - 16.5, -4.0)
            f_hem.lineTo(front_ankle_x + 15.2, -4.0)
            f_hem.lineTo(front_ankle_x + 14.6, 17.5)
            f_hem.quadTo(front_ankle_x - 0.5, 22.0, front_ankle_x - 15.6, 17.5)
            f_hem.closeSubpath()
            h_grad = QLinearGradient(front_ankle_x - 15.0, 0.0, front_ankle_x + 15.0, 18.0)
            h_grad.setColorAt(0.0, qc("#DDF8EC" if not is_dark else "#2B8A6E"))
            h_grad.setColorAt(1.0, qc("#A8E4CB" if not is_dark else "#1C6650"))
            painter.setBrush(QBrush(h_grad))
            painter.setPen(ink_pen(ink, 1.9))
            painter.drawPath(f_hem)
            # Tiny hem stitch stripe
            painter.setPen(ink_pen(accent2 if is_dark else accent, 1.4, style=Qt.PenStyle.DashLine, alpha=0.68))
            painter.drawLine(QPointF(front_ankle_x - 13.0, 14.5), QPointF(front_ankle_x + 12.2, 14.5))

            # Subtle calf activation arc lines during raise
            if lift > 0.2:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(lighten(accent2, 0.20) if is_dark else accent2, 1.9, alpha=0.74 * lift))
                cal_arc = QPainterPath()
                cal_arc.moveTo(front_ankle_x - 21.5 - bulge * 0.4, 29.0)
                cal_arc.quadTo(
                    front_ankle_x - 28.0 - bulge * 0.65,
                    42.0,
                    front_ankle_x - 20.5 - bulge * 0.3,
                    54.0,
                )
                painter.drawPath(cal_arc)

            _draw_ribbed_cuff(
                painter,
                QPointF(front_ankle_x + 0.5, front_ankle_y - 3.5),
                0.0,
                25.0,
                13.0,
                qc("#FFFFFF" if not is_dark else "#258266"),
                qc(lighten(accent2, 0.25) if is_dark else accent, 0.90),
                ink,
                outline_w=1.85,
            )
            _draw_side_sneaker(
                painter,
                front_toe,
                heel_deg,
                qc("#FFFFFF" if not is_dark else "#2F9677"),
                qc("#CBEFE1" if not is_dark else "#1D6952"),
                lighten(accent2, 0.16) if is_dark else accent,
                qc("#FFFFFF" if not is_dark else "#E6FAF2"),
                ink,
                scale=1.02,
                outline_w=2.0,
                highlight_rim=rim,
            )

            # Crisp upward / downward lift arrow along the left side
            is_rising = ph < 0.50
            arrow_color = lighten(accent2, 0.28) if is_dark else accent
            if is_rising:
                draw_motion_arrow(
                    painter,
                    QPointF(34.0, 82.0),
                    QPointF(34.0, 46.0),
                    arrow_color,
                    width=2.5,
                    head_size=6.6,
                    alpha=0.92,
                )
            else:
                draw_motion_arrow(
                    painter,
                    QPointF(34.0, 46.0),
                    QPointF(34.0, 82.0),
                    lighten(accent2, 0.22) if is_dark else accent2,
                    width=2.3,
                    head_size=6.2,
                    alpha=0.82,
                    dashed=True,
                )

            if lift > 0.62:
                burst = (lift - 0.62) / 0.38
                draw_sparkle(
                    painter,
                    QPointF(front_toe.x() + 24.0, front_toe.y() - 10.0),
                    3.4 + 2.8 * burst,
                    lighten(accent2, 0.48),
                    rotation_deg=18.0 * burst,
                    alpha=0.94 * burst,
                )
                draw_sparkle(
                    painter,
                    QPointF(front_toe.x() - 48.0, front_toe.y() - heel_rise_px - 18.0),
                    2.8 + 2.2 * burst,
                    lighten(accent, 0.50),
                    rotation_deg=-15.0 * burst,
                    alpha=0.88 * burst,
                )


# ---------------------------------------------------------------------------
# 3. ankle_circle — 脚踝画圈
# ---------------------------------------------------------------------------


class AnkleCircleCardRenderer(BaseExerciseCardRenderer):
    """3/4 lifted ankle orbiting a luminous 360° dashed ring with comet spark trail."""

    spec = ExerciseCardSpec(
        exercise_id="ankle_circle",
        category="下肢循环",
        accent_hex="#0284C7",
        accent2_hex="#22D3EE",
        bg_light_hex="#E5F4FE",
        bg_dark_hex="#0A1D30",
        ink_light_hex="#123854",
        ink_dark_hex="#C9EAFF",
        title_short="脚踝画圈",
        duration_sec=48,
        stealth=True,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        ink = _outline_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        rim = lighten(accent2, 0.58) if is_dark else None

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.54, 0.58),
            glow_radius=0.72,
            show_grid=True,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                _STAGE_RECT,
                accent2,
                t,
                seeds=(
                    (0.20, 0.72, 0.62, 0.12),
                    (0.84, 0.28, 0.76, 0.42),
                    (0.82, 0.78, 0.50, 0.74),
                ),
                max_radius=11.0,
                alpha=0.18 if is_dark else 0.13,
            )

            # Soft suspended cloud shadow far below showing foot floats freely
            draw_floor_shadow(
                painter,
                116.0,
                104.0,
                46.0,
                5.0,
                darken(accent, 0.45),
                alpha=0.18 if is_dark else 0.12,
            )

            # Orbit ellipse offset slightly right/lower of ankle so 3/4 foot stays expressive at EVERY angle!
            oc = QPointF(116.0, 76.0)
            rx = 44.0
            ry = 15.5
            tilt_rad = math.radians(-5.0)
            ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

            def orbit_pt(theta: float) -> QPointF:
                lx = math.cos(theta) * rx
                ly = math.sin(theta) * ry
                return QPointF(oc.x() + lx * ct - ly * st, oc.y() + lx * st + ly * ct)

            # Alternate smooth CW (4s) -> CCW (4s) matching exercises.py!
            full_ph = cycle_phase(t, 8.0)
            is_cw = full_ph < 0.5
            dir_sign = 1.0 if is_cw else -1.0
            local_u = (full_ph * 2.0) if is_cw else ((full_ph - 0.5) * 2.0)
            theta = dir_sign * (local_u * 2.0 * math.pi) + math.radians(18.0)
            toe_pos = orbit_pt(theta)

            ring_path = QPainterPath()
            steps = 64
            for i in range(steps + 1):
                p = orbit_pt(2.0 * math.pi * i / steps)
                if i == 0:
                    ring_path.moveTo(p)
                else:
                    ring_path.lineTo(p)
            ring_path.closeSubpath()

            # Soft glowing orbital disc inside ring for depth
            disc_grad = QRadialGradient(oc, rx * 1.05)
            disc_grad.setColorAt(0.0, qc(accent2, 0.11 if is_dark else 0.08))
            disc_grad.setColorAt(1.0, qc(accent2, 0.0))
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(disc_grad))
            painter.drawPath(ring_path)

            # Full 360° dashed orbit track
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(accent2, 5.2, alpha=0.14 if is_dark else 0.09))
            painter.drawPath(ring_path)
            pen_dash = ink_pen(
                lighten(accent2, 0.35) if is_dark else accent,
                1.95,
                style=Qt.PenStyle.CustomDashLine,
                alpha=0.66 if is_dark else 0.56,
            )
            pen_dash.setDashPattern([4.5, 3.8])
            painter.setPen(pen_dash)
            painter.drawPath(ring_path)
            painter.restore()

            # Trailing bright comet arc behind toe (~138°)
            trail_span = math.radians(138.0)
            segs = 24
            for i in range(segs):
                f0 = i / segs
                f1 = (i + 1) / segs
                a0 = theta - dir_sign * trail_span * (1.0 - f0)
                a1 = theta - dir_sign * trail_span * (1.0 - f1)
                c = mix_color(accent, lighten(accent2, 0.56), f1)
                painter.setPen(ink_pen(c, 1.5 + 3.4 * f1, alpha=0.16 + 0.80 * (f1 * f1)))
                painter.drawLine(orbit_pt(a0), orbit_pt(a1))

            # Crisp directional chevron embedded opposite the comet
            chev_a = theta + dir_sign * math.radians(132.0)
            c_p0 = orbit_pt(chev_a - dir_sign * 0.16)
            c_tip = orbit_pt(chev_a)
            tang = math.atan2(c_tip.y() - c_p0.y(), c_tip.x() - c_p0.x())
            wing = math.radians(32.0)
            chev_col = lighten(accent2, 0.38) if is_dark else accent
            painter.setPen(ink_pen(chev_col, 2.2, alpha=0.88))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ch = QPainterPath()
            ch.moveTo(
                c_tip.x() - math.cos(tang - wing) * 6.5,
                c_tip.y() - math.sin(tang - wing) * 6.5,
            )
            ch.lineTo(c_tip)
            ch.lineTo(
                c_tip.x() - math.cos(tang + wing) * 6.5,
                c_tip.y() - math.sin(tang + wing) * 6.5,
            )
            painter.drawPath(ch)

            # Fixed calf descending smoothly from top edge (offset left so foot angles 3/4 gracefully!)
            ankle = QPointF(92.0, 34.0)
            shin = QPainterPath()
            shin.moveTo(75.0, -4.0)
            shin.lineTo(101.0, -4.0)
            shin.cubicTo(103.0, 13.0, 104.0, 25.0, 103.5, 34.0)
            shin.lineTo(80.5, 34.0)
            shin.cubicTo(75.5, 21.0, 73.0, 9.0, 75.0, -4.0)
            shin.closeSubpath()
            sg = QLinearGradient(77.0, 10.0, 100.0, 33.0)
            sg.setColorAt(0.0, _skin_fill(is_dark))
            sg.setColorAt(1.0, _skin_shade(is_dark))
            painter.setBrush(QBrush(sg))
            painter.setPen(ink_pen(ink, 2.0))
            painter.drawPath(shin)

            # Cozy shorts/pant cuff band tucked cleanly near top of leg
            hem = QPainterPath()
            hem.moveTo(72.0, -4.0)
            hem.lineTo(104.0, -4.0)
            hem.lineTo(103.5, 13.5)
            hem.quadTo(88.0, 17.0, 72.5, 13.5)
            hem.closeSubpath()
            painter.setBrush(QBrush(qc("#CBE9FB" if not is_dark else "#1E5B88")))
            painter.setPen(ink_pen(ink, 1.8))
            painter.drawPath(hem)

            # Luminous fixed-ankle pivot halo ("固定小腿")
            draw_pulse_rings(
                painter,
                ankle,
                11.0,
                21.0,
                2,
                lighten(accent2, 0.25) if is_dark else accent2,
                t,
                period=2.4,
                width=1.4,
                alpha=0.40,
            )

            # Expressive 3/4 cozy foot connecting stationary ankle -> orbiting toe_pos!
            vec = QPointF(toe_pos.x() - ankle.x(), toe_pos.y() - ankle.y())
            dist = max(22.0, math.hypot(vec.x(), vec.y()))
            ux, uy = vec.x() / dist, vec.y() / dist
            nx, ny = -uy, ux

            mid = QPointF(ankle.x() + vec.x() * 0.56, ankle.y() + vec.y() * 0.56)
            heel_w = 11.8
            ball_w = 13.4

            p_hl = QPointF(ankle.x() - nx * heel_w, ankle.y() - ny * heel_w)
            p_hr = QPointF(ankle.x() + nx * heel_w, ankle.y() + ny * heel_w)
            p_ml = QPointF(mid.x() - nx * (ball_w * 0.94), mid.y() - ny * (ball_w * 0.94))
            p_mr = QPointF(mid.x() + nx * (ball_w * 0.94), mid.y() + ny * (ball_w * 0.94))
            p_tl = QPointF(
                toe_pos.x() - ux * 6.5 - nx * (ball_w * 0.86),
                toe_pos.y() - uy * 6.5 - ny * (ball_w * 0.86),
            )
            p_tr = QPointF(
                toe_pos.x() - ux * 6.5 + nx * (ball_w * 0.86),
                toe_pos.y() - uy * 6.5 + ny * (ball_w * 0.86),
            )

            foot_p = QPainterPath()
            foot_p.moveTo(p_hl)
            foot_p.quadTo(p_ml, p_tl)
            foot_p.cubicTo(
                QPointF(
                    toe_pos.x() + ux * 5.6 - nx * 5.8,
                    toe_pos.y() + uy * 5.6 - ny * 5.8,
                ),
                QPointF(
                    toe_pos.x() + ux * 5.6 + nx * 5.8,
                    toe_pos.y() + uy * 5.6 + ny * 5.8,
                ),
                p_tr,
            )
            foot_p.quadTo(p_mr, p_hr)
            foot_p.closeSubpath()

            fg = QLinearGradient(ankle, toe_pos)
            fg.setColorAt(0.0, _skin_fill(is_dark))
            fg.setColorAt(0.62, mix_color(_skin_fill(is_dark), "#FFFFFF", 0.16 if not is_dark else 0.04))
            fg.setColorAt(1.0, _skin_shade(is_dark))
            painter.setBrush(QBrush(fg))
            painter.setPen(ink_pen(ink, 2.0))
            painter.drawPath(foot_p)

            # Cute sporty toe-sock cap at the front of the foot for unmistakable orientation
            cap_p = QPainterPath()
            c_base = QPointF(toe_pos.x() - ux * 11.0, toe_pos.y() - uy * 11.0)
            cap_p.moveTo(c_base.x() - nx * 10.6, c_base.y() - ny * 10.6)
            cap_p.quadTo(
                c_base.x() + ux * 4.5,
                c_base.y() + uy * 4.5,
                c_base.x() + nx * 10.6,
                c_base.y() + ny * 10.6,
            )
            cap_p.cubicTo(
                QPointF(
                    toe_pos.x() + ux * 4.6 + nx * 5.4,
                    toe_pos.y() + uy * 4.6 + ny * 5.4,
                ),
                QPointF(
                    toe_pos.x() + ux * 4.6 - nx * 5.4,
                    toe_pos.y() + uy * 4.6 - ny * 5.4,
                ),
                QPointF(c_base.x() - nx * 10.6, c_base.y() - ny * 10.6),
            )
            cap_p.closeSubpath()
            painter.setBrush(QBrush(qc(lighten(accent2, 0.22) if is_dark else accent, 0.85)))
            painter.setPen(ink_pen(ink, 1.3, alpha=0.55))
            painter.drawPath(cap_p)

            if rim is not None:
                painter.setPen(ink_pen(rim, 1.4, alpha=0.65))
                painter.drawLine(
                    QPointF(
                        ankle.x() + vec.x() * 0.22 - nx * 4.8,
                        ankle.y() + vec.y() * 0.22 - ny * 4.8,
                    ),
                    QPointF(
                        ankle.x() + vec.x() * 0.66 - nx * 5.2,
                        ankle.y() + vec.y() * 0.66 - ny * 5.2,
                    ),
                )

            # Luminous plush ribbed ankle cuff hiding ankle seam cleanly
            _draw_ribbed_cuff(
                painter,
                QPointF(ankle.x(), ankle.y() - 1.5),
                -4.0,
                28.0,
                12.5,
                qc("#FFFFFF" if not is_dark else "#23699C"),
                qc(lighten(accent2, 0.25) if is_dark else accent, 0.90),
                ink,
                outline_w=1.85,
            )

            # Tiny fixed ankle anchor bead on left of cuff
            draw_status_dot(
                painter,
                QPointF(ankle.x() - 17.5, ankle.y() - 1.5),
                2.6,
                lighten(accent2, 0.25) if is_dark else accent,
                ring_color=accent2,
                alpha=0.92,
            )

            # Bright orbiting comet spark head + tiny stardust right at toe_pos
            cg = QRadialGradient(toe_pos, 12.0)
            cg.setColorAt(0.0, qc("#FFFFFF", 0.98))
            cg.setColorAt(0.32, qc(accent2, 0.88))
            cg.setColorAt(1.0, qc(accent2, 0.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(cg))
            painter.drawEllipse(toe_pos, 12.0, 12.0)

            draw_sparkle(
                painter,
                toe_pos,
                6.8 + 1.4 * osc(t, 0.9),
                "#FFFFFF",
                rotation_deg=t * 95.0 * dir_sign,
                alpha=0.98,
            )
            for j, lag in enumerate((0.26, 0.56)):
                sp = orbit_pt(theta - dir_sign * lag)
                draw_sparkle(
                    painter,
                    sp,
                    3.4 - j * 0.9,
                    lighten(accent2, 0.48),
                    rotation_deg=j * 32.0 + t * 50.0,
                    alpha=0.78 - j * 0.24,
                )


# ---------------------------------------------------------------------------
# 4. leg_extend — 直腿勾脚
# ---------------------------------------------------------------------------


class LegExtendCardRenderer(BaseExerciseCardRenderer):
    """Side-seated leg sweeping straight out horizontally while flexing toes back."""

    spec = ExerciseCardSpec(
        exercise_id="leg_extend",
        category="下肢循环",
        accent_hex="#0E7490",
        accent2_hex="#2DD4BF",
        bg_light_hex="#E5F6F8",
        bg_dark_hex="#082028",
        ink_light_hex="#113943",
        ink_dark_hex="#C6F0F5",
        title_short="直腿勾脚",
        duration_sec=48,
        stealth=True,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        ink = _outline_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        rim = lighten(accent2, 0.58) if is_dark else None

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.62, 0.52),
            glow_radius=0.72,
            show_horizon=True,
            horizon_y=0.83,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                _STAGE_RECT,
                accent2 if is_dark else accent,
                t,
                seeds=(
                    (0.84, 0.30, 0.72, 0.20),
                    (0.20, 0.26, 0.54, 0.55),
                    (0.76, 0.74, 0.60, 0.80),
                ),
                max_radius=12.0,
                alpha=0.18 if is_dark else 0.12,
            )

            # Extension rhythm: bend(0) -> smooth sweep straight(1) -> crisp lock hold -> lower
            ph = cycle_phase(t, 3.8)
            if ph < 0.38:
                ext = smootherstep(ph / 0.38)
            elif ph < 0.64:
                ext = 1.0
            else:
                ext = 1.0 - smootherstep((ph - 0.64) / 0.36)

            floor_y = 95.0
            draw_floor_shadow(painter, 78.0, floor_y + 1.0, 44.0, 4.6, darken(accent, 0.45), alpha=0.22)

            # --- Sleek minimalist side-profile chair ---
            chair_col = mix_color("#C6E7EC" if not is_dark else "#1F5D6E", accent, 0.24)
            chair_line = lighten(accent, 0.20) if is_dark else mix_color(ink, accent, 0.20)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(chair_line, 2.2, alpha=0.82))
            painter.drawLine(QPointF(56.0, 71.0), QPointF(48.0, floor_y - 1.0))
            painter.drawLine(QPointF(78.0, 71.0), QPointF(84.0, floor_y - 1.0))
            painter.setBrush(QBrush(chair_col))
            painter.setPen(ink_pen(ink, 1.8))
            painter.drawRoundedRect(QRectF(40.0, 64.0, 56.0, 8.5), 4.2, 4.2)
            backrest = QPainterPath()
            backrest.moveTo(43.0, 66.0)
            backrest.cubicTo(40.0, 52.0, 38.0, 38.0, 40.0, 28.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(chair_col, 6.4))
            painter.drawPath(backrest)
            painter.setPen(ink_pen(ink, 1.8))
            painter.drawPath(backrest)

            # --- Cozy rounded seated silhouette (positioned safely clear of top & bottom edges) ---
            hip = QPointF(60.0, 57.0)
            knee = QPointF(101.0, 56.0)
            sweater_col = mix_color("#FFFFFF" if not is_dark else "#2B7E91", accent, 0.16)
            pant_back = mix_color("#9CD2DC" if not is_dark else "#1A5161", accent, 0.18)
            pant_front = mix_color("#CBEBF0" if not is_dark else "#267285", accent, 0.22)

            # Resting back leg bent calmly at ~90° with foot firmly inside floor band
            painter.setPen(ink_pen(ink, 14.0))
            painter.drawLine(hip, QPointF(97.0, 57.0))
            painter.setPen(ink_pen(pant_back, 10.6))
            painter.drawLine(hip, QPointF(97.0, 57.0))
            painter.setPen(ink_pen(ink, 11.8))
            painter.drawLine(QPointF(97.0, 57.0), QPointF(97.0, 86.0))
            painter.setPen(ink_pen(pant_back, 8.6))
            painter.drawLine(QPointF(97.0, 57.0), QPointF(97.0, 86.0))
            _draw_side_sneaker(
                painter,
                QPointF(108.0, floor_y - 2.0),
                0.0,
                mix_color("#E2F4F7" if not is_dark else "#246B7D", accent, 0.16),
                pant_back,
                lighten(accent2, 0.15) if is_dark else mix_color(accent, accent2, 0.25),
                qc("#FFFFFF" if not is_dark else "#D6F3F8"),
                ink,
                scale=0.52,
                outline_w=1.45,
                alpha=0.88,
                show_laces=False,
            )

            # Cozy rounded sweater torso leaning very gently against backrest
            torso = QPainterPath()
            torso.moveTo(49.0, 59.0)
            torso.cubicTo(45.5, 49.0, 46.5, 39.0, 53.0, 35.5)
            torso.cubicTo(59.5, 33.0, 64.5, 38.0, 66.0, 48.0)
            torso.cubicTo(67.2, 54.5, 65.5, 60.5, 59.0, 62.0)
            torso.closeSubpath()
            painter.setBrush(QBrush(sweater_col))
            painter.setPen(ink_pen(ink, 1.9))
            painter.drawPath(torso)
            # Soft sweater collar accent
            painter.setPen(ink_pen(lighten(accent2, 0.22) if is_dark else accent, 2.0, alpha=0.72))
            painter.drawLine(QPointF(52.0, 36.2), QPointF(60.5, 36.0))

            # Cozy resting arm perched on chair/thigh
            painter.setPen(ink_pen(ink, 7.6))
            painter.drawLine(QPointF(56.0, 41.0), QPointF(71.0, 55.5))
            painter.setPen(ink_pen(sweater_col, 4.6))
            painter.drawLine(QPointF(56.0, 41.0), QPointF(71.0, 55.5))
            painter.setBrush(QBrush(_skin_fill(is_dark)))
            painter.setPen(ink_pen(ink, 1.45))
            painter.drawEllipse(QPointF(73.0, 56.5), 3.6, 2.8)

            # Charming profile head with rosy cheek & hair tuft
            painter.save()
            painter.translate(57.0, 24.5)
            head = QPainterPath()
            head.moveTo(-1.0, -9.2)
            head.cubicTo(5.6, -9.2, 9.2, -4.0, 8.6, -0.5)
            head.quadTo(10.8, 0.8, 8.4, 2.3)
            head.cubicTo(8.0, 6.2, 4.6, 9.0, 0.5, 8.6)
            head.cubicTo(-6.0, 8.6, -9.5, 3.6, -9.0, -2.2)
            head.cubicTo(-8.4, -7.2, -5.2, -9.2, -1.0, -9.2)
            head.closeSubpath()
            painter.setBrush(QBrush(_skin_fill(is_dark)))
            painter.setPen(ink_pen(ink, 1.85))
            painter.drawPath(head)
            hair = QPainterPath()
            hair.moveTo(-9.0, -1.2)
            hair.cubicTo(-9.4, -8.2, -3.0, -11.0, 4.6, -8.4)
            hair.cubicTo(0.8, -5.8, -4.2, -5.2, -6.5, 0.0)
            hair.closeSubpath()
            painter.setBrush(QBrush(darken(accent, 0.52) if not is_dark else qc("#103845")))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPath(hair)
            # Soft rosy cheek blush
            painter.setBrush(QBrush(qc("#FF9AA8", 0.36)))
            painter.drawEllipse(QPointF(3.6, 2.6), 2.3, 1.35)
            # Peaceful smiling closed eye
            painter.setPen(ink_pen(ink, 1.35))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(2.8, -1.6, 3.6, 2.4), 205 * 16, 130 * 16)
            painter.restore()

            # --- Active sweeping shin geometry (stays cleanly above stage bottom!) ---
            shin_len = 46.0
            shin_deg = 74.0 * (1.0 - ext)  # 74° down -> 0° horizontal lock!
            sr = math.radians(shin_deg)
            ankle = QPointF(knee.x() + math.cos(sr) * shin_len, knee.y() + math.sin(sr) * shin_len)

            # Soft wedge fan sweeping behind the raising shin
            if ext > 0.04:
                wedge = QPainterPath()
                wedge.moveTo(knee)
                w_rect = QRectF(knee.x() - shin_len, knee.y() - shin_len, shin_len * 2.0, shin_len * 2.0)
                wedge.arcTo(w_rect, -74.0, 74.0 * ext)
                wedge.closeSubpath()
                wg = QRadialGradient(knee, shin_len)
                wg.setColorAt(0.0, qc(accent2, 0.0))
                wg.setColorAt(0.6, qc(accent2, 0.11 if is_dark else 0.08))
                wg.setColorAt(1.0, qc(accent2, 0.24 if is_dark else 0.18))
                painter.setBrush(QBrush(wg))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawPath(wedge)

            # Dashed 74° extension guide arc exactly hugging the ankle path
            arc_rect = QRectF(knee.x() - shin_len, knee.y() - shin_len, shin_len * 2.0, shin_len * 2.0)
            guide = QPainterPath()
            guide.arcMoveTo(arc_rect, -74.0)
            guide.arcTo(arc_rect, -74.0, 74.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            pen_d = ink_pen(lighten(accent2, 0.25) if is_dark else accent, 1.55, style=Qt.PenStyle.CustomDashLine, alpha=0.45)
            pen_d.setDashPattern([4.0, 3.8])
            painter.setPen(pen_d)
            painter.drawPath(guide)

            if ext > 0.05:
                draw_arc_arrow(
                    painter,
                    knee,
                    shin_len,
                    shin_len,
                    -74.0,
                    74.0 * ext,
                    lighten(accent2, 0.34) if is_dark else accent2,
                    width=2.5,
                    head_size=6.2,
                    alpha=0.92,
                    glow=True,
                )

            # Soft horizontal alignment rail fading in at lock
            painter.setPen(ink_pen(lighten(accent2, 0.28) if is_dark else accent2, 1.25, style=Qt.PenStyle.DotLine, alpha=0.52 * ext))
            painter.drawLine(QPointF(104.0, knee.y()), QPointF(180.0, knee.y()))

            # Active front thigh with gentle quad activation glow
            if ext > 0.25:
                painter.setPen(ink_pen(accent2, 18.0, alpha=0.26 * ext))
                painter.drawLine(QPointF(66.0, 52.0), QPointF(98.0, 51.5))
            painter.setPen(ink_pen(ink, 15.6))
            painter.drawLine(hip, knee)
            painter.setPen(ink_pen(pant_front, 12.0))
            painter.drawLine(hip, knee)

            # Active front shin
            painter.setPen(ink_pen(ink, 13.4))
            painter.drawLine(knee, ankle)
            painter.setPen(ink_pen(pant_front, 9.8))
            painter.drawLine(knee, ankle)

            if rim is not None:
                painter.setPen(ink_pen(rim, 1.35, alpha=0.60))
                painter.drawLine(QPointF(hip.x() + 4.0, hip.y() - 5.2), QPointF(knee.x(), knee.y() - 5.2))

            # Subtle knee highlight dot
            draw_status_dot(
                painter,
                knee,
                2.8 + 1.0 * ext,
                lighten(accent2, 0.42) if ext > 0.72 else lighten(accent, 0.25),
                ring_color=accent2 if ext > 0.5 else None,
                alpha=0.90,
            )

            # Hinged bare-or-socked foot performing crisp 勾脚尖 (dorsiflex) at extension!
            dorsi_extra = 22.0 * smoothstep(clamp01((ext - 0.15) / 0.75))
            foot_world_deg = shin_deg - 90.0 - dorsi_extra
            _draw_side_bare_foot(
                painter,
                ankle,
                foot_world_deg,
                _skin_fill(is_dark),
                _skin_shade(is_dark),
                ink,
                scale=0.64,
                sole_accent=accent2,
                draw_sock_heel=True,
                sock_color=qc("#FFFFFF" if not is_dark else "#2B8094"),
                highlight_rim=rim,
                outline_w=1.8,
            )
            _draw_ribbed_cuff(
                painter,
                QPointF(ankle.x() - math.cos(sr) * 3.0, ankle.y() - math.sin(sr) * 3.0),
                shin_deg - 90.0,
                16.5,
                8.2,
                qc("#FFFFFF" if not is_dark else "#287C90"),
                qc(lighten(accent2, 0.25) if is_dark else accent, 0.90),
                ink,
                outline_w=1.5,
            )

            # Crisp curved toe-flex arrow pulling toes back toward shin near horizontal!
            if ext > 0.45:
                f_a = clamp01((ext - 0.45) / 0.40)
                draw_curved_arrow(
                    painter,
                    QPointF(ankle.x() + 18.0, ankle.y() - 20.0),
                    QPointF(ankle.x() + 9.0, ankle.y() - 34.0),
                    QPointF(ankle.x() - 6.0, ankle.y() - 28.0),
                    lighten(accent2, 0.30) if is_dark else accent2,
                    width=2.15,
                    head_size=5.4,
                    alpha=0.92 * f_a,
                )

            # Radiant lock sparkles at full horizontal extension!
            if ext > 0.80:
                lock = clamp01((ext - 0.80) / 0.20)
                pulse = 0.82 + 0.18 * osc(t, 0.7)
                draw_sparkle(
                    painter,
                    QPointF(ankle.x() + 14.0, ankle.y() - 24.0),
                    7.4 * lock * pulse,
                    lighten(accent2, 0.50),
                    rotation_deg=14.0 * osc(t, 1.4),
                    alpha=0.96 * lock,
                )
                draw_sparkle(
                    painter,
                    QPointF(knee.x(), knee.y() - 16.0),
                    4.8 * lock,
                    "#FFFFFF" if is_dark else accent,
                    rotation_deg=25.0,
                    alpha=0.86 * lock,
                )
                draw_sparkle(
                    painter,
                    QPointF(ankle.x() + 26.0, ankle.y() - 10.0),
                    3.6 * lock,
                    lighten(accent2, 0.38),
                    rotation_deg=-18.0,
                    alpha=0.80 * lock,
                )


# ---------------------------------------------------------------------------
# 5. knee_march — 坐姿踏步
# ---------------------------------------------------------------------------


def _draw_front_sneaker(
    painter: QPainter,
    center: QPointF,
    scale: float,
    tilt_deg: float,
    body_top: QColor,
    body_bot: QColor,
    accent: QColor,
    sole_color: QColor,
    ink: QColor,
    *,
    is_left: bool = True,
    outline_w: float = 1.9,
) -> None:
    """Draw a chunky front-3/4 sneaker centered around the midshoe."""
    painter.save()
    painter.translate(center)
    painter.rotate(tilt_deg)
    painter.scale(scale * (1.0 if is_left else -1.0), scale)

    # Chunky rounded outsole rim
    sole = QPainterPath()
    sole.addRoundedRect(QRectF(-17.5, 2.5, 35.0, 9.5), 4.8, 4.8)
    painter.setBrush(QBrush(sole_color))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawPath(sole)

    # Plump sporty upper dome
    upper = QPainterPath()
    upper.moveTo(-15.5, 5.0)
    upper.cubicTo(-16.8, -5.2, -11.5, -14.0, 0.0, -14.6)
    upper.cubicTo(11.8, -14.2, 16.6, -5.5, 15.5, 5.0)
    upper.closeSubpath()

    ug = QLinearGradient(-12.0, -13.0, 12.0, 5.0)
    ug.setColorAt(0.0, body_top)
    ug.setColorAt(1.0, body_bot)
    painter.setBrush(QBrush(ug))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawPath(upper)

    # Cute side racing accent stripe
    stripe = QPainterPath()
    stripe.moveTo(-14.6, 1.0)
    stripe.quadTo(-6.2, -4.4, 3.2, -2.2)
    stripe.quadTo(-6.2, 2.2, -14.4, 3.8)
    stripe.closeSubpath()
    painter.setBrush(QBrush(accent))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPath(stripe)

    # Crisp white rounded toe bumper cap
    toe = QPainterPath()
    toe.moveTo(-11.8, 4.5)
    toe.cubicTo(-11.0, -2.0, 11.0, -2.0, 11.8, 4.5)
    toe.closeSubpath()
    painter.setBrush(QBrush(sole_color))
    painter.setPen(ink_pen(ink, 1.35, alpha=0.55))
    painter.drawPath(toe)

    # Playful cross laces
    painter.setPen(ink_pen("#FFFFFF", 1.85, alpha=0.96))
    for ly in (-10.0, -6.8, -3.6):
        painter.drawLine(QPointF(-4.4, ly), QPointF(4.4, ly - 0.8))

    # Sole heel-stripe detail
    painter.setPen(ink_pen(accent, 1.9, alpha=0.88))
    painter.drawLine(QPointF(-10.5, 7.2), QPointF(10.5, 7.2))

    painter.restore()


class KneeMarchCardRenderer(BaseExerciseCardRenderer):
    """Front/3-4 alternating sneakers & knees bouncing over beat equalizer bars."""

    spec = ExerciseCardSpec(
        exercise_id="knee_march",
        category="下肢循环",
        accent_hex="#2563EB",
        accent2_hex="#14B8A6",
        bg_light_hex="#E9F2FF",
        bg_dark_hex="#0D1C36",
        ink_light_hex="#152E59",
        ink_dark_hex="#CFE2FF",
        title_short="坐姿踏步",
        duration_sec=40,
        stealth=False,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        ink = _outline_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.50, 0.56),
            glow_radius=0.76,
            show_horizon=True,
            horizon_y=0.80,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                _STAGE_RECT,
                accent2 if is_dark else accent,
                t,
                seeds=(
                    (0.16, 0.28, 0.66, 0.08),
                    (0.84, 0.32, 0.72, 0.36),
                    (0.50, 0.20, 0.50, 0.62),
                ),
                max_radius=12.0,
                alpha=0.18 if is_dark else 0.12,
            )

            # Snappy alternating march beat (1.25s per step -> 2.5s full L+R cycle)
            s = osc(t, 2.5)
            left_lift = max(0.0, s) ** 0.78
            right_lift = max(0.0, -s) ** 0.78
            step_ph = cycle_phase(t, 1.25)

            # --- Playful beat equalizer bars across the stage floor ---
            bar_count = 11
            bar_w = 6.6
            gap = 7.4
            total_w = bar_count * bar_w + (bar_count - 1) * gap
            bx0 = (STAGE_WIDTH - total_w) * 0.5
            base_y = 102.0

            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            for i in range(bar_count):
                norm = i / (bar_count - 1)
                dist_l = abs(norm - 0.30)
                dist_r = abs(norm - 0.70)
                energy_l = math.exp(-dist_l * dist_l * 18.0) * (0.35 + 0.65 * left_lift)
                energy_r = math.exp(-dist_r * dist_r * 18.0) * (0.35 + 0.65 * right_lift)
                wave = 0.22 + 0.16 * abs(math.sin(t * 5.0 + i * 0.8))
                bh = 5.5 + 19.0 * max(energy_l, energy_r, wave * 0.58)
                bar_col = mix_color(
                    lighten(accent, 0.25) if is_dark else accent,
                    lighten(accent2, 0.18) if is_dark else accent2,
                    norm,
                )
                a = 0.34 + 0.46 * max(energy_l, energy_r)
                painter.setBrush(QBrush(qc(bar_col, a if not is_dark else min(0.95, a + 0.18))))
                painter.drawRoundedRect(
                    QRectF(bx0 + i * (bar_w + gap), base_y - bh, bar_w, bh),
                    bar_w * 0.5,
                    bar_w * 0.5,
                )
            painter.restore()

            # Soft pulsing floor ripples synced to each foot's landing beat
            left_land_u = cycle_phase(t, 2.5, 0.50)
            right_land_u = cycle_phase(t, 2.5, 0.00)
            for cx, u, col in ((78.0, left_land_u, accent), (130.0, right_land_u, accent2)):
                if u < 0.65:
                    f = u / 0.65
                    rx = 16.0 + 26.0 * ease_in_out(f)
                    ry = 3.2 + 4.4 * ease_in_out(f)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(
                        ink_pen(
                            lighten(col, 0.22) if is_dark else col,
                            1.9 - 0.7 * f,
                            alpha=(1.0 - f) * 0.68,
                        )
                    )
                    painter.drawEllipse(QPointF(cx, 94.0), rx, ry)

            # Soft subtle bench cushion edge tucked behind seated legs
            seat_col = mix_color("#D4E4FC" if not is_dark else "#20447F", accent, 0.20)
            painter.setBrush(QBrush(seat_col))
            painter.setPen(ink_pen(ink, 1.5, alpha=0.55))
            painter.drawRoundedRect(QRectF(52.0, 22.0, 104.0, 16.0), 7.5, 7.5)

            # Connected seated hips/shorts emerging seamlessly from top edge (reads as real person!)
            hips = QPainterPath()
            hips.moveTo(64.0, -4.0)
            hips.lineTo(144.0, -4.0)
            hips.cubicTo(148.0, 12.0, 147.0, 24.0, 140.0, 28.0)
            hips.lineTo(68.0, 28.0)
            hips.cubicTo(61.0, 24.0, 60.0, 12.0, 64.0, -4.0)
            hips.closeSubpath()
            hip_grad = QLinearGradient(104.0, 0.0, 104.0, 28.0)
            hip_grad.setColorAt(0.0, qc("#BDD5F8" if not is_dark else "#275296"))
            hip_grad.setColorAt(1.0, qc("#D8E7FC" if not is_dark else "#2F61B0"))
            painter.setBrush(QBrush(hip_grad))
            painter.setPen(ink_pen(ink, 1.85))
            painter.drawPath(hips)

            # Render LOWER (planted) leg first so LIFTED leg pops boldly in front!
            legs = [
                (True, 78.0, left_lift, accent, accent2),
                (False, 130.0, right_lift, accent2, accent),
            ]
            legs.sort(key=lambda item: item[2])

            for is_left, cx, lift, main_c, alt_c in legs:
                side_sign = -1.0 if is_left else 1.0
                knee_y = 33.0 - 11.0 * lift
                knee_x = cx + side_sign * (2.5 * lift)
                hip_x = 82.0 if is_left else 126.0
                shoe_y = 83.0 - 25.0 * lift
                shoe_scale = 0.94 + 0.14 * lift
                tilt = side_sign * (8.5 * lift)

                draw_floor_shadow(
                    painter,
                    cx,
                    93.5,
                    22.0 - 7.5 * lift,
                    4.2,
                    darken(main_c, 0.45),
                    alpha=0.24 - 0.08 * lift,
                )

                # Continuous rounded thigh -> knee -> shin (NO lollipop circle seam!)
                pant_col = mix_color("#DCE8FA" if not is_dark else "#275296", main_c, 0.18)
                shin_c = mix_color("#CBDDF8" if not is_dark else "#214682", main_c, 0.16)
                # Outline pass
                painter.setPen(ink_pen(ink, 22.5))
                painter.drawLine(QPointF(hip_x, 12.0), QPointF(knee_x, knee_y))
                painter.setPen(ink_pen(ink, 19.0))
                painter.drawLine(QPointF(knee_x, knee_y), QPointF(cx, shoe_y - 4.0))
                # Fill pass
                painter.setPen(ink_pen(pant_col, 18.6))
                painter.drawLine(QPointF(hip_x, 12.0), QPointF(knee_x, knee_y))
                painter.setPen(ink_pen(shin_c, 15.2))
                painter.drawLine(QPointF(knee_x, knee_y), QPointF(cx, shoe_y - 4.0))

                # Subtle soft rounded knee cap highlight oval (no harsh black ring!)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(lighten(pant_col, 0.30 if not is_dark else 0.22)))
                painter.drawEllipse(
                    QPointF(knee_x, knee_y - 0.5),
                    7.8 + 1.0 * lift,
                    6.4 + 0.8 * lift,
                )
                painter.setBrush(QBrush(qc("#FFFFFF", 0.42 if not is_dark else 0.22)))
                painter.drawEllipse(QPointF(knee_x - 2.0, knee_y - 2.6), 3.4, 2.0)

                # Cute striped athletic sock cuff peeking above sneaker
                _draw_ribbed_cuff(
                    painter,
                    QPointF(cx, shoe_y - 10.5),
                    tilt * 0.4,
                    19.5 * shoe_scale,
                    9.5 * shoe_scale,
                    qc("#FFFFFF" if not is_dark else "#2B5FA8"),
                    qc(lighten(main_c, 0.25) if is_dark else main_c, 0.92),
                    ink,
                    outline_w=1.6,
                )

                # Hero sporty sneaker
                _draw_front_sneaker(
                    painter,
                    QPointF(cx, shoe_y),
                    shoe_scale,
                    tilt,
                    qc("#FFFFFF" if not is_dark else "#336EC2"),
                    mix_color("#E4EEFC" if not is_dark else "#234E8E", main_c, 0.24),
                    lighten(main_c, 0.22) if is_dark else main_c,
                    qc("#FFFFFF" if not is_dark else "#E6F0FF"),
                    ink,
                    is_left=is_left,
                    outline_w=1.9,
                )

                # Playful upward double bounce chevron flanking OUTER side of lifted knee (zero overlap!)
                if lift > 0.35:
                    pop = clamp01((lift - 0.35) / 0.65)
                    cx_c = knee_x + side_sign * 21.0
                    cy_c = knee_y + 1.0 - 4.5 * pop
                    chev_col = lighten(alt_c, 0.34) if is_dark else main_c
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    for idx, dy in enumerate((0.0, 6.2)):
                        chev = QPainterPath()
                        chev.moveTo(cx_c - 5.2, cy_c + dy + 3.2)
                        chev.lineTo(cx_c, cy_c + dy - 1.2)
                        chev.lineTo(cx_c + 5.2, cy_c + dy + 3.2)
                        painter.setPen(
                            ink_pen(
                                chev_col,
                                2.1 - idx * 0.4,
                                alpha=(0.94 - idx * 0.36) * pop,
                            )
                        )
                        painter.drawPath(chev)

                    draw_sparkle(
                        painter,
                        QPointF(cx + side_sign * 29.0, shoe_y - 8.0),
                        4.0 + 2.4 * pop,
                        lighten(alt_c, 0.44),
                        rotation_deg=22.0 * step_ph * side_sign,
                        alpha=0.94 * pop,
                    )
                    draw_sparkle(
                        painter,
                        QPointF(cx + side_sign * 24.0, max(16.0, knee_y - 15.0)),
                        2.9 + 1.5 * pop,
                        lighten(main_c, 0.46),
                        rotation_deg=-18.0 * side_sign,
                        alpha=0.78 * pop,
                    )


# ---------------------------------------------------------------------------
# Public module export registry
# ---------------------------------------------------------------------------

RENDERERS: dict[str, type[BaseExerciseCardRenderer]] = {
    "ankle_pump": AnklePumpCardRenderer,
    "heel_raise": HeelRaiseCardRenderer,
    "ankle_circle": AnkleCircleCardRenderer,
    "leg_extend": LegExtendCardRenderer,
    "knee_march": KneeMarchCardRenderer,
}

__all__ = [
    "AnklePumpCardRenderer",
    "HeelRaiseCardRenderer",
    "AnkleCircleCardRenderer",
    "LegExtendCardRenderer",
    "KneeMarchCardRenderer",
    "RENDERERS",
]
