"""Bespoke dog-bone collar & brass suzu bell dock renderer for 奶黄柴犬 (`shiba`).

Palette is sampled directly from `assets/pets/shiba/idle.png`:
- Honey-caramel fur: `#E0B478` / `#CAA57A` / `#B58450`
- Biscuit cream cheeks & belly: `#F7EFE1` / `#EBDCC3` / `#DCCAB2`
- Knitted terracotta-brick bandana: `#B76758` / `#974437` / `#7E352A` with cream stitches `#F2E4CE`
- Antique brass suzu bell: `#F3DC9B` / `#CFA14E` / `#8C6130`
- Warm espresso ink: `#43281A` / `#2E1B11`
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
    lighten,
    mix_color,
    qc,
)


class ShibaDockRenderer(BasePetDockRenderer):
    """Dog-bone biscuit plaque wrapped in a knitted terracotta bandana & brass bell."""

    style_key: str = "shiba"

    _CANVAS_W = 228
    _CANVAS_H = 76
    _CORE_RECT = QRectF(22.0, 14.0, 180.0, 38.0)
    _BUTTON_RECTS = centered_button_rects(_CORE_RECT, count=5, btn_size=28.0, gap=6.0, y_offset=0.0)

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

        # Gentle ambient motion; livelier cheer on hover / alert.
        bell_amp = 7.8 if (hover_any or alert_active) else 3.2
        bell_freq = 4.6 if (hover_any or alert_active) else 1.85
        bell_deg = math.sin(t * bell_freq) * bell_amp
        knot_sway = math.sin(t * (3.1 if hover_any else 1.55) + 0.6) * (3.8 if hover_any else 1.6)

        bone_path = self._build_bone_plaque_path(core, knob_r=10.8, knob_out=8.8)

        # 1. Right-side knitted bandana bow tails (behind plaque edge, peeking out cleanly).
        self._draw_bandana_knot_tails(painter, core, pal, knot_sway)

        # 2. Warm multi-layer biscuit-espresso drop shadow following the exact bone silhouette.
        self._draw_path_shadow(painter, bone_path, pal["shadow"], base_alpha=34 if not state.is_dark else 52)

        # 3. Outer knitted terracotta-brick collar rim wrapping the dog-bone silhouette.
        band_grad = QLinearGradient(core.topLeft(), core.bottomLeft())
        band_grad.setColorAt(0.0, pal["band_hi"])
        band_grad.setColorAt(0.45, pal["band_mid"])
        band_grad.setColorAt(1.0, pal["band_dark"])
        painter.setPen(QPen(pal["ink"], 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(band_grad))
        painter.drawPath(bone_path)

        # 4. Subtle woven knit cream chevron stitches along the terracotta collar border.
        self._draw_knit_stitches(painter, core, pal, bone_path)

        # 5. Recessed warm cream-biscuit enamel plaque face (inside collar rim).
        inner_rect = core.adjusted(4.5, 4.5, -4.5, -4.5)
        inner_path = QPainterPath()
        inner_path.addRoundedRect(inner_rect, 11.5, 11.5)

        face_grad = QLinearGradient(inner_rect.topLeft(), inner_rect.bottomLeft())
        face_grad.setColorAt(0.0, pal["face_top"])
        face_grad.setColorAt(0.58, pal["face_mid"])
        face_grad.setColorAt(1.0, pal["face_bot"])
        painter.setPen(QPen(pal["inner_rim"], 1.15))
        painter.setBrush(QBrush(face_grad))
        painter.drawPath(inner_path)

        # Top glossy biscuit enamel highlight streak.
        gloss = QLinearGradient(inner_rect.topLeft(), QPointF(inner_rect.left(), inner_rect.top() + 11.0))
        gloss.setColorAt(0.0, qc("#FFFDF7", 175 if not state.is_dark else 38))
        gloss.setColorAt(1.0, qc("#FFFDF7", 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gloss))
        painter.drawRoundedRect(inner_rect.adjusted(2.5, 1.2, -2.5, -inner_rect.height() * 0.56), 8.0, 8.0)

        # Alert warm golden-terracotta shimmer rim.
        if alert_active:
            pulse = 0.55 + 0.45 * math.sin(t * 5.2)
            painter.setPen(QPen(qc("#F5B041", int(125 + 95 * pulse)), 1.9))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(bone_path)

        # 6. Cute micro-emboss paw print on left bone lobe & warm brass stud/fur dot on right lobe.
        self._draw_bone_lobe_details(painter, core, pal)

        # 7. Interior content: Action buttons OR Clock/Countdown readout.
        if state.show_actions:
            self._draw_action_buttons(painter, state, pal)
        else:
            self._draw_clock_content(painter, core, state, pal)

        # 8. Center-bottom terracotta bandana V-collar tip & dangling antique brass suzu bell.
        self._draw_collar_v_and_bell(painter, core, pal, bell_deg, hover_any or alert_active, t)

        # 9. Cheerful golden sparkles on hover or alert (strictly inside canvas).
        if hover_any or alert_active:
            tw1 = 0.65 + 0.35 * math.sin(t * 5.8)
            tw2 = 0.65 + 0.35 * math.sin(t * 5.8 + 2.1)
            draw_four_point_sparkle(
                painter,
                QPointF(core.left() - 2.0, core.top() - 4.0 + math.sin(t * 3.0) * 1.4),
                4.2 * tw1,
                qc("#F8C44C" if not state.is_dark else "#FFE28A", 240),
                rotation_deg=8.0,
                stroke_color=qc(pal["ink_soft"], 165 if not state.is_dark else 110),
                stroke_w=0.65,
            )
            draw_four_point_sparkle(
                painter,
                QPointF(core.center().x() + 18.0, core.bottom() + 9.0 + math.cos(t * 3.6) * 1.0),
                3.4 * tw2,
                qc("#F7CC5E" if not state.is_dark else "#FFF1B8", 235),
                rotation_deg=-10.0,
                stroke_color=qc(pal["ink_soft"], 130 if not state.is_dark else 0),
                stroke_w=0.55 if not state.is_dark else 0.0,
            )
            draw_four_point_sparkle(
                painter,
                QPointF(core.right() + 9.0, core.top() - 3.5),
                3.2 * tw2,
                qc("#F5B841" if not state.is_dark else "#F8C868", 230),
                rotation_deg=14.0,
                stroke_color=qc(pal["ink_soft"], 130 if not state.is_dark else 0),
                stroke_w=0.55 if not state.is_dark else 0.0,
            )

        painter.restore()

    @staticmethod
    def _palette(is_dark: bool) -> dict[str, QColor]:
        if is_dark:
            return {
                "ink": QColor("#1F120C"),
                "ink_soft": QColor("#2D1B12"),
                "shadow": QColor(12, 6, 4),
                "band_hi": QColor("#A64E40"),
                "band_mid": QColor("#87392E"),
                "band_dark": QColor("#63261E"),
                "stitch": QColor("#D9BC97"),
                "face_top": QColor("#4A3124"),
                "face_mid": QColor("#3A251B"),
                "face_bot": QColor("#2C1B14"),
                "inner_rim": QColor("#8C6244"),
                "tile_top": QColor("#593C2C"),
                "tile_bot": QColor("#422B1F"),
                "tile_border": QColor("#8D6446"),
                "icon": QColor("#FBF0DA"),
                "icon_muted": QColor("#DEC6A2"),
                "icon_shadow": QColor(18, 10, 6, 135),
                "pause_top": QColor("#E4AC45"),
                "pause_bot": QColor("#B97922"),
                "hover_top": QColor("#6E4833"),
                "hover_bot": QColor("#523322"),
                "hover_ring": QColor("#F4C466"),
                "fur_hi": QColor("#C6935E"),
                "fur_mid": QColor("#9C6C3E"),
                "paw": QColor("#D4AE83"),
                "bell_hi": QColor("#FFF0B8"),
                "bell_mid": QColor("#CFA048"),
                "bell_dark": QColor("#805421"),
                "bell_slit": QColor("#28160A"),
                "clock_track": QColor("#5D4031"),
                "clock_accent": QColor("#EAB354"),
                "clock_time": QColor("#FBF0DA"),
                "clock_sub": QColor("#CEB08B"),
            }
        return {
            "ink": QColor("#43281A"),
            "ink_soft": QColor("#6A402A"),
            "shadow": QColor(68, 36, 18),
            "band_hi": QColor("#CD7767"),
            "band_mid": QColor("#B76050"),
            "band_dark": QColor("#8E3F33"),
            "stitch": QColor("#F5E7D0"),
            "face_top": QColor("#FDF7EC"),
            "face_mid": QColor("#F6EAD5"),
            "face_bot": QColor("#EAD5B6"),
            "inner_rim": QColor("#C99663"),
            "tile_top": QColor("#FFFDF8"),
            "tile_bot": QColor("#F2E1C4"),
            "tile_border": QColor("#CFA372"),
            "icon": QColor("#43281A"),
            "icon_muted": QColor("#734A33"),
            "icon_shadow": QColor(255, 252, 244, 170),
            "pause_top": QColor("#F9D57C"),
            "pause_bot": QColor("#E19F34"),
            "hover_top": QColor("#FFFDF5"),
            "hover_bot": QColor("#FBE4B5"),
            "hover_ring": QColor("#D67746"),
            "fur_hi": QColor("#E5BD84"),
            "fur_mid": QColor("#C9965E"),
            "paw": QColor("#8A4E3B"),
            "bell_hi": QColor("#FFF3C2"),
            "bell_mid": QColor("#D7AA51"),
            "bell_dark": QColor("#8E612B"),
            "bell_slit": QColor("#2D1A0C"),
            "clock_track": QColor("#E1CCAD"),
            "clock_accent": QColor("#C1634E"),
            "clock_time": QColor("#43281A"),
            "clock_sub": QColor("#845B42"),
        }

    @staticmethod
    def _build_bone_plaque_path(core: QRectF, knob_r: float = 10.8, knob_out: float = 8.8) -> QPainterPath:
        """Build a unified smooth dog-bone plaque silhouette centered on `core`."""
        body = QPainterPath()
        body.addRoundedRect(core, 10.5, 10.5)

        lobes = QPainterPath()
        cy = core.center().y()
        dy = core.height() * 0.30
        lx = core.left() + 2.5 - knob_out * 0.36
        rx = core.right() - 2.5 + knob_out * 0.36
        for cx in (lx, rx):
            for oy in (-dy, dy):
                lobes.addEllipse(QPointF(cx, cy + oy), knob_r, knob_r * 0.96)
        return body.united(lobes).simplified()

    @staticmethod
    def _draw_path_shadow(
        painter: QPainter,
        path: QPainterPath,
        color: QColor,
        base_alpha: int = 34,
    ) -> None:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for i in (3, 2, 1):
            alpha = max(5, int(round(base_alpha / (i * 0.9 + 0.3))))
            painter.save()
            painter.translate(0.0, 1.4 + i * 1.15)
            painter.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), alpha)))
            painter.drawPath(path)
            painter.restore()
        painter.restore()

    @staticmethod
    def _draw_bandana_knot_tails(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
        sway_deg: float,
    ) -> None:
        """Draw the plush knitted bandana knot tails peeking off the right side."""
        painter.save()
        anchor = QPointF(core.right() + 5.0, core.center().y() - 0.5)
        painter.translate(anchor)

        for angle_deg, length, w, dark_shift in (
            (-26.0 + sway_deg, 15.2, 7.8, 0.0),
            (20.0 + sway_deg * 0.72, 13.4, 7.2, 0.14),
        ):
            painter.save()
            painter.rotate(angle_deg)
            tp = QPainterPath()
            tp.moveTo(-2.0, -w * 0.32)
            tp.cubicTo(length * 0.45, -w * 0.62, length * 0.85, -w * 0.36, length, 0.0)
            tp.cubicTo(length * 0.85, w * 0.36, length * 0.45, w * 0.62, -2.0, w * 0.32)
            tp.closeSubpath()
            fill = mix_color(pal["band_mid"], pal["band_dark"], dark_shift)
            painter.setBrush(QBrush(fill))
            painter.setPen(QPen(pal["ink"], 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(tp)

            # Cream knitted stripe across each fluttering bow ear.
            painter.setPen(QPen(qc(pal["stitch"], 215), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(length * 0.46, -w * 0.30), QPointF(length * 0.46, w * 0.30))
            painter.drawLine(QPointF(length * 0.70, -w * 0.19), QPointF(length * 0.70, w * 0.19))
            painter.restore()

        # Tiny snug fabric knot cap connecting the tails to the bone rim.
        painter.setBrush(QBrush(pal["band_hi"]))
        painter.setPen(QPen(pal["ink"], 1.25))
        painter.drawEllipse(QPointF(-0.5, 0.0), 4.0, 4.4)
        painter.restore()

    @staticmethod
    def _draw_knit_stitches(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
        clip_path: QPainterPath,
    ) -> None:
        """Render tiny cream knitted chevron dashes along the top/bottom collar border."""
        painter.save()
        painter.setClipPath(clip_path)
        pen = QPen(qc(pal["stitch"], 225), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        step = 11.0
        x = core.left() + 14.0
        while x < core.right() - 12.0:
            # Top knit chevron row.
            ty = core.top() + 2.3
            painter.drawLine(QPointF(x - 2.3, ty - 0.8), QPointF(x, ty + 1.0))
            painter.drawLine(QPointF(x, ty + 1.0), QPointF(x + 2.3, ty - 0.8))
            # Bottom knit chevron row (skip tiny center slot covered by V-collar tip).
            if abs(x - core.center().x()) > 12.0:
                by = core.bottom() - 2.3
                painter.drawLine(QPointF(x - 2.3, by - 0.8), QPointF(x, by + 1.0))
                painter.drawLine(QPointF(x, by + 1.0), QPointF(x + 2.3, by - 0.8))
            x += step
        painter.restore()

    @staticmethod
    def _draw_bone_lobe_details(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
    ) -> None:
        """Add tactile micro-details on the left/right bone knobs (paw print & brass rivet)."""
        painter.save()
        # Left outer waist: crisp embossed Shiba paw print.
        px = core.left() - 3.2
        py = core.center().y() + 1.0
        painter.setPen(QPen(qc(pal["ink"], 120), 0.55))
        painter.setBrush(QBrush(qc(pal["stitch"], 240)))
        painter.drawEllipse(QPointF(px, py + 1.8), 3.1, 2.4)
        for tx, ty in ((-2.8, -1.6), (-0.8, -3.1), (1.4, -2.7)):
            painter.drawEllipse(QPointF(px + tx, py + ty), 1.25, 1.35)

        # Tiny honey-fur stitch highlight dots on top-left lobe & right lobes.
        painter.setBrush(QBrush(qc(pal["fur_hi"], 210)))
        painter.drawEllipse(QPointF(core.left() - 2.4, core.center().y() - 10.0), 2.4, 1.7)
        painter.drawEllipse(QPointF(core.right() + 1.6, core.center().y() - 10.5), 2.1, 1.6)
        painter.drawEllipse(QPointF(core.right() + 1.8, core.center().y() + 10.5), 2.2, 1.6)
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

            lift_y = -2.0 * hov + (1.4 if pressed else 0.0)
            scale = 0.93 if pressed else (1.0 + 0.05 * hov)
            cx, cy = rect.center().x(), rect.center().y() + lift_y

            painter.save()
            painter.translate(cx, cy)
            painter.scale(scale, scale)
            local = QRectF(-rect.width() * 0.5, -rect.height() * 0.5, rect.width(), rect.height())

            # Warm hover aura behind tile.
            if hov > 0.02 or is_pause_highlight or is_alert_slot:
                aura_col = pal["hover_ring"] if not is_pause_highlight else QColor("#EFA733")
                aura_a = int(max(45 if is_pause_highlight or is_alert_slot else 0, hov * 95))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(qc(aura_col, aura_a)))
                painter.drawRoundedRect(local.adjusted(-2.2, -1.5, 2.2, 2.5), 9.0, 9.0)

            # Rounded-square cream-biscuit ceramic tile.
            grad = QLinearGradient(local.topLeft(), local.bottomLeft())
            if is_pause_highlight or is_alert_slot:
                grad.setColorAt(0.0, pal["pause_top"])
                grad.setColorAt(1.0, pal["pause_bot"])
                border_col = darken(pal["pause_bot"], 0.35) if not state.is_dark else QColor("#FDE19A")
                icon_col = QColor("#3B1F11")
            elif hov > 0.04:
                grad.setColorAt(0.0, mix_color(pal["tile_top"], pal["hover_top"], hov))
                grad.setColorAt(1.0, mix_color(pal["tile_bot"], pal["hover_bot"], hov))
                border_col = mix_color(pal["tile_border"], pal["hover_ring"], hov)
                icon_col = pal["icon"]
            elif is_active_exercise:
                grad.setColorAt(0.0, mix_color(pal["tile_top"], pal["band_hi"], 0.25))
                grad.setColorAt(1.0, mix_color(pal["tile_bot"], pal["band_mid"], 0.20))
                border_col = pal["band_mid"]
                icon_col = pal["icon"]
            else:
                grad.setColorAt(0.0, pal["tile_top"])
                grad.setColorAt(1.0, pal["tile_bot"])
                border_col = pal["tile_border"]
                icon_col = pal["icon_muted"] if idx == 4 and hov < 0.1 else pal["icon"]

            painter.setBrush(QBrush(grad))
            painter.setPen(QPen(border_col, 1.15 + 0.35 * hov))
            painter.drawRoundedRect(local.adjusted(0.6, 0.8, -0.6, -0.8), 7.2, 7.2)

            # Subtle inner cream top highlight on biscuit tile.
            painter.setPen(QPen(qc("#FFFFFF", 165 if not state.is_dark else 35), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(local.left() + 5.0, local.top() + 2.4), QPointF(local.right() - 5.0, local.top() + 2.4))

            # Action icon centered cleanly with crisp espresso contrast.
            icon_rect = QRectF(-7.6, -7.6, 15.2, 15.2)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                icon_col,
                stroke_width=2.05,
                shadow_color=pal["icon_shadow"] if not (is_pause_highlight or is_alert_slot) else None,
                shadow_offset_y=0.75,
            )

            # Tiny golden status bead under slot 0 when paused/resting so state pops unmistakably.
            if is_pause_highlight:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor("#FFF6D4")))
                painter.drawEllipse(QPointF(0.0, local.bottom() - 3.3), 1.5, 1.5)
            elif state.is_resting and idx == 0:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(pal["band_mid"]))
                painter.drawEllipse(QPointF(0.0, local.bottom() - 3.3), 1.5, 1.5)

            painter.restore()

    @staticmethod
    def _draw_clock_content(
        painter: QPainter,
        core: QRectF,
        state: DockState,
        pal: dict[str, QColor],
    ) -> None:
        inner = core.adjusted(5.5, 4.5, -5.5, -4.5)
        draw_clock_mode_layout(
            painter,
            inner,
            state,
            track_color=pal["clock_track"],
            accent_color=pal["clock_accent"],
            time_color=pal["clock_time"],
            clock_color=pal["clock_sub"],
            dot_color=pal["band_mid"],
            ring_size=14.5,
            pad_x=11.0,
            y_offset=-0.2,
        )

    @staticmethod
    def _draw_collar_v_and_bell(
        painter: QPainter,
        core: QRectF,
        pal: dict[str, QColor],
        bell_deg: float,
        glint_bright: bool,
        t: float,
    ) -> None:
        """Draw the signature knitted terracotta bandana V-tip & swinging brass suzu bell."""
        cx = core.center().x()
        tip_top_y = core.bottom() - 3.2
        tip_bot_y = core.bottom() + 4.4

        # 1. Small terracotta bandana V-tip collar point.
        v_path = QPainterPath()
        v_path.moveTo(cx - 11.5, tip_top_y)
        v_path.lineTo(cx + 11.5, tip_top_y)
        v_path.quadTo(cx + 3.5, tip_bot_y - 0.6, cx, tip_bot_y)
        v_path.quadTo(cx - 3.5, tip_bot_y - 0.6, cx - 11.5, tip_top_y)
        v_path.closeSubpath()

        vg = QLinearGradient(cx, tip_top_y, cx, tip_bot_y)
        vg.setColorAt(0.0, pal["band_mid"])
        vg.setColorAt(1.0, pal["band_dark"])
        painter.save()
        painter.setBrush(QBrush(vg))
        painter.setPen(QPen(pal["ink"], 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(v_path)

        # Tiny cream chevron stitch inside V-tip.
        painter.setPen(QPen(qc(pal["stitch"], 220), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(cx - 3.8, tip_top_y + 2.0), QPointF(cx, tip_top_y + 4.1))
        painter.drawLine(QPointF(cx, tip_top_y + 4.1), QPointF(cx + 3.8, tip_top_y + 2.0))
        painter.restore()

        # 2. Swinging antique brass suzu bell on a tiny gold jump ring.
        painter.save()
        painter.translate(cx, tip_bot_y - 0.2)
        painter.rotate(bell_deg)

        # Jump ring.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(pal["bell_dark"], 2.1))
        painter.drawEllipse(QPointF(0.0, 1.5), 2.1, 2.0)
        painter.setPen(QPen(pal["bell_hi"], 0.9))
        painter.drawEllipse(QPointF(0.0, 1.5), 2.1, 2.0)

        bell_c = QPointF(0.0, 7.6)
        bell_r = 5.9

        # Subtle bell shadow.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc(pal["shadow"], 45)))
        painter.drawEllipse(QPointF(0.4, 9.6), bell_r * 0.92, bell_r * 0.68)

        # Metallic radial gradient matching sprite's real antique brass bell.
        bg = QRadialGradient(QPointF(-2.0, 5.2), bell_r * 1.65)
        bg.setColorAt(0.0, pal["bell_hi"])
        bg.setColorAt(0.38, lighten(pal["bell_mid"], 0.14))
        bg.setColorAt(0.75, pal["bell_mid"])
        bg.setColorAt(1.0, pal["bell_dark"])
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(pal["ink"], 1.35))
        painter.drawEllipse(bell_c, bell_r, bell_r * 0.96)

        # Equatorial brass seam rib.
        painter.setPen(QPen(qc(pal["bell_dark"], 185), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(-bell_r + 0.5, 5.2, (bell_r - 0.5) * 2.0, 4.4), 192 * 16, 156 * 16)

        # Classic dark suzu keyhole slit + bottom slot.
        painter.setPen(QPen(pal["bell_slit"], 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(0.0, 9.2), QPointF(0.0, 12.2))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(pal["bell_slit"]))
        painter.drawEllipse(QPointF(0.0, 8.9), 1.35, 1.35)

        # Specular glossy dot on upper-left cheek of bell.
        glint_a = int(215 if glint_bright else 170 + 35 * math.sin(t * 2.8))
        painter.setBrush(QBrush(qc("#FFFFFF", glint_a)))
        painter.drawEllipse(QPointF(-2.2, 5.3), 1.75, 1.25)

        painter.restore()


__all__ = ["ShibaDockRenderer"]
