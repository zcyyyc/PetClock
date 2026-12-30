"""Crisp Lucide-style minimalist vector icons and modern custom Qt widgets.

Provides animated theme-aware switches, crisp framed steppers, circular checkboxes,
mini progress bars, and a watch-grade luminous countdown dial.
"""

from __future__ import annotations

import math
from typing import Literal

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from .theme import DISPLAY_FONT_FAMILY, get_tokens, normalize_theme

IconName = Literal[
    "play",
    "pause",
    "reset",
    "memo",
    "settings",
    "bell",
    "check",
    "clock",
    "coffee",
    "plus",
    "minus",
    "trash",
    "edit",
    "pin",
    "volume",
    "mute",
    "close",
    "sliders",
    "sparkles",
    "image",
    "location",
    "calendar",
    "repeat",
    "timer",
    "eye",
    "hide",
    "power",
    "sun",
    "moon",
    "minimize",
    "arrow_right",
    "activity",
    "star",
    "star_filled",
    "shuffle",
    "skip_next",
    "stop",
    "heart",
    "flame",
    "expand",
    "compress",
    "gauge",
    "monitor",
    "alert",
    "mic",
    "mic_off",
    "info",
]


def draw_vector_icon(
    painter: QPainter,
    name: IconName,
    rect: QRectF,
    color: QColor,
    stroke_width: float = 1.8,
) -> None:
    """Draw a clean 24x24 Lucide-style vector icon scaled cleanly into `rect`."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    s = min(rect.width(), rect.height()) / 24.0
    ox = rect.x() + (rect.width() - 24.0 * s) * 0.5
    oy = rect.y() + (rect.height() - 24.0 * s) * 0.5
    painter.translate(ox, oy)
    painter.scale(s, s)

    pen = QPen(
        color,
        stroke_width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "play":
        p = QPainterPath()
        p.moveTo(7.5, 5.2)
        p.lineTo(18.5, 12.0)
        p.lineTo(7.5, 18.8)
        p.closeSubpath()
        painter.setBrush(QBrush(color))
        painter.drawPath(p)

    elif name == "pause":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(QRectF(6.2, 5.0, 4.0, 14.0), 1.4, 1.4)
        painter.drawRoundedRect(QRectF(13.8, 5.0, 4.0, 14.0), 1.4, 1.4)

    elif name == "reset":
        painter.drawArc(QRectF(4.5, 4.5, 15.0, 15.0), 40 * 16, 285 * 16)
        p = QPainterPath()
        p.moveTo(15.2, 4.4)
        p.lineTo(19.2, 6.2)
        p.lineTo(17.0, 10.0)
        painter.drawPath(p)

    elif name == "clock":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.8, 8.8)
        painter.drawLine(QPointF(12.0, 7.2), QPointF(12.0, 12.0))
        painter.drawLine(QPointF(12.0, 12.0), QPointF(15.6, 14.0))

    elif name == "timer":
        painter.drawLine(QPointF(9.5, 3.0), QPointF(14.5, 3.0))
        painter.drawLine(QPointF(12.0, 3.0), QPointF(12.0, 5.5))
        painter.drawEllipse(QPointF(12.0, 13.5), 7.6, 7.6)
        painter.drawLine(QPointF(12.0, 13.5), QPointF(15.2, 10.3))

    elif name == "memo":
        painter.drawRoundedRect(QRectF(4.5, 3.5, 15.0, 17.0), 2.8, 2.8)
        painter.drawLine(QPointF(8.2, 8.5), QPointF(15.8, 8.5))
        painter.drawLine(QPointF(8.2, 12.2), QPointF(15.8, 12.2))
        painter.drawLine(QPointF(8.2, 15.9), QPointF(12.8, 15.9))

    elif name == "calendar":
        painter.drawRoundedRect(QRectF(3.8, 5.2, 16.4, 15.0), 2.5, 2.5)
        painter.drawLine(QPointF(3.8, 10.0), QPointF(20.2, 10.0))
        painter.drawLine(QPointF(8.2, 3.2), QPointF(8.2, 6.6))
        painter.drawLine(QPointF(15.8, 3.2), QPointF(15.8, 6.6))

    elif name == "repeat":
        painter.drawLine(QPointF(5.0, 8.5), QPointF(18.5, 8.5))
        painter.drawLine(QPointF(15.5, 5.5), QPointF(18.8, 8.5))
        painter.drawLine(QPointF(15.5, 11.5), QPointF(18.8, 8.5))
        painter.drawLine(QPointF(19.0, 15.5), QPointF(5.5, 15.5))
        painter.drawLine(QPointF(8.5, 12.5), QPointF(5.2, 15.5))
        painter.drawLine(QPointF(8.5, 18.5), QPointF(5.2, 15.5))

    elif name == "settings":
        painter.drawEllipse(QPointF(12.0, 12.0), 3.3, 3.3)
        for i in range(8):
            ang = math.radians(i * 45.0)
            x1 = 12.0 + math.cos(ang) * 6.2
            y1 = 12.0 + math.sin(ang) * 6.2
            x2 = 12.0 + math.cos(ang) * 8.6
            y2 = 12.0 + math.sin(ang) * 8.6
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        painter.drawEllipse(QPointF(12.0, 12.0), 6.2, 6.2)

    elif name == "sliders":
        for y, cx in [(6.5, 9.0), (12.0, 15.5), (17.5, 10.5)]:
            painter.drawLine(QPointF(4.0, y), QPointF(cx - 2.4, y))
            painter.drawLine(QPointF(cx + 2.4, y), QPointF(20.0, y))
            painter.drawEllipse(QPointF(cx, y), 2.2, 2.2)

    elif name == "bell":
        p = QPainterPath()
        p.moveTo(6.2, 15.5)
        p.cubicTo(6.2, 8.8, 8.0, 5.5, 12.0, 5.5)
        p.cubicTo(16.0, 5.5, 17.8, 8.8, 17.8, 15.5)
        p.lineTo(19.5, 17.4)
        p.lineTo(4.5, 17.4)
        p.closeSubpath()
        painter.drawPath(p)
        painter.drawArc(QRectF(9.8, 17.4, 4.4, 3.6), 180 * 16, 180 * 16)

    elif name == "check":
        p = QPainterPath()
        p.moveTo(5.2, 12.4)
        p.lineTo(10.0, 17.2)
        p.lineTo(19.0, 7.2)
        painter.drawPath(p)

    elif name == "coffee":
        p = QPainterPath()
        p.moveTo(5.0, 9.0)
        p.lineTo(16.5, 9.0)
        p.lineTo(15.8, 16.5)
        p.cubicTo(15.5, 18.8, 13.5, 19.8, 10.8, 19.8)
        p.cubicTo(8.0, 19.8, 6.0, 18.8, 5.7, 16.5)
        p.closeSubpath()
        painter.drawPath(p)
        painter.drawArc(QRectF(15.2, 10.2, 4.5, 5.5), -90 * 16, 180 * 16)
        painter.drawLine(QPointF(8.5, 4.5), QPointF(8.5, 6.6))
        painter.drawLine(QPointF(12.8, 4.5), QPointF(12.8, 6.6))

    elif name == "plus":
        painter.drawLine(QPointF(12.0, 5.5), QPointF(12.0, 18.5))
        painter.drawLine(QPointF(5.5, 12.0), QPointF(18.5, 12.0))

    elif name == "minus":
        painter.drawLine(QPointF(5.5, 12.0), QPointF(18.5, 12.0))

    elif name == "minimize":
        painter.drawLine(QPointF(6.0, 12.5), QPointF(18.0, 12.5))

    elif name == "close":
        painter.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
        painter.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))

    elif name == "trash":
        painter.drawLine(QPointF(4.8, 7.0), QPointF(19.2, 7.0))
        painter.drawLine(QPointF(9.5, 4.5), QPointF(14.5, 4.5))
        p = QPainterPath()
        p.moveTo(6.8, 7.0)
        p.lineTo(7.6, 19.2)
        p.lineTo(16.4, 19.2)
        p.lineTo(17.2, 7.0)
        painter.drawPath(p)
        painter.drawLine(QPointF(10.2, 10.5), QPointF(10.2, 16.0))
        painter.drawLine(QPointF(13.8, 10.5), QPointF(13.8, 16.0))

    elif name == "edit":
        p = QPainterPath()
        p.moveTo(15.5, 4.8)
        p.lineTo(19.2, 8.5)
        p.lineTo(9.2, 18.5)
        p.lineTo(5.0, 19.2)
        p.lineTo(5.7, 15.0)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "pin":
        painter.drawLine(QPointF(12.0, 15.5), QPointF(12.0, 20.5))
        p = QPainterPath()
        p.moveTo(7.5, 15.5)
        p.lineTo(16.5, 15.5)
        p.lineTo(15.2, 10.5)
        p.lineTo(16.2, 5.2)
        p.lineTo(7.8, 5.2)
        p.lineTo(8.8, 10.5)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "volume":
        p = QPainterPath()
        p.moveTo(4.5, 9.5)
        p.lineTo(8.5, 9.5)
        p.lineTo(13.2, 5.5)
        p.lineTo(13.2, 18.5)
        p.lineTo(8.5, 14.5)
        p.lineTo(4.5, 14.5)
        p.closeSubpath()
        painter.drawPath(p)
        painter.drawArc(QRectF(14.5, 8.5, 4.5, 7.0), -55 * 16, 110 * 16)
        painter.drawArc(QRectF(15.5, 6.2, 6.2, 11.6), -55 * 16, 110 * 16)

    elif name == "mute":
        p = QPainterPath()
        p.moveTo(4.5, 9.5)
        p.lineTo(8.5, 9.5)
        p.lineTo(13.2, 5.5)
        p.lineTo(13.2, 18.5)
        p.lineTo(8.5, 14.5)
        p.lineTo(4.5, 14.5)
        p.closeSubpath()
        painter.drawPath(p)
        painter.drawLine(QPointF(16.0, 9.5), QPointF(20.5, 14.5))
        painter.drawLine(QPointF(20.5, 9.5), QPointF(16.0, 14.5))

    elif name == "sparkles":
        p = QPainterPath()
        p.moveTo(12.0, 4.0)
        p.quadTo(12.0, 12.0, 20.0, 12.0)
        p.quadTo(12.0, 12.0, 12.0, 20.0)
        p.quadTo(12.0, 12.0, 4.0, 12.0)
        p.quadTo(12.0, 12.0, 12.0, 4.0)
        painter.drawPath(p)

    elif name == "image":
        painter.drawRoundedRect(QRectF(4.0, 5.0, 16.0, 14.0), 2.5, 2.5)
        painter.drawEllipse(QPointF(9.0, 9.5), 1.6, 1.6)
        p = QPainterPath()
        p.moveTo(4.5, 16.5)
        p.lineTo(10.0, 11.8)
        p.lineTo(14.0, 15.0)
        p.lineTo(16.5, 13.0)
        p.lineTo(19.5, 16.5)
        painter.drawPath(p)

    elif name == "location":
        p = QPainterPath()
        p.moveTo(12.0, 20.2)
        p.cubicTo(12.0, 20.2, 6.2, 14.2, 6.2, 9.8)
        p.cubicTo(6.2, 6.2, 8.8, 4.0, 12.0, 4.0)
        p.cubicTo(15.2, 4.0, 17.8, 6.2, 17.8, 9.8)
        p.cubicTo(17.8, 14.2, 12.0, 20.2, 12.0, 20.2)
        painter.drawPath(p)
        painter.drawEllipse(QPointF(12.0, 9.8), 2.2, 2.2)

    elif name == "eye":
        p = QPainterPath()
        p.moveTo(3.5, 12.0)
        p.cubicTo(6.5, 6.8, 17.5, 6.8, 20.5, 12.0)
        p.cubicTo(17.5, 17.2, 6.5, 17.2, 3.5, 12.0)
        painter.drawPath(p)
        painter.drawEllipse(QPointF(12.0, 12.0), 2.6, 2.6)

    elif name == "hide":
        painter.drawArc(QRectF(4.2, 7.5, 15.6, 9.0), 195 * 16, 150 * 16)
        painter.drawLine(QPointF(5.5, 5.5), QPointF(18.5, 18.5))

    elif name == "power":
        painter.drawLine(QPointF(12.0, 4.2), QPointF(12.0, 11.5))
        painter.drawArc(QRectF(5.2, 5.6, 13.6, 13.6), 130 * 16, 280 * 16)

    elif name == "sun":
        painter.drawEllipse(QPointF(12.0, 12.0), 4.0, 4.0)
        for i in range(8):
            ang = math.radians(i * 45.0)
            x1 = 12.0 + math.cos(ang) * 6.8
            y1 = 12.0 + math.sin(ang) * 6.8
            x2 = 12.0 + math.cos(ang) * 9.0
            y2 = 12.0 + math.sin(ang) * 9.0
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif name == "moon":
        p = QPainterPath()
        p.moveTo(19.2, 14.5)
        p.cubicTo(17.4, 15.3, 15.2, 15.2, 13.4, 13.9)
        p.cubicTo(10.6, 11.9, 9.8, 8.2, 11.3, 5.2)
        p.cubicTo(7.4, 5.6, 4.5, 8.9, 4.5, 12.9)
        p.cubicTo(4.5, 17.1, 7.9, 20.5, 12.1, 20.5)
        p.cubicTo(15.5, 20.5, 18.3, 18.1, 19.2, 14.5)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "arrow_right":
        painter.drawLine(QPointF(6.0, 12.0), QPointF(17.5, 12.0))
        p = QPainterPath()
        p.moveTo(13.0, 7.5)
        p.lineTo(17.8, 12.0)
        p.lineTo(13.0, 16.5)
        painter.drawPath(p)

    elif name == "activity":
        p = QPainterPath()
        p.moveTo(3.5, 12.5)
        p.lineTo(7.5, 12.5)
        p.lineTo(10.2, 6.2)
        p.lineTo(13.8, 18.0)
        p.lineTo(16.5, 12.5)
        p.lineTo(20.5, 12.5)
        painter.drawPath(p)

    elif name in ("star", "star_filled"):
        p = QPainterPath()
        for i in range(10):
            ang = math.radians(i * 36.0 - 90.0)
            rad = 8.4 if i % 2 == 0 else 3.8
            px = 12.0 + math.cos(ang) * rad
            py = 12.2 + math.sin(ang) * rad
            if i == 0:
                p.moveTo(px, py)
            else:
                p.lineTo(px, py)
        p.closeSubpath()
        if name == "star_filled":
            painter.setBrush(QBrush(color))
        painter.drawPath(p)

    elif name == "shuffle":
        p1 = QPainterPath()
        p1.moveTo(4.0, 17.5)
        p1.lineTo(8.5, 17.5)
        p1.lineTo(15.5, 6.5)
        p1.lineTo(19.5, 6.5)
        painter.drawPath(p1)
        p2 = QPainterPath()
        p2.moveTo(4.0, 6.5)
        p2.lineTo(8.5, 6.5)
        p2.lineTo(10.6, 9.8)
        painter.drawPath(p2)
        p3 = QPainterPath()
        p3.moveTo(13.4, 14.2)
        p3.lineTo(15.5, 17.5)
        p3.lineTo(19.5, 17.5)
        painter.drawPath(p3)
        for ay in (6.5, 17.5):
            painter.drawLine(QPointF(17.2, ay - 2.3), QPointF(19.8, ay))
            painter.drawLine(QPointF(17.2, ay + 2.3), QPointF(19.8, ay))

    elif name == "skip_next":
        p = QPainterPath()
        p.moveTo(5.5, 6.2)
        p.lineTo(14.5, 12.0)
        p.lineTo(5.5, 17.8)
        p.closeSubpath()
        painter.setBrush(QBrush(color))
        painter.drawPath(p)
        painter.drawLine(QPointF(18.0, 6.2), QPointF(18.0, 17.8))

    elif name == "stop":
        painter.setBrush(QBrush(color))
        painter.drawRoundedRect(QRectF(6.2, 6.2, 11.6, 11.6), 2.4, 2.4)

    elif name == "heart":
        p = QPainterPath()
        p.moveTo(12.0, 19.6)
        p.cubicTo(5.2, 14.8, 3.8, 10.2, 5.8, 7.2)
        p.cubicTo(7.6, 4.6, 10.8, 5.4, 12.0, 7.8)
        p.cubicTo(13.2, 5.4, 16.4, 4.6, 18.2, 7.2)
        p.cubicTo(20.2, 10.2, 18.8, 14.8, 12.0, 19.6)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "flame":
        p = QPainterPath()
        p.moveTo(12.2, 3.8)
        p.cubicTo(16.2, 7.2, 18.5, 10.6, 18.2, 14.4)
        p.cubicTo(18.0, 17.8, 15.4, 20.2, 12.0, 20.2)
        p.cubicTo(8.4, 20.2, 5.8, 17.6, 6.0, 14.0)
        p.cubicTo(6.2, 11.0, 8.2, 9.2, 9.4, 7.4)
        p.cubicTo(9.8, 9.4, 10.8, 10.2, 11.4, 10.2)
        p.cubicTo(11.0, 7.6, 11.4, 5.4, 12.2, 3.8)
        p.closeSubpath()
        painter.drawPath(p)

    elif name == "expand":
        painter.drawLine(QPointF(14.5, 4.5), QPointF(19.5, 4.5))
        painter.drawLine(QPointF(19.5, 4.5), QPointF(19.5, 9.5))
        painter.drawLine(QPointF(13.5, 10.5), QPointF(19.5, 4.5))
        painter.drawLine(QPointF(9.5, 19.5), QPointF(4.5, 19.5))
        painter.drawLine(QPointF(4.5, 19.5), QPointF(4.5, 14.5))
        painter.drawLine(QPointF(10.5, 13.5), QPointF(4.5, 19.5))

    elif name == "compress":
        painter.drawLine(QPointF(4.5, 10.0), QPointF(10.0, 10.0))
        painter.drawLine(QPointF(10.0, 10.0), QPointF(10.0, 4.5))
        painter.drawLine(QPointF(4.5, 4.5), QPointF(10.0, 10.0))
        painter.drawLine(QPointF(19.5, 14.0), QPointF(14.0, 14.0))
        painter.drawLine(QPointF(14.0, 14.0), QPointF(14.0, 19.5))
        painter.drawLine(QPointF(19.5, 19.5), QPointF(14.0, 14.0))

    elif name == "gauge":
        painter.drawArc(QRectF(4.2, 5.5, 15.6, 15.6), 15 * 16, 150 * 16)
        painter.drawLine(QPointF(12.0, 14.5), QPointF(16.2, 9.8))
        painter.drawEllipse(QPointF(12.0, 14.5), 1.6, 1.6)

    elif name == "monitor":
        painter.drawRoundedRect(QRectF(3.5, 4.5, 17.0, 12.2), 2.2, 2.2)
        painter.drawLine(QPointF(9.0, 20.0), QPointF(15.0, 20.0))
        painter.drawLine(QPointF(12.0, 16.7), QPointF(12.0, 20.0))

    elif name == "alert":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.6, 8.6)
        painter.drawLine(QPointF(12.0, 8.0), QPointF(12.0, 12.8))
        painter.drawPoint(QPointF(12.0, 16.0))

    elif name == "mic":
        painter.drawRoundedRect(QRectF(9.0, 3.0, 6.0, 10.5), 3.0, 3.0)
        painter.drawLine(QPointF(5.5, 10.5), QPointF(5.5, 11.5))
        painter.drawLine(QPointF(18.5, 10.5), QPointF(18.5, 11.5))
        painter.drawArc(QRectF(5.5, 5.5, 13.0, 12.0), 180 * 16, 180 * 16)
        painter.drawLine(QPointF(12.0, 17.5), QPointF(12.0, 20.8))
        painter.drawLine(QPointF(8.5, 20.8), QPointF(15.5, 20.8))

    elif name == "mic_off":
        # Upper-right capsule segment above the diagonal slash
        p_top = QPainterPath()
        p_top.moveTo(9.0, 5.8)
        p_top.arcTo(QRectF(9.0, 3.0, 6.0, 6.0), 180.0, -180.0)
        p_top.lineTo(15.0, 10.2)
        painter.drawPath(p_top)
        # Lower-left capsule segment below the diagonal slash
        p_bot = QPainterPath()
        p_bot.moveTo(9.0, 10.5)
        p_bot.arcTo(QRectF(9.0, 7.5, 6.0, 6.0), 180.0, 105.0)
        painter.drawPath(p_bot)
        # Cradle (left vertical + lower arc up to slash + right top stub)
        painter.drawLine(QPointF(5.5, 10.5), QPointF(5.5, 11.5))
        painter.drawArc(QRectF(5.5, 5.5, 13.0, 12.0), 180 * 16, 125 * 16)
        painter.drawLine(QPointF(18.5, 10.5), QPointF(18.5, 11.8))
        # Stem & base
        painter.drawLine(QPointF(12.0, 17.5), QPointF(12.0, 20.8))
        painter.drawLine(QPointF(8.5, 20.8), QPointF(15.5, 20.8))
        # Diagonal mute slash
        painter.drawLine(QPointF(3.8, 3.8), QPointF(20.2, 20.2))

    elif name == "info":
        painter.drawEllipse(QPointF(12.0, 12.0), 8.6, 8.6)
        painter.drawLine(QPointF(12.0, 11.4), QPointF(12.0, 16.2))
        painter.drawPoint(QPointF(12.0, 8.2))

    painter.restore()


def make_icon(
    name: IconName,
    color: str = "#334155",
    size: int = 18,
    stroke_width: float = 1.9,
) -> QIcon:
    """Create a crisp 2x retina QIcon for buttons, menus, and sidebar items."""
    px = size * 2
    img = QImage(px, px, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    draw_vector_icon(p, name, QRectF(2, 2, px - 4, px - 4), QColor(color), stroke_width)
    p.end()
    pix = QPixmap.fromImage(img)
    pix.setDevicePixelRatio(2.0)
    return QIcon(pix)


class ToggleSwitch(QWidget):
    """Silky animated macOS-style pill toggle switch with theme awareness."""

    toggled = pyqtSignal(bool)

    def __init__(
        self,
        checked: bool = False,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._checked = bool(checked)
        self._theme = normalize_theme(theme)
        self._hovered = False
        self._pos: float = 1.0 if self._checked else 0.0
        self.setFixedSize(42, 24)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

    def _on_anim_value(self, val: object) -> None:
        self._pos = float(val)  # type: ignore[arg-type]
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animate: bool = False) -> None:
        checked = bool(checked)
        if self._checked != checked:
            self._checked = checked
            if animate:
                self._anim.stop()
                self._anim.setStartValue(self._pos)
                self._anim.setEndValue(1.0 if checked else 0.0)
                self._anim.start()
            else:
                self._anim.stop()
                self._pos = 1.0 if checked else 0.0
                self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._checked = not self._checked
            self._anim.stop()
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(1.0 if self._checked else 0.0)
            self._anim.start()
            self.toggled.emit(self._checked)
            event.accept()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)

        # Interpolate off track -> active emerald-teal gradient
        off_col = QColor(t["switch_off_hover"] if self._hovered else t["switch_off"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(off_col))
        p.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)

        if self._pos > 0.01:
            p.save()
            p.setOpacity(self._pos)
            grad = QLinearGradient(r.left(), 0, r.right(), 0)
            grad.setColorAt(0.0, QColor(t["accent_light"]))
            grad.setColorAt(1.0, QColor(t["accent"]))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
            p.restore()

        # Crisp floating thumb with soft shadow
        knob_r = 8.5
        min_x = 12.0
        max_x = self.width() - 12.0
        cx = min_x + (max_x - min_x) * self._pos
        cy = self.height() * 0.5
        p.setBrush(QBrush(QColor(0, 0, 0, 34)))
        p.drawEllipse(QPointF(cx, cy + 1.1), knob_r, knob_r)
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QPointF(cx, cy), knob_r, knob_r)


class StepperControl(QFrame):
    """Crisp framed inline `-  30 分钟  +` stepper with full Light/Dark theme support."""

    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        minimum: int = 1,
        maximum: int = 240,
        value: int = 30,
        step: int = 1,
        suffix: str = " 分钟",
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._min = minimum
        self._max = maximum
        self._value = value
        self._step = step
        self._suffix = suffix
        self._theme = normalize_theme(theme)

        self.setObjectName("StepperBox")
        self.setFixedHeight(36)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(4)

        self.btn_dec = QPushButton()
        self.btn_dec.setObjectName("StepBtn")
        self.btn_dec.setIconSize(QSize(13, 13))
        self.btn_dec.setFixedSize(28, 28)
        self.btn_dec.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_dec.setAutoRepeat(True)
        self.btn_dec.setAutoRepeatDelay(300)
        self.btn_dec.setAutoRepeatInterval(65)
        self.btn_dec.clicked.connect(lambda: self._bump(-self._step))

        self.val_lbl = QLabel()
        self.val_lbl.setObjectName("StepVal")
        self.val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.val_lbl.setMinimumWidth(62)

        self.btn_inc = QPushButton()
        self.btn_inc.setObjectName("StepBtn")
        self.btn_inc.setIconSize(QSize(13, 13))
        self.btn_inc.setFixedSize(28, 28)
        self.btn_inc.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_inc.setAutoRepeat(True)
        self.btn_inc.setAutoRepeatDelay(300)
        self.btn_inc.setAutoRepeatInterval(65)
        self.btn_inc.clicked.connect(lambda: self._bump(self._step))

        lay.addWidget(self.btn_dec)
        lay.addWidget(self.val_lbl, 1)
        lay.addWidget(self.btn_inc)

        self.set_theme(self._theme)
        self._sync_label()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        self.btn_dec.setIcon(make_icon("minus", t["icon_default"], 13, 2.2))
        self.btn_inc.setIcon(make_icon("plus", t["icon_default"], 13, 2.2))
        self.setStyleSheet(
            f"""
            QFrame#StepperBox {{
                background-color: {t["card_bg"]};
                border: 1px solid {t["input_border"]};
                border-radius: 10px;
            }}
            QPushButton#StepBtn {{
                background-color: {t["subcard_bg"]};
                border: 1px solid {t["card_border"]};
                border-radius: 7px;
            }}
            QPushButton#StepBtn:hover {{
                background-color: {t["accent_soft"]};
                border-color: {t["accent_border"]};
            }}
            QLabel#StepVal {{
                font-family: {DISPLAY_FONT_FAMILY};
                font-size: 13px;
                font-weight: 600;
                color: {t["text_primary"]};
                background: transparent;
                border: none;
            }}
            """
        )

    def value(self) -> int:
        return self._value

    def setValue(self, val: int) -> None:
        clamped = max(self._min, min(self._max, int(val)))
        if clamped != self._value:
            self._value = clamped
            self._sync_label()

    def _bump(self, delta: int) -> None:
        nxt = max(self._min, min(self._max, self._value + delta))
        if nxt != self._value:
            self._value = nxt
            self._sync_label()
            self.valueChanged.emit(self._value)

    def _sync_label(self) -> None:
        self.val_lbl.setText(f"{self._value}{self._suffix}")


class RoundCheckBox(QWidget):
    """Minimalist Things-3 style circular checkbox with optional inline label."""

    toggled = pyqtSignal(bool)

    def __init__(
        self,
        text: str = "",
        checked: bool = False,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._text = text
        self._checked = bool(checked)
        self._theme = normalize_theme(theme)
        self._hovered = False
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._update_size()

    def _update_size(self) -> None:
        if self._text:
            fm = QFontMetrics(QFont("Microsoft YaHei UI", 9))
            w = 22 + 8 + fm.horizontalAdvance(self._text) + 6
            self.setMinimumSize(w, 24)
            self.setFixedHeight(24)
        else:
            self.setFixedSize(22, 22)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool) -> None:
        checked = bool(checked)
        if self._checked != checked:
            self._checked = checked
            self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._checked = not self._checked
            self.update()
            self.toggled.emit(self._checked)
            event.accept()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cy = self.height() * 0.5
        r = 8.5
        cx = 11.0

        if self._checked:
            p.setPen(Qt.PenStyle.NoPen)
            grad = QLinearGradient(cx - r, cy - r, cx + r, cy + r)
            grad.setColorAt(0.0, QColor(t["accent_light"]))
            grad.setColorAt(1.0, QColor(t["accent"]))
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(cx, cy), r, r)

            # Crisp white checkmark
            pen = QPen(
                QColor("#FFFFFF"),
                2.0,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            ck = QPainterPath()
            ck.moveTo(cx - 3.8, cy + 0.3)
            ck.lineTo(cx - 1.0, cy + 3.1)
            ck.lineTo(cx + 4.0, cy - 2.8)
            p.drawPath(ck)
        else:
            border_col = QColor(t["accent"] if self._hovered else t["card_hover_border"])
            p.setPen(QPen(border_col, 1.6))
            fill_col = QColor(t["accent_soft"] if self._hovered else t["card_bg"])
            p.setBrush(QBrush(fill_col))
            p.drawEllipse(QPointF(cx, cy), r - 0.5, r - 0.5)

        if self._text:
            p.setPen(QColor(t["text_secondary"]))
            p.setFont(QFont("Microsoft YaHei UI", 9))
            p.drawText(
                QRectF(27.0, 0.0, self.width() - 28.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self._text,
            )


class MiniProgressBar(QWidget):
    """Sleek 5px rounded gradient progress bar for sidebar daily goal tracking."""

    def __init__(self, theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._progress: float = 0.0
        self._theme = normalize_theme(theme)
        self.setFixedHeight(6)

    def set_progress(self, progress: float) -> None:
        self._progress = max(0.0, min(1.0, float(progress)))
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(0.0, 0.5, self.width(), self.height() - 1.0)
        rad = r.height() * 0.5

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(t["track_bg"])))
        p.drawRoundedRect(r, rad, rad)

        if self._progress > 0.005:
            fw = max(r.height(), r.width() * self._progress)
            fr = QRectF(0.0, 0.5, min(r.width(), fw), r.height())
            grad = QLinearGradient(fr.left(), 0, fr.right(), 0)
            grad.setColorAt(0.0, QColor(t["accent_light"]))
            grad.setColorAt(1.0, QColor(t["accent_cyan"]))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(fr, rad, rad)


class CountdownRingWidget(QWidget):
    """Watch-grade luminous circular countdown dial with precision 60-tick bezel."""

    def __init__(self, theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self._progress = 0.0
        self._time_text = "30:00"
        self._subtitle = "距离下次起身"
        self._badge_text = "专注计时"
        self._eta_text = ""
        self._accent = QColor("#10B981")
        self._accent_end = QColor("#06B6D4")
        self.setFixedSize(228, 228)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_state(
        self,
        progress: float,
        time_text: str,
        subtitle: str,
        accent_hex: str,
        accent_end_hex: str,
        badge_text: str = "",
        eta_text: str = "",
    ) -> None:
        self._progress = max(0.0, min(1.0, progress))
        self._time_text = time_text
        self._subtitle = subtitle
        self._accent = QColor(accent_hex)
        self._accent_end = QColor(accent_end_hex)
        self._badge_text = badge_text or subtitle
        self._eta_text = eta_text
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = float(self.width()), float(self.height())
        cx, cy = w * 0.5, h * 0.5
        ring_margin = 24.0
        ring_rect = QRectF(
            ring_margin, ring_margin, w - ring_margin * 2.0, h - ring_margin * 2.0
        )
        ring_rad = ring_rect.width() * 0.5

        # 1. Soft studio radial ambient halo behind dial
        halo = QRadialGradient(QPointF(cx, cy), ring_rad + 22.0)
        glow_c = QColor(self._accent)
        glow_c.setAlpha(34 if is_dark else 20)
        glow_mid = QColor(self._accent_end)
        glow_mid.setAlpha(12 if is_dark else 7)
        halo.setColorAt(0.45, glow_c)
        halo.setColorAt(0.80, glow_mid)
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(cx, cy), ring_rad + 22.0, ring_rad + 22.0)

        # 2. Outer 60-tick precision watch bezel
        tick_minor_col = QColor(148, 163, 184, 46 if is_dark else 62)
        tick_major_col = QColor(148, 163, 184, 98 if is_dark else 108)
        for i in range(60):
            ang = math.radians(i * 6.0 - 90.0)
            is_major = (i % 5) == 0
            r_in = ring_rad + (10.5 if is_major else 12.0)
            r_out = ring_rad + (16.5 if is_major else 15.0)
            p.setPen(
                QPen(
                    tick_major_col if is_major else tick_minor_col,
                    1.4 if is_major else 1.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            p.drawLine(
                QPointF(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
                QPointF(cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out),
            )

        # 3. Inner gradient dial disc with delicate 1px rim
        inner_r = ring_rect.adjusted(7.0, 7.0, -7.0, -7.0)
        disc_grad = QLinearGradient(inner_r.left(), inner_r.top(), inner_r.left(), inner_r.bottom())
        disc_grad.setColorAt(0.0, QColor(t["ring_disc_top"]))
        disc_grad.setColorAt(1.0, QColor(t["ring_disc_bot"]))
        p.setPen(QPen(QColor(t["card_border"]), 1.0))
        p.setBrush(QBrush(disc_grad))
        p.drawEllipse(inner_r)

        # 4. Track groove
        track_pen = QPen(
            QColor(t["ring_track"]),
            9.5,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
        p.setPen(track_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(ring_rect)

        # 5. Luminous gradient progress arc (glow bloom pass + crisp stroke + endpoint orb)
        eff_prog = max(0.008, self._progress) if self._progress > 0.001 else 0.0
        if eff_prog > 0.0:
            span = -int(round(eff_prog * 360.0 * 16.0))

            # Soft outer bloom pass
            bloom_c = QColor(self._accent)
            bloom_c.setAlpha(46 if is_dark else 34)
            bloom_pen = QPen(bloom_c, 16.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(bloom_pen)
            p.drawArc(ring_rect, 90 * 16, span)

            # Main crisp gradient arc
            arc_grad = QLinearGradient(
                ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom()
            )
            arc_grad.setColorAt(0.0, self._accent)
            arc_grad.setColorAt(1.0, self._accent_end)
            arc_pen = QPen(QBrush(arc_grad), 9.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            p.setPen(arc_pen)
            p.drawArc(ring_rect, 90 * 16, span)

            # Glowing endpoint orb
            tip_ang = math.radians(-90.0 + eff_prog * 360.0)
            tx = cx + math.cos(tip_ang) * ring_rad
            ty = cy + math.sin(tip_ang) * ring_rad
            orb_glow = QColor(self._accent_end)
            orb_glow.setAlpha(85 if is_dark else 65)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(orb_glow))
            p.drawEllipse(QPointF(tx, ty), 7.2, 7.2)
            p.setBrush(QBrush(self._accent_end))
            p.drawEllipse(QPointF(tx, ty), 4.6, 4.6)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(tx, ty), 2.2, 2.2)

        # 6. Top micro-status badge pill
        badge_font = QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold)
        p.setFont(badge_font)
        fm = QFontMetrics(badge_font)
        b_txt = self._badge_text
        bw = fm.horizontalAdvance(b_txt) + 22.0
        bh = 20.0
        b_rect = QRectF(cx - bw * 0.5, cy - 48.0, bw, bh)

        badge_bg = QColor(self._accent)
        badge_bg.setAlpha(34 if is_dark else 24)
        badge_border = QColor(self._accent)
        badge_border.setAlpha(72 if is_dark else 58)
        p.setPen(QPen(badge_border, 0.9))
        p.setBrush(QBrush(badge_bg))
        p.drawRoundedRect(b_rect, bh * 0.5, bh * 0.5)

        # Live dot inside pill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._accent))
        p.drawEllipse(QPointF(b_rect.left() + 9.0, b_rect.center().y()), 2.6, 2.6)

        p.setPen(self._accent)
        p.drawText(
            QRectF(b_rect.left() + 14.0, b_rect.top(), b_rect.width() - 16.0, bh),
            Qt.AlignmentFlag.AlignCenter,
            b_txt,
        )

        # 7. Crisp large tabular digits
        p.setPen(QColor(t["text_primary"]))
        time_font = QFont("Segoe UI Variable Display", 30, QFont.Weight.DemiBold)
        time_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        p.setFont(time_font)
        p.drawText(
            QRectF(0.0, cy - 23.0, w, 46.0),
            Qt.AlignmentFlag.AlignCenter,
            self._time_text,
        )

        # 8. Bottom ETA / subtitle
        bottom_txt = self._eta_text or self._subtitle
        p.setPen(QColor(t["text_muted"]))
        sub_font = QFont("Microsoft YaHei UI", 8, QFont.Weight.Normal)
        p.setFont(sub_font)
        p.drawText(
            QRectF(0.0, cy + 27.0, w, 20.0),
            Qt.AlignmentFlag.AlignCenter,
            bottom_txt,
        )
