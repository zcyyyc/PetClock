"""Bespoke autumn bamboo-cedar & maple dock renderer for 软萌小熊猫 (`red_panda`).

Visual concept:
    Replaces the generic capsule with a hand-carved honey-cedar / bamboo plank
    echoing the plush red panda's warm cinnamon-rust fur, dark espresso belly,
    cream-latte muzzle, striped bushy tail, and fluttering autumn maple leaves.
    Includes twine-tied bamboo shoulder collars, a softly swishing striped tail
    curl peeking around the right end, three sculpted 5-lobed palmate maple
    leaves swaying in the autumn breeze, warm parchment button wells with crisp
    chocolate-espresso icons, and glowing maple-ember hover feedback.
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
    draw_soft_shadow,
    draw_wood_grain_lines,
    lighten,
    mix_color,
    qc,
)

_CANVAS_W = 228
_CANVAS_H = 74
_CORE_RECT = QRectF(20.0, 18.0, 180.0, 38.0)
_BTN_RECTS = centered_button_rects(_CORE_RECT, count=5, btn_size=28.0, gap=4.5, y_offset=0.0)
_METRICS = DockMetrics(
    canvas_width=_CANVAS_W,
    canvas_height=_CANVAS_H,
    core_rect=_CORE_RECT,
    button_rects=_BTN_RECTS,
    anchor_gap=3,
)


def _plank_path(rect: QRectF, radius: float = 9.0) -> QPainterPath:
    """Create a subtly organic carved bamboo-cedar plank silhouette."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    r = radius
    mid_x = (x0 + x1) * 0.5
    arch = 1.6  # gentle warm crown along the top edge
    path = QPainterPath()
    path.moveTo(x0 + r, y0 + 0.6)
    path.quadTo(mid_x, y0 - arch, x1 - r, y0 + 0.6)
    path.quadTo(x1, y0 + 0.9, x1, y0 + r)
    path.lineTo(x1, y1 - r)
    path.quadTo(x1, y1, x1 - r, y1)
    path.quadTo(mid_x, y1 + 0.8, x0 + r, y1)
    path.quadTo(x0, y1, x0, y1 - r)
    path.lineTo(x0, y0 + r)
    path.quadTo(x0, y0 + 0.9, x0 + r, y0 + 0.6)
    path.closeSubpath()
    return path


