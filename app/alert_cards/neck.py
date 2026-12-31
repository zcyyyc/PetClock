"""Bespoke animated reminder card illustrations for the 4 肩颈放松 (`neck`) exercises.

Cards:
    - `neck_tilt`      (颈部侧倾) — Periwinkle-lavender front tilt with crescent stretch ribbons
    - `chin_tuck`      (收下巴)   — Rose-quartz/jade side-profile horizontal rail & spine dots
    - `shoulder_roll`  (双肩绕环) — Orchid-peony dual backward vortex rings & arrow sparks
    - `shoulder_shrug` (耸肩泄压) — Blush-coral lift/drop with tension squiggles & release clouds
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
    draw_breath_mist,
    draw_cute_head,
    draw_floor_shadow,
    draw_motion_arrow,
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

# ---------------------------------------------------------------------------
# Local micro-helpers (cohesive studio character & VFX polish)
# ---------------------------------------------------------------------------


def _skin_fill(is_dark: bool, warm_tint: str = "#FFE9DF") -> QColor:
    """Flattering soft skin tone with cozy harmony in both Light and Dark modes."""
    return mix_color(warm_tint, "#382E42", 0.12) if is_dark else qc(warm_tint)


def _garment_ink(spec: ExerciseCardSpec, is_dark: bool) -> QColor:
    """Crisp colored ink for clothing silhouettes (soft luminous tint in Dark mode)."""
    if is_dark:
        return mix_color(spec.accent_hex, "#FFF8FB", 0.42)
    return spec.ink(False)


def _garment_gradient(
    top: QPointF,
    bot: QPointF,
    c_light: QColor | str,
    c_dark: QColor | str,
) -> QLinearGradient:
    grad = QLinearGradient(top, bot)
    grad.setColorAt(0.0, qc(c_light))
    grad.setColorAt(1.0, qc(c_dark))
    return grad


def _draw_collar_arc(
    painter: QPainter,
    center: QPointF,
    rx: float,
    ry: float,
    ink: QColor | str,
    highlight: QColor | str | None = None,
    width: float = 1.5,
) -> None:
    """Draw a delicate neckline collar curve & optional specular rib."""
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if highlight is not None:
        painter.setPen(ink_pen(highlight, width + 1.1, alpha=0.30))
        painter.drawArc(
            QRectF(center.x() - rx, center.y() - ry + 1.2, rx * 2.0, ry * 2.0),
            205 * 16,
            130 * 16,
        )
    painter.setPen(ink_pen(ink, width, alpha=0.72))
    painter.drawArc(
        QRectF(center.x() - rx, center.y() - ry, rx * 2.0, ry * 2.0),
        205 * 16,
        130 * 16,
    )
    painter.restore()


def _draw_soft_hair_cap(
    painter: QPainter,
    center: QPointF,
    radius: float,
    hair_color: QColor | str,
    outline_color: QColor | str,
    *,
    tilt_deg: float = 0.0,
    profile: bool = False,
    highlight_color: QColor | str | None = None,
    outline_w: float = 1.7,
) -> None:
    """Draw a charming soft swept hair cap & tiny playful ahoge tuft over `draw_cute_head`."""
    r = float(radius)
    painter.save()
    painter.translate(center)
    if tilt_deg:
        painter.rotate(tilt_deg)

    cap = QPainterPath()
    if profile:
        # Side-profile cozy bob crown + soft forehead swoop leaving ear/eye/face wide open
        cap.moveTo(-r * 0.96, r * 0.08)
        cap.cubicTo(-r * 1.12, -r * 0.56, -r * 0.72, -r * 1.08, -r * 0.04, -r * 1.04)
        cap.cubicTo(r * 0.58, -r * 1.02, r * 0.96, -r * 0.62, r * 0.96, -r * 0.24)
        # Soft tapered side-swept bangs ending cleanly above eye
        cap.quadTo(r * 0.60, -r * 0.44, r * 0.26, -r * 0.30)
        cap.quadTo(-r * 0.16, -r * 0.46, -r * 0.40, -r * 0.06)
        # Back nape hug curving gently behind ear
        cap.cubicTo(-r * 0.46, r * 0.36, -r * 0.68, r * 0.62, -r * 0.96, r * 0.48)
        cap.quadTo(-r * 1.04, r * 0.28, -r * 0.96, r * 0.08)
        cap.closeSubpath()
    else:
        # Front-view cozy rounded bangs with gentle center part & side wisps
        cap.moveTo(-r * 1.03, -r * 0.08)
        cap.cubicTo(-r * 1.08, -r * 0.66, -r * 0.62, -r * 1.06, 0.0, -r * 1.03)
        cap.cubicTo(r * 0.62, -r * 1.06, r * 1.08, -r * 0.66, r * 1.03, -r * 0.08)
        cap.quadTo(r * 0.80, -r * 0.26, r * 0.52, -r * 0.34)
        cap.quadTo(r * 0.24, -r * 0.48, 0.06, -r * 0.28)
        cap.quadTo(-r * 0.18, -r * 0.50, -r * 0.52, -r * 0.34)
        cap.quadTo(-r * 0.80, -r * 0.26, -r * 1.03, -r * 0.08)
        cap.closeSubpath()

    # Cute tiny floating ahoge tuft at crown
    tuft = QPainterPath()
    if profile:
        tuft.moveTo(-r * 0.24, -r * 0.98)
        tuft.quadTo(-r * 0.08, -r * 1.32, r * 0.28, -r * 1.18)
        tuft.quadTo(r * 0.06, -r * 1.02, r * 0.16, -r * 0.96)
    else:
        tuft.moveTo(-r * 0.14, -r * 0.98)
        tuft.quadTo(r * 0.02, -r * 1.32, r * 0.32, -r * 1.16)
        tuft.quadTo(r * 0.12, -r * 1.02, r * 0.20, -r * 0.94)
    tuft.closeSubpath()

    painter.setBrush(QBrush(qc(hair_color)))
    painter.setPen(ink_pen(outline_color, outline_w))
    painter.drawPath(cap)
    painter.drawPath(tuft)

    # Subtle glossy crown highlight crescent
    hl = qc(highlight_color) if highlight_color is not None else lighten(hair_color, 0.38)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(hl, max(1.6, r * 0.11), alpha=0.45))
    if profile:
        painter.drawArc(
            QRectF(-r * 0.68, -r * 0.84, r * 1.02, r * 0.72),
            65 * 16,
            95 * 16,
        )
    else:
        painter.drawArc(
            QRectF(-r * 0.66, -r * 0.86, r * 1.32, r * 0.66),
            108 * 16,
            52 * 16,
        )
    painter.restore()


def _ellipse_path(center: QPointF, rx: float, ry: float) -> QPainterPath:
    p = QPainterPath()
    p.addEllipse(center, rx, ry)
    return p


def _draw_puff_cloud(
    painter: QPainter,
    center: QPointF,
    scale: float,
    fill: QColor | str,
    rim: QColor | str,
    alpha: float = 0.9,
) -> None:
    """Draw a soft fluffy miniature release cloud puff."""
    if scale <= 0.08 or alpha <= 0.01:
        return
    painter.save()
    painter.translate(center)
    painter.scale(scale, scale)

    cloud = QPainterPath()
    cloud.addEllipse(QPointF(0.0, 0.0), 8.2, 5.2)
    cloud = cloud.united(_ellipse_path(QPointF(-6.0, 1.3), 5.0, 3.8))
    cloud = cloud.united(_ellipse_path(QPointF(6.2, 1.2), 4.8, 3.7))
    cloud = cloud.united(_ellipse_path(QPointF(-2.6, -2.5), 4.6, 3.8))
    cloud = cloud.united(_ellipse_path(QPointF(2.7, -2.1), 4.2, 3.6))

    painter.setPen(ink_pen(rim, 1.2, alpha=alpha * 0.58))
    painter.setBrush(QBrush(qc(fill, alpha)))
    painter.drawPath(cloud)

    # Top pillow specular glint
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(qc("#FFFFFF", alpha * 0.55)))
    painter.drawEllipse(QPointF(-2.1, -2.6), 2.8, 1.4)
    painter.restore()


def _draw_tension_squiggle(
    painter: QPainter,
    origin: QPointF,
    angle_deg: float,
    length: float,
    color: QColor | str,
    t: float,
    *,
    phase: float = 0.0,
    amp: float = 2.4,
    alpha: float = 0.9,
    width: float = 1.9,
) -> None:
    """Draw a crisp cute wavy tension mark radiating from `origin`."""
    if alpha <= 0.02 or length <= 1.0:
        return
    painter.save()
    painter.translate(origin)
    painter.rotate(angle_deg)
    path = QPainterPath()
    steps = 12
    for i in range(steps + 1):
        u = i / steps
        x = u * length
        wiggle = math.sin(u * math.pi * 3.0 + t * 14.0 + phase * 6.28) * amp * math.sin(math.pi * u)
        if i == 0:
            path.moveTo(x, wiggle)
        else:
            path.lineTo(x, wiggle)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(color, width * 2.1, alpha=alpha * 0.22))
    painter.drawPath(path)
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.drawPath(path)
    painter.restore()


def _draw_chevron_left(
    painter: QPainter,
    tip: QPointF,
    size: float,
    color: QColor | str,
    width: float = 2.0,
    alpha: float = 1.0,
) -> None:
    """Crisp left-pointing chevron (`<`) centered vertically at `tip`."""
    if alpha <= 0.01:
        return
    painter.save()
    p = QPainterPath()
    p.moveTo(tip.x() + size * 0.70, tip.y() - size * 0.60)
    p.lineTo(tip.x(), tip.y())
    p.lineTo(tip.x() + size * 0.70, tip.y() + size * 0.60)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(ink_pen(color, width * 2.2, alpha=alpha * 0.20))
    painter.drawPath(p)
    painter.setPen(ink_pen(color, width, alpha=alpha))
    painter.drawPath(p)
    painter.restore()


# ---------------------------------------------------------------------------
# 1. chin_tuck (收下巴) — Hero card: side-profile glide rail & spine alignment
# ---------------------------------------------------------------------------


class ChinTuckCardRenderer(BaseExerciseCardRenderer):
    """Side-profile head gliding smoothly back along a horizontal rail into jade alignment."""

    spec = ExerciseCardSpec(
        exercise_id="chin_tuck",
        category="肩颈放松",
        accent_hex="#E06488",   # serene rose-quartz berry
        accent2_hex="#F4A28C",  # warm blush-peach
        bg_light_hex="#FDF2F5",
        bg_dark_hex="#221923",
        ink_light_hex="#5A3044",
        ink_dark_hex="#F5E6EC",
        title_short="收下巴",
        duration_sec=42,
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

        # Cycle: forward -> smooth slide back -> aligned hold -> gentle release (loop 5.6s)
        u = cycle_phase(t, 5.6)
        if u < 0.26:
            align = ease_in_out(u / 0.26)
            moving_back = True
        elif u < 0.62:
            align = 1.0
            moving_back = False
        elif u < 0.88:
            align = 1.0 - ease_in_out((u - 0.62) / 0.26)
            moving_back = False
        else:
            align = 0.0
            moving_back = False

        jade = qc("#4FD1B3" if is_dark else "#22AC8C")
        peach = qc("#F7A57E" if is_dark else "#EE8C62")
        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        # Keep dark ink on pale skin so eyes, smile & ear always read crisply!
        face_ink = qc("#492636")
        garment_ink = _garment_ink(self.spec, is_dark)
        skin = _skin_fill(is_dark, "#FFE9DF")
        hair_col = qc("#633A4E" if not is_dark else "#553447")
        hair_outline = qc("#3F2130")
        garment_top = (
            mix_color(accent, "#FFFFFF", 0.30)
            if not is_dark
            else mix_color(accent, "#2E1F32", 0.28)
        )
        garment_bot = (
            mix_color(accent2, accent, 0.45)
            if not is_dark
            else mix_color(accent, "#1F1524", 0.48)
        )
        active_col = mix_color(peach, jade, align)

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.43, 0.45),
            glow_radius=0.66,
            glow_alpha=0.22 if not is_dark else 0.26,
        )

        with stage_space(painter, rect):
            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                mix_color(accent2, jade, align * 0.68),
                t,
                seeds=(
                    (0.16, 0.58, 0.68, 0.12),
                    (0.84, 0.28, 0.56, 0.40),
                    (0.76, 0.80, 0.72, 0.75),
                    (0.32, 0.22, 0.42, 0.55),
                ),
                max_radius=12.0,
                alpha=0.17 if is_dark else 0.15,
            )

            # Pronounced yet natural horizontal glide distance (21px) for instant readability
            tx = 74.0
            head_x_fwd = 93.0
            head_x_back = 72.0
            head_x = head_x_fwd + (head_x_back - head_x_fwd) * align
            head_y = 45.0 - align * 2.0 + osc(t, 4.2) * 0.7
            head_r = 17.0
            plumb_x = 71.0

            # Luminous jade alignment halo blooming behind the tucked head
            if align > 0.08:
                rg = QRadialGradient(QPointF(plumb_x + 2.0, 44.0), 34.0 + 7.0 * align)
                rg.setColorAt(0.0, qc(jade, (0.30 if is_dark else 0.22) * align))
                rg.setColorAt(0.65, qc(jade, (0.09 if is_dark else 0.07) * align))
                rg.setColorAt(1.0, qc(jade, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(rg))
                painter.drawEllipse(QPointF(plumb_x + 2.0, 44.0), 41.0, 41.0)

            draw_floor_shadow(
                painter,
                tx + 1.0,
                104.5,
                34.0,
                5.5,
                darken(accent, 0.55) if not is_dark else "#08050A",
                alpha=0.18 if is_dark else 0.13,
            )

            # 1. Subtle ideal vertical plumb target line (behind head & spine)
            guide_col = mix_color(accent, jade, align)
            painter.save()
            painter.setPen(ink_pen(guide_col, 1.35, style=Qt.PenStyle.DashLine, alpha=0.34 + 0.36 * align))
            painter.drawLine(QPointF(plumb_x, 19.0), QPointF(plumb_x, 99.0))
            painter.restore()
            if align > 0.52:
                sp_a = smoothstep((align - 0.52) / 0.48)
                draw_sparkle(
                    painter,
                    QPointF(plumb_x, 16.5),
                    3.8 + 1.6 * sp_a + 0.5 * math.sin(t * 7.0),
                    jade,
                    alpha=0.88 * sp_a,
                )

            # 2. Ghost outline of forward starting head (instant before -> after cue!)
            if align > 0.06:
                ghost_a = (0.28 if is_dark else 0.24) * smoothstep(align)
                painter.save()
                painter.setBrush(QBrush(qc(peach, ghost_a * 0.20)))
                painter.setPen(ink_pen(peach, 1.25, style=Qt.PenStyle.DashLine, alpha=ghost_a))
                ghost_head = QPainterPath()
                gx, gy, gr = head_x_fwd, 45.0, head_r
                ghost_head.moveTo(gx - gr * 0.15, gy - gr * 0.98)
                ghost_head.cubicTo(gx + gr * 0.62, gy - gr * 0.98, gx + gr * 0.96, gy - gr * 0.44, gx + gr * 0.92, gy - gr * 0.08)
                ghost_head.quadTo(gx + gr * 1.16, gy + gr * 0.06, gx + gr * 0.90, gy + gr * 0.22)
                ghost_head.cubicTo(gx + gr * 0.88, gy + gr * 0.64, gx + gr * 0.52, gy + gr * 0.92, gx + gr * 0.08, gy + gr * 0.88)
                ghost_head.cubicTo(gx - gr * 0.62, gy + gr * 0.88, gx - gr * 1.00, gy + gr * 0.36, gx - gr * 0.94, gy - gr * 0.24)
                ghost_head.cubicTo(gx - gr * 0.88, gy - gr * 0.78, gx - gr * 0.54, gy - gr * 0.98, gx - gr * 0.15, gy - gr * 0.98)
                ghost_head.closeSubpath()
                painter.drawPath(ghost_head)
                painter.restore()

            # 3. Slanted -> upright flexible neck tube
            neck_top_x = head_x - 3.5
            neck_top_y = head_y + 11.2
            neck_bot_x = tx - 2.0
            neck_bot_y = 77.5
            neck = QPainterPath()
            neck.moveTo(neck_top_x - 6.6, neck_top_y)
            neck.cubicTo(
                neck_top_x - 7.5,
                (neck_top_y + neck_bot_y) * 0.5,
                neck_bot_x - 8.5,
                neck_bot_y - 2.0,
                neck_bot_x - 9.0,
                neck_bot_y + 2.5,
            )
            neck.lineTo(neck_bot_x + 8.0, neck_bot_y + 2.5)
            neck.cubicTo(
                neck_bot_x + 6.8,
                neck_bot_y - 2.0,
                neck_top_x + 6.4,
                (neck_top_y + neck_bot_y) * 0.5,
                neck_top_x + 6.0,
                neck_top_y,
            )
            neck.closeSubpath()

            painter.save()
            painter.setBrush(QBrush(skin))
            painter.setPen(ink_pen(face_ink, 1.85))
            painter.drawPath(neck)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(mix_color(face_ink, skin, 0.72, 0.30)))
            painter.drawEllipse(QPointF(neck_top_x + 1.0, neck_top_y + 4.4), 5.2, 2.6)
            painter.restore()

            # 4. Plush side-profile sweater bust with soft sleeve fold
            torso = QPainterPath()
            torso.moveTo(tx - 15.5, 76.5)
            torso.cubicTo(tx - 24.0, 79.0, tx - 27.5, 90.0, tx - 26.8, 103.5)
            torso.lineTo(tx + 25.5, 103.5)
            torso.cubicTo(tx + 26.0, 89.5, tx + 21.5, 79.0, tx + 11.5, 76.0)
            torso.quadTo(tx, 73.5, tx - 15.5, 76.5)
            torso.closeSubpath()

            painter.save()
            t_grad = _garment_gradient(
                QPointF(tx - 8.0, 74.0),
                QPointF(tx + 12.0, 104.0),
                garment_top,
                garment_bot,
            )
            painter.setBrush(QBrush(t_grad))
            painter.setPen(ink_pen(garment_ink, 1.85))
            painter.drawPath(torso)
            # Soft shoulder highlight + subtle curved sleeve seam
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", 0.14 if is_dark else 0.32)))
            painter.drawEllipse(QPointF(tx - 11.0, 84.0), 7.5, 3.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(garment_ink, 1.25, alpha=0.35))
            seam = QPainterPath()
            seam.moveTo(tx + 4.5, 86.0)
            seam.quadTo(tx + 10.5, 92.5, tx + 10.0, 102.0)
            painter.drawPath(seam)
            _draw_collar_arc(painter, QPointF(tx - 1.5, 74.8), 10.8, 5.4, garment_ink, "#FFFFFF", width=1.4)
            painter.restore()

            # 5. Adorable side-profile head (strictly level gaze!) + soft hair cap
            blink_p = cycle_phase(t, 4.3, 0.18)
            blink = math.sin((blink_p - 0.88) / 0.12 * math.pi) if blink_p > 0.88 else 0.0
            draw_cute_head(
                painter,
                QPointF(head_x, head_y),
                head_r,
                skin,
                face_ink,
                tilt_deg=0.0,
                profile=True,
                facing=1,
                eye_offset=(0.6, 0.0),
                blink=blink,
                blush=True,
                blush_color="#F285A2",
                hair_tuft=False,
                smile=True,
                outline_w=1.85,
            )
            _draw_soft_hair_cap(
                painter,
                QPointF(head_x, head_y),
                head_r,
                hair_col,
                hair_outline,
                profile=True,
                highlight_color=lighten(accent2, 0.35),
                outline_w=1.65,
            )

            # 6. Cervical-thoracic spine alignment dots (cleanly BELOW ear — zero face overlap!)
            # Follows back-of-neck curve (peach) -> perfectly straight vertical stack (jade)
            s_xs = [
                head_x - 3.0,
                plumb_x + (head_x - head_x_back) * 0.72,
                plumb_x + (head_x - head_x_back) * 0.38,
                plumb_x + (head_x - head_x_back) * 0.12,
                plumb_x,
            ]
            s_ys = [58.5, 67.5, 76.5, 85.5, 94.5]
            spine_line = QPainterPath()
            spine_line.moveTo(s_xs[0], s_ys[0])
            for idx in range(1, len(s_xs)):
                spine_line.lineTo(s_xs[idx], s_ys[idx])

            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(active_col, 2.2, alpha=0.48 + 0.32 * align))
            painter.drawPath(spine_line)
            painter.restore()

            for idx, (sx, sy) in enumerate(zip(s_xs, s_ys)):
                dot_r = 2.6 + (0.35 if idx in (0, 4) else 0.0) + 0.4 * align
                painter.save()
                # Clean ring backing matching card ground/garment contrast
                painter.setPen(ink_pen(self.spec.bg(is_dark), 1.5, alpha=0.92))
                painter.setBrush(QBrush(active_col))
                painter.drawEllipse(QPointF(sx, sy), dot_r, dot_r)
                if align > 0.65:
                    glow_a = smoothstep((align - 0.65) / 0.35) * 0.45
                    painter.setPen(ink_pen(jade, 1.25, alpha=glow_a))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(QPointF(sx, sy), dot_r + 2.0, dot_r + 2.0)
                painter.restore()

            # 7. Glowing horizontal chin glide rail + crisp `←` chevron
            rail_y = 58.5
            rail_l = 118.0
            rail_r = 180.0
            rail_h = 8.6
            rail_rect = QRectF(rail_l, rail_y - rail_h * 0.5, rail_r - rail_l, rail_h)

            painter.save()
            rail_bg = qc("#FFFFFF", 0.78) if not is_dark else qc("#FFFFFF", 0.11)
            rail_border = mix_color(accent, jade, align, 0.34 if not is_dark else 0.46)
            painter.setBrush(QBrush(rail_bg))
            painter.setPen(ink_pen(rail_border, 1.2))
            painter.drawRoundedRect(rail_rect, rail_h * 0.5, rail_h * 0.5)

            draw_status_dot(
                painter,
                QPointF(rail_l + 6.0, rail_y),
                2.0,
                jade if align > 0.6 else mix_color(peach, jade, align),
                alpha=0.65 + 0.35 * align,
            )

            bead_x = (rail_r - 7.0) + ((rail_l + 6.0) - (rail_r - 7.0)) * align
            fill_rect = QRectF(bead_x, rail_y - 2.3, max(4.0, (rail_r - 6.0) - bead_x), 4.6)
            f_grad = QLinearGradient(QPointF(bead_x, rail_y), QPointF(rail_r - 6.0, rail_y))
            f_grad.setColorAt(0.0, qc(active_col, 0.92))
            f_grad.setColorAt(1.0, qc(accent2, 0.18))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(f_grad))
            painter.drawRoundedRect(fill_rect, 2.3, 2.3)

            bg_rg = QRadialGradient(QPointF(bead_x, rail_y), 9.5)
            bg_rg.setColorAt(0.0, qc(active_col, 0.54))
            bg_rg.setColorAt(1.0, qc(active_col, 0.0))
            painter.setBrush(QBrush(bg_rg))
            painter.drawEllipse(QPointF(bead_x, rail_y), 9.5, 9.5)
            painter.setBrush(QBrush(active_col))
            painter.setPen(ink_pen("#FFFFFF", 1.35))
            painter.drawEllipse(QPointF(bead_x, rail_y), 4.0, 4.0)
            painter.restore()

            # Bold crisp leftward chevron arrow centered right above rail
            chev_shift = (1.0 - align) * 8.0
            chev_y = rail_y - 16.0
            chev_col = mix_color(accent, jade, align)
            draw_motion_arrow(
                painter,
                QPointF(168.0, chev_y),
                QPointF(122.0 + chev_shift * 0.40, chev_y),
                chev_col,
                width=2.6,
                head_size=6.8,
                alpha=0.94,
                glow=True,
            )

            # Secondary gentle echoing `<` chevrons gliding left beneath rail
            if moving_back or align < 0.85:
                for i in range(2):
                    cu = cycle_phase(t, 1.1, i * 0.46)
                    cx_tip = 169.0 - cu * 42.0
                    ca = math.sin(math.pi * cu) * (0.72 if moving_back else 0.36)
                    _draw_chevron_left(
                        painter,
                        QPointF(cx_tip, rail_y + 13.5),
                        4.8,
                        mix_color(accent2, jade, align),
                        width=1.75,
                        alpha=ca,
                    )

            # Sparkles + subtle crown lift tick on aligned hold
            if align > 0.60:
                sp_a = smoothstep((align - 0.60) / 0.40)
                tw = 0.78 + 0.22 * math.sin(t * 6.8)
                draw_sparkle(painter, QPointF(110.0, 47.0), 4.2 * tw, jade, alpha=0.90 * sp_a)
                draw_sparkle(painter, QPointF(48.0, 31.0), 3.4 * tw, lighten(accent2, 0.35), alpha=0.80 * sp_a)
                draw_sparkle(painter, QPointF(170.0, 45.0), 2.8 * tw, jade, alpha=0.68 * sp_a)

            if align > 0.72:
                lift_a = smoothstep((align - 0.72) / 0.28) * 0.68
                ly = 23.5 - cycle_phase(t, 1.8) * 3.8
                draw_motion_arrow(
                    painter,
                    QPointF(head_x, ly + 4.0),
                    QPointF(head_x, ly - 3.0),
                    jade,
                    width=1.6,
                    head_size=3.8,
                    alpha=lift_a,
                    glow=False,
                )


# ---------------------------------------------------------------------------
# 2. neck_tilt (颈部侧倾) — Periwinkle-lavender tilt with crescent stretch ribbons
# ---------------------------------------------------------------------------


class NeckTiltCardRenderer(BaseExerciseCardRenderer):
    """Front-view head gently tilting left/right between luminous crescent stretch ribbons."""

    spec = ExerciseCardSpec(
        exercise_id="neck_tilt",
        category="肩颈放松",
        accent_hex="#7B7FE0",   # serene periwinkle-indigo
        accent2_hex="#B99DF0",  # dreamy soft lavender
        bg_light_hex="#F2F3FC",
        bg_dark_hex="#181A2C",
        ink_light_hex="#3A3A6A",
        ink_dark_hex="#E8E8F8",
        title_short="颈部侧倾",
        duration_sec=48,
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

        # Exact 4:2:4:2 rhythm (left -> center -> right -> center), loop 6.4s
        u = cycle_phase(t, 6.4)
        if u < 0.14:
            tilt = -ease_in_out(u / 0.14)
        elif u < 0.33:
            tilt = -1.0
        elif u < 0.50:
            tilt = -1.0 + ease_in_out((u - 0.33) / 0.17)
        elif u < 0.64:
            tilt = ease_in_out((u - 0.50) / 0.14)
        elif u < 0.83:
            tilt = 1.0
        else:
            tilt = 1.0 - ease_in_out((u - 0.83) / 0.17)

        tilt_deg = tilt * 24.0
        tilt_rad = math.radians(tilt_deg)
        mag = abs(tilt)

        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        face_ink = qc("#33315E")
        garment_ink = _garment_ink(self.spec, is_dark)
        skin = _skin_fill(is_dark, "#FFE9E2")
        hair_col = qc("#4B477D" if not is_dark else "#4A4678")
        hair_outline = qc("#2D2A52")
        garment_top = (
            mix_color(accent, "#FFFFFF", 0.36)
            if not is_dark
            else mix_color(accent, "#282B4C", 0.28)
        )
        garment_bot = (
            mix_color(accent2, accent, 0.40)
            if not is_dark
            else mix_color(accent, "#181A2C", 0.50)
        )

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.50 - tilt * 0.08, 0.46),
            glow_radius=0.66,
            glow_alpha=0.24 if is_dark else 0.22,
        )

        with stage_space(painter, rect):
            cx = 104.0
            pivot = QPointF(cx, 72.0)
            neck_len = 25.0
            head_r = 17.6

            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                accent2,
                t,
                seeds=(
                    (0.16, 0.32, 0.72, 0.08),
                    (0.84, 0.28, 0.65, 0.36),
                    (0.22, 0.76, 0.56, 0.62),
                    (0.78, 0.74, 0.68, 0.88),
                ),
                max_radius=13.0,
                alpha=0.18 if is_dark else 0.16,
            )

            # Subtle neutral center axis notch above crown
            painter.save()
            painter.setPen(ink_pen(accent2 if is_dark else accent, 1.3, style=Qt.PenStyle.DashLine, alpha=0.34))
            painter.drawLine(QPointF(cx, 17.0), QPointF(cx, 25.5))
            painter.restore()
            draw_status_dot(painter, QPointF(cx, 16.0), 2.0, accent2, alpha=0.52)

            draw_floor_shadow(
                painter,
                cx,
                104.5,
                40.0,
                5.5,
                darken(accent, 0.55) if not is_dark else "#060711",
                alpha=0.18 if is_dark else 0.12,
            )

            # 1. Luminous crescent stretch ribbons + soothing breeze wisps
            for side in (-1.0, 1.0):
                stretch = clamp01(-tilt * side)
                base_a = 0.22 if is_dark else 0.20
                glow_a = base_a + stretch * (0.72 if is_dark else 0.66)
                rib_col = mix_color(accent2, accent, 0.25 + 0.55 * stretch)

                rx = 42.0 + stretch * 4.8
                ry = 37.0 + stretch * 2.5
                start_deg = 122.0 if side < 0 else 58.0
                span_deg = 64.0 if side < 0 else -64.0

                arc_rect = QRectF(pivot.x() - rx, pivot.y() - ry - 9.0, rx * 2.0, ry * 2.0)
                arc_path = QPainterPath()
                arc_path.arcMoveTo(arc_rect, start_deg)
                arc_path.arcTo(arc_rect, start_deg, span_deg)

                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(rib_col, 6.8 + stretch * 5.0, alpha=glow_a * 0.24))
                painter.drawPath(arc_path)
                painter.setPen(ink_pen(lighten(rib_col, 0.28 * stretch), 2.6 + stretch * 1.5, alpha=glow_a))
                painter.drawPath(arc_path)
                if stretch > 0.22:
                    inner_r = QRectF(
                        pivot.x() - (rx - 8.5),
                        pivot.y() - (ry - 7.5) - 9.0,
                        (rx - 8.5) * 2.0,
                        (ry - 7.5) * 2.0,
                    )
                    in_path = QPainterPath()
                    in_path.arcMoveTo(inner_r, start_deg + (6.0 if side < 0 else -6.0))
                    in_path.arcTo(inner_r, start_deg + (6.0 if side < 0 else -6.0), span_deg * 0.80)
                    painter.setPen(ink_pen(accent2, 1.55, alpha=stretch * 0.58))
                    painter.drawPath(in_path)
                painter.restore()

                if stretch > 0.26:
                    draw_breath_mist(
                        painter,
                        QPointF(cx + side * 44.0, 52.0),
                        math.radians(172.0 if side < 0 else 8.0),
                        lighten(accent2, 0.35),
                        t + (0.0 if side < 0 else 0.5),
                        count=3,
                        length=26.0 * (0.72 + 0.28 * stretch),
                        spread=13.5,
                        alpha=stretch * (0.72 if is_dark else 0.62),
                    )
                    tw = 0.78 + 0.22 * math.sin(t * 6.0)
                    draw_sparkle(
                        painter,
                        QPointF(cx + side * 41.0, 39.0),
                        4.4 * tw * stretch,
                        lighten(accent2, 0.45) if is_dark else accent,
                        alpha=0.86 * stretch,
                    )

            # Curved directional tilt arrow above the leaning side
            if mag > 0.14:
                s = 1.0 if tilt > 0 else -1.0
                draw_arc_arrow(
                    painter,
                    QPointF(pivot.x(), pivot.y() - 6.0),
                    52.0,
                    46.0,
                    88.0 - s * 16.0,
                    -s * 24.0,
                    lighten(accent, 0.22) if is_dark else accent,
                    width=2.15,
                    head_size=5.6,
                    alpha=0.45 + 0.48 * mag,
                    glow=True,
                )

            # 2. Pivoting neck curving gracefully into tilted head
            head_cx = pivot.x() + math.sin(tilt_rad) * neck_len
            head_cy = pivot.y() - math.cos(tilt_rad) * neck_len
            head_center = QPointF(head_cx, head_cy)

            painter.save()
            painter.translate(pivot)
            painter.rotate(tilt_deg)
            neck_path = QPainterPath()
            neck_path.moveTo(-7.0, -neck_len + 10.0)
            neck_path.lineTo(7.0, -neck_len + 10.0)
            neck_path.lineTo(8.0, 6.0)
            neck_path.lineTo(-8.0, 6.0)
            neck_path.closeSubpath()
            painter.setBrush(QBrush(skin))
            painter.setPen(ink_pen(face_ink, 1.85))
            painter.drawPath(neck_path)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(mix_color(face_ink, skin, 0.72, 0.30)))
            painter.drawEllipse(QPointF(0.0, -neck_len + 14.8), 6.0, 2.6)
            painter.restore()

            # 3. Cozy sloped shoulders & upper bust with sleeve seam lines
            ty = 75.5
            torso = QPainterPath()
            torso.moveTo(cx - 11.5, ty)
            torso.cubicTo(cx - 24.0, ty + 0.5, cx - 35.5, ty + 5.5, cx - 37.5, ty + 16.5)
            torso.lineTo(cx - 39.0, 103.5)
            torso.lineTo(cx + 39.0, 103.5)
            torso.lineTo(cx + 37.5, ty + 16.5)
            torso.cubicTo(cx + 35.5, ty + 5.5, cx + 24.0, ty + 0.5, cx + 11.5, ty)
            torso.closeSubpath()

            painter.save()
            painter.setBrush(QBrush(_garment_gradient(QPointF(cx, ty), QPointF(cx, 104.0), garment_top, garment_bot)))
            painter.setPen(ink_pen(garment_ink, 1.85))
            painter.drawPath(torso)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", 0.14 if is_dark else 0.34)))
            painter.drawEllipse(QPointF(cx - 19.0, ty + 7.0), 9.0, 2.8)
            painter.drawEllipse(QPointF(cx + 19.0, ty + 7.0), 9.0, 2.8)
            # Subtle inner sleeve seams
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(garment_ink, 1.2, alpha=0.34))
            for s in (-1.0, 1.0):
                painter.drawLine(QPointF(cx + s * 25.0, ty + 13.0), QPointF(cx + s * 26.0, 102.0))
            _draw_collar_arc(painter, QPointF(cx, ty - 1.2), 11.2, 6.0, garment_ink, "#FFFFFF", width=1.45)
            painter.restore()

            # Calm downward anchor ticks on relaxed shoulders ("双肩下沉")
            for side in (-1.0, 1.0):
                sx = cx + side * 31.0
                sy = ty + 3.0 + osc(t, 3.2, 0.2) * 0.7
                painter.save()
                p_dn = QPainterPath()
                p_dn.moveTo(sx - 3.2, sy - 6.0)
                p_dn.lineTo(sx, sy - 3.0)
                p_dn.lineTo(sx + 3.2, sy - 6.0)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(
                    ink_pen(
                        lighten(accent, 0.24) if is_dark else accent,
                        1.55,
                        alpha=0.38 + 0.42 * clamp01(-tilt * side),
                    )
                )
                painter.drawPath(p_dn)
                painter.restore()

            # 4. Cute front-view head + soft hair cap tilting serenely
            blink_p = cycle_phase(t, 4.5, 0.42)
            natural_blink = math.sin((blink_p - 0.88) / 0.12 * math.pi) if blink_p > 0.88 else 0.0
            relax_close = smoothstep((mag - 0.65) / 0.35) * 0.85
            draw_cute_head(
                painter,
                head_center,
                head_r,
                skin,
                face_ink,
                tilt_deg=tilt_deg,
                profile=False,
                eye_offset=(tilt * 1.1, 0.2),
                blink=max(natural_blink, relax_close),
                blush=True,
                blush_color="#F293B0",
                hair_tuft=False,
                smile=True,
                outline_w=1.85,
            )
            _draw_soft_hair_cap(
                painter,
                head_center,
                head_r,
                hair_col,
                hair_outline,
                tilt_deg=tilt_deg,
                profile=False,
                highlight_color=lighten(accent2, 0.38),
                outline_w=1.65,
            )


# ---------------------------------------------------------------------------
# 3. shoulder_roll (双肩绕环) — Orchid-peony dual vortex rings & arrow sparks
# ---------------------------------------------------------------------------


class ShoulderRollCardRenderer(BaseExerciseCardRenderer):
    """Front upper-torso rolling shoulders smoothly along dual glowing backward vortex rings."""

    spec = ExerciseCardSpec(
        exercise_id="shoulder_roll",
        category="肩颈放松",
        accent_hex="#B06AC4",   # silky orchid-amethyst
        accent2_hex="#E88BAE",  # warm peony-pink
        bg_light_hex="#F8F1FA",
        bg_dark_hex="#211726",
        ink_light_hex="#4B2D59",
        ink_dark_hex="#F1E5F5",
        title_short="双肩绕环",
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

        # Continuous silky backward shoulder roll phase (period = 3.0s)
        u = cycle_phase(t, 3.0)
        theta = u * 2.0 * math.pi  # 0=out/fwd, pi/2=up, pi=in/back, 3pi/2=down

        # Clean symmetrical elliptical orbit for left & right shoulder caps
        orb_rx = 5.5
        orb_ry = 6.0
        dy_roll = -math.sin(theta) * orb_ry
        dx_roll = math.cos(theta) * orb_rx
        open_chest = clamp01(-math.cos(theta))

        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        face_ink = qc("#3F234C")
        garment_ink = _garment_ink(self.spec, is_dark)
        skin = _skin_fill(is_dark, "#FFE9E0")
        hair_col = qc("#5B346B" if not is_dark else "#5C356C")
        hair_outline = qc("#381D44")
        garment_top = (
            mix_color(accent2, "#FFFFFF", 0.34)
            if not is_dark
            else mix_color(accent, "#301E38", 0.24)
        )
        garment_bot = (
            mix_color(accent, accent2, 0.25)
            if not is_dark
            else mix_color(accent, "#1D1322", 0.48)
        )

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.5, 0.60),
            glow_radius=0.68,
            glow_alpha=(0.24 if is_dark else 0.20) + 0.08 * open_chest,
        )

        with stage_space(painter, rect):
            cx = 104.0
            sh_base_x = 29.0
            sh_base_y = 78.5

            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                accent2,
                t,
                seeds=(
                    (0.14, 0.26, 0.72, 0.22),
                    (0.86, 0.24, 0.68, 0.55),
                    (0.50, 0.16, 0.45, 0.78),
                    (0.80, 0.84, 0.64, 0.08),
                    (0.20, 0.82, 0.58, 0.42),
                ),
                max_radius=12.5,
                alpha=0.18 if is_dark else 0.16,
            )

            # Warm expanding chest aura behind shoulders
            aura_r = 46.0 + 10.0 * open_chest
            rg = QRadialGradient(QPointF(cx, 74.0), aura_r)
            rg.setColorAt(0.0, qc(accent2, (0.26 if is_dark else 0.22) * (0.6 + 0.4 * open_chest)))
            rg.setColorAt(0.55, qc(accent, 0.13 if is_dark else 0.10))
            rg.setColorAt(1.0, qc(accent, 0.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(rg))
            painter.drawEllipse(QPointF(cx, 74.0), aura_r, aura_r * 0.72)

            draw_floor_shadow(
                painter,
                cx,
                104.5,
                46.0,
                5.5,
                darken(accent, 0.55) if not is_dark else "#08050D",
                alpha=0.18 if is_dark else 0.12,
            )

            # 1. Rear half of dual glowing vortex tracks (framing shoulders cleanly)
            vortex_x = 40.0
            vortex_y = 77.5
            vrx, vry = 20.5, 16.5
            for side in (-1.0, 1.0):
                rc = QPointF(cx + side * vortex_x, vortex_y)
                painter.save()
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(ink_pen(accent2, 5.2, alpha=0.12 if not is_dark else 0.17))
                painter.drawEllipse(rc, vrx, vry)
                painter.setPen(ink_pen(accent, 1.35, style=Qt.PenStyle.DashLine, alpha=0.30 if not is_dark else 0.38))
                painter.drawEllipse(rc, vrx, vry)
                painter.restore()

            # 2. Natural neck (rock-steady, balanced proportions)
            painter.save()
            painter.setBrush(QBrush(skin))
            painter.setPen(ink_pen(face_ink, 1.85))
            neck = QPainterPath()
            neck.moveTo(cx - 6.6, 54.0)
            neck.lineTo(cx + 6.6, 54.0)
            neck.lineTo(cx + 7.6, 74.0)
            neck.lineTo(cx - 7.6, 74.0)
            neck.closeSubpath()
            painter.drawPath(neck)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(mix_color(face_ink, skin, 0.72, 0.30)))
            painter.drawEllipse(QPointF(cx, 58.6), 5.4, 2.3)
            painter.restore()

            # 3. Seamless plush torso + orbiting shoulders (zero boxy tube seams!)
            ls_pt = QPointF(cx - sh_base_x - dx_roll * 0.78, sh_base_y + dy_roll - 4.0)
            rs_pt = QPointF(cx + sh_base_x + dx_roll * 0.78, sh_base_y + dy_roll - 4.0)
            chest_expand = open_chest * 2.0

            torso = QPainterPath()
            # Left neck edge -> sweeping curved shoulder over ls_pt -> relaxed sleeve flush to floor
            torso.moveTo(cx - 11.2, 69.5)
            torso.cubicTo(
                cx - 21.0,
                ls_pt.y() - 7.0,
                ls_pt.x() - 4.5,
                ls_pt.y() - 5.5,
                ls_pt.x() - 9.5,
                ls_pt.y() + 6.5,
            )
            torso.cubicTo(
                ls_pt.x() - 12.0,
                ls_pt.y() + 17.5,
                cx - 39.5 - chest_expand,
                95.0,
                cx - 38.0 - chest_expand * 0.5,
                103.5,
            )
            torso.lineTo(cx + 38.0 + chest_expand * 0.5, 103.5)
            torso.cubicTo(
                cx + 39.5 + chest_expand,
                95.0,
                rs_pt.x() + 12.0,
                rs_pt.y() + 17.5,
                rs_pt.x() + 9.5,
                rs_pt.y() + 6.5,
            )
            torso.cubicTo(
                rs_pt.x() + 4.5,
                rs_pt.y() - 5.5,
                cx + 21.0,
                rs_pt.y() - 7.0,
                cx + 11.2,
                69.5,
            )
            torso.closeSubpath()

            painter.save()
            painter.setBrush(
                QBrush(_garment_gradient(QPointF(cx, 66.0), QPointF(cx, 104.0), garment_top, garment_bot))
            )
            painter.setPen(ink_pen(garment_ink, 1.85))
            painter.drawPath(torso)
            # Subtle inner sleeve fold curves rising gently beneath orbiting shoulders
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(garment_ink, 1.25, alpha=0.34))
            for sp, side in ((ls_pt, -1.0), (rs_pt, 1.0)):
                seam = QPainterPath()
                seam.moveTo(cx + side * 23.0, max(78.0, sp.y() + 11.0))
                seam.quadTo(cx + side * 25.0, 93.0, cx + side * 24.5, 102.5)
                painter.drawPath(seam)
            # Soft shoulder-cap specular highlights + crisp glowing orbit marker pin!
            for sp in (ls_pt, rs_pt):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc("#FFFFFF", 0.16 if is_dark else 0.36)))
                painter.drawEllipse(QPointF(sp.x(), sp.y() + 1.0), 6.2, 2.8)
                # Luminous shoulder-pivot dot showing the exact orbital path clearly!
                painter.setBrush(QBrush(lighten(accent2, 0.40)))
                painter.setPen(ink_pen(garment_ink, 1.2))
                painter.drawEllipse(QPointF(sp.x(), sp.y() + 5.0), 3.0, 3.0)
            _draw_collar_arc(painter, QPointF(cx, 68.8), 10.8, 5.4, garment_ink, "#FFFFFF", width=1.45)
            painter.restore()

            # 4. Rock-steady serene head + soft hair cap ("头部保持稳定")
            blink_p = cycle_phase(t, 4.1, 0.65)
            blink = math.sin((blink_p - 0.88) / 0.12 * math.pi) if blink_p > 0.88 else 0.0
            draw_cute_head(
                painter,
                QPointF(cx, 44.0),
                15.6,
                skin,
                face_ink,
                tilt_deg=0.0,
                profile=False,
                blink=blink,
                blush=True,
                blush_color="#F08CB2",
                hair_tuft=False,
                smile=True,
                outline_w=1.8,
            )
            _draw_soft_hair_cap(
                painter,
                QPointF(cx, 44.0),
                15.6,
                hair_col,
                hair_outline,
                profile=False,
                highlight_color=lighten(accent2, 0.42),
                outline_w=1.6,
            )

            # 5. Foreground dual glowing vortex sweep arrows + rotating comet sparks!
            for side in (-1.0, 1.0):
                rc = QPointF(cx + side * vortex_x, vortex_y)
                deg_base = u * 360.0
                if side < 0:
                    start_deg = 180.0 - deg_base
                    span_deg = -110.0
                else:
                    start_deg = deg_base
                    span_deg = 110.0
                lead_deg = start_deg + span_deg

                # Trailing soft peony vortex ribbon
                draw_arc_arrow(
                    painter,
                    rc,
                    vrx,
                    vry,
                    start_deg + 180.0,
                    span_deg * 0.72,
                    accent2,
                    width=1.85,
                    head_size=4.8,
                    alpha=0.68,
                    glow=True,
                )
                # Primary luminous orchid vortex arrow
                draw_arc_arrow(
                    painter,
                    rc,
                    vrx,
                    vry,
                    start_deg,
                    span_deg,
                    lighten(accent, 0.28) if is_dark else accent,
                    width=2.5,
                    head_size=6.2,
                    alpha=0.96,
                    glow=True,
                )

                tip_rad = math.radians(lead_deg)
                spark_pt = QPointF(
                    rc.x() + math.cos(tip_rad) * vrx,
                    rc.y() - math.sin(tip_rad) * vry,
                )
                s_rg = QRadialGradient(spark_pt, 7.5)
                s_rg.setColorAt(0.0, qc("#FFFFFF", 0.90))
                s_rg.setColorAt(0.45, qc(accent2, 0.56))
                s_rg.setColorAt(1.0, qc(accent2, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(s_rg))
                painter.drawEllipse(spark_pt, 7.5, 7.5)

                draw_sparkle(
                    painter,
                    spark_pt,
                    4.6 + 0.7 * math.sin(t * 9.0 + side),
                    "#FFF8FB" if is_dark else lighten(accent2, 0.55),
                    rotation_deg=u * 360.0 * side,
                    alpha=0.96,
                )

            if open_chest > 0.45:
                sa = smoothstep((open_chest - 0.45) / 0.55)
                draw_sparkle(
                    painter,
                    QPointF(cx, 89.5),
                    3.6 * sa,
                    "#FFF4FA" if is_dark else accent2,
                    alpha=0.76 * sa,
                )


# ---------------------------------------------------------------------------
# 4. shoulder_shrug (耸肩泄压) — Blush-coral lift squiggles -> fluffy release clouds
# ---------------------------------------------------------------------------


class ShoulderShrugCardRenderer(BaseExerciseCardRenderer):
    """Front shoulders shrugging high toward ears then dropping smoothly with release clouds."""

    spec = ExerciseCardSpec(
        exercise_id="shoulder_shrug",
        category="肩颈放松",
        accent_hex="#E87461",   # warm blush-coral
        accent2_hex="#F5B07A",  # soft sunset-apricot
        bg_light_hex="#FEF4F0",
        bg_dark_hex="#25191A",
        ink_light_hex="#5A332D",
        ink_dark_hex="#F8E9E4",
        title_short="耸肩泄压",
        duration_sec=42,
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

        # Inhale-lift -> tense peak hold -> snappy exhale drop -> fluffy release clouds (loop 4.8s)
        u = cycle_phase(t, 4.8)
        if u < 0.34:
            lift = ease_in_out(u / 0.34)
            tension = lift
            drop_u = 0.0
            phase_name = "up"
        elif u < 0.52:
            lift = 1.0 + math.sin((u - 0.34) / 0.18 * math.pi * 6.0) * 0.03
            tension = 1.0
            drop_u = 0.0
            phase_name = "hold"
        elif u < 0.66:
            p = (u - 0.52) / 0.14
            lift = 1.0 - ease_in_out(p) * 1.18
            tension = max(0.0, 1.0 - p * 1.8)
            drop_u = p * 0.42
            phase_name = "drop"
        else:
            p = (u - 0.66) / 0.34
            settle = math.exp(-p * 5.0) * math.cos(p * math.pi * 2.5) * -0.18
            lift = settle - 0.08 * math.sin(min(1.0, p * 1.5) * math.pi * 0.5)
            tension = 0.0
            drop_u = 0.42 + p * 0.58
            phase_name = "release"

        accent = self.spec.accent()
        accent2 = self.spec.accent2()
        cloud_fill = qc("#FFFFFF", 0.95) if not is_dark else qc("#E6ECF8", 0.90)
        cloud_rim = qc("#F0B4A0" if not is_dark else "#F4C2B0")
        sky_mist = qc("#7FB4E0" if not is_dark else "#92C2EA")
        face_ink = qc("#44231F")
        garment_ink = _garment_ink(self.spec, is_dark)
        skin = _skin_fill(is_dark, "#FFE9DC")
        hair_col = qc("#633730" if not is_dark else "#5E332C")
        hair_outline = qc("#3C1E19")

        g_base_top = mix_color(accent2, accent, 0.22 + 0.36 * tension)
        garment_top = (
            mix_color(g_base_top, "#FFFFFF", 0.28)
            if not is_dark
            else mix_color(g_base_top, "#352120", 0.28)
        )
        garment_bot = (
            mix_color(accent, "#D66558", 0.24)
            if not is_dark
            else mix_color(accent, "#1F1415", 0.48)
        )

        draw_stage_backdrop(
            painter,
            rect,
            self.spec,
            state,
            glow_center=(0.50, 0.48 - lift * 0.08),
            glow_radius=0.66,
            glow_alpha=0.24 if is_dark else 0.22,
        )

        with stage_space(painter, rect):
            cx = 104.0

            draw_bokeh_dots(
                painter,
                QRectF(0.0, 0.0, STAGE_WIDTH, STAGE_HEIGHT),
                mix_color(accent2, sky_mist, clamp01(drop_u) * 0.7),
                t,
                seeds=(
                    (0.16, 0.28, 0.68, 0.14),
                    (0.84, 0.24, 0.62, 0.48),
                    (0.20, 0.76, 0.60, 0.72),
                    (0.82, 0.74, 0.66, 0.90),
                ),
                max_radius=13.0,
                alpha=0.18 if is_dark else 0.16,
            )

            draw_floor_shadow(
                painter,
                cx,
                104.5,
                40.0 - lift * 4.5,
                5.5,
                darken(accent, 0.55) if not is_dark else "#0A0505",
                alpha=0.18 if is_dark else 0.12,
            )

            # Distinct shoulder mound height (lifts right near ears, drops luxuriously low!)
            sh_y = 77.5 - max(-0.22, lift) * 19.5  # 77.5 low -> 58.0 high (distinct under ears!)
            sh_x_span = 31.0 - max(0.0, lift) * 3.5

            # 1. Warm tension aura when shrugging high
            if tension > 0.18:
                t_rg = QRadialGradient(QPointF(cx, sh_y + 2.0), 38.0)
                t_rg.setColorAt(0.0, qc(accent, (0.28 if is_dark else 0.22) * tension))
                t_rg.setColorAt(1.0, qc(accent2, 0.0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(t_rg))
                painter.drawEllipse(QPointF(cx, sh_y + 2.0), 42.0, 26.0)

            # 2. Cute tension squiggle marks crackling above high shoulders
            if tension > 0.30:
                sq_a = smoothstep((tension - 0.30) / 0.70) * (0.95 if not is_dark else 0.90)
                for side in (-1.0, 1.0):
                    sx = cx + side * (sh_x_span + 6.0)
                    sy = sh_y - 10.0
                    _draw_tension_squiggle(
                        painter,
                        QPointF(sx, sy),
                        -125.0 if side < 0 else -55.0,
                        15.0,
                        accent,
                        t,
                        phase=0.0 if side < 0 else 0.35,
                        amp=2.4,
                        alpha=sq_a,
                        width=2.0,
                    )
                    _draw_tension_squiggle(
                        painter,
                        QPointF(sx + side * 6.0, sy + 7.0),
                        -152.0 if side < 0 else -28.0,
                        12.0,
                        accent2,
                        t,
                        phase=0.2 if side < 0 else 0.65,
                        amp=2.0,
                        alpha=sq_a * 0.85,
                        width=1.7,
                    )

            # 3. Crisp lift arrows (`↑`) during shrug-up, release arrows (`↓`) during drop
            if phase_name in ("up", "hold"):
                arr_a = 0.80 if phase_name == "up" else 0.44
                bob = (cycle_phase(t, 0.9) * 5.0) if phase_name == "up" else 0.0
                for side in (-1.0, 1.0):
                    ax = cx + side * 49.0
                    draw_motion_arrow(
                        painter,
                        QPointF(ax, 80.0 - bob),
                        QPointF(ax, 54.0 - bob),
                        accent,
                        width=2.3,
                        head_size=5.8,
                        alpha=arr_a,
                        glow=True,
                    )
            elif phase_name in ("drop", "release"):
                p_arr = clamp01(drop_u * 1.45)
                arr_a = math.sin(math.pi * p_arr) * 0.95 if p_arr < 1.0 else 0.0
                if arr_a > 0.04:
                    slide = p_arr * 12.0
                    for side in (-1.0, 1.0):
                        # Positioned cleanly above/beside clouds so zero overlap!
                        ax = cx + side * 44.0
                        draw_motion_arrow(
                            painter,
                            QPointF(ax, 38.0 + slide),
                            QPointF(ax, 60.0 + slide),
                            sky_mist,
                            width=2.4,
                            head_size=5.8,
                            alpha=arr_a,
                            glow=True,
                        )

            # 4. Neck (balanced proportion; elongates luxuriously on exhale drop!)
            painter.save()
            painter.setBrush(QBrush(skin))
            painter.setPen(ink_pen(face_ink, 1.85))
            neck = QPainterPath()
            neck.moveTo(cx - 6.6, 52.0)
            neck.lineTo(cx + 6.6, 52.0)
            neck.lineTo(cx + 7.8, 78.0)
            neck.lineTo(cx - 7.8, 78.0)
            neck.closeSubpath()
            painter.drawPath(neck)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(mix_color(face_ink, skin, 0.72, 0.30)))
            painter.drawEllipse(QPointF(cx, 57.5), 5.3, 2.3)
            painter.restore()

            # 5. Seamless plush trapezius & rounded sweater silhouette (no boxy tube towers!)
            collar_y = 74.0 - max(-0.22, lift) * 12.5
            mound_y = sh_y - 3.5  # rises right beside ears when shrugged!
            outer_x = sh_x_span + 6.5

            torso = QPainterPath()
            torso.moveTo(cx - 10.2, collar_y)
            # Soft high rounded trapezius slope up into plush shoulder curve
            torso.cubicTo(
                cx - 17.0,
                mound_y - 1.5,
                cx - outer_x + 2.0,
                mound_y - 0.5,
                cx - outer_x,
                mound_y + 12.5,
            )
            # Gentle rounded hanging sleeve down flush with floor edge
            torso.cubicTo(
                cx - outer_x - 2.0,
                mound_y + 24.0,
                cx - 38.0,
                95.0,
                cx - 36.5,
                103.5,
            )
            torso.lineTo(cx + 36.5, 103.5)
            torso.cubicTo(
                cx + 38.0,
                95.0,
                cx + outer_x + 2.0,
                mound_y + 24.0,
                cx + outer_x,
                mound_y + 12.5,
            )
            torso.cubicTo(
                cx + outer_x - 2.0,
                mound_y - 0.5,
                cx + 17.0,
                mound_y - 1.5,
                cx + 10.2,
                collar_y,
            )
            torso.closeSubpath()

            painter.save()
            painter.setBrush(QBrush(_garment_gradient(QPointF(cx, mound_y), QPointF(cx, 104.0), garment_top, garment_bot)))
            painter.setPen(ink_pen(garment_ink, 1.85))
            painter.drawPath(torso)
            # Soft upper shoulder cushions & inner relaxed sleeve-fold curves
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", 0.14 if is_dark else 0.34)))
            painter.drawEllipse(QPointF(cx - outer_x * 0.58, mound_y + 8.5), 6.8, 2.7)
            painter.drawEllipse(QPointF(cx + outer_x * 0.58, mound_y + 8.5), 6.8, 2.7)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(garment_ink, 1.25, alpha=0.33))
            for side in (-1.0, 1.0):
                fold = QPainterPath()
                fold.moveTo(cx + side * 22.5, max(76.0, mound_y + 18.0))
                fold.quadTo(cx + side * 24.2, 92.5, cx + side * 23.8, 102.5)
                painter.drawPath(fold)
            _draw_collar_arc(painter, QPointF(cx, collar_y - 1.2), 10.2, 5.2, garment_ink, "#FFFFFF", width=1.45)
            painter.restore()

            # 6. Steady expressive head + soft hair cap
            blink_p = cycle_phase(t, 4.8, 0.02)
            natural_blink = math.sin((blink_p - 0.88) / 0.12 * math.pi) if blink_p > 0.88 else 0.0
            relieved_eyes = (
                0.85 * smoothstep(drop_u / 0.45)
                if phase_name in ("drop", "release") and drop_u < 0.88
                else 0.0
            )
            tense_squint = 0.55 * tension if phase_name == "hold" else 0.0
            head_y = 43.0 + max(0.0, -lift) * 1.4
            draw_cute_head(
                painter,
                QPointF(cx, head_y),
                15.6,
                skin,
                face_ink,
                tilt_deg=0.0,
                profile=False,
                blink=max(natural_blink, relieved_eyes, tense_squint),
                blush=True,
                blush_color="#F58D78",
                hair_tuft=False,
                smile=phase_name != "hold",
                outline_w=1.8,
            )
            _draw_soft_hair_cap(
                painter,
                QPointF(cx, head_y),
                15.6,
                hair_col,
                hair_outline,
                profile=False,
                highlight_color=lighten(accent2, 0.36),
                outline_w=1.6,
            )
            if phase_name == "hold":
                painter.save()
                painter.setPen(ink_pen(face_ink, 1.35))
                painter.setBrush(QBrush(qc(accent, 0.50)))
                painter.drawEllipse(QPointF(cx, head_y + 5.0), 2.0, 2.2)
                painter.restore()

            # 7. Fluffy floating release clouds & sparkle puffs on exhale drop!
            if drop_u > 0.05:
                cp = clamp01(drop_u)
                cloud_a = math.sin(math.pi * min(1.0, cp * 1.04)) * (0.94 if not is_dark else 0.88)
                drift = ease_in_out(cp)
                for side in (-1.0, 1.0):
                    c1 = QPointF(
                        cx + side * (50.0 + drift * 18.0),
                        80.0 - math.sin(cp * math.pi) * 4.0 + drift * 5.0,
                    )
                    _draw_puff_cloud(
                        painter,
                        c1,
                        0.68 + 0.54 * math.sin(min(1.0, cp * 1.2) * math.pi * 0.6),
                        cloud_fill,
                        cloud_rim,
                        alpha=cloud_a,
                    )
                    c2 = QPointF(
                        cx + side * (64.0 + drift * 10.0),
                        59.0 - drift * 9.0,
                    )
                    _draw_puff_cloud(
                        painter,
                        c2,
                        0.40 + 0.24 * math.sin(cp * math.pi),
                        lighten(cloud_fill, 0.25),
                        sky_mist,
                        alpha=cloud_a * 0.72,
                    )
                    draw_sparkle(
                        painter,
                        QPointF(cx + side * (57.0 + drift * 16.0), 47.0 - drift * 8.0),
                        4.8 * (0.65 + 0.45 * math.sin(cp * math.pi)),
                        "#FFF7E6" if is_dark else accent2,
                        rotation_deg=cp * 95.0 * side,
                        alpha=cloud_a,
                    )
                    draw_sparkle(
                        painter,
                        QPointF(cx + side * (41.0 + drift * 15.0), 91.0 + drift * 2.0),
                        3.4 * math.sin(cp * math.pi),
                        sky_mist if is_dark else accent,
                        rotation_deg=-cp * 70.0 * side,
                        alpha=cloud_a * 0.85,
                    )


# ---------------------------------------------------------------------------
# Public module export required by app/alert_cards/__init__.py
# ---------------------------------------------------------------------------

RENDERERS: dict[str, type[BaseExerciseCardRenderer]] = {
    "neck_tilt": NeckTiltCardRenderer,
    "chin_tuck": ChinTuckCardRenderer,
    "shoulder_roll": ShoulderRollCardRenderer,
    "shoulder_shrug": ShoulderShrugCardRenderer,
}

__all__ = [
    "NeckTiltCardRenderer",
    "ChinTuckCardRenderer",
    "ShoulderRollCardRenderer",
    "ShoulderShrugCardRenderer",
    "RENDERERS",
]
