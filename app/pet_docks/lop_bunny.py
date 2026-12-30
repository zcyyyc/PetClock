"""Bespoke cashmere cloud, floppy lop ears & velvet pearl bow dock for 糯米垂耳兔 (`lop_bunny`).

Palette is sampled directly from `assets/pets/lop_bunny/idle.png`:
- Cashmere oat-cream plush fur: `#F2E7D8` / `#E2CCB5` / `#CDBAA4`
- Dusty-peach-rose inner ear velvet: `#E6BEB7` / `#CE9A93` / `#AE7D78`
- Dusty-rose velvet ribbon bow: `#D2989D` / `#BC7E84` / `#955C63`
- Luminous cream pearl bead: `#FFFDF9` / `#EFE1D4` / `#C7B0A1`
- Soft rosy cheek blush: `#EBB4B2`
- Warm rose-cocoa ink: `#563835`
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
    draw_four_point_sparkle,
    draw_ribbon_tail,
    draw_scalloped_bar_path,
    mix_color,
    qc,
)


class LopBunnyDockRenderer(BasePetDockRenderer):
    """Scalloped meringue-cloud vanity tray with draped floppy lop ears & pearl ribbon bow."""

    style_key: str = "lop_bunny"

    _CANVAS_W = 232
    _CANVAS_H = 76
    _CORE_RECT = QRectF(29.0, 20.0, 174.0, 38.0)
    _BUTTON_RECTS = centered_button_rects(_CORE_RECT, count=5, btn_size=28.0, gap=5.5, y_offset=0.5)

    def metrics(self) -> DockMetrics:
        return DockMetrics(
            canvas_width=self._CANVAS_W,
            canvas_height=self._CANVAS_H,
            core_rect=QRectF(self._CORE_RECT),
            button_rects=self._BUTTON_RECTS,
            anchor_gap=2,
        )

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        pal = self._palette(state.is_dark)
        core = self._CORE_RECT
        t = state.anim_time
        hover_any = state.is_dock_hovered or (state.hover_index >= 0)
        alert_active = state.phase == "stand_alert" or bool(state.active_alert_kind)

        # Gentle breathing floppy-ear bounce; sweeter cheerful bounce when hovered.
        ear_amp = 3.8 if (hover_any or alert_active) else 1.8
        ear_freq = 4.2 if (hover_any or alert_active) else 1.55
        ear_sway = math.sin(t * ear_freq) * ear_amp
        ear_lift = -1.0 * (0.5 + 0.5 * math.sin(t * ear_freq)) if hover_any else 0.0
        ribbon_flutter = math.sin(t * (3.3 if hover_any else 1.65) + 0.8) * (3.2 if hover_any else 1.3)

        cloud_path = draw_scalloped_bar_path(core, top_bumps=6, bottom_bumps=6, amp=2.9)

        # 1. Soft rose-cocoa dreamy shadows behind ears and cloud tray.
        self._draw_floppy_ear(
            painter,
            pivot=QPointF(core.left() + 6.0, core.top() + 5.2 + ear_lift),
            side=-1,
            tilt_deg=19.0 + ear_sway,
            pal=pal,
            shadow_only=True,
        )
        self._draw_floppy_ear(
            painter,
            pivot=QPointF(core.right() - 6.0, core.top() + 5.2 + ear_lift),
            side=1,
            tilt_deg=-(19.0 + ear_sway),
            pal=pal,
            shadow_only=True,
        )
        self._draw_path_shadow(painter, cloud_path, pal["shadow"], base_alpha=28 if not state.is_dark else 46)

        # 2. Long cashmere-oat floppy lop-bunny ears draped along left & right outer edges.
        self._draw_floppy_ear(
            painter,
            pivot=QPointF(core.left() + 6.0, core.top() + 5.2 + ear_lift),
            side=-1,
            tilt_deg=19.0 + ear_sway,
            pal=pal,
            shadow_only=False,
        )
        self._draw_floppy_ear(
            painter,
            pivot=QPointF(core.right() - 6.0, core.top() + 5.2 + ear_lift),
            side=1,
            tilt_deg=-(19.0 + ear_sway),
            pal=pal,
            shadow_only=False,
        )

        # 3. Scalloped cream-meringue & blush-sakura cloud vanity bar.
        body_grad = QLinearGradient(core.topLeft(), core.bottomLeft())
        body_grad.setColorAt(0.0, pal["body_top"])
        body_grad.setColorAt(0.55, pal["body_mid"])
        body_grad.setColorAt(1.0, pal["body_bot"])
        painter.setBrush(QBrush(body_grad))
        painter.setPen(QPen(pal["ink"], 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(cloud_path)

        # Inner strawberry-milk & lavender-blush ambient glow clipped inside the scallops.
        painter.save()
        painter.setClipPath(cloud_path)
        glow = QRadialGradient(QPointF(core.center().x(), core.bottom() + 4.0), core.width() * 0.56)
        glow.setColorAt(0.0, qc(pal["blush_glow"], 150 if not state.is_dark else 65))
        glow.setColorAt(0.65, qc(pal["blush_glow"], 55 if not state.is_dark else 20))
        glow.setColorAt(1.0, qc(pal["blush_glow"], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawRect(core.adjusted(-4.0, -5.0, 4.0, 5.0))

        # Curved meringue highlight along the inner top scalloped contour (no straight cut line).
        painter.save()
        painter.setClipPath(cloud_path)
        painter.translate(0.0, 1.4)
        painter.setPen(QPen(qc("#FFFDF9", 190 if not state.is_dark else 50), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(cloud_path)
        painter.restore()

        # Subtle rosy bunny cheeks softly blushing near the left/right edges.
        for bx in (core.left() + 8.5, core.right() - 8.5):
            cg = QRadialGradient(QPointF(bx, core.center().y() + 4.0), 10.0)
            cg.setColorAt(0.0, qc(pal["cheek"], 120 if not state.is_dark else 65))
            cg.setColorAt(1.0, qc(pal["cheek"], 0))
            painter.setBrush(QBrush(cg))
            painter.drawEllipse(QPointF(bx, core.center().y() + 4.0), 10.0, 6.2)
        painter.restore()

        # Alert delicate pulsing sakura-rose outline.
        if alert_active:
            pulse = 0.55 + 0.45 * math.sin(t * 5.0)
            painter.setPen(QPen(qc("#E08A98", int(120 + 95 * pulse)), 1.9))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(cloud_path)

        # 4. Dainty lace pearl droplets stitched gently beneath the scalloped lower edge.
        self._draw_lace_pearls(painter, core, pal)

        # 5. Interior content: Action buttons OR Clock/Countdown readout.
        if state.show_actions:
            self._draw_action_buttons(painter, state, pal)
        else:
            self._draw_clock_content(painter, core, state, pal)

        # 6. Top-center dusty-rose velvet ribbon bow with luminous cream pearl bead!
        self._draw_velvet_pearl_bow(painter, QPointF(core.center().x(), core.top() - 2.2), pal, ribbon_flutter)

        # 7. Drifting dainty mini-hearts & pearl starlets on hover or alert (strictly inside canvas).
        if hover_any or alert_active:
            self._draw_ambient_charms(painter, core, pal, t)

        painter.restore()

    @staticmethod
    def _palette(is_dark: bool) -> dict[str, QColor]:
        if is_dark:
            return {
                "ink": QColor("#261719"),
                "ink_soft": QColor("#7D5A5C"),
                "shadow": QColor(14, 7, 10),
                "body_top": QColor("#4A373B"),
                "body_mid": QColor("#3C2C30"),
                "body_bot": QColor("#2F2125"),
                "blush_glow": QColor("#C67C8A"),
                "cheek": QColor("#D98C98"),
                "ear_outer_hi": QColor("#7B665D"),
                "ear_outer_mid": QColor("#614E47"),
                "ear_outer_lo": QColor("#4A3A35"),
                "ear_inner_hi": QColor("#9C6C6C"),
                "ear_inner_lo": QColor("#744A4D"),
                "ribbon_hi": QColor("#C68990"),
                "ribbon_mid": QColor("#A2656D"),
                "ribbon_dark": QColor("#76434B"),
                "pearl_hi": QColor("#FFFBF6"),
                "pearl_mid": QColor("#EBD9CE"),
                "pearl_rim": QColor("#A3887D"),
                "pad_top": QColor("#584247"),
                "pad_bot": QColor("#443236"),
                "pad_border": QColor("#916B70"),
                "hover_top": QColor("#754E58"),
                "hover_bot": QColor("#583740"),
                "hover_ring": QColor("#E9A8B2"),
                "pause_top": QColor("#D59BA6"),
                "pause_bot": QColor("#A66775"),
                "icon": QColor("#FDF2EF"),
                "icon_muted": QColor("#DEC6C3"),
                "icon_shadow": QColor(20, 10, 12, 130),
                "clock_track": QColor("#664A50"),
                "clock_accent": QColor("#E7A0AB"),
                "clock_time": QColor("#FDF2EF"),
                "clock_sub": QColor("#D8BDB9"),
                "heart": QColor("#F3A9B7"),
            }
        return {
            "ink": QColor("#6E4E4A"),
            "ink_soft": QColor("#98726E"),
            "shadow": QColor(112, 68, 72),
            "body_top": QColor("#FFFDF9"),
            "body_mid": QColor("#FAF0E8"),
            "body_bot": QColor("#F1DEE0"),
            "blush_glow": QColor("#F2C2CA"),
            "cheek": QColor("#EDAFA9"),
            "ear_outer_hi": QColor("#F2E7D8"),
            "ear_outer_mid": QColor("#E2CCB5"),
            "ear_outer_lo": QColor("#CBB59B"),
            "ear_inner_hi": QColor("#F0BDB6"),
            "ear_inner_lo": QColor("#CE8F89"),
            "ribbon_hi": QColor("#DFAEB2"),
            "ribbon_mid": QColor("#C7898F"),
            "ribbon_dark": QColor("#9D636A"),
            "pearl_hi": QColor("#FFFFFF"),
            "pearl_mid": QColor("#F3E5DB"),
            "pearl_rim": QColor("#C9B0A4"),
            "pad_top": QColor("#FFFDFB"),
            "pad_bot": QColor("#F6E6E8"),
            "pad_border": QColor("#DFB8BE"),
            "hover_top": QColor("#FFFFFF"),
            "hover_bot": QColor("#FBE0E5"),
            "hover_ring": QColor("#CC808C"),
            "pause_top": QColor("#F6D4DC"),
            "pause_bot": QColor("#DF9EAE"),
            "icon": QColor("#533633"),
            "icon_muted": QColor("#7E5A56"),
            "icon_shadow": QColor(255, 253, 250, 175),
            "clock_track": QColor("#E7D0D3"),
            "clock_accent": QColor("#C77F88"),
            "clock_time": QColor("#533633"),
            "clock_sub": QColor("#8F6B68"),
            "heart": QColor("#E692A3"),
        }

    @staticmethod
    def _draw_path_shadow(
        painter: QPainter,
        path: QPainterPath,
        color: QColor,
        base_alpha: int = 28,
    ) -> None:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for i in (3, 2, 1):
            alpha = max(4, int(round(base_alpha / (i * 0.88 + 0.35))))
            painter.save()
            painter.translate(0.0, 1.3 + i * 1.1)
            painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), alpha)))
            painter.drawPath(path)
            painter.restore()
        painter.restore()

    @staticmethod
    def _draw_floppy_ear(
        painter: QPainter,
        pivot: QPointF,
        side: int,
        tilt_deg: float,
        pal: dict[str, QColor],
        shadow_only: bool = False,
    ) -> None:
        """Draw a long plush cashmere Holland-Lop ear with dusty-blush inner velvet."""
        painter.save()
        painter.translate(pivot)
        if shadow_only:
            painter.translate(0.0, 3.0)
        painter.rotate(tilt_deg)

        s = float(side)
        # Sculpted floppy teardrop lop-ear path pointing downward & gently outward.
        outer = QPainterPath()
        outer.moveTo(-s * 3.5, -3.5)
        outer.cubicTo(s * 5.6, -4.0, s * 9.8, 12.2, s * 7.8, 25.6)
        outer.cubicTo(s * 6.4, 34.4, -s * 1.4, 35.8, -s * 4.8, 27.8)
        outer.cubicTo(-s * 8.0, 19.6, -s * 7.2, 4.4, -s * 3.5, -3.5)
        outer.closeSubpath()

        if shadow_only:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc(pal["shadow"], 32)))
            painter.drawPath(outer)
            painter.restore()
            return

        eg = QLinearGradient(0.0, -2.0, s * 4.0, 34.0)
        eg.setColorAt(0.0, pal["ear_outer_hi"])
        eg.setColorAt(0.55, pal["ear_outer_mid"])
        eg.setColorAt(1.0, pal["ear_outer_lo"])
        painter.setBrush(QBrush(eg))
        painter.setPen(QPen(pal["ink"], 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(outer)

        # Recessed inner velvet blush-peach ear lining curving softly toward tip.
        inner = QPainterPath()
        inner.moveTo(s * 0.2, 6.2)
        inner.cubicTo(s * 4.8, 9.0, s * 5.8, 21.0, s * 3.2, 28.6)
        inner.cubicTo(s * 1.2, 31.8, -s * 2.2, 29.8, -s * 2.8, 23.0)
        inner.cubicTo(-s * 3.2, 16.5, -s * 2.0, 8.8, s * 0.2, 6.2)
        inner.closeSubpath()

        ig = QLinearGradient(0.0, 8.0, s * 1.5, 31.0)
        ig.setColorAt(0.0, pal["ear_inner_hi"])
        ig.setColorAt(1.0, pal["ear_inner_lo"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(ig))
        painter.drawPath(inner)

        # Silky cashmere top highlight stroke along outer curve.
        painter.setPen(QPen(qc("#FFFBF5", 130), 1.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        hl = QPainterPath()
        hl.moveTo(s * 3.4, 3.0)
        hl.cubicTo(s * 6.5, 9.8, s * 6.8, 19.2, s * 5.8, 25.0)
        painter.drawPath(hl)
        painter.restore()

    @staticmethod
    def _draw_lace_pearls(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
    ) -> None:
        """Scatter tiny stitched pearl-cream lace droplets centered on each bottom scallop."""
        painter.save()
        bumps = 6
        r = min(core.height() * 0.42, 16.0)
        span_l = core.left() + r
        seg = (core.width() - 2.0 * r) / float(bumps)
        for i in range(bumps):
            px = span_l + (i + 0.5) * seg
            py = core.bottom() + 0.9
            painter.setPen(QPen(qc(pal["ribbon_mid"], 165), 0.78))
            painter.setBrush(QBrush(pal["pearl_hi"]))
            painter.drawEllipse(QPointF(px, py), 1.6, 1.6)
        painter.restore()

    def _draw_action_buttons(
        self,
        painter: QPainter,
        state: DockState,
        pal: dict[str, QColor],
    ) -> None:
        actions = state.actions
        for idx, (rect, spec) in enumerate(zip(self._BUTTON_RECTS, actions)):
            hov = state.hover_amount(idx)
            pressed = state.pressed_index == idx
            is_pause_highlight = (
                idx == 0
                and (state.is_paused or state.phase == "paused")
                and state.phase != "exercising"
            )
            is_alert_slot = idx == 0 and state.phase == "stand_alert"
            is_active_exercise = state.phase == "exercising" and idx in (0, 1)

            lift_y = -2.2 * hov + (1.3 if pressed else 0.0)
            scale = 0.93 if pressed else (1.0 + 0.06 * hov)
            cx, cy = rect.center().x(), rect.center().y() + lift_y

            painter.save()
            painter.translate(cx, cy)
            painter.scale(scale, scale)
            local = QRectF(-rect.width() * 0.5, -rect.height() * 0.5, rect.width(), rect.height())

            # Airy circular strawberry-milk hover halo.
            if hov > 0.02 or is_pause_highlight or is_alert_slot:
                halo_col = pal["hover_ring"] if not is_pause_highlight else QColor("#DE8799")
                halo_a = int(max(50 if is_pause_highlight or is_alert_slot else 0, hov * 96))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(halo_col, halo_a)))
                painter.drawEllipse(local.adjusted(-2.2, -1.6, 2.2, 2.4))

            # Soft round cushion button pad (distinct from Shiba's square biscuit tiles).
            grad = QLinearGradient(local.topLeft(), local.bottomLeft())
            if is_pause_highlight or is_alert_slot:
                grad.setColorAt(0.0, pal["pause_top"])
                grad.setColorAt(1.0, pal["pause_bot"])
                border_col = pal["ribbon_dark"] if not state.is_dark else QColor("#F5CDD4")
                icon_col = QColor("#3D1E22")
            elif hov > 0.04:
                grad.setColorAt(0.0, mix_color(pal["pad_top"], pal["hover_top"], hov))
                grad.setColorAt(1.0, mix_color(pal["pad_bot"], pal["hover_bot"], hov))
                border_col = mix_color(pal["pad_border"], pal["hover_ring"], hov)
                icon_col = pal["icon"]
            elif is_active_exercise:
                grad.setColorAt(0.0, mix_color(pal["pad_top"], pal["ribbon_hi"], 0.30))
                grad.setColorAt(1.0, mix_color(pal["pad_bot"], pal["ribbon_mid"], 0.25))
                border_col = pal["ribbon_mid"]
                icon_col = pal["icon"]
            else:
                grad.setColorAt(0.0, pal["pad_top"])
                grad.setColorAt(1.0, pal["pad_bot"])
                border_col = pal["pad_border"]
                icon_col = pal["icon_muted"] if idx == 4 and hov < 0.1 else pal["icon"]

            painter.setBrush(QBrush(grad))
            painter.setPen(QPen(border_col, 1.15 + 0.3 * hov))
            painter.drawEllipse(local.adjusted(0.8, 0.8, -0.8, -0.8))

            # Delicate curved glossy crescent on top of cushion pad.
            painter.setPen(QPen(qc("#FFFFFF", 180 if not state.is_dark else 38), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(local.adjusted(4.2, 3.0, -4.2, -9.0), 32 * 16, 116 * 16)

            icon_rect = QRectF(-7.3, -7.3, 14.6, 14.6)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                icon_col,
                stroke_width=1.95,
                shadow_color=pal["icon_shadow"] if not (is_pause_highlight or is_alert_slot) else None,
                shadow_offset_y=0.7,
            )

            # Tiny pearl active/paused dot at bottom rim of slot 0.
            if is_pause_highlight or (state.is_resting and idx == 0):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(pal["pearl_hi"] if is_pause_highlight else pal["ribbon_mid"]))
                painter.drawEllipse(QPointF(0.0, local.bottom() - 3.4), 1.55, 1.55)

            painter.restore()

    @staticmethod
    def _draw_clock_content(
        painter: QPainter,
        core: QRectF,
        state: DockState,
        pal: dict[str, QColor],
    ) -> None:
        inner = core.adjusted(5.5, 4.0, -5.5, -3.5)
        draw_clock_mode_layout(
            painter,
            inner,
            state,
            track_color=pal["clock_track"],
            accent_color=pal["clock_accent"],
            time_color=pal["clock_time"],
            clock_color=pal["clock_sub"],
            dot_color=pal["ribbon_mid"],
            ring_size=14.5,
            pad_x=11.0,
            y_offset=0.2,
        )

    @staticmethod
    def _draw_velvet_pearl_bow(
        painter: QPainter,
        center: QPointF,
        pal: dict[str, QColor],
        flutter_deg: float,
    ) -> None:
        """Draw the plushie's iconic dusty-rose velvet bow with a 3D cream pearl bead."""
        painter.save()
        painter.translate(center)

        # Two delicate swallow-tail ribbon tails draped softly downward onto top rim.
        draw_ribbon_tail(
            painter,
            anchor=QPointF(-2.5, 1.5),
            length=13.5,
            width=5.4,
            side=-1,
            fill_color=pal["ribbon_dark"],
            outline_color=pal["ink"],
            notch_depth=3.4,
            tilt_deg=-25.0 + flutter_deg,
            outline_w=1.15,
        )
        draw_ribbon_tail(
            painter,
            anchor=QPointF(2.5, 1.5),
            length=13.5,
            width=5.4,
            side=1,
            fill_color=pal["ribbon_dark"],
            outline_color=pal["ink"],
            notch_depth=3.4,
            tilt_deg=25.0 - flutter_deg,
            outline_w=1.15,
        )

        # Left & right sculpted velvet bow loops.
        for side in (-1, 1):
            s = float(side)
            painter.save()
            painter.rotate(s * (-flutter_deg * 0.4))
            lp = QPainterPath()
            lp.moveTo(s * 1.5, -0.5)
            lp.cubicTo(s * 9.5, -10.8, s * 17.8, -8.5, s * 16.5, -0.6)
            lp.cubicTo(s * 15.6, 5.2, s * 8.2, 5.6, s * 1.5, 1.2)
            lp.closeSubpath()

            lg = QLinearGradient(s * 2.0, -8.5, s * 14.0, 5.0)
            lg.setColorAt(0.0, pal["ribbon_hi"])
            lg.setColorAt(0.55, pal["ribbon_mid"])
            lg.setColorAt(1.0, pal["ribbon_dark"])
            painter.setBrush(QBrush(lg))
            painter.setPen(QPen(pal["ink"], 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(lp)

            # Soft velvet pinch crease fold line.
            painter.setPen(QPen(qc(pal["ribbon_dark"], 190), 0.95, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(s * 4.2, 0.2), QPointF(s * 9.5, -1.6))
            # Soft silky top highlight arc.
            painter.setPen(QPen(qc("#FFF5F5", 130), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(s * 6.0, -5.0), QPointF(s * 12.2, -5.3))
            painter.restore()

        # Central luminous cream pearl bead (exact signature detail from sprite!).
        pr = 4.3
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc(pal["shadow"], 45)))
        painter.drawEllipse(QPointF(0.0, 1.2), pr * 0.95, pr * 0.85)

        pg = QRadialGradient(QPointF(-1.4, -1.7), pr * 1.7)
        pg.setColorAt(0.0, pal["pearl_hi"])
        pg.setColorAt(0.55, pal["pearl_mid"])
        pg.setColorAt(1.0, pal["pearl_rim"])
        painter.setBrush(QBrush(pg))
        painter.setPen(QPen(pal["ink"], 1.15))
        painter.drawEllipse(QPointF(0.0, -0.3), pr, pr)

        # Tiny specular pearl gleam dot.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFFFFF", 235)))
        painter.drawEllipse(QPointF(-1.5, -1.8), 1.35, 1.05)
        painter.restore()

    @staticmethod
    def _draw_ambient_charms(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
        t: float,
    ) -> None:
        """Draw drifting tiny heart & pearl-starlet sparkles strictly inside canvas bounds."""
        painter.save()
        tw1 = 0.65 + 0.35 * math.sin(t * 5.0)
        tw2 = 0.65 + 0.35 * math.sin(t * 5.0 + 2.3)

        # Left pearl starlet above shoulder.
        draw_four_point_sparkle(
            painter,
            QPointF(core.left() + 34.0, core.top() - 9.5 + math.sin(t * 2.8) * 1.4),
            3.9 * tw1,
            qc("#FFF4F7", 245),
            stroke_color=pal["ribbon_dark"],
            stroke_w=0.65,
        )
        # Right pearl starlet above shoulder.
        draw_four_point_sparkle(
            painter,
            QPointF(core.right() - 32.0, core.top() - 9.0 + math.cos(t * 3.1) * 1.3),
            3.4 * tw2,
            qc("#FFE3EC", 240),
            stroke_color=pal["ribbon_dark"],
            stroke_w=0.6,
        )
        # Dainty tiny floating blush heart on upper right.
        hx = core.right() - 48.0
        hy = core.top() - 9.2 + math.sin(t * 2.6 + 1.0) * 1.6
        hs = 2.75 * (0.85 + 0.15 * tw1)
        hp = QPainterPath()
        hp.moveTo(hx, hy + hs * 0.9)
        hp.cubicTo(hx - hs * 1.4, hy + hs * 0.1, hx - hs * 1.2, hy - hs * 1.1, hx, hy - hs * 0.2)
        hp.cubicTo(hx + hs * 1.2, hy - hs * 1.1, hx + hs * 1.4, hy + hs * 0.1, hx, hy + hs * 0.9)
        hp.closeSubpath()
        painter.setBrush(QBrush(qc("#E47F95", 240)))
        painter.setPen(QPen(qc(pal["ink"], 165), 0.6))
        painter.drawPath(hp)
        painter.restore()


__all__ = ["LopBunnyDockRenderer"]