def _maple_leaf_path(size: float) -> QPainterPath:
    """Return a sculpted 5-lobed palmate autumn maple leaf centered near (0, -size*0.2)."""
    s = size
    pts = [
        (0.0, 0.28 * s),       # base stem junction
        (-0.22 * s, 0.34 * s),
        (-0.56 * s, 0.42 * s), # lower-left lobe tip
        (-0.46 * s, 0.16 * s),
        (-0.62 * s, 0.08 * s), # lower-left side tooth
        (-0.36 * s, -0.02 * s),
        (-0.92 * s, -0.14 * s),# mid-left lobe tip
        (-0.62 * s, -0.32 * s),
        (-0.76 * s, -0.46 * s),# mid-left sub-tooth
        (-0.36 * s, -0.34 * s),
        (-0.42 * s, -0.66 * s),# upper-left shoulder tooth
        (-0.20 * s, -0.58 * s),
        (0.0, -1.00 * s),      # central peak tip
        (0.20 * s, -0.58 * s),
        (0.42 * s, -0.66 * s),
        (0.36 * s, -0.34 * s),
        (0.76 * s, -0.46 * s),
        (0.62 * s, -0.32 * s),
        (0.92 * s, -0.14 * s), # mid-right lobe tip
        (0.36 * s, -0.02 * s),
        (0.62 * s, 0.08 * s),
        (0.46 * s, 0.16 * s),
        (0.56 * s, 0.42 * s),  # lower-right lobe tip
        (0.22 * s, 0.34 * s),
    ]
    path = QPainterPath()
    path.moveTo(pts[0][0], pts[0][1])
    for x, y in pts[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def _draw_maple_leaf(
    painter: QPainter,
    anchor: QPointF,
    size: float,
    angle_deg: float,
    tip_color: QColor,
    base_color: QColor,
    outline_color: QColor,
    vein_color: QColor,
    shadow_alpha: int = 36,
) -> None:
    """Paint a rich layered autumn maple leaf with veins, highlight, and stem."""
    painter.save()
    painter.translate(anchor)
    painter.rotate(angle_deg)

    leaf = _maple_leaf_path(size)

    # Soft warm shadow offset underneath the leaf
    if shadow_alpha > 0:
        painter.save()
        painter.translate(0.6, 1.5)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(58, 26, 12, shadow_alpha)))
        painter.drawPath(leaf)
        painter.restore()

    # Tiny curved woody stem
    stem = QPainterPath()
    stem.moveTo(0.0, 0.22 * size)
    stem.quadTo(-0.08 * size, 0.56 * size, 0.06 * size, 0.78 * size)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(outline_color, max(1.0, size * 0.10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawPath(stem)

    # Warm radial gradient from golden base to crimson-rust tips
    grad = QRadialGradient(QPointF(0.0, -0.05 * size), size * 1.05)
    grad.setColorAt(0.0, base_color)
    grad.setColorAt(0.62, mix_color(base_color, tip_color, 0.55))
    grad.setColorAt(1.0, tip_color)
    painter.setBrush(QBrush(grad))
    painter.setPen(
        QPen(
            outline_color,
            max(0.95, min(1.35, size * 0.10)),
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
    painter.drawPath(leaf)

    # Crisp radial veins
    painter.setPen(QPen(vein_color, max(0.65, size * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(0.0, 0.20 * size), QPointF(0.0, -0.76 * size))
    painter.drawLine(QPointF(0.0, 0.06 * size), QPointF(-0.68 * size, -0.14 * size))
    painter.drawLine(QPointF(0.0, 0.06 * size), QPointF(0.68 * size, -0.14 * size))
    painter.drawLine(QPointF(0.0, 0.16 * size), QPointF(-0.40 * size, 0.30 * size))
    painter.drawLine(QPointF(0.0, 0.16 * size), QPointF(0.40 * size, 0.30 * size))

    # Subtle glossy sunlit rib on upper lobe
    painter.setPen(QPen(QColor(255, 240, 200, 95), max(0.6, size * 0.05), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(-0.08 * size, -0.18 * size), QPointF(-0.04 * size, -0.62 * size))

    painter.restore()


class RedPandaDockRenderer(BasePetDockRenderer):
    """Autumn bamboo-cedar plank dock with striped tail curl and maple leaves."""

    style_key: str = "red_panda"

    def metrics(self) -> DockMetrics:
        return _METRICS

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t = state.anim_time
        is_dark = state.is_dark
        is_sleepy = state.is_paused or state.is_resting

        # Calm slow breeze when paused/resting; lively gentle rustle otherwise
        breeze_spd = 0.95 if is_sleepy else 1.75
        tail_sway_deg = (
            math.sin(t * (0.9 if is_sleepy else 2.05)) * (2.0 if is_sleepy else 3.8)
            + (3.0 if is_sleepy else 0.0)
        )
        leaf_sway_a = math.sin(t * breeze_spd) * (1.8 if is_sleepy else 3.6)
        leaf_sway_b = math.sin(t * breeze_spd + 1.9) * (1.6 if is_sleepy else 3.0)
        leaf_sway_c = math.sin(t * breeze_spd + 3.7) * (1.5 if is_sleepy else 2.8)

        # Authentic palette pulled from assets/pets/red_panda/{idle,sleepy_rest,leafroll_a}.png
        if is_dark:
            ink = qc("#2B160C")
            outline = qc("#A65E32")
            wood_top = qc("#6B3D24")
            wood_mid = qc("#4F2B18")
            wood_bot = qc("#3B1E10")
            lip_color = qc("#29140A")
            grain_col = qc("#8C5432", 70)
            joint_hi = qc("#C67C46", 90)
            twine_main = qc("#C99E6B")
            twine_dark = qc("#7C5832")
            well_top = qc("#5F3620")
            well_bot = qc("#472615")
            well_border = qc("#915734", 165)
            icon_col = qc("#F9EBDA")
            icon_shadow = qc("#1E0D06", 150)
            ember_col = qc("#FF9A3C")
            shadow_rgb = (18, 8, 4)
            shadow_alpha = 52
            muted_text = qc("#DEC0A2")
            clock_ring_track = qc("#8B5737", 115)
        else:
            ink = qc("#4A2918")
            outline = qc("#5C331E")
            wood_top = qc("#EDC99A")
            wood_mid = qc("#DA9F64")
            wood_bot = qc("#C27F44")
            lip_color = qc("#975B2C")
            grain_col = qc("#8C4F23", 58)
            joint_hi = qc("#FFF2D8", 125)
            twine_main = qc("#E5CAA0")
            twine_dark = qc("#8B6239")
            well_top = qc("#FDF7EB")
            well_bot = qc("#EFE0C4")
            well_border = qc("#B57B48", 145)
            icon_col = qc("#482615")
            icon_shadow = qc("#FFFFFF", 140)
            ember_col = qc("#E45D24")
            shadow_rgb = (78, 38, 16)
            shadow_alpha = 32
            muted_text = qc("#744429")
            clock_ring_track = qc("#B87F4D", 95)

        core = _CORE_RECT
        lip_rect = core.translated(0.0, 2.8)
        plank = _plank_path(core, radius=9.2)
        lip_path = _plank_path(lip_rect, radius=9.2)

        # 1. Soft warm layered cinnamon-espresso shadow (zero cold gray!)
        draw_soft_shadow(
            painter,
            lip_rect.adjusted(2.0, 0.0, -2.0, 0.5),
            radius=9.5,
            color_rgb=shadow_rgb,
            base_alpha=shadow_alpha,
            offset_y=2.2,
            layers=3,
            spread_step=1.7,
        )

        # 2. Fluffy striped red-panda tail peeking around the RIGHT end (behind plank lip)
        self._draw_striped_tail(painter, core, tail_sway_deg, is_dark, outline)

        # 3. Secondary golden-amber maple leaf tucked gracefully at the lower-left edge
        _draw_maple_leaf(
            painter,
            QPointF(core.left() - 1.5, core.bottom() - 5.5),
            size=9.8,
            angle_deg=-124.0 + leaf_sway_b,
            tip_color=qc("#C8521E"),
            base_color=qc("#F5B946"),
            outline_color=qc("#5E2510") if not is_dark else qc("#2C1208"),
            vein_color=qc("#7E3216", 155),
            shadow_alpha=30,
        )

        # 4. 3D carved cedar plank lower thickness lip
        painter.setPen(QPen(outline, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(lip_color))
        painter.drawPath(lip_path)

        # 5. Main honey-bamboo / cedarwood plank body
        wood_grad = QLinearGradient(core.left(), core.top(), core.left(), core.bottom())
        wood_grad.setColorAt(0.0, wood_top)
        wood_grad.setColorAt(0.48, wood_mid)
        wood_grad.setColorAt(1.0, wood_bot)
        painter.setBrush(QBrush(wood_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(plank)

        # Subtle wood grain waves clipped strictly to plank
        draw_wood_grain_lines(painter, core.adjusted(3.0, 2.0, -3.0, -2.0), grain_col, count=4, phase=0.4)

        # Inner top specular bevel & bottom warm shadow groove
        painter.save()
        painter.setClipPath(plank)
        top_hi = QLinearGradient(core.left(), core.top(), core.left(), core.top() + 8.5)
        top_hi.setColorAt(0.0, qc("#FFF8E7", 75 if not is_dark else 36))
        top_hi.setColorAt(1.0, qc("#FFF8E7", 0))
        painter.fillRect(QRectF(core.left(), core.top() - 2.0, core.width(), 10.5), QBrush(top_hi))

        bot_sh = QLinearGradient(core.left(), core.bottom() - 7.0, core.left(), core.bottom())
        bot_sh.setColorAt(0.0, qc("#5B2B12", 0))
        bot_sh.setColorAt(1.0, qc("#5B2B12", 52 if not is_dark else 80))
        painter.fillRect(QRectF(core.left(), core.bottom() - 7.0, core.width(), 9.0), QBrush(bot_sh))

        # Carved vertical bamboo node ridges near left/right shoulders + faint center seam
        for nx in (core.left() + 8.0, core.right() - 8.0):
            painter.setPen(QPen(joint_hi, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(nx - 1.1, core.top() + 2.0), QPointF(nx - 1.1, core.bottom() - 2.0))
            painter.setPen(QPen(mix_color(outline, wood_bot, 0.35), 1.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(nx, core.top() + 1.5), QPointF(nx, core.bottom() - 1.5))

        # Double-wrapped rustic hemp twine lashings at left and right ends
        for tx in (core.left() + 5.2, core.right() - 5.2):
            self._draw_twine_wrap(painter, tx, core.top() - 1.0, core.bottom() + 1.5, twine_main, twine_dark, outline)

        # Warm autumn sleep glow border tint when paused/resting
        if is_sleepy:
            sleep_grad = QLinearGradient(core.left(), core.top(), core.right(), core.top())
            sleep_grad.setColorAt(0.0, qc("#F6AA36", 0))
            sleep_grad.setColorAt(0.5, qc("#F6AA36", 46 if not is_dark else 58))
            sleep_grad.setColorAt(1.0, qc("#F6AA36", 0))
            painter.fillRect(core.adjusted(0, 0, 0, 0), QBrush(sleep_grad))
        painter.restore()

        # Crisp harmonious chocolate-espresso outer ink border
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                mix_color(outline, qc("#E9963A"), 0.35) if is_sleepy else outline,
                1.5,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(plank)

        # Tiny mossy olive felt pip accent peeking subtly between twine & buttons (echoes sleepy_rest.png cushion!)
        if is_sleepy:
            for mx in (core.left() + 11.2, core.right() - 11.2):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc("#7A894D", 210)))
                painter.drawEllipse(QPointF(mx, core.center().y()), 1.4, 2.2)

        # 6. Action icons mode OR matching carved-wood clock mode
        if state.show_actions:
            self._draw_action_buttons(
                painter,
                state,
                is_dark,
                well_top,
                well_bot,
                well_border,
                icon_col,
                icon_shadow,
                ember_col,
            )
        else:
            dial_rect = core.adjusted(12.0, 5.0, -12.0, -5.0)
            dial_grad = QLinearGradient(dial_rect.left(), dial_rect.top(), dial_rect.left(), dial_rect.bottom())
            dial_grad.setColorAt(0.0, well_top)
            dial_grad.setColorAt(1.0, well_bot)
            painter.setBrush(QBrush(dial_grad))
            painter.setPen(QPen(well_border, 1.0))
            painter.drawRoundedRect(dial_rect, 6.5, 6.5)

            alert_accent = qc("#F05436") if state.phase == "stand_alert" else (
                qc("#F09D2E") if is_sleepy else ember_col
            )
            draw_clock_mode_layout(
                painter,
                dial_rect,
                state,
                track_color=clock_ring_track,
                accent_color=alert_accent,
                time_color=icon_col,
                clock_color=muted_text,
                dot_color=mix_color(ember_col, muted_text, 0.45),
                ring_size=14.5,
                pad_x=9.0,
            )

        # 7. Foreground sculpted crimson-orange & burnt-orange autumn maple leaves!
        # Hero top-left crimson maple leaf (matches leafroll_a.png!)
        _draw_maple_leaf(
            painter,
            QPointF(core.left() + 6.0, core.top() + 1.5),
            size=12.6,
            angle_deg=-26.0 + leaf_sway_a,
            tip_color=qc("#BA381A"),
            base_color=qc("#F08A2D"),
            outline_color=qc("#5C2111") if not is_dark else qc("#2C1007"),
            vein_color=qc("#752612", 165),
            shadow_alpha=42,
        )
        # Playful top-right russet-orange maple leaf perched near tail shoulder
        _draw_maple_leaf(
            painter,
            QPointF(core.right() - 10.0, core.top() + 0.5),
            size=9.2,
            angle_deg=32.0 + leaf_sway_c,
            tip_color=qc("#C94A22"),
            base_color=qc("#F4A842"),
            outline_color=qc("#5C2111") if not is_dark else qc("#2C1007"),
            vein_color=qc("#7A2B14", 155),
            shadow_alpha=32,
        )

        # 8. Delicate warm autumn amber breeze sparkles drifting above the plank
        self._draw_autumn_sparkles(painter, core, t, is_sleepy, is_dark)

        painter.restore()

    def _draw_striped_tail(
        self,
        painter: QPainter,
        core: QRectF,
        sway_deg: float,
        is_dark: bool,
        outline: QColor,
    ) -> None:
        """Draw the plush fluffy striped red-panda tail curling up on the right edge."""
        painter.save()
        pivot = QPointF(core.right() - 4.0, core.center().y() + 6.0)
        painter.translate(pivot)
        painter.rotate(sway_deg)

        # Tail silhouette: plump curving brush tucked deep behind the right end
        tail = QPainterPath()
        tail.moveTo(-6.0, -7.0)
        tail.cubicTo(4.0, -14.0, 17.5, -16.8, 24.5, -11.2)
        tail.cubicTo(29.0, -7.4, 28.4, 1.5, 22.8, 5.4)
        tail.cubicTo(16.0, 10.2, 4.5, 9.6, -6.0, 5.5)
        tail.closeSubpath()

        # Soft tail shadow
        painter.save()
        painter.translate(0.5, 2.2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(68, 30, 14, 34 if not is_dark else 58)))
        painter.drawPath(tail)
        painter.restore()

        # Base cinnamon-rust plush fur gradient
        fur_grad = QLinearGradient(-2.0, -14.0, 24.0, 8.0)
        fur_grad.setColorAt(0.0, qc("#DE8144") if not is_dark else qc("#BE632F"))
        fur_grad.setColorAt(0.62, qc("#BF5E27") if not is_dark else qc("#90421B"))
        fur_grad.setColorAt(1.0, qc("#9B451A") if not is_dark else qc("#6C2D12"))
        painter.setBrush(QBrush(fur_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(tail)

        # Alternating dark chocolate-espresso curved rings clipped inside the tail
        painter.save()
        painter.setClipPath(tail)
        stripe_col = qc("#4A2817") if not is_dark else qc("#2B140A")
        painter.setBrush(QBrush(stripe_col))
        for cx, rx, ry, rot in (
            (3.2, 2.5, 14.0, 14.0),
            (10.6, 2.7, 14.5, 19.0),
            (18.0, 2.8, 13.5, 24.0),
            (25.2, 4.2, 12.0, 28.0),
        ):
            painter.save()
            painter.translate(cx, -2.8)
            painter.rotate(rot)
            painter.drawEllipse(QPointF(0.0, 0.0), rx, ry)
            painter.restore()

        # Warm fluffy rim highlight along upper curve
        hi = QPainterPath()
        hi.moveTo(-1.0, -7.2)
        hi.cubicTo(7.5, -13.2, 17.5, -14.2, 23.0, -9.8)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qc("#FFE4C2", 105 if not is_dark else 64), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(hi)
        painter.restore()

        # Warm espresso fur outline
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(outline, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(tail)
        painter.restore()

    @staticmethod
    def _draw_twine_wrap(
        painter: QPainter,
        cx: float,
        y0: float,
        y1: float,
        main_col: QColor,
        dark_col: QColor,
        outline: QColor,
    ) -> None:
        """Draw crisp crossed hemp twine bands lashing the bamboo plank ends."""
        for dx in (-1.55, 1.35):
            r = QRectF(cx + dx - 1.15, y0, 2.3, y1 - y0)
            painter.setBrush(QBrush(main_col))
            painter.setPen(QPen(dark_col, 0.65))
            painter.drawRoundedRect(r, 1.1, 1.1)
        # Small center tie shadow bead
        painter.setBrush(QBrush(mix_color(main_col, dark_col, 0.25)))
        painter.setPen(QPen(outline, 0.6))
        painter.drawEllipse(QPointF(cx, (y0 + y1) * 0.5), 1.85, 1.55)

    def _draw_action_buttons(
        self,
        painter: QPainter,
        state: DockState,
        is_dark: bool,
        well_top: QColor,
        well_bot: QColor,
        well_border: QColor,
        icon_col: QColor,
        icon_shadow: QColor,
        ember_col: QColor,
    ) -> None:
        actions = state.actions
        for idx, (rect, spec) in enumerate(zip(_BTN_RECTS, actions)):
            hover = state.hover_amount(idx)
            pressed = state.pressed_index == idx
            is_pause_slot = idx == 0 and (state.is_paused or state.is_resting or state.exercise_paused)

            lift_y = (1.15 if pressed else 0.0) - hover * 1.55
            pad_inset = 1.15 if pressed else 0.65 - hover * 0.35
            tile = rect.adjusted(pad_inset, pad_inset, -pad_inset, -pad_inset).translated(0.0, lift_y)

            # Warm maple-ember halo bloom behind hovered tile
            if hover > 0.02:
                halo = QRadialGradient(tile.center(), tile.width() * 0.78)
                halo.setColorAt(0.0, qc(ember_col, int(92 * hover)))
                halo.setColorAt(0.65, qc("#FFB347", int(42 * hover)))
                halo.setColorAt(1.0, qc("#FFB347", 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(halo))
                painter.drawEllipse(tile.center(), tile.width() * 0.78, tile.height() * 0.74)

            # Tactile carved wooden-parchment button tile
            if is_pause_slot:
                t_top = qc("#FFE8B0") if not is_dark else qc("#8C5418")
                t_bot = qc("#F6C36B") if not is_dark else qc("#673B10")
                b_col = qc("#CC781E") if not is_dark else qc("#F4AF4E")
                ic = qc("#5C2808") if not is_dark else qc("#FFF1D4")
            elif hover > 0.01:
                t_top = mix_color(well_top, qc("#FFFDF6") if not is_dark else qc("#8A4522"), hover * 0.85)
                t_bot = mix_color(well_bot, qc("#FDE3C0") if not is_dark else qc("#6C3116"), hover * 0.85)
                b_col = mix_color(well_border, ember_col, hover * 0.90)
                ic = mix_color(icon_col, qc("#B13812") if not is_dark else qc("#FFD996"), hover * 0.78)
            else:
                t_top = well_top
                t_bot = well_bot
                b_col = well_border
                ic = icon_col

            # Tile micro-shadow
            if not pressed:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(66, 30, 12, 34 if not is_dark else 58)))
                painter.drawRoundedRect(tile.translated(0.0, 1.15), 7.2, 7.2)

            t_grad = QLinearGradient(tile.left(), tile.top(), tile.left(), tile.bottom())
            t_grad.setColorAt(0.0, t_top)
            t_grad.setColorAt(1.0, t_bot)
            painter.setBrush(QBrush(t_grad))
            painter.setPen(QPen(b_col, 1.15 if (hover > 0.15 or is_pause_slot) else 0.95))
            painter.drawRoundedRect(tile, 7.2, 7.2)

            # Tiny glossy cream bevel along top of tile
            painter.setPen(QPen(qc("#FFFFFF", 105 if not is_dark else 42), 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(tile.left() + 5.0, tile.top() + 1.4), QPointF(tile.right() - 5.0, tile.top() + 1.4))

            # Crisp vector icon centered cleanly inside tile
            icon_inset = 6.2 if pressed else 5.4 - hover * 0.25
            icon_rect = tile.adjusted(icon_inset, icon_inset, -icon_inset, -icon_inset)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                ic,
                stroke_width=2.15,
                shadow_color=icon_shadow,
                shadow_offset_y=0.75,
            )

            # Tiny maple-ember active dot beneath hovered or paused slot
            if is_pause_slot or hover > 0.22:
                dot_a = int(235 if is_pause_slot else 220 * hover)
                dot_col = qc("#D97A18", dot_a) if is_pause_slot else qc(ember_col, dot_a)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(dot_col))
                painter.drawEllipse(QPointF(rect.center().x(), _CORE_RECT.bottom() - 2.4), 1.65, 1.65)

    @staticmethod
    def _draw_autumn_sparkles(
        painter: QPainter,
        core: QRectF,
        t: float,
        is_sleepy: bool,
        is_dark: bool,
    ) -> None:
        motes = (
            (core.left() + 56.0, core.top() - 6.8, 3.1, 0.0),
            (core.right() - 52.0, core.top() - 7.8, 3.4, 2.1),
            (core.left() + 108.0, core.top() - 9.2, 2.7, 4.2),
        )
        for bx, by, base_r, ph in motes:
            tw = 0.50 + 0.50 * math.sin(t * (1.2 if is_sleepy else 2.6) + ph)
            dy = math.sin(t * 1.4 + ph) * 1.5
            col = qc("#FFBF52" if is_dark else "#DC6C20", int((130 if is_sleepy else 205) * tw))
            draw_four_point_sparkle(painter, QPointF(bx, by + dy), base_r * (0.68 + 0.32 * tw), col, rotation_deg=12.0)


__all__ = ["RedPandaDockRenderer"]
