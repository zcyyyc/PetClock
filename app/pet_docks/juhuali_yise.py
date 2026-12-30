"""Bespoke dock renderer for `juhuali_yise` (异色菊花梨).

Visual identity drawn directly from `assets/juhuali/rig_yise/`:
- Asymmetrical petal-scalloped botanical porcelain saucer (NOT a pill).
- Split duotone rim echoing her bi-color crown & lime-pear palette:
  glacier ice-cyan (#A6E4F4 / #80CEE2) on the left transitioning through an
  offset golden stamen clasp to luminous pear-lime (#D8EE74 / #A9D452) on the right.
- Deep forest-pine ink outline (#244638) matching her rig linework.
- Left shoulder: layered frost-white & ice-cyan chrysanthemum sprig with swaying
  golden T-anther stamen antennae over eucalyptus-sage calyx leaves.
- Right shoulder: arched sage-cyan leaf blades, curled ice-cyan petal, and a
  tiny hovering golden bumblebee (official `bee_visit` lore!).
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
    BasePetDockRenderer,
    DockMetrics,
    DockState,
    centered_button_rects,
    darken,
    draw_clock_mode_layout,
    draw_dock_icon,
    draw_four_point_sparkle,
    draw_simple_leaf,
    lighten,
    mix_color,
    qc,
)

_CANVAS_W = 224
_CANVAS_H = 74
_CORE_RECT = QRectF(22.0, 20.0, 180.0, 40.0)
_BUTTON_RECTS = centered_button_rects(
    _CORE_RECT,
    count=5,
    btn_size=29.0,
    gap=5.0,
    y_offset=0.2,
)
_METRICS = DockMetrics(
    canvas_width=_CANVAS_W,
    canvas_height=_CANVAS_H,
    core_rect=_CORE_RECT,
    button_rects=_BUTTON_RECTS,
    anchor_gap=2,
)


def _saucer_path(rect: QRectF, top_amp: float = 2.6, bot_amp: float = 2.0) -> QPainterPath:
    """Build an asymmetrical scalloped botanical-porcelain saucer silhouette."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    h = rect.height()
    r = h * 0.45

    path = QPainterPath()
    # Start left-top shoulder
    path.moveTo(x0 + r * 0.92, y0 + 0.6)

    # 6 gentle asymmetrical chrysanthemum-petal scallops along top edge
    top_spans = (0.14, 0.19, 0.16, 0.18, 0.17, 0.16)
    top_amps = (top_amp * 0.78, top_amp * 1.15, top_amp * 0.92, top_amp * 1.10, top_amp * 0.85, top_amp * 0.96)
    usable_top = (x1 - r * 0.92) - (x0 + r * 0.92)
    cx = x0 + r * 0.92
    for frac, amp in zip(top_spans, top_amps):
        nx = cx + usable_top * frac
        mid_x = (cx + nx) * 0.5
        path.quadTo(mid_x, y0 - amp, nx, y0 + 0.4)
        cx = nx

    # Right saucer lip (soft flared ear)
    path.cubicTo(x1 + 1.8, y0 + h * 0.08, x1 + 2.2, y1 - h * 0.16, x1 - r * 0.92, y1 - 0.5)

    # 5 softer saucer scallops along bottom edge
    bot_spans = (0.20, 0.21, 0.18, 0.22, 0.19)
    bot_amps = (bot_amp * 0.82, bot_amp * 1.12, bot_amp * 0.88, bot_amp * 1.08, bot_amp * 0.84)
    usable_bot = (x1 - r * 0.92) - (x0 + r * 0.92)
    cx = x1 - r * 0.92
    for frac, amp in zip(bot_spans, bot_amps):
        nx = cx - usable_bot * frac
        mid_x = (cx + nx) * 0.5
        path.quadTo(mid_x, y1 + amp, nx, y1 - 0.5)
        cx = nx

    # Left saucer lip (soft flared porcelain ear)
    path.cubicTo(x0 - 2.2, y1 - h * 0.14, x0 - 1.8, y0 + h * 0.10, x0 + r * 0.92, y0 + 0.6)
    path.closeSubpath()
    return path


