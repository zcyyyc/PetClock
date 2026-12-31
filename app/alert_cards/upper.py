"""Bespoke animated exercise-illustration cards for wrists, upper limbs, breathing & vision.

Cards exported in `RENDERERS`:
- `wrist_shake`     (绕腕抖手) — sunny apricot palette
- `finger_spread`   (握拳弹指) — coral-gold palette
- `overhead_reach`  (举臂伸懒腰) — botanical-jade & morning-sun palette
- `belly_breath`    (4-2-6 呼吸) — crystal-cyan lotus palette
- `eye_track`       (追光护眼) — twilight-indigo & golden firefly palette

Every card draws purely visual, text-free vector art inside canonical 208×116 stage space,
crisp at 1×/2× DPR in both Light and Dark themes.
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
    QTransform,
)

from app.alert_cards.base import (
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
    draw_breath_mist,
    draw_capsule_limb,
    draw_curved_arrow,
    draw_cute_head,
    draw_floor_shadow,
    draw_pill_badge,
    draw_pulse_rings,
    draw_sparkle,
    draw_stage_backdrop,
    draw_status_dot,
    draw_wave_ribbon,
    ease_in_out,
    ease_out_back,
    ink_pen,
    lighten,
    mix_color,
    osc,
    qc,
    smoothstep,
    stage_space,
)


# ---------------------------------------------------------------------------
# Internal illustration helpers (upper-body, cute hands, lotus, infinity trail)
# ---------------------------------------------------------------------------


def _draw_vector_digit(
    painter: QPainter,
    center: QPointF,
    digit: str,
    height: float,
    color: QColor | str,
    *,
    width: float = 1.45,
    alpha: float = 1.0,
) -> None:
    """Draw razor-sharp font-independent vector numeral (`4`, `2`, `6`) inside `height`."""
    h = float(height)
    w = h * 0.64
    hw = w * 0.5
    hh = h * 0.5
    cx, cy = center.x(), center.y()

    path = QPainterPath()
    if digit == "4":
        path.moveTo(cx + hw * 0.35, cy + hh)
        path.lineTo(cx + hw * 0.35, cy - hh)
        path.lineTo(cx - hw, cy + hh * 0.28)
        path.lineTo(cx + hw, cy + hh * 0.28)
    elif digit == "2":
        path.moveTo(cx - hw * 0.85, cy - hh * 0.48)
        path.cubicTo(cx - hw * 0.72, cy - hh * 1.05, cx + hw * 0.92, cy - hh * 1.05, cx + hw * 0.85, cy - hh * 0.32)
        path.cubicTo(cx + hw * 0.80, cy + hh * 0.14, cx - hw * 0.42, cy + hh * 0.46, cx - hw * 0.90, cy + hh)
        path.lineTo(cx + hw * 0.92, cy + hh)
    elif digit == "6":
        path.moveTo(cx + hw * 0.68, cy - hh * 0.72)
        path.cubicTo(cx + hw * 0.20, cy - hh * 1.15, cx - hw * 0.88, cy - hh * 0.78, cx - hw * 0.86, cy + hh * 0.18)
        path.cubicTo(cx - hw * 0.86, cy + hh * 0.92, cx - hw * 0.18, cy + hh * 1.06, cx + hw * 0.28, cy + hh * 0.98)
        path.cubicTo(cx + hw * 0.92, cy + hh * 0.88, cx + hw * 0.96, cy + hh * 0.04, cx + hw * 0.22, cy - hh * 0.08)
        path.cubicTo(cx - hw * 0.36, cy - hh * 0.16, cx - hw * 0.78, cy + hh * 0.06, cx - hw * 0.82, cy + hh * 0.34)
    else:
        return

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.drawPath(path)
    painter.restore()


def _skin_colors(is_dark: bool, tint: str = "#F59E0B") -> tuple[QColor, QColor, QColor]:
    """Return `(highlight, base, shade)` warm cozy skin tones harmonized for theme."""
    if is_dark:
        base = mix_color("#F9D8C0", tint, 0.07)
        hi = lighten(base, 0.24)
        shade = mix_color(base, "#C88A6B", 0.36)
    else:
        base = mix_color("#FFE3CE", tint, 0.04)
        hi = lighten(base, 0.36)
        shade = mix_color(base, "#E5A07D", 0.30)
    return hi, base, shade


def _figure_ink(spec: ExerciseCardSpec, is_dark: bool) -> QColor:
    """Rich deep-colored ink outline for solid shapes in BOTH light and dark mode.

    Avoids chalky white outlines around warm skin/pastel fills on dark backgrounds while
    preserving harmonized hue-tinted ink.
    """
    return darken(spec.ink_light_hex, 0.18 if is_dark else 0.0)


def _hand_grad(center: QPointF, radius: float, is_dark: bool, tint: str) -> QRadialGradient:
    hi, base, shade = _skin_colors(is_dark, tint)
    rg = QRadialGradient(QPointF(center.x() - radius * 0.28, center.y() - radius * 0.35), radius * 1.45)
    rg.setColorAt(0.0, hi)
    rg.setColorAt(0.58, base)
    rg.setColorAt(1.0, shade)
    return rg


def _draw_rounded_finger(
    painter: QPainter,
    base: QPointF,
    angle_deg: float,
    length: float,
    width: float,
    fill: QColor,
    ink: QColor,
    *,
    outline_w: float = 1.85,
    pad_color: QColor | None = None,
) -> QPointF:
    """Draw a rounded finger capsule anchored at `base`, rotated `angle_deg` from straight up."""
    rad = math.radians(angle_deg)
    tip = QPointF(base.x() + math.sin(rad) * length, base.y() - math.cos(rad) * length)

    painter.save()
    painter.setPen(ink_pen(ink, width + outline_w * 2.0))
    painter.drawLine(base, tip)
    painter.setPen(ink_pen(fill, width))
    painter.drawLine(base, tip)

    if pad_color is not None:
        pad_c = QPointF(
            base.x() + math.sin(rad) * (length - width * 0.06),
            base.y() - math.cos(rad) * (length - width * 0.06),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(pad_color))
        painter.drawEllipse(pad_c, width * 0.29, width * 0.29)

    # Soft specular streak along finger
    mid_s = QPointF(
        base.x() + math.sin(rad) * (length * 0.30) - math.cos(rad) * (width * 0.16),
        base.y() - math.cos(rad) * (length * 0.30) - math.sin(rad) * (width * 0.16),
    )
    mid_e = QPointF(
        base.x() + math.sin(rad) * (length * 0.72) - math.cos(rad) * (width * 0.16),
        base.y() - math.cos(rad) * (length * 0.72) - math.sin(rad) * (width * 0.16),
    )
    painter.setPen(ink_pen("#FFFFFF", max(1.0, width * 0.18), alpha=0.45))
    painter.drawLine(mid_s, mid_e)
    painter.restore()
    return tip


def _draw_cuff_sleeve(
    painter: QPainter,
    cx: float,
    top_y: float,
    w_top: float,
    w_bot: float,
    height: float,
    color: QColor,
    trim: QColor,
    ink: QColor,
    *,
    outline_w: float = 1.9,
) -> None:
    """Draw a cute rounded sweater/sleeve cuff beneath a hand or wrist."""
    ht = w_top * 0.5
    hb = w_bot * 0.5
    body = QPainterPath()
    body.moveTo(cx - ht, top_y + 3.0)
    body.quadTo(cx, top_y - 2.0, cx + ht, top_y + 3.0)
    body.lineTo(cx + hb, top_y + height)
    body.lineTo(cx - hb, top_y + height)
    body.closeSubpath()

    painter.save()
    grad = QLinearGradient(cx - ht, top_y, cx + ht, top_y + height)
    grad.setColorAt(0.0, lighten(color, 0.22))
    grad.setColorAt(0.55, color)
    grad.setColorAt(1.0, darken(color, 0.12))
    painter.setBrush(QBrush(grad))
    painter.setPen(ink_pen(ink, outline_w))
    painter.drawPath(body)

    # Cozy ribbed cuff band near top
    band = QPainterPath()
    band.moveTo(cx - ht + 1.0, top_y + 7.5)
    band.quadTo(cx, top_y + 3.5, cx + ht - 1.0, top_y + 7.5)
    painter.setPen(ink_pen(trim, 2.0, alpha=0.72))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(band)

    # Tiny stitched seam dot
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc(trim, 0.85)))
    painter.drawEllipse(QPointF(cx, top_y + 12.2), 1.6, 1.6)
    painter.restore()


# ---------------------------------------------------------------------------
# 1. wrist_shake — 绕腕抖手 (Sunny Apricot)
# ---------------------------------------------------------------------------


class WristShakeCardRenderer(BaseExerciseCardRenderer):
    """Cheerful dual hands gently swirling & shaking with lively arcs and release droplets."""

    spec = ExerciseCardSpec(
        exercise_id="wrist_shake",
        category="手腕上肢",
        accent_hex="#F59E0B",
        accent2_hex="#FB923C",
        bg_light_hex="#FFF5E4",
        bg_dark_hex="#261C12",
        ink_light_hex="#5A3316",
        ink_dark_hex="#FFE8CC",
        title_short="绕腕抖手",
        duration_sec=40,
        stealth=False,
    )

    def _draw_hand(
        self,
        painter: QPainter,
        wrist_pt: QPointF,
        side: int,
        rot_deg: float,
        shake_mix: float,
        ink: QColor,
        is_dark: bool,
    ) -> list[QPointF]:
        """Paint one tilted cute plump hand and return fingertip positions in stage space."""
        painter.save()
        painter.translate(wrist_pt)
        painter.rotate(rot_deg)
        if side < 0:
            painter.scale(-1.0, 1.0)

        hi, base, shade = _skin_colors(is_dark, self.spec.accent_hex)
        pad_col = qc("#FF9B71", 0.36 if is_dark else 0.44)
        ow = 1.9

        # Subtle warm rim halo behind hand in dark mode so deep ink outline separates cleanly
        if is_dark:
            painter.setPen(Qt.PenStyle.NoPen)
            glow = QRadialGradient(QPointF(0.0, -14.0), 28.0)
            glow.setColorAt(0.0, qc(self.spec.accent(), 0.24))
            glow.setColorAt(1.0, qc(self.spec.accent(), 0.0))
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(QPointF(0.0, -14.0), 28.0, 28.0)

        # Seamless wider wrist bridge connecting cleanly into sleeve cuff
        draw_capsule_limb(painter, QPointF(0.0, 10.0), QPointF(0.0, -5.0), 14.5, base, ink, outline_w=ow)

        # Fingers open wider during shake, gently relaxed during swirl
        spread_f = 0.78 + 0.34 * shake_mix
        len_f = 0.88 + 0.16 * shake_mix
        finger_specs = [
            (QPointF(-8.2, -15.0), -26.0 * spread_f, 15.0 * len_f, 5.7),
            (QPointF(-2.9, -18.2), -7.5 * spread_f, 18.2 * len_f, 5.8),
            (QPointF(3.0, -17.8), 10.0 * spread_f, 17.2 * len_f, 5.7),
            (QPointF(8.3, -15.0), 27.0 * spread_f, 14.0 * len_f, 5.4),
        ]
        tips_local: list[QPointF] = []
        for fb, fang, flen, fw in finger_specs:
            t_local = _draw_rounded_finger(
                painter, fb, fang, flen, fw, base, ink, outline_w=ow, pad_color=pad_col
            )
            tips_local.append(t_local)

        # Cute rounded thumb angled warmly outward
        thumb_tip = _draw_rounded_finger(
            painter,
            QPointF(-11.4, -6.0),
            -54.0 - 9.0 * shake_mix,
            12.2 * (0.94 + 0.10 * shake_mix),
            6.1,
            base,
            ink,
            outline_w=ow,
            pad_color=pad_col,
        )
        tips_local.append(thumb_tip)

        # Plump rounded palm
        palm = QPainterPath()
        palm.addRoundedRect(QRectF(-12.6, -20.5, 25.2, 23.5), 10.5, 10.5)
        painter.setBrush(QBrush(_hand_grad(QPointF(0.0, -8.5), 16.0, is_dark, self.spec.accent_hex)))
        painter.setPen(ink_pen(ink, ow))
        painter.drawPath(palm)

        # Subtle warm palm center dimple & knuckle highlight
        painter.setPen(ink_pen(shade, 1.45, alpha=0.58))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(-6.2, -12.5, 12.4, 8.2), 205 * 16, 130 * 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc(hi, 0.58)))
        painter.drawEllipse(QPointF(-4.2, -14.2), 4.0, 2.2)

        local_tx = QTransform()
        local_tx.translate(wrist_pt.x(), wrist_pt.y())
        local_tx.rotate(rot_deg)
        if side < 0:
            local_tx.scale(-1.0, 1.0)
        tips_world = [local_tx.map(p) for p in tips_local]
        painter.restore()
        return tips_world

    def paint_stage(self, painter: QPainter, rect: QRectF, state: ExerciseCardState) -> None:
        is_dark = state.is_dark
        ink = _figure_ink(self.spec, is_dark)
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        drop_col = qc("#38BDF8" if not is_dark else "#7DD3FC")

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#FFF9EF" if not is_dark else "#2B1F14",
            bot_color="#FFEFD6" if not is_dark else "#1E140C",
            glow_center=(0.5, 0.46),
            glow_radius=0.72,
            show_horizon=True,
            horizon_y=0.84,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                QRectF(0, 0, STAGE_WIDTH, STAGE_HEIGHT),
                accent2,
                state.t,
                max_radius=12.0,
                alpha=0.14 if is_dark else 0.16,
            )

            # Smooth blend between swirl (0) and shake (1) over 6.4s loop
            cyc = cycle_phase(state.t, 6.4, 0.12)
            shake_mix = smoothstep((cyc - 0.36) / 0.18) * (1.0 - smoothstep((cyc - 0.84) / 0.14))
            orbit_ang = 2.0 * math.pi * cycle_phase(state.t, 2.0)
            flutter = math.sin(2.0 * math.pi * state.t * 4.2)

            left_base = QPointF(66.0, 79.0)
            right_base = QPointF(142.0, 79.0)

            draw_pulse_rings(
                painter,
                QPointF(104.0, 56.0),
                12.0,
                42.0,
                2,
                accent,
                state.t,
                period=3.2,
                width=1.2,
                alpha=0.22 if not is_dark else 0.28,
            )

            for side, anchor in ((-1, left_base), (1, right_base)):
                halo_c = QPointF(anchor.x(), anchor.y() - 22.0)
                halo_a = (0.48 + 0.32 * (1.0 - shake_mix)) * (0.94 if is_dark else 0.88)
                start_deg = (128.0 + math.degrees(orbit_ang) * side) % 360.0
                # Wider orbit halo so arrows cleanly frame fingertips without colliding
                draw_arc_arrow(
                    painter,
                    halo_c,
                    34.0,
                    29.0,
                    start_deg,
                    112.0 * (-side),
                    accent,
                    width=2.0,
                    head_size=5.0,
                    alpha=halo_a,
                    glow=True,
                )
                draw_arc_arrow(
                    painter,
                    halo_c,
                    34.0,
                    29.0,
                    (start_deg + 180.0) % 360.0,
                    84.0 * (-side),
                    accent2,
                    width=1.55,
                    head_size=4.2,
                    alpha=halo_a * 0.68,
                    dashed=True,
                    glow=False,
                )

                # Soft ground contact shadow tucked under cuff base
                draw_floor_shadow(
                    painter,
                    anchor.x() - side * 5.0,
                    110.0,
                    24.0,
                    4.5,
                    ink,
                    alpha=0.14 if not is_dark else 0.28,
                )

                # Wrist orbit + joyful flutter shake offset (cuff stays seamlessly pinned beneath wrist!)
                ox = math.cos(orbit_ang * side) * (3.2 * (1.0 - 0.5 * shake_mix))
                oy = math.sin(orbit_ang * side) * (2.5 * (1.0 - 0.5 * shake_mix))
                wrist_pos = QPointF(anchor.x() + ox, anchor.y() + oy)
                base_tilt = -side * 12.0
                rot_deg = base_tilt + flutter * (4.2 + 10.5 * shake_mix) * side

                # Draw hand first so cuff neatly overlaps the wrist base for a seamless sleeve look
                tips = self._draw_hand(painter, wrist_pos, side, rot_deg, shake_mix, ink, is_dark)

                sleeve_col = qc("#26A69A" if not is_dark else "#2DD4BF") if side < 0 else qc("#10B981" if not is_dark else "#34D399")
                sleeve_trim = lighten(sleeve_col, 0.56)
                painter.save()
                painter.translate(wrist_pos.x() - side * 2.0, wrist_pos.y() + 10.0)
                painter.rotate(-side * 10.0)
                _draw_cuff_sleeve(painter, 0.0, -2.5, 22.0, 27.5, 42.0, sleeve_col, sleeve_trim, ink, outline_w=1.9)
                painter.restore()

                # Lively curved wiggle motion arcs bracketing each hand outside orbit ring
                wiggle_a = (0.42 + 0.50 * shake_mix) * (0.94 if not is_dark else 1.0)
                for k in (0, 1):
                    r_off = 37.5 + k * 6.0
                    dy_off = -3.0 + k * 4.0
                    w_start = QPointF(halo_c.x() + side * (r_off - 2.0), halo_c.y() - 14.0 + dy_off)
                    w_ctrl = QPointF(halo_c.x() + side * (r_off + 5.0), halo_c.y() - 3.0 + dy_off)
                    w_end = QPointF(halo_c.x() + side * (r_off - 3.0), halo_c.y() + 9.0 + dy_off)
                    draw_wave_ribbon(
                        painter,
                        [w_start, w_ctrl, w_end],
                        accent2 if k == 0 else accent,
                        width=1.9 - k * 0.45,
                        alpha=wiggle_a * (1.0 - k * 0.35),
                        glow=(k == 0),
                    )

                # Tiny twinkling water-drop release dots flinging cleanly outward past fingertips
                palm_c = QPointF(wrist_pos.x(), wrist_pos.y() - 12.0)
                for idx in (0, 1, 3):
                    tip = tips[idx]
                    u = cycle_phase(state.t, 1.35, idx * 0.27 + (0.0 if side < 0 else 0.42))
                    fade = math.sin(math.pi * u) * (0.45 + 0.55 * shake_mix)
                    if fade < 0.08:
                        continue
                    vx = tip.x() - palm_c.x()
                    vy = tip.y() - palm_c.y()
                    vlen = max(1.0, math.hypot(vx, vy))
                    ux, uy = vx / vlen, vy / vlen
                    dist = 6.5 + 16.0 * u
                    dp = QPointF(tip.x() + ux * dist, tip.y() + uy * dist)
                    rad = 2.7 - 0.9 * u
                    painter.save()
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(qc(drop_col, fade * 0.92)))
                    painter.drawEllipse(dp, rad, rad * 1.15)
                    painter.setBrush(QBrush(qc("#FFFFFF", fade * 0.78)))
                    painter.drawEllipse(QPointF(dp.x() - rad * 0.28, dp.y() - rad * 0.32), rad * 0.32, rad * 0.32)
                    painter.restore()

            sp1 = 0.55 + 0.45 * abs(osc(state.t, 1.9, 0.1))
            draw_sparkle(painter, QPointF(104.0, 20.0), 5.8 * sp1, "#FBBF24", rotation_deg=state.t * 25.0, alpha=0.92)
            sp2 = 0.5 + 0.5 * abs(osc(state.t, 2.5, 0.55))
            draw_sparkle(painter, QPointF(24.0, 46.0), 3.6 * sp2, accent2, alpha=0.80)
            draw_sparkle(painter, QPointF(184.0, 46.0), 3.8 * sp2, accent, alpha=0.82)


# ---------------------------------------------------------------------------
# 2. finger_spread — 握拳弹指 (Coral-Gold)
# ---------------------------------------------------------------------------


class FingerSpreadCardRenderer(BaseExerciseCardRenderer):
    """Cute centered palm popping from clenched fist into wide radiant star-spread fingers."""

    spec = ExerciseCardSpec(
        exercise_id="finger_spread",
        category="手腕上肢",
        accent_hex="#F43F5E",
        accent2_hex="#FBBF24",
        bg_light_hex="#FFF1F3",
        bg_dark_hex="#281520",
        ink_light_hex="#641E30",
        ink_dark_hex="#FFE4EA",
        title_short="握拳弹指",
        duration_sec=36,
        stealth=True,
    )

    def paint_stage(self, painter: QPainter, rect: QRectF, state: ExerciseCardState) -> None:
        is_dark = state.is_dark
        ink = _figure_ink(self.spec, is_dark)
        accent = self.spec.accent()
        gold = self.spec.accent2()

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#FFF5F7" if not is_dark else "#2B1622",
            bot_color="#FFE8EE" if not is_dark else "#1D0E18",
            glow_center=(0.5, 0.48),
            glow_radius=0.70,
            show_grid=True,
        )

        with stage_space(painter, rect):
            cx, cy = 104.0, 68.0

            u = cycle_phase(state.t, 4.4, 0.08)
            if u < 0.36:
                open_amt = 1.0
                pop_burst = max(0.0, 1.0 - abs(u - 0.14) / 0.22)
            elif u < 0.54:
                open_amt = 1.0 - ease_in_out((u - 0.36) / 0.18)
                pop_burst = 0.0
            elif u < 0.78:
                open_amt = 0.0
                pop_burst = 0.0
            elif u < 0.90:
                raw = (u - 0.78) / 0.12
                open_amt = min(1.08, max(0.0, ease_out_back(raw, overshoot=1.6)))
                pop_burst = smoothstep(raw)
            else:
                open_amt = 1.0
                pop_burst = 0.65 + 0.35 * (1.0 - (u - 0.90) / 0.10)

            open_c = clamp01(open_amt)

            # Radiant coral-gold sunburst rays blooming cleanly outward past fingertips
            ray_alpha = (0.16 + 0.84 * open_c) * (0.94 if is_dark else 0.84)
            if ray_alpha > 0.08:
                painter.save()
                for i in range(9):
                    ang_deg = -78.0 + i * 19.5
                    rad = math.radians(ang_deg)
                    r0 = 28.0 + 7.0 * open_c
                    r1 = r0 + (12.0 + 21.0 * open_c + 4.5 * (i % 2)) * (0.86 + 0.20 * pop_burst)
                    p0 = QPointF(cx + math.sin(rad) * r0, cy - math.cos(rad) * r0)
                    p1 = QPointF(cx + math.sin(rad) * r1, cy - math.cos(rad) * r1)
                    col = gold if i % 2 == 0 else accent
                    painter.setPen(
                        ink_pen(col, 3.0 if i % 2 == 0 else 2.1, alpha=ray_alpha * (0.86 if i % 2 == 0 else 0.64))
                    )
                    painter.drawLine(p0, p1)
                painter.restore()

            # Expanding pop ring halo on burst
            if pop_burst > 0.05:
                halo_r = 30.0 + 27.0 * pop_burst
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(gold, 2.3 * (1.0 - 0.38 * pop_burst), alpha=0.62 * pop_burst))
                painter.drawEllipse(QPointF(cx, cy - 8.0), halo_r, halo_r * 0.86)
                painter.restore()

            # Soft dark-mode backlight behind hand so deep plum ink reads crisp & lush
            if is_dark:
                painter.setPen(Qt.PenStyle.NoPen)
                hb = QRadialGradient(QPointF(cx, cy - 6.0), 42.0)
                hb.setColorAt(0.0, qc(accent, 0.30))
                hb.setColorAt(0.65, qc(gold, 0.12))
                hb.setColorAt(1.0, qc(accent, 0.0))
                painter.setBrush(QBrush(hb))
                painter.drawEllipse(QPointF(cx, cy - 6.0), 42.0, 42.0)

            # Inward squeeze tension arrows when clenched as a fist
            fist_amt = 1.0 - open_c
            if fist_amt > 0.25:
                sq_a = smoothstep((fist_amt - 0.25) / 0.55) * 0.78
                for sgn in (-1, 1):
                    draw_curved_arrow(
                        painter,
                        QPointF(cx + sgn * 44.0, cy - 10.0),
                        QPointF(cx + sgn * 35.0, cy - 10.0),
                        QPointF(cx + sgn * 25.0, cy - 10.0),
                        accent,
                        width=2.1,
                        head_size=4.8,
                        alpha=sq_a,
                        glow=True,
                    )

            hi, base, shade = _skin_colors(is_dark, self.spec.accent_hex)
            pad_col = qc("#FB7185", 0.38 if is_dark else 0.45)
            ow = 2.0

            # Seamless wider wrist bridge behind cuff
            draw_capsule_limb(painter, QPointF(cx, 96.0), QPointF(cx, 72.0), 18.0, base, ink, outline_w=ow)

            # Gentle pulse scale: slightly compact when fist, joyfully expanded when open
            sc = 0.96 + 0.12 * open_amt
            painter.save()
            painter.translate(cx, cy)
            painter.scale(sc, sc)

            finger_defs = [
                (-11.4, -11.0, -34.0, 25.5, 6.4),
                (-3.8, -13.2, -10.5, 29.5, 6.6),
                (4.0, -12.8, 13.0, 27.6, 6.4),
                (11.6, -10.6, 37.0, 22.5, 5.9),
            ]
            tips_local: list[QPointF] = []
            for fx, fy, open_deg, open_len, fw in finger_defs:
                ang = open_deg * open_amt
                flen = 4.0 + (open_len - 4.0) * max(0.0, open_amt)
                if open_c > 0.14:
                    tip = _draw_rounded_finger(
                        painter, QPointF(fx, fy), ang, flen, fw, base, ink, outline_w=ow, pad_color=pad_col
                    )
                    tips_local.append(tip)

            if open_c > 0.18:
                t_ang = -65.0 * open_amt
                t_len = 7.5 + 15.0 * max(0.0, open_amt)
                t_tip = _draw_rounded_finger(
                    painter, QPointF(-14.2, -0.5), t_ang, t_len, 7.2, base, ink, outline_w=ow, pad_color=pad_col
                )
                tips_local.append(t_tip)

            # Rounded palm silhouette (snug under curled knuckle pads when fist!)
            palm_h = 26.5 - 6.0 * fist_amt
            palm_w = 32.0 - 3.5 * fist_amt
            palm_rect = QRectF(-palm_w * 0.5, -palm_h + 12.0, palm_w, palm_h)
            painter.setBrush(QBrush(_hand_grad(QPointF(0.0, -2.0), 19.5, is_dark, self.spec.accent_hex)))
            painter.setPen(ink_pen(ink, ow))
            painter.drawRoundedRect(palm_rect, 11.0, 11.0)

            if fist_amt > 0.08:
                f_alpha = smoothstep(fist_amt)
                painter.save()
                painter.setOpacity(f_alpha)
                for idx, (fx, _, _, _, fw) in enumerate(finger_defs):
                    ky = -9.5 + (1.0 if idx in (0, 3) else 0.0)
                    k_rect = QRectF(fx - fw * 0.59, ky - 5.8, fw * 1.18, 11.4)
                    painter.setBrush(QBrush(mix_color(base, hi, 0.28 if idx in (1, 2) else 0.08)))
                    painter.setPen(ink_pen(ink, 1.9))
                    painter.drawRoundedRect(k_rect, 4.0, 4.0)
                    # Delicate fingernail highlight crescent near bottom knuckle edge
                    painter.setPen(ink_pen(shade, 1.0, alpha=0.45))
                    painter.drawLine(QPointF(fx - 1.5, ky + 3.0), QPointF(fx + 1.5, ky + 3.0))
                # Soft drop shadow under tucked thumb
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(shade, 0.38)))
                painter.drawRoundedRect(QRectF(-15.0, -2.5, 19.5, 7.6), 3.8, 3.8)
                # Thumb wrapped warmly across the curled fingers
                t_path = QPainterPath()
                t_path.addRoundedRect(QRectF(-16.0, -4.6, 19.5, 8.6), 4.3, 4.3)
                painter.setBrush(QBrush(base))
                painter.setPen(ink_pen(ink, 1.95))
                painter.drawPath(t_path)
                painter.setPen(ink_pen("#FFFFFF", 1.2, alpha=0.48))
                painter.drawLine(QPointF(-11.5, -2.0), QPointF(-1.5, -2.0))
                painter.restore()
            else:
                painter.setPen(ink_pen(shade, 1.45, alpha=0.58))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawArc(QRectF(-9.2, -7.8, 18.4, 12.2), 205 * 16, 130 * 16)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(hi, 0.62)))
                painter.drawEllipse(QPointF(-5.5, -9.2), 4.6, 2.2)

            local_tx = QTransform()
            local_tx.translate(cx, cy)
            local_tx.scale(sc, sc)
            world_tips = [local_tx.map(p) for p in tips_local]
            painter.restore()

            # Coral-rose sleeve cuff anchored seamlessly past bottom stage edge
            _draw_cuff_sleeve(
                painter,
                cx,
                88.0,
                27.0,
                34.0,
                36.0,
                qc("#F43F5E" if not is_dark else "#FB7185"),
                gold,
                ink,
                outline_w=1.95,
            )

            if open_c > 0.35:
                sp_a = smoothstep((open_c - 0.35) / 0.45) * (0.76 + 0.24 * abs(osc(state.t, 1.2)))
                for idx, tip in enumerate(world_tips):
                    ang = math.atan2(tip.y() - cy, tip.x() - cx)
                    dist = 8.5 + 4.5 * pop_burst
                    sp = QPointF(tip.x() + math.cos(ang) * dist, tip.y() + math.sin(ang) * dist)
                    draw_sparkle(
                        painter,
                        sp,
                        (4.6 if idx % 2 == 0 else 3.6) * (0.75 + 0.35 * pop_burst),
                        gold if idx % 2 == 0 else accent,
                        rotation_deg=idx * 22.0 + state.t * 35.0,
                        alpha=sp_a,
                    )

            draw_sparkle(painter, QPointF(28.0, 34.0), 4.2 * (0.7 + 0.3 * abs(osc(state.t, 2.2))), gold, alpha=0.82)
            draw_sparkle(painter, QPointF(180.0, 38.0), 3.8 * (0.7 + 0.3 * abs(osc(state.t, 2.6, 0.4))), accent, alpha=0.80)


# ---------------------------------------------------------------------------
# 3. overhead_reach — 举臂伸懒腰 (Botanical-Jade & Morning Sun)
# ---------------------------------------------------------------------------


class OverheadReachCardRenderer(BaseExerciseCardRenderer):
    """Joyful upper-body silhouette stretching high toward luminous sun/star orbs."""

    spec = ExerciseCardSpec(
        exercise_id="overhead_reach",
        category="手腕上肢",
        accent_hex="#10B981",
        accent2_hex="#FBBF24",
        bg_light_hex="#ECFDF5",
        bg_dark_hex="#0F241D",
        ink_light_hex="#144535",
        ink_dark_hex="#D1FAE5",
        title_short="举臂伸懒腰",
        duration_sec=42,
        stealth=False,
    )

    def paint_stage(self, painter: QPainter, rect: QRectF, state: ExerciseCardState) -> None:
        is_dark = state.is_dark
        ink = _figure_ink(self.spec, is_dark)
        jade = self.spec.accent()
        sun = self.spec.accent2()

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#F0FDF7" if not is_dark else "#0E2921",
            bot_color="#DCFCE7" if not is_dark else "#0A1C16",
            glow_center=(0.5, 0.16),
            glow_radius=0.78,
            glow_alpha=0.32 if is_dark else 0.28,
        )

        with stage_space(painter, rect):
            # Soft layered botanical morning hills
            hill1 = QPainterPath()
            hill1.moveTo(-10.0, 118.0)
            hill1.lineTo(-10.0, 96.0)
            hill1.quadTo(56.0, 82.0, 118.0, 96.0)
            hill1.quadTo(170.0, 108.0, 220.0, 90.0)
            hill1.lineTo(220.0, 118.0)
            hill1.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc(jade, 0.16 if is_dark else 0.13)))
            painter.drawPath(hill1)

            cyc = cycle_phase(state.t, 7.6, 0.08)
            if cyc < 0.28:
                reach = 0.72 + 0.28 * ease_in_out(cyc / 0.28)
                sway = 0.0
            elif cyc < 0.50:
                reach = 1.0
                sway = -math.sin(math.pi * (cyc - 0.28) / 0.22)
            elif cyc < 0.72:
                reach = 1.0
                sway = math.sin(math.pi * (cyc - 0.50) / 0.22)
            else:
                reach = 1.0 - 0.28 * math.sin(math.pi * (cyc - 0.72) / 0.28)
                sway = 0.0

            apex_glow = 0.65 + 0.35 * reach
            sun_x = 104.0 + sway * 13.0
            sun_y = 14.5 - 1.5 * reach

            # Radiant morning sun orb & gentle halo cleanly above the clasped hands
            sr = 10.5 + 2.0 * apex_glow
            s_rg = QRadialGradient(QPointF(sun_x, sun_y), sr * 2.5)
            s_rg.setColorAt(0.0, qc(sun, 0.62 * apex_glow))
            s_rg.setColorAt(0.45, qc("#FDE68A", 0.26 * apex_glow))
            s_rg.setColorAt(1.0, qc(sun, 0.0))
            painter.setBrush(QBrush(s_rg))
            painter.drawEllipse(QPointF(sun_x, sun_y), sr * 2.5, sr * 2.5)

            painter.save()
            for i in range(8):
                ang = math.radians(i * 45.0 + state.t * 16.0)
                p0 = QPointF(sun_x + math.cos(ang) * (sr * 0.78), sun_y + math.sin(ang) * (sr * 0.78))
                p1 = QPointF(sun_x + math.cos(ang) * (sr * 1.32), sun_y + math.sin(ang) * (sr * 1.32))
                painter.setPen(ink_pen(sun, 1.85, alpha=0.72 * apex_glow))
                painter.drawLine(p0, p1)
            painter.restore()

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(lighten(sun, 0.35)))
            painter.drawEllipse(QPointF(sun_x, sun_y), 6.2, 6.2)
            painter.setBrush(QBrush(qc("#FFFFFF", 0.80)))
            painter.drawEllipse(QPointF(sun_x - 1.6, sun_y - 1.8), 2.0, 1.8)

            # Upward lift wind lines sweeping along both sides
            for side in (-1, 1):
                for lane in (0, 1):
                    u_w = cycle_phase(state.t, 1.85, lane * 0.45 + (0.2 if side > 0 else 0.0))
                    fade = math.sin(math.pi * u_w)
                    wx = 104.0 + side * (36.0 + lane * 14.0)
                    wy0 = 94.0 - 52.0 * u_w
                    wy1 = wy0 - 20.0
                    w_pts = [
                        QPointF(wx, wy0),
                        QPointF(wx + side * 3.5, (wy0 + wy1) * 0.5),
                        QPointF(wx - side * 2.0, wy1),
                    ]
                    draw_wave_ribbon(
                        painter,
                        w_pts,
                        jade if lane == 0 else sun,
                        width=2.0 - lane * 0.45,
                        alpha=fade * (0.68 if lane == 0 else 0.50),
                        glow=(lane == 0),
                    )
                mu = cycle_phase(state.t, 2.6, 0.3 * (side + 1))
                draw_sparkle(
                    painter,
                    QPointF(104.0 + side * 44.0, 82.0 - 58.0 * mu),
                    3.8 * math.sin(math.pi * mu),
                    sun if side > 0 else jade,
                    alpha=0.88,
                )

            # Cozy chair cushion resting cleanly along bottom edge
            seat_col = mix_color(jade, "#FFFFFF", 0.56) if not is_dark else mix_color(jade, "#0F241D", 0.55)
            seat = QRectF(68.0, 102.0, 72.0, 19.0)
            painter.setBrush(QBrush(seat_col))
            painter.setPen(ink_pen(ink, 1.8))
            painter.drawRoundedRect(seat, 9.0, 9.0)

            # Upper-body stretching character pivoted at hip midpoint (104, 105) — scaled 0.90 for clear gap beneath sun!
            painter.save()
            painter.translate(104.0, 105.0)
            painter.rotate(sway * 12.5)
            stretch_y = 0.89 + 0.055 * reach
            painter.scale(0.92 - 0.02 * reach, stretch_y)

            # Subtle dark-mode jade backlight behind torso/head for crisp separation
            if is_dark:
                painter.setPen(Qt.PenStyle.NoPen)
                bg_glow = QRadialGradient(QPointF(0.0, -34.0), 42.0)
                bg_glow.setColorAt(0.0, qc(jade, 0.28))
                bg_glow.setColorAt(1.0, qc(jade, 0.0))
                painter.setBrush(QBrush(bg_glow))
                painter.drawEllipse(QPointF(0.0, -34.0), 42.0, 42.0)

            sweater = qc("#10B981" if not is_dark else "#34D399")
            sweater_hi = lighten(sweater, 0.28)
            _, skin, _ = _skin_colors(is_dark, self.spec.accent_hex)
            ow = 2.0

            if abs(sway) > 0.12:
                stretch_side = 1 if sway < 0 else -1
                draw_arc_arrow(
                    painter,
                    QPointF(stretch_side * 12.0, -24.0),
                    25.0,
                    22.0,
                    -36.0 if stretch_side > 0 else 144.0,
                    72.0 * stretch_side,
                    sun,
                    width=2.15,
                    head_size=4.8,
                    alpha=abs(sway) * 0.88,
                    glow=True,
                )

            # Raised sweeping arms reaching skyward toward upturned interlocked palms
            hand_y = -62.0 - 9.0 * reach
            for side in (-1, 1):
                shoulder = QPointF(side * 15.0, -31.0)
                elbow = QPointF(side * (21.5 - 3.0 * reach), -47.0 - 3.5 * reach)
                wrist = QPointF(side * 5.2, hand_y)
                draw_capsule_limb(painter, shoulder, elbow, 7.6, sweater, ink, outline_w=ow)
                draw_capsule_limb(painter, elbow, wrist, 6.8, skin, ink, outline_w=ow)

            # Soft sculpted scalloped double-arc interlocked palms flipped toward the sun
            clasp = QPainterPath()
            clasp.moveTo(-10.5, hand_y - 1.5)
            clasp.cubicTo(-9.5, hand_y - 7.8, -2.2, hand_y - 7.6, 0.0, hand_y - 4.4)
            clasp.cubicTo(2.2, hand_y - 7.6, 9.5, hand_y - 7.8, 10.5, hand_y - 1.5)
            clasp.quadTo(9.8, hand_y + 3.0, 0.0, hand_y + 3.0)
            clasp.quadTo(-9.8, hand_y + 3.0, -10.5, hand_y - 1.5)
            clasp.closeSubpath()
            painter.setBrush(QBrush(skin))
            painter.setPen(ink_pen(ink, ow))
            painter.drawPath(clasp)
            painter.setPen(ink_pen(ink, 1.3, alpha=0.45))
            painter.drawLine(QPointF(0.0, hand_y - 4.2), QPointF(0.0, hand_y + 1.8))

            # Cozy rounded sweater torso
            torso = QPainterPath()
            torso.moveTo(-16.0, -33.0)
            torso.quadTo(0.0, -37.5, 16.0, -33.0)
            torso.cubicTo(17.5, -20.0, 15.5, -8.0, 13.5, 0.0)
            torso.lineTo(-13.5, 0.0)
            torso.cubicTo(-15.5, -8.0, -17.5, -20.0, -16.0, -33.0)
            torso.closeSubpath()
            t_grad = QLinearGradient(-16.0, -34.0, 16.0, 0.0)
            t_grad.setColorAt(0.0, sweater_hi)
            t_grad.setColorAt(0.6, sweater)
            t_grad.setColorAt(1.0, darken(sweater, 0.14))
            painter.setBrush(QBrush(t_grad))
            painter.setPen(ink_pen(ink, ow))
            painter.drawPath(torso)

            painter.setPen(ink_pen("#FEF3C7" if is_dark else "#FFFFFF", 2.2, alpha=0.72))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(-7.5, -37.5, 15.0, 9.0), 205 * 16, 130 * 16)

            draw_cute_head(
                painter,
                QPointF(0.0, -45.5),
                12.4,
                skin,
                ink,
                tilt_deg=sway * 5.0,
                blink=0.88 if reach > 0.90 else 0.0,
                blush=True,
                blush_color="#FDA4AF",
                hair_tuft=True,
                hair_color=ink,
                smile=True,
                outline_w=1.9,
            )

            # Tiny golden sparkle right between palms and sun orb
            draw_sparkle(
                painter,
                QPointF(0.0, hand_y - 10.5),
                4.5 * (0.72 + 0.30 * apex_glow),
                sun,
                rotation_deg=state.t * 32.0,
                alpha=0.92,
            )
            painter.restore()


# ---------------------------------------------------------------------------
# 4. belly_breath — 4-2-6 呼吸 (Crystal-Cyan Lotus)
# ---------------------------------------------------------------------------


class BellyBreathCardRenderer(BaseExerciseCardRenderer):
    """Serene breathing lotus smoothly expanding (4s) → glowing hold (2s) → softening (6s)."""

    spec = ExerciseCardSpec(
        exercise_id="belly_breath",
        category="呼吸护眼",
        accent_hex="#06B6D4",
        accent2_hex="#5EEAD4",
        bg_light_hex="#ECFEFF",
        bg_dark_hex="#0D222B",
        ink_light_hex="#134E5E",
        ink_dark_hex="#CFFAFE",
        title_short="4-2-6 呼吸",
        duration_sec=48,
        stealth=True,
    )

    def _draw_petal(
        self,
        painter: QPainter,
        center: QPointF,
        angle_deg: float,
        length: float,
        width: float,
        fill_base: QColor,
        fill_tip: QColor,
        ink: QColor,
        *,
        alpha: float = 0.88,
        outline_w: float = 1.4,
    ) -> None:
        painter.save()
        painter.translate(center)
        painter.rotate(angle_deg)
        p = QPainterPath()
        p.moveTo(0.0, 0.0)
        p.cubicTo(-width * 0.62, -length * 0.32, -width * 0.56, -length * 0.78, 0.0, -length)
        p.cubicTo(width * 0.56, -length * 0.78, width * 0.62, -length * 0.32, 0.0, 0.0)
        p.closeSubpath()
        grad = QLinearGradient(0.0, 0.0, 0.0, -length)
        grad.setColorAt(0.0, qc(fill_base, alpha))
        grad.setColorAt(1.0, qc(fill_tip, alpha))
        painter.setBrush(QBrush(grad))
        painter.setPen(ink_pen(ink, outline_w, alpha=alpha * 0.85))
        painter.drawPath(p)
        painter.setPen(ink_pen("#FFFFFF", 1.0, alpha=alpha * 0.42))
        painter.drawLine(QPointF(0.0, -length * 0.16), QPointF(0.0, -length * 0.78))
        painter.restore()

    def paint_stage(self, painter: QPainter, rect: QRectF, state: ExerciseCardState) -> None:
        is_dark = state.is_dark
        ink = _figure_ink(self.spec, is_dark)
        text_ink = self.spec.ink(is_dark)
        cyan = self.spec.accent()
        mint = self.spec.accent2()
        pearl = qc("#F0FDFA" if not is_dark else "#ECFEFF")
        hold_gold = qc("#FDE68A" if is_dark else "#F59E0B")
        petal_rim = qc("#CFFAFE", 0.50) if is_dark else ink

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#F0FDFA" if not is_dark else "#0D2B36",
            bot_color="#D8F8F6" if not is_dark else "#091B24",
            glow_center=(0.5, 0.41),
            glow_radius=0.72,
        )

        with stage_space(painter, rect):
            phase_sec = (float(state.t) + 2.4) % 12.0
            if phase_sec < 4.0:
                stage_idx = 0
                stage_u = phase_sec / 4.0
                breath = ease_in_out(stage_u)
                hold_glow = 0.0
            elif phase_sec < 6.0:
                stage_idx = 1
                stage_u = (phase_sec - 4.0) / 2.0
                breath = 1.0 + 0.03 * math.sin(math.pi * stage_u)
                hold_glow = math.sin(math.pi * stage_u)
            else:
                stage_idx = 2
                stage_u = (phase_sec - 6.0) / 6.0
                breath = 1.0 - ease_in_out(stage_u)
                hold_glow = 0.0

            cx, cy = 104.0, 47.0
            lotus_c = QPointF(cx, cy)

            draw_bokeh_dots(
                painter,
                QRectF(0, 0, STAGE_WIDTH, STAGE_HEIGHT),
                mint,
                state.t,
                max_radius=13.0,
                alpha=0.14 if is_dark else 0.16,
            )

            # Layered translucent breathing halo rings
            for k in range(3):
                r_halo = (23.0 + k * 9.5) + breath * (10.5 + k * 5.0)
                a_halo = (0.30 - k * 0.07) + 0.12 * hold_glow
                ring_col = mix_color(cyan, hold_gold, hold_glow * 0.35)
                painter.setPen(ink_pen(ring_col, 1.55 - k * 0.3, alpha=a_halo))
                painter.setBrush(QBrush(qc(mint if k == 2 else cyan, a_halo * 0.24)))
                painter.drawEllipse(lotus_c, r_halo, r_halo)

            if stage_idx == 2:
                draw_breath_mist(painter, QPointF(cx + 24.0, cy), 0.0, mint, state.t, count=2, length=24.0, alpha=0.52)
                draw_breath_mist(painter, QPointF(cx - 24.0, cy), math.pi, mint, state.t, count=2, length=24.0, alpha=0.52)

            # Back lotus petal ring (lush larger frosted petals!)
            back_len = 22.0 + 16.5 * breath
            back_w = 13.0 + 6.5 * breath
            rot_base = state.t * 4.0
            for i in range(8):
                ang = rot_base + i * 45.0
                self._draw_petal(
                    painter,
                    lotus_c,
                    ang,
                    back_len,
                    back_w,
                    mix_color(cyan, "#0E7490", 0.25),
                    mix_color(mint, pearl, 0.38),
                    petal_rim,
                    alpha=0.72 if is_dark else 0.64,
                    outline_w=1.05 if is_dark else 1.25,
                )

            # Front lotus petal ring
            front_len = 18.0 + 13.5 * breath
            front_w = 11.2 + 5.8 * breath
            for i in range(8):
                ang = rot_base + 22.5 + i * 45.0
                self._draw_petal(
                    painter,
                    lotus_c,
                    ang,
                    front_len,
                    front_w,
                    mix_color(mint, cyan, 0.36),
                    pearl,
                    petal_rim,
                    alpha=0.88 if is_dark else 0.84,
                    outline_w=1.15 if is_dark else 1.35,
                )

            # Delicate ring of 8 luminous lotus stamen pearls around core
            st_r = 12.2 + 6.8 * breath
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            for i in range(8):
                ang = math.radians(rot_base * 1.4 + i * 45.0)
                sp = QPointF(cx + math.cos(ang) * st_r, cy + math.sin(ang) * st_r)
                painter.setBrush(QBrush(qc(hold_gold if hold_glow > 0.25 else "#FFFFFF", 0.65 + 0.30 * hold_glow)))
                painter.drawEllipse(sp, 1.45, 1.45)
            painter.restore()

            # Central luminous breathing core orb
            orb_r = 9.5 + 6.5 * breath
            orb_rg = QRadialGradient(QPointF(cx - orb_r * 0.25, cy - orb_r * 0.28), orb_r * 1.45)
            orb_rg.setColorAt(0.0, qc("#FFFFFF", 0.96))
            orb_rg.setColorAt(0.45, mix_color(mint, hold_gold, hold_glow * 0.50, 0.94))
            orb_rg.setColorAt(1.0, qc(cyan, 0.82))
            painter.setBrush(QBrush(orb_rg))
            painter.setPen(ink_pen(mix_color(petal_rim, hold_gold, hold_glow * 0.4), 1.3, alpha=0.55))
            painter.drawEllipse(lotus_c, orb_r, orb_r)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", 0.84)))
            painter.drawEllipse(QPointF(cx - orb_r * 0.28, cy - orb_r * 0.30), orb_r * 0.32, orb_r * 0.22)

            if hold_glow > 0.15:
                draw_sparkle(painter, lotus_c, 6.8 * hold_glow, "#FFFFFF", rotation_deg=state.t * 20.0, alpha=0.92)

            # Razor-sharp font-independent 4 · 2 · 6 floating phase pip bar at bottom
            pill_w, pill_h = 128.0, 16.5
            pill_x = cx - pill_w * 0.5
            pill_y = 92.0
            bar_rect = QRectF(pill_x, pill_y, pill_w, pill_h)
            draw_pill_badge(
                painter,
                bar_rect,
                qc("#0F2E38" if is_dark else "#FFFFFF", 0.78 if is_dark else 0.88),
                qc(cyan, 0.34 if is_dark else 0.26),
                border_w=1.0,
            )

            seg_defs = [
                (0, 4.0, "4", cyan),
                (1, 2.0, "2", hold_gold if is_dark else qc("#0EA5E9")),
                (2, 6.0, "6", mint if is_dark else qc("#14B8A6")),
            ]
            inner_x = pill_x + 4.5
            inner_w = pill_w - 9.0
            gap = 3.5
            usable_w = inner_w - gap * 2.0
            cur_x = inner_x
            for idx, weight, label, seg_col in seg_defs:
                sw = usable_w * (weight / 12.0)
                seg_r = QRectF(cur_x, pill_y + 2.8, sw, pill_h - 5.6)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(text_ink, 0.11 if not is_dark else 0.16)))
                painter.drawRoundedRect(seg_r, 5.2, 5.2)

                fill_ratio = 1.0 if idx < stage_idx else (stage_u if idx == stage_idx else 0.0)
                if fill_ratio > 0.01:
                    f_rect = QRectF(cur_x, pill_y + 2.8, max(6.0, sw * fill_ratio), pill_h - 5.6)
                    painter.setBrush(QBrush(qc(seg_col, 0.94 if idx == stage_idx else 0.48)))
                    painter.drawRoundedRect(f_rect, 5.2, 5.2)

                digit_c = QPointF(cur_x + sw * 0.5, pill_y + pill_h * 0.5)
                # Base dark/light numeral on unfilled track
                _draw_vector_digit(
                    painter,
                    digit_c,
                    label,
                    6.8,
                    text_ink,
                    width=1.45,
                    alpha=0.88 if idx == stage_idx else 0.62,
                )
                # Liquid clip-reveal high-contrast numeral inside the filled progress bar
                if fill_ratio > 0.01:
                    filled_col = "#112A33" if (is_dark and idx == 1) else "#FFFFFF"
                    painter.save()
                    painter.setClipRect(f_rect, Qt.ClipOperation.IntersectClip)
                    _draw_vector_digit(
                        painter,
                        digit_c,
                        label,
                        6.8,
                        filled_col,
                        width=1.45,
                        alpha=0.98 if idx == stage_idx else 0.90,
                    )
                    painter.restore()
                cur_x += sw + gap


# ---------------------------------------------------------------------------
# 5. eye_track — 追光护眼 (Twilight-Indigo & Firefly Gold)
# ---------------------------------------------------------------------------


def _infinity_point(cx: float, cy: float, rx: float, ry: float, theta: float) -> QPointF:
    """Smooth Bernoulli lemniscate infinity (∞) coordinate."""
    st = math.sin(theta)
    ct = math.cos(theta)
    denom = 1.0 + st * st
    return QPointF(cx + (rx * ct) / denom, cy + (ry * st * ct * 1.95) / denom)


class EyeTrackCardRenderer(BaseExerciseCardRenderer):
    """Adorable wide eyes whose glowing pupils track a golden firefly along a silky ∞ trail."""

    spec = ExerciseCardSpec(
        exercise_id="eye_track",
        category="呼吸护眼",
        accent_hex="#6366F1",
        accent2_hex="#FBBF24",
        bg_light_hex="#EEF2FF",
        bg_dark_hex="#141833",
        ink_light_hex="#2E2A6E",
        ink_dark_hex="#E0E7FF",
        title_short="追光护眼",
        duration_sec=48,
        stealth=True,
    )

    def _draw_eye(
        self,
        painter: QPainter,
        center: QPointF,
        rx: float,
        ry: float,
        gaze: QPointF,
        blink: float,
        ink: QColor,
        lash_ink: QColor,
        indigo: QColor,
        gold: QColor,
        is_dark: bool,
    ) -> None:
        painter.save()
        open_h = max(0.08, 1.0 - clamp01(blink))

        if open_h < 0.25:
            lash = QPainterPath()
            lash.moveTo(center.x() - rx * 0.92, center.y())
            lash.quadTo(center.x(), center.y() + ry * 0.65, center.x() + rx * 0.92, center.y())
            painter.setPen(ink_pen(lash_ink, 2.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(lash)
            for t_off in (-0.55, 0.0, 0.55):
                lx = center.x() + rx * t_off
                ly = center.y() + ry * (0.34 if t_off == 0.0 else 0.19)
                painter.setPen(ink_pen(lash_ink, 1.6))
                painter.drawLine(QPointF(lx, ly), QPointF(lx + t_off * 3.5, ly + 4.8))
            painter.restore()
            return

        sclera_rect = QRectF(center.x() - rx, center.y() - ry * open_h, rx * 2.0, ry * 2.0 * open_h)
        sclera_path = QPainterPath()
        sclera_path.addEllipse(sclera_rect)

        painter.save()
        painter.setClipPath(sclera_path)

        sg = QLinearGradient(center.x(), center.y() - ry, center.x(), center.y() + ry)
        if is_dark:
            sg.setColorAt(0.0, qc("#DCE3FF"))
            sg.setColorAt(1.0, qc("#F8FAFF"))
        else:
            sg.setColorAt(0.0, qc("#F8FAFF"))
            sg.setColorAt(1.0, qc("#FFFFFF"))
        painter.fillPath(sclera_path, QBrush(sg))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc(indigo, 0.14)))
        painter.drawEllipse(QPointF(center.x(), center.y() - ry * 0.68), rx * 1.1, ry * 0.72)

        px = center.x() + gaze.x()
        py = center.y() + gaze.y() * open_h
        iris_r = 9.0
        ig = QRadialGradient(QPointF(px, py + iris_r * 0.2), iris_r * 1.25)
        ig.setColorAt(0.0, qc("#38BDF8"))
        ig.setColorAt(0.45, indigo)
        ig.setColorAt(1.0, darken(indigo, 0.44))
        painter.setBrush(QBrush(ig))
        painter.drawEllipse(QPointF(px, py), iris_r, iris_r)

        painter.setBrush(QBrush(qc("#1B193D")))
        painter.drawEllipse(QPointF(px, py), 4.6, 4.6)

        painter.setBrush(QBrush(qc("#FFFFFF", 0.96)))
        painter.drawEllipse(QPointF(px - 2.5, py - 3.1), 2.4, 2.1)
        painter.setBrush(QBrush(lighten(gold, 0.35)))
        painter.drawEllipse(QPointF(px + 2.7, py + 2.6), 1.45, 1.45)
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(ink_pen(ink, 2.0))
        painter.drawPath(sclera_path)
        painter.setPen(ink_pen(lash_ink if is_dark else ink, 2.8 if not is_dark else 2.2))
        painter.drawArc(
            QRectF(center.x() - rx - 0.5, center.y() - ry * open_h - 0.5, rx * 2.0 + 1.0, ry * 2.0 * open_h + 1.0),
            22 * 16,
            136 * 16,
        )
        painter.restore()

    def paint_stage(self, painter: QPainter, rect: QRectF, state: ExerciseCardState) -> None:
        is_dark = state.is_dark
        eye_ink = _figure_ink(self.spec, is_dark)
        sky_ink = qc("#C7D2FE") if is_dark else eye_ink
        indigo = self.spec.accent()
        gold = self.spec.accent2()

        # Rich starry velvet indigo in dark mode (zero muddy warm-grey corners!)
        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#F2F4FF" if not is_dark else "#181E46",
            bot_color="#DFE5FF" if not is_dark else "#0D102A",
            glow_center=(0.5, 0.52),
            glow_radius=0.70,
            glow_alpha=0.28 if is_dark else 0.18,
        )

        with stage_space(painter, rect):
            # Subtle deep indigo-violet bottom horizon wash in dark mode
            if is_dark:
                painter.setPen(Qt.PenStyle.NoPen)
                wash = QLinearGradient(0.0, 56.0, 0.0, STAGE_HEIGHT)
                wash.setColorAt(0.0, qc("#312E81", 0.0))
                wash.setColorAt(1.0, qc("#1E1B4B", 0.58))
                painter.fillRect(QRectF(0.0, 56.0, STAGE_WIDTH, STAGE_HEIGHT - 56.0), QBrush(wash))

            # Dreamy twilight stars & tiny constellation dots
            star_seeds = [
                (26.0, 26.0, 3.8, 0.1),
                (180.0, 24.0, 4.2, 0.38),
                (104.0, 17.0, 3.2, 0.62),
                (22.0, 92.0, 3.0, 0.80),
                (186.0, 94.0, 3.4, 0.24),
            ]
            for sx, sy, ss, ph in star_seeds:
                tw = 0.48 + 0.52 * abs(osc(state.t, 2.8, ph))
                draw_sparkle(painter, QPointF(sx, sy), ss * tw, gold if ph < 0.5 else qc("#A5B4FC" if is_dark else "#6366F1"), alpha=0.84 * tw)

            painter.setPen(Qt.PenStyle.NoPen)
            for dx, dy in ((38.0, 16.0), (166.0, 14.0), (16.0, 62.0), (192.0, 68.0)):
                painter.setBrush(QBrush(qc("#E0E7FF" if is_dark else indigo, 0.32)))
                painter.drawEllipse(QPointF(dx, dy), 1.15, 1.15)

            inf_cx, inf_cy = 104.0, 81.5
            inf_rx, inf_ry = 58.0, 16.0

            steps = 72
            track = QPainterPath()
            for i in range(steps + 1):
                th = 2.0 * math.pi * (i / steps)
                pt = _infinity_point(inf_cx, inf_cy, inf_rx, inf_ry, th)
                if i == 0:
                    track.moveTo(pt)
                else:
                    track.lineTo(pt)
            track.closeSubpath()

            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(indigo, 5.4, alpha=0.22 if is_dark else 0.14))
            painter.drawPath(track)
            painter.setPen(ink_pen("#A5B4FC" if is_dark else mix_color(indigo, eye_ink, 0.22), 1.85, style=Qt.PenStyle.DashLine, alpha=0.58 if is_dark else 0.48))
            painter.drawPath(track)
            painter.restore()

            theta = 2.0 * math.pi * cycle_phase(state.t, 5.6, 0.08)
            orb_pt = _infinity_point(inf_cx, inf_cy, inf_rx, inf_ry, theta)

            # Vibrant golden ribbon comet trail fading smoothly behind the firefly
            trail_pts = 24
            for i in range(trail_pts):
                frac = i / max(1, trail_pts - 1)
                th_prev = theta - (1.0 - frac) * 1.18
                th_next = theta - (1.0 - frac - 1.0 / trail_pts) * 1.18
                p0 = _infinity_point(inf_cx, inf_cy, inf_rx, inf_ry, th_prev)
                p1 = _infinity_point(inf_cx, inf_cy, inf_rx, inf_ry, th_next)
                t_col = mix_color("#F59E0B", "#FEF08A", frac)
                painter.setPen(ink_pen(t_col, 1.3 + 3.3 * frac, alpha=0.14 + 0.72 * frac))
                painter.drawLine(p0, p1)

            left_eye = QPointF(72.0, 41.0)
            right_eye = QPointF(136.0, 41.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FB7185", 0.28 if is_dark else 0.24)))
            painter.drawEllipse(QPointF(47.0, 56.5), 9.5, 5.2)
            painter.drawEllipse(QPointF(161.0, 56.5), 9.5, 5.2)

            brow_lift = (orb_pt.y() - inf_cy) * 0.08
            painter.setPen(ink_pen(sky_ink, 2.05, alpha=0.78))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for ex, sgn in ((left_eye.x(), -1.0), (right_eye.x(), 1.0)):
                bp = QPainterPath()
                bp.moveTo(ex - 11.0, 21.5 + brow_lift)
                bp.quadTo(ex + sgn * 1.5, 17.0 + brow_lift, ex + 11.0, 22.0 + brow_lift)
                painter.drawPath(bp)

            cyc_b = cycle_phase(state.t, 6.2, 0.15)
            blink = 0.0
            if 0.88 < cyc_b < 0.96:
                blink = math.sin(math.pi * (cyc_b - 0.88) / 0.08)

            # Soft clamped vertical gaze so iris always sits harmoniously inside sclera
            for eye_c in (left_eye, right_eye):
                dx = orb_pt.x() - eye_c.x()
                dy = orb_pt.y() - eye_c.y()
                dist = max(1e-3, math.hypot(dx, dy))
                gx = clamp01(abs(dx) / 56.0) * (8.5 if dx >= 0 else -8.5)
                gy = max(-3.5, min(3.8, (dy / dist) * 4.2))
                self._draw_eye(painter, eye_c, 22.5, 15.8, QPointF(gx, gy), blink, eye_ink, sky_ink, indigo, gold, is_dark)

            # Luminous golden firefly orb with warm amber ring & bright white star core
            glow_r = 15.0 + 2.5 * osc(state.t, 1.4)
            fg = QRadialGradient(orb_pt, glow_r)
            fg.setColorAt(0.0, qc("#FEF9C3", 0.95))
            fg.setColorAt(0.38, qc(gold, 0.62))
            fg.setColorAt(1.0, qc("#F59E0B", 0.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(fg))
            painter.drawEllipse(orb_pt, glow_r, glow_r)

            painter.setBrush(QBrush(qc("#FBBF24")))
            painter.setPen(ink_pen("#FFFBEB", 1.35, alpha=0.92))
            painter.drawEllipse(orb_pt, 5.2, 5.2)
            draw_sparkle(painter, orb_pt, 6.2, "#FFFFFF", rotation_deg=state.t * 48.0, alpha=0.95)

            draw_status_dot(painter, QPointF(inf_cx, inf_cy), 1.9, "#A5B4FC" if is_dark else indigo, alpha=0.45)


# ---------------------------------------------------------------------------
# Export map required by app/alert_cards/__init__.py
# ---------------------------------------------------------------------------

RENDERERS: dict[str, type[BaseExerciseCardRenderer]] = {
    "wrist_shake": WristShakeCardRenderer,
    "finger_spread": FingerSpreadCardRenderer,
    "overhead_reach": OverheadReachCardRenderer,
    "belly_breath": BellyBreathCardRenderer,
    "eye_track": EyeTrackCardRenderer,
}

__all__ = [
    "WristShakeCardRenderer",
    "FingerSpreadCardRenderer",
    "OverheadReachCardRenderer",
    "BellyBreathCardRenderer",
    "EyeTrackCardRenderer",
    "RENDERERS",
]
