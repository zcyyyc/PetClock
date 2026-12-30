"""System tray icon and theme-aware minimalist vector-icon menu integration."""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from .control_panel import make_chibi_icon
from .exercises import EXERCISE_ROUTINES, format_duration_cn, routine_total_seconds
from .icons import IconName, make_icon
from .models import AppState, custom_config_from_settings
from .scheduler import SeatScheduler
from .theme import get_tokens, normalize_theme, style_menu


class TrayManager(QObject):
    """Manages the Windows system tray icon and quick actions."""

    show_pet_requested = pyqtSignal()
    toggle_pet_requested = pyqtSignal()
    open_panel_requested = pyqtSignal(int)
    open_coach_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self._theme = normalize_theme(state.settings.ui_theme)
        self._themed_actions: list[tuple[QAction, IconName]] = []

        self.tray = QSystemTrayIcon(
            make_chibi_icon(
                64,
                state.settings.pet_style,
                state.settings.custom_skin_path,
                custom_config_from_settings(state.settings),
            ),
            parent=self,
        )
        self.tray.setToolTip(f"PetClock · {state.settings.pet_name}")
        self.tray.activated.connect(self._on_activated)

        self.menu = QMenu()
        self._build_menu()
        self.apply_theme(self._theme)
        self.tray.setContextMenu(self.menu)

        self.scheduler.ticked.connect(self._refresh_tooltip)
        self.scheduler.state_changed.connect(self._refresh_menu_labels)
        self.tray.show()

    def _add_themed_action(self, icon: IconName, text: str, slot) -> QAction:
        act = QAction(text, self.menu)
        act.triggered.connect(slot)
        self.menu.addAction(act)
        self._themed_actions.append((act, icon))
        return act

    def _build_menu(self) -> None:
        self.act_coach = self._add_themed_action(
            "monitor", "展开跟练窗", self.open_coach_requested.emit
        )
        self.act_coach.setVisible(False)
        self._add_themed_action("eye", "显示 / 隐藏桌宠", self.toggle_pet_requested.emit)
        self._add_themed_action(
            "clock", "打开控制中心", lambda: self.open_panel_requested.emit(0)
        )
        self._add_themed_action(
            "activity", "工位活力操", lambda: self.open_panel_requested.emit(1)
        )

        self.ex_submenu = QMenu("快捷活血", self.menu)
        self.act_ex_rand = QAction("随机动作", self.ex_submenu)
        self.act_ex_rand.triggered.connect(lambda: self.scheduler.start_random_exercise())
        self.ex_submenu.addAction(self.act_ex_rand)
        self.ex_submenu.addSeparator()
        for rt in EXERCISE_ROUTINES:
            dur = format_duration_cn(routine_total_seconds(rt))
            ra = QAction(f"{rt.name}（{dur}）", self.ex_submenu)
            ra.triggered.connect(lambda _c=False, rid=rt.id: self.scheduler.start_routine(rid))
            self.ex_submenu.addAction(ra)
        self.menu.addMenu(self.ex_submenu)

        self._add_themed_action(
            "memo", "备忘事件", lambda: self.open_panel_requested.emit(2)
        )

        self.menu.addSeparator()

        self.act_pause = QAction("暂停久坐计时", self.menu)
        self.act_pause.triggered.connect(self.scheduler.toggle_pause)
        self.menu.addAction(self.act_pause)

        self._add_themed_action("reset", "重新开始计时", self.scheduler.reset_sit_timer)

        self.act_break = QAction("立即休息", self.menu)
        self.act_break.triggered.connect(self._on_break_action)
        self.menu.addAction(self.act_break)

        self.menu.addSeparator()

        self.act_quit = QAction("退出程序", self.menu)
        self.act_quit.triggered.connect(self.quit_requested.emit)
        self.menu.addAction(self.act_quit)

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        style_menu(self.menu, self._theme)
        style_menu(self.ex_submenu, self._theme)
        self.ex_submenu.setIcon(make_icon("flame", t["icon_default"], 15))
        self.act_ex_rand.setIcon(make_icon("shuffle", t["icon_default"], 14))
        for act, ic in self._themed_actions:
            act.setIcon(make_icon(ic, t["icon_default"], 15))
        self.act_quit.setIcon(make_icon("power", t["danger"], 15))
        self._refresh_menu_labels()

    def refresh_icon(self) -> None:
        s = self.state.settings
        self.tray.setIcon(
            make_chibi_icon(
                64,
                s.pet_style,
                s.custom_skin_path,
                custom_config_from_settings(s),
            )
        )
        self.tray.setToolTip(f"PetClock · {s.pet_name}")

    def _on_break_action(self) -> None:
        if self.scheduler.phase == "exercising":
            self.scheduler.finish_exercise_early()
        elif self.scheduler.phase == "breaking":
            self.scheduler.finish_break_early()
        elif self.scheduler.phase == "away_resting":
            self.scheduler.notify_user_returned(force=True)
        else:
            self.scheduler.start_break()

    def _refresh_menu_labels(self) -> None:
        t = get_tokens(self._theme)
        phase = self.scheduler.phase
        self.act_coach.setVisible(phase == "exercising")
        paused = phase == "paused" or (
            phase == "exercising" and self.scheduler.exercise_paused
        )
        if phase == "exercising":
            self.act_pause.setText("继续坐姿跟练" if paused else "暂停坐姿跟练")
        else:
            self.act_pause.setText("继续久坐计时" if paused else "暂停久坐计时")
        self.act_pause.setIcon(make_icon("play" if paused else "pause", t["icon_default"], 15))
        self.act_pause.setEnabled(phase in ("sitting", "paused", "exercising"))

        if phase == "exercising":
            self.act_break.setText("完成当前跟练")
            self.act_break.setIcon(make_icon("check", t["icon_default"], 15))
        elif phase == "breaking":
            self.act_break.setText("提前结束休息")
            self.act_break.setIcon(make_icon("check", t["icon_default"], 15))
        elif phase == "away_resting":
            self.act_break.setText("结束联动休息")
            self.act_break.setIcon(make_icon("play", t["icon_default"], 15))
        else:
            self.act_break.setText("立即休息")
            self.act_break.setIcon(make_icon("coffee", t["icon_default"], 15))

    def _refresh_tooltip(self) -> None:
        phase_map = {
            "sitting": "久坐计时中",
            "paused": "已暂停",
            "exercising": "坐姿活血跟练中",
            "breaking": "休息中",
            "away_resting": "联动休息中",
            "stand_alert": "该起身活动了",
        }
        p_txt = phase_map.get(self.scheduler.phase, "")
        self.tray.setToolTip(
            f"PetClock · {self.state.settings.pet_name} · {p_txt} {self.scheduler.formatted_remaining()}"
        )

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_panel_requested.emit(0)
        elif reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_pet_requested.emit()

    def cleanup(self) -> None:
        self.tray.hide()
