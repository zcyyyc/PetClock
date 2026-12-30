"""Bespoke boutique cashmere-velvet & fair-isle pearl dock for 奶油小水貂 (`mink`).

Inspired directly by `assets/pets/mink/` studio plushie art:
- Warm ivory-cream cashmere fur + cocoa-taupe points & espresso velvet ink
- Muted dusty celadon-sage grosgrain bow ribbon & chunky V-knit winter scarf cuffs
- Luminous cream pearl-bead valance trim
- Treasured faceted champagne-gold crystal star charm & dainty collar bell
"""

from __future__ import annotations

import math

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
    dock_font,
    draw_dock_icon,
    draw_four_point_sparkle,
    draw_progress_ring,
    draw_ribbon_tail,
    draw_soft_shadow,
    mix_color,
    qc,
)

_CANVAS_W = 226
_CANVAS_H = 72
_CORE_RECT = QRectF(21.0, 19.0, 184.0, 38.0)
_BTN_SIZE = 28.0
_BTN_GAP = 5.5
_BUTTON_RECTS = centered_button_rects(
    _CORE_RECT, count=5, btn_size=_BTN_SIZE, gap=_BTN_GAP, y_offset=0.0
)


def _arched_velvet_path(rect: QRectF, arch: float = 2.4, sag: float = 1.6) -> QPainterPath:
    """Build a gracefully pillowed couture cushion silhouette (not a plain pill)."""
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    cx = rect.center().x()
    cy = rect.center().y()
    r = 12.5
    p = QPainterPath()
    p.moveTo(x0 + r, y0)
    # Soft arched couture crest across top edge
    p.cubicTo(x0 + rect.width() * 0.30, y0 - arch, x1 - rect.width() * 0.30, y0 - arch, x1 - r, y0)
    p.quadTo(x1 + 1.2, y0 + 0.4, x1 + 1.6, cy)
    p.quadTo(x1 + 1.2, y1 - 0.4, x1 - r, y1)
    # Subtle soft cushion curve along bottom valance
    p.cubicTo(x1 - rect.width() * 0.30, y1 + sag, x0 + rect.width() * 0.30, y1 + sag, x0 + r, y1)
    p.quadTo(x0 - 1.2, y1 - 0.4, x0 - 1.6, cy)
    p.quadTo(x0 - 1.2, y0 + 0.4, x0 + r, y0)
    p.closeSubpath()
    return p


def _draw_pearl_bead(
    painter: QPainter,
    center: QPointF,
    radius: float,
    is_dark: bool,
) -> None:
    """Paint one luminous cream pearl bead with radial specular highlight."""
    grad = QRadialGradient(
        QPointF(center.x() - radius * 0.32, center.y() - radius * 0.34),
        radius * 1.45,
    )
    if is_dark:
        grad.setColorAt(0.0, QColor("#FFFDF9"))
        grad.setColorAt(0.45, QColor("#DDD1C3"))
        grad.setColorAt(0.85, QColor("#9F8D7E"))
        grad.setColorAt(1.0, QColor("#6E5D52"))
        outline = QColor(42, 30, 24, 195)
    else:
        grad.setColorAt(0.0, QColor("#FFFFFF"))
        grad.setColorAt(0.42, QColor("#F8F1E7"))
        grad.setColorAt(0.82, QColor("#DFCFC0"))
        grad.setColorAt(1.0, QColor("#C6B09E"))
        outline = QColor(126, 98, 82, 130)

    painter.save()
    painter.setBrush(QBrush(grad))
    painter.setPen(QPen(outline, 0.75))
    painter.drawEllipse(center, radius, radius)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 230 if not is_dark else 205))
    painter.drawEllipse(
        QPointF(center.x() - radius * 0.30, center.y() - radius * 0.32),
        radius * 0.34,
        radius * 0.28,
    )
    painter.restore()


