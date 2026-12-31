"""Sleek frameless desktop pet widget with Dynamic-Island glass dock & clean notification card."""

from __future__ import annotations

import math
import random
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QFont,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .alert_cards import (
    STAGE_RADIUS,
    BaseExerciseCardRenderer,
    ExerciseCardState,
    get_exercise_card_renderer,
)
from .chibi_renderer import ChibiRenderer, PetPose
from .exercises import (
    EXERCISE_CATEGORY_COLORS,
    EXERCISE_ROUTINES,
    STEALTH_LABELS,
    SeatedExercise,
    compute_cycle_state,
    format_duration_cn,
    pick_recommended_exercise,
    routine_total_seconds,
)
from .icons import IconName, draw_vector_icon, make_icon
from .models import CATEGORY_COLORS, AppState, MemoEvent, custom_config_from_settings
from .pet_docks import BasePetDockRenderer, DockState, get_pet_dock_renderer
from .pets import (
    BUILTIN_PET_STYLES,
    DEFAULT_PET_NAMES,
    PET_SPECIES,
    get_action_def,
    get_auto_behavior_pool,
    get_menu_actions,
    get_pet_spec,
    is_action_valid_for_style,
)
from .scheduler import SeatScheduler
from .sound import (
    SOUND_STYLE_OPTIONS,
    play_break_done,
    play_dizzy_chime,
    play_exercise_complete,
    play_exercise_step_tick,
    play_memo_alert,
    play_pat_chime,
    play_pet_pat_sound,
    play_popup_chime,
    play_rest_start,
    play_snooze_pout,
    play_stand_alert,
    play_stand_done,
    set_reminder_sound_style,
)
from .theme import (
    DISPLAY_FONT_FAMILY,
    UI_FONT_FAMILY,
    get_tokens,
    hex_to_rgba,
    normalize_theme,
    style_menu,
)

STAND_MESSAGES = [
    "已坐满 {mins} 分钟，起来伸个懒腰吧~",
    "久坐伤腰哦，站起来喝口水吧！",
    "专注 {mins} 分钟啦，远眺放松一下~",
]

PAT_MESSAGES = [
    "嘿嘿，摸摸头花～保持好坐姿哦！",
    "离下次起身还有 {rem}，继续加油~",
    "今天也在认真努力，累了随时休息！",
    "双击我可快速调计时或记备忘哦~",
]

CUSTOM_PAT_MESSAGES = [
    "嘿嘿，摸摸头～保持好坐姿哦！",
    "离下次起身还有 {rem}，继续加油~",
    "今天也在认真努力，累了随时休息！",
    "双击我可快速调计时或记备忘哦~",
]

REST_PAT_MESSAGES = [
    "盖着小叶子陪休中，还剩 {rem}~",
    "钻进小窝打盹中，还剩 {rem}~",
    "闭目养神中，{rem} 后满血开工~",
]

EXERCISE_PAT_CHEERS = [
    "跟着节奏动起来，活力满满~",
    "超标准！再坚持 {rem} 完成~",
    "摸摸花冠充电，慢而稳更有效~",
    "坐着也能悄悄活血，太棒啦~",
]

CUSTOM_EXERCISE_PAT_CHEERS = [
    "跟着节奏动起来，活力满满~",
    "超标准！再坚持 {rem} 完成~",
    "摸摸充电，慢而稳更有效~",
    "坐着也能悄悄活血，太棒啦~",
]

AlertKind = Literal["stand", "memo"]


@dataclass
class AlertItem:
    kind: AlertKind
    title: str
    message: str
    category: str = ""
    event_id: str = ""
    sit_minutes: int = 30


_DEFAULT_ACTION_SPECS: dict[str, tuple[float, int]] = {
    "roll_tumble": (2.4, 0),
    "flower_shake": (3.0, 0),
    "sneeze": (3.8, 1800),
    "joy_hop": (4.2, 0),
    "yawn_stretch": (4.6, 0),
    "walk": (5.0, 0),
    "sing_hum": (6.2, 0),
    "cry_pout": (6.5, 0),
    "burrow_peek": (6.4, 0),
    "bee_visit": (6.6, 1580),
}


def _smootherstep(x: float) -> float:
    u = max(0.0, min(1.0, x))
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def _window_envelope(p: float, start: float, end: float, ramp: float) -> float:
    if p <= start or p >= end:
        return 0.0
    eff_ramp = min(ramp, (end - start) * 0.45)
    if eff_ramp <= 1e-6:
        return 1.0
    if p < start + eff_ramp:
        return _smootherstep((p - start) / eff_ramp)
    if p > end - eff_ramp:
        return _smootherstep((end - p) / eff_ramp)
    return 1.0


def _subtle_pulse_tint(accent_hex: str, is_dark: bool) -> str:
    """Return a refined, calm tint of `accent_hex` for the tiny pulse icon inside BtnFollow."""
    c = QColor(accent_hex)
    if not c.isValid():
        return "#6EE7B7" if not is_dark else "#2B9E8F"
    if not is_dark:
        # Brighten softly against deep espresso-charcoal #1F2329
        r = int(round(c.red() + (255 - c.red()) * 0.34))
        g = int(round(c.green() + (255 - c.green()) * 0.34))
        b = int(round(c.blue() + (255 - c.blue()) * 0.34))
    else:
        # Deepen slightly against warm ivory #F2F2EE
        r = int(round(c.red() * 0.86 + 24 * 0.14))
        g = int(round(c.green() * 0.86 + 27 * 0.14))
        b = int(round(c.blue() * 0.86 + 34 * 0.14))
    return f"#{r:02X}{g:02X}{b:02X}"


def _bubble_surface_hex(theme: str) -> str:
    return "#181B22" if normalize_theme(theme) == "dark" else "#FCFCFB"


def _build_bubble_qss(theme: str, accent_hex: str) -> str:
    """Gallery-grade calm Apple-Fitness+ / Headspace QSS for SpeechBubbleWidget."""
    is_dark = normalize_theme(theme) == "dark"
    t = get_tokens(theme)
    surface = _bubble_surface_hex(theme)
    card_border = "rgba(255, 255, 255, 26)" if is_dark else "rgba(15, 23, 42, 16)"
    badge_bg = hex_to_rgba(accent_hex, 0.14 if is_dark else 0.10)
    badge_border = hex_to_rgba(accent_hex, 0.24 if is_dark else 0.18)

    frosted_bg = "rgba(20, 24, 32, 174)" if is_dark else "rgba(255, 255, 255, 200)"
    frosted_hover = "rgba(28, 33, 44, 218)" if is_dark else "rgba(255, 255, 255, 240)"
    frosted_bd = "rgba(255, 255, 255, 34)" if is_dark else "rgba(15, 23, 42, 16)"
    frosted_fg = "#F1F3F6" if is_dark else "#2B3038"

    primary_bg = "#F2F2EE" if is_dark else "#1F2329"
    primary_hover = "#E3E3DC" if is_dark else "#2E333C"
    primary_fg = "#181B22" if is_dark else "#FFFFFF"

    more_bg = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(15, 23, 42, 0.055)"
    more_hover = "rgba(255, 255, 255, 0.14)" if is_dark else "rgba(15, 23, 42, 0.10)"

    ghost_fg = "#98A1B0" if is_dark else "#666E7C"
    ghost_hover_fg = "#F1F3F6" if is_dark else "#1C1E21"
    ghost_hover_bg = "rgba(255, 255, 255, 0.07)" if is_dark else "rgba(15, 23, 42, 0.05)"

    title_fg = "#F3F4F6" if is_dark else "#1C1E21"
    dur_fg = "#8D94A1" if is_dark else "#8A909A"
    queue_bg = "rgba(255, 255, 255, 0.07)" if is_dark else "rgba(15, 23, 42, 0.055)"

    return f"""
QFrame#NotifCard {{
    background-color: {surface};
    border: 1px solid {card_border};
    border-radius: 20px;
}}
QFrame#NotifBadge {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 10px;
}}
QLabel#NotifTag {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11px;
    font-weight: 600;
    color: {accent_hex};
    background: transparent;
}}
QFrame#StageFrostedPill {{
    background-color: {frosted_bg};
    border: 1px solid {frosted_bd};
    border-radius: 11px;
}}
QLabel#StageFrostedText {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 700;
    color: {frosted_fg};
    background: transparent;
}}
QPushButton#StageFloatBtn {{
    background-color: {frosted_bg};
    border: 1px solid {frosted_bd};
    border-radius: 12px;
}}
QPushButton#StageFloatBtn:hover {{
    background-color: {frosted_hover};
}}
QLabel#QueueTag {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10px;
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {queue_bg};
    border: none;
    border-radius: 7px;
    padding: 1px 6px;
}}
QLabel#NotifTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 14px;
    font-weight: 700;
    color: {title_fg};
    background: transparent;
}}
QLabel#NotifBody {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QPushButton#NotifCloseBtn {{
    background: transparent;
    border: none;
    border-radius: 11px;
}}
QPushButton#NotifCloseBtn:hover {{
    background-color: {ghost_hover_bg};
}}
QLabel#RecTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 15px;
    font-weight: 700;
    color: {title_fg};
    background: transparent;
}}
QLabel#RecDurText {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12px;
    font-weight: 600;
    color: {dur_fg};
    background: transparent;
    border: none;
    padding: 0px;
}}
QLabel#RecMeta {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QPushButton#BtnFollow {{
    font-family: {UI_FONT_FAMILY};
    font-size: 13px;
    font-weight: 600;
    color: {primary_fg};
    background-color: {primary_bg};
    border: none;
    border-radius: 18px;
    padding: 0px 14px;
}}
QPushButton#BtnFollow:hover {{
    background-color: {primary_hover};
}}
QPushButton#BtnMoreIcon {{
    background-color: {more_bg};
    border: none;
    border-radius: 18px;
}}
QPushButton#BtnMoreIcon:hover {{
    background-color: {more_hover};
}}
QPushButton#BtnGhostChip {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 500;
    color: {ghost_fg};
    background: transparent;
    border: none;
    border-radius: 10px;
    padding: 0px 4px;
}}
QPushButton#BtnGhostChip:hover {{
    background-color: {ghost_hover_bg};
    color: {ghost_hover_fg};
}}
QPushButton#BtnMemoPrimary {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12.5px;
    font-weight: 600;
    color: {primary_fg};
    background-color: {primary_bg};
    border: none;
    border-radius: 17px;
    padding: 0px 14px;
}}
QPushButton#BtnMemoPrimary:hover {{
    background-color: {primary_hover};
}}
"""


class _DotIndicator(QWidget):
    """Anti-aliased circular status dot (avoids QSS square border-radius artifacts)."""

    def __init__(self, diameter: int = 7, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(diameter, diameter)
        self._color = QColor("#2B9E8F")

    def set_color(self, hex_color: str) -> None:
        c = QColor(hex_color)
        if c.isValid():
            self._color = c
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(self._color))
        r = min(self.width(), self.height()) * 0.5
        p.drawEllipse(QPointF(self.width() * 0.5, self.height() * 0.5), r, r)


