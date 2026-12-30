"""Bespoke Japanese onsen hinoki cypress tray dock renderer for 佛系卡皮巴拉 (`capybara`).

Visual concept:
    A serene Zen hot-spring hinoki wood tray floating atop animated concentric
    mineral turquoise-jade ripple rings, bound with two slim aged-bronze barrel
    hoops echoing `assets/pets/capybara/onsen_a.png`. Features vertical cypress
    stave seams, two smooth river pebbles at the left edge, a gently bobbing
    golden yuzu citrus resting on a folded fluffy white onsen towel at the
    upper-right corner, rising translucent steam wisps, soft cream-linen button
    pads with cocoa-umber icons, and calm sage-jade / yuzu hover ripples.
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
    draw_clock_mode_layout,
    draw_dock_icon,
    draw_simple_leaf,
    draw_soft_shadow,
    lighten,
    mix_color,
    qc,
)

_CANVAS_W = 224
_CANVAS_H = 78
_CORE_RECT = QRectF(21.0, 24.0, 182.0, 36.0)
_BTN_RECTS = centered_button_rects(_CORE_RECT, count=5, btn_size=27.0, gap=5.0, y_offset=0.5)
_METRICS = DockMetrics(
    canvas_width=_CANVAS_W,
    canvas_height=_CANVAS_H,
    core_rect=_CORE_RECT,
    button_rects=_BTN_RECTS,
    anchor_gap=2,
)


def _hinoki_tray_path(rect: QRectF) -> QPainterPath:
    """Create a shallow flared hinoki cypress tub-tray silhouette (wider at rim)."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    taper = 4.2  # subtle tub flare toward the top rim
    r_top = 8.5
    r_bot = 10.0
    p = QPainterPath()
    p.moveTo(x0 + r_top, y0)
    p.lineTo(x1 - r_top, y0)
    p.quadTo(x1, y0, x1 - 0.6, y0 + r_top)
    p.lineTo(x1 - taper, y1 - r_bot)
    p.quadTo(x1 - taper - 0.6, y1, x1 - taper - r_bot, y1)
    p.lineTo(x0 + taper + r_bot, y1)
    p.quadTo(x0 + taper + 0.6, y1, x0 + taper, y1 - r_bot)
    p.lineTo(x0 + 0.6, y0 + r_top)
    p.quadTo(x0, y0, x0 + r_top, y0)
    p.closeSubpath()
    return p