def _draw_knit_scarf_cuff(
    painter: QPainter,
    rect: QRectF,
    side: int,
    is_dark: bool,
    sway: float,
) -> None:
    """Paint a chunky fair-isle sage-celadon & cream knitted scarf cuff on one end."""
    s = -1.0 if side < 0 else 1.0
    if is_dark:
        sage_hi = QColor("#789B8B")
        sage_mid = QColor("#5B7C6D")
        sage_lo = QColor("#3E584D")
        cream_knit = QColor("#DCD0C1")
        outline = QColor("#241914")
    else:
        sage_hi = QColor("#B7D1C3")
        sage_mid = QColor("#8EB19F")
        sage_lo = QColor("#6E917F")
        cream_knit = QColor("#F7EFE3")
        outline = QColor("#5C4639")

    # Tiny tucked soft scarf fringe folds drooping delicately under outer edge
    painter.save()
    fringe_anchor = QPointF(rect.center().x() + s * 2.2, rect.bottom() - 2.0)
    painter.translate(fringe_anchor)
    painter.rotate(s * (-5.0 + sway * 3.5))
    tab_path = QPainterPath()
    tab_path.moveTo(-4.8, -1.0)
    tab_path.lineTo(4.8, -1.0)
    tab_path.lineTo(5.6, 7.2)
    tab_path.quadTo(2.4, 9.0, 0.2, 6.8)
    tab_path.quadTo(-2.5, 9.0, -5.6, 7.2)
    tab_path.closeSubpath()
    tab_grad = QLinearGradient(0.0, -1.0, 0.0, 9.0)
    tab_grad.setColorAt(0.0, sage_mid)
    tab_grad.setColorAt(1.0, sage_lo)
    painter.setBrush(QBrush(tab_grad))
    painter.setPen(QPen(outline, 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(tab_path)
    # Little knitted stripe & fringe notches
    painter.setPen(QPen(qc(cream_knit, 195), 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(-3.4, 3.6), QPointF(3.4, 3.6))
    painter.setPen(QPen(qc(outline, 130), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(-1.8, 5.6), QPointF(-1.8, 7.6))
    painter.drawLine(QPointF(1.8, 5.6), QPointF(1.8, 7.6))
    painter.restore()

    # Main rounded plump knit cuff wrapping the velvet end
    x0, y0, x1, y1 = rect.left(), rect.top(), rect.right(), rect.bottom()
    cx = rect.center().x()
    cuff = QPainterPath()
    if side < 0:
        cuff.moveTo(x1, y0 + 1.0)
        cuff.cubicTo(x0 + 2.0, y0 - 1.2, x0 - 3.6, y0 + 6.0, x0 - 3.2, rect.center().y())
        cuff.cubicTo(x0 - 3.6, y1 - 6.0, x0 + 2.0, y1 + 1.2, x1, y1 - 1.0)
        cuff.quadTo(x1 - 2.6, rect.center().y(), x1, y0 + 1.0)
    else:
        cuff.moveTo(x0, y0 + 1.0)
        cuff.cubicTo(x1 - 2.0, y0 - 1.2, x1 + 3.6, y0 + 6.0, x1 + 3.2, rect.center().y())
        cuff.cubicTo(x1 + 3.6, y1 - 6.0, x1 - 2.0, y1 + 1.2, x0, y1 - 1.0)
        cuff.quadTo(x0 + 2.6, rect.center().y(), x0, y0 + 1.0)
    cuff.closeSubpath()

    grad = QLinearGradient(x0, y0, x0, y1)
    grad.setColorAt(0.0, sage_hi)
    grad.setColorAt(0.45, sage_mid)
    grad.setColorAt(1.0, sage_lo)

    painter.save()
    painter.setBrush(QBrush(grad))
    painter.setPen(QPen(outline, 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(cuff)

    # Fair-isle V-knit stitch columns clipped inside cuff
    painter.setClipPath(cuff)
    pen_cream = QPen(qc(cream_knit, 222 if not is_dark else 178), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    pen_sage = QPen(qc(sage_lo, 130), 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    for row in range(4):
        ry = y0 + 5.5 + row * 7.2
        col_x = cx + s * 0.4
        use_cream = (row in (1, 2))
        painter.setPen(pen_cream if use_cream else pen_sage)
        for dx in (-4.4, 4.2):
            vx = col_x + dx * 0.55
            painter.drawLine(QPointF(vx - 2.6, ry - 1.9), QPointF(vx, ry + 1.9))
            painter.drawLine(QPointF(vx + 2.6, ry - 1.9), QPointF(vx, ry + 1.9))

    # Plush top sheen along rounded cuff crest
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 252, 246, 85 if not is_dark else 42))
    painter.drawEllipse(QPointF(cx - s * 1.4, y0 + 6.5), 5.6, 2.5)

    # Inner gold-thread piping ring separating cuff from velvet body
    seam_x = x1 - 1.6 if side < 0 else x0 + 1.6
    painter.setPen(QPen(QColor("#DFC178") if not is_dark else QColor("#B9954E"), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(seam_x, y0 + 2.0), QPointF(seam_x, y1 - 2.0))
    painter.restore()


def _draw_sage_bow_and_bell(
    painter: QPainter,
    anchor: QPointF,
    is_dark: bool,
    bell_sway_deg: float,
    alert_pulse: float,
) -> None:
    """Paint mink's signature muted sage-celadon grosgrain bow & tiny gold bell."""
    if is_dark:
        rib_hi = QColor("#8EB2A0")
        rib_mid = QColor("#678979")
        rib_lo = QColor("#4A675A")
        outline = QColor("#241914")
    else:
        rib_hi = QColor("#BFD7C9")
        rib_mid = QColor("#91B3A1")
        rib_lo = QColor("#6D907E")
        outline = QColor("#543E32")

    # Swallow-tails tucked delicately downward-outward
    draw_ribbon_tail(
        painter,
        QPointF(anchor.x() - 2.0, anchor.y() + 1.8),
        length=10.5,
        width=4.6,
        side=-1,
        fill_color=rib_lo,
        outline_color=outline,
        notch_depth=3.0,
        tilt_deg=-34.0,
        outline_w=1.05,
    )
    draw_ribbon_tail(
        painter,
        QPointF(anchor.x() + 2.0, anchor.y() + 1.8),
        length=10.0,
        width=4.6,
        side=1,
        fill_color=rib_lo,
        outline_color=outline,
        notch_depth=3.0,
        tilt_deg=32.0,
        outline_w=1.05,
    )

    # Left & right crisp grosgrain bow loops
    painter.save()
    painter.translate(anchor)
    for sign in (-1.0, 1.0):
        loop = QPainterPath()
        loop.moveTo(0.0, 0.0)
        loop.cubicTo(sign * 3.8, -6.2, sign * 11.4, -5.8, sign * 10.6, 0.4)
        loop.cubicTo(sign * 9.8, 5.8, sign * 3.5, 4.2, 0.0, 1.2)
        loop.closeSubpath()
        lg = QLinearGradient(0.0, -5.2, sign * 10.0, 4.2)
        lg.setColorAt(0.0, rib_hi)
        lg.setColorAt(0.58, rib_mid)
        lg.setColorAt(1.0, rib_lo)
        painter.setBrush(QBrush(lg))
        painter.setPen(QPen(outline, 1.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(loop)
        # Subtle bow fold crease
        painter.setPen(QPen(qc(rib_lo, 175), 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(sign * 2.2, 0.2), QPointF(sign * 6.4, -0.5))

    # Center grosgrain knot
    knot = QRectF(-2.9, -2.5, 5.8, 5.2)
    kg = QLinearGradient(-2.5, -2.5, 2.5, 2.5)
    kg.setColorAt(0.0, rib_hi)
    kg.setColorAt(1.0, rib_mid)
    painter.setBrush(QBrush(kg))
    painter.setPen(QPen(outline, 1.05))
    painter.drawRoundedRect(knot, 1.8, 1.8)
    painter.restore()

    # Tiny dangling antique champagne-gold collar bell (idle.png signature!)
    painter.save()
    painter.translate(anchor.x(), anchor.y() + 2.8)
    painter.rotate(bell_sway_deg)
    # Jump ring
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#C69C4C"), 0.9))
    painter.drawEllipse(QPointF(0.0, 1.2), 1.4, 1.4)
    # Elongated golden acorn bell matching idle.png
    bg = QRadialGradient(QPointF(-1.1, 4.0), 4.6)
    bg.setColorAt(0.0, QColor("#FFF4CB"))
    bg.setColorAt(0.45, QColor("#E7C472"))
    bg.setColorAt(1.0, QColor("#A97B2F"))
    if alert_pulse > 0.01:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(246, 200, 108, int(90 * alert_pulse)))
        painter.drawEllipse(QPointF(0.0, 5.2), 5.6, 5.6)
    painter.setBrush(QBrush(bg))
    painter.setPen(QPen(QColor("#6E4F20"), 0.95))
    bell_p = QPainterPath()
    bell_p.moveTo(-2.0, 2.5)
    bell_p.cubicTo(-2.8, 4.4, -3.2, 6.2, -2.1, 7.3)
    bell_p.quadTo(0.0, 8.2, 2.1, 7.3)
    bell_p.cubicTo(3.2, 6.2, 2.8, 4.4, 2.0, 2.5)
    bell_p.closeSubpath()
    painter.drawPath(bell_p)
    # Tiny bell crease & specular dot
    painter.setPen(QPen(QColor("#8C6426"), 0.8))
    painter.drawLine(QPointF(-2.1, 5.1), QPointF(2.1, 5.1))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 253, 240, 225))
    painter.drawEllipse(QPointF(-0.9, 3.8), 0.75, 0.95)
    painter.restore()


def _draw_crystal_star_gem(
    painter: QPainter,
    center: QPointF,
    radius: float,
    rotation_deg: float,
    glow_alpha: int,
) -> None:
    """Paint mink's faceted champagne-gold star crystal (`gem_b.png`)."""
    painter.save()
    painter.translate(center)
    painter.rotate(rotation_deg)

    if glow_alpha > 0:
        gg = QRadialGradient(QPointF(0.0, 0.0), radius * 1.9)
        gg.setColorAt(0.0, QColor(255, 234, 168, glow_alpha))
        gg.setColorAt(0.55, QColor(235, 194, 108, glow_alpha // 3))
        gg.setColorAt(1.0, QColor(235, 194, 108, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gg))
        painter.drawEllipse(QPointF(0.0, 0.0), radius * 1.9, radius * 1.9)

    outer: list[QPointF] = []
    inner: list[QPointF] = []
    for i in range(5):
        a_out = math.radians(-90.0 + i * 72.0)
        a_in = math.radians(-90.0 + i * 72.0 + 36.0)
        outer.append(QPointF(math.cos(a_out) * radius, math.sin(a_out) * radius))
        inner.append(QPointF(math.cos(a_in) * radius * 0.48, math.sin(a_in) * radius * 0.48))

    # Draw 10 individual triangular crystal facets for genuine 3D sparkle
    facet_colors = (
        QColor("#FFF8DC"),
        QColor("#F3D78B"),
        QColor("#E9C168"),
        QColor("#CFA048"),
        QColor("#F8E4A8"),
        QColor("#C6933E"),
        QColor("#DFB459"),
        QColor("#F5DF9C"),
        QColor("#E5BC64"),
        QColor("#FFFAE6"),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(5):
        nxt = (i + 1) % 5
        # Left facet
        f1 = QPainterPath()
        f1.moveTo(0.0, 0.0)
        f1.lineTo(outer[i])
        f1.lineTo(inner[i])
        f1.closeSubpath()
        painter.setBrush(facet_colors[(i * 2) % 10])
        painter.drawPath(f1)
        # Right facet
        f2 = QPainterPath()
        f2.moveTo(0.0, 0.0)
        f2.lineTo(inner[i])
        f2.lineTo(outer[nxt])
        f2.closeSubpath()
        painter.setBrush(facet_colors[(i * 2 + 1) % 10])
        painter.drawPath(f2)

    # Crisp perimeter contour
    star = QPainterPath()
    star.moveTo(outer[0])
    for i in range(5):
        star.lineTo(inner[i])
        star.lineTo(outer[(i + 1) % 5])
    star.closeSubpath()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor("#7D5620"), 1.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPath(star)
    painter.setPen(QColor(255, 255, 250, 210))
    painter.setBrush(QColor(255, 255, 250, 225))
    painter.drawEllipse(QPointF(-radius * 0.16, -radius * 0.24), radius * 0.14, radius * 0.14)
    painter.restore()


class MinkDockRenderer(BasePetDockRenderer):
    """Bespoke silky cashmere-velvet, fair-isle scarf & pearl-bead dock for 奶油小水貂."""

    style_key: str = "mink"

    def metrics(self) -> DockMetrics:
        return DockMetrics(
            canvas_width=_CANVAS_W,
            canvas_height=_CANVAS_H,
            core_rect=QRectF(_CORE_RECT),
            button_rects=_BUTTON_RECTS,
            anchor_gap=2,
        )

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
        alert_pulse = (0.5 + 0.5 * math.sin(t * 5.2)) if has_alert else 0.0

        # Mink plushie palette: warm ivory cashmere, cocoa-taupe velvet ink, dusty celadon-sage, antique gold
        if is_dark:
            body_top = QColor("#3F332E")
            body_mid = QColor("#302622")
            body_bot = QColor("#241C19")
            rim_outer = QColor("#8FB09F") if not is_paused else QColor("#B99B6B")
            rim_gold = QColor("#D5B46C")
            ink_primary = QColor("#F6ECE0")
            ink_muted = QColor("#C6B4A2")
            well_top = QColor("#4A3C36")
            well_bot = QColor("#362B27")
            well_rim = QColor(232, 208, 166, 62)
            shadow_rgb = (10, 6, 8)
            shadow_alpha = 52
            sage_accent = QColor("#98BEA9")
        else:
            body_top = QColor("#FFFBF5")
            body_mid = QColor("#F6EDE0")
            body_bot = QColor("#E9DAC6")
            rim_outer = QColor("#6E5445")
            rim_gold = QColor("#D2AD60")
            ink_primary = QColor("#4A362A")
            ink_muted = QColor("#8C7362")
            well_top = QColor("#F2E8DB")
            well_bot = QColor("#FFFDF9")
            well_rim = QColor(145, 114, 92, 68)
            shadow_rgb = (92, 66, 52)
            shadow_alpha = 26
            sage_accent = QColor("#6E9480")

        gold_accent = QColor("#DFB864") if not is_dark else QColor("#EAC97C")
        blush_accent = QColor("#E5A5A8")
        pause_amber = QColor("#D59746") if not is_dark else QColor("#F0BA68")

        if is_paused:
            rim_gold = mix_color(rim_gold, pause_amber, 0.45)

        sway = math.sin(t * 2.0)

        # 1. Warm layered ambient drop shadow beneath velvet cushion & scarf cuffs
        shadow_rect = _CORE_RECT.adjusted(-8.0, 2.0, 8.0, 2.5)
        draw_soft_shadow(
            painter,
            shadow_rect,
            radius=14.0,
            color_rgb=shadow_rgb,
            base_alpha=shadow_alpha + (6 if hovered else 0),
            offset_y=2.2,
            layers=3,
            spread_step=1.8,
        )

        # Subtle warm champagne halo on hover or alert
        if hovered or has_alert:
            halo_al = int((26 if hovered else 18) + alert_pulse * 18)
            halo_col = blush_accent if has_alert else gold_accent
            draw_soft_shadow(
                painter,
                _CORE_RECT.adjusted(-4.0, -1.0, 4.0, 1.0),
                radius=14.0,
                color_rgb=(halo_col.red(), halo_col.green(), halo_col.blue()),
                base_alpha=halo_al,
                offset_y=0.0,
                layers=2,
                spread_step=2.2,
            )

        # 2. Wrapped chunky fair-isle knitted scarf cuffs on outer left/right edges
        left_cuff = QRectF(_CORE_RECT.left() - 10.5, _CORE_RECT.top() + 1.8, 16.5, _CORE_RECT.height() - 3.6)
        right_cuff = QRectF(_CORE_RECT.right() - 6.0, _CORE_RECT.top() + 1.8, 16.5, _CORE_RECT.height() - 3.6)
        _draw_knit_scarf_cuff(painter, left_cuff, -1, is_dark, sway)
        _draw_knit_scarf_cuff(painter, right_cuff, 1, is_dark, -sway)

        # 3. Main arched cashmere-velvet cushion body
        velvet_path = _arched_velvet_path(_CORE_RECT, arch=2.4, sag=1.6)
        body_grad = QLinearGradient(0.0, _CORE_RECT.top() - 2.0, 0.0, _CORE_RECT.bottom() + 2.0)
        body_grad.setColorAt(0.0, body_top)
        body_grad.setColorAt(0.55, body_mid)
        body_grad.setColorAt(1.0, body_bot)
        painter.setBrush(QBrush(body_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(velvet_path)

        # Clipped velvet micro-texture, top silk highlight & travelling satin shimmer sweep
        painter.save()
        painter.setClipPath(velvet_path)
        # Subtle woven diagonal cashmere sheen lines
        tex_col = QColor(255, 252, 245, 16 if is_dark else 52)
        painter.setPen(QPen(tex_col, 1.0))
        x = _CORE_RECT.left() - 20.0
        while x < _CORE_RECT.right() + 24.0:
            painter.drawLine(QPointF(x, _CORE_RECT.top() - 4.0), QPointF(x - 16.0, _CORE_RECT.bottom() + 4.0))
            x += 11.0

        # Upper silk cushion specular crest
        top_sheen = QLinearGradient(0.0, _CORE_RECT.top() - 2.5, 0.0, _CORE_RECT.top() + 12.0)
        top_sheen.setColorAt(0.0, QColor(255, 254, 250, 175 if not is_dark else 42))
        top_sheen.setColorAt(1.0, QColor(255, 254, 250, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(top_sheen))
        painter.drawRect(QRectF(_CORE_RECT.left() - 4.0, _CORE_RECT.top() - 4.0, _CORE_RECT.width() + 8.0, 16.0))

        # Blush warmth tint when resting or gentle satin shimmer sweep on hover / idle cycle
        if is_resting:
            rest_g = QLinearGradient(_CORE_RECT.left(), 0.0, _CORE_RECT.right(), 0.0)
            rest_g.setColorAt(0.0, QColor(158, 196, 178, 36 if not is_dark else 26))
            rest_g.setColorAt(0.5, QColor(240, 200, 204, 24))
            rest_g.setColorAt(1.0, QColor(158, 196, 178, 36 if not is_dark else 26))
            painter.setBrush(QBrush(rest_g))
            painter.drawRect(_CORE_RECT.adjusted(-4.0, -4.0, 4.0, 4.0))

        sweep_period = 2.6 if hovered else 6.8
        sweep_u = (t % sweep_period) / sweep_period
        if hovered or sweep_u < 0.34:
            u = sweep_u if hovered else sweep_u / 0.34
            sx = _CORE_RECT.left() - 36.0 + u * (_CORE_RECT.width() + 72.0)
            sg = QLinearGradient(sx - 26.0, _CORE_RECT.top(), sx + 26.0, _CORE_RECT.bottom())
            peak_al = 105 if (hovered and not is_dark) else (58 if hovered else (62 if not is_dark else 28))
            sg.setColorAt(0.0, QColor(255, 250, 232, 0))
            sg.setColorAt(0.5, QColor(255, 248, 224, peak_al))
            sg.setColorAt(1.0, QColor(255, 250, 232, 0))
            painter.setBrush(QBrush(sg))
            painter.drawRect(_CORE_RECT.adjusted(-4.0, -4.0, 4.0, 4.0))
        painter.restore()

        # Inner champagne-gold piping border + crisp espresso-taupe outer contour
        inner_velvet = _arched_velvet_path(_CORE_RECT.adjusted(1.7, 1.7, -1.7, -1.7), arch=1.9, sag=1.2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qc(rim_gold, 195 if not is_paused else 165), 1.0))
        painter.drawPath(inner_velvet)
        painter.setPen(QPen(rim_outer, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(velvet_path)

        # 4. Couture gold wire + luminous pearl-bead trim along lower valance edge
        bead_y = _CORE_RECT.bottom() + 1.8
        painter.setPen(QPen(qc(rim_gold, 175), 0.9))
        painter.drawLine(QPointF(_CORE_RECT.left() + 20.0, bead_y), QPointF(_CORE_RECT.right() - 20.0, bead_y))
        pearl_count = 11
        for i in range(pearl_count):
            frac = i / float(pearl_count - 1)
            px = _CORE_RECT.left() + 22.0 + frac * (_CORE_RECT.width() - 44.0)
            arch_drop = math.sin(frac * math.pi) * 1.4
            pr = 2.45 if i == pearl_count // 2 else (2.05 if i % 2 == 0 else 1.75)
            _draw_pearl_bead(painter, QPointF(px, bead_y + arch_drop), pr, is_dark)

        # 5. Main interior content (5 recessed pearl button wells OR matching clock mode)
        if state.show_actions:
            actions = state.actions
            for idx, rect in enumerate(_BUTTON_RECTS):
                spec = actions[idx]
                h = state.hover_amount(idx)
                is_pressed = state.pressed_index == idx
                is_status_slot = idx == 0

                scale = 0.93 if is_pressed else (1.0 + 0.045 * h)
                lift_y = 0.85 if is_pressed else (-1.8 * h)
                well_r = QRectF(rect.x() + 1.3, rect.y() + 1.3, rect.width() - 2.6, rect.height() - 2.6)

                painter.save()
                painter.translate(rect.center().x(), rect.center().y() + lift_y)
                painter.scale(scale, scale)
                local_w = QRectF(-well_r.width() * 0.5, -well_r.height() * 0.5, well_r.width(), well_r.height())

                # Hover soft pearl-gold halo
                if h > 0.02:
                    halo_c = pause_amber if (is_status_slot and is_paused) else gold_accent
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(qc(halo_c, int(52 * h)))
                    painter.drawRoundedRect(local_w.adjusted(-2.6, -2.6, 2.6, 2.6), 10.5, 10.5)

                # Recessed pearl-tinted cushion well
                wg = QLinearGradient(0.0, local_w.top(), 0.0, local_w.bottom())
                if is_status_slot and is_paused:
                    wg.setColorAt(0.0, mix_color(well_top, pause_amber, 0.24 if not is_dark else 0.30))
                    wg.setColorAt(1.0, mix_color(well_bot, pause_amber, 0.14 if not is_dark else 0.20))
                elif h > 0.02:
                    hover_hi = QColor("#FFFDF9") if not is_dark else QColor("#57463F")
                    hover_lo = QColor("#F8EAD4") if not is_dark else QColor("#45352F")
                    wg.setColorAt(0.0, mix_color(well_top, hover_hi, h * 0.85))
                    wg.setColorAt(1.0, mix_color(well_bot, hover_lo, h * 0.85))
                else:
                    wg.setColorAt(0.0, well_top)
                    wg.setColorAt(1.0, well_bot)

                painter.setBrush(QBrush(wg))
                if h > 0.02:
                    b_col = mix_color(well_rim, gold_accent if not (is_status_slot and is_paused) else pause_amber, h * 0.9)
                    b_col.setAlpha(int(120 + 125 * h))
                elif is_status_slot and is_paused:
                    b_col = qc(pause_amber, 195)
                else:
                    b_col = well_rim
                painter.setPen(QPen(b_col, 1.0 + 0.35 * h))
                painter.drawRoundedRect(local_w, 8.2, 8.2)

                # Tiny top inner gleam inside well
                painter.setPen(QPen(QColor(255, 255, 255, 130 if not is_dark else 42), 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(
                    QPointF(local_w.left() + 5.0, local_w.top() + 1.2),
                    QPointF(local_w.right() - 5.0, local_w.top() + 1.2),
                )

                # Crisp espresso-cocoa / pearl vector icon
                if is_status_slot and is_paused:
                    icon_col = mix_color(ink_primary, pause_amber, 0.55 if not is_dark else 0.72)
                elif h > 0.02:
                    icon_col = mix_color(ink_primary, QColor("#36251C") if not is_dark else QColor("#FFF5DA"), 0.55 * h)
                else:
                    icon_col = ink_primary

                icon_rect = QRectF(-8.1, -8.8 if is_status_slot else -8.1, 16.2, 16.2)
                icon_sh = QColor(255, 250, 240, 120) if not is_dark else QColor(14, 10, 8, 120)
                draw_dock_icon(
                    painter,
                    spec.icon_name,
                    icon_rect,
                    icon_col,
                    stroke_width=1.95 if h < 0.4 else 2.1,
                    shadow_color=icon_sh,
                    shadow_offset_y=0.75,
                )

                # Running vs Paused micro jewel pip tucked cleanly along slot 0 lower rim
                if is_status_slot:
                    pip_col = pause_amber if is_paused else (blush_accent if is_resting else sage_accent)
                    pip_pulse = 1.0 if is_paused else (0.72 + 0.28 * math.sin(t * 3.1))
                    pip_y = local_w.bottom() - 1.3
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(qc(pip_col, int(238 * pip_pulse)))
                    painter.drawEllipse(QPointF(0.0, pip_y), 1.65, 1.65)
                    painter.setBrush(QColor(255, 255, 255, 195))
                    painter.drawEllipse(QPointF(-0.4, pip_y - 0.42), 0.5, 0.5)

                painter.restore()
        else:
            # Bespoke boutique countdown / clock mode inside velvet bar
            cy = _CORE_RECT.center().y()
            ring_size = 16.0
            ring_r = QRectF(_CORE_RECT.left() + 17.5, cy - ring_size * 0.5, ring_size, ring_size)
            ring_track = QColor(124, 98, 82, 55) if not is_dark else QColor(246, 236, 224, 48)
            ring_col = pause_amber if is_paused else (blush_accent if has_alert else sage_accent)
            prog = 1.0 if state.phase == "stand_alert" else max(0.05, state.progress)
            draw_progress_ring(painter, ring_r, prog, ring_track, ring_col, width=2.25)

            # Tiny pearl/gold leading jewel at progress tip
            ang = math.radians(90.0 - prog * 360.0)
            tip = QPointF(
                ring_r.center().x() + math.cos(ang) * (ring_size * 0.5),
                ring_r.center().y() - math.sin(ang) * (ring_size * 0.5),
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gold_accent)
            painter.drawEllipse(tip, 1.7, 1.7)

            painter.setFont(dock_font(9.5, QFont.Weight.DemiBold))
            painter.setPen(pause_amber if is_paused else ink_primary)
            cd_rect = QRectF(ring_r.right() + 8.0, cy - 11.0, 82.0, 22.0)
            painter.drawText(
                cd_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                state.mode_label,
            )

            painter.setFont(dock_font(8.2, QFont.Weight.Medium))
            painter.setPen(ink_muted)
            clk_rect = QRectF(_CORE_RECT.right() - 56.0, cy - 10.0, 40.0, 20.0)
            painter.drawText(
                clk_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                state.clock_text,
            )
            # Tiny pearl separator bead
            _draw_pearl_bead(painter, QPointF(clk_rect.left() - 6.0, cy), 1.85, is_dark)

        # 6. Top asymmetric signature charms:
        #    - Top-left shoulder: muted sage grosgrain bow + dangling antique gold acorn bell
        #    - Top-right crest: treasured faceted champagne-gold crystal star (`gem_b.png`)
        bow_anchor = QPointF(_CORE_RECT.left() + 4.0, _CORE_RECT.top() - 3.0)
        bell_sway = math.sin(t * (4.6 if hovered else 2.2)) * (4.2 if hovered else 2.1)
        _draw_sage_bow_and_bell(painter, bow_anchor, is_dark, bell_sway, alert_pulse)

        star_bob = math.sin(t * 2.4 + 0.8) * 1.15
        star_rot = -8.0 + math.sin(t * 1.6) * 3.5 + (6.0 if hovered else 0.0)
        star_glow = int(85 + 55 * (0.5 + 0.5 * math.sin(t * 3.4)) + (45 if hovered else 0))
        _draw_crystal_star_gem(
            painter,
            QPointF(_CORE_RECT.right() - 10.5, _CORE_RECT.top() - 3.0 + star_bob),
            radius=7.8,
            rotation_deg=star_rot,
            glow_alpha=min(200, star_glow),
        )

        # 7. Delicate twinkling champagne & opal-silver sparkles strictly inside canvas
        sp1 = 0.45 + 0.55 * math.sin(t * 3.1 + 0.3)
        sp2 = 0.45 + 0.55 * math.sin(t * 2.7 + 2.1)
        sp3 = 0.40 + 0.60 * math.sin(t * 3.8 + 4.2)
        sp_gold = QColor("#F5D88A") if is_dark else QColor("#D9AE54")
        sp_pearl = QColor("#F2ECE2") if is_dark else QColor("#B7D1C3")
        draw_four_point_sparkle(
            painter,
            QPointF(16.0, 9.5 + math.sin(t * 1.9) * 0.8),
            radius=3.1 + 1.1 * sp1,
            fill_color=qc(sp_gold, int(110 + 135 * sp1)),
        )
        draw_four_point_sparkle(
            painter,
            QPointF(181.5, 8.0 + math.cos(t * 2.2) * 0.7),
            radius=2.6 + 0.9 * sp2,
            fill_color=qc(sp_pearl, int(95 + 130 * sp2)),
        )
        draw_four_point_sparkle(
            painter,
            QPointF(211.0, 14.5 + math.sin(t * 2.5 + 1.4) * 0.7),
            radius=2.2 + 0.9 * sp3,
            fill_color=qc(sp_gold, int(90 + 135 * sp3)),
        )

        painter.restore()
