"""Bespoke adaptive celestial-polaroid / atelier gallery dock for 自定义宠物 (`custom`).

Harmonizes its rim glow, viewfinder corner brackets, top opal stud, active tiles,
and prismatic sheen dynamically from the dominant accent extracted from the active
custom avatar image (cached by path + mtime_ns + palette). Falls back to a refined
gallery obsidian-slate / alabaster + champagne-gold + iridescent opal palette when
no custom image is present.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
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
    contrast_ink,
    darken,
    dock_font,
    draw_dock_icon,
    draw_four_point_sparkle,
    draw_progress_ring,
    draw_soft_shadow,
    extract_palette_from_image,
    lighten,
    mix_color,
    qc,
)

_CANVAS_W = 224
_CANVAS_H = 72
_CORE_RECT = QRectF(20.0, 17.0, 184.0, 39.0)
_BTN_SIZE = 28.0
_BTN_GAP = 5.5
_BUTTON_RECTS = centered_button_rects(
    _CORE_RECT, count=5, btn_size=_BTN_SIZE, gap=_BTN_GAP, y_offset=-1.5
)

# Signature fallback palette: warm obsidian-slate + champagne-gold + iridescent opal starlight
_FALLBACK_PRIMARY = "#E3C27A"
_FALLBACK_SECONDARY = "#9AD6FA"
_FALLBACK_TERTIARY = "#EAC8F7"


def _chamfer_rect_path(rect: QRectF, c_tl: float, c_tr: float | None = None, c_br: float | None = None, c_bl: float | None = None) -> QPainterPath:
    """Create a crisp architectural chamfered octagon-rectangle QPainterPath."""
    tl = c_tl
    tr = tl if c_tr is None else c_tr
    br = tl if c_br is None else c_br
    bl = tl if c_bl is None else c_bl
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    p = QPainterPath()
    p.moveTo(x0 + tl, y0)
    p.lineTo(x1 - tr, y0)
    p.lineTo(x1, y0 + tr)
    p.lineTo(x1, y1 - br)
    p.lineTo(x1 - br, y1)
    p.lineTo(x0 + bl, y1)
    p.lineTo(x0, y1 - bl)
    p.lineTo(x0, y0 + tl)
    p.closeSubpath()
    return p


def _tune_jewelry_accent(color: QColor, is_dark: bool) -> QColor:
    """Clamp HSV saturation/value into a balanced luminous jewelry band for any avatar hue."""
    h = color.hsvHue()
    s = color.hsvSaturationF()
    v = color.valueF()
    if h < 0 or s < 0.08:
        # Neutral/monochrome avatar -> warm champagne-gold accent
        return QColor("#E5C47B") if is_dark else QColor("#B98E3F")
    tuned_s = max(0.32, min(0.76, s))
    tuned_v = max(0.76, min(0.96, v)) if is_dark else max(0.46, min(0.82, v))
    return QColor.fromHsvF(h / 360.0, tuned_s, tuned_v, 1.0)


def _draw_corner_bracket(
    painter: QPainter,
    corner: QPointF,
    sx: float,
    sy: float,
    arm: float,
    chamfer_step: float,
    color: QColor,
    width: float = 1.65,
) -> None:
    """Paint one offset camera-viewfinder / polaroid corner framing bracket."""
    p = QPainterPath()
    p.moveTo(corner.x() + sx * arm, corner.y())
    p.lineTo(corner.x() + sx * chamfer_step, corner.y())
    p.lineTo(corner.x(), corner.y() + sy * chamfer_step)
    p.lineTo(corner.x(), corner.y() + sy * arm)
    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(p)
    painter.restore()


def _draw_opal_diamond(
    painter: QPainter,
    center: QPointF,
    rx: float,
    ry: float,
    primary: QColor,
    secondary: QColor,
    outline: QColor,
) -> None:
    """Paint a crisp faceted diamond gem tinted to the avatar's harmonized palette."""
    p = QPainterPath()
    p.moveTo(center.x(), center.y() - ry)
    p.lineTo(center.x() + rx, center.y())
    p.lineTo(center.x(), center.y() + ry)
    p.lineTo(center.x() - rx, center.y())
    p.closeSubpath()

    grad = QLinearGradient(center.x() - rx, center.y() - ry, center.x() + rx, center.y() + ry)
    grad.setColorAt(0.0, lighten(secondary, 0.55))
    grad.setColorAt(0.48, lighten(primary, 0.25))
    grad.setColorAt(1.0, darken(primary, 0.16))

    painter.save()
    painter.setBrush(QBrush(grad))
    painter.setPen(QPen(outline, 0.95, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(p)
    # Upper-left facet sheen
    f = QPainterPath()
    f.moveTo(center.x(), center.y() - ry + 0.6)
    f.lineTo(center.x() + rx * 0.18, center.y())
    f.lineTo(center.x() - rx + 0.7, center.y())
    f.closeSubpath()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 195))
    painter.drawPath(f)
    painter.restore()