class _StealthBadge(QWidget):
    """Tiny frosted glass circle showing a crisp crossed-eye stealth glyph."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self._is_dark = False
        self.setToolTip("隐蔽可做 · 开会也能悄悄练")

    def set_dark(self, is_dark: bool) -> None:
        if self._is_dark != is_dark:
            self._is_dark = is_dark
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        bg = QColor(20, 24, 32, 174) if self._is_dark else QColor(255, 255, 255, 200)
        bd = QColor(255, 255, 255, 34) if self._is_dark else QColor(15, 23, 42, 16)
        fg = QColor("#F1F3F6") if self._is_dark else QColor("#2B3038")

        p.setBrush(QBrush(bg))
        p.setPen(QPen(bd, 1.0))
        p.drawEllipse(rect)

        eye_pen = QPen(
            fg,
            1.35,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
        p.setPen(eye_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        eye = QPainterPath()
        eye.moveTo(5.6, 11.0)
        eye.quadTo(11.0, 6.0, 16.4, 11.0)
        eye.quadTo(11.0, 16.0, 5.6, 11.0)
        p.drawPath(eye)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(fg))
        p.drawEllipse(QPointF(11.0, 11.0), 1.4, 1.4)
        p.setPen(QPen(bg, 2.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 15.0), QPointF(15.0, 7.0))
        p.setPen(QPen(fg, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(7.0, 15.0), QPointF(15.0, 7.0))


class ExerciseStageWidget(QWidget):
    """Full-bleed top hero stage hosting studio-lit 3D matte clay artwork & frosted overlays."""

    stage_clicked = pyqtSignal()
    swap_clicked = pyqtSignal()
    close_clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(246, 154)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setToolTip("点击开始跟练")

        self._renderer: BaseExerciseCardRenderer = get_exercise_card_renderer("")
        self._theme: str = "light"
        self._accent_hex: str = self._renderer.spec.accent_hex
        self._cycle_period: float = 6.2
        self._t: float = 0.0
        self._last_mono: float = time.monotonic()
        self._hovered: bool = False

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)  # ~30 FPS breathing zoom + hover shimmer
        self._anim_timer.timeout.connect(self._on_tick)

        # Clean overlay row hugging top corners (zero manual overlap drift)
        ov = QVBoxLayout(self)
        ov.setContentsMargins(10, 10, 10, 0)
        ov.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(5)

        # Frosted pill: `● 30m`
        self.sit_pill = QFrame(self)
        self.sit_pill.setObjectName("StageFrostedPill")
        self.sit_pill.setFixedHeight(22)
        spl = QHBoxLayout(self.sit_pill)
        spl.setContentsMargins(8, 0, 8, 0)
        spl.setSpacing(5)
        self.sit_dot = _DotIndicator(6, self.sit_pill)
        spl.addWidget(self.sit_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        self.sit_label = QLabel("30m", self.sit_pill)
        self.sit_label.setObjectName("StageFrostedText")
        spl.addWidget(self.sit_label, 0, Qt.AlignmentFlag.AlignVCenter)
        top_row.addWidget(self.sit_pill, 0, Qt.AlignmentFlag.AlignVCenter)

        # Frosted stealth crossed-eye icon circle (only when stealth=True)
        self.stealth_badge = _StealthBadge(self)
        self.stealth_badge.hide()
        top_row.addWidget(self.stealth_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        # Optional frosted queue indicator `1/2`
        self.queue_pill = QFrame(self)
        self.queue_pill.setObjectName("StageFrostedPill")
        self.queue_pill.setFixedHeight(22)
        qpl = QHBoxLayout(self.queue_pill)
        qpl.setContentsMargins(7, 0, 7, 0)
        qpl.setSpacing(0)
        self.queue_label = QLabel("", self.queue_pill)
        self.queue_label.setObjectName("StageFrostedText")
        qpl.addWidget(self.queue_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self.queue_pill.hide()
        top_row.addWidget(self.queue_pill, 0, Qt.AlignmentFlag.AlignVCenter)

        top_row.addStretch(1)

        # Borderless frosted glass circular shuffle button
        self.btn_swap = QPushButton(self)
        self.btn_swap.setObjectName("StageFloatBtn")
        self.btn_swap.setIconSize(QSize(12, 12))
        self.btn_swap.setFixedSize(24, 24)
        self.btn_swap.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_swap.setToolTip("换一个动作")
        self.btn_swap.clicked.connect(self.swap_clicked.emit)
        top_row.addWidget(self.btn_swap, 0, Qt.AlignmentFlag.AlignVCenter)

        # Borderless frosted glass circular close button
        self.btn_close = QPushButton(self)
        self.btn_close.setObjectName("StageFloatBtn")
        self.btn_close.setIconSize(QSize(11, 11))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_close.setToolTip("关闭")
        self.btn_close.clicked.connect(self.close_clicked.emit)
        top_row.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignVCenter)

        ov.addLayout(top_row)
        ov.addStretch(1)

        self._refresh_icons()

    @property
    def renderer(self) -> BaseExerciseCardRenderer:
        return self._renderer

    def set_sit_meta(self, sit_minutes: int, queue_count: int = 1, snooze_minutes: int = 5) -> None:
        self.sit_label.setText(f"{int(sit_minutes)}m")
        self.sit_pill.setToolTip(f"久坐已满 {sit_minutes} 分钟，起来活动一下吧")
        self.btn_close.setToolTip(f"{snooze_minutes} 分钟后再提醒")
        if queue_count > 1:
            self.queue_label.setText(f"1/{queue_count}")
            self.queue_pill.show()
        else:
            self.queue_pill.hide()

    def set_exercise(self, exercise_id: str, cycle_period: float = 6.2) -> None:
        self._renderer = get_exercise_card_renderer(exercise_id)
        self._accent_hex = self._renderer.spec.accent_hex
        self._cycle_period = max(0.5, float(cycle_period))
        self._t = 0.0
        self._last_mono = time.monotonic()
        self.sit_dot.set_color(self._accent_hex)
        self.stealth_badge.setVisible(bool(self._renderer.spec.stealth))
        self._refresh_icons()
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self._refresh_icons()
        self.update()

    def _refresh_icons(self) -> None:
        is_dark = self._theme == "dark"
        icon_col = "#F1F3F6" if is_dark else "#2B3038"
        self.btn_swap.setIcon(make_icon("reset", icon_col, 12, 2.1))
        self.btn_close.setIcon(make_icon("close", icon_col, 11, 2.1))
        self.stealth_badge.set_dark(is_dark)

    def start_animation(self) -> None:
        self._last_mono = time.monotonic()
        if self.isVisible() and not self._anim_timer.isActive():
            self._anim_timer.start()

    def stop_animation(self) -> None:
        if self._anim_timer.isActive():
            self._anim_timer.stop()

    def _on_tick(self) -> None:
        if not self.isVisible():
            self.stop_animation()
            return
        now = time.monotonic()
        dt = max(0.004, min(0.08, now - self._last_mono))
        self._last_mono = now
        self._t += dt
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.start_animation()

    def hideEvent(self, event) -> None:
        self.stop_animation()
        super().hideEvent(event)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            child = self.childAt(pos)
            # Ignore clicks on interactive overlay buttons
            if child not in (self.btn_swap, self.btn_close):
                self.stage_clicked.emit()
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        is_dark = self._theme == "dark"
        state = ExerciseCardState(
            t=self._t,
            progress=(self._t % self._cycle_period) / self._cycle_period,
            is_dark=is_dark,
            is_hovered=self._hovered,
            dpr=float(self.devicePixelRatioF()),
        )
        self._renderer.render_clipped(
            p,
            rect,
            state,
            radius=STAGE_RADIUS,
            top_only=True,
            bottom_fade_color=_bubble_surface_hex(self._theme),
            bottom_fade_px=34.0,
        )


class SpeechBubbleWidget(QWidget):
    """Gallery-grade full-bleed clay notification card anchored near the pet."""

    start_break_clicked = pyqtSignal()
    stand_done_clicked = pyqtSignal()
    stand_snooze_clicked = pyqtSignal()
    start_exercise_clicked = pyqtSignal(str)
    open_exercises_clicked = pyqtSignal()
    swap_stand_rec_clicked = pyqtSignal()
    memo_ack_clicked = pyqtSignal(str)
    memo_snooze_clicked = pyqtSignal(str)
    casual_dismissed = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._mode: Literal["casual", "stand", "memo"] = "casual"
        self._current_event_id: str = ""
        self._rec_exercise_id: str = ""
        self._theme: str = "light"
        self._accent: str = "#2B9E8F"
        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self._on_auto_hide)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(150)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 20)

        self.card = QFrame(self)
        self.card.setObjectName("NotifCard")
        self.card.setFixedWidth(248)

        self._shadow = QGraphicsDropShadowEffect(self.card)
        self._shadow.setBlurRadius(32)
        self._shadow.setOffset(0, 10)
        self._shadow.setColor(QColor(15, 23, 42, 42))
        self.card.setGraphicsEffect(self._shadow)

        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(1, 1, 1, 12)
        lay.setSpacing(0)
        self._card_layout = lay

        # Non-hero header bar (used in memo / fallback stand-without-rec)
        self.hdr_wrap = QWidget(self.card)
        hdr = QHBoxLayout(self.hdr_wrap)
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(6)

        self.badge_wrap = QFrame(self.hdr_wrap)
        self.badge_wrap.setObjectName("NotifBadge")
        bwl = QHBoxLayout(self.badge_wrap)
        bwl.setContentsMargins(8, 2, 9, 2)
        bwl.setSpacing(5)

        self.dot = _DotIndicator(7, self.badge_wrap)
        bwl.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)

        self.tag_label = QLabel("")
        self.tag_label.setObjectName("NotifTag")
        bwl.addWidget(self.tag_label)
        hdr.addWidget(self.badge_wrap)

        self.queue_label = QLabel("")
        self.queue_label.setObjectName("QueueTag")
        self.queue_label.hide()
        hdr.addWidget(self.queue_label)
        hdr.addStretch(1)

        self.close_btn = QPushButton()
        self.close_btn.setObjectName("NotifCloseBtn")
        self.close_btn.setIconSize(QSize(11, 11))
        self.close_btn.setFixedSize(22, 22)
        self.close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.close_btn.clicked.connect(self._on_close_btn)
        hdr.addWidget(self.close_btn)
        lay.addWidget(self.hdr_wrap)

        # Title & body (used only in memo / casual / fallback stand without rec)
        self.title_label = QLabel("")
        self.title_label.setObjectName("NotifTitle")
        self.title_label.setWordWrap(True)
        self.title_label.hide()
        lay.addWidget(self.title_label)

        self.body_wrap = QWidget(self.card)
        body_row = QHBoxLayout(self.body_wrap)
        body_row.setContentsMargins(0, 0, 0, 0)
        body_row.setSpacing(6)

        self.body_label = QLabel("")
        self.body_label.setObjectName("NotifBody")
        self.body_label.setWordWrap(True)
        body_row.addWidget(self.body_label, 1)

        self.casual_close_btn = QPushButton()
        self.casual_close_btn.setObjectName("NotifCloseBtn")
        self.casual_close_btn.setIconSize(QSize(11, 11))
        self.casual_close_btn.setFixedSize(22, 22)
        self.casual_close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.casual_close_btn.clicked.connect(self._on_close_btn)
        self.casual_close_btn.hide()
        body_row.addWidget(self.casual_close_btn, 0, Qt.AlignmentFlag.AlignTop)
        lay.addWidget(self.body_wrap)

        # Action containers
        self.actions_wrap = QWidget(self.card)
        al = QVBoxLayout(self.actions_wrap)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(0)
        lay.addWidget(self.actions_wrap)

        # Stand alert: edge-to-edge clay hero stage + seamless minimal body
        self.stand_box = QWidget(self.actions_wrap)
        sb = QVBoxLayout(self.stand_box)
        sb.setContentsMargins(0, 0, 0, 0)
        sb.setSpacing(0)

        self.stand_rec_box = QWidget(self.stand_box)
        srl = QVBoxLayout(self.stand_rec_box)
        srl.setContentsMargins(0, 0, 0, 0)
        srl.setSpacing(0)

        self.stage_widget = ExerciseStageWidget(self.stand_rec_box)
        self.stage_widget.swap_clicked.connect(self.swap_stand_rec_clicked.emit)
        self.stage_widget.close_clicked.connect(self._on_close_btn)
        self.stage_widget.stage_clicked.connect(
            lambda: self.start_exercise_clicked.emit(self._rec_exercise_id)
        )
        # Preserve button aliases for existing callers & tests
        self.btn_swap_rec = self.stage_widget.btn_swap
        self.stage_close_btn = self.stage_widget.btn_close
        srl.addWidget(self.stage_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        sb.addWidget(self.stand_rec_box)

        # Seamless calm bottom panel
        self.stand_body_wrap = QWidget(self.stand_box)
        sbl = QVBoxLayout(self.stand_body_wrap)
        sbl.setContentsMargins(14, 2, 14, 0)
        sbl.setSpacing(9)
        self._stand_body_layout = sbl

        # Calm airy title row: `收下巴` + quiet unboxed `42s`
        self.rec_title_row_wrap = QWidget(self.stand_body_wrap)
        title_row = QHBoxLayout(self.rec_title_row_wrap)
        title_row.setContentsMargins(2, 0, 2, 0)
        title_row.setSpacing(6)

        self.rec_title_lbl = QLabel("收下巴")
        self.rec_title_lbl.setObjectName("RecTitle")
        title_row.addWidget(self.rec_title_lbl, 1)

        self.rec_dur_lbl = QLabel("42s")
        self.rec_dur_lbl.setObjectName("RecDurText")
        title_row.addWidget(self.rec_dur_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        sbl.addWidget(self.rec_title_row_wrap)

        # Hidden legacy attribute for backwards compatibility
        self.rec_benefit_lbl = QLabel("")
        self.rec_benefit_lbl.setObjectName("RecMeta")
        self.rec_benefit_lbl.hide()

        # Refined luxury primary pill + whisper-soft circular `✦`
        btn_col = QVBoxLayout()
        btn_col.setContentsMargins(0, 0, 0, 0)
        btn_col.setSpacing(6)

        row_ex = QHBoxLayout()
        row_ex.setContentsMargins(0, 0, 0, 0)
        row_ex.setSpacing(8)

        self.btn_follow_ex = QPushButton(" 跟练")
        self.btn_follow_ex.setObjectName("BtnFollow")
        self.btn_follow_ex.setFixedHeight(36)
        self.btn_follow_ex.setIconSize(QSize(14, 14))
        self.btn_follow_ex.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_follow_ex.setToolTip("立即开始跟练")
        self.btn_follow_ex.clicked.connect(
            lambda: self.start_exercise_clicked.emit(self._rec_exercise_id)
        )

        self.btn_pick_ex = QPushButton()
        self.btn_pick_ex.setObjectName("BtnMoreIcon")
        self.btn_pick_ex.setFixedSize(36, 36)
        self.btn_pick_ex.setIconSize(QSize(14, 14))
        self.btn_pick_ex.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_pick_ex.setToolTip("更多动作")
        self.btn_pick_ex.clicked.connect(self.open_exercises_clicked.emit)
        self.btn_more_ex = self.btn_pick_ex

        row_ex.addWidget(self.btn_follow_ex, 1)
        row_ex.addWidget(self.btn_pick_ex, 0)
        btn_col.addLayout(row_ex)

        # Ultra-airy borderless ghost utility trio: `☕ 3m · ✓ 已动 · ⏱ 5m`
        row_util = QHBoxLayout()
        row_util.setContentsMargins(0, 0, 0, 0)
        row_util.setSpacing(2)

        self.btn_start_break = QPushButton(" 3m")
        self.btn_start_break.setObjectName("BtnGhostChip")
        self.btn_start_break.setFixedHeight(28)
        self.btn_start_break.setIconSize(QSize(12, 12))
        self.btn_start_break.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_start_break.setToolTip("休息 3 分钟")
        self.btn_start_break.clicked.connect(self.start_break_clicked.emit)

        self.btn_stand_done = QPushButton(" 已动")
        self.btn_stand_done.setObjectName("BtnGhostChip")
        self.btn_stand_done.setFixedHeight(28)
        self.btn_stand_done.setIconSize(QSize(12, 12))
        self.btn_stand_done.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_stand_done.setToolTip("已起身活动")
        self.btn_stand_done.clicked.connect(self.stand_done_clicked.emit)

        self.btn_stand_snooze = QPushButton(" 5m")
        self.btn_stand_snooze.setObjectName("BtnGhostChip")
        self.btn_stand_snooze.setFixedHeight(28)
        self.btn_stand_snooze.setIconSize(QSize(12, 12))
        self.btn_stand_snooze.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_stand_snooze.setToolTip("5 分钟后再提醒")
        self.btn_stand_snooze.clicked.connect(self.stand_snooze_clicked.emit)

        row_util.addWidget(self.btn_start_break, 1)
        row_util.addWidget(self.btn_stand_done, 1)
        row_util.addWidget(self.btn_stand_snooze, 1)
        btn_col.addLayout(row_util)
        sbl.addLayout(btn_col)
        sb.addWidget(self.stand_body_wrap)
        al.addWidget(self.stand_box)

        # Refined calm memo alert buttons
        self.memo_box = QWidget(self.actions_wrap)
        mb = QHBoxLayout(self.memo_box)
        mb.setContentsMargins(0, 4, 0, 0)
        mb.setSpacing(8)

        self.btn_memo_ack = QPushButton(" 知道了")
        self.btn_memo_ack.setObjectName("BtnMemoPrimary")
        self.btn_memo_ack.setFixedHeight(34)
        self.btn_memo_ack.setIconSize(QSize(13, 13))
        self.btn_memo_ack.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_memo_ack.setToolTip("确认知晓该备忘")
        self.btn_memo_ack.clicked.connect(
            lambda: self.memo_ack_clicked.emit(self._current_event_id)
        )

        self.btn_memo_snooze = QPushButton(" 5m")
        self.btn_memo_snooze.setObjectName("BtnGhostChip")
        self.btn_memo_snooze.setFixedHeight(34)
        self.btn_memo_snooze.setIconSize(QSize(12, 12))
        self.btn_memo_snooze.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_memo_snooze.setToolTip("5 分钟后再提醒")
        self.btn_memo_snooze.clicked.connect(
            lambda: self.memo_snooze_clicked.emit(self._current_event_id)
        )
        mb.addWidget(self.btn_memo_ack, 2)
        mb.addWidget(self.btn_memo_snooze, 1)
        al.addWidget(self.memo_box)

        outer.addWidget(self.card)
        self._apply_theme("#2B9E8F")

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.stage_widget.set_theme(self._theme)
        self._apply_theme(self._accent)

    def _apply_theme(self, dot_hex: str) -> None:
        self._accent = dot_hex
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        self.dot.set_color(dot_hex)
        self.stage_widget.sit_dot.set_color(dot_hex)
        sr, sg, sb = t["shadow_rgb"]
        self._shadow.setColor(QColor(sr, sg, sb, 132 if is_dark else 42))
        self.card.setStyleSheet("")
        self.card.setStyleSheet(_build_bubble_qss(self._theme, dot_hex))
        for child in self.card.findChildren(QWidget):
            st = child.style()
            if st is not None:
                st.unpolish(child)
                st.polish(child)

        primary_fg = "#181B22" if is_dark else "#FFFFFF"
        pulse_fg = _subtle_pulse_tint(dot_hex, is_dark)
        more_fg = "#CBD3E1" if is_dark else "#4E5668"
        ghost_fg = "#98A1B0" if is_dark else "#666E7C"
        close_icon = make_icon("close", t["icon_muted"], 11, 2.1)

        self.close_btn.setIcon(close_icon)
        self.casual_close_btn.setIcon(close_icon)
        self.stage_widget.set_theme(self._theme)
        self.btn_follow_ex.setIcon(make_icon("activity", pulse_fg, 14, 2.3))
        self.btn_pick_ex.setIcon(make_icon("sparkles", more_fg, 14, 1.9))
        self.btn_start_break.setIcon(make_icon("coffee", ghost_fg, 12, 1.9))
        self.btn_stand_done.setIcon(make_icon("check", ghost_fg, 12, 2.3))
        self.btn_stand_snooze.setIcon(make_icon("clock", ghost_fg, 12, 1.9))
        self.btn_memo_ack.setIcon(make_icon("check", primary_fg, 13, 2.2))
        self.btn_memo_snooze.setIcon(make_icon("clock", ghost_fg, 12, 1.9))
        self.card.update()

    def _show_animated(self) -> None:
        was_visible = self.isVisible()
        if not was_visible:
            self.setWindowOpacity(0.0)
        self.show()
        self._apply_theme(self._accent)
        self._card_layout.activate()
        if (outer_lay := self.layout()) is not None:
            outer_lay.activate()
        self.card.adjustSize()
        self.adjustSize()
        if self._mode == "stand" and self.stand_rec_box.isVisible():
            self.stage_widget.start_animation()
        else:
            self.stage_widget.stop_animation()
        if not was_visible:
            self._fade_anim.stop()
            self._fade_anim.setStartValue(0.0)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()
        else:
            self.setWindowOpacity(1.0)

    def set_always_on_top(self, on_top: bool) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def hideEvent(self, event) -> None:
        self.stage_widget.stop_animation()
        super().hideEvent(event)

    def show_casual(self, text: str, duration_ms: int = 3600) -> None:
        self._mode = "casual"
        self._current_event_id = ""
        self.stage_widget.stop_animation()
        self._apply_theme("#2B9E8F")
        self.card.setFixedWidth(248)
        self._card_layout.setContentsMargins(15, 11, 10, 11)
        self._card_layout.setSpacing(6)
        self.hdr_wrap.hide()
        self.tag_label.setText("")
        self.queue_label.hide()
        self.title_label.hide()
        self.casual_close_btn.show()
        self.body_wrap.show()
        self.body_label.show()
        self.body_label.setText(text)
        self.actions_wrap.hide()
        self.adjustSize()
        self._auto_hide_timer.start(duration_ms)
        self._show_animated()

    def update_recommended_exercise(self, ex: SeatedExercise) -> None:
        self.set_stand_recommendation(ex)

    def set_stand_recommendation(self, ex: SeatedExercise) -> None:
        self._rec_exercise_id = ex.id
        self.stage_widget.set_exercise(ex.id, cycle_period=max(5.0, ex.cycle_duration))
        spec = self.stage_widget.renderer.spec
        stealth = STEALTH_LABELS.get(ex.stealth_level, "")
        self.rec_title_lbl.setText(spec.title_short or ex.name)
        tip = f"{ex.name} · {format_duration_cn(ex.duration_sec)}"
        if stealth:
            tip += f" · {stealth}"
        if ex.benefit:
            tip += f"\n{ex.benefit}"
        self.rec_title_lbl.setToolTip(tip)
        self.rec_dur_lbl.setText(f"{int(ex.duration_sec)}s")
        self.rec_dur_lbl.setToolTip(f"建议时长 {format_duration_cn(ex.duration_sec)}")
        self.rec_benefit_lbl.setText(ex.benefit)
        self.stage_widget.setToolTip(f"点击跟练「{ex.name}」")
        self.btn_follow_ex.setText(" 跟练")
        self.btn_follow_ex.setToolTip(f"立即开始跟练「{ex.name}」")
        if self._mode == "stand":
            self._apply_theme(spec.accent_hex)
            if self.isVisible():
                self.card.adjustSize()
                self.adjustSize()

    def show_stand_alert(
        self,
        sit_minutes: int,
        break_minutes: int,
        snooze_minutes: int,
        queue_count: int = 1,
        recommended_exercise: SeatedExercise | None = None,
    ) -> None:
        self._mode = "stand"
        self._current_event_id = ""
        self._auto_hide_timer.stop()
        self.card.setFixedWidth(248)
        self.casual_close_btn.hide()
        self.tag_label.setText(f"{int(sit_minutes)}m")
        self.badge_wrap.setToolTip(f"久坐已满 {sit_minutes} 分钟，起来活动一下吧")
        self.close_btn.setToolTip(f"{snooze_minutes} 分钟后再提醒")
        self.stage_widget.set_sit_meta(sit_minutes, queue_count, snooze_minutes)
        if queue_count > 1:
            self.queue_label.setText(f"1/{queue_count}")
            self.queue_label.show()
        else:
            self.queue_label.hide()

        if recommended_exercise is not None:
            # Full-bleed edge-to-edge clay hero card (zero outer padding around artwork!)
            self._card_layout.setContentsMargins(1, 1, 1, 11)
            self._card_layout.setSpacing(0)
            self._stand_body_layout.setContentsMargins(14, 2, 14, 0)
            self._stand_body_layout.setSpacing(9)
            self.hdr_wrap.hide()
            self.title_label.hide()
            self.body_wrap.hide()
            self.set_stand_recommendation(recommended_exercise)
            self.rec_title_row_wrap.show()
            self.stand_rec_box.show()
            accent = self.stage_widget.renderer.spec.accent_hex
        else:
            # Minimal fallback stand alert without hero image
            self._card_layout.setContentsMargins(14, 12, 14, 12)
            self._card_layout.setSpacing(7)
            self._stand_body_layout.setContentsMargins(0, 2, 0, 0)
            self._stand_body_layout.setSpacing(7)
            self.stand_rec_box.hide()
            self.rec_title_row_wrap.hide()
            self.stage_widget.stop_animation()
            self.hdr_wrap.show()
            self.title_label.setText("该活动一下啦")
            self.title_label.show()
            self.body_wrap.show()
            self.body_label.show()
            self.body_label.setText(f"已专注 {sit_minutes} 分钟")
            accent = "#C76D84"

        self.btn_start_break.setText(f" {int(break_minutes)}m")
        self.btn_start_break.setToolTip(f"休息 {break_minutes} 分钟")
        self.btn_stand_done.setText(" 已动")
        self.btn_stand_done.setToolTip("已起身活动")
        self.btn_stand_snooze.setText(f" {int(snooze_minutes)}m")
        self.btn_stand_snooze.setToolTip(f"{snooze_minutes} 分钟后再提醒")
        self.stand_box.show()
        self.memo_box.hide()
        self.actions_wrap.show()
        self._apply_theme(accent)
        self.adjustSize()
        self._show_animated()

    def show_memo_alert(
        self,
        alert: AlertItem,
        snooze_minutes: int,
        queue_count: int = 1,
    ) -> None:
        self._mode = "memo"
        self._current_event_id = alert.event_id
        self._auto_hide_timer.stop()
        self.stage_widget.stop_animation()
        accent = CATEGORY_COLORS.get(alert.category, "#2B9E8F")
        self.card.setFixedWidth(248)
        self._card_layout.setContentsMargins(14, 12, 14, 13)
        self._card_layout.setSpacing(8)
        self.hdr_wrap.show()
        self.casual_close_btn.hide()
        tag = alert.category or "备忘"
        self.tag_label.setText(tag)
        self.badge_wrap.setToolTip(f"备忘提醒 · {tag}")
        self.close_btn.setToolTip("确认并关闭")
        if queue_count > 1:
            self.queue_label.setText(f"1/{queue_count}")
            self.queue_label.show()
        else:
            self.queue_label.hide()
        self.title_label.setText(alert.title)
        self.title_label.show()
        msg = (alert.message or "").strip()
        if msg:
            self.body_label.setText(msg)
            self.body_wrap.show()
            self.body_label.show()
        else:
            self.body_wrap.hide()
        self.btn_memo_snooze.setText(f" {int(snooze_minutes)}m")
        self.btn_memo_snooze.setToolTip(f"{snooze_minutes} 分钟后再提醒")
        self.stand_box.hide()
        self.memo_box.show()
        self.actions_wrap.show()
        self._apply_theme(accent)
        self.adjustSize()
        self._show_animated()

    def anchor_to_pet(self, pet_geom: QRect) -> None:
        screen = QApplication.screenAt(pet_geom.center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        bw, bh = self.width(), self.height()

        x = pet_geom.center().x() - bw // 2
        y = pet_geom.top() - bh + 10
        if y < avail.top() + 8:
            y = max(avail.top() + 8, pet_geom.top() + 6)
            if pet_geom.left() - bw - 2 >= avail.left():
                x = pet_geom.left() - bw - 2
            else:
                x = pet_geom.right() + 2

        x = max(avail.left() + 8, min(x, avail.right() - bw - 8))
        y = max(avail.top() + 8, min(y, avail.bottom() - bh - 8))
        self.move(x, y)

    def _on_auto_hide(self) -> None:
        if self._mode == "casual":
            self.hide()
            self.casual_dismissed.emit()

    def _on_close_btn(self) -> None:
        self._auto_hide_timer.stop()
        if self._mode == "stand":
            self.stand_snooze_clicked.emit()
        elif self._mode == "memo":
            self.memo_ack_clicked.emit(self._current_event_id)
        else:
            self.hide()
            self.casual_dismissed.emit()


class PetDockWidget(QWidget):
    """Bespoke per-pet floating navigation dock anchored strictly outside the pet."""

    action_triggered = pyqtSignal(str)
    hover_changed = pyqtSignal(bool)

    def __init__(
        self,
        scheduler: SeatScheduler,
        theme: str = "light",
        pet_style: str = "juhuali_yise",
        custom_avatar_path: str = "",
        custom_palette: Sequence[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._scheduler = scheduler
        self._theme = normalize_theme(theme)
        self._pet_style = (pet_style or "juhuali_yise").strip()
        self._custom_avatar_path = str(custom_avatar_path or "")
        self._custom_palette: tuple[str, ...] = tuple(str(c) for c in (custom_palette or ()))
        self._renderer: BasePetDockRenderer = get_pet_dock_renderer(
            self._pet_style,
            custom_avatar_path=self._custom_avatar_path,
            custom_palette=self._custom_palette,
        )
        self._show_actions = False
        self._hovered = False
        self._hover_btn_idx = -1
        self._pressed_btn_idx = -1
        self._hover_progress: list[float] = [0.0, 0.0, 0.0, 0.0, 0.0]
        self._active_alert_kind: str = ""
        self._target_opacity: float = 1.0
        self._fading_out: bool = False
        self._anim_time: float = 0.0
        self._last_anim_mono: float = time.monotonic()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self._apply_renderer_metrics()

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(130)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim.finished.connect(self._on_fade_finished)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)  # Lightweight ~30 FPS ambient sway & hover easing
        self._anim_timer.timeout.connect(self._on_anim_tick)

    @property
    def is_hovered(self) -> bool:
        return self._hovered

    @property
    def pet_style(self) -> str:
        return self._pet_style

    @property
    def renderer(self) -> BasePetDockRenderer:
        return self._renderer

    def _apply_renderer_metrics(self) -> None:
        m = self._renderer.metrics()
        self.setFixedSize(int(m.canvas_width), int(m.canvas_height))

    def visible_pill_rect_global(self) -> QRect:
        """Return the active dock body (`core_rect`) in global screen coordinates."""
        core = self._renderer.metrics().core_rect
        return QRect(
            int(round(self.x() + core.left())),
            int(round(self.y() + core.top())),
            int(round(core.width())),
            int(round(core.height())),
        )

    def current_button_rects(self) -> list[QRectF]:
        """Return the active renderer's 5 button rects in widget coordinates."""
        return self._renderer.button_rects(self._build_state())

    def set_pet_style(
        self,
        pet_style: str,
        custom_avatar_path: str = "",
        custom_palette: Sequence[str] = (),
    ) -> None:
        """Switch to the bespoke dock renderer for `pet_style` and resize/refresh."""
        norm_style = (pet_style or "juhuali_yise").strip()
        avatar_path = str(custom_avatar_path or "")
        pal_tuple = tuple(str(c) for c in (custom_palette or ()))
        style_changed = norm_style != self._pet_style
        custom_changed = (
            avatar_path != self._custom_avatar_path
            or pal_tuple != self._custom_palette
        )

        self._pet_style = norm_style
        self._custom_avatar_path = avatar_path
        self._custom_palette = pal_tuple

        if style_changed:
            self._renderer = get_pet_dock_renderer(
                norm_style,
                custom_avatar_path=avatar_path,
                custom_palette=pal_tuple,
            )
            self._hover_btn_idx = -1
            self._pressed_btn_idx = -1
            self._hover_progress = [0.0, 0.0, 0.0, 0.0, 0.0]
            self.unsetCursor()
            self.setToolTip("")
            self._apply_renderer_metrics()
        elif norm_style == "custom" or custom_changed:
            self._renderer.update_custom_accent(avatar_path, pal_tuple)
            m = self._renderer.metrics()
            if self.width() != int(m.canvas_width) or self.height() != int(m.canvas_height):
                self._apply_renderer_metrics()
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_always_on_top(self, on_top: bool) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if was_visible:
            self.show()

    def set_active_alert_kind(self, kind: str) -> None:
        if self._active_alert_kind != kind:
            self._active_alert_kind = kind
            self.update()

    def set_show_actions(self, show_actions: bool) -> None:
        if self._show_actions != show_actions:
            self._show_actions = show_actions
            if not show_actions:
                self._hover_btn_idx = -1
                self._pressed_btn_idx = -1
                self._hover_progress = [0.0, 0.0, 0.0, 0.0, 0.0]
                self.unsetCursor()
                self.setToolTip("")
            self.update()

    def _start_anim_timer(self) -> None:
        self._last_anim_mono = time.monotonic()
        if not self._anim_timer.isActive():
            self._anim_timer.start()

    def _stop_anim_timer(self) -> None:
        if self._anim_timer.isActive():
            self._anim_timer.stop()

    def _on_anim_tick(self) -> None:
        if not self.isVisible():
            self._stop_anim_timer()
            return
        now = time.monotonic()
        dt = max(0.005, min(0.08, now - self._last_anim_mono))
        self._last_anim_mono = now
        self._anim_time += dt

        alpha = 1.0 - math.exp(-dt * 18.0)
        for i in range(5):
            target = 1.0 if (self._show_actions and i == self._hover_btn_idx) else 0.0
            cur = self._hover_progress[i]
            nxt = cur + (target - cur) * alpha
            if abs(target - nxt) < 0.005:
                nxt = target
            self._hover_progress[i] = nxt
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._start_anim_timer()

    def hideEvent(self, event) -> None:
        self._stop_anim_timer()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self._stop_anim_timer()
        super().closeEvent(event)

    def _on_fade_finished(self) -> None:
        if self._fading_out:
            self._fading_out = False
            self._stop_anim_timer()
            self.hide()

    def fade_in(self, target_opacity: float = 1.0) -> None:
        self._target_opacity = max(0.5, min(1.0, float(target_opacity)))
        self._fading_out = False
        self._fade_anim.stop()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
        self._start_anim_timer()
        self.raise_()
        cur_op = float(self.windowOpacity())
        if abs(cur_op - self._target_opacity) < 0.02:
            self.setWindowOpacity(self._target_opacity)
            return
        self._fade_anim.setStartValue(cur_op)
        self._fade_anim.setEndValue(self._target_opacity)
        self._fade_anim.start()

    def fade_out(self) -> None:
        if not self.isVisible():
            self._fading_out = False
            self._stop_anim_timer()
            return
        self._fading_out = True
        self._fade_anim.stop()
        self._fade_anim.setStartValue(float(self.windowOpacity()))
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.start()

    def show_instant(self, target_opacity: float = 1.0) -> None:
        self._target_opacity = max(0.5, min(1.0, float(target_opacity)))
        self._fading_out = False
        self._fade_anim.stop()
        self.setWindowOpacity(self._target_opacity)
        if not self.isVisible():
            self.show()
        self._start_anim_timer()
        self.raise_()

    def hide_instant(self) -> None:
        self._fading_out = False
        self._fade_anim.stop()
        self._stop_anim_timer()
        self._hovered = False
        self._hover_btn_idx = -1
        self._pressed_btn_idx = -1
        self._hover_progress = [0.0, 0.0, 0.0, 0.0, 0.0]
        self.unsetCursor()
        self.setToolTip("")
        self.hide()

    def anchor_to_pet(self, pet_geom: QRect) -> None:
        """Anchor `core_rect` strictly outside `pet_geom` with screen-edge fallbacks."""
        screen = QApplication.screenAt(pet_geom.center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        m = self._renderer.metrics()
        core = m.core_rect
        gap = max(2, int(self._renderer.anchor_gap()))

        # Primary: centered cleanly below pet's feet
        ideal_x = int(round(pet_geom.center().x() - core.center().x()))
        x = max(avail.left(), min(ideal_x, avail.right() - self.width()))
        core_top_below = pet_geom.bottom() + gap
        y_below = int(round(core_top_below - core.top()))
        if core_top_below + core.height() + 2 <= avail.bottom():
            if y_below + self.height() <= avail.bottom() + 2:
                self.move(x, max(avail.top(), y_below))
                return
            clamped_y = min(y_below, avail.bottom() - self.height())
            if clamped_y + core.top() >= pet_geom.bottom() + 1:
                self.move(x, max(avail.top(), clamped_y))
                return

        # Bottom-edge fallback: park neatly to the left or right of pet's feet
        y_side = max(
            avail.top(),
            min(
                int(round(pet_geom.bottom() - core.bottom() + 1)),
                avail.bottom() - self.height(),
            ),
        )
        left_x = int(round(pet_geom.left() - 6 - core.right()))
        if left_x >= avail.left():
            self.move(left_x, y_side)
            return

        right_x = int(round(pet_geom.right() + 6 - core.left()))
        if right_x + self.width() <= avail.right() + 2:
            self.move(right_x, y_side)
            return
        clamped_right_x = min(right_x, avail.right() - self.width())
        if clamped_right_x + core.left() >= pet_geom.right() + 1:
            self.move(clamped_right_x, y_side)
            return

        # Final fallback: park above pet's head if trapped in a narrow corner
        y_above = int(round(pet_geom.top() - gap - core.bottom()))
        if y_above >= avail.top():
            self.move(x, y_above)
            return

        self.move(max(avail.left(), min(right_x, avail.right() - self.width())), y_side)

    def _compute_accent_hex(self, phase: str, is_dark: bool) -> str:
        if phase == "stand_alert" or self._active_alert_kind == "stand":
            return "#FB7185" if is_dark else "#F43F5E"
        if self._active_alert_kind == "memo":
            return "#2DD4BF" if is_dark else "#0D9488"
        if phase == "exercising":
            if self._scheduler.exercise_paused:
                return "#94A3B8"
            cur_ex = self._scheduler.current_exercise()
            if cur_ex is not None:
                return EXERCISE_CATEGORY_COLORS.get(cur_ex.category, "#10B981")
            return "#10B981"
        if phase == "breaking":
            return "#34D399" if is_dark else "#10B981"
        if phase == "away_resting":
            return "#38BDF8" if is_dark else "#0EA5E9"
        if phase == "paused":
            return "#94A3B8"
        return "#2DD4BF" if is_dark else "#10B981"

    def _build_state(self) -> DockState:
        phase = self._scheduler.phase
        is_dark = self._theme == "dark"
        ex_paused = bool(self._scheduler.exercise_paused)
        is_paused = phase == "paused" or (phase == "exercising" and ex_paused)
        is_resting = phase in ("breaking", "away_resting")
        prog = 1.0 if phase == "stand_alert" else max(0.0, min(1.0, float(self._scheduler.progress)))
        return DockState(
            pet_style=self._pet_style,
            theme=self._theme,
            phase=phase,
            is_paused=is_paused,
            is_resting=is_resting,
            exercise_paused=ex_paused,
            show_actions=self._show_actions,
            active_alert_kind=self._active_alert_kind,
            remaining_text=self._scheduler.formatted_remaining(),
            clock_text=datetime.now().strftime("%H:%M"),
            progress=prog,
            accent_hex=self._compute_accent_hex(phase, is_dark),
            hover_index=self._hover_btn_idx,
            pressed_index=self._pressed_btn_idx,
            hover_progress=tuple(self._hover_progress),  # type: ignore[arg-type]
            is_dock_hovered=self._hovered,
            anim_time=self._anim_time,
            custom_avatar_path=self._custom_avatar_path,
            custom_palette=self._custom_palette,
            dpr=float(self.devicePixelRatioF()),
        )

    def _hit_btn(self, pos: QPointF, state: DockState | None = None) -> int:
        if not self._show_actions:
            return -1
        return self._renderer.hit_test(pos, state)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.hover_changed.emit(True)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._hover_btn_idx = -1
        self._pressed_btn_idx = -1
        self.unsetCursor()
        self.setToolTip("")
        self.hover_changed.emit(False)
        self.update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        state = self._build_state()
        hit = self._hit_btn(event.position(), state)
        if hit != self._hover_btn_idx:
            self._hover_btn_idx = hit
            if hit >= 0:
                self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                self.setToolTip(self._renderer.tooltip_for_index(hit, state))
            else:
                self.unsetCursor()
                self.setToolTip("")
            self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            state = self._build_state()
            hit = self._hit_btn(event.position(), state)
            if hit >= 0:
                self._pressed_btn_idx = hit
                action_id = self._renderer.action_at(event.position(), state)
                self.update()
                if action_id:
                    self.action_triggered.emit(action_id)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._pressed_btn_idx >= 0:
            self._pressed_btn_idx = -1
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        state = self._build_state()
        self._renderer.paint(painter, state)


class PetDesktopWidget(QWidget):
    """Frameless transparent desktop pet with companion non-overlapping frosted dock."""

    open_panel_requested = pyqtSignal(int)
    open_custom_studio_requested = pyqtSignal()
    open_coach_requested = pyqtSignal()
    exercise_cheer_requested = pyqtSignal(str)
    pet_settings_changed = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self.renderer = ChibiRenderer()
        self.renderer.set_style(
            state.settings.pet_style,
            state.settings.custom_skin_path,
            custom_config=custom_config_from_settings(state.settings),
        )

        self._apply_window_flags(initial=True)
        self.setWindowTitle("PetClock")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        # Animation & Living Creature AI state (60 FPS)
        self._start_time = time.monotonic()
        self._last_frame_time = self._start_time
        self._anim_t: float = 0.0
        self._last_anim_t_mono: float = self._start_time
        self._blink_value = 0.0
        self._next_blink_at = self._start_time + random.uniform(2.0, 4.4)
        self._blink_start: float | None = None
        self._pat_bounce = 0.0
        self._happy_until = 0.0
        self._cry_until = 0.0
        self._dizzy_until = 0.0
        self._bliss_until = 0.0

        # Touch / petting / multi-poke detectors
        self._poke_times: deque[float] = deque(maxlen=6)
        self._stroke_accum: float = 0.0
        self._last_hover_pos: QPointF | None = None
        self._last_bliss_quote: float = 0.0
        self._last_bliss_sound: float = 0.0

        # Autonomous living creature state machine
        self._auto_mode: str = "idle"
        self._auto_start: float = self._start_time
        self._auto_dur: float = 4.6
        self._auto_until: float = self._start_time + 3.2  # Come alive gently!
        self._last_auto_choice: str = ""
        self._auto_hover_paused_at: float | None = None
        self._auto_walk_vel_x: float = 0.0
        self._last_facing_flip_at: float = 0.0

        # Cancellable delayed speech timer for playful actions
        self._speech_timer = QTimer(self)
        self._speech_timer.setSingleShot(True)
        self._speech_timer.timeout.connect(self._on_pending_speech)
        self._pending_speech: tuple[str, int] = ("", 2800)

        # Ballistic hop & 2D toss physics
        self._walk_target_x: float = 0.0
        self._pos_x_f: float = 0.0
        self._pos_y_f: float = 0.0
        self._hop_phase: float = 0.0
        self._hop_landed_flag: bool = False
        self._roll_dir: float = -1.0
        self._toss_vx: float = 0.0
        self._toss_vy: float = 0.0
        self._tossing: bool = False

        self._facing_right: bool = False
        self._curious_eyes: bool = True
        self._next_eye_toggle: float = self._start_time + 4.2
        self._burrow_depth: float = 0.0
        self._rest_started_at: float | None = None
        self._rest_nest_depth: float = 0.0
        self._rest_stretch_dur: float = 4.6
        self._gaze_x: float = 0.0
        self._gaze_y: float = 0.0
        self._drag_swing: float = 0.0
        self._last_drag_pt: QPoint = QPoint()
        self._drag_vx: float = 0.0
        self._drag_vy: float = 0.0

        # Hover state (pauses autonomous roam & drives external floating dock)
        self._hovered = False

        # Drag state
        self._dragging = False
        self._drag_moved = False
        self._drag_offset = QPoint()
        self._press_global = QPoint()

        # Alert queue
        self._alert_queue: deque[AlertItem] = deque()
        self._active_alert: AlertItem | None = None
        self._stand_rec_exercise: SeatedExercise | None = None

        # Companion notification card
        self._theme = normalize_theme(state.settings.ui_theme)
        self.bubble = SpeechBubbleWidget()
        self.bubble.set_theme(self._theme)
        self.bubble.set_always_on_top(state.settings.always_on_top)
        self.bubble.start_break_clicked.connect(self._on_bubble_start_break)
        self.bubble.stand_done_clicked.connect(self._on_bubble_stand_done)
        self.bubble.stand_snooze_clicked.connect(self._on_bubble_stand_snooze)
        self.bubble.start_exercise_clicked.connect(self._on_bubble_start_exercise)
        self.bubble.open_exercises_clicked.connect(
            lambda: self.open_panel_requested.emit(1)
        )
        self.bubble.swap_stand_rec_clicked.connect(self._on_bubble_swap_stand_rec)
        self.bubble.memo_ack_clicked.connect(self._on_bubble_memo_ack)
        self.bubble.memo_snooze_clicked.connect(self._on_bubble_memo_snooze)

        # Companion bespoke floating dock (anchored strictly outside pet silhouette)
        self.dock = PetDockWidget(
            self.scheduler,
            self._theme,
            pet_style=state.settings.pet_style,
            custom_avatar_path=state.settings.custom_skin_path,
            custom_palette=tuple(state.settings.custom_palette),
        )
        self.dock.set_always_on_top(state.settings.always_on_top)
        self.dock.action_triggered.connect(self._trigger_dock_action)
        self.dock.hover_changed.connect(self._on_dock_hover_changed)

        self._dock_show_timer = QTimer(self)
        self._dock_show_timer.setSingleShot(True)
        self._dock_show_timer.timeout.connect(self._on_dock_hover_dwell)

        self._dock_hide_timer = QTimer(self)
        self._dock_hide_timer.setSingleShot(True)
        self._dock_hide_timer.timeout.connect(self._on_dock_leave_grace)

        # Connect scheduler
        self.scheduler.ticked.connect(self._on_scheduler_tick)
        self.scheduler.stand_reminder_triggered.connect(self._on_stand_triggered)
        self.scheduler.stand_alert_dismissed.connect(self._on_stand_alert_dismissed)
        self.scheduler.rest_started.connect(self._on_rest_started)
        self.scheduler.break_finished.connect(self._on_break_finished)
        self.scheduler.break_ended_early.connect(self._on_break_ended_early)
        self.scheduler.away_rest_resumed.connect(self._on_away_rest_resumed)
        self.scheduler.exercise_started.connect(self._on_exercise_started)
        self.scheduler.exercise_step_changed.connect(self._on_exercise_step_changed)
        self.scheduler.exercise_phase_changed.connect(self._on_exercise_phase_changed)
        self.scheduler.exercise_finished.connect(self._on_exercise_finished)
        self.scheduler.exercise_cancelled.connect(self._on_exercise_cancelled)
        self.scheduler.memo_triggered.connect(self._on_memo_triggered)

        self.apply_settings()
        self._restore_or_place_position()

        self._anim_timer = QTimer(self)
        self._anim_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._anim_timer.setInterval(16)  # Precise 60 FPS spring-damper physics!
        self._anim_timer.timeout.connect(self._on_anim_frame)
        self._anim_timer.start()

    def _apply_window_flags(self, initial: bool = False) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.state.settings.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if not initial and was_visible:
            self.show()

    def apply_settings(self) -> None:
        s = self.state.settings
        scale = max(0.75, min(1.6, float(s.pet_scale)))
        sz = int(round(196 * scale))
        self.setFixedSize(QSize(sz, sz))
        self.setWindowOpacity(max(0.5, min(1.0, float(s.pet_opacity))))
        set_reminder_sound_style(s.reminder_sound_style)
        self._apply_window_flags(initial=False)
        self.bubble.set_always_on_top(s.always_on_top)
        self.dock.set_always_on_top(s.always_on_top)
        self.renderer.set_style(
            s.pet_style,
            s.custom_skin_path,
            custom_config=custom_config_from_settings(s),
        )
        self.dock.set_pet_style(
            s.pet_style,
            s.custom_skin_path,
            tuple(s.custom_palette),
        )
        if self._auto_mode != "idle" and not is_action_valid_for_style(
            s.pet_style, self._auto_mode
        ):
            self._auto_mode = "idle"
            self._burrow_depth = 0.0
        self._clamp_to_screen()
        if self.bubble.isVisible():
            self.bubble.anchor_to_pet(self.geometry())
        self._sync_dock_state(instant=True)
        self.update()

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.bubble.set_theme(self._theme)
        self.dock.set_theme(self._theme)
        self.update()

    def _sync_dock_position(self) -> None:
        if self.dock.isVisible():
            self.dock.anchor_to_pet(self.geometry())

    def _sync_dock_state(self, instant: bool = False) -> None:
        s = self.state.settings
        mode = s.dock_mode
        target_op = max(0.5, min(1.0, float(s.pet_opacity)))
        self.dock.set_active_alert_kind(
            self._active_alert.kind if self._active_alert is not None else ""
        )

        if not self.isVisible() or mode == "hidden":
            self._dock_show_timer.stop()
            self._dock_hide_timer.stop()
            self.dock.hide_instant()
            return

        if mode == "always":
            self._dock_show_timer.stop()
            self.dock.set_show_actions(self._hovered or self.dock.is_hovered)
            self.dock.anchor_to_pet(self.geometry())
            if instant or not self.dock.isVisible():
                self.dock.show_instant(target_op)
            else:
                self.dock.setWindowOpacity(target_op)
            self.dock.update()
            return

        # mode == "hover"
        if self._dragging or self._tossing:
            self._dock_show_timer.stop()
            self.dock.hide_instant()
            return
        if self.dock.isVisible():
            self.dock.set_show_actions(True)
            self.dock.anchor_to_pet(self.geometry())
            self.dock.setWindowOpacity(target_op)
            self.dock.update()

    def _on_dock_hover_dwell(self) -> None:
        s = self.state.settings
        if (
            self._hovered
            and self.isVisible()
            and s.dock_mode == "hover"
            and not self._dragging
            and not self._tossing
        ):
            self.dock.set_show_actions(True)
            self.dock.anchor_to_pet(self.geometry())
            self.dock.fade_in(max(0.5, min(1.0, float(s.pet_opacity))))

    def _on_dock_hover_changed(self, hovered: bool) -> None:
        if hovered:
            self._dock_hide_timer.stop()
        elif not self._hovered:
            self._dock_hide_timer.start(220)

    def _on_dock_leave_grace(self) -> None:
        if self._hovered or self.dock.is_hovered:
            return
        mode = self.state.settings.dock_mode
        if mode == "always":
            self.dock.set_show_actions(False)
        elif mode == "hover":
            self.dock.fade_out()

    def _restore_or_place_position(self) -> None:
        s = self.state.settings
        if s.pet_x >= 0 and s.pet_y >= 0:
            self.move(s.pet_x, s.pet_y)
            self._clamp_to_screen()
            self._sync_dock_position()
        else:
            self.reset_position_bottom_right()

    def reset_position_bottom_right(self) -> None:
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        x = avail.right() - self.width() - 28
        y = avail.bottom() - self.height() - 36
        self.move(x, y)
        self.state.settings.pet_x = x
        self.state.settings.pet_y = y
        self.state.save()
        if self.bubble.isVisible():
            self.bubble.anchor_to_pet(self.geometry())
        self._sync_dock_position()

    def _clamp_to_screen(self) -> None:
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = max(avail.left(), min(self.x(), avail.right() - self.width()))
        y = max(avail.top(), min(self.y(), avail.bottom() - self.height()))
        if x != self.x() or y != self.y():
            self.move(x, y)
            self._sync_dock_position()

    # ------------------------------------------------------------------
    # Pose & Animation
    # ------------------------------------------------------------------
    def current_pose(self) -> PetPose:
        now = time.monotonic()
        if self._dragging and self._drag_moved:
            return "grabbed"
        if self._tossing:
            return "grabbed"
        if self._active_alert is not None:
            return "remind_stand" if self._active_alert.kind == "stand" else "memo_alert"
        if self.scheduler.phase == "exercising":
            return "exercise"
        if self.scheduler.phase in ("breaking", "away_resting"):
            if (
                self._rest_started_at is not None
                and (now - self._rest_started_at) < self._rest_stretch_dur
            ):
                return "yawn_stretch"
            return "break_relax"
        if now < self._dizzy_until:
            return "dizzy_spin"
        if now < self._cry_until:
            return "cry_pout"
        if now < self._bliss_until:
            return "petting_bliss"
        if now < self._happy_until:
            return "happy"
        if self.scheduler.phase == "stand_alert":
            return "remind_stand"
        if self.scheduler.phase == "paused":
            return "sleepy"
        if self._auto_mode != "idle":
            return self._auto_mode  # type: ignore[return-value]
        # Eagerly anticipate when < 2 minutes left on sedentary timer!
        if self.scheduler.phase == "sitting" and 0 < self.scheduler.remaining_seconds <= 120:
            return "urgent_wait"
        return "idle"

    def _advance_anim_t(self, now: float) -> float:
        """Advance continuous tempo-synced animation clock without phase jumps on 0.7x toggle."""
        raw_dt = now - self._last_anim_t_mono
        if raw_dt > 0.0:
            self._last_anim_t_mono = now
            dt = min(0.05, raw_dt)
            live_ex = (
                self.scheduler.phase == "exercising"
                and not self.scheduler.is_exercise_prepping()
                and not self.scheduler.exercise_paused
            )
            scale = max(0.5, float(self.scheduler.exercise_tempo)) if live_ex else 1.0
            self._anim_t += dt * scale
        return self._anim_t

    def _on_anim_frame(self) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_frame_time))
        self._last_frame_time = now
        self._advance_anim_t(now)

        # 1. Natural eye blink cycle
        if self._blink_start is None:
            if now >= self._next_blink_at:
                self._blink_start = now
        else:
            elapsed = now - self._blink_start
            dur = 0.15
            if elapsed >= dur:
                self._blink_value = 0.0
                self._blink_start = None
                self._next_blink_at = now + random.uniform(2.0, 4.6)
            else:
                half = dur * 0.5
                self._blink_value = (
                    elapsed / half if elapsed < half else (dur - elapsed) / half
                )

        if now >= self._next_eye_toggle:
            self._curious_eyes = not self._curious_eyes
            self._next_eye_toggle = now + random.uniform(3.0, 6.2)

        # 2. Smooth cursor gaze tracking (disabled while resting/sleeping/exercising!)
        if self.scheduler.phase in ("breaking", "away_resting", "paused", "exercising"):
            target_gx, target_gy = 0.0, 0.0
        else:
            cursor = QCursor.pos()
            center = self.geometry().center()
            dx = cursor.x() - center.x()
            dy = cursor.y() - center.y()
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < 520.0:
                target_gx = max(-1.0, min(1.0, dx / 220.0))
                target_gy = max(-1.0, min(1.0, dy / 220.0))
            else:
                target_gx, target_gy = 0.0, 0.0
        self._gaze_x += (target_gx - self._gaze_x) * min(1.0, dt * 7.5)
        self._gaze_y += (target_gy - self._gaze_y) * min(1.0, dt * 7.5)

        # 2.5. Smooth co-rest nest & leaf blanket snuggle animation
        if self.scheduler.phase in ("breaking", "away_resting"):
            if self._rest_started_at is None:
                self._rest_started_at = now
            if (now - self._rest_started_at) >= self._rest_stretch_dur:
                self._rest_nest_depth = min(1.0, self._rest_nest_depth + dt * 1.35)
            else:
                self._rest_nest_depth = max(0.0, self._rest_nest_depth - dt * 2.5)
        else:
            self._rest_started_at = None
            self._rest_nest_depth = max(0.0, self._rest_nest_depth - dt * 3.0)

        # Decay gentle head-rub accumulator
        self._stroke_accum = max(0.0, self._stroke_accum - dt * 110.0)

        # 3. Decay drag pendulum swing & pat bounce
        if not (self._dragging and self._drag_moved):
            self._drag_swing *= max(0.0, 1.0 - dt * 7.5)
        if self._pat_bounce > 0.0:
            self._pat_bounce = max(0.0, self._pat_bounce - dt * 2.2)

        # 4. 2D Toss & Screen-Edge Bounce Physics (if user flicked her!)
        if self._tossing:
            self._step_toss_physics(dt)
        else:
            # 5. Autonomous Living Pet AI
            self._step_autonomous_ai(now, dt)

        self.update()

    def _step_toss_physics(self, dt: float) -> None:
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        min_x, max_x = float(avail.left()), float(avail.right() - self.width())
        min_y, max_y = float(avail.top()), float(avail.bottom() - self.height())

        # Gentle air drag + soft gravity
        self._toss_vx *= max(0.0, 1.0 - dt * 2.6)
        self._toss_vy = self._toss_vy * max(0.0, 1.0 - dt * 2.2) + 420.0 * dt

        self._pos_x_f += self._toss_vx * dt
        self._pos_y_f += self._toss_vy * dt
        self._drag_swing = max(-24.0, min(24.0, -self._toss_vx * 0.035))

        bounced = False
        if self._pos_x_f < min_x:
            self._pos_x_f = min_x
            self._toss_vx = abs(self._toss_vx) * 0.58
            bounced = True
        elif self._pos_x_f > max_x:
            self._pos_x_f = max_x
            self._toss_vx = -abs(self._toss_vx) * 0.58
            bounced = True
        if self._pos_y_f < min_y:
            self._pos_y_f = min_y
            self._toss_vy = abs(self._toss_vy) * 0.52
            bounced = True
        elif self._pos_y_f > max_y:
            self._pos_y_f = max_y
            self._toss_vy = -abs(self._toss_vy) * 0.42
            self._toss_vx *= 0.72
            bounced = True

        if bounced:
            self.renderer.trigger_landing_squash(1.1)
            self.renderer.emit_burst("star", 130.0, 110.0, count=4)

        self.move(int(round(self._pos_x_f)), int(round(self._pos_y_f)))
        if self.bubble.isVisible():
            self.bubble.anchor_to_pet(self.geometry())
        self._sync_dock_position()

        # Settle cleanly once gentle velocity slows down!
        if abs(self._toss_vx) < 28.0 and abs(self._toss_vy) < 42.0 and (self._pos_y_f >= max_y - 3.0 or abs(self._toss_vy) < 18.0):
            self._tossing = False
            self.renderer.trigger_landing_squash(1.0)
            self._happy_until = time.monotonic() + 2.0
            self._auto_mode = "idle"
            self._auto_hover_paused_at = None
            self._auto_walk_vel_x = 0.0
            self._auto_until = time.monotonic() + self._idle_cooldown()
            self.state.settings.pet_x = self.x()
            self.state.settings.pet_y = self.y()
            self.state.save()

    def _idle_cooldown(self) -> float:
        return random.uniform(4.5, 9.0)

    def _set_facing_right(self, facing_right: bool, now: float, *, force: bool = False) -> None:
        if facing_right == self._facing_right:
            return
        if force or (now - self._last_facing_flip_at) >= 0.18:
            self._facing_right = facing_right
            self._last_facing_flip_at = now

    def _cancel_pending_speech(self) -> None:
        if self._speech_timer.isActive():
            self._speech_timer.stop()
        self._pending_speech = ("", 2800)

    def _schedule_speech(self, text: str, delay_ms: int, duration_ms: int = 2800) -> None:
        self._cancel_pending_speech()
        if not text:
            return
        if delay_ms > 0:
            self._pending_speech = (text, duration_ms)
            self._speech_timer.start(delay_ms)
        else:
            self.say_casual(text, duration_ms=duration_ms)

    def _on_pending_speech(self) -> None:
        text, duration_ms = self._pending_speech
        self._pending_speech = ("", 2800)
        if text:
            self.say_casual(text, duration_ms=duration_ms)

    def _resolve_action_timing(self, style: str, action: str) -> tuple[float, int, str]:
        act_def = get_action_def(style, action)
        if act_def is not None:
            return (
                float(act_def.duration),
                max(0, int(act_def.speech_delay_ms)),
                act_def.speech,
            )
        fb_dur, fb_delay = _DEFAULT_ACTION_SPECS.get(action, (4.0, 0))
        return (fb_dur, fb_delay, "")

    def _move_horizontal_clamped(self, dx: float, pad: float = 14.0) -> tuple[float, float, float]:
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        min_x = float(avail.left() + pad)
        max_x = float(avail.right() - self.width() - pad)
        if max_x < min_x:
            min_x = max_x = float(avail.left())
        self._pos_x_f = max(min_x, min(max_x, self._pos_x_f + dx))
        self.move(int(round(self._pos_x_f)), self.y())
        if self.bubble.isVisible():
            self.bubble.anchor_to_pet(self.geometry())
        self._sync_dock_position()
        return (self._pos_x_f, min_x, max_x)

    def _step_autonomous_ai(self, now: float, dt: float) -> None:
        hard_blocked = (
            not self.isVisible()
            or self._dragging
            or self._active_alert is not None
            or self.scheduler.phase != "sitting"
            or now < self._cry_until
            or now < self._dizzy_until
            or now < self._bliss_until
            or now < self._happy_until
        )
        if hard_blocked:
            self._auto_hover_paused_at = None
            self._auto_walk_vel_x = 0.0
            if self.scheduler.phase in ("breaking", "away_resting", "exercising"):
                self._auto_mode = "idle"
                self._burrow_depth = 0.0
                return
            if self._auto_mode in (
                "walk",
                "roll_tumble",
                "mink_war_dance",
                "panda_leaf_roll",
            ):
                self._auto_mode = "idle"
            if self._auto_mode == "burrow_peek":
                self._burrow_depth = max(0.0, self._burrow_depth - dt * 2.2)
                if self._burrow_depth <= 0.01:
                    self._burrow_depth = 0.0
                    self._auto_mode = "idle"
            return

        moving_timed = self._auto_mode in (
            "roll_tumble",
            "mink_war_dance",
            "panda_leaf_roll",
        )
        if self._hovered:
            if self._auto_mode == "walk":
                # Smoothly decelerate horizontal glide & let an airborne hop settle cleanly
                self._auto_walk_vel_x *= max(0.0, 1.0 - dt * 10.0)
                if abs(self._auto_walk_vel_x) > 0.5 and self.state.settings.free_roam:
                    self._move_horizontal_clamped(self._auto_walk_vel_x * dt, pad=18.0)
                if self._hop_phase > 0.01:
                    self._hop_phase += dt / 0.84
                    if self._hop_phase >= 1.0:
                        self._hop_phase = 0.0
                        self._hop_landed_flag = False
                        self.renderer.trigger_landing_squash(0.55)
                return
            if moving_timed:
                if self._auto_hover_paused_at is None:
                    self._auto_hover_paused_at = now
                return
            if self._auto_mode == "burrow_peek":
                self._burrow_depth = max(0.0, self._burrow_depth - dt * 1.4)
                if self._burrow_depth <= 0.01:
                    self._burrow_depth = 0.0
                    self._auto_mode = "idle"
                    self._auto_until = now + self._idle_cooldown()
                return
            # Stationary micro-stories keep running smoothly and finish cleanly on hover
            if self._auto_mode != "idle" and now >= self._auto_until:
                if self._auto_mode == "bee_visit":
                    self.renderer.emit_burst("star", 130.0, 82.0, count=3)
                self._auto_mode = "idle"
                self._auto_until = now + self._idle_cooldown()
            return

        if self._auto_hover_paused_at is not None:
            paused_dt = max(0.0, now - self._auto_hover_paused_at)
            self._auto_hover_paused_at = None
            if moving_timed:
                self._auto_start += paused_dt
                self._auto_until += paused_dt

        # 1. Continuous 3D Trot (shiba/capybara/mink/red_panda) OR Ballistic Hopping Stroll (lop_bunny/juhuali)
        if self._auto_mode == "walk":
            if not self.state.settings.free_roam:
                self._auto_walk_vel_x = 0.0
                self._auto_mode = "idle"
                return
            style = self.state.settings.pet_style
            trot_speeds = {
                "shiba": 88.0,
                "capybara": 56.0,
                "mink": 96.0,
                "red_panda": 74.0,
            }
            if style in trot_speeds:
                # Smooth continuous walk velocity synced with stride phase (zero stop-and-go hop stalls!)
                stride_dur = 0.72 if style != "capybara" else 0.90
                self._hop_phase = (self._hop_phase + dt / stride_dur) % 1.0
                self._hop_landed_flag = False
                delta = self._walk_target_x - self._pos_x_f
                dist_rem = abs(delta)
                if dist_rem < 10.0:
                    self._auto_walk_vel_x = 0.0
                    self._hop_phase = 0.0
                    self._auto_mode = "idle"
                    self._auto_until = now + self._idle_cooldown()
                    return
                decel = 0.25 + 0.75 * _smootherstep(min(1.0, dist_rem / 64.0))
                # Subtle organic 2-beat gait surge instead of stopping between steps
                surge = 0.84 + 0.16 * (0.5 - 0.5 * math.cos(self._hop_phase * 4.0 * math.pi))
                target_vx = (1.0 if delta > 0 else -1.0) * trot_speeds[style] * decel * surge
                if dist_rem > 6.0:
                    self._set_facing_right(delta > 0, now)
                self._auto_walk_vel_x += (target_vx - self._auto_walk_vel_x) * min(1.0, dt * 10.0)
                if abs(self._auto_walk_vel_x) > 0.5:
                    step = self._auto_walk_vel_x * dt
                    if (delta >= 0.0 and step > delta) or (delta < 0.0 and step < delta):
                        step = delta
                        self._auto_walk_vel_x = 0.0
                    self._move_horizontal_clamped(step, pad=18.0)
                return

            hop_dur = 0.84
            self._hop_phase += dt / hop_dur
            if self._hop_phase >= 1.0:
                self._hop_phase -= 1.0
                self._hop_landed_flag = False
                # Re-check arrival right between hops so she finishes cleanly on a landing!
                if abs(self._walk_target_x - self._pos_x_f) < 14.0:
                    self._auto_walk_vel_x = 0.0
                    self._hop_phase = 0.0
                    self._auto_mode = "idle"
                    self._auto_until = now + self._idle_cooldown()
                    self.renderer.trigger_landing_squash(0.65)
                    return

            # Smooth sinusoidal velocity envelope while airborne (hop_phase 0.20..0.82)
            delta = self._walk_target_x - self._pos_x_f
            dist_rem = abs(delta)
            if 0.20 <= self._hop_phase <= 0.82 and dist_rem > 0.5:
                air_u = (self._hop_phase - 0.20) / 0.62
                hop_env = math.sin(air_u * math.pi)
                decel = 0.28 + 0.72 * _smootherstep(min(1.0, dist_rem / 72.0))
                target_vx = (1.0 if delta > 0 else -1.0) * 170.0 * hop_env * decel
                if dist_rem > 6.0:
                    self._set_facing_right(delta > 0, now)
            else:
                target_vx = 0.0

            self._auto_walk_vel_x += (target_vx - self._auto_walk_vel_x) * min(1.0, dt * 14.0)
            if abs(self._auto_walk_vel_x) > 0.5:
                step = self._auto_walk_vel_x * dt
                if (delta >= 0.0 and step > delta) or (delta < 0.0 and step < delta):
                    step = delta
                    self._auto_walk_vel_x = 0.0
                self._move_horizontal_clamped(step, pad=18.0)
            if self._hop_phase > 0.82 and not self._hop_landed_flag:
                self._hop_landed_flag = True
                self.renderer.trigger_landing_squash(0.55)
            return

        # 2. Joyful 360° Roll across desktop with eased velocity envelope!
        if self._auto_mode == "roll_tumble":
            p = (now - self._auto_start) / max(0.1, self._auto_dur)
            if p >= 1.0:
                self._auto_mode = "idle"
                self._auto_until = now + self._idle_cooldown()
                self.renderer.trigger_landing_squash(0.95)
                self.renderer.emit_burst("petal", 130.0, 96.0, count=6)
                return
            env = _window_envelope(p, 0.12, 0.86, 0.15)
            if env > 0.001 and self.state.settings.free_roam:
                self._move_horizontal_clamped(self._roll_dir * 110.0 * env * dt, pad=14.0)
            return

        # 3. Official Lore Burrow Peek with proportional smootherstep enter/exit!
        if self._auto_mode == "burrow_peek":
            p = (now - self._auto_start) / max(0.1, self._auto_dur)
            if p < 0.16:
                target_d = _smootherstep(p / 0.16)
            elif p < 0.86:
                target_d = 1.0
            elif p < 1.0:
                target_d = _smootherstep((1.0 - p) / 0.14)
            else:
                self._burrow_depth = 0.0
                self._auto_mode = "idle"
                self.renderer.trigger_pat_impulse()
                self._happy_until = now + 2.0
                self._auto_until = now + self._idle_cooldown()
                return
            self._burrow_depth += (target_d - self._burrow_depth) * min(1.0, dt * 6.0)
            return

        # 3.5. Bespoke horizontal signature actions (mink_war_dance & panda_leaf_roll)
        if self._auto_mode == "mink_war_dance":
            p = (now - self._auto_start) / max(0.1, self._auto_dur)
            if p >= 1.0:
                self._auto_mode = "idle"
                self._auto_until = now + self._idle_cooldown()
                self.renderer.trigger_landing_squash(0.70)
                return
            env = _window_envelope(p, 0.08, 0.90, 0.14)
            if env > 0.001 and self.state.settings.free_roam:
                u = max(0.0, min(1.0, (p - 0.08) / 0.82))
                signed_vx = self._roll_dir * 88.0 * env * math.sin(u * math.pi * 2.0)
                screen = (
                    QApplication.screenAt(self.geometry().center())
                    or QApplication.primaryScreen()
                )
                avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
                min_x = float(avail.left() + 14)
                max_x = float(avail.right() - self.width() - 14)
                if signed_vx < 0.0:
                    edge_dist = max(0.0, self._pos_x_f - min_x)
                    signed_vx *= _smootherstep(min(1.0, edge_dist / 42.0))
                elif signed_vx > 0.0:
                    edge_dist = max(0.0, max_x - self._pos_x_f)
                    signed_vx *= _smootherstep(min(1.0, edge_dist / 42.0))
                if abs(signed_vx) > 12.0:
                    self._set_facing_right(signed_vx > 0.0, now)
                self._move_horizontal_clamped(signed_vx * dt, pad=14.0)
            return

        if self._auto_mode == "panda_leaf_roll":
            p = (now - self._auto_start) / max(0.1, self._auto_dur)
            if p >= 1.0:
                self._auto_mode = "idle"
                self._auto_until = now + self._idle_cooldown()
                self.renderer.trigger_landing_squash(0.95)
                self.renderer.emit_burst("star", 130.0, 96.0, count=5)
                self.renderer.emit_burst("petal", 130.0, 96.0, count=5)
                return
            env = _window_envelope(p, 0.10, 0.86, 0.16)
            if env > 0.001 and self.state.settings.free_roam:
                self._move_horizontal_clamped(self._roll_dir * 95.0 * env * dt, pad=14.0)
            return

        # 4. Scripted timed micro-stories (shared & bespoke species actions)
        if self._auto_mode != "idle":
            if now >= self._auto_until:
                if self._auto_mode == "bee_visit":
                    self.renderer.emit_burst("star", 130.0, 82.0, count=3)
                self._auto_mode = "idle"
                self._auto_until = now + self._idle_cooldown()
            return

        # 5. Idle -> Pick a fresh, non-repeating organic living behavior!
        if now >= self._auto_until:
            self._pick_next_living_behavior(now)

    def _pick_next_living_behavior(self, now: float) -> None:
        hour = datetime.now().hour
        roam = self.state.settings.free_roam
        pool = get_auto_behavior_pool(self.state.settings.pet_style, hour, roam)
        if not pool:
            return

        # Never repeat the exact same action back-to-back!
        filtered = [(k, w) for k, w in pool if k != self._last_auto_choice]
        if not filtered:
            filtered = pool
        keys = [k for k, _ in filtered]
        weights = [w for _, w in filtered]
        choice = random.choices(keys, weights=weights, k=1)[0]
        self._last_auto_choice = choice
        self.trigger_playful_action(choice, silent=True)

    def _start_autonomous_walk(self, now: float | None = None) -> bool:
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        if screen is None:
            return False
        avail = screen.availableGeometry()
        min_x = avail.left() + 18
        max_x = avail.right() - self.width() - 18
        if max_x <= min_x:
            return False
        ts = time.monotonic() if now is None else now
        cur_x = float(self.x())
        self._pos_x_f = cur_x
        self._hop_phase = 0.0
        self._hop_landed_flag = False
        self._auto_walk_vel_x = 0.0

        # Occasionally playfully hop closer toward your mouse cursor if it's nearby!
        cur_mouse = QCursor.pos()
        if random.random() < 0.35 and 160 < abs(cur_mouse.x() - self.geometry().center().x()) < 560:
            dir_sign = 1.0 if cur_mouse.x() > self.geometry().center().x() else -1.0
            cand = max(min_x, min(max_x, cur_x + dir_sign * random.uniform(140.0, 260.0)))
            if abs(cand - cur_x) >= 90.0:
                self._walk_target_x = cand
                self._set_facing_right(cand > cur_x, ts, force=True)
                self._auto_mode = "walk"
                return True

        for _ in range(6):
            offset = random.choice([-1, 1]) * random.uniform(200.0, 380.0)
            cand = max(min_x, min(max_x, cur_x + offset))
            if abs(cand - cur_x) >= 100.0:
                self._walk_target_x = cand
                self._set_facing_right(cand > cur_x, ts, force=True)
                self._auto_mode = "walk"
                return True
        cand = min_x if cur_x > (min_x + max_x) * 0.5 else max_x
        self._walk_target_x = cand
        self._set_facing_right(cand > cur_x, ts, force=True)
        self._auto_mode = "walk"
        return True

    def trigger_playful_action(self, action: str, silent: bool = False) -> None:
        style = self.state.settings.pet_style
        is_custom = style == "custom"
        spec = get_pet_spec(style)

        if not silent and self.scheduler.phase == "exercising":
            self.exercise_cheer_requested.emit(
                "正在带大家做工位活血操呢，练完这组再一起玩呀~"
            )
            return
        if not silent and self.scheduler.phase in ("breaking", "away_resting"):
            rest_msg = (
                "正在休息打盹呢，等休息结束再陪你玩吧~"
                if is_custom
                else spec.rest_busy_message
            )
            self.say_casual(rest_msg, duration_ms=2600)
            return
        now = time.monotonic()
        self._cancel_pending_speech()
        self._auto_hover_paused_at = None
        self._auto_walk_vel_x = 0.0
        if not silent:
            self._hovered = False
            self._happy_until = 0.0
            self._bliss_until = 0.0
            self._cry_until = 0.0
            self._dizzy_until = 0.0
        self._auto_start = now
        self._pos_x_f = float(self.x())
        self._pos_y_f = float(self.y())

        dur, delay_ms, catalog_speech = self._resolve_action_timing(style, action)

        if action == "walk":
            if self._start_autonomous_walk(now):
                self._auto_dur = dur
        elif action == "roll_tumble":
            self._auto_mode = "roll_tumble"
            self._auto_dur = dur
            self._auto_until = now + dur
            screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
            avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
            if self.x() < avail.center().x():
                self._roll_dir = 1.0
                self._set_facing_right(True, now, force=True)
            else:
                self._roll_dir = -1.0
                self._set_facing_right(False, now, force=True)
            self.renderer.emit_burst("dust", 130.0, 240.0, count=4)
        elif action == "sneeze":
            self._auto_mode = "sneeze"
            self._auto_dur = dur
            self._auto_until = now + dur
            if not silent:
                sneeze_msg = (
                    catalog_speech or "阿——嚏！差点把星光震掉啦~"
                    if is_custom
                    else spec.sneeze_message
                )
                self._schedule_speech(sneeze_msg, delay_ms, duration_ms=2600)
        elif action == "yawn_stretch":
            self._auto_mode = "yawn_stretch"
            self._auto_dur = dur
            self._auto_until = now + dur
        elif action == "flower_shake":
            self._auto_mode = "flower_shake"
            self._auto_dur = dur
            self._auto_until = now + dur
        elif action == "sing_hum":
            self._auto_mode = "sing_hum"
            self._auto_dur = dur
            self._auto_until = now + dur
        elif action == "bee_visit":
            self._auto_mode = "bee_visit"
            self._auto_dur = dur
            self._auto_until = now + dur
            if not silent:
                bee_msg = (
                    catalog_speech or "呜哇！有只小黄蜂飞过来转圈啦，快飞走呀！"
                    if is_custom
                    else catalog_speech or "呜哇！小黄蜂又来找我授粉啦，快飞走呀！"
                )
                self._schedule_speech(bee_msg, delay_ms, duration_ms=3000)
        elif action == "burrow_peek":
            self._auto_mode = "burrow_peek"
            self._auto_dur = dur
            self._auto_until = now + dur
            self._burrow_depth = 0.0
        elif action == "joy_hop":
            self._auto_mode = "joy_hop"
            self._auto_dur = dur
            self._auto_until = now + dur
        elif action == "cry_pout":
            self._auto_mode = "idle"
            self._burrow_depth = 0.0
            self._cry_until = now + dur
            s = self.state.settings
            if s.sound_enabled:
                play_snooze_pout(s.sound_volume * 0.85, style=s.reminder_sound_style)
            if is_custom:
                cry_msg = f"呜呜呜…别欺负{s.pet_name}啦，快去喝口水活动一下吧！"
            else:
                pet_label = (
                    "菊花梨"
                    if style in ("juhuali_yise", "juhuali_normal")
                    and s.pet_name in DEFAULT_PET_NAMES
                    else (s.pet_name or spec.name)
                )
                cry_msg = spec.cry_template.format(name=pet_label)
            self.say_casual(
                cry_msg,
                duration_ms=4200,
                play_sound=False,
            )
        else:
            act_def = get_action_def(style, action)
            if act_def is not None:
                self._auto_mode = action
                self._auto_dur = dur
                self._auto_until = now + dur
                if act_def.moves_horizontally:
                    screen = (
                        QApplication.screenAt(self.geometry().center())
                        or QApplication.primaryScreen()
                    )
                    avail = (
                        screen.availableGeometry()
                        if screen
                        else QRect(0, 0, 1920, 1080)
                    )
                    if self.x() < avail.center().x():
                        self._roll_dir = 1.0
                        self._set_facing_right(True, now, force=True)
                    else:
                        self._roll_dir = -1.0
                        self._set_facing_right(False, now, force=True)
                    if action == "panda_leaf_roll":
                        self.renderer.emit_burst("dust", 130.0, 240.0, count=4)
                if not silent and catalog_speech:
                    self._schedule_speech(catalog_speech, delay_ms, duration_ms=3000)
        self.update()

    def _on_scheduler_tick(self) -> None:
        if self.dock.isVisible():
            self.dock.update()
        self.update()

    # ------------------------------------------------------------------
    # Painting (Pure Transparent Pet Sprite)
    # ------------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        pet_rect = QRectF(2.0, 2.0, self.width() - 4.0, self.height() - 4.0)

        now = time.monotonic()
        t = self._advance_anim_t(now)
        pose = self.current_pose()
        if (
            pose == "yawn_stretch"
            and self.scheduler.phase in ("breaking", "away_resting")
            and self._rest_started_at is not None
        ):
            act_prog = max(
                0.0,
                min(1.0, (now - self._rest_started_at) / max(0.05, self._rest_stretch_dur)),
            )
        elif self._auto_mode != "idle":
            eff_now = (
                self._auto_hover_paused_at
                if self._auto_hover_paused_at is not None
                else now
            )
            act_prog = max(
                0.0, min(1.0, (eff_now - self._auto_start) / max(0.05, self._auto_dur))
            )
        else:
            act_prog = 0.0
        is_trot_style = self.state.settings.pet_style in (
            "shiba",
            "capybara",
            "mink",
            "red_panda",
        )
        hop_arc = (
            math.sin(((self._hop_phase - 0.20) / 0.62) * math.pi)
            if (
                self._auto_mode == "walk"
                and not is_trot_style
                and 0.20 <= self._hop_phase <= 0.82
            )
            else 0.0
        )
        ex_anim_id = ""
        ex_step_phase = ""
        ex_step_prog = 0.0
        ex_paused = False
        if pose == "exercise":
            cur_ex = self.scheduler.current_exercise()
            if cur_ex is not None:
                if self.scheduler.is_exercise_prepping():
                    ex_anim_id = cur_ex.anim_id
                    ex_step_phase = cur_ex.cycle_steps[0].anim_phase
                    ex_step_prog = 0.0
                    ex_paused = True
                else:
                    cyc = compute_cycle_state(cur_ex, self.scheduler.exercise_item_elapsed())
                    ex_anim_id = cur_ex.anim_id
                    ex_step_phase = cyc.step.anim_phase
                    ex_step_prog = cyc.step_progress
                    ex_paused = self.scheduler.exercise_paused

        self.renderer.render(
            painter,
            pet_rect,
            pose=pose,
            t=t,
            blink=self._blink_value,
            pat_bounce=self._pat_bounce,
            progress=self.scheduler.progress,
            facing_right=False if pose == "exercise" else self._facing_right,
            gaze_x=self._gaze_x,
            gaze_y=self._gaze_y,
            drag_swing=self._drag_swing,
            burrow_depth=self._burrow_depth,
            curious_eyes=self._curious_eyes,
            action_progress=act_prog,
            hop_arc=hop_arc,
            hop_phase=self._hop_phase,
            rest_nest_depth=self._rest_nest_depth,
            exercise_anim_id=ex_anim_id,
            exercise_step_phase=ex_step_phase,
            exercise_step_progress=ex_step_prog,
            exercise_paused=ex_paused,
            exercise_frozen=False,
        )

    # ------------------------------------------------------------------
    # Alerts & Reminders
    # ------------------------------------------------------------------
    def _enqueue_alert(self, item: AlertItem) -> None:
        if item.kind == "stand":
            if self._active_alert and self._active_alert.kind == "stand":
                self._show_current_alert()
                return
            for q in self._alert_queue:
                if q.kind == "stand":
                    return
        self._alert_queue.append(item)
        if self._active_alert is None:
            self._advance_alert_queue()
        else:
            self._show_current_alert()

    def _advance_alert_queue(self) -> None:
        if self._alert_queue:
            self._active_alert = self._alert_queue.popleft()
            self._show_current_alert()
        else:
            self._active_alert = None
            self.bubble.hide()
            self.scheduler.resume_exercise_after_memo()
        self.dock.set_active_alert_kind(
            self._active_alert.kind if self._active_alert is not None else ""
        )
        self.update()

    def _show_current_alert(self) -> None:
        if self._active_alert is None:
            return
        total = 1 + len(self._alert_queue)
        s = self.state.settings
        if not self.isVisible():
            self.show()
        self.raise_()
        if self._active_alert.kind == "stand":
            if self._stand_rec_exercise is None:
                self._stand_rec_exercise = pick_recommended_exercise(
                    s.recent_exercises, s.favorite_exercises
                )
            self.bubble.show_stand_alert(
                sit_minutes=self._active_alert.sit_minutes,
                break_minutes=s.break_duration_minutes,
                snooze_minutes=s.snooze_minutes,
                queue_count=total,
                recommended_exercise=self._stand_rec_exercise,
            )
        else:
            self.bubble.show_memo_alert(
                alert=self._active_alert,
                snooze_minutes=s.snooze_minutes,
                queue_count=total,
            )
        self.bubble.anchor_to_pet(self.geometry())
        self.bubble.raise_()

    def _on_stand_triggered(self, sit_minutes: int) -> None:
        self._cancel_pending_speech()
        s = self.state.settings
        if s.sound_enabled:
            play_stand_alert(s.sound_volume, style=s.reminder_sound_style)
        self._stand_rec_exercise = pick_recommended_exercise(
            s.recent_exercises,
            s.favorite_exercises,
        )
        self._enqueue_alert(
            AlertItem(
                kind="stand",
                title="该活动一下啦",
                message="",
                sit_minutes=sit_minutes,
            )
        )

    def _on_memo_triggered(self, ev: MemoEvent) -> None:
        self._cancel_pending_speech()
        s = self.state.settings
        if s.sound_enabled:
            play_memo_alert(
                s.sound_volume,
                style=s.reminder_sound_style,
                category=ev.category,
            )
        self._enqueue_alert(
            AlertItem(
                kind="memo",
                title=ev.title,
                message=ev.note or f"{ev.schedule_summary()}",
                category=ev.category,
                event_id=ev.id,
            )
        )

    def _on_stand_alert_dismissed(self) -> None:
        """Clear any pending/active stand alerts when leaving stand_alert from any trigger."""
        self._alert_queue = deque(
            item for item in self._alert_queue if item.kind != "stand"
        )
        if self._active_alert is not None and self._active_alert.kind == "stand":
            self._advance_alert_queue()
        else:
            self.update()

    def _on_rest_started(self, reason: str) -> None:
        self._cancel_pending_speech()
        self._auto_hover_paused_at = None
        self._auto_walk_vel_x = 0.0
        already_resting = self._rest_started_at is not None
        self._auto_mode = "idle"
        self._burrow_depth = 0.0
        self._tossing = False
        self._happy_until = 0.0
        self._cry_until = 0.0
        self._dizzy_until = 0.0
        self._bliss_until = 0.0
        if not already_resting:
            self._rest_started_at = time.monotonic()
            self._rest_nest_depth = 0.0
            self._rest_stretch_dur = self._resolve_action_timing(
                self.state.settings.pet_style, "yawn_stretch"
            )[0]
        if self._active_alert is None and reason != "away_locked":
            s = self.state.settings
            if reason == "manual":
                if s.sound_enabled:
                    play_rest_start(s.sound_volume * 0.85, style=s.reminder_sound_style)
                rest_start_msg = (
                    f"一起伸个懒腰休息 {s.break_duration_minutes} 分钟吧，我也要钻进软泥巴盖小叶子打个盹啦~"
                    if s.pet_style in ("juhuali_yise", "juhuali_normal")
                    else f"一起伸个懒腰休息 {s.break_duration_minutes} 分钟吧，我也先舒舒服服打个盹啦~"
                )
                self.say_casual(
                    rest_start_msg,
                    duration_ms=3400,
                    play_sound=False,
                )
            elif reason == "away_idle" and not already_resting:
                if s.sound_enabled:
                    play_rest_start(s.sound_volume * 0.85, style=s.reminder_sound_style)
                away_msg = (
                    "发现你去休息啦，我也钻进小窝盖好叶子陪你一起打盹~"
                    if s.pet_style in ("juhuali_yise", "juhuali_normal")
                    else "发现你去休息啦，我也舒舒服服陪你一起打个盹~"
                )
                self.say_casual(
                    away_msg,
                    duration_ms=3200,
                    play_sound=False,
                )
        self.update()

    def _play_wake_celebration(self, message: str, play_sound: bool = True) -> None:
        self._rest_started_at = None
        s = self.state.settings
        if play_sound and s.sound_enabled:
            play_break_done(s.sound_volume, style=s.reminder_sound_style)
        self.renderer.trigger_pat_impulse()
        self.renderer.emit_burst("star", 130.0, 76.0, count=5)
        self._happy_until = time.monotonic() + 3.6
        self._pat_bounce = 1.0
        if self._active_alert is None:
            self.say_casual(message, duration_ms=4200, play_sound=not play_sound)
        self.update()

    def _on_break_finished(self, break_minutes: int) -> None:
        self._play_wake_celebration(
            f"伸个懒腰满血复活！已完成 {break_minutes} 分钟休息，今日累计起身 {self.state.stats.stand_count} 次~"
        )

    def _on_break_ended_early(self, elapsed_seconds: int, counted: bool) -> None:
        if counted:
            mins = max(1, elapsed_seconds // 60)
            self._play_wake_celebration(
                f"提前满血复活！刚刚一起休息了 {mins} 分钟，已开启新一轮计时~"
            )
        else:
            self._play_wake_celebration(
                "已提前结束休息，回到专注计时啦~",
                play_sound=False,
            )

    def _on_away_rest_resumed(self, elapsed_seconds: int, counted: bool) -> None:
        if counted:
            mins = max(1, elapsed_seconds // 60)
            self._play_wake_celebration(
                f"欢迎回来！刚刚陪你一起休息了 {mins} 分钟，已自动重置新一轮久坐计时~"
            )
        else:
            self._rest_started_at = None
            self._happy_until = time.monotonic() + 2.4
            if self._active_alert is None:
                self.say_casual(
                    "欢迎回来～已继续刚才的久坐计时！",
                    duration_ms=2800,
                )
            self.update()

    def _on_exercise_started(self, ex: SeatedExercise) -> None:
        self._cancel_pending_speech()
        self._auto_hover_paused_at = None
        self._auto_walk_vel_x = 0.0
        self._auto_mode = "idle"
        self._burrow_depth = 0.0
        self._tossing = False
        self._facing_right = False
        self._happy_until = 0.0
        self._cry_until = 0.0
        self._dizzy_until = 0.0
        self._bliss_until = 0.0
        if self._active_alert is None:
            self.bubble.hide()
        elif self._active_alert.kind == "memo":
            self.scheduler.pause_exercise_for_memo()
        self.show_pet()
        self.renderer.trigger_pat_impulse()
        if not self.scheduler.is_exercise_prepping():
            if self.state.settings.exercise_sound_enabled:
                play_exercise_step_tick(self.state.settings.sound_volume)
        self.update()

    def _on_exercise_step_changed(
        self, ex: SeatedExercise, item_idx: int, total_items: int
    ) -> None:
        self.renderer.emit_burst("star", 130.0, 74.0, count=5)
        self.renderer.emit_burst("petal", 130.0, 92.0, count=4)
        if not self.scheduler.is_exercise_prepping():
            if self.state.settings.exercise_sound_enabled:
                play_exercise_step_tick(self.state.settings.sound_volume)
        self.update()

    def _on_exercise_phase_changed(
        self, ex: SeatedExercise, step_idx: int, is_new_rep: bool
    ) -> None:
        if (
            self.scheduler.phase != "exercising"
            or self.scheduler.exercise_paused
            or self.scheduler.is_exercise_prepping()
        ):
            return
        if 0 <= step_idx < len(ex.cycle_steps):
            step_phase = ex.cycle_steps[step_idx].anim_phase
            self.renderer.trigger_exercise_beat_kick(
                ex.anim_id, step_phase, strong=is_new_rep
            )
            self.update()

    def _on_exercise_finished(
        self,
        last_ex: SeatedExercise,
        completed_count: int,
        total_secs: int,
        vitality_gained: int,
    ) -> None:
        if (
            self.state.settings.exercise_sound_enabled
            or self.state.settings.sound_enabled
        ):
            play_exercise_complete(self.state.settings.sound_volume)
        self.renderer.trigger_pat_impulse()
        self.renderer.emit_burst("petal", 130.0, 84.0, count=9)
        self.renderer.emit_burst("star", 130.0, 72.0, count=6)
        self.renderer.emit_burst("heart", 130.0, 74.0, count=3)
        self._happy_until = time.monotonic() + 4.0
        self._pat_bounce = 1.0
        if self._active_alert is None:
            summary = (
                f"{last_ex.pet_outro}\n"
                f"完成 {completed_count} 项 · 活力 +{vitality_gained}"
            )
            self.say_casual(summary, duration_ms=5000, play_sound=False)
        self.update()

    def _on_exercise_cancelled(self) -> None:
        self.update()

    def _on_bubble_start_exercise(self, ex_id: str) -> None:
        if ex_id:
            self.scheduler.start_exercise(ex_id)
        else:
            self.scheduler.start_random_exercise()

    def _on_bubble_swap_stand_rec(self) -> None:
        exclude = self._stand_rec_exercise.id if self._stand_rec_exercise else ""
        self._stand_rec_exercise = pick_recommended_exercise(
            self.state.settings.recent_exercises,
            self.state.settings.favorite_exercises,
            exclude_id=exclude,
        )
        self.bubble.set_stand_recommendation(self._stand_rec_exercise)
        self.bubble.anchor_to_pet(self.geometry())

    def _on_bubble_start_break(self) -> None:
        self.scheduler.start_break()

    def _on_bubble_stand_done(self) -> None:
        s = self.state.settings
        if s.sound_enabled:
            play_stand_done(s.sound_volume, style=s.reminder_sound_style)
        self.scheduler.complete_stand_up()
        self._happy_until = time.monotonic() + 3.0
        self._pat_bounce = 1.0
        if self._active_alert is None:
            self.say_casual(
                f"今日第 {self.state.stats.stand_count} 次起身打卡完成，已开启新一轮计时。",
                duration_ms=3200,
                play_sound=False,
            )

    def _on_bubble_stand_snooze(self) -> None:
        s = self.state.settings
        mins = s.snooze_minutes
        if s.sound_enabled:
            play_snooze_pout(s.sound_volume * 0.9, style=s.reminder_sound_style)
        self.scheduler.snooze_stand_reminder(mins)
        cry_dur = self._resolve_action_timing(s.pet_style, "cry_pout")[0]
        self._cry_until = time.monotonic() + cry_dur  # Iconic 委屈大哭!
        if self._active_alert is None:
            self.say_casual(
                f"呜呜…那 {mins} 分钟后一定要起来伸个懒腰哦！",
                duration_ms=4000,
                play_sound=False,
            )

    def _on_bubble_memo_ack(self, event_id: str) -> None:
        s = self.state.settings
        has_next = bool(self._alert_queue)
        if s.sound_enabled:
            if has_next:
                play_popup_chime(
                    s.sound_volume * 0.72,
                    style=s.reminder_sound_style,
                    force=True,
                )
            else:
                play_pat_chime(
                    s.sound_volume * 0.65,
                    style=s.reminder_sound_style,
                    pet_style=s.pet_style,
                    mood="pat",
                )
        self._happy_until = time.monotonic() + 2.4
        self._advance_alert_queue()

    def _on_bubble_memo_snooze(self, event_id: str) -> None:
        s = self.state.settings
        mins = s.snooze_minutes
        if s.sound_enabled:
            play_snooze_pout(s.sound_volume * 0.82, style=s.reminder_sound_style)
        if event_id:
            self.scheduler.snooze_event(event_id, mins)
        self._advance_alert_queue()
        if self._active_alert is None:
            self.say_casual(
                f"已推迟，{mins} 分钟后再次提醒。",
                duration_ms=2400,
                play_sound=False,
            )

    def say_casual(
        self,
        text: str,
        duration_ms: int = 3600,
        play_sound: bool = True,
    ) -> None:
        if self._active_alert is not None:
            return
        if self.scheduler.phase == "exercising":
            self.exercise_cheer_requested.emit(text)
            return
        s = self.state.settings
        if play_sound and s.sound_enabled:
            play_popup_chime(s.sound_volume * 0.58, style=s.reminder_sound_style)
        self.bubble.show_casual(text, duration_ms)
        self.bubble.anchor_to_pet(self.geometry())

    # ------------------------------------------------------------------
    # Mouse Interactions
    # ------------------------------------------------------------------
    def enterEvent(self, event) -> None:
        self._hovered = True
        self._dock_hide_timer.stop()
        s = self.state.settings
        if s.dock_mode == "always":
            self.dock.set_show_actions(True)
        elif s.dock_mode == "hover" and not self._dragging and not self._tossing:
            if self.dock.isVisible():
                self.dock.fade_in(max(0.5, min(1.0, float(s.pet_opacity))))
            else:
                self._dock_show_timer.start(160)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._last_hover_pos = None
        self._dock_show_timer.stop()
        if self.state.settings.dock_mode in ("always", "hover"):
            self._dock_hide_timer.start(220)
        self.unsetCursor()
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._cancel_pending_speech()
            self._auto_hover_paused_at = None
            self._auto_walk_vel_x = 0.0
            self._dock_show_timer.stop()
            self._tossing = False
            self._dragging = True
            self._drag_moved = False
            self._press_global = event.globalPosition().toPoint()
            self._last_drag_pt = self._press_global
            self._drag_vx = 0.0
            self._drag_vy = 0.0
            self._drag_offset = self._press_global - self.frameGeometry().topLeft()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._dock_show_timer.stop()
            self._show_context_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            cur = event.globalPosition().toPoint()
            if (cur - self._press_global).manhattanLength() > 4:
                self._drag_moved = True
                if self.state.settings.dock_mode == "hover":
                    self._dock_show_timer.stop()
                    self.dock.hide_instant()
            vx = float(cur.x() - self._last_drag_pt.x())
            vy = float(cur.y() - self._last_drag_pt.y())
            self._last_drag_pt = cur
            self._drag_vx = self._drag_vx * 0.55 + (vx * 55.0) * 0.45
            self._drag_vy = self._drag_vy * 0.55 + (vy * 55.0) * 0.45
            self._drag_swing = self._drag_swing * 0.72 + max(-26.0, min(26.0, -vx * 1.6)) * 0.28
            if abs(vx) > 6.0:
                self._set_facing_right(vx > 0, time.monotonic())
            self.move(cur - self._drag_offset)
            if self.bubble.isVisible():
                self.bubble.anchor_to_pet(self.geometry())
            self._sync_dock_position()
            event.accept()
            return

        # Detect gentle head-rubbing / petting strokes!
        pos = event.position()
        if pos.y() < self.height() * 0.62:
            if self._last_hover_pos is not None:
                step_d = abs(pos.x() - self._last_hover_pos.x()) + abs(pos.y() - self._last_hover_pos.y()) * 0.4
                if 2.0 < step_d < 45.0:
                    self._stroke_accum += step_d
                    if self._stroke_accum > 155.0:
                        now = time.monotonic()
                        s = self.state.settings
                        self._stroke_accum = 95.0
                        u_pt, v_pt = self._widget_pos_to_uv(pos)
                        if self.scheduler.phase in ("breaking", "away_resting"):
                            self.renderer.s_stamen_deg.kick(random.choice([-1, 1]) * 55.0)
                            self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=0.32)
                            if s.sound_enabled and now - self._last_bliss_sound > 3.2:
                                self._last_bliss_sound = now
                                play_pet_pat_sound(
                                    s.pet_style,
                                    volume=s.sound_volume * 0.36,
                                    mood="bliss",
                                    style=s.reminder_sound_style,
                                )
                            if now - self._last_bliss_quote > 2.2:
                                self._last_bliss_quote = now
                                self.renderer.emit_burst("heart", 130.0, 92.0, count=1)
                        else:
                            self._bliss_until = now + 2.4
                            self.renderer.s_stamen_deg.kick(random.choice([-1, 1]) * 90.0)
                            self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=0.45)
                            if s.sound_enabled and now - self._last_bliss_sound > 2.4:
                                self._last_bliss_sound = now
                                play_pet_pat_sound(
                                    s.pet_style,
                                    volume=s.sound_volume * 0.56,
                                    mood="bliss",
                                    style=s.reminder_sound_style,
                                )
                            if now - self._last_bliss_quote > 7.5 and self._active_alert is None:
                                self._last_bliss_quote = now
                                bliss_lines = (
                                    [
                                        "唔嗯～摸摸头好舒服呀！",
                                        "嘿嘿，再多蹭两下我就满血复活啦~",
                                        "蹭蹭你～今天也要保持好心情哦！",
                                    ]
                                    if s.pet_style == "custom"
                                    else list(get_pet_spec(s.pet_style).bliss_messages)
                                )
                                self.say_casual(
                                    random.choice(bliss_lines),
                                    duration_ms=2600,
                                    play_sound=False,
                                )
            self._last_hover_pos = pos
        else:
            self._last_hover_pos = None

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.unsetCursor()
            if self._drag_moved:
                self._pos_x_f = float(self.x())
                self._pos_y_f = float(self.y())
                speed = (self._drag_vx ** 2 + self._drag_vy ** 2) ** 0.5
                if (
                    speed > 440.0
                    and self.state.settings.free_roam
                    and self.scheduler.phase not in ("breaking", "away_resting", "exercising")
                ):
                    # User flicked/tossed her -> smooth playful 2D glide & soft edge bounce!
                    self._toss_vx = max(-900.0, min(900.0, self._drag_vx * 0.72))
                    self._toss_vy = max(-750.0, min(750.0, self._drag_vy * 0.72))
                    self._tossing = True
                    if self.state.settings.dock_mode == "hover":
                        self.dock.hide_instant()
                else:
                    self._clamp_to_screen()
                    self._pos_x_f = float(self.x())
                    self._pos_y_f = float(self.y())
                    self.renderer.trigger_landing_squash(1.0)
                    self._auto_mode = "idle"
                    self._auto_hover_paused_at = None
                    self._auto_walk_vel_x = 0.0
                    self._auto_until = time.monotonic() + self._idle_cooldown()
                    self.state.settings.pet_x = self.x()
                    self.state.settings.pet_y = self.y()
                    self.state.save()
                    if self.bubble.isVisible():
                        self.bubble.anchor_to_pet(self.geometry())
                    self._sync_dock_position()
            else:
                self._on_pet_patted(event.position())
            event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self.scheduler.phase == "exercising":
                self.open_coach_requested.emit()
            else:
                self.open_panel_requested.emit(0)
            event.accept()

    def _trigger_dock_action(self, action_id: str) -> None:
        if action_id == "summon_coach":
            self.open_coach_requested.emit()
        elif action_id == "toggle_pause":
            self.scheduler.toggle_pause()
        elif action_id == "exercise":
            self.open_panel_requested.emit(1)
        elif action_id == "next_exercise":
            self.scheduler.next_or_swap_exercise()
        elif action_id == "finish_exercise":
            self.scheduler.finish_exercise_early()
        elif action_id == "stop_exercise":
            self.scheduler.stop_exercise()
        elif action_id == "finish_break":
            self.scheduler.finish_break_early()
        elif action_id == "wake_from_away":
            self.scheduler.notify_user_returned(force=True)
        elif action_id == "reset":
            self.scheduler.reset_sit_timer()
        elif action_id == "memo":
            self.open_panel_requested.emit(2)
        elif action_id == "settings":
            self.open_panel_requested.emit(3)
        self.update()

    def _widget_pos_to_uv(self, pos: QPointF) -> tuple[float, float]:
        """Convert widget-local QPointF into normalized canvas UV (u: left->right, v: bottom->top)."""
        w = max(1.0, float(self.width()) - 4.0)
        h = max(1.0, float(self.height()) - 4.0)
        u = (pos.x() - 2.0) / w
        v = 1.0 - (pos.y() - 2.0) / h
        return (max(0.05, min(0.95, u)), max(0.05, min(0.95, v)))

    def _on_pet_patted(self, click_pos: QPointF | None = None) -> None:
        s = self.state.settings
        is_custom = s.pet_style == "custom"
        if click_pos is not None:
            u_pt, v_pt = self._widget_pos_to_uv(click_pos)
        else:
            u_pt, v_pt = 0.5, 0.55

        if self.scheduler.phase == "exercising":
            self.renderer.s_crown_deg.kick(random.choice([-1, 1]) * 75.0)
            self.renderer.s_stamen_deg.kick(random.choice([-1, 1]) * 140.0)
            self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=0.75)
            self.renderer.emit_burst("heart", 130.0, 84.0, count=2)
            self.renderer.emit_burst("star", 130.0, 74.0, count=2)
            if s.sound_enabled:
                play_pat_chime(
                    s.sound_volume * 0.6,
                    style=s.reminder_sound_style,
                    pet_style=s.pet_style,
                    mood="pat",
                )
            cheers = (
                CUSTOM_EXERCISE_PAT_CHEERS
                if is_custom
                else list(get_pet_spec(s.pet_style).exercise_cheers)
            )
            cheer = random.choice(cheers).format(
                rem=self.scheduler.formatted_remaining()
            )
            self.exercise_cheer_requested.emit(cheer)
            self.update()
            return
        if self.scheduler.phase == "away_resting":
            self.scheduler.notify_user_returned(force=True)
            return
        if self.scheduler.phase == "breaking":
            self.renderer.s_crown_deg.kick(random.choice([-1, 1]) * 45.0)
            self.renderer.s_stamen_deg.kick(random.choice([-1, 1]) * 90.0)
            self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=0.55)
            self.renderer.emit_burst("heart", 130.0, 92.0, count=1)
            if s.sound_enabled:
                play_pet_pat_sound(
                    s.pet_style,
                    volume=s.sound_volume * 0.45,
                    mood="bliss",
                    style=s.reminder_sound_style,
                )
            if self._active_alert is None:
                rest_msgs = (
                    [
                        "正在安心陪休中，还剩 {rem}~",
                        "闭目养神中，{rem} 后满血开工~",
                    ]
                    if is_custom
                    else list(get_pet_spec(s.pet_style).rest_pat_messages)
                )
                msg = random.choice(rest_msgs).format(
                    rem=self.scheduler.formatted_remaining()
                )
                self.say_casual(msg, duration_ms=2800, play_sound=False)
            self.update()
            return
        now = time.monotonic()
        self._poke_times.append(now)
        recent_pokes = [ts for ts in self._poke_times if now - ts <= 2.4]

        # Rapid 4x poke -> adorable dizzy spiral eyes @_@!
        if len(recent_pokes) >= 4:
            self._cancel_pending_speech()
            self._poke_times.clear()
            self._dizzy_until = now + 4.2
            self.renderer.s_tilt.kick(260.0)
            self.renderer.s_stamen_deg.kick(320.0)
            self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=1.45)
            self.renderer.emit_burst("star", 130.0, 68.0, count=6)
            if s.sound_enabled:
                play_dizzy_chime(
                    s.sound_volume * 0.8,
                    style=s.reminder_sound_style,
                    pet_style=s.pet_style,
                )
            if self._active_alert is None:
                dizzy_msg = (
                    "哎呀呀被你戳晕啦～小星星都在打转咯！"
                    if is_custom
                    else get_pet_spec(s.pet_style).dizzy_message
                )
                self.say_casual(
                    dizzy_msg,
                    duration_ms=3200,
                    play_sound=False,
                )
            self.update()
            return

        self._pat_bounce = 1.0
        self._happy_until = now + 2.2
        self.renderer.trigger_pat_impulse()
        self.renderer.trigger_poke_jiggle(u_pt, v_pt, strength=1.05)
        if s.sound_enabled:
            play_pat_chime(
                s.sound_volume * 0.72,
                style=s.reminder_sound_style,
                pet_style=s.pet_style,
                mood="pat",
            )
        if self._active_alert is None:
            hour = datetime.now().hour
            extra = []
            if hour < 11:
                extra.append("早安打工人！记得按时喝水起身伸懒腰哦~")
            elif hour >= 18:
                extra.append("天色晚啦，忙完这阵记得早点休息别太累哦~")
            base_msgs = (
                CUSTOM_PAT_MESSAGES
                if is_custom
                else list(get_pet_spec(s.pet_style).pat_messages)
            )
            msg = random.choice(base_msgs + extra).format(
                rem=self.scheduler.formatted_remaining()
            )
            self.say_casual(msg, duration_ms=3000, play_sound=False)
        self.update()

    def _show_context_menu(self, global_pos: QPoint) -> None:
        t = get_tokens(self._theme)
        ic_col = t["icon_default"]
        menu = QMenu(self)
        style_menu(menu, self._theme)

        if self.scheduler.phase == "exercising":
            act_coach = QAction(
                make_icon("monitor", t["accent"], 15, 2.0), "展开跟练窗", menu
            )
            act_coach.triggered.connect(self.open_coach_requested.emit)
            menu.addAction(act_coach)
            menu.addSeparator()

        act_panel = QAction(make_icon("clock", ic_col, 15), "打开控制中心", menu)
        act_panel.triggered.connect(lambda: self.open_panel_requested.emit(0))
        menu.addAction(act_panel)

        act_ex_hub = QAction(make_icon("activity", ic_col, 15), "工位活力操", menu)
        act_ex_hub.triggered.connect(lambda: self.open_panel_requested.emit(1))
        menu.addAction(act_ex_hub)

        ex_menu = menu.addMenu(make_icon("flame", ic_col, 15), "快捷活血")
        style_menu(ex_menu, self._theme)
        act_rand = QAction(make_icon("shuffle", ic_col, 14), "随机动作", ex_menu)
        act_rand.triggered.connect(lambda: self.scheduler.start_random_exercise())
        ex_menu.addAction(act_rand)
        ex_menu.addSeparator()
        for rt in EXERCISE_ROUTINES:
            dur = format_duration_cn(routine_total_seconds(rt))
            ra = QAction(f"{rt.name}（{dur}）", ex_menu)
            ra.triggered.connect(lambda _c=False, rid=rt.id: self.scheduler.start_routine(rid))
            ex_menu.addAction(ra)
        ex_menu.addSeparator()
        act_all_ex = QAction("全部动作...", ex_menu)
        act_all_ex.triggered.connect(lambda: self.open_panel_requested.emit(1))
        ex_menu.addAction(act_all_ex)

        act_memo = QAction(make_icon("memo", ic_col, 15), "备忘事件", menu)
        act_memo.triggered.connect(lambda: self.open_panel_requested.emit(2))
        menu.addAction(act_memo)

        menu.addSeparator()

        phase = self.scheduler.phase
        is_paused = phase == "paused" or (
            phase == "exercising" and self.scheduler.exercise_paused
        )
        act_pause = QAction(
            make_icon("play" if is_paused else "pause", ic_col, 15),
            (
                ("继续坐姿跟练" if is_paused else "暂停坐姿跟练")
                if phase == "exercising"
                else ("继续久坐计时" if is_paused else "暂停久坐计时")
            ),
            menu,
        )
        act_pause.setEnabled(phase in ("sitting", "paused", "exercising"))
        act_pause.triggered.connect(self.scheduler.toggle_pause)
        menu.addAction(act_pause)

        act_reset = QAction(make_icon("reset", ic_col, 15), "重新开始计时", menu)
        act_reset.triggered.connect(self.scheduler.reset_sit_timer)
        menu.addAction(act_reset)

        if phase == "exercising":
            act_break = QAction(make_icon("check", ic_col, 15), "完成当前跟练", menu)
            act_break.triggered.connect(self.scheduler.finish_exercise_early)
        elif phase == "breaking":
            act_break = QAction(make_icon("check", ic_col, 15), "提前结束休息", menu)
            act_break.triggered.connect(self.scheduler.finish_break_early)
        elif phase == "away_resting":
            act_break = QAction(make_icon("play", ic_col, 15), "结束联动休息", menu)
            act_break.triggered.connect(lambda: self.scheduler.notify_user_returned(force=True))
        else:
            act_break = QAction(
                make_icon("coffee", ic_col, 15),
                f"立即休息 ({self.state.settings.break_duration_minutes} 分钟)",
                menu,
            )
            act_break.triggered.connect(self.scheduler.start_break)
        menu.addAction(act_break)

        act_test = QAction(make_icon("bell", ic_col, 15), "预览久坐提醒", menu)
        act_test.triggered.connect(self.scheduler.trigger_stand_test)
        menu.addAction(act_test)

        menu.addSeparator()

        # Quick interactive animations submenu!
        fun_menu = menu.addMenu(make_icon("sparkles", ic_col, 15), "互动动作")
        style_menu(fun_menu, self._theme)
        sig_actions, shared_actions = get_menu_actions(self.state.settings.pet_style)
        for act_def in sig_actions:
            fa = QAction(f"★ {act_def.label}", fun_menu)
            fa.triggered.connect(
                lambda _c=False, k=act_def.key: self.trigger_playful_action(k)
            )
            fun_menu.addAction(fa)
        if sig_actions and shared_actions:
            fun_menu.addSeparator()
        for act_def in shared_actions:
            fa = QAction(act_def.label, fun_menu)
            fa.triggered.connect(
                lambda _c=False, k=act_def.key: self.trigger_playful_action(k)
            )
            fun_menu.addAction(fa)

        act_roam = QAction(make_icon("repeat", ic_col, 15), "自由漫步玩耍", menu)
        act_roam.setCheckable(True)
        act_roam.setChecked(self.state.settings.free_roam)
        act_roam.triggered.connect(self._toggle_free_roam)
        menu.addAction(act_roam)

        act_away_rest = QAction(make_icon("moon", ic_col, 15), "离开自动休息", menu)
        act_away_rest.setCheckable(True)
        act_away_rest.setChecked(self.state.settings.auto_away_rest)
        act_away_rest.triggered.connect(self.scheduler.set_auto_away_rest)
        menu.addAction(act_away_rest)

        # Quick style switcher (all built-in species + custom live avatar)
        style_sub = menu.addMenu(make_icon("sparkles", ic_col, 15), "精灵形态")
        style_menu(style_sub, self._theme)
        for st_key in BUILTIN_PET_STYLES:
            spec = get_pet_spec(st_key)
            a = QAction(spec.menu_label, style_sub)
            a.setCheckable(True)
            a.setChecked(self.state.settings.pet_style == st_key)
            a.triggered.connect(lambda _c=False, k=st_key: self._set_style(k))
            style_sub.addAction(a)
        has_custom = bool(
            self.state.settings.custom_skin_path
            and Path(self.state.settings.custom_skin_path).exists()
        )
        if has_custom:
            ac = QAction("自定义活体形象", style_sub)
            ac.setCheckable(True)
            ac.setChecked(self.state.settings.pet_style == "custom")
            ac.triggered.connect(lambda: self._set_style("custom"))
            style_sub.addAction(ac)
        style_sub.addSeparator()
        act_studio = QAction(make_icon("image", t["accent"], 14), "打开自定义形象工坊...", style_sub)
        act_studio.triggered.connect(self.open_custom_studio_requested.emit)
        style_sub.addAction(act_studio)

        size_menu = menu.addMenu(make_icon("sliders", ic_col, 15), "显示尺寸")
        style_menu(size_menu, self._theme)
        for label, sc in [("小 (80%)", 0.8), ("标准 (100%)", 1.0), ("大 (125%)", 1.25), ("超大 (150%)", 1.5)]:
            act = QAction(label, size_menu)
            act.setCheckable(True)
            act.setChecked(abs(self.state.settings.pet_scale - sc) < 0.06)
            act.triggered.connect(lambda _checked=False, v=sc: self._set_scale(v))
            size_menu.addAction(act)

        act_top = QAction(make_icon("pin", ic_col, 15), "始终置顶显示", menu)
        act_top.setCheckable(True)
        act_top.setChecked(self.state.settings.always_on_top)
        act_top.triggered.connect(self._toggle_always_on_top)
        menu.addAction(act_top)

        dock_menu = menu.addMenu(make_icon("clock", ic_col, 15), "底部快捷条")
        style_menu(dock_menu, self._theme)
        for dm_lbl, dm_key in [
            ("常显时钟条", "always"),
            ("悬停时显示", "hover"),
            ("完全隐藏", "hidden"),
        ]:
            da = QAction(dm_lbl, dock_menu)
            da.setCheckable(True)
            da.setChecked(self.state.settings.dock_mode == dm_key)
            da.triggered.connect(lambda _c=False, k=dm_key: self._set_dock_mode(k))
            dock_menu.addAction(da)

        act_sound = QAction(
            make_icon("volume" if self.state.settings.sound_enabled else "mute", ic_col, 15),
            "提示音",
            menu,
        )
        act_sound.setCheckable(True)
        act_sound.setChecked(self.state.settings.sound_enabled)
        act_sound.triggered.connect(self._toggle_sound)
        menu.addAction(act_sound)

        sound_style_menu = menu.addMenu(make_icon("sparkles", ic_col, 15), "提醒音效风格")
        style_menu(sound_style_menu, self._theme)
        for st_key, st_label, st_desc in SOUND_STYLE_OPTIONS:
            sa = QAction(f"{st_label}（{st_desc}）", sound_style_menu)
            sa.setCheckable(True)
            sa.setChecked(self.state.settings.reminder_sound_style == st_key)
            sa.triggered.connect(lambda _c=False, k=st_key: self._set_sound_style(k))
            sound_style_menu.addAction(sa)

        act_hide = QAction(make_icon("hide", ic_col, 15), "隐藏到托盘", menu)
        act_hide.triggered.connect(self.hide_pet)
        menu.addAction(act_hide)

        menu.addSeparator()

        act_quit = QAction(make_icon("power", t["danger"], 15), "退出程序", menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        menu.addAction(act_quit)

        menu.exec(global_pos)

    def _set_style(self, style_key: str) -> None:
        if (
            self.state.settings.pet_name in DEFAULT_PET_NAMES
            and style_key in PET_SPECIES
        ):
            self.state.settings.pet_name = get_pet_spec(style_key).name
        self.state.settings.pet_style = style_key
        if self._auto_mode != "idle" and not is_action_valid_for_style(
            style_key, self._auto_mode
        ):
            self._auto_mode = "idle"
            self._burrow_depth = 0.0
        self.state.save()
        self.apply_settings()
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _set_scale(self, scale: float) -> None:
        self.state.settings.pet_scale = scale
        self.state.save()
        self.apply_settings()
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _toggle_free_roam(self, checked: bool) -> None:
        self.state.settings.free_roam = checked
        self.state.save()
        if not checked and self._auto_mode == "walk":
            self._auto_walk_vel_x = 0.0
            self._auto_hover_paused_at = None
            self._auto_mode = "idle"
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _toggle_always_on_top(self, checked: bool) -> None:
        self.state.settings.always_on_top = checked
        self.state.save()
        self.apply_settings()
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _set_dock_mode(self, mode: str) -> None:
        norm = mode if mode in ("always", "hover", "hidden") else "hover"
        self.state.settings.dock_mode = norm
        self.state.settings.show_clock_pill = norm == "always"
        self.state.save()
        self._sync_dock_state(instant=True)
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _toggle_sound(self, checked: bool) -> None:
        self.state.settings.sound_enabled = checked
        self.state.save()
        if checked:
            play_popup_chime(
                self.state.settings.sound_volume * 0.8,
                style=self.state.settings.reminder_sound_style,
                force=True,
            )
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def _set_sound_style(self, style_key: str) -> None:
        self.state.settings.reminder_sound_style = style_key
        set_reminder_sound_style(style_key)
        self.state.save()
        play_stand_alert(self.state.settings.sound_volume, style=style_key)
        self.pet_settings_changed.emit()
        self.scheduler.state_changed.emit()

    def hide_pet(self) -> None:
        self._cancel_pending_speech()
        self._dock_show_timer.stop()
        self._dock_hide_timer.stop()
        self.dock.hide_instant()
        self.bubble.hide()
        self.hide()

    def show_pet(self) -> None:
        self.show()
        self.raise_()
        self._sync_dock_state(instant=True)
        if self._active_alert is not None:
            self._show_current_alert()
