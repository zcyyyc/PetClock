"""Bespoke animated reminder cards for the 4 腰背舒展 (back) exercises.

Cards exported in ``RENDERERS``:
- ``glute_squeeze`` (臀肌激活) — cozy seated cushion posture with rising golden strength rings.
- ``chest_open`` (W字扩胸) — front silhouette opening wide into a luminous glowing W shape.
- ``seated_twist`` (脊柱扭转) — 3/4 seated torso twisting left/right with twin cyan-violet ribbons.
- ``seated_cat_cow`` (猫牛波浪背) — side-profile flowing spine ribbon with glowing vertebra beads.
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
    QPen,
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
    draw_bokeh_dots,
    draw_breath_mist,
    draw_capsule_limb,
    draw_curved_arrow,
    draw_cute_head,
    draw_floor_shadow,
    draw_sparkle,
    draw_stage_backdrop,
    draw_status_dot,
    ease_in_out,
    ink_pen,
    lighten,
    mix_color,
    osc,
    qc,
    smoothstep,
    stage_space,
)


def _bezier_pt(
    p0: QPointF,
    p1: QPointF,
    p2: QPointF,
    p3: QPointF,
    u: float,
) -> QPointF:
    """Evaluate a cubic Bezier curve at parameter ``u`` in [0, 1]."""
    m = 1.0 - u
    return QPointF(
        m * m * m * p0.x()
        + 3.0 * m * m * u * p1.x()
        + 3.0 * m * u * u * p2.x()
        + u * u * u * p3.x(),
        m * m * m * p0.y()
        + 3.0 * m * m * u * p1.y()
        + 3.0 * m * u * u * p2.y()
        + u * u * u * p3.y(),
    )


def _draw_chevron(
    painter: QPainter,
    center: QPointF,
    direction_deg: float,
    size: float,
    color: QColor | str,
    *,
    width: float = 2.0,
    alpha: float = 0.9,
) -> None:
    """Draw a crisp rounded chevron pointing toward ``direction_deg`` (0=right, 90=up)."""
    rad = math.radians(direction_deg)
    ux, uy = math.cos(rad), -math.sin(rad)
    px, py = -uy, ux
    tip = QPointF(center.x() + ux * size * 0.46, center.y() + uy * size * 0.46)
    back = QPointF(center.x() - ux * size * 0.42, center.y() - uy * size * 0.42)
    p1 = QPointF(back.x() + px * size * 0.64, back.y() + py * size * 0.64)
    p2 = QPointF(back.x() - px * size * 0.64, back.y() - py * size * 0.64)
    path = QPainterPath()
    path.moveTo(p1)
    path.lineTo(tip)
    path.lineTo(p2)
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.drawPath(path)
    painter.restore()


def _draw_seamless_arm_path(
    painter: QPainter,
    p0: QPointF,
    p1: QPointF,
    p2: QPointF,
    thickness: float,
    fill: QColor | str,
    outline: QColor | str,
    outline_w: float,
) -> None:
    """Draw a bent 2-segment rounded arm with zero internal joint seams."""
    path = QPainterPath()
    path.moveTo(p0)
    path.lineTo(p1)
    path.lineTo(p2)
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if outline_w > 0.0:
        painter.setPen(ink_pen(outline, thickness + outline_w * 2.0))
        painter.drawPath(path)
    painter.setPen(ink_pen(fill, thickness))
    painter.drawPath(path)
    painter.restore()


def _draw_faded_ellipse_arc(
    painter: QPainter,
    center: QPointF,
    rx: float,
    ry: float,
    start_deg: float,
    span_deg: float,
    color: QColor | str,
    *,
    width: float = 2.0,
    alpha: float = 0.7,
    glow: bool = True,
) -> None:
    """Draw an elliptical arc whose ends taper softly to transparent via gradient pen."""
    if abs(span_deg) < 2.0 or alpha <= 0.01:
        return
    rect = QRectF(center.x() - rx, center.y() - ry, rx * 2.0, ry * 2.0)
    path = QPainterPath()
    path.arcMoveTo(rect, start_deg)
    path.arcTo(rect, start_deg, span_deg)

    grad = QLinearGradient(center.x() - rx, center.y(), center.x() + rx, center.y())
    grad.setColorAt(0.0, qc(color, 0.0))
    grad.setColorAt(0.20, qc(color, alpha * 0.85))
    grad.setColorAt(0.50, qc(color, alpha))
    grad.setColorAt(0.80, qc(color, alpha * 0.85))
    grad.setColorAt(1.0, qc(color, 0.0))

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if glow:
        g_grad = QLinearGradient(center.x() - rx, center.y(), center.x() + rx, center.y())
        g_grad.setColorAt(0.0, qc(color, 0.0))
        g_grad.setColorAt(0.50, qc(color, alpha * 0.30))
        g_grad.setColorAt(1.0, qc(color, 0.0))
        gp = QPen(QBrush(g_grad), width * 2.8)
        gp.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(gp)
        painter.drawPath(path)

    pen = QPen(QBrush(grad), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawPath(path)
    painter.restore()


# ---------------------------------------------------------------------------
# 1. Glute Squeeze (臀肌激活) — Golden Amber & Honey Cream
# ---------------------------------------------------------------------------


class GluteSqueezeCardRenderer(BaseExerciseCardRenderer):
    """Cozy seated-cushion silhouette with rising golden strength rings & lift wave."""

    spec = ExerciseCardSpec(
        exercise_id="glute_squeeze",
        category="腰背舒展",
        accent_hex="#E89B2D",
        accent2_hex="#F4C26B",
        bg_light_hex="#FFF7E8",
        bg_dark_hex="#261E15",
        ink_light_hex="#5C3D1E",
        ink_dark_hex="#F5E3C5",
        title_short="臀肌激活",
        duration_sec=42,
        stealth=True,
    )

    @staticmethod
    def _engage_curve(t: float) -> float:
        """Hold/release curve matching 4:3 rhythm scaled to a lively 3.8s loop."""
        ph = cycle_phase(t, 3.8)
        if ph < 0.17:
            return ease_in_out(ph / 0.17)
        if ph < 0.58:
            hold_u = (ph - 0.17) / 0.41
            return 0.94 + 0.06 * math.sin(hold_u * math.pi * 2.0)
        if ph < 0.80:
            return 1.0 - ease_in_out((ph - 0.58) / 0.22)
        return 0.0

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        engage = self._engage_curve(t)

        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        gold_hot = QColor("#FFD87F") if is_dark else QColor("#F59E0B")
        outline = qc("#3B2616") if is_dark else qc(self.spec.ink_light_hex)
        skin_fill = qc("#F6DFC7") if is_dark else qc("#FFF2E2")
        sweater_top = qc("#EAB26B") if is_dark else qc("#F6BE72")
        sweater_bot = qc("#CA8238") if is_dark else qc("#DE9344")
        pants_fill = qc("#785745") if is_dark else qc("#88634C")
        cushion_top = qc("#F6CF92") if is_dark else qc("#FFE8BE")
        cushion_bot = qc("#CD924B") if is_dark else qc("#E6AF61")
        wood_fill = qc("#8B5F3C") if is_dark else qc("#BA8456")

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#2D2318" if is_dark else "#FFFBF2",
            bot_color="#211810" if is_dark else "#FBEAD0",
            glow_center=(0.48, 0.68),
            glow_radius=0.68,
            glow_alpha=(0.30 if is_dark else 0.24) + 0.14 * engage,
            show_horizon=True,
            horizon_y=0.86,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                accent2 if is_dark else "#F7C572",
                t,
                seeds=(
                    (0.18, 0.34, 0.64, 0.12),
                    (0.84, 0.28, 0.78, 0.44),
                    (0.76, 0.72, 0.56, 0.76),
                    (0.28, 0.78, 0.50, 0.28),
                ),
                max_radius=12.0,
                alpha=0.14 if is_dark else 0.18,
            )

            # Ground contact shadow (horizon y=100)
            draw_floor_shadow(
                painter, 102.0, 100.0, 48.0 + 3.0 * engage, 4.4,
                "#0B0704" if is_dark else "#8B5A28",
                alpha=0.34 if is_dark else 0.18,
            )

            # Radiant golden vitality aura beneath/behind seated core
            core_pt = QPointF(94.0, 79.0 - engage * 1.4)
            aura_r = 35.0 + 20.0 * engage
            aura = QRadialGradient(core_pt, aura_r)
            aura.setColorAt(0.0, qc(gold_hot, (0.44 if is_dark else 0.36) * (0.35 + 0.65 * engage)))
            aura.setColorAt(0.55, qc(accent, (0.20 if is_dark else 0.16) * (0.35 + 0.65 * engage)))
            aura.setColorAt(1.0, qc(accent, 0.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(aura))
            painter.drawEllipse(core_pt, aura_r, aura_r * 0.74)

            # Back halves of softly feathered rising golden strength rings
            ring_color = "#FFD982" if is_dark else "#E5911B"
            for i in range(3):
                u = cycle_phase(t, 2.3, i / 3.0)
                ry_pos = 81.5 - u * 44.0
                rx = 29.0 + u * 28.0
                ry = 7.4 + u * 5.0
                ring_a = (0.14 + 0.42 * engage) * math.sin(math.pi * u)
                _draw_faded_ellipse_arc(
                    painter, QPointF(94.0, ry_pos), rx, ry,
                    12.0, 156.0, ring_color,
                    width=1.8 - 0.5 * u, alpha=ring_a, glow=True,
                )

            # Minimal cozy Scandinavian chair
            draw_capsule_limb(
                painter, QPointF(71.5, 88.0), QPointF(68.0, 99.0),
                3.4, wood_fill, outline, outline_w=1.25,
            )
            draw_capsule_limb(
                painter, QPointF(118.0, 88.0), QPointF(121.0, 99.0),
                3.4, wood_fill, outline, outline_w=1.25,
            )
            draw_capsule_limb(
                painter, QPointF(69.0, 83.0), QPointF(66.5, 48.0),
                3.8, wood_fill, outline, outline_w=1.3,
            )
            painter.save()
            painter.setBrush(QBrush(mix_color(wood_fill, cushion_top, 0.36)))
            painter.setPen(ink_pen(outline, 1.45))
            painter.drawRoundedRect(QRectF(62.8, 43.0, 7.6, 18.5), 3.8, 3.8)
            painter.setBrush(QBrush(wood_fill))
            painter.drawRoundedRect(QRectF(64.0, 84.6, 60.0, 5.2), 2.6, 2.6)
            painter.restore()

            # Plush golden cushion (subtly compresses & glows amber on hold)
            sq = engage * 1.8
            cush_rect = QRectF(67.5 - sq * 0.55, 74.5 + sq, 54.0 + sq * 1.1, 11.2 - sq * 0.55)
            cush_grad = QLinearGradient(cush_rect.left(), cush_rect.top(), cush_rect.left(), cush_rect.bottom())
            cush_grad.setColorAt(0.0, mix_color(cushion_top, gold_hot, engage * 0.42))
            cush_grad.setColorAt(1.0, mix_color(cushion_bot, accent, engage * 0.30))
            painter.save()
            if engage > 0.06:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(gold_hot, 5.0, alpha=0.32 * engage))
                painter.drawRoundedRect(cush_rect.adjusted(-1.0, -0.4, 1.0, 0.4), 5.8, 5.8)
            painter.setBrush(QBrush(cush_grad))
            painter.setPen(ink_pen(outline, 1.6))
            painter.drawRoundedRect(cush_rect, 5.6, 5.6)
            painter.setPen(ink_pen("#FFFFFF", 1.35, alpha=0.45 if not is_dark else 0.28))
            painter.drawLine(
                QPointF(cush_rect.left() + 8.5, cush_rect.top() + 2.8),
                QPointF(cush_rect.right() - 8.5, cush_rect.top() + 2.8),
            )
            painter.restore()

            # Seated silhouette (gently lifts taller on hold)
            lift = engage * 2.8
            hip = QPointF(92.0, 72.6 - lift * 0.6)
            knee = QPointF(132.0, 73.2 - lift * 0.15)
            ankle = QPointF(134.0, 95.5)

            # Thigh & shin drawn as one continuous seamless capsule path!
            _draw_seamless_arm_path(painter, hip, knee, ankle, 13.0, pants_fill, outline, 1.65)

            # Cute minimal sneaker resting flush on horizon
            shoe = QPainterPath()
            shoe.moveTo(127.5, 99.0)
            shoe.lineTo(148.0, 99.0)
            shoe.cubicTo(150.0, 94.8, 144.8, 92.2, 137.5, 92.6)
            shoe.lineTo(129.5, 92.8)
            shoe.quadTo(126.5, 95.4, 127.5, 99.0)
            shoe.closeSubpath()
            painter.save()
            painter.setBrush(QBrush(qc("#EBD3B4") if is_dark else qc("#FFF7EA")))
            painter.setPen(ink_pen(outline, 1.5))
            painter.drawPath(shoe)
            painter.setPen(ink_pen(accent, 1.6, alpha=0.9))
            painter.drawLine(QPointF(128.8, 97.6), QPointF(146.8, 97.6))
            painter.restore()

            # Cozy upright sweater torso draping smoothly over the hip
            lean_x = 1.6 * engage
            torso = QPainterPath()
            torso.moveTo(81.0, 73.0 - lift * 0.5)
            torso.cubicTo(
                78.6, 58.0 - lift,
                81.2 + lean_x * 0.4, 44.5 - lift,
                91.0 + lean_x, 43.2 - lift,
            )
            torso.cubicTo(
                100.8 + lean_x, 43.2 - lift,
                104.8 + lean_x * 0.4, 56.5 - lift * 0.75,
                104.2, 72.2 - lift * 0.5,
            )
            torso.quadTo(92.5, 76.2 - lift * 0.45, 81.0, 73.0 - lift * 0.5)
            torso.closeSubpath()
            sw_grad = QLinearGradient(82.0, 43.0 - lift, 104.0, 74.0 - lift)
            sw_grad.setColorAt(0.0, sweater_top)
            sw_grad.setColorAt(1.0, sweater_bot)
            painter.save()
            painter.setBrush(QBrush(sw_grad))
            painter.setPen(ink_pen(outline, 1.65))
            painter.drawPath(torso)
            # Subtle warm sweater hem stripe & chest highlight
            painter.setPen(ink_pen(darken(sweater_bot, 0.14), 1.4, alpha=0.55))
            painter.drawLine(QPointF(83.0, 70.6 - lift * 0.5), QPointF(102.0, 70.2 - lift * 0.5))
            painter.setPen(ink_pen("#FFFFFF", 1.7, alpha=0.34))
            painter.drawLine(
                QPointF(94.5 + lean_x, 49.0 - lift),
                QPointF(98.2 + lean_x * 0.5, 62.0 - lift * 0.7),
            )
            painter.restore()

            # Relaxed foreground arm (seamless bent path + tiny white cuff)
            shoulder = QPointF(91.5 + lean_x * 0.6, 50.0 - lift)
            elbow = QPointF(97.5 + lean_x * 0.2, 66.2 - lift * 0.55)
            hand = QPointF(119.0, 67.6 - lift * 0.25)
            arm_fill = lighten(sweater_top, 0.12) if not is_dark else lighten(sweater_top, 0.06)
            _draw_seamless_arm_path(painter, shoulder, elbow, hand, 7.2, arm_fill, outline, 1.5)
            painter.save()
            painter.setBrush(QBrush(skin_fill))
            painter.setPen(ink_pen(outline, 1.45))
            painter.drawEllipse(hand, 4.0, 3.5)
            painter.restore()

            # Neck & smiling side-profile head gently lifting upward
            draw_capsule_limb(
                painter,
                QPointF(91.5 + lean_x, 44.2 - lift),
                QPointF(92.4 + lean_x * 1.15, 36.8 - lift),
                7.2, skin_fill, outline, outline_w=1.45,
            )
            blink = 1.0 if (0.86 < cycle_phase(t, 4.2) < 0.93) else 0.0
            draw_cute_head(
                painter,
                QPointF(93.8 + lean_x * 1.2, 29.4 - lift),
                11.8,
                skin_fill,
                outline,
                tilt_deg=-3.6 * engage,
                profile=True,
                facing=1,
                blink=blink,
                blush_color="#F2957B",
                hair_color="#7C4F28" if not is_dark else "#51321A",
                outline_w=1.6,
            )

            # Front halves of softly feathered rising golden strength rings
            for i in range(3):
                u = cycle_phase(t, 2.3, i / 3.0)
                ry_pos = 81.5 - u * 44.0
                rx = 29.0 + u * 28.0
                ry = 7.4 + u * 5.0
                ring_a = (0.18 + 0.62 * engage) * math.sin(math.pi * u)
                _draw_faded_ellipse_arc(
                    painter, QPointF(94.0, ry_pos), rx, ry,
                    192.0, 156.0, gold_hot if is_dark else ring_color,
                    width=2.0 - 0.55 * u, alpha=ring_a, glow=True,
                )

            # Clean floating upward posture-lift chevrons (zero twiggy line!)
            for idx in range(3):
                cu = cycle_phase(t, 1.9, idx / 3.0)
                cy_ch = 78.0 - cu * 38.0
                ch_a = (0.18 + 0.72 * engage) * math.sin(math.pi * cu)
                _draw_chevron(
                    painter,
                    QPointF(162.0, cy_ch),
                    90.0,
                    8.8,
                    gold_hot if is_dark else "#DC820E",
                    width=2.25,
                    alpha=ch_a,
                )

            # Subtle opposing lift chevron on left side
            left_cu = cycle_phase(t, 2.0, 0.3)
            _draw_chevron(
                painter,
                QPointF(48.0, 76.0 - left_cu * 26.0),
                90.0,
                7.8,
                gold_hot if is_dark else accent,
                width=2.0,
                alpha=(0.14 + 0.54 * engage) * math.sin(math.pi * left_cu),
            )

            # Rising golden sparkles during active hold
            for sx, base_y, ph, sz in (
                (58.0, 72.0, 0.08, 4.3),
                (132.0, 58.0, 0.42, 3.8),
                (149.0, 44.0, 0.72, 4.6),
                (44.0, 46.0, 0.55, 3.2),
            ):
                su = cycle_phase(t, 2.4, ph)
                sp_a = (0.18 + 0.72 * engage) * math.sin(math.pi * su)
                draw_sparkle(
                    painter,
                    QPointF(sx, base_y - su * 14.0),
                    sz * (0.68 + 0.42 * engage),
                    gold_hot if is_dark else "#F5A623",
                    rotation_deg=t * 28.0 + ph * 90.0,
                    alpha=sp_a,
                )


# ---------------------------------------------------------------------------
# 2. Chest Open (W字扩胸) — Coral-Peach & Sunset Gold
# ---------------------------------------------------------------------------


class ChestOpenCardRenderer(BaseExerciseCardRenderer):
    """Front silhouette opening bent elbows into a luminous glowing W with wing aura rays."""

    spec = ExerciseCardSpec(
        exercise_id="chest_open",
        category="腰背舒展",
        accent_hex="#EE6C59",
        accent2_hex="#F8A96B",
        bg_light_hex="#FFF2EC",
        bg_dark_hex="#291A1D",
        ink_light_hex="#5C2E31",
        ink_dark_hex="#FADFD6",
        title_short="W字扩胸",
        duration_sec=48,
        stealth=False,
    )

    @staticmethod
    def _open_curve(t: float) -> float:
        """4:2 open:close cycle harmonized to a snappy 3.6s loop."""
        ph = cycle_phase(t, 3.6)
        if ph < 0.24:
            return ease_in_out(ph / 0.24)
        if ph < 0.67:
            hold_u = (ph - 0.24) / 0.43
            return 0.94 + 0.06 * math.sin(hold_u * math.pi)
        if ph < 0.92:
            return 1.0 - ease_in_out((ph - 0.67) / 0.25)
        return 0.0

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        op = self._open_curve(t)

        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        glow_gold = QColor("#FFD08A") if is_dark else QColor("#FF905E")
        outline = qc("#3B1C22") if is_dark else qc(self.spec.ink_light_hex)
        skin_fill = qc("#F6DFCD") if is_dark else qc("#FFF2E7")
        top_fill = qc("#E67A68") if is_dark else qc("#F48A77")
        top_dark = qc("#BE5147") if is_dark else qc("#DE6958")
        arm_fill = lighten(top_fill, 0.12) if not is_dark else lighten(top_fill, 0.06)

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#301D22" if is_dark else "#FFF8F4",
            bot_color="#231618" if is_dark else "#FCE4D8",
            glow_center=(0.50, 0.56),
            glow_radius=0.72,
            glow_alpha=(0.30 if is_dark else 0.26) + 0.14 * op,
        )

        with stage_space(painter, rect):
            cx = 104.0
            chest_pt = QPointF(cx, 66.0)
            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                accent2,
                t,
                seeds=(
                    (0.16, 0.26, 0.65, 0.05),
                    (0.84, 0.28, 0.72, 0.41),
                    (0.20, 0.80, 0.58, 0.70),
                    (0.80, 0.78, 0.62, 0.88),
                ),
                max_radius=13.0,
                alpha=0.14 if is_dark else 0.18,
            )

            # Soft tapered radiant fan beams blooming outward from chest!
            if op > 0.04:
                beam_angles = (-62.0, -34.0, 0.0, 34.0, 62.0)
                for i, off_deg in enumerate(beam_angles):
                    ang = math.radians(90.0 + off_deg)
                    half_w = math.radians(6.5 if i % 2 == 0 else 4.8)
                    r_out = 58.0 + (22.0 + 3.5 * osc(t, 2.2, i * 0.16)) * op
                    wedge = QPainterPath()
                    wedge.moveTo(chest_pt)
                    wedge.lineTo(
                        chest_pt.x() + math.cos(ang - half_w) * r_out,
                        chest_pt.y() - math.sin(ang - half_w) * r_out,
                    )
                    wedge.lineTo(
                        chest_pt.x() + math.cos(ang + half_w) * r_out,
                        chest_pt.y() - math.sin(ang + half_w) * r_out,
                    )
                    wedge.closeSubpath()
                    bg_grad = QRadialGradient(chest_pt, r_out)
                    ba = (0.28 if is_dark else 0.26) * op * (1.0 if i % 2 == 0 else 0.72)
                    bg_grad.setColorAt(0.0, qc(glow_gold, ba))
                    bg_grad.setColorAt(0.60, qc(accent2, ba * 0.45))
                    bg_grad.setColorAt(1.0, qc(accent2, 0.0))
                    painter.save()
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(bg_grad))
                    painter.drawPath(wedge)
                    painter.restore()

            # Layered translucent wing/bloom aura ellipses behind shoulders
            for side in (-1.0, 1.0):
                wing_c = QPointF(cx + side * (22.0 + 20.0 * op), 62.0)
                wing_r = 30.0 + 14.0 * op
                wing_rg = QRadialGradient(wing_c, wing_r)
                wing_rg.setColorAt(0.0, qc(glow_gold, (0.30 if is_dark else 0.26) * (0.25 + 0.75 * op)))
                wing_rg.setColorAt(1.0, qc(accent, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(wing_rg))
                painter.drawEllipse(wing_c, wing_r, 23.0 + 9.0 * op)

            # Grounded bottom shadow
            draw_floor_shadow(
                painter, cx, 102.0, 32.0 + 8.0 * op, 4.2,
                "#0D0608" if is_dark else "#9D4B43",
                alpha=0.30 if is_dark else 0.16,
            )

            # Dynamic arm joints morphing gracefully: relaxed V-in -> wide luminous W!
            lift = op * 1.6
            sh_half = 17.5 + 3.0 * op
            sh_y = 58.2 - lift * 0.5
            elb_x = 24.5 + 17.5 * op
            elb_y = 82.0 - 2.5 * op
            # In relaxed close state, forearms sit softly low & in front of chest (no awkward hotdog shoulder!)
            hand_x = 12.0 + 44.0 * op
            hand_y = 75.0 - 29.0 * op

            l_sh = QPointF(cx - sh_half, sh_y)
            r_sh = QPointF(cx + sh_half, sh_y)
            l_el = QPointF(cx - elb_x, elb_y)
            r_el = QPointF(cx + elb_x, elb_y)
            l_hd = QPointF(cx - hand_x, hand_y)
            r_hd = QPointF(cx + hand_x, hand_y)

            # Soft glowing W halo behind arms (reads instantly as W!)
            if op > 0.12:
                w_halo = QPainterPath()
                w_halo.moveTo(l_hd)
                w_halo.lineTo(l_el)
                w_halo.lineTo(QPointF(cx, 66.0 - lift * 0.4))
                w_halo.lineTo(r_el)
                w_halo.lineTo(r_hd)
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(glow_gold, 10.5 + 3.0 * op, alpha=0.22 * op))
                painter.drawPath(w_halo)
                painter.setPen(ink_pen("#FFE8B0" if is_dark else "#FFFFFF", 3.6, alpha=0.38 * op))
                painter.drawPath(w_halo)
                painter.restore()

            # Build seamless upper-body torso path
            w_top = 39.0 + 4.5 * op
            w_bot = 27.0 + 2.0 * op
            ty = 52.5 - lift * 0.5
            by = 98.5
            ht, hb = w_top * 0.5, w_bot * 0.5
            torso = QPainterPath()
            torso.moveTo(cx - ht + 7.0, ty)
            torso.lineTo(cx + ht - 7.0, ty)
            torso.quadTo(cx + ht + 2.0, ty + 1.0, cx + ht, ty + 11.0)
            torso.cubicTo(cx + ht - 1.0, ty + 25.0, cx + hb + 1.0, by - 8.0, cx + hb, by)
            torso.lineTo(cx - hb, by)
            torso.cubicTo(cx - hb - 1.0, by - 8.0, cx - ht + 1.0, ty + 25.0, cx - ht, ty + 11.0)
            torso.quadTo(cx - ht - 2.0, ty + 1.0, cx - ht + 7.0, ty)
            torso.closeSubpath()

            t_grad = QLinearGradient(cx, ty, cx, by)
            t_grad.setColorAt(0.0, lighten(top_fill, 0.14 * op))
            t_grad.setColorAt(1.0, top_dark)

            # Layering trick for ZERO ugly shoulder seam dots:
            # 1. Draw arm outlines first -> 2. Torso outline+fill -> 3. Seamless arm fills -> 4. Hands!
            arm_w = 8.0
            arm_ol = 1.65
            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for sh, el, hd in ((l_sh, l_el, l_hd), (r_sh, r_el, r_hd)):
                ap = QPainterPath()
                ap.moveTo(sh)
                ap.lineTo(el)
                ap.lineTo(hd)
                painter.setPen(ink_pen(outline, arm_w + arm_ol * 2.0))
                painter.drawPath(ap)

            # Torso
            painter.setBrush(QBrush(t_grad))
            painter.setPen(ink_pen(outline, 1.7))
            painter.drawPath(torso)
            # Soft open-collar neckline
            painter.setBrush(QBrush(skin_fill))
            painter.setPen(ink_pen(outline, 1.35))
            collar = QPainterPath()
            collar.moveTo(cx - 6.6, ty)
            collar.quadTo(cx, ty + 6.4 + 1.6 * op, cx + 6.6, ty)
            painter.drawPath(collar)

            # Seamless filled arms overlapping shoulder smoothly with NO dark seam circle!
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for sh, el, hd in ((l_sh, l_el, l_hd), (r_sh, r_el, r_hd)):
                ap = QPainterPath()
                ap.moveTo(sh)
                ap.lineTo(el)
                ap.lineTo(hd)
                painter.setPen(ink_pen(arm_fill, arm_w))
                painter.drawPath(ap)

            # In relaxed close phase, gently outline forearm contour so folded arms stay super legible!
            close_a = clamp01((0.55 - op) / 0.45)
            if close_a > 0.02:
                for el, hd in ((l_el, l_hd), (r_el, r_hd)):
                    painter.setPen(ink_pen(outline, arm_w + arm_ol * 1.9, alpha=close_a * 0.92))
                    painter.drawLine(el, hd)
                    painter.setPen(ink_pen(lighten(arm_fill, 0.06), arm_w - 0.3, alpha=close_a))
                    painter.drawLine(el, hd)

            # Cute open palms/hands
            for hd in (l_hd, r_hd):
                painter.setBrush(QBrush(skin_fill))
                painter.setPen(ink_pen(outline, 1.45))
                painter.drawEllipse(hd, 4.3, 4.6)
            painter.restore()

            # Tasteful luminous W ribbon stroke appearing crisply as arms open wide!
            if op > 0.20:
                wa = smoothstep((op - 0.20) / 0.55)
                mid_w = QPainterPath()
                mid_w.moveTo(l_hd)
                mid_w.lineTo(l_el)
                mid_w.lineTo(QPointF(cx, 66.5 - lift * 0.4))
                mid_w.lineTo(r_el)
                mid_w.lineTo(r_hd)
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(glow_gold, 5.2, alpha=0.28 * wa))
                painter.drawPath(mid_w)
                painter.setPen(ink_pen("#FFF2C6" if is_dark else "#FFFBF0", 2.0, alpha=0.82 * wa))
                painter.drawPath(mid_w)
                painter.restore()
                # Subtle corner glow dots ONLY on wrists & elbows (no belly dot!)
                for pt in (l_hd, l_el, r_el, r_hd):
                    draw_status_dot(
                        painter, pt, 2.0, "#FFF6DA" if is_dark else "#FFFFFF",
                        ring_color=glow_gold, alpha=0.80 * wa,
                    )

            # Neck & smiling cute front head
            draw_capsule_limb(
                painter,
                QPointF(cx, 51.6 - lift * 0.5),
                QPointF(cx, 44.8 - lift),
                7.6, skin_fill, outline, outline_w=1.5,
            )
            happy_blink = smoothstep((op - 0.72) / 0.25) * 0.9
            draw_cute_head(
                painter,
                QPointF(cx, 35.6 - lift),
                12.2,
                skin_fill,
                outline,
                blink=happy_blink,
                blush_color="#F58D7E",
                hair_color="#733E35" if not is_dark else "#482625",
                outline_w=1.65,
            )

            # Crisp outward double chevrons pulsing wide on both sides!
            for side in (-1.0, 1.0):
                dir_deg = 180.0 if side < 0 else 0.0
                for idx in range(2):
                    cu = cycle_phase(t, 1.65, idx * 0.5)
                    ch_x = cx + side * (59.0 + cu * 18.0)
                    ch_a = (0.16 + 0.76 * op) * math.sin(math.pi * cu)
                    _draw_chevron(
                        painter,
                        QPointF(ch_x, 67.0 - 4.0 * op),
                        dir_deg,
                        9.0,
                        glow_gold if is_dark else accent,
                        width=2.3,
                        alpha=ch_a,
                    )

            # Sparkling wing blooms near fingertips at peak W expansion
            for sp_pt, ph, sz in (
                (QPointF(l_hd.x() - 7.5, l_hd.y() - 9.0), 0.15, 4.5),
                (QPointF(r_hd.x() + 7.5, r_hd.y() - 9.0), 0.45, 4.7),
                (QPointF(cx - 29.0, 26.0), 0.72, 3.6),
                (QPointF(cx + 29.0, 26.0), 0.05, 3.8),
            ):
                sp_u = cycle_phase(t, 2.1, ph)
                sp_a = (0.16 + 0.78 * op) * math.sin(math.pi * sp_u)
                draw_sparkle(
                    painter,
                    sp_pt,
                    sz * (0.72 + 0.38 * op),
                    "#FFE599" if is_dark else accent2,
                    rotation_deg=t * 32.0 + ph * 80.0,
                    alpha=sp_a,
                )


# ---------------------------------------------------------------------------
# 3. Seated Twist (脊柱扭转) — Iris Violet & Luminous Cyan
# ---------------------------------------------------------------------------


class SeatedTwistCardRenderer(BaseExerciseCardRenderer):
    """3/4 seated torso twisting left/right above a steady base with twin rotation ribbons."""

    spec = ExerciseCardSpec(
        exercise_id="seated_twist",
        category="腰背舒展",
        accent_hex="#8B5CF6",
        accent2_hex="#38BDF8",
        bg_light_hex="#F3F0FF",
        bg_dark_hex="#1A172B",
        ink_light_hex="#3C2A5C",
        ink_dark_hex="#EAE2FF",
        title_short="脊柱扭转",
        duration_sec=48,
        stealth=False,
    )

    @staticmethod
    def _twist_value(t: float) -> float:
        """Left → center → right → center rotation in [-1, 1] over a calm 5.2s cycle."""
        ph = cycle_phase(t, 5.2)
        if ph < 0.14:
            return -ease_in_out(ph / 0.14)
        if ph < 0.36:
            return -1.0 + 0.04 * math.sin((ph - 0.14) / 0.22 * math.pi)
        if ph < 0.50:
            return -1.0 + ease_in_out((ph - 0.36) / 0.14)
        if ph < 0.64:
            return ease_in_out((ph - 0.50) / 0.14)
        if ph < 0.86:
            return 1.0 - 0.04 * math.sin((ph - 0.64) / 0.22 * math.pi)
        return 1.0 - ease_in_out((ph - 0.86) / 0.14)

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        twist = self._twist_value(t)  # -1 = left, +1 = right
        mag = abs(twist)
        yaw = twist * 0.78  # ~45° torso turn

        violet = self.spec.accent()
        cyan = self.spec.accent2()
        outline = qc("#22183A") if is_dark else qc(self.spec.ink_light_hex)
        skin_fill = qc("#F0DFEB") if is_dark else qc("#FFF2F6")
        shirt_base = qc("#9270EA") if is_dark else qc("#9F81F5")
        shirt_shade = qc("#6343B8") if is_dark else qc("#7959D7")
        seat_top = qc("#443B6D") if is_dark else qc("#D6CEF7")
        seat_side = qc("#2E264D") if is_dark else qc("#B8ACEB")
        pants_fill = qc("#52457A") if is_dark else qc("#675996")

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#211D38" if is_dark else "#F8F6FF",
            bot_color="#161428" if is_dark else "#E8EEFF",
            glow_center=(0.50, 0.50),
            glow_radius=0.70,
            glow_alpha=(0.30 if is_dark else 0.24) + 0.10 * mag,
        )

        with stage_space(painter, rect):
            cx = 104.0
            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                cyan if is_dark else violet,
                t,
                seeds=(
                    (0.15, 0.25, 0.70, 0.14),
                    (0.85, 0.24, 0.68, 0.52),
                    (0.18, 0.78, 0.52, 0.80),
                    (0.82, 0.78, 0.56, 0.30),
                ),
                max_radius=12.0,
                alpha=0.14 if is_dark else 0.16,
            )

            # Soft contact shadow beneath steady chair base
            draw_floor_shadow(
                painter, cx, 100.5, 42.0, 5.0,
                "#080614" if is_dark else "#56438E",
                alpha=0.38 if is_dark else 0.18,
            )

            # Subtle vertical axis indicator dots anchoring the spine center
            painter.save()
            painter.setPen(ink_pen(violet, 1.1, style=Qt.PenStyle.DotLine, alpha=0.32 if is_dark else 0.28))
            painter.drawLine(QPointF(cx, 18.0), QPointF(cx, 94.0))
            painter.restore()

            def _draw_ribbon_with_head(
                cy: float,
                rx: float,
                ry: float,
                start_deg: float,
                span_deg: float,
                col: QColor,
                width: float,
                alpha: float,
                *,
                with_head: bool = False,
            ) -> None:
                if abs(span_deg) < 2.0 or alpha <= 0.01:
                    return
                _draw_faded_ellipse_arc(
                    painter, QPointF(cx, cy), rx, ry,
                    start_deg, span_deg, col, width=width, alpha=alpha, glow=True,
                )
                if with_head:
                    end_rad = math.radians(start_deg + span_deg)
                    tip = QPointF(cx + math.cos(end_rad) * rx, cy - math.sin(end_rad) * ry)
                    sgn = 1.0 if span_deg >= 0 else -1.0
                    ang = math.atan2(-math.cos(end_rad) * ry * sgn, -math.sin(end_rad) * rx * sgn)
                    wing = math.radians(32.0)
                    hsz = 6.2
                    hp = QPainterPath()
                    hp.moveTo(tip.x() - math.cos(ang - wing) * hsz, tip.y() - math.sin(ang - wing) * hsz)
                    hp.lineTo(tip)
                    hp.lineTo(tip.x() - math.cos(ang + wing) * hsz, tip.y() - math.sin(ang + wing) * hsz)
                    painter.save()
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(ink_pen(col, width, alpha=min(1.0, alpha * 1.15)))
                    painter.drawPath(hp)
                    painter.restore()

            # 1. Back halves of twin curved cyan-violet rotation ribbons (behind torso!)
            _draw_faded_ellipse_arc(
                painter, QPointF(cx, 61.5), 48.0, 11.5, 16.0, 148.0, cyan,
                width=2.1, alpha=0.28 if is_dark else 0.24,
            )
            _draw_faded_ellipse_arc(
                painter, QPointF(cx, 71.0), 53.0, 12.5, 16.0, 148.0, violet,
                width=2.0, alpha=0.26 if is_dark else 0.22,
            )

            # 2. Steady anchored chair seat base & forward-facing legs (zero rotation!)
            painter.save()
            painter.setBrush(QBrush(seat_side))
            painter.setPen(ink_pen(outline, 1.55))
            painter.drawRoundedRect(QRectF(cx - 33.0, 86.0, 66.0, 9.0), 4.5, 4.5)
            painter.setBrush(QBrush(seat_top))
            painter.drawEllipse(QPointF(cx, 86.5), 32.5, 8.2)
            # Clean tapered forward thighs + knee pads (distinct steady base)
            for side in (-1.0, 1.0):
                kx = cx + side * 16.5
                leg_p = QPainterPath()
                leg_p.moveTo(cx + side * 5.0, 80.5)
                leg_p.lineTo(cx + side * 22.0, 80.5)
                leg_p.quadTo(cx + side * 25.0, 89.2, cx + side * 20.0, 96.4)
                leg_p.lineTo(cx + side * 9.5, 96.4)
                leg_p.quadTo(cx + side * 4.5, 89.2, cx + side * 5.0, 80.5)
                leg_p.closeSubpath()
                painter.setBrush(QBrush(pants_fill))
                painter.setPen(ink_pen(outline, 1.55))
                painter.drawPath(leg_p)
                draw_status_dot(painter, QPointF(kx, 92.2), 1.9, cyan, alpha=0.80)
            painter.restore()

            l_knee = QPointF(cx - 16.5, 88.5)
            r_knee = QPointF(cx + 16.5, 88.5)

            # 3. Twisting upper torso with strong 3/4 yaw foreshortening!
            cos_y = math.cos(yaw)
            sin_y = math.sin(yaw)
            sh_w = 18.5 * cos_y + 4.5
            sh_y_l = 54.0 + sin_y * 2.0
            sh_y_r = 54.0 - sin_y * 2.0
            waist_w = 13.8

            l_sh = QPointF(cx - sh_w, sh_y_l)
            r_sh = QPointF(cx + sh_w, sh_y_r)
            # Turning viewer-LEFT (twist < 0): viewer's RIGHT arm crosses front to LEFT knee; LEFT arm swings back!
            back_is_left = twist < 0.0
            back_sh = l_sh if back_is_left else r_sh
            front_sh = r_sh if back_is_left else l_sh
            back_arm_dir = -1.0 if back_is_left else 1.0
            front_target_knee = l_knee if back_is_left else r_knee

            # Rear arm reaches gently backward behind chair waist
            back_el = QPointF(back_sh.x() + back_arm_dir * (10.5 + 5.0 * mag), 67.0)
            back_hd = QPointF(back_sh.x() + back_arm_dir * (17.5 + 7.5 * mag), 75.5)
            _draw_seamless_arm_path(
                painter, back_sh, back_el, back_hd, 6.8,
                darken(shirt_shade, 0.14), outline, 1.45,
            )
            painter.save()
            painter.setBrush(QBrush(darken(skin_fill, 0.08)))
            painter.setPen(ink_pen(outline, 1.35))
            painter.drawEllipse(back_hd, 3.6, 3.4)
            painter.restore()

            # Front arm sweeps gracefully across waist toward opposite steady knee (curved soft elbow!)
            el_bulge = 8.5 * (0.4 + 0.6 * mag) * (1.0 if back_is_left else -1.0)
            front_el = QPointF((front_sh.x() + front_target_knee.x()) * 0.5 + el_bulge, 70.0)
            front_hd = QPointF(front_target_knee.x(), front_target_knee.y() - 1.5)

            # Rounded twisting torso (drawn cleanly behind front crossing arm!)
            painter.save()
            torso = QPainterPath()
            torso.moveTo(l_sh.x(), l_sh.y() - 0.5)
            torso.quadTo(cx, 45.8, r_sh.x(), r_sh.y() - 0.5)
            torso.cubicTo(
                r_sh.x() + 1.2, 62.5,
                cx + waist_w + 1.0, 74.5,
                cx + waist_w, 81.5,
            )
            torso.quadTo(cx, 85.0, cx - waist_w, 81.5)
            torso.cubicTo(
                cx - waist_w - 1.0, 74.5,
                l_sh.x() - 1.2, 62.5,
                l_sh.x(), l_sh.y() - 0.5,
            )
            torso.closeSubpath()

            t_grad = QLinearGradient(
                cx - 24.0 if twist <= 0 else cx + 24.0, 50.0,
                cx + 24.0 if twist <= 0 else cx - 24.0, 78.0,
            )
            t_grad.setColorAt(0.0, shirt_shade)
            t_grad.setColorAt(0.55, shirt_base)
            t_grad.setColorAt(1.0, lighten(shirt_base, 0.14))
            painter.setBrush(QBrush(t_grad))
            painter.setPen(ink_pen(outline, 1.7))
            painter.drawPath(torso)

            # Shifting sternum line / vertical button dots making left vs right unmistakable!
            axis_shift = twist * 8.6
            mid_curve = QPainterPath()
            mid_curve.moveTo(cx + axis_shift, 49.0)
            mid_curve.quadTo(cx + axis_shift * 0.55, 65.5, cx + axis_shift * 0.12, 81.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen("#FFFFFF", 1.8, alpha=0.38))
            painter.drawPath(mid_curve)
            for idx in range(4):
                u = (idx + 0.5) / 4.0
                dy = 51.0 + u * 27.0
                dx = cx + axis_shift * (1.0 - u * 0.85)
                draw_status_dot(
                    painter, QPointF(dx, dy), 1.7, "#DDF7FF" if is_dark else "#FFFFFF", alpha=0.88,
                )

            # Soft rounded collar scoop attached cleanly to neck
            painter.setBrush(QBrush(skin_fill))
            painter.setPen(ink_pen(outline, 1.3))
            collar = QPainterPath()
            collar.moveTo(cx + twist * 1.5 - 5.8, 47.6)
            collar.quadTo(cx + twist * 2.5, 52.8, cx + twist * 1.5 + 5.8, 47.6)
            painter.drawPath(collar)

            # Front arm clearly crossing IN FRONT of torso to touch opposite steady knee!
            f_path = QPainterPath()
            f_path.moveTo(front_sh)
            f_path.lineTo(front_el)
            f_path.lineTo(front_hd)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(outline, 7.0 + 2.6, alpha=0.86))
            painter.drawPath(f_path)
            painter.setPen(ink_pen(lighten(shirt_base, 0.15), 7.0))
            painter.drawPath(f_path)
            painter.setBrush(QBrush(skin_fill))
            painter.setPen(ink_pen(outline, 1.4))
            painter.drawEllipse(front_hd, 3.9, 3.5)
            painter.restore()

            # Neck & clearly turning head
            draw_capsule_limb(
                painter,
                QPointF(cx + twist * 0.8, 47.6),
                QPointF(cx + twist * 2.2, 40.6),
                7.6, skin_fill, outline, outline_w=1.45,
            )
            blink = 1.0 if (0.45 < cycle_phase(t, 5.2) < 0.50) else 0.0
            draw_cute_head(
                painter,
                QPointF(cx + twist * 2.6, 31.0),
                12.0,
                skin_fill,
                outline,
                tilt_deg=twist * 5.0,
                eye_offset=(twist * 4.2, 0.0),
                blink=blink,
                blush_color="#C98BFF",
                hair_color="#493178" if not is_dark else "#2B1E4C",
                outline_w=1.6,
            )

            # 4. Front halves of twin luminous cyan-violet rotation ribbons + crisp arrowheads!
            head_col = QColor("#8BEAFF") if is_dark else cyan
            if twist <= 0.02:
                _draw_ribbon_with_head(
                    61.5, 48.0, 11.5, 336.0, -118.0, head_col, 2.7, 0.58 + 0.40 * mag, with_head=True,
                )
                _draw_ribbon_with_head(
                    71.0, 53.0, 12.5, 332.0, -102.0, violet, 2.2, 0.42 + 0.44 * mag,
                )
                spark_ang = math.radians(336.0 - 118.0 * clamp01(0.28 + 0.72 * mag))
            else:
                _draw_ribbon_with_head(
                    61.5, 48.0, 11.5, 204.0, 118.0, head_col, 2.7, 0.58 + 0.40 * mag, with_head=True,
                )
                _draw_ribbon_with_head(
                    71.0, 53.0, 12.5, 208.0, 102.0, violet, 2.2, 0.42 + 0.44 * mag,
                )
                spark_ang = math.radians(204.0 + 118.0 * clamp01(0.28 + 0.72 * mag))

            # Orbiting glowing spark bead along front ribbon track
            orb_pt = QPointF(cx + math.cos(spark_ang) * 48.0, 61.5 - math.sin(spark_ang) * 11.5)
            draw_status_dot(painter, orb_pt, 2.8, "#FFFFFF", ring_color=cyan, alpha=0.94)

            # Motion sparkles around shoulders & arc tips
            for sx, sy, ph, sz, col in (
                (44.0, 48.0, 0.12, 4.4, cyan),
                (164.0, 48.0, 0.62, 4.4, cyan),
                (52.0, 80.0, 0.36, 3.3, violet),
                (156.0, 80.0, 0.86, 3.3, violet),
            ):
                sp_u = cycle_phase(t, 2.3, ph)
                sp_a = (0.18 + 0.74 * mag) * math.sin(math.pi * sp_u)
                draw_sparkle(
                    painter,
                    QPointF(sx, sy),
                    sz,
                    "#C6F2FF" if (is_dark and col == cyan) else col,
                    rotation_deg=t * 36.0 + ph * 90.0,
                    alpha=sp_a,
                )


# ---------------------------------------------------------------------------
# 4. Seated Cat-Cow (猫牛波浪背) — Sage-Emerald & Misty Celadon
# ---------------------------------------------------------------------------


class SeatedCatCowCardRenderer(BaseExerciseCardRenderer):
    """Side-profile curved spine ribbon flowing smoothly between cat (∩) and cow (∪)."""

    spec = ExerciseCardSpec(
        exercise_id="seated_cat_cow",
        category="腰背舒展",
        accent_hex="#2F9E78",
        accent2_hex="#7ED4AD",
        bg_light_hex="#ECF8F3",
        bg_dark_hex="#13231E",
        ink_light_hex="#21493C",
        ink_dark_hex="#D9F5E8",
        title_short="猫牛波浪背",
        duration_sec=48,
        stealth=False,
    )

    @staticmethod
    def _cow_cat_wave(t: float) -> float:
        """Smooth inhale cow (+1, open chest) ↔ exhale cat (-1, arched back) wave."""
        return math.sin(2.0 * math.pi * cycle_phase(t, 4.8))

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        is_dark = state.is_dark
        t = state.t
        wave = self._cow_cat_wave(t)  # +1 = Cow (∪ open lift), -1 = Cat (∩ arched)
        cow_u = (wave + 1.0) * 0.5
        cat_u = 1.0 - cow_u

        emerald = self.spec.accent()
        celadon = self.spec.accent2()
        warm_mint = QColor("#C6F6B2") if is_dark else QColor("#4EB680")
        outline = qc("#142B24") if is_dark else qc(self.spec.ink_light_hex)
        skin_fill = qc("#DFEEE7") if is_dark else qc("#F0FAF4")
        top_fill = qc("#44AE88") if is_dark else qc("#53B891")
        top_dark = qc("#277559") if is_dark else qc("#35906E")
        pants_fill = qc("#356154") if is_dark else qc("#427262")
        stool_top = qc("#5F8E7B") if is_dark else qc("#B8DFCE")
        stool_leg = qc("#395E4F") if is_dark else qc("#72A590")

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            top_color="#182C26" if is_dark else "#F4FCF8",
            bot_color="#101D19" if is_dark else "#DCF2E8",
            glow_center=(0.45, 0.54),
            glow_radius=0.68,
            glow_alpha=0.28 if is_dark else 0.24,
            show_horizon=True,
            horizon_y=0.86,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                celadon,
                t,
                seeds=(
                    (0.16, 0.28, 0.72, 0.16),
                    (0.84, 0.24, 0.68, 0.48),
                    (0.24, 0.78, 0.52, 0.74),
                    (0.80, 0.72, 0.58, 0.08),
                ),
                max_radius=12.0,
                alpha=0.14 if is_dark else 0.17,
            )

            # Contact shadow (horizon y=100)
            draw_floor_shadow(
                painter, 102.0, 100.0, 48.0, 4.4,
                "#06120E" if is_dark else "#2B6B54",
                alpha=0.36 if is_dark else 0.17,
            )

            # Minimalist side-profile stool
            draw_capsule_limb(
                painter, QPointF(68.0, 86.0), QPointF(65.0, 99.0),
                3.4, stool_leg, outline, outline_w=1.25,
            )
            draw_capsule_limb(
                painter, QPointF(88.0, 86.0), QPointF(91.0, 99.0),
                3.4, stool_leg, outline, outline_w=1.25,
            )
            painter.save()
            painter.setBrush(QBrush(stool_top))
            painter.setPen(ink_pen(outline, 1.55))
            painter.drawRoundedRect(QRectF(60.0, 79.0, 38.0, 8.2), 4.1, 4.1)
            painter.restore()

            # Anchored thighs & shins (seamless capsule path!)
            hip = QPointF(82.0, 75.5)
            knee = QPointF(126.5, 76.2)
            ankle = QPointF(128.5, 95.8)
            _draw_seamless_arm_path(painter, hip, knee, ankle, 12.6, pants_fill, outline, 1.6)
            shoe = QPainterPath()
            shoe.moveTo(122.0, 99.0)
            shoe.lineTo(142.5, 99.0)
            shoe.cubicTo(144.2, 95.0, 139.0, 92.4, 132.0, 92.8)
            shoe.lineTo(124.0, 93.0)
            shoe.quadTo(121.0, 95.6, 122.0, 99.0)
            shoe.closeSubpath()
            painter.save()
            painter.setBrush(QBrush(qc("#D7EEE4") if is_dark else qc("#F0FAF4")))
            painter.setPen(ink_pen(outline, 1.45))
            painter.drawPath(shoe)
            painter.setPen(ink_pen(emerald, 1.6))
            painter.drawLine(QPointF(123.0, 97.6), QPointF(141.0, 97.6))
            painter.restore()

            # Smooth spine curve control points (graceful cat ∩ vs lifted cow ∪)
            def _spine_pts(u_cow: float) -> tuple[QPointF, QPointF, QPointF, QPointF]:
                u_cat = 1.0 - u_cow
                p0 = QPointF(71.5 + 1.5 * u_cat, 73.5)
                p1 = QPointF(70.0 - 15.0 * u_cat + 9.5 * u_cow, 61.0 - 3.0 * u_cat + 1.5 * u_cow)
                p2 = QPointF(73.5 - 12.5 * u_cat + 10.5 * u_cow, 49.0 - 1.5 * u_cat + 2.0 * u_cow)
                p3 = QPointF(83.5 + 2.0 * u_cat + 6.5 * u_cow, 43.8 + 2.8 * u_cat - 2.0 * u_cow)
                return p0, p1, p2, p3

            # Subtle dashed ghost arcs illustrating full wave range
            for ghost_u in (0.0, 1.0):
                gp0, gp1, gp2, gp3 = _spine_pts(ghost_u)
                gpath = QPainterPath()
                gpath.moveTo(gp0.x() - 8.5, gp0.y() - 0.5)
                gpath.cubicTo(
                    gp1.x() - 8.5, gp1.y(),
                    gp2.x() - 8.5, gp2.y(),
                    gp3.x() - 8.5, gp3.y() - 1.5,
                )
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(celadon if is_dark else emerald, 1.25, style=Qt.PenStyle.DashLine, alpha=0.22))
                painter.drawPath(gpath)
                painter.restore()

            p0, p1, p2, p3 = _spine_pts(cow_u)
            front_p0 = QPointF(92.0 + 1.5 * cow_u, 73.8)
            front_p1 = QPointF(93.5 - 5.0 * cat_u + 10.0 * cow_u, 61.5)
            front_p2 = QPointF(98.5 - 4.5 * cat_u + 12.5 * cow_u, 50.0)
            front_p3 = QPointF(100.5 - 1.0 * cat_u + 7.5 * cow_u, 43.2 + 2.5 * cat_u - 1.5 * cow_u)

            # Soft rounded sweater torso draping smoothly over hip
            torso = QPainterPath()
            torso.moveTo(p0)
            torso.cubicTo(p1, p2, p3)
            torso.lineTo(front_p3)
            torso.cubicTo(front_p2, front_p1, front_p0)
            torso.quadTo((p0.x() + front_p0.x()) * 0.5, 76.8, p0.x(), p0.y())
            torso.closeSubpath()

            t_grad = QLinearGradient(p1.x(), p3.y(), front_p1.x(), front_p0.y())
            t_grad.setColorAt(0.0, top_dark)
            t_grad.setColorAt(0.65, top_fill)
            t_grad.setColorAt(1.0, lighten(top_fill, 0.14 * cow_u))
            painter.save()
            painter.setBrush(QBrush(t_grad))
            painter.setPen(ink_pen(outline, 1.65))
            painter.drawPath(torso)
            # Soft chest glow highlight during open cow inhale
            if cow_u > 0.25:
                chest_hl = QPainterPath()
                chest_hl.moveTo(front_p3.x() - 2.0, front_p3.y() + 4.0)
                chest_hl.quadTo(front_p2.x() - 2.0, front_p2.y(), front_p1.x() - 3.0, front_p1.y() - 1.0)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen("#E8FFF4", 2.0, alpha=0.45 * cow_u))
                painter.drawPath(chest_hl)
            painter.restore()

            # Expressive glowing spine ribbon gliding behind back curve
            ribbon_off = -8.5 - 1.2 * cat_u
            rp0 = QPointF(p0.x() + ribbon_off, p0.y() - 0.5)
            rp1 = QPointF(p1.x() + ribbon_off, p1.y())
            rp2 = QPointF(p2.x() + ribbon_off, p2.y())
            rp3 = QPointF(p3.x() + ribbon_off, p3.y() - 1.5)

            spine_path = QPainterPath()
            spine_path.moveTo(rp0)
            spine_path.cubicTo(rp1, rp2, rp3)
            ribbon_col = mix_color(emerald, warm_mint, cow_u)
            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(ribbon_col, 7.6, alpha=0.22 if is_dark else 0.18))
            painter.drawPath(spine_path)
            painter.setPen(ink_pen(celadon if is_dark else ribbon_col, 3.0, alpha=0.90))
            painter.drawPath(spine_path)
            painter.restore()

            # 7 glowing pearl vertebra beads rippling from tailbone to neck!
            bead_wave = cycle_phase(t, 2.3)
            for idx in range(7):
                u = idx / 6.0
                bpt = _bezier_pt(rp0, rp1, rp2, rp3, u)
                pulse = math.exp(-((u - bead_wave) ** 2) / 0.048)
                if pulse > 0.15:
                    hr = 5.5 + 3.0 * pulse
                    hrg = QRadialGradient(bpt, hr)
                    hrg.setColorAt(0.0, qc(celadon if is_dark else ribbon_col, 0.55 * pulse))
                    hrg.setColorAt(1.0, qc(ribbon_col, 0.0))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(hrg))
                    painter.drawEllipse(bpt, hr, hr)
                b_col = mix_color(celadon, "#FFFFFF" if is_dark else "#E8FFF5", 0.35 + 0.55 * pulse)
                draw_status_dot(
                    painter, bpt, 2.15 + 1.05 * pulse, b_col, alpha=0.84 + 0.16 * pulse,
                )

            # Seamless arm connecting shoulder smoothly to hand anchored on knee
            sh = QPointF(
                (p3.x() + front_p3.x()) * 0.5 + 1.0,
                (p3.y() + front_p3.y()) * 0.5 + 4.8,
            )
            hd = QPointF(122.0, 70.0)
            el = QPointF(
                (sh.x() + hd.x()) * 0.5 - 2.5 + 3.5 * cow_u,
                (sh.y() + hd.y()) * 0.5 + 5.0 - 2.5 * cow_u,
            )
            arm_fill = lighten(top_fill, 0.12) if not is_dark else lighten(top_fill, 0.06)
            _draw_seamless_arm_path(painter, sh, el, hd, 7.0, arm_fill, outline, 1.45)
            painter.save()
            painter.setBrush(QBrush(skin_fill))
            painter.setPen(ink_pen(outline, 1.4))
            painter.drawEllipse(hd, 3.9, 3.4)
            painter.restore()

            # Anatomically cozy neck & side-profile head aligned cleanly with upper spine
            neck_base = QPointF((p3.x() + front_p3.x()) * 0.5 + 0.5, (p3.y() + front_p3.y()) * 0.5 + 1.0)
            head_tilt = 17.0 * cat_u - 11.0 * cow_u
            head_pos = QPointF(
                neck_base.x() + 2.6 + 2.2 * cow_u + 1.2 * cat_u,
                neck_base.y() - 12.6 + 2.6 * cat_u - 1.2 * cow_u,
            )
            draw_capsule_limb(
                painter,
                neck_base,
                QPointF(head_pos.x() - 1.2, head_pos.y() + 8.5),
                7.2, skin_fill, outline, outline_w=1.45,
            )
            blink = smoothstep((cat_u - 0.62) / 0.30) * 0.90
            draw_cute_head(
                painter,
                head_pos,
                11.6,
                skin_fill,
                outline,
                tilt_deg=head_tilt,
                profile=True,
                facing=1,
                blink=blink,
                blush_color="#89D6B0",
                hair_color="#235746" if not is_dark else "#183D32",
                outline_w=1.6,
            )

            # Clean non-overlapping curved breathing cues!
            if cat_u >= 0.48:
                draw_curved_arrow(
                    painter,
                    QPointF(54.0, 51.0),
                    QPointF(42.0, 54.0),
                    QPointF(34.0, 62.0),
                    celadon if is_dark else emerald,
                    width=2.1,
                    head_size=5.6,
                    alpha=0.28 + 0.65 * (cat_u - 0.45) / 0.55,
                    glow=True,
                )
            else:
                draw_curved_arrow(
                    painter,
                    QPointF(118.0, 52.0),
                    QPointF(128.0, 46.0),
                    QPointF(138.0, 39.0),
                    warm_mint if is_dark else emerald,
                    width=2.1,
                    head_size=5.6,
                    alpha=0.28 + 0.65 * (cow_u - 0.45) / 0.55,
                    glow=True,
                )

            # Rhythmic airy exhale wisps drifting off face
            wisp_origin = QPointF(head_pos.x() + 13.0, head_pos.y() + 4.0)
            draw_breath_mist(
                painter,
                wisp_origin,
                direction=0.28 * cat_u - 0.22 * cow_u,
                color=celadon if is_dark else emerald,
                t=t,
                count=3,
                length=27.0,
                spread=11.0,
                alpha=0.32 + 0.42 * cat_u,
            )

            # Delicate botanical sparkles around the spine wave
            for sx, sy, ph, sz in (
                (44.0, 34.0, 0.10, 4.1),
                (156.0, 36.0, 0.45, 3.9),
                (42.0, 76.0, 0.78, 3.3),
            ):
                sp_u = cycle_phase(t, 2.5, ph)
                draw_sparkle(
                    painter,
                    QPointF(sx, sy),
                    sz,
                    "#C6FFE3" if is_dark else celadon,
                    rotation_deg=t * 25.0 + ph * 90.0,
                    alpha=0.28 + 0.58 * math.sin(math.pi * sp_u),
                )


# ---------------------------------------------------------------------------
# Public module export
# ---------------------------------------------------------------------------

RENDERERS: dict[str, type[BaseExerciseCardRenderer]] = {
    "glute_squeeze": GluteSqueezeCardRenderer,
    "chest_open": ChestOpenCardRenderer,
    "seated_twist": SeatedTwistCardRenderer,
    "seated_cat_cow": SeatedCatCowCardRenderer,
}

__all__ = [
    "GluteSqueezeCardRenderer",
    "ChestOpenCardRenderer",
    "SeatedTwistCardRenderer",
    "SeatedCatCowCardRenderer",
    "RENDERERS",
]