class CustomDockRenderer(BasePetDockRenderer):
    """Bespoke adaptive celestial-polaroid & gallery-charm frame dock for `custom`."""

    style_key: str = "custom"

    def __init__(self) -> None:
        self._avatar_path: str = ""
        self._explicit_palette: tuple[str, ...] = ()
        self._cache_key: tuple[str, int, tuple[str, ...]] | None = None
        self._cached_hexes: tuple[str, ...] = ()

    def metrics(self) -> DockMetrics:
        return DockMetrics(
            canvas_width=_CANVAS_W,
            canvas_height=_CANVAS_H,
            core_rect=QRectF(_CORE_RECT),
            button_rects=_BUTTON_RECTS,
            anchor_gap=2,
        )

    def update_custom_accent(
        self,
        avatar_path: str = "",
        palette: Sequence[str] = (),
    ) -> None:
        self._avatar_path = str(avatar_path or "")
        self._explicit_palette = tuple(str(c) for c in palette if c)
        self._cache_key = None

    def _resolve_hex_palette(self, state: DockState) -> tuple[str, ...]:
        # Prefer live state fields, falling back to values pushed via update_custom_accent()
        avatar_path = str(state.custom_avatar_path or self._avatar_path or "")
        explicit = tuple(str(c) for c in (state.custom_palette or self._explicit_palette) if c)

        mtime_ns = 0
        if avatar_path and not explicit:
            try:
                p = Path(avatar_path)
                if p.is_file():
                    mtime_ns = p.stat().st_mtime_ns
            except OSError:
                mtime_ns = 0

        key = (avatar_path, mtime_ns, explicit)
        if key == self._cache_key:
            return self._cached_hexes

        resolved: list[str] = []
        if explicit:
            resolved = [c for c in explicit if QColor(c).isValid()]
        elif avatar_path and mtime_ns > 0:
            resolved = extract_palette_from_image(avatar_path, max_colors=4)

        self._cache_key = key
        self._cached_hexes = tuple(resolved)
        return self._cached_hexes

    def _build_tokens(self, state: DockState) -> dict[str, QColor]:
        is_dark = state.is_dark
        hexes = self._resolve_hex_palette(state)
        has_custom = bool(hexes)

        raw_p = qc(hexes[0]) if len(hexes) >= 1 and QColor(hexes[0]).isValid() else qc(_FALLBACK_PRIMARY)
        raw_s = qc(hexes[1]) if len(hexes) >= 2 and QColor(hexes[1]).isValid() else (
            qc(_FALLBACK_SECONDARY) if not has_custom else QColor.fromHsv(
                (raw_p.hsvHue() + 48) % 360 if raw_p.hsvHue() >= 0 else 205,
                max(88, min(195, raw_p.hsvSaturation())),
                max(175, min(244, raw_p.value())),
            )
        )
        raw_t = qc(hexes[2]) if len(hexes) >= 3 and QColor(hexes[2]).isValid() else (
            qc(_FALLBACK_TERTIARY) if not has_custom else QColor.fromHsv(
                (raw_p.hsvHue() + 295) % 360 if raw_p.hsvHue() >= 0 else 290,
                max(72, min(165, raw_p.hsvSaturation())),
                max(185, min(246, raw_p.value())),
            )
        )

        primary = _tune_jewelry_accent(raw_p, is_dark) if has_custom else qc(_FALLBACK_PRIMARY)
        secondary = _tune_jewelry_accent(raw_s, is_dark) if has_custom else qc(_FALLBACK_SECONDARY)
        tertiary = _tune_jewelry_accent(raw_t, is_dark) if has_custom else qc(_FALLBACK_TERTIARY)

        # Gallery frame base stays effortlessly crisp & iconic across ANY hue
        if is_dark:
            body_top = mix_color("#2A2E3B", darken(primary, 0.72), 0.16 if has_custom else 0.06)
            body_bot = mix_color("#1B1E28", darken(secondary, 0.78), 0.18 if has_custom else 0.06)
            chin_col = mix_color("#151822", darken(primary, 0.80), 0.14 if has_custom else 0.04)
            outer_edge = mix_color(lighten(primary, 0.25), "#E8E2D5", 0.35 if has_custom else 0.50)
            bracket_col = mix_color(lighten(primary, 0.22), "#F5E4B8", 0.28 if has_custom else 0.55)
            tile_top = mix_color("#343949", darken(primary, 0.65), 0.14 if has_custom else 0.04)
            tile_bot = mix_color("#262A37", darken(secondary, 0.70), 0.14 if has_custom else 0.04)
            tile_edge = mix_color(lighten(primary, 0.30), "#CBD5E1", 0.45)
            ink = QColor("#F8F6F2")
            ink_muted = QColor("#B7BCCB")
            shadow_rgb = (8, 9, 18)
        else:
            body_top = mix_color("#FCFAF6", lighten(primary, 0.88), 0.14 if has_custom else 0.04)
            body_bot = mix_color("#EFECE6", lighten(secondary, 0.86), 0.18 if has_custom else 0.06)
            chin_col = mix_color("#E4E0D9", darken(primary, 0.22), 0.10 if has_custom else 0.04)
            outer_edge = mix_color("#2E3442", darken(primary, 0.62), 0.22 if has_custom else 0.06)
            bracket_col = mix_color(darken(primary, 0.15), "#2F3545", 0.25 if has_custom else 0.38)
            tile_top = mix_color("#FFFFFF", lighten(primary, 0.90), 0.12 if has_custom else 0.04)
            tile_bot = mix_color("#F2F0EC", lighten(secondary, 0.88), 0.16 if has_custom else 0.05)
            tile_edge = mix_color("#333A4A", primary, 0.32 if has_custom else 0.20)
            ink = contrast_ink(tile_top, dark_ink="#232836", light_ink="#FAF8F3")
            ink_muted = QColor("#636A7B")
            shadow_rgb = (30, 34, 48)

        return {
            "primary": primary,
            "secondary": secondary,
            "tertiary": tertiary,
            "body_top": body_top,
            "body_bot": body_bot,
            "chin": chin_col,
            "outer_edge": outer_edge,
            "bracket": bracket_col,
            "tile_top": tile_top,
            "tile_bot": tile_bot,
            "tile_edge": tile_edge,
            "ink": ink,
            "ink_muted": ink_muted,
            "shadow": QColor(shadow_rgb[0], shadow_rgb[1], shadow_rgb[2]),
            "gold": QColor("#E4C47C") if is_dark else QColor("#BA903C"),
        }

    def paint(self, painter: QPainter, state: DockState) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        t = float(state.anim_time)
        is_dark = state.is_dark
        is_paused = bool(state.is_paused or state.exercise_paused)
        is_resting = bool(state.is_resting)
        hovered = bool(state.is_dock_hovered or state.hover_index >= 0)
        has_alert = bool(state.phase == "stand_alert" or state.active_alert_kind in ("stand", "memo"))
        alert_pulse = (0.5 + 0.5 * math.sin(t * 5.0)) if has_alert else 0.0

        tk = self._build_tokens(state)
        primary = tk["primary"]
        secondary = tk["secondary"]
        tertiary = tk["tertiary"]
        pause_amber = QColor("#E6A852") if is_dark else QColor("#C9832B")
        active_accent = pause_amber if is_paused else (mix_color(primary, "#93C5FD", 0.35) if is_resting else primary)
        active_sec = mix_color(secondary, pause_amber, 0.45) if is_paused else secondary

        sh_rgb = (tk["shadow"].red(), tk["shadow"].green(), tk["shadow"].blue())

        # 1. Atmospheric adaptive aura + crisp gallery shadow
        draw_soft_shadow(
            painter,
            _CORE_RECT,
            radius=6.5,
            color_rgb=sh_rgb,
            base_alpha=(54 if is_dark else 26) + (8 if hovered else 0),
            offset_y=2.6,
            layers=3,
            spread_step=1.7,
        )
        # Subtle dual-hue accent halo under tray
        aura_al = int((26 if hovered else 14) + alert_pulse * 20)
        if aura_al > 4:
            aura_r = _CORE_RECT.adjusted(-3.5, -1.5, 3.5, 2.0)
            aura_g = QLinearGradient(aura_r.left(), aura_r.top(), aura_r.right(), aura_r.bottom())
            aura_g.setColorAt(0.0, qc(active_accent, aura_al))
            aura_g.setColorAt(0.5, qc(tertiary, max(0, aura_al - 6)))
            aura_g.setColorAt(1.0, qc(active_sec, aura_al))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(aura_g))
            painter.drawPath(_chamfer_rect_path(aura_r, 8.5, 8.5, 9.5, 9.5))

        # 2. Stepped polaroid / atelier badge outer frame (thicker signature bottom chin!)
        outer_path = _chamfer_rect_path(_CORE_RECT, 6.5, 6.5, 8.2, 8.2)
        bg = QLinearGradient(_CORE_RECT.left(), _CORE_RECT.top(), _CORE_RECT.right(), _CORE_RECT.bottom())
        bg.setColorAt(0.0, tk["body_top"])
        bg.setColorAt(0.75, tk["body_bot"])
        bg.setColorAt(1.0, mix_color(tk["body_bot"], tk["chin"], 0.65))
        painter.setBrush(QBrush(bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(outer_path)

        # Clipped inner polaroid chin lip, dual-hue hairline accent bar & prismatic sheen
        painter.save()
        painter.setClipPath(outer_path)

        # Distinct stepped polaroid bottom chin strip (3.8px high)
        chin_rect = QRectF(_CORE_RECT.left(), _CORE_RECT.bottom() - 4.2, _CORE_RECT.width(), 4.8)
        painter.setBrush(tk["chin"])
        painter.drawRect(chin_rect)
        # Subtle divider seam above chin
        painter.setPen(QPen(qc(active_accent, 92 if not is_dark else 110), 0.75))
        painter.drawLine(QPointF(_CORE_RECT.left() + 6.0, chin_rect.top()), QPointF(_CORE_RECT.right() - 6.0, chin_rect.top()))

        # Subtle micro gallery ticks / progress bar on the polaroid chin
        if not state.show_actions:
            prog = 1.0 if state.phase == "stand_alert" else max(0.04, min(1.0, state.progress))
            bar_w = (_CORE_RECT.width() - 36.0) * prog
            bar_g = QLinearGradient(_CORE_RECT.left() + 18.0, 0.0, _CORE_RECT.right() - 18.0, 0.0)
            bar_g.setColorAt(0.0, active_accent)
            bar_g.setColorAt(1.0, active_sec)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(bar_g))
            painter.drawRoundedRect(QRectF(_CORE_RECT.left() + 18.0, chin_rect.top() + 1.2, bar_w, 1.9), 0.9, 0.9)
        else:
            painter.setPen(QPen(qc(tk["ink_muted"], 115), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            cx = _CORE_RECT.center().x()
            for dx in (-18.0, -9.0, 0.0, 9.0, 18.0):
                h_tick = 1.8 if dx == 0.0 else 1.0
                painter.drawLine(QPointF(cx + dx, chin_rect.top() + 2.1 - h_tick * 0.4), QPointF(cx + dx, chin_rect.top() + 2.1 + h_tick * 0.6))

        # Top studio catchlight
        top_gl = QLinearGradient(0.0, _CORE_RECT.top(), 0.0, _CORE_RECT.top() + 9.0)
        top_gl.setColorAt(0.0, QColor(255, 255, 255, 42 if is_dark else 165))
        top_gl.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(top_gl))
        painter.drawRect(QRectF(_CORE_RECT.left(), _CORE_RECT.top(), _CORE_RECT.width(), 9.0))

        # Animated iridescent prismatic sheen (subtle idle gleam, vivid sweep on hover!)
        sweep_period = 2.4 if hovered else 6.2
        u_raw = (t % sweep_period) / sweep_period
        if hovered or u_raw < 0.36:
            u = u_raw if hovered else (u_raw / 0.36)
            sx = _CORE_RECT.left() - 42.0 + u * (_CORE_RECT.width() + 84.0)
            prism = QLinearGradient(sx - 28.0, _CORE_RECT.top(), sx + 28.0, _CORE_RECT.bottom())
            base_a = 64 if (hovered and is_dark) else (92 if hovered else (40 if not is_dark else 26))
            prism.setColorAt(0.0, QColor(255, 255, 255, 0))
            prism.setColorAt(0.28, qc(active_sec, base_a))
            prism.setColorAt(0.52, qc(tertiary, int(base_a * 0.95)))
            prism.setColorAt(0.74, qc(active_accent, int(base_a * 0.85)))
            prism.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setBrush(QBrush(prism))
            painter.drawRect(_CORE_RECT)
        painter.restore()

        # Inner accent bezel line + crisp outer architectural contour
        rim_grad = QLinearGradient(_CORE_RECT.left(), _CORE_RECT.top(), _CORE_RECT.right(), _CORE_RECT.bottom())
        rim_grad.setColorAt(0.0, qc(active_accent, 220))
        rim_grad.setColorAt(0.5, qc(tertiary, 165 if is_dark else 190))
        rim_grad.setColorAt(1.0, qc(active_sec, 220))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QBrush(rim_grad), 1.05))
        painter.drawPath(_chamfer_rect_path(_CORE_RECT.adjusted(1.5, 1.5, -1.5, -1.5), 5.4, 5.4, 7.0, 7.0))
        painter.setPen(QPen(tk["outer_edge"], 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(outer_path)

        # 3. Centered top studio gallery clasp tab + luminous opal diamond stud
        cx = _CORE_RECT.center().x()
        clasp = QPainterPath()
        clasp.moveTo(cx - 15.0, _CORE_RECT.top() + 0.5)
        clasp.lineTo(cx - 11.2, _CORE_RECT.top() - 5.2)
        clasp.lineTo(cx + 11.2, _CORE_RECT.top() - 5.2)
        clasp.lineTo(cx + 15.0, _CORE_RECT.top() + 0.5)
        clasp.closeSubpath()
        painter.setBrush(tk["body_top"])
        painter.setPen(QPen(tk["outer_edge"], 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(clasp)

        stud_pulse = 0.72 + 0.28 * math.sin(t * (4.2 if has_alert else 2.6))
        stud_r = 2.6
        if not is_paused:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qc(active_accent, int(92 * stud_pulse)))
            painter.drawEllipse(QPointF(cx, _CORE_RECT.top() - 2.3), 5.2, 4.0)
        _draw_opal_diamond(
            painter,
            QPointF(cx, _CORE_RECT.top() - 2.3),
            rx=stud_r * 1.4,
            ry=stud_r,
            primary=active_accent,
            secondary=active_sec,
            outline=tk["outer_edge"] if not is_dark else QColor("#181A22"),
        )

        # 4. Precision offset viewfinder corner framing brackets (expand gently on hover!)
        br_pad = 3.2 + (1.2 if hovered else 0.0)
        br_col = mix_color(tk["bracket"], active_accent, 0.55 if hovered else 0.32)
        _draw_corner_bracket(painter, QPointF(_CORE_RECT.left() - br_pad, _CORE_RECT.top() - br_pad), 1.0, 1.0, 12.0, 4.5, br_col, 1.6)
        _draw_corner_bracket(painter, QPointF(_CORE_RECT.right() + br_pad, _CORE_RECT.top() - br_pad), -1.0, 1.0, 12.0, 4.5, br_col, 1.6)
        _draw_corner_bracket(painter, QPointF(_CORE_RECT.right() + br_pad, _CORE_RECT.bottom() + br_pad), -1.0, -1.0, 12.0, 5.2, br_col, 1.6)
        _draw_corner_bracket(painter, QPointF(_CORE_RECT.left() - br_pad, _CORE_RECT.bottom() + br_pad), 1.0, -1.0, 12.0, 5.2, br_col, 1.6)

        # 5. Interior content: 5 crisp micro-chamfered studio tiles OR adaptive clock mode
        if state.show_actions:
            actions = state.actions
            for idx, rect in enumerate(_BUTTON_RECTS):
                spec = actions[idx]
                h = state.hover_amount(idx)
                is_pressed = state.pressed_index == idx
                is_status_slot = idx == 0

                scale = 0.93 if is_pressed else (1.0 + 0.045 * h)
                lift_y = 0.9 if is_pressed else (-1.85 * h)
                tile_w = rect.width() - 2.6
                tile_h = rect.height() - 2.6

                painter.save()
                painter.translate(rect.center().x(), rect.center().y() + lift_y)
                painter.scale(scale, scale)
                local = QRectF(-tile_w * 0.5, -tile_h * 0.5, tile_w, tile_h)
                tile_path = _chamfer_rect_path(local, 4.6)

                # Soft adaptive bloom behind hovered tile
                if h > 0.02:
                    bloom_c = pause_amber if (is_status_slot and is_paused) else (active_accent if idx % 2 == 0 else active_sec)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(qc(bloom_c, int(58 * h)))
                    painter.drawPath(_chamfer_rect_path(local.adjusted(-2.2, -2.2, 2.2, 2.2), 6.2))

                tg = QLinearGradient(0.0, local.top(), 0.0, local.bottom())
                if is_status_slot and is_paused:
                    tg.setColorAt(0.0, mix_color(tk["tile_top"], pause_amber, 0.24 if not is_dark else 0.30))
                    tg.setColorAt(1.0, mix_color(tk["tile_bot"], pause_amber, 0.14 if not is_dark else 0.22))
                elif h > 0.02:
                    hi = mix_color(tk["tile_top"], active_accent, 0.18 if is_dark else 0.14)
                    lo = mix_color(tk["tile_bot"], active_sec, 0.16 if is_dark else 0.10)
                    tg.setColorAt(0.0, mix_color(tk["tile_top"], hi, h))
                    tg.setColorAt(1.0, mix_color(tk["tile_bot"], lo, h))
                else:
                    tg.setColorAt(0.0, tk["tile_top"])
                    tg.setColorAt(1.0, tk["tile_bot"])

                painter.setBrush(QBrush(tg))
                if h > 0.02:
                    edge_g = QLinearGradient(local.left(), local.top(), local.right(), local.bottom())
                    c_a = pause_amber if (is_status_slot and is_paused) else active_accent
                    c_b = pause_amber if (is_status_slot and is_paused) else active_sec
                    edge_g.setColorAt(0.0, qc(c_a, int(130 + 120 * h)))
                    edge_g.setColorAt(1.0, qc(c_b, int(130 + 120 * h)))
                    painter.setPen(QPen(QBrush(edge_g), 1.2 + 0.35 * h))
                elif is_status_slot and is_paused:
                    painter.setPen(QPen(qc(pause_amber, 210), 1.15))
                else:
                    painter.setPen(QPen(qc(tk["tile_edge"], 80 if is_dark else 58), 0.95))
                painter.drawPath(tile_path)

                # Crisp top specular edge inside tile
                painter.setPen(QPen(QColor(255, 255, 255, 48 if is_dark else 190), 0.8))
                painter.drawLine(QPointF(local.left() + 4.8, local.top() + 0.9), QPointF(local.right() - 4.8, local.top() + 0.9))

                # Guaranteed high-contrast icon against actual tile surface
                tile_mid = mix_color(tk["tile_top"], tk["tile_bot"], 0.5)
                base_icon = contrast_ink(tile_mid, dark_ink="#202532", light_ink="#F8F6F2")
                if is_status_slot and is_paused:
                    icon_col = mix_color(base_icon, pause_amber, 0.52 if not is_dark else 0.72)
                elif h > 0.02:
                    icon_col = mix_color(base_icon, QColor("#11141C") if not is_dark else QColor("#FFFFFF"), 0.55 * h)
                else:
                    icon_col = base_icon

                icon_sh = QColor(0, 0, 0, 95) if is_dark else QColor(255, 255, 255, 130)
                draw_dock_icon(
                    painter,
                    spec.icon_name,
                    QRectF(-8.0, -8.8 if is_status_slot else -8.0, 16.0, 16.0),
                    icon_col,
                    stroke_width=2.0 if h < 0.4 else 2.15,
                    shadow_color=icon_sh,
                    shadow_offset_y=0.75,
                )

                # Precision LED accent underline bar on hover or status slot 0
                if h > 0.08 or is_status_slot:
                    bar_frac = max(0.36 if is_status_slot else 0.0, h)
                    half_w = (tile_w * 0.28) * bar_frac
                    bar_col = pause_amber if (is_status_slot and is_paused) else (active_accent if idx % 2 == 0 else active_sec)
                    bar_al = 238 if (is_status_slot or h > 0.4) else int(238 * h)
                    painter.setPen(QPen(qc(bar_col, bar_al), 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    painter.drawLine(QPointF(-half_w, local.bottom() - 1.5), QPointF(half_w, local.bottom() - 1.5))

                painter.restore()
        else:
            # Bespoke celestial-polaroid countdown / clock mode
            cy = _CORE_RECT.center().y() - 1.5
            ring_size = 15.5
            ring_r = QRectF(_CORE_RECT.left() + 14.5, cy - ring_size * 0.5, ring_size, ring_size)
            track_col = qc(tk["ink_muted"], 58)
            prog = 1.0 if state.phase == "stand_alert" else max(0.05, state.progress)
            draw_progress_ring(painter, ring_r, prog, track_col, active_accent, width=2.25)

            # Tiny orbiting opal diamond tip on ring
            ang = math.radians(90.0 - prog * 360.0)
            tip = QPointF(
                ring_r.center().x() + math.cos(ang) * (ring_size * 0.5),
                ring_r.center().y() - math.sin(ang) * (ring_size * 0.5),
            )
            _draw_opal_diamond(
                painter,
                tip,
                rx=2.1,
                ry=2.1,
                primary=active_sec,
                secondary=tertiary,
                outline=qc(tk["outer_edge"], 150),
            )

            painter.setFont(dock_font(9.5, QFont.Weight.DemiBold))
            painter.setPen(pause_amber if is_paused else tk["ink"])
            cd_rect = QRectF(ring_r.right() + 8.0, cy - 11.0, 86.0, 22.0)
            painter.drawText(
                cd_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                state.mode_label,
            )

            painter.setFont(dock_font(8.2, QFont.Weight.Medium))
            painter.setPen(tk["ink_muted"])
            clk_rect = QRectF(_CORE_RECT.right() - 52.0, cy - 10.0, 39.0, 20.0)
            painter.drawText(
                clk_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                state.clock_text,
            )
            _draw_opal_diamond(
                painter,
                QPointF(clk_rect.left() - 6.0, cy),
                rx=2.1,
                ry=2.1,
                primary=active_accent,
                secondary=active_sec,
                outline=qc(tk["outer_edge"], 140),
            )

        # 6. Iridescent studio star/sparkle charms at opposite corners (strictly inside canvas)
        sp1 = 0.42 + 0.58 * math.sin(t * 2.9 + 0.4)
        sp2 = 0.42 + 0.58 * math.sin(t * 3.4 + 2.3)
        sp3 = 0.40 + 0.60 * math.sin(t * 2.5 + 4.1)

        # Hero opal star charm just outside top-right bracket
        hero_c = QPointF(_CORE_RECT.right() + 2.8, _CORE_RECT.top() - 4.8 + math.sin(t * 2.0) * 0.9)
        painter.setPen(Qt.PenStyle.NoPen)
        glow_r = QRadialGradient(hero_c, 9.5)
        glow_r.setColorAt(0.0, qc(active_sec, int(92 + 72 * sp1)))
        glow_r.setColorAt(1.0, qc(active_sec, 0))
        painter.setBrush(QBrush(glow_r))
        painter.drawEllipse(hero_c, 9.5, 9.5)
        star_fill = lighten(active_accent, 0.42) if is_dark else lighten(active_accent, 0.28)
        draw_four_point_sparkle(
            painter,
            hero_c,
            radius=5.2 + 0.85 * sp1,
            fill_color=star_fill,
            rotation_deg=math.sin(t * 1.4) * 5.0,
            stroke_color=tk["outer_edge"],
            stroke_w=0.8,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 220))
        painter.drawEllipse(hero_c, 1.05, 1.05)
        # Secondary mini starlet beside bottom-left bracket
        draw_four_point_sparkle(
            painter,
            QPointF(_CORE_RECT.left() - 3.5, _CORE_RECT.bottom() + 2.0 + math.cos(t * 2.3) * 0.7),
            radius=3.5 + 0.9 * sp2,
            fill_color=qc(active_sec, int(145 + 100 * sp2)),
            stroke_color=qc(tk["outer_edge"], 160),
            stroke_w=0.6,
        )
        # Subtle top-left twinkling opal glint
        draw_four_point_sparkle(
            painter,
            QPointF(_CORE_RECT.left() + 6.5, 7.5 + math.sin(t * 2.1 + 1.2) * 0.6),
            radius=2.4 + 0.9 * sp3,
            fill_color=qc(tertiary, int(115 + 125 * sp3)),
        )

        painter.restore()