class JuhualiYiseDockRenderer(BasePetDockRenderer):
    """Porcelain bi-color chrysanthemum saucer with swaying stamens & hovering honeybee."""

    style_key = "juhuali_yise"

    def metrics(self) -> DockMetrics:
        return _METRICS

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        t = float(state.anim_time)
        dark = state.is_dark

        # Palette sampled from assets/juhuali/rig_yise/ & app/pets/catalog.py
        ink_pine = qc("#1D3F32") if not dark else qc("#0E221B")
        ink_icon = qc("#1F4334") if not dark else qc("#ECFCF6")
        ink_muted = qc("#4F7668") if not dark else qc("#A8D5CB")
        rim_left = qc("#8CD8EA") if not dark else qc("#3C8C9E")
        rim_left_hi = qc("#C9F1FA") if not dark else qc("#72C4D6")
        rim_mid = qc("#FFF6D2") if not dark else qc("#9FA86C")
        rim_right = qc("#BFE25E") if not dark else qc("#679B38")
        rim_right_hi = qc("#E4F596") if not dark else qc("#9ED158")
        ochre_ink = qc("#8E5408")

        outer_path = _saucer_path(_CORE_RECT, top_amp=2.6, bot_amp=2.0)
        inner_rect = _CORE_RECT.adjusted(3.6, 3.6, -3.6, -3.6)
        inner_path = _saucer_path(inner_rect, top_amp=1.5, bot_amp=1.2)

        # 1. Layered soft pine-tinted shadow (strictly inside 224x74)
        self._draw_saucer_shadow(painter, outer_path, dark)

        # 2. Back botanical foliage (drawn behind the porcelain rim for depth)
        self._draw_right_shoulder_leaves(painter, t, dark, ink_pine)
        self._draw_left_calyx_back(painter, t, dark, ink_pine)

        # 3. Split duotone porcelain rim shell
        rim_grad = QLinearGradient(_CORE_RECT.left() - 2.0, _CORE_RECT.top(), _CORE_RECT.right() + 2.0, _CORE_RECT.bottom())
        rim_grad.setColorAt(0.00, rim_left_hi)
        rim_grad.setColorAt(0.28, rim_left)
        rim_grad.setColorAt(0.46, rim_mid)
        rim_grad.setColorAt(0.68, rim_right_hi)
        rim_grad.setColorAt(1.00, rim_right)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(rim_grad))
        painter.drawPath(outer_path)

        # Bottom-edge curvature shade on rim
        painter.save()
        painter.setClipPath(outer_path)
        rim_shade = QLinearGradient(0.0, _CORE_RECT.top(), 0.0, _CORE_RECT.bottom() + 2.5)
        rim_shade.setColorAt(0.0, qc("#FFFFFF", 85 if not dark else 34))
        rim_shade.setColorAt(0.48, qc("#FFFFFF", 0))
        rim_shade.setColorAt(1.0, qc("#1C4538", 52 if not dark else 95))
        painter.fillRect(_CORE_RECT.adjusted(-4.0, -4.0, 4.0, 4.0), rim_shade)
        painter.restore()

        # 4. Recessed glazed porcelain interior
        porcelain = QLinearGradient(0.0, inner_rect.top(), 0.0, inner_rect.bottom())
        if dark:
            porcelain.setColorAt(0.0, qc("#1E3531", 242))
            porcelain.setColorAt(0.55, qc("#162825", 246))
            porcelain.setColorAt(1.0, qc("#13231F", 248))
        else:
            porcelain.setColorAt(0.0, qc("#FFFFFF", 252))
            porcelain.setColorAt(0.48, qc("#F3FAF8", 250))
            porcelain.setColorAt(1.0, qc("#E3F2EA", 248))
        painter.setBrush(QBrush(porcelain))
        painter.setPen(QPen(qc("#244638", 42) if not dark else qc("#8FDCD6", 55), 0.9))
        painter.drawPath(inner_path)

        # Subtle upper porcelain sheen + tiny pear-skin freckles motif
        painter.save()
        painter.setClipPath(inner_path)
        sheen = QLinearGradient(0.0, inner_rect.top(), 0.0, inner_rect.center().y() + 2.0)
        sheen.setColorAt(0.0, qc("#FFFFFF", 140 if not dark else 24))
        sheen.setColorAt(1.0, qc("#FFFFFF", 0))
        painter.fillRect(inner_rect.adjusted(0.0, -2.0, 0.0, -14.0), sheen)

        # Subtle cool-lime pear spots near bottom-right rim echoing rig_yise body_clean
        spot_col = qc("#94AC54", 46 if not dark else 38)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(spot_col))
        painter.drawEllipse(QPointF(192.0, 52.0), 3.0, 1.8)
        painter.drawEllipse(QPointF(186.2, 54.0), 1.5, 1.1)
        painter.drawEllipse(QPointF(30.5, 52.4), 2.1, 1.3)
        painter.restore()

        # Crisp forest-pine outer ink contour (with subtle dark-mode frost halo)
        if dark:
            duo_pen_grad = QLinearGradient(_CORE_RECT.left(), 0.0, _CORE_RECT.right(), 0.0)
            duo_pen_grad.setColorAt(0.0, qc("#88DCED", 210))
            duo_pen_grad.setColorAt(0.46, qc("#FCE88A", 190))
            duo_pen_grad.setColorAt(1.0, qc("#BCE468", 210))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ink_pine, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(outer_path)
            painter.setPen(QPen(QBrush(duo_pen_grad), 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(outer_path)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ink_pine, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(outer_path)

        # Offset asymmetrical golden stamen clasps at the split duotone seam
        self._draw_seam_clasps(painter, dark, ochre_ink)

        # 5. Main interior: 5 action cushions OR matching clock readout
        if state.show_actions:
            self._draw_buttons(painter, state, dark, ink_icon, ink_pine)
        else:
            track_c = qc("#CBE2DC", 200) if not dark else qc("#2C4B44", 210)
            accent_c = qc("#3DAAC0") if state.is_paused else qc("#7BB42E")
            if state.phase == "stand_alert" or state.active_alert_kind == "stand":
                accent_c = qc("#E59A18")
            elif state.active_alert_kind == "memo":
                accent_c = qc("#289FB8")
            dot_c = qc("#E6BA35", 195)
            draw_clock_mode_layout(
                painter,
                inner_rect,
                state,
                track_color=track_c,
                accent_color=accent_c,
                time_color=ink_icon,
                clock_color=ink_muted,
                dot_color=dot_c,
                ring_size=15.0,
                pad_x=11.0,
                y_offset=0.0,
            )

        # 6. Foreground signature motifs: left bi-color chrysanthemum + swaying stamens
        self._draw_left_chrysanthemum(painter, t, dark, ink_pine, ochre_ink, state.is_dock_hovered)

        # 7. Tiny golden bumblebee peeking on the right shoulder (official lore!)
        self._draw_peeking_bee(painter, t, state)

        # 8. Gentle floating golden pollen & ice-frost sparkles
        self._draw_ambient_sparkles(painter, t, state, dark)

        painter.restore()

    def _draw_saucer_shadow(
        self, painter: QPainter, path: QPainterPath, dark: bool
    ) -> None:
        rgb = (12, 34, 28) if not dark else (4, 14, 12)
        base_a = 28 if not dark else 46
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for dy, alpha, sy in ((2.0, int(base_a * 0.9), 1.02), (3.8, int(base_a * 0.52), 1.04), (5.6, int(base_a * 0.25), 1.06)):
            painter.save()
            painter.translate(0.0, dy)
            painter.translate(_CORE_RECT.center())
            painter.scale(1.0 + (sy - 1.0) * 0.45, sy)
            painter.translate(-_CORE_RECT.center())
            painter.setBrush(QBrush(QColor(rgb[0], rgb[1], rgb[2], alpha)))
            painter.drawPath(path)
            painter.restore()
        painter.restore()

    def _draw_seam_clasps(
        self, painter: QPainter, dark: bool, ochre_ink: QColor
    ) -> None:
        # Asymmetrical offset split at x=102.0 where cyan glaze meets lime glaze
        painter.save()
        # Top clasp: tiny golden chrysanthemum bead flanked by twin white-ice dots
        top_pt = QPointF(102.0, 19.6)
        for dx, col in ((-5.0, "#B8EEF8"), (5.0, "#E4F592")):
            painter.setPen(QPen(qc("#244638", 160) if not dark else qc("#0E221B", 200), 0.85))
            painter.setBrush(QBrush(qc(col)))
            painter.drawEllipse(QPointF(top_pt.x() + dx, top_pt.y() + 0.5), 1.45, 1.45)
        g = QRadialGradient(QPointF(top_pt.x() - 0.8, top_pt.y() - 0.8), 3.8)
        g.setColorAt(0.0, qc("#FFFCE0"))
        g.setColorAt(0.55, qc("#FCE36E"))
        g.setColorAt(1.0, qc("#D8A624"))
        painter.setPen(QPen(ochre_ink, 1.0))
        painter.setBrush(QBrush(g))
        painter.drawEllipse(top_pt, 2.5, 2.2)

        # Bottom micro bead
        bot_pt = QPointF(102.0, 60.6)
        painter.setPen(QPen(ochre_ink, 0.85))
        painter.setBrush(QBrush(qc("#FCE36E")))
        painter.drawEllipse(bot_pt, 1.9, 1.7)
        painter.restore()

    def _draw_buttons(
        self,
        painter: QPainter,
        state: DockState,
        dark: bool,
        ink_icon: QColor,
        ink_pine: QColor,
    ) -> None:
        actions = state.actions
        for idx, base_rect in enumerate(_BUTTON_RECTS):
            spec = actions[idx]
            h = state.hover_amount(idx)
            pressed = state.pressed_index == idx

            # Smooth hover lift & tactile press compression
            lift_y = -2.0 * h + (1.2 if pressed else 0.0)
            scale = 1.0 + 0.03 * h - (0.075 if pressed else 0.0)

            cx, cy = base_rect.center().x(), base_rect.center().y() + lift_y
            bw, bh = base_rect.width() * scale, base_rect.height() * scale
            rect = QRectF(cx - bw * 0.5, cy - bh * 0.5, bw, bh)

            # Bi-color glow zone echoing her cyan-to-lime rim
            if idx < 2:
                glow_hex = "#7AD4EB"
                hover_border = "#2E8AA0" if not dark else "#88E2F4"
            elif idx == 2:
                glow_hex = "#FCE068"
                hover_border = "#C29216" if not dark else "#FCE36E"
            else:
                glow_hex = "#BCE65C"
                hover_border = "#5A9824" if not dark else "#C8EC72"

            if h > 0.02 and not pressed:
                glow_r = rect.width() * 0.86
                gg = QRadialGradient(QPointF(cx, cy), glow_r)
                gg.setColorAt(0.0, qc(glow_hex, int(115 * h)))
                gg.setColorAt(0.6, qc(glow_hex, int(42 * h)))
                gg.setColorAt(1.0, qc(glow_hex, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(gg))
                painter.drawEllipse(QPointF(cx, cy), glow_r, glow_r * 0.92)

            # Distinct jewel/cushion fill for Slot 0 (Running vs Paused/Break/Exercising)
            is_slot0 = idx == 0
            is_pause_state = state.phase == "paused" or (state.is_paused and state.phase != "exercising")
            is_ex_paused = state.phase == "exercising" and state.exercise_paused

            if is_slot0 and (is_pause_state or is_ex_paused):
                top_c = qc("#E0F6FB") if not dark else qc("#265868")
                bot_c = qc("#AEE2F0") if not dark else qc("#1D4350")
                bdr_c = qc("#3F9AB0", 210) if not dark else qc("#7ED4EA", 220)
                icon_c = qc("#1B5868") if not dark else qc("#E6FAFF")
            elif is_slot0 and state.phase in ("breaking", "away_resting"):
                top_c = qc("#D6FBE8") if not dark else qc("#1F5A48")
                bot_c = qc("#92E5BD") if not dark else qc("#164336")
                bdr_c = qc("#188F68", 210) if not dark else qc("#6EE7B7", 220)
                icon_c = qc("#0E4A36") if not dark else qc("#ECFDF5")
            elif is_slot0 and state.phase == "exercising":
                top_c = qc("#DFF5FC") if not dark else qc("#205264")
                bot_c = qc("#B2E2F2") if not dark else qc("#173D4A")
                bdr_c = qc("#2B89A6", 200) if not dark else qc("#7DD3FC", 215)
                icon_c = qc("#164E63") if not dark else qc("#E0F2FE")
            elif is_slot0:
                # Active running pear-lime jewel cushion!
                top_c = qc("#F0FBC6") if not dark else qc("#496828")
                bot_c = qc("#C9EA70") if not dark else qc("#354E1C")
                bdr_c = qc("#6BA02E", 205) if not dark else qc("#BBE664", 215)
                icon_c = qc("#1F4628") if not dark else qc("#F4FCE6")
            else:
                # Concave porcelain cushion wells
                if dark:
                    base_top = qc("#233E39", 215)
                    base_bot = qc("#1B302C", 225)
                    top_c = mix_color(base_top, qc(glow_hex), h * 0.24)
                    bot_c = mix_color(base_bot, qc(glow_hex), h * 0.16)
                    bdr_c = mix_color(qc("#5D8E84", 105), qc(hover_border), h)
                    icon_c = mix_color(ink_icon, qc("#FFFFFF"), h * 0.22)
                else:
                    base_top = qc("#FFFFFF", 232)
                    base_bot = qc("#EBF5F1", 232)
                    top_c = mix_color(base_top, lighten(glow_hex, 0.55), h * 0.65)
                    bot_c = mix_color(base_bot, lighten(glow_hex, 0.30), h * 0.55)
                    bdr_c = mix_color(qc("#9AC0B8", 120), qc(hover_border), h)
                    icon_c = mix_color(ink_icon, darken(hover_border, 0.35), h * 0.35)

            if pressed:
                top_c = darken(top_c, 0.08)
                bot_c = darken(bot_c, 0.10)

            well_grad = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
            well_grad.setColorAt(0.0, top_c)
            well_grad.setColorAt(1.0, bot_c)

            # Soft recessed well shadow
            if not pressed:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(ink_pine, 20 if not dark else 45)))
                painter.drawRoundedRect(rect.translated(0.0, 1.1), 9.0, 9.0)

            painter.setBrush(QBrush(well_grad))
            painter.setPen(QPen(bdr_c, 1.15 + 0.35 * h))
            painter.drawRoundedRect(rect, 9.0, 9.0)

            # Top porcelain specular arc inside each cushion
            spec_rect = rect.adjusted(3.2, 1.5, -3.2, -rect.height() * 0.56)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", (155 if not dark else 36) if not pressed else 40)))
            painter.drawRoundedRect(spec_rect, 4.5, 4.5)

            # Crisp centered Lucide vector icon
            icon_s = 15.2 * scale
            icon_rect = QRectF(cx - icon_s * 0.5, cy - icon_s * 0.5, icon_s, icon_s)
            sh_c = qc("#FFFFFF", 145) if not dark else qc("#071512", 120)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                icon_c,
                stroke_width=1.92,
                shadow_color=sh_c,
                shadow_offset_y=0.75,
            )

            # Tiny active status jewel dot on slot 0
            if is_slot0:
                dot_x = rect.right() - 4.4
                dot_y = rect.top() + 4.4
                if is_pause_state or is_ex_paused:
                    dot_fill = qc("#FCE36E")
                    dot_rim = qc("#9E680C", 200)
                elif state.phase in ("breaking", "away_resting"):
                    dot_fill = qc("#6EE7B7")
                    dot_rim = qc("#065F46", 190)
                else:
                    dot_fill = qc("#FFFFFF")
                    dot_rim = qc("#4F8624", 190)
                painter.setPen(QPen(dot_rim, 0.75))
                painter.setBrush(QBrush(dot_fill))
                painter.drawEllipse(QPointF(dot_x, dot_y), 1.9, 1.9)

            # Floating 4-point pollen glint above hovered cushion
            if h > 0.25:
                sp_r = 3.2 * h
                sp_y = rect.top() - 2.2 - 1.2 * h
                draw_four_point_sparkle(
                    painter,
                    QPointF(rect.right() - 2.5, sp_y),
                    sp_r,
                    qc("#FCE36E", int(245 * h)),
                    rotation_deg=12.0 + math.sin(state.anim_time * 4.2 + idx) * 10.0,
                    stroke_color=qc("#A66C10", int(150 * h)),
                    stroke_w=0.55,
                )

    def _draw_left_calyx_back(
        self, painter: QPainter, t: float, dark: bool, ink_pine: QColor
    ) -> None:
        sway = math.sin(t * 1.9) * 2.5
        leaf_fill = qc("#638C7F") if not dark else qc("#3C6258")
        vein = qc("#C9E3DA", 150)
        base = QPointF(21.4, 24.4)
        draw_simple_leaf(painter, base, 16.5, 4.6, 160.0 + sway, leaf_fill, vein, ink_pine, 1.3)
        draw_simple_leaf(painter, QPointF(23.2, 20.6), 14.2, 4.0, -138.0 + sway * 0.7, qc("#50786D") if not dark else qc("#2E4F46"), vein, ink_pine, 1.25)

    def _draw_right_shoulder_leaves(
        self, painter: QPainter, t: float, dark: bool, ink_pine: QColor
    ) -> None:
        sway = math.sin(t * 1.7 + 1.1) * 2.8
        base = QPointF(199.0, 28.0)
        # Upper arched sage-mint blade
        draw_simple_leaf(painter, base, 17.5, 4.4, -20.0 + sway, qc("#7CB8A6") if not dark else qc("#42796B"), qc("#E2F5EE", 155), ink_pine, 1.3)
        # Lower soft eucalyptus blade
        draw_simple_leaf(painter, QPointF(199.5, 32.5), 14.5, 3.9, 26.0 + sway * 0.65, qc("#5B8E82") if not dark else qc("#315B52"), qc("#CBE5DD", 145), ink_pine, 1.25)
        # Curled glacier ice-cyan accent petal draped onto right shoulder corner
        painter.save()
        painter.translate(197.5, 23.0)
        painter.rotate(18.0 + sway * 0.5)
        pet = QPainterPath()
        pet.moveTo(0.0, 0.0)
        pet.cubicTo(4.0, -5.0, 12.5, -4.0, 14.0, 1.5)
        pet.cubicTo(11.5, 4.8, 4.0, 4.0, 0.0, 0.0)
        pg = QLinearGradient(0.0, -4.0, 14.0, 3.0)
        pg.setColorAt(0.0, qc("#EFFBFE"))
        pg.setColorAt(0.55, qc("#B8ECF7"))
        pg.setColorAt(1.0, qc("#86D4E8"))
        painter.setBrush(QBrush(pg))
        painter.setPen(QPen(ink_pine, 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(pet)
        painter.restore()

    def _draw_left_chrysanthemum(
        self,
        painter: QPainter,
        t: float,
        dark: bool,
        ink_pine: QColor,
        ochre_ink: QColor,
        dock_hovered: bool,
    ) -> None:
        center = QPointF(20.4, 20.4)
        sway = math.sin(t * 2.1) * (3.6 if dock_hovered else 2.2)

        painter.save()
        painter.translate(center)
        painter.rotate(sway)
        painter.scale(0.94, 0.94)

        # Swaying twin golden stamen antennae (faithful miniature of rig_yise/stamen.png!)
        for sx, tip_x, tip_y, ang_bias in ((-1.0, -5.5, -13.5, -18.0), (1.0, 5.2, -12.6, 22.0)):
            wob = math.sin(t * 2.8 + (0.0 if sx < 0 else 1.2)) * 1.4
            stem = QPainterPath()
            stem.moveTo(sx * 1.2, -2.0)
            stem.quadTo(sx * 2.2 + wob * 0.4, -7.8, tip_x + wob, tip_y)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ochre_ink, 3.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(stem)
            painter.setPen(QPen(qc("#FCE36E"), 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(stem)

            # Iconic flat fan/T-shaped golden anther crown
            painter.save()
            painter.translate(tip_x + wob, tip_y)
            painter.rotate(ang_bias + wob * 3.0)
            anther = QPainterPath()
            anther.moveTo(-3.2, -0.8)
            anther.quadTo(0.0, -2.6, 3.2, -0.8)
            anther.quadTo(1.6, 1.3, 0.0, 1.5)
            anther.quadTo(-1.6, 1.3, -3.2, -0.8)
            anther.closeSubpath()
            painter.setPen(QPen(ochre_ink, 0.95))
            painter.setBrush(QBrush(qc("#FFF898")))
            painter.drawPath(anther)
            painter.restore()

        # White chrysanthemum rounded petals (outer rosette)
        white_petals = (
            (-146.0, 10.6, 4.9),
            (-98.0, 9.8, 4.6),
            (-32.0, 10.2, 4.6),
            (38.0, 10.8, 4.9),
            (108.0, 9.6, 4.5),
            (164.0, 10.2, 4.6),
        )
        for ang, plen, pwid in white_petals:
            painter.save()
            painter.rotate(ang)
            pp = QPainterPath()
            pp.moveTo(0.0, 0.0)
            pp.cubicTo(plen * 0.30, -pwid, plen * 0.88, -pwid * 0.92, plen, -pwid * 0.14)
            pp.quadTo(plen + 1.2, 0.0, plen * 0.96, pwid * 0.28)
            pp.cubicTo(plen * 0.82, pwid * 0.92, plen * 0.26, pwid * 0.92, 0.0, 0.0)
            pg = QLinearGradient(0.0, 0.0, plen, 0.0)
            pg.setColorAt(0.0, qc("#DCEBE8"))
            pg.setColorAt(0.38, qc("#FFFFFF"))
            pg.setColorAt(1.0, qc("#F0F8F6"))
            painter.setBrush(QBrush(pg))
            painter.setPen(QPen(ink_pine, 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(pp)
            painter.restore()

        # Signature glacier ice-cyan ribbon accent petals layered over white!
        for ang, plen, pwid in ((-122.0, 11.4, 2.7), (8.0, 11.2, 2.8), (138.0, 9.8, 2.5)):
            painter.save()
            painter.rotate(ang)
            rp = QPainterPath()
            rp.moveTo(1.2, 0.0)
            rp.cubicTo(plen * 0.42, -pwid * 1.15, plen * 0.88, -pwid * 0.72, plen, pwid * 0.52)
            rp.cubicTo(plen * 0.74, pwid * 0.92, plen * 0.30, pwid * 0.50, 1.2, 0.0)
            rg = QLinearGradient(0.0, 0.0, plen, 0.0)
            rg.setColorAt(0.0, qc("#96DDEC"))
            rg.setColorAt(0.55, qc("#C8F1FA"))
            rg.setColorAt(1.0, qc("#F0FBFE"))
            painter.setBrush(QBrush(rg))
            painter.setPen(QPen(ink_pine, 1.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(rp)
            painter.restore()

        # Sunny lemon-gold stamen cup core
        core_g = QRadialGradient(QPointF(-1.2, -1.2), 5.6)
        core_g.setColorAt(0.0, qc("#FFFDB0"))
        core_g.setColorAt(0.60, qc("#FCE36E"))
        core_g.setColorAt(1.0, qc("#D8AA28"))
        painter.setBrush(QBrush(core_g))
        painter.setPen(QPen(ochre_ink, 1.15))
        painter.drawEllipse(QPointF(0.0, 0.0), 4.7, 4.3)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFFFFF", 180 if not dark else 140)))
        painter.drawEllipse(QPointF(-1.4, -1.3), 1.5, 1.1)

        painter.restore()

    def _draw_peeking_bee(self, painter: QPainter, t: float, state: DockState) -> None:
        """Tiny animated golden bumblebee hovering by the right shoulder (official lore!)."""
        lively = 1.32 if state.is_dock_hovered or state.hover_index >= 3 else 1.0
        bx = 202.0 + math.sin(t * 2.3) * 1.4 * lively - (1.6 if state.hover_index >= 3 else 0.0)
        by = 17.8 + math.sin(t * 3.6 + 0.5) * 1.35 * lively - (0.45 if state.is_dock_hovered else 0.0)
        tilt = math.cos(t * 2.3) * 5.0 - (5.0 if state.hover_index >= 0 else 0.0)

        painter.save()
        painter.translate(bx, by)
        painter.rotate(tilt)
        # Facing left toward her chrysanthemum petals!
        painter.scale(-0.72, 0.72)

        flap = math.sin(t * (26.0 * lively)) * 18.0
        for wx, wy, ang in ((-1.8, -5.6, -20.0 + flap), (2.0, -5.6, 16.0 - flap)):
            painter.save()
            painter.translate(wx, wy)
            painter.rotate(ang)
            painter.setPen(QPen(qc("#7EBCD9", 205), 1.0))
            painter.setBrush(QBrush(qc("#EAF8FF", 215)))
            painter.drawEllipse(QPointF(0.0, -4.0), 3.7, 5.2)
            painter.restore()

        body = QRectF(-8.6, -5.6, 17.2, 11.2)
        painter.setPen(Qt.PenStyle.NoPen)
        bg = QLinearGradient(0.0, -5.6, 0.0, 5.6)
        bg.setColorAt(0.0, qc("#FEF08A"))
        bg.setColorAt(1.0, qc("#F6C424"))
        painter.setBrush(QBrush(bg))
        painter.drawEllipse(body)

        clip = QPainterPath()
        clip.addEllipse(body)
        painter.save()
        painter.setClipPath(clip)
        painter.setBrush(QBrush(qc("#4C2612")))
        painter.drawRect(QRectF(-4.4, -7.0, 3.0, 14.0))
        painter.drawRect(QRectF(0.8, -7.0, 2.8, 14.0))
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qc("#4C2612"), 1.55))
        painter.drawEllipse(body)

        # Tiny eye + rosy cheek
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#2D180A")))
        painter.drawEllipse(QPointF(5.5, -1.2), 1.35, 1.35)
        painter.setBrush(QBrush(qc("#FB7185", 190)))
        painter.drawEllipse(QPointF(5.3, 1.7), 1.6, 1.05)

        painter.restore()

    def _draw_ambient_sparkles(
        self, painter: QPainter, t: float, state: DockState, dark: bool
    ) -> None:
        motes = (
            (58.0, 11.5, 2.7, "#FCE36E", 0.0, 2.0),
            (154.0, 10.8, 2.5, "#A6E4F4", 1.7, 1.8),
            (182.0, 64.5, 2.2, "#FCE36E", 3.1, 1.6),
            (46.0, 64.8, 2.1, "#B8EEF8", 4.4, 1.4),
        )
        for mx, my, mr, hx, ph, spd in motes:
            pulse = 0.55 + 0.45 * math.sin(t * spd + ph)
            dy = math.sin(t * (spd * 0.72) + ph) * 1.4
            col = qc(hx, int((155 if not dark else 195) * pulse + 30))
            st_c = qc("#8E5408", int(95 * pulse)) if hx == "#FCE36E" else qc("#2C788C", int(85 * pulse))
            draw_four_point_sparkle(
                painter,
                QPointF(mx, my + dy),
                mr * (0.72 + 0.28 * pulse),
                col,
                rotation_deg=math.sin(t * 1.2 + ph) * 14.0,
                stroke_color=st_c,
                stroke_w=0.45,
            )
            if state.is_dock_hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc("#FFFFFF", int(130 * pulse))))
                painter.drawEllipse(QPointF(mx, my + dy), 0.75, 0.75)
