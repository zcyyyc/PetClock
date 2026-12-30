"""Bespoke dock renderer for `juhuali_normal` (原色菊花梨).

Visual identity drawn directly from `assets/juhuali/rig_normal/`:
- Hand-thrown flared terracotta garden planter ledge resting on a scalloped
  meadow-moss & rich garden-soil lip (echoing her `burrow_peek` mound!).
- Warm apricot-tangerine (#FCBC64) & deep terracotta-russet (#943C24) palette
  with roasted honey-umber outline ink (#52320E) — zero generic pill!
- Left-top corner: twin fresh sprouting spring-lime leaves with a glistening
  dewdrop gently swaying in the breeze.
- Right-top corner: classic marigold-apricot & russet-crimson chrysanthemum
  blossom emblem over olive calyx leaves with swaying butter-gold stamens.
- Base: miniature grass tufts & smooth river pebbles nestled along the mossy lip.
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
_CANVAS_H = 76
_CORE_RECT = QRectF(21.0, 21.0, 182.0, 42.0)
_BUTTON_RECTS = centered_button_rects(
    _CORE_RECT,
    count=5,
    btn_size=27.0,
    gap=6.0,
    y_offset=0.8,
)
_METRICS = DockMetrics(
    canvas_width=_CANVAS_W,
    canvas_height=_CANVAS_H,
    core_rect=_CORE_RECT,
    button_rects=_BUTTON_RECTS,
    anchor_gap=2,
)


def _planter_belly_path() -> QPainterPath:
    """Flared trapezoidal terracotta planter body under the rolled collar lip."""
    path = QPainterPath()
    path.moveTo(24.5, 26.5)
    path.lineTo(199.5, 26.5)
    path.cubicTo(199.5, 42.0, 197.0, 56.5, 190.5, 59.5)
    path.quadTo(188.0, 60.6, 182.0, 60.6)
    path.lineTo(42.0, 60.6)
    path.quadTo(36.0, 60.6, 33.5, 59.5)
    path.cubicTo(27.0, 56.5, 24.5, 42.0, 24.5, 26.5)
    path.closeSubpath()
    return path


def _soil_mound_path() -> QPainterPath:
    """Soft scalloped garden-soil base hugging the bottom of the planter."""
    path = QPainterPath()
    path.moveTo(19.0, 63.0)
    path.cubicTo(23.0, 55.2, 36.0, 55.5, 47.0, 58.0)
    path.cubicTo(74.0, 56.2, 102.0, 57.5, 114.0, 58.2)
    path.cubicTo(140.0, 56.6, 166.0, 56.8, 178.0, 58.0)
    path.cubicTo(190.0, 55.2, 201.0, 55.6, 205.0, 63.0)
    path.cubicTo(196.0, 67.2, 152.0, 67.6, 112.0, 67.2)
    path.cubicTo(72.0, 67.6, 28.0, 67.2, 19.0, 63.0)
    path.closeSubpath()
    return path


class JuhualiNormalDockRenderer(BasePetDockRenderer):
    """Terracotta garden planter ledge with sprouting leaves, mossy soil & marigold bloom."""

    style_key = "juhuali_normal"

    def metrics(self) -> DockMetrics:
        return _METRICS

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        t = float(state.anim_time)
        dark = state.is_dark

        # Palette sampled from assets/juhuali/rig_normal/ & _draw_burrow_mound
        ink_umber = qc("#50310E") if not dark else qc("#261507")
        ink_icon = qc("#4A2909") if not dark else qc("#FFF3DA")
        ink_muted = qc("#7C5426") if not dark else qc("#DFB985")

        # 1. Warm earth-umber drop shadow strictly inside 224x76
        self._draw_warm_shadow(painter, dark)

        # 2. Meadow-moss & garden soil mound hugging bottom of planter
        self._draw_soil_and_moss_base(painter, t, dark, ink_umber)

        # 3. Flared terracotta planter belly with wheel-thrown clay texture & side ribs
        belly_path = _planter_belly_path()
        belly_grad = QLinearGradient(0.0, 26.5, 0.0, 60.8)
        if dark:
            belly_grad.setColorAt(0.0, qc("#9B552E"))
            belly_grad.setColorAt(0.45, qc("#7A3E20"))
            belly_grad.setColorAt(1.0, qc("#552814"))
        else:
            belly_grad.setColorAt(0.0, qc("#E79C60"))
            belly_grad.setColorAt(0.48, qc("#C9713E"))
            belly_grad.setColorAt(1.0, qc("#A24E27"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(belly_grad))
        painter.drawPath(belly_path)

        # Terracotta surface ribs & organic clay flecks clipped to belly
        painter.save()
        painter.setClipPath(belly_path)
        # Cast shadow beneath overhanging collar lip
        lip_shadow = QLinearGradient(0.0, 26.5, 0.0, 32.5)
        lip_shadow.setColorAt(0.0, qc("#5A2610", 110 if not dark else 150))
        lip_shadow.setColorAt(1.0, qc("#5A2610", 0))
        painter.fillRect(QRectF(20.0, 26.0, 185.0, 7.0), lip_shadow)

        # Left & right ceramic handle ribs
        for rx in (27.6, 196.4):
            painter.setPen(QPen(qc("#FFE4BA", 72 if not dark else 34), 1.3))
            painter.drawLine(QPointF(rx, 30.0), QPointF(rx + (2.0 if rx < 100 else -2.0), 56.0))
            painter.setPen(QPen(qc("#6E3015", 72), 1.1))
            painter.drawLine(QPointF(rx + (1.4 if rx < 100 else -1.4), 30.0), QPointF(rx + (3.4 if rx < 100 else -3.4), 56.0))

        # Tiny clay speckles
        fleck = qc("#5C2D12", 52 if not dark else 75)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(fleck))
        for fx, fy, fr in ((32.5, 49.0, 0.9), (191.0, 52.0, 1.0), (112.0, 59.0, 1.1), (66.0, 58.6, 0.9), (156.0, 59.2, 0.85)):
            painter.drawEllipse(QPointF(fx, fy), fr, fr * 0.8)
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        if dark:
            painter.setPen(QPen(qc("#F4C06C", 130), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(belly_path)
        painter.setPen(QPen(ink_umber, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(belly_path)

        # 4. Recessed sunlit-cream biscuit inlay panel holding the 5 action medallions
        inlay_rect = QRectF(30.0, 27.6, 164.0, 30.6)
        inlay_grad = QLinearGradient(0.0, inlay_rect.top(), 0.0, inlay_rect.bottom())
        if dark:
            inlay_grad.setColorAt(0.0, qc("#362619"))
            inlay_grad.setColorAt(0.55, qc("#2B1E14"))
            inlay_grad.setColorAt(1.0, qc("#241910"))
        else:
            inlay_grad.setColorAt(0.0, qc("#FFFDF2"))
            inlay_grad.setColorAt(0.52, qc("#FDEEC4"))
            inlay_grad.setColorAt(1.0, qc("#F6D997"))
        painter.setBrush(QBrush(inlay_grad))
        painter.setPen(QPen(qc("#7C3B1C", 165) if not dark else qc("#D69448", 110), 1.15))
        painter.drawRoundedRect(inlay_rect, 8.2, 8.2)

        # Wheel-thrown subtle glaze lines inside cream inlay
        painter.save()
        clip_in = QPainterPath()
        clip_in.addRoundedRect(inlay_rect, 8.2, 8.2)
        painter.setClipPath(clip_in)
        # Inner top edge recess shadow
        painter.setPen(QPen(qc("#8C5222", 42 if not dark else 95), 2.0))
        painter.drawLine(QPointF(inlay_rect.left() + 4.0, inlay_rect.top() + 0.8), QPointF(inlay_rect.right() - 4.0, inlay_rect.top() + 0.8))
        # Subtle warm horizontal glaze striations
        painter.setPen(QPen(qc("#E4A848", 34 if not dark else 22), 0.9))
        painter.drawLine(QPointF(inlay_rect.left() + 6.0, 37.5), QPointF(inlay_rect.right() - 6.0, 37.0))
        painter.drawLine(QPointF(inlay_rect.left() + 10.0, 49.0), QPointF(inlay_rect.right() - 10.0, 49.4))
        painter.restore()

        # 5. Rolled overhanging terracotta collar lip (classic flower-pot silhouette!)
        lip_rect = QRectF(20.5, 20.8, 183.0, 7.6)
        lip_grad = QLinearGradient(0.0, lip_rect.top(), 0.0, lip_rect.bottom())
        if dark:
            lip_grad.setColorAt(0.0, qc("#DC9054"))
            lip_grad.setColorAt(0.45, qc("#A95C30"))
            lip_grad.setColorAt(1.0, qc("#6E3619"))
        else:
            lip_grad.setColorAt(0.0, qc("#FFE3B0"))
            lip_grad.setColorAt(0.42, qc("#EC9D5E"))
            lip_grad.setColorAt(1.0, qc("#C36835"))
        painter.setBrush(QBrush(lip_grad))
        painter.setPen(QPen(ink_umber, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawRoundedRect(lip_rect, 3.9, 3.9)

        # Warm top sunlight highlight along rolled lip
        painter.setPen(QPen(qc("#FFF5D4", 175 if not dark else 108), 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(30.0, 22.7), QPointF(190.0, 22.7))

        # Tiny embossed marigold stud trio centered on rolled lip (handmade planter craft)
        for ox, rx in ((-7.2, 1.0), (0.0, 1.35), (7.2, 1.0)):
            painter.setPen(QPen(qc("#7A3214", 185) if not dark else qc("#3C1C0A", 210), 0.7))
            painter.setBrush(QBrush(qc("#FCE070", 230) if ox == 0.0 else qc("#F6B458", 215)))
            painter.drawEllipse(QPointF(112.0 + ox, 24.6), rx, 1.0 if ox == 0.0 else 0.85)

        # 6. Action medallions OR matching clock readout
        if state.show_actions:
            self._draw_medallions(painter, state, dark, ink_icon, ink_umber)
        else:
            track_c = qc("#E6CFA0", 210) if not dark else qc("#4D3624", 220)
            accent_c = qc("#7FB842") if state.is_paused else qc("#E69228")
            if state.phase == "stand_alert" or state.active_alert_kind == "stand":
                accent_c = qc("#B93D22")
            elif state.active_alert_kind == "memo":
                accent_c = qc("#DE8B1E")
            dot_c = qc("#B45D30", 190) if not dark else qc("#F5BC62", 190)
            draw_clock_mode_layout(
                painter,
                inlay_rect,
                state,
                track_color=track_c,
                accent_color=accent_c,
                time_color=ink_icon,
                clock_color=ink_muted,
                dot_color=dot_c,
                ring_size=14.6,
                pad_x=9.5,
                y_offset=0.2,
            )

        # 7. Foreground organic props: left sprouting leaves + dewdrop, right marigold bloom
        self._draw_sprouting_leaves(painter, t, dark, ink_umber, state.is_dock_hovered)
        self._draw_marigold_blossom(painter, t, dark, ink_umber, state.is_dock_hovered)

        # 8. Warm drifting sunlit pollen motes
        self._draw_pollen_motes(painter, t, dark)

        painter.restore()

    def _draw_warm_shadow(self, painter: QPainter, dark: bool) -> None:
        rgb = (48, 28, 12) if not dark else (10, 6, 3)
        base_a = 30 if not dark else 48
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for dx, dy, h_s, a_mul in ((0.0, 1.8, 9.0, 0.92), (0.0, 3.2, 9.8, 0.50), (0.0, 4.4, 10.2, 0.24)):
            painter.setBrush(QBrush(QColor(rgb[0], rgb[1], rgb[2], int(base_a * a_mul))))
            painter.drawEllipse(QRectF(19.0 - dx, 62.0 + dy - h_s * 0.45, 186.0 + dx * 2.0, h_s))
        painter.restore()

    def _draw_soil_and_moss_base(
        self, painter: QPainter, t: float, dark: bool, ink_umber: QColor
    ) -> None:
        mound = _soil_mound_path()
        sg = QLinearGradient(0.0, 55.0, 0.0, 67.5)
        if dark:
            sg.setColorAt(0.0, qc("#6E5238"))
            sg.setColorAt(0.45, qc("#543D28"))
            sg.setColorAt(1.0, qc("#3D2B1B"))
        else:
            sg.setColorAt(0.0, qc("#A7815A"))
            sg.setColorAt(0.45, qc("#8A6442"))
            sg.setColorAt(1.0, qc("#6E4E31"))
        painter.setPen(QPen(ink_umber, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(sg))
        painter.drawPath(mound)

        # Meadow-moss scalloped trim hugging top shoulders of the soil mound
        painter.save()
        painter.setClipPath(mound)
        moss_g = QLinearGradient(0.0, 54.0, 0.0, 62.0)
        moss_g.setColorAt(0.0, qc("#A8D66A") if not dark else qc("#68983C"))
        moss_g.setColorAt(1.0, qc("#659A3D") if not dark else qc("#3D6424"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(moss_g))
        moss = QPainterPath()
        moss.moveTo(16.0, 60.2)
        for sx in range(18, 206, 16):
            moss.quadTo(sx + 8.0, 56.2 if ((sx // 16) % 2 == 0) else 57.6, sx + 16.0, 60.2)
        moss.lineTo(208.0, 53.0)
        moss.lineTo(16.0, 53.0)
        moss.closeSubpath()
        painter.drawPath(moss)
        painter.restore()

        # Re-stroke clean soil bottom silhouette
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(ink_umber, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(mound)

        # Smooth river pebbles nestled cleanly along soil lip
        pebbles = (
            (31.5, 62.8, 3.2, 1.9, "#D8C6A8"),
            (38.0, 63.8, 2.0, 1.3, "#B89B76"),
            (189.0, 63.2, 3.4, 1.9, "#CDB795"),
            (181.8, 64.2, 2.0, 1.25, "#9C8262"),
        )
        for px, py, rx, ry, hx in pebbles:
            col = darken(hx, 0.28) if dark else qc(hx)
            painter.setPen(QPen(ink_umber, 0.9))
            painter.setBrush(QBrush(col))
            painter.drawEllipse(QPointF(px, py), rx, ry)

        # Cute swaying meadow grass tufts on outer left & right corners
        sway = math.sin(t * 2.0 + 0.5) * 1.4
        grass_col = qc("#7EB848") if not dark else qc("#5B8E32")
        grass_hi = qc("#C6EA7A") if not dark else qc("#8CC052")
        for gx, dx in ((21.5, -1.0), (202.5, 1.0)):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for w_mul, col in ((2.6, ink_umber), (1.4, grass_col)):
                tuft = QPainterPath()
                tuft.moveTo(gx, 60.5)
                tuft.quadTo(gx + dx * 2.6 + sway * 0.4, 54.0, gx + dx * 6.8 + sway, 51.0)
                tuft.moveTo(gx + dx * 1.5, 61.5)
                tuft.quadTo(gx + dx * 4.8 + sway * 0.5, 56.8, gx + dx * 8.6 + sway * 0.8, 56.2)
                painter.setPen(QPen(col, w_mul, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawPath(tuft)
            painter.setPen(QPen(grass_hi, 0.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(gx + dx * 1.2, 57.8), QPointF(gx + dx * 5.6 + sway * 0.8, 52.0))

    def _draw_medallions(
        self,
        painter: QPainter,
        state: DockState,
        dark: bool,
        ink_icon: QColor,
        ink_umber: QColor,
    ) -> None:
        actions = state.actions
        for idx, base_rect in enumerate(_BUTTON_RECTS):
            spec = actions[idx]
            h = state.hover_amount(idx)
            pressed = state.pressed_index == idx

            lift_y = -1.9 * h + (1.2 if pressed else 0.0)
            scale = 1.0 + 0.03 * h - (0.075 if pressed else 0.0)
            cx, cy = base_rect.center().x(), base_rect.center().y() + lift_y
            bw, bh = base_rect.width() * scale, base_rect.height() * scale
            rect = QRectF(cx - bw * 0.5, cy - bh * 0.5, bw, bh)

            # Warm golden-amber hover halo
            if h > 0.02 and not pressed:
                glow_r = rect.width() * 0.82
                gg = QRadialGradient(QPointF(cx, cy), glow_r)
                gg.setColorAt(0.0, qc("#FFC848", int(120 * h)))
                gg.setColorAt(0.65, qc("#FC9D42", int(46 * h)))
                gg.setColorAt(1.0, qc("#FC9D42", 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(gg))
                painter.drawEllipse(QPointF(cx, cy), glow_r, glow_r * 0.9)

            is_slot0 = idx == 0
            is_pause_state = state.phase == "paused" or (state.is_paused and state.phase != "exercising")
            is_ex_paused = state.phase == "exercising" and state.exercise_paused

            if is_slot0 and (is_pause_state or is_ex_paused):
                top_c = qc("#E5F6BC") if not dark else qc("#4E6B28")
                bot_c = qc("#A7D056") if not dark else qc("#354C1A")
                bdr_c = qc("#4F7D20", 220) if not dark else qc("#B8DE68", 215)
                icon_c = qc("#2B4812") if not dark else qc("#F2FCE0")
                lip_c = qc("#6B9634", 190)
            elif is_slot0 and state.phase in ("breaking", "away_resting"):
                top_c = qc("#E2F5CC") if not dark else qc("#3D6430")
                bot_c = qc("#9ED472") if not dark else qc("#294620")
                bdr_c = qc("#487C2C", 215) if not dark else qc("#A5E07A", 215)
                icon_c = qc("#244418") if not dark else qc("#ECFBE2")
                lip_c = qc("#5F9240", 190)
            elif is_slot0 and state.phase == "exercising":
                top_c = qc("#FFE8A6") if not dark else qc("#7C4E1E")
                bot_c = qc("#F6B64E") if not dark else qc("#5B3612")
                bdr_c = qc("#9A421E", 220) if not dark else qc("#F8C868", 220)
                icon_c = qc("#4B2308") if not dark else qc("#FFF5DC")
                lip_c = qc("#B86B22", 200)
            elif is_slot0:
                # Active running sunlit marigold-amber medallion!
                top_c = qc("#FFEBA0") if not dark else qc("#8C5818")
                bot_c = qc("#F5B040") if not dark else qc("#633A10")
                bdr_c = qc("#9E481E", 220) if not dark else qc("#FCD06C", 220)
                icon_c = qc("#492507") if not dark else qc("#FFF7DF")
                lip_c = qc("#BC7020", 200)
            else:
                if dark:
                    top_c = mix_color(qc("#4A3522"), qc("#9A6522"), h * 0.45)
                    bot_c = mix_color(qc("#342416"), qc("#744414"), h * 0.35)
                    bdr_c = mix_color(qc("#A47644", 125), qc("#FCD06C"), h)
                    icon_c = mix_color(ink_icon, qc("#FFFCE8"), h * 0.25)
                    lip_c = qc("#1A1008", 170)
                else:
                    top_c = mix_color(qc("#FFFFFF"), qc("#FFF0B0"), h * 0.85)
                    bot_c = mix_color(qc("#FBE7B2"), qc("#F6C256"), h * 0.72)
                    bdr_c = mix_color(qc("#CC9A52", 160), qc("#943C24"), h)
                    icon_c = mix_color(ink_icon, qc("#7A2C14"), h * 0.35)
                    lip_c = qc("#C9924A", 145)

            if pressed:
                top_c = darken(top_c, 0.08)
                bot_c = darken(bot_c, 0.10)

            # Tactile ceramic medallion thickness lip underneath
            if not pressed:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(lip_c))
                painter.drawRoundedRect(rect.translated(0.0, 1.3), 8.0, 8.0)

            tile_g = QLinearGradient(0.0, rect.top(), 0.0, rect.bottom())
            tile_g.setColorAt(0.0, top_c)
            tile_g.setColorAt(1.0, bot_c)
            painter.setBrush(QBrush(tile_g))
            painter.setPen(QPen(bdr_c, 1.15 + 0.35 * h))
            painter.drawRoundedRect(rect, 8.0, 8.0)

            # Inner warm glaze sheen at top edge
            spec_r = rect.adjusted(2.8, 1.4, -2.8, -rect.height() * 0.56)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(qc("#FFFFFF", (150 if not dark else 34) if not pressed else 36)))
            painter.drawRoundedRect(spec_r, 4.0, 4.0)

            icon_s = 14.6 * scale
            icon_rect = QRectF(cx - icon_s * 0.5, cy - icon_s * 0.5, icon_s, icon_s)
            sh_c = qc("#FFFDF0", 145) if not dark else qc("#120A04", 125)
            draw_dock_icon(
                painter,
                spec.icon_name,
                icon_rect,
                icon_c,
                stroke_width=1.95,
                shadow_color=sh_c,
                shadow_offset_y=0.75,
            )

            # Tiny active status dot on slot 0
            if is_slot0:
                dx = rect.right() - 4.0
                dy = rect.top() + 4.0
                if is_pause_state or is_ex_paused:
                    dot_c = qc("#EBFCA8")
                    dot_rim = qc("#3F6212", 210)
                elif state.phase in ("breaking", "away_resting"):
                    dot_c = qc("#FEF08A")
                    dot_rim = qc("#4D7C0F", 210)
                else:
                    dot_c = qc("#FFFCE2")
                    dot_rim = qc("#943C24", 210)
                painter.setPen(QPen(dot_rim, 0.75))
                painter.setBrush(QBrush(dot_c))
                painter.drawEllipse(QPointF(dx, dy), 1.85, 1.85)

            # Warm golden pollen pop above hovered medallion
            if h > 0.25:
                draw_four_point_sparkle(
                    painter,
                    QPointF(cx + 7.5, rect.top() - 2.6 - 1.4 * h),
                    3.0 * h,
                    qc("#FFE88A", int(245 * h)),
                    rotation_deg=8.0 + math.sin(state.anim_time * 3.8 + idx) * 12.0,
                    stroke_color=qc("#943C24", int(155 * h)),
                    stroke_w=0.55,
                )

    def _draw_sprouting_leaves(
        self,
        painter: QPainter,
        t: float,
        dark: bool,
        ink_umber: QColor,
        dock_hovered: bool,
    ) -> None:
        """Two fresh sprouting garden leaves + glistening dewdrop on left terracotta lip."""
        sway = math.sin(t * 2.0 + 0.3) * (3.6 if dock_hovered else 2.2)
        stem_base = QPointF(26.5, 22.0)

        # Tiny curved olive-brown stem
        stem = QPainterPath()
        stem.moveTo(stem_base.x(), stem_base.y())
        stem.quadTo(stem_base.x() - 2.0, 18.4, stem_base.x() - 3.2 + sway * 0.2, 15.6)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(ink_umber, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(stem)
        painter.setPen(QPen(qc("#70A43A") if not dark else qc("#5B8A2E"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(stem)

        leaf_hi = qc("#BCE862") if not dark else qc("#7FB83E")
        leaf_lo = qc("#72AA30") if not dark else qc("#4D7E22")
        vein = qc("#F6FCE4", 185)
        # Left curling sprout leaf
        draw_simple_leaf(
            painter,
            QPointF(23.0 + sway * 0.2, 16.4),
            12.4,
            4.2,
            -150.0 + sway,
            leaf_hi,
            vein,
            ink_umber,
            1.35,
        )
        # Upward sunlit sprout leaf
        draw_simple_leaf(
            painter,
            QPointF(24.0 + sway * 0.2, 16.0),
            11.0,
            4.0,
            -54.0 - sway * 0.85,
            leaf_lo,
            vein,
            ink_umber,
            1.35,
        )
        # Little terracotta soil notch dot anchoring the sprout
        painter.setPen(QPen(ink_umber, 0.9))
        painter.setBrush(QBrush(qc("#845E3B")))
        painter.drawEllipse(QPointF(26.2, 21.8), 3.0, 1.4)

        # Glistening tiny morning dewdrop bobbing gently near the left leaf tip
        bob = math.sin(t * 2.6 + 0.8) * 1.0
        dx, dy = 12.6, 21.8 + bob
        drop = QPainterPath()
        drop.moveTo(dx, dy - 3.2)
        drop.cubicTo(dx + 2.6, dy + 0.2, dx + 2.2, dy + 3.0, dx, dy + 3.0)
        drop.cubicTo(dx - 2.2, dy + 3.0, dx - 2.6, dy + 0.2, dx, dy - 3.2)
        dg = QLinearGradient(dx, dy - 3.0, dx, dy + 3.0)
        dg.setColorAt(0.0, qc("#FFFFFF", 240))
        dg.setColorAt(0.55, qc("#DDF5FA", 220))
        dg.setColorAt(1.0, qc("#FDEFA8", 215))
        painter.setPen(QPen(qc("#5D7A4E", 190), 0.9))
        painter.setBrush(QBrush(dg))
        painter.drawPath(drop)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFFFFF", 240)))
        painter.drawEllipse(QPointF(dx - 0.7, dy + 0.2), 0.75, 0.95)

    def _draw_marigold_blossom(
        self,
        painter: QPainter,
        t: float,
        dark: bool,
        ink_umber: QColor,
        dock_hovered: bool,
    ) -> None:
        """Classic apricot-orange & russet-crimson chrysanthemum corner bloom."""
        center = QPointF(199.6, 20.6)
        sway = math.sin(t * 1.8 + 0.9) * (3.2 if dock_hovered else 1.8)

        # Back olive-garden calyx leaves
        draw_simple_leaf(
            painter,
            QPointF(200.4, 24.0),
            15.6,
            4.6,
            18.0 + sway * 0.6,
            qc("#587C38") if not dark else qc("#3D5B26"),
            qc("#CFE0B2", 145),
            ink_umber,
            1.3,
        )
        draw_simple_leaf(
            painter,
            QPointF(198.6, 20.8),
            14.0,
            4.2,
            -36.0 + sway * 0.5,
            qc("#46642D") if not dark else qc("#31491F"),
            qc("#C4D8A4", 135),
            ink_umber,
            1.25,
        )

        painter.save()
        painter.translate(center)
        painter.rotate(sway)
        painter.scale(0.95, 0.95)

        # Swaying tiny butter-gold stamens matching rig_normal/stamen.png
        for sx, tx, ty, rot_b in ((-1.0, -4.6, -12.8, -16.0), (1.0, 5.2, -12.2, 22.0)):
            wob = math.sin(t * 2.5 + (0.0 if sx < 0 else 1.3)) * 1.3
            st = QPainterPath()
            st.moveTo(sx * 1.1, -1.8)
            st.quadTo(sx * 2.0 + wob * 0.4, -7.2, tx + wob, ty)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(ink_umber, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(st)
            painter.setPen(QPen(qc("#FCDC6C"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawPath(st)
            painter.save()
            painter.translate(tx + wob, ty)
            painter.rotate(rot_b + wob * 3.0)
            tip = QPainterPath()
            tip.moveTo(-2.9, -0.7)
            tip.quadTo(0.0, -2.4, 2.9, -0.7)
            tip.quadTo(1.5, 1.2, 0.0, 1.4)
            tip.quadTo(-1.5, 1.2, -2.9, -0.7)
            tip.closeSubpath()
            painter.setPen(QPen(ink_umber, 0.9))
            painter.setBrush(QBrush(qc("#FCE88A")))
            painter.drawPath(tip)
            painter.restore()

        # Apricot-tangerine marigold rounded petals
        for ang, plen, pwid in ((-148.0, 10.2, 4.7), (-95.0, 9.6, 4.5), (-32.0, 10.6, 4.8), (34.0, 10.4, 4.7), (105.0, 9.4, 4.4), (160.0, 9.8, 4.6)):
            painter.save()
            painter.rotate(ang)
            pp = QPainterPath()
            pp.moveTo(0.0, 0.0)
            pp.cubicTo(plen * 0.30, -pwid, plen * 0.88, -pwid * 0.92, plen, -pwid * 0.14)
            pp.quadTo(plen + 1.1, 0.0, plen * 0.96, pwid * 0.28)
            pp.cubicTo(plen * 0.82, pwid * 0.92, plen * 0.26, pwid * 0.92, 0.0, 0.0)
            pg = QLinearGradient(0.0, 0.0, plen, 0.0)
            pg.setColorAt(0.0, qc("#E09446"))
            pg.setColorAt(0.45, qc("#FECA74"))
            pg.setColorAt(1.0, qc("#F5AD54"))
            painter.setBrush(QBrush(pg))
            painter.setPen(QPen(ink_umber, 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(pp)
            painter.restore()

        # Deep terracotta-russet narrow ribbon petals (signature rig_normal accent!)
        for ang, plen, pwid in ((-122.0, 10.8, 2.5), (-6.0, 11.2, 2.6), (134.0, 9.6, 2.4)):
            painter.save()
            painter.rotate(ang)
            rp = QPainterPath()
            rp.moveTo(1.2, 0.0)
            rp.cubicTo(plen * 0.42, -pwid * 1.15, plen * 0.88, -pwid * 0.72, plen, pwid * 0.50)
            rp.cubicTo(plen * 0.74, pwid * 0.92, plen * 0.30, pwid * 0.50, 1.2, 0.0)
            rg = QLinearGradient(0.0, 0.0, plen, 0.0)
            rg.setColorAt(0.0, qc("#782C18"))
            rg.setColorAt(0.55, qc("#A64428"))
            rg.setColorAt(1.0, qc("#CC6136"))
            painter.setBrush(QBrush(rg))
            painter.setPen(QPen(ink_umber, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(rp)
            painter.restore()

        # Sunny butter-gold flower heart
        cg = QRadialGradient(QPointF(-1.1, -1.1), 5.2)
        cg.setColorAt(0.0, qc("#FFF8AE"))
        cg.setColorAt(0.60, qc("#FCDC6C"))
        cg.setColorAt(1.0, qc("#C99220"))
        painter.setBrush(QBrush(cg))
        painter.setPen(QPen(ink_umber, 1.15))
        painter.drawEllipse(QPointF(0.0, 0.0), 4.6, 4.2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(qc("#FFFFFF", 170 if not dark else 130)))
        painter.drawEllipse(QPointF(-1.3, -1.2), 1.4, 1.0)

        painter.restore()

    def _draw_pollen_motes(self, painter: QPainter, t: float, dark: bool) -> None:
        motes = (
            (66.0, 11.2, 2.5, "#FFE89A", 0.4, 1.7),
            (138.0, 10.6, 2.7, "#FFC978", 2.0, 1.9),
            (164.0, 13.5, 1.9, "#FFE89A", 3.5, 2.2),
            (78.0, 68.2, 1.7, "#F8C864", 1.1, 1.5),
        )
        for mx, my, mr, hx, ph, spd in motes:
            pulse = 0.55 + 0.45 * math.sin(t * spd + ph)
            dy = math.sin(t * (spd * 0.7) + ph) * 1.3
            painter.setPen(Qt.PenStyle.NoPen)
            glow = QRadialGradient(QPointF(mx, my + dy), mr * 1.8)
            glow.setColorAt(0.0, qc(hx, int((165 if not dark else 200) * pulse)))
            glow.setColorAt(1.0, qc(hx, 0))
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(QPointF(mx, my + dy), mr * 1.8, mr * 1.8)
            painter.setBrush(QBrush(qc("#FFFDF0", int(215 * pulse))))
            painter.drawEllipse(QPointF(mx, my + dy), mr * 0.52, mr * 0.52)