class CapybaraDockRenderer(BasePetDockRenderer):
    """Zen hinoki cypress onsen tray dock with jade ripples, yuzu, towel, and steam."""

    style_key: str = "capybara"

    def metrics(self) -> DockMetrics:
        return _METRICS

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        t = state.anim_time
        is_dark = state.is_dark
        is_sleepy = state.is_paused or state.is_resting

        # Authentic palette pulled from assets/pets/capybara/{idle,onsen_a,sleepy_rest}.png
        if is_dark:
            outline = qc("#8C6C50")
            wood_top = qc("#634937")
            wood_mid = qc("#4E392B")
            wood_bot = qc("#3B2B20")
            stave_seam = qc("#261A12", 145)
            stave_hi = qc("#B58F6A", 36)
            hoop_hi = qc("#B89878")
            hoop_mid = qc("#86694F")
            hoop_dark = qc("#513D2C")
            water_deep = qc("#2F696C")
            water_mid = qc("#4E9396")
            water_foam = qc("#BFE6E4")
            pad_top = qc("#2E4345")
            pad_bot = qc("#233436")
            pad_border = qc("#6EA8A8", 145)
            icon_col = qc("#F6EFE5")
            icon_shadow = qc("#141F20", 145)
            yuzu_accent = qc("#FFBE38")
            jade_accent = qc("#6FD0CB")
            muted_text = qc("#C6D9D8")
            shadow_rgb = (10, 26, 28)
            shadow_alpha = 52
        else:
            outline = qc("#6C4E37")
            wood_top = qc("#E7C093")
            wood_mid = qc("#D39F6D")
            wood_bot = qc("#B98251")
            stave_seam = qc("#8C5D36", 118)
            stave_hi = qc("#FFF2DC", 92)
            hoop_hi = qc("#9D826A")
            hoop_mid = qc("#755C47")
            hoop_dark = qc("#4E3B2C")
            water_deep = qc("#458488")
            water_mid = qc("#73B3B4")
            water_foam = qc("#F4FCFB")
            pad_top = qc("#FBFBF6")
            pad_bot = qc("#E6F0EC")
            pad_border = qc("#8BAAA8", 145)
            icon_col = qc("#4E3626")
            icon_shadow = qc("#FFFFFF", 145)
            yuzu_accent = qc("#F59E1B")
            jade_accent = qc("#469B9D")
            muted_text = qc("#4E7272")
            shadow_rgb = (40, 82, 84)
            shadow_alpha = 32

        core = _CORE_RECT
        tray = _hinoki_tray_path(core)

        # 1. Animated serene turquoise-jade mineral hot-spring water pool & ripple rings underneath
        self._draw_onsen_water_pool(
            painter, core, t, is_sleepy, is_dark, water_deep, water_mid, water_foam
        )

        # 2. Gentle soft teal-umber shadow under the floating tray
        draw_soft_shadow(
            painter,
            core.adjusted(5.0, 2.0, -5.0, 1.0),
            radius=10.0,
            color_rgb=shadow_rgb,
            base_alpha=shadow_alpha,
            offset_y=2.2,
            layers=3,
            spread_step=1.6,
        )

        # 3. Delicate rising hot-spring steam wisps (drawn gently behind/above the rim)
        self._draw_steam_wisps(painter, core, t, is_sleepy, is_dark)

        # 4. Tiny bobbing citrus leaf drifting peacefully in the left water margin
        leaf_bob = math.sin(t * 1.45 + 0.6) * 0.9
        draw_simple_leaf(
            painter,
            QPointF(core.left() - 3.5, core.bottom() - 8.5 + leaf_bob),
            length=10.0,
            width=3.6,
            angle_deg=-154.0 + math.sin(t * 1.1) * 4.0,
            fill_color=qc("#4D8247") if not is_dark else qc("#5B9856"),
            vein_color=qc("#B8D9A2", 140),
            outline_color=qc("#2E4D2B"),
            outline_w=0.9,
        )

        # 5. Hinoki cypress tub tray body + vertical wood staves
        wood_grad = QLinearGradient(core.left(), core.top(), core.left(), core.bottom())
        wood_grad.setColorAt(0.0, wood_top)
        wood_grad.setColorAt(0.55, wood_mid)
        wood_grad.setColorAt(1.0, wood_bot)
        painter.setBrush(QBrush(wood_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(tray)

        painter.save()
        painter.setClipPath(tray)

        # Vertical cypress stave planks (directly echoing onsen_a.png wooden tub!)
        stave_step = 18.0
        sx = core.left() + 12.0
        stave_idx = 0
        while sx < core.right() - 8.0:
            # Subtle per-stave brightness alternation
            if stave_idx % 2 == 1:
                painter.fillRect(
                    QRectF(sx, core.top(), stave_step, core.height()),
                    QBrush(qc("#7A4D2A", 14 if not is_dark else 26)),
                )
            painter.setPen(QPen(stave_hi, 0.9))
            painter.drawLine(QPointF(sx + 1.0, core.top()), QPointF(sx + 1.0, core.bottom()))
            painter.setPen(QPen(stave_seam, 1.0))
            painter.drawLine(QPointF(sx, core.top()), QPointF(sx, core.bottom()))
            sx += stave_step
            stave_idx += 1

        # Top cypress rim thickness highlight
        rim_grad = QLinearGradient(core.left(), core.top(), core.left(), core.top() + 5.0)
        rim_grad.setColorAt(0.0, qc("#FFF5E2", 115 if not is_dark else 42))
        rim_grad.setColorAt(1.0, qc("#FFF5E2", 0))
        painter.fillRect(QRectF(core.left(), core.top(), core.width(), 5.0), QBrush(rim_grad))

        # Two slim aged bronze/iron barrel hoops framing the top & lower rim (icons stay crystal clear!)
        for hy in (core.top() + 2.6, core.bottom() - 3.6):
            hoop_r = QRectF(core.left() - 2.0, hy, core.width() + 4.0, 2.5)
            h_grad = QLinearGradient(0.0, hoop_r.top(), 0.0, hoop_r.bottom())
            h_grad.setColorAt(0.0, hoop_hi)
            h_grad.setColorAt(0.45, hoop_mid)
            h_grad.setColorAt(1.0, hoop_dark)
            painter.fillRect(hoop_r, QBrush(h_grad))
            painter.setPen(QPen(hoop_dark, 0.55))
            painter.drawLine(QPointF(hoop_r.left(), hoop_r.bottom()), QPointF(hoop_r.right(), hoop_r.bottom()))

        # Subtle brass hoop rivets on far left/right outside buttons
        painter.setPen(Qt.PenStyle.NoPen)
        for rx in (core.left() + 8.5, core.right() - 8.5):
            for ry in (core.top() + 3.8, core.bottom() - 2.4):
                painter.setBrush(QBrush(lighten(hoop_hi, 0.28)))
                painter.drawEllipse(QPointF(rx, ry), 1.05, 1.05)

        painter.restore()

        # Crisp warm cedar-bronze outline
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                mix_color(outline, yuzu_accent, 0.36) if is_sleepy else outline,
                1.45,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        painter.drawPath(tray)

        # 6. Action buttons OR serene mineral-water clock bar
        if state.show_actions:
            self._draw_action_pads(
                painter,
                state,
                is_dark,
                pad_top,
                pad_bot,
                pad_border,
                icon_col,
                icon_shadow,
                jade_accent,
                yuzu_accent,
            )
        else:
            pool_rect = QRectF(core.left() + 12.0, core.top() + 7.5, core.width() - 24.0, core.height() - 14.0)
            p_grad = QLinearGradient(pool_rect.left(), pool_rect.top(), pool_rect.left(), pool_rect.bottom())
            p_grad.setColorAt(0.0, pad_top)
            p_grad.setColorAt(1.0, pad_bot)
            painter.setBrush(QBrush(p_grad))
            painter.setPen(QPen(pad_border, 1.0))
            painter.drawRoundedRect(pool_rect, 6.5, 6.5)

            accent = qc("#E85A3D") if state.phase == "stand_alert" else (yuzu_accent if is_sleepy else jade_accent)
            draw_clock_mode_layout(
                painter,
                pool_rect,
                state,
                track_color=qc(jade_accent, 75),
                accent_color=accent,
                time_color=icon_col,
                clock_color=muted_text,
                dot_color=mix_color(yuzu_accent, jade_accent, 0.4),
                ring_size=13.5,
                pad_x=9.0,
            )

        # 7. Smooth Zen river pebbles resting softly beside the lower-left edge
        self._draw_river_pebbles(painter, core, is_dark)

        # 8. Signature folded white onsen towel + gently bobbing bright yuzu citrus on top-right rim
        yuzu_bob = math.sin(t * (1.25 if is_sleepy else 2.1)) * 1.05
        self._draw_towel_and_yuzu(painter, QPointF(core.right() - 8.5, core.top() + 1.0), yuzu_bob, is_dark)

        painter.restore()

    @staticmethod
    def _draw_onsen_water_pool(
        painter: QPainter,
        core: QRectF,
        t: float,
        is_sleepy: bool,
        is_dark: bool,
        water_deep: QColor,
        water_mid: QColor,
        water_foam: QColor,
    ) -> None:
        cx = core.center().x()
        cy = core.bottom() - 4.0

        # Expanding calm mineral ripple ring 1 & 2
        spd = 0.28 if is_sleepy else 0.46
        for ph in (0.0, 0.5):
            u = (t * spd + ph) % 1.0
            rx = core.width() * (0.48 + u * 0.115)
            ry = 11.5 + u * 6.5
            al = int(math.sin(u * math.pi) * (150 if not is_dark else 160))
            if al > 4:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(qc(water_mid if not is_dark else (water_foam if u > 0.4 else water_mid), al), 1.4))
                painter.drawEllipse(QPointF(cx, cy + 1.0), rx, ry)

        # Base translucent mineral-jade water oval cradling the wooden tray
        pool_rx = core.width() * 0.515
        pool_ry = 12.2
        w_grad = QRadialGradient(QPointF(cx, cy + 1.0), pool_rx)
        w_grad.setColorAt(0.0, qc(water_mid, 178 if not is_dark else 155))
        w_grad.setColorAt(0.72, qc(water_deep, 138 if not is_dark else 135))
        w_grad.setColorAt(1.0, qc(water_deep, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(w_grad))
        painter.drawEllipse(QPointF(cx, cy + 1.0), pool_rx, pool_ry)

        # Subtle shoreline water sheen arc along left/right flanks
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qc(water_foam, 115 if not is_dark else 78), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(
            QRectF(cx - pool_rx + 5.0, cy - pool_ry + 2.0, (pool_rx - 5.0) * 2.0, (pool_ry - 1.5) * 2.0),
            195 * 16,
            150 * 16,
        )

    @staticmethod
    def _draw_steam_wisps(
        painter: QPainter,
        core: QRectF,
        t: float,
        is_sleepy: bool,
        is_dark: bool,
    ) -> None:
        spd = 0.24 if is_sleepy else 0.36
        strength = 1.0 if is_sleepy else 0.78
        specs = (
            (core.left() + 34.0, core.top() + 2.0, 0.00, 0.90),
            (core.center().x() - 4.0, core.top() + 1.0, 0.38, 0.76),
            (core.right() - 44.0, core.top() + 2.0, 0.72, 0.86),
        )
        painter.save()
        for sx0, sy0, ph, sc in specs:
            u = (t * spd + ph) % 1.0
            al = math.sin(u * math.pi) * strength
            if al <= 0.04:
                continue
            drift = math.sin(t * 1.9 + ph * 6.28) * 3.0
            y_base = sy0 - u * 4.5
            y_top = sy0 - (12.5 + u * 5.8) * sc
            curl = QPainterPath()
            curl.moveTo(sx0 + drift * 0.2, y_base)
            curl.cubicTo(
                sx0 - 4.8 * sc + drift,
                y_base - 4.8 * sc,
                sx0 + 4.8 * sc + drift,
                y_top + 4.8 * sc,
                sx0 + drift * 0.45,
                y_top,
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(
                QPen(
                    qc("#6FB8BA" if not is_dark else "#9ADAD9", int(138 * al)),
                    3.2 * sc,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawPath(curl)
            painter.setPen(
                QPen(
                    qc("#FFFFFF", int(222 * al)),
                    1.55 * sc,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawPath(curl)
        painter.restore()

    @staticmethod
    def _draw_river_pebbles(
        painter: QPainter,
        core: QRectF,
        is_dark: bool,
    ) -> None:
        # Larger calm slate-sage stone on far left
        pebbles = (
            (core.left() + 1.5, core.bottom() - 4.5, 6.4, 4.1, -8.0, qc("#7F918D") if not is_dark else qc("#5B6E6B")),
            (core.left() + 8.5, core.bottom() - 1.5, 4.6, 3.0, 10.0, qc("#9B8A79") if not is_dark else qc("#736455")),
        )
        for px, py, rx, ry, rot, base_c in pebbles:
            painter.save()
            painter.translate(px, py)
            painter.rotate(rot)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(28, 48, 48, 40)))
            painter.drawEllipse(QPointF(0.4, 1.3), rx, ry * 0.88)

            g = QRadialGradient(QPointF(-rx * 0.3, -ry * 0.35), rx * 1.4)
            g.setColorAt(0.0, lighten(base_c, 0.32))
            g.setColorAt(1.0, mix_color(base_c, qc("#3A4240"), 0.35))
            painter.setBrush(QBrush(g))
            painter.setPen(QPen(qc("#404B48") if not is_dark else qc("#26302E"), 0.95))
            painter.drawEllipse(QPointF(0.0, 0.0), rx, ry)

            # Tiny damp onsen highlight dot
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", 130)))
            painter.drawEllipse(QPointF(-rx * 0.35, -ry * 0.32), rx * 0.25, ry * 0.22)
            painter.restore()

    @staticmethod
    def _draw_towel_and_yuzu(
        painter: QPainter,
        anchor: QPointF,
        bob_y: float,
        is_dark: bool,
    ) -> None:
        painter.save()
        painter.translate(anchor)

        # Folded fluffy white cotton onsen towel sitting cleanly on the right rim (above buttons!)
        towel_rect = QRectF(-12.0, -4.4, 24.0, 7.6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(58, 38, 22, 48)))
        painter.drawRoundedRect(towel_rect.translated(0.4, 1.8), 3.6, 3.6)

        t_grad = QLinearGradient(0.0, towel_rect.top(), 0.0, towel_rect.bottom())
        t_grad.setColorAt(0.0, qc("#FFFFFF") if not is_dark else qc("#ECECE6"))
        t_grad.setColorAt(0.62, qc("#F0F4F1") if not is_dark else qc("#D3DAD6"))
        t_grad.setColorAt(1.0, qc("#D8E0DC") if not is_dark else qc("#B2BAB6"))
        painter.setBrush(QBrush(t_grad))
        painter.setPen(QPen(qc("#808782") if not is_dark else qc("#5D6662"), 0.95))
        painter.drawRoundedRect(towel_rect, 3.7, 3.7)
        # Folded horizontal towel crease line + subtle lower lip curve
        painter.setPen(QPen(qc("#BAC4BE", 205), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(-9.0, -0.5), QPointF(9.0, -0.5))

        # Plump golden-orange yuzu citrus fruit bobbing gently atop the towel
        yc = QPointF(0.0, -9.2 + bob_y * 0.55)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(138, 92, 42, 62)))
        painter.drawEllipse(QPointF(0.0, -4.0), 5.6, 1.5)

        yuzu_g = QRadialGradient(QPointF(yc.x() - 2.4, yc.y() - 2.6), 9.0)
        yuzu_g.setColorAt(0.0, qc("#FFE168"))
        yuzu_g.setColorAt(0.45, qc("#FFB522"))
        yuzu_g.setColorAt(1.0, qc("#DE7810"))
        painter.setBrush(QBrush(yuzu_g))
        painter.setPen(QPen(qc("#8D4C12"), 1.0))
        painter.drawEllipse(yc, 7.2, 6.4)

        # Tiny glossy sunlit specular oval + delicate peel dimples
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFF8C8", 175)))
        painter.drawEllipse(QPointF(yc.x() - 2.6, yc.y() - 2.4), 2.1, 1.2)
        painter.setBrush(QBrush(qc("#D46C0C", 90)))
        for dx, dy in ((2.4, 1.4), (3.8, -0.4), (1.0, 2.8), (-1.4, 2.2)):
            painter.drawEllipse(QPointF(yc.x() + dx, yc.y() + dy), 0.6, 0.6)

        # Stem + deep emerald citrus leaf (matches idle.png / sleepy_rest.png, safely inside y>=4px!)
        stem = QPainterPath()
        stem.moveTo(yc.x(), yc.y() - 5.6)
        stem.quadTo(yc.x() - 0.4, yc.y() - 8.2, yc.x() + 0.6, yc.y() - 9.4)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qc("#3C572C"), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(stem)

        draw_simple_leaf(
            painter,
            QPointF(yc.x() + 0.3, yc.y() - 7.1),
            length=8.2,
            width=3.0,
            angle_deg=-18.0 + bob_y * 2.2,
            fill_color=qc("#3E6E3B"),
            vein_color=qc("#A8CF91", 155),
            outline_color=qc("#254323"),
            outline_w=0.85,
        )

        painter.restore()

    def _draw_action_pads(
        self,
        painter: QPainter,
        state: DockState,
        is_dark: bool,
        pad_top: QColor,
        pad_bot: QColor,
        pad_border: QColor,
        icon_col: QColor,
        icon_shadow: QColor,
        jade_accent: QColor,
        yuzu_accent: QColor,
    ) -> None:
        actions = state.actions
        for idx, (rect, spec) in enumerate(zip(_BTN_RECTS, actions)):
            hover = state.hover_amount(idx)
            pressed = state.pressed_index == idx
            is_pause_slot = idx == 0 and (state.is_paused or state.is_resting or state.exercise_paused)

            lift_y = (1.15 if pressed else 0.0) - hover * 1.4
            inset = 1.15 if pressed else 0.7 - hover * 0.3
            pad = rect.adjusted(inset, inset, -inset, -inset).translated(0.0, lift_y)

            # Soft sage-jade water halo + subtle yuzu glow on hover
            if hover > 0.02:
                halo = QRadialGradient(pad.center(), pad.width() * 0.78)
                halo.setColorAt(0.0, qc(jade_accent, int(92 * hover)))
                halo.setColorAt(0.6, qc(yuzu_accent, int(36 * hover)))
                halo.setColorAt(1.0, qc(jade_accent, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(halo))
                painter.drawEllipse(pad.center(), pad.width() * 0.78, pad.height() * 0.74)

            if is_pause_slot:
                p_top = qc("#FFF2C6") if not is_dark else qc("#73531C")
                p_bot = qc("#F9D57C") if not is_dark else qc("#533B12")
                b_col = qc("#D98C1A") if not is_dark else yuzu_accent
                ic = qc("#5B350B") if not is_dark else qc("#FFF3CE")
            elif hover > 0.01:
                p_top = mix_color(pad_top, qc("#FFFFFF") if not is_dark else qc("#3B5D60"), hover * 0.85)
                p_bot = mix_color(pad_bot, qc("#DCEFED") if not is_dark else qc("#2C484A"), hover * 0.85)
                b_col = mix_color(pad_border, mix_color(jade_accent, yuzu_accent, 0.3), hover * 0.92)
                ic = mix_color(icon_col, qc("#245759") if not is_dark else qc("#FFE082"), hover * 0.82)
            else:
                p_top = pad_top
                p_bot = pad_bot
                b_col = pad_border
                ic = icon_col

            if not pressed:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(46, 30, 18, 28 if not is_dark else 52)))
                painter.drawRoundedRect(pad.translated(0.0, 1.0), 7.8, 7.8)

            g = QLinearGradient(pad.left(), pad.top(), pad.left(), pad.bottom())
            g.setColorAt(0.0, p_top)
            g.setColorAt(1.0, p_bot)
            painter.setBrush(QBrush(g))
            painter.setPen(QPen(b_col, 1.15 if (hover > 0.15 or is_pause_slot) else 0.9))
            painter.drawRoundedRect(pad, 7.8, 7.8)

            # Soft linen-white inner top sheen
            painter.setPen(QPen(qc("#FFFFFF", 118 if not is_dark else 42), 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(pad.left() + 5.5, pad.top() + 1.3), QPointF(pad.right() - 5.5, pad.top() + 1.3))

            icon_inset = 5.9 if pressed else 5.2 - hover * 0.2
            icon_rect = pad.adjusted(icon_inset, icon_inset, -icon_inset, -icon_inset)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                ic,
                stroke_width=2.1,
                shadow_color=icon_shadow,
                shadow_offset_y=0.7,
            )

            # Tiny calm yuzu/jade ripple bead underneath active/hovered pad
            if is_pause_slot or hover > 0.25:
                bead_a = int(235 if is_pause_slot else 210 * hover)
                bead_col = qc(yuzu_accent, bead_a) if is_pause_slot else qc(jade_accent, bead_a)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(bead_col))
                painter.drawEllipse(QPointF(rect.center().x(), _CORE_RECT.bottom() - 2.3), 1.5, 1.5)


__all__ = ["CapybaraDockRenderer"]
