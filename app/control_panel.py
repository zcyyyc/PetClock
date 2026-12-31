"""Flagship frameless Bento control panel & modal event dialog with Light/Dark themes."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtCore import QDateTime, QPoint, QRectF, QSize, Qt, QTime, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QIcon,
    QImage,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QTextEdit,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from .chibi_renderer import ChibiRenderer
from .custom_avatar_dialog import CustomAvatarDialog
from .exercise_studio import ExerciseStudioPage
from .exercises import EXERCISE_CATEGORY_COLORS
from .icons import (
    CountdownRingWidget,
    IconName,
    MiniProgressBar,
    RoundCheckBox,
    StepperControl,
    ToggleSwitch,
    make_icon,
)
from .models import (
    CATEGORY_COLORS,
    AppState,
    EventCategory,
    EventKind,
    MemoEvent,
    custom_config_from_settings,
    get_app_root,
)
from .pets import (
    BUILTIN_PET_STYLES,
    DEFAULT_PET_NAMES,
    PET_SPECIES,
    VALID_PET_STYLES,
    get_pet_spec,
)
from .scheduler import SeatScheduler
from .sound import (
    SOUND_STYLE_OPTIONS,
    play_break_done,
    play_memo_alert,
    play_popup_chime,
    play_stand_alert,
    set_reminder_sound_style,
)
from .theme import build_panel_qss, get_tokens, hex_to_rgba, normalize_theme
from .voice_coach import speak_sample


def make_chibi_icon(
    size: int = 64,
    style: str = "juhuali_yise",
    custom_path: str = "",
    custom_config: dict | None = None,
) -> QIcon:
    """Render active pet style into a crisp transparent QIcon."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    r = ChibiRenderer()
    r.set_style(style, custom_path=custom_path, custom_config=custom_config)
    r.render(p, QRectF(0, 0, size, size), pose="idle", t=0.0, progress=0.65, use_live_gpu=False)
    p.end()
    return QIcon(QPixmap.fromImage(img))


def make_style_preview_pixmap(
    style: str,
    size: int = 76,
    custom_path: str = "",
    custom_config: dict | None = None,
) -> QPixmap:
    px = size * 2
    img = QImage(px, px, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    r = ChibiRenderer()
    r.set_style(style, custom_path=custom_path, custom_config=custom_config)
    r.render(
        p,
        QRectF(4, 4, px - 8, px - 8),
        pose="idle",
        t=0.0,
        progress=0.68,
        use_live_gpu=False,
    )
    p.end()
    pix = QPixmap.fromImage(img)
    pix.setDevicePixelRatio(2.0)
    return pix


_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = "PetClock"


def _legacy_startup_vbs_path() -> Path:
    appdata = os.environ.get("APPDATA", "")
    return (
        Path(appdata)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
        / "SeatClockPet.vbs"
    )


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    root = get_app_root()
    pythonw = root / ".venv" / "Scripts" / "pythonw.exe"
    if not pythonw.exists():
        cand = Path(sys.executable).with_name("pythonw.exe")
        pythonw = cand if cand.exists() else Path(sys.executable)
    main_py = root / "main.py"
    return f'"{pythonw}" "{main_py}"'


def is_autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_READ
        ) as key:
            val, _ = winreg.QueryValueEx(key, _RUN_VALUE_NAME)
            return bool(isinstance(val, str) and val.strip())
    except (FileNotFoundError, OSError):
        return False


def set_autostart_enabled(enabled: bool) -> bool:
    try:
        legacy = _legacy_startup_vbs_path()
        if legacy.exists():
            legacy.unlink()
    except OSError:
        pass
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key, _RUN_VALUE_NAME, 0, winreg.REG_SZ, _autostart_command()
                )
            else:
                try:
                    winreg.DeleteValue(key, _RUN_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def _make_hairline() -> QFrame:
    line = QFrame()
    line.setObjectName("Hairline")
    return line


def _make_vdivider(height: int = 24) -> QFrame:
    line = QFrame()
    line.setObjectName("VDivider")
    line.setFixedHeight(height)
    return line


def make_dot_icon(color: str, size: int = 8) -> QIcon:
    """Create a crisp 2x retina solid circle dot QIcon (zero Unicode tofu risk)."""
    px = size * 2
    img = QImage(px, px, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(color)))
    pad = max(1.5, px * 0.16)
    p.drawEllipse(QRectF(pad, pad, px - pad * 2.0, px - pad * 2.0))
    p.end()
    pix = QPixmap.fromImage(img)
    pix.setDevicePixelRatio(2.0)
    return QIcon(pix)


def _paint_soft_shadow(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    theme: str,
) -> None:
    """Paint a 4-layer ambient shadow around a frameless rounded shell (crisp HiDPI)."""
    t = get_tokens(theme)
    sr, sg, sb = t["shadow_rgb"]
    alphas = (38, 24, 14, 6) if theme == "dark" else (16, 10, 6, 3)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    for idx, alpha in enumerate(alphas):
        spread = (idx + 1) * 2.4
        dy = (idx + 1) * 1.15
        sh_r = rect.adjusted(-spread, -spread * 0.55 + dy, spread, spread + dy)
        painter.setBrush(QBrush(QColor(sr, sg, sb, alpha)))
        painter.drawRoundedRect(sh_r, radius + spread * 0.5, radius + spread * 0.5)
    painter.restore()


class EventEditorDialog(QDialog):
    """Sleek frameless modal sheet for adding or editing a scheduled reminder / memo."""

    def __init__(
        self,
        existing: MemoEvent | None = None,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self._existing = existing
        self._selected_cat: EventCategory = "工作"
        self._drag_pos: QPoint | None = None

        self.setObjectName("EventDialog")
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("编辑事件" if existing else "新建事件")
        self.setMinimumWidth(448)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        self.shell = QFrame(self)
        self.shell.setObjectName("DialogShell")
        lay = QVBoxLayout(self.shell)
        lay.setContentsMargins(22, 18, 22, 20)
        lay.setSpacing(13)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(9)
        t = get_tokens(self._theme)

        ic_lbl = QLabel()
        ic_lbl.setFixedSize(26, 26)
        ic_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic_lbl.setStyleSheet(
            f"background-color: {t['accent_soft']}; border: none; border-radius: 7px;"
        )
        ic_lbl.setPixmap(make_icon("calendar", t["accent"], 14, 2.0).pixmap(14, 14))
        hdr.addWidget(ic_lbl)

        title_lbl = QLabel("编辑事件" if existing else "新建事件")
        title_lbl.setObjectName("DialogTitle")
        hdr.addWidget(title_lbl)
        hdr.addStretch(1)

        close_btn = QPushButton()
        close_btn.setObjectName("WinCloseBtn")
        close_btn.setFixedSize(28, 28)
        close_btn.setIcon(make_icon("close", t["icon_muted"], 13, 2.0))
        close_btn.setIconSize(QSize(13, 13))
        close_btn.setToolTip("关闭")
        close_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        lay.addWidget(_make_hairline())

        # Event Title
        lay.addWidget(self._field_label("标题"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("例如：16:30 项目评审 / 喝水")
        lay.addWidget(self.title_edit)

        # Interactive Category Pills
        lay.addWidget(self._field_label("分类"))
        cat_row = QHBoxLayout()
        cat_row.setSpacing(7)
        self._cat_btns: dict[str, QPushButton] = {}
        for cat in CATEGORY_COLORS:
            btn = QPushButton(cat)
            btn.setObjectName("CatPillBtn")
            btn.setFixedHeight(28)
            btn.setStyleSheet(
                "QPushButton#CatPillBtn { border-radius: 13px; padding: 4px 12px; }"
            )
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.clicked.connect(lambda _c=False, c=cat: self._select_cat(c))
            cat_row.addWidget(btn)
            self._cat_btns[cat] = btn
        cat_row.addStretch(1)
        lay.addLayout(cat_row)

        # Reminder Mode
        lay.addWidget(self._field_label("模式"))
        self.kind_combo = QComboBox()
        self._kind_map: list[tuple[EventKind, str]] = [
            ("once", "定点"),
            ("daily", "每日"),
            ("interval", "间隔"),
            ("countdown", "倒计时"),
            ("note", "备忘"),
        ]
        for _, label in self._kind_map:
            self.kind_combo.addItem(label)
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)
        lay.addWidget(self.kind_combo)

        # Schedule Stack
        lay.addWidget(self._field_label("时间"))
        self.schedule_stack = QStackedWidget()
        self.schedule_stack.setFixedHeight(38)

        p_once = QWidget()
        lo = QHBoxLayout(p_once)
        lo.setContentsMargins(0, 0, 0, 0)
        self.dt_edit = QDateTimeEdit(QDateTime.currentDateTime().addSecs(1800))
        self.dt_edit.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.dt_edit.setCalendarPopup(True)
        lo.addWidget(self.dt_edit)
        self.schedule_stack.addWidget(p_once)

        p_daily = QWidget()
        ld = QHBoxLayout(p_daily)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.setSpacing(14)
        self.time_edit = QTimeEdit(QTime(11, 50))
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setMinimumWidth(110)
        self.workdays_cb = RoundCheckBox("仅工作日", False, self._theme)
        self.workdays_cb.setToolTip("仅周一至周五提醒")
        ld.addWidget(self.time_edit)
        ld.addWidget(self.workdays_cb)
        ld.addStretch(1)
        self.schedule_stack.addWidget(p_daily)

        p_int = QWidget()
        li = QHBoxLayout(p_int)
        li.setContentsMargins(0, 0, 0, 0)
        self.interval_stepper = StepperControl(
            1, 720, 45, step=5, suffix="m", theme=self._theme
        )
        self.interval_stepper.setToolTip("每 N 分钟循环提醒")
        li.addWidget(self.interval_stepper)
        li.addStretch(1)
        self.schedule_stack.addWidget(p_int)

        p_cd = QWidget()
        lc = QHBoxLayout(p_cd)
        lc.setContentsMargins(0, 0, 0, 0)
        self.countdown_stepper = StepperControl(
            1, 720, 15, step=5, suffix="m", theme=self._theme
        )
        self.countdown_stepper.setToolTip("N 分钟后提醒")
        lc.addWidget(self.countdown_stepper)
        lc.addStretch(1)
        self.schedule_stack.addWidget(p_cd)

        p_note = QLabel("不弹窗")
        p_note.setObjectName("MutedText")
        p_note.setToolTip("仅记录在备忘清单中，随时勾选完成")
        self.schedule_stack.addWidget(p_note)
        lay.addWidget(self.schedule_stack)

        # Notes
        lay.addWidget(self._field_label("备注"))
        self.note_edit = QTextEdit()
        self.note_edit.setPlaceholderText("可选")
        self.note_edit.setMaximumHeight(68)
        lay.addWidget(self.note_edit)

        lay.addSpacing(2)

        # Footer buttons
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("GhostBtn")
        cancel_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("保存")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        save_btn.clicked.connect(self._on_save)
        row.addWidget(cancel_btn)
        row.addWidget(save_btn)
        lay.addLayout(row)

        outer.addWidget(self.shell)
        self.setStyleSheet(build_panel_qss(self._theme))

        if existing is not None:
            self._populate(existing)
        else:
            self._select_cat("工作")

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def _select_cat(self, cat: str) -> None:
        self._selected_cat = cat  # type: ignore[assignment]
        t = get_tokens(self._theme)
        for name, btn in self._cat_btns.items():
            col = CATEGORY_COLORS.get(name, t["accent"])
            if name == cat:
                bg = hex_to_rgba(col, 0.16 if self._theme == "dark" else 0.11)
                bd = hex_to_rgba(col, 0.45 if self._theme == "dark" else 0.36)
                btn.setStyleSheet(
                    f"QPushButton#CatPillBtn {{ background-color: {bg}; color: {col}; "
                    f"border: 1px solid {bd}; border-radius: 13px; padding: 4px 12px; "
                    f"font-size: 12px; font-weight: 600; }}"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton#CatPillBtn { border-radius: 13px; padding: 4px 12px; }"
                )

    def _populate(self, ev: MemoEvent) -> None:
        self.title_edit.setText(ev.title)
        self.note_edit.setPlainText(ev.note)
        self._select_cat(ev.category if ev.category in CATEGORY_COLORS else "工作")
        for i, (k, _) in enumerate(self._kind_map):
            if k == ev.kind:
                self.kind_combo.setCurrentIndex(i)
                break
        if ev.kind == "once" and ev.time_str:
            dt = QDateTime.fromString(ev.time_str, "yyyy-MM-dd HH:mm")
            if dt.isValid():
                self.dt_edit.setDateTime(dt)
        elif ev.kind == "daily" and ev.time_str:
            t = QTime.fromString(ev.time_str, "HH:mm")
            if t.isValid():
                self.time_edit.setTime(t)
            self.workdays_cb.setChecked(ev.workdays_only)
        elif ev.kind == "interval":
            self.interval_stepper.setValue(max(1, ev.interval_minutes))
        elif ev.kind == "countdown":
            self.countdown_stepper.setValue(max(1, ev.interval_minutes))

    def _on_kind_changed(self, idx: int) -> None:
        self.schedule_stack.setCurrentIndex(idx)

    def _on_save(self) -> None:
        if not self.title_edit.text().strip():
            QMessageBox.warning(self, "提示", "请先输入事件标题。")
            self.title_edit.setFocus()
            return
        self.accept()

    def build_event(self) -> MemoEvent:
        kind: EventKind = self._kind_map[self.kind_combo.currentIndex()][0]
        cat: EventCategory = self._selected_cat
        time_str = ""
        interval_mins = 30
        workdays = False
        if kind == "once":
            time_str = self.dt_edit.dateTime().toString("yyyy-MM-dd HH:mm")
        elif kind == "daily":
            time_str = self.time_edit.time().toString("HH:mm")
            workdays = self.workdays_cb.isChecked()
        elif kind == "interval":
            interval_mins = self.interval_stepper.value()
        elif kind == "countdown":
            interval_mins = self.countdown_stepper.value()

        if self._existing is not None:
            return MemoEvent(
                id=self._existing.id,
                title=self.title_edit.text().strip(),
                note=self.note_edit.toPlainText().strip(),
                kind=kind,
                category=cat,
                enabled=True,
                completed=False,
                time_str=time_str,
                workdays_only=workdays,
                interval_minutes=interval_mins,
                created_at=self._existing.created_at,
            )
        return MemoEvent(
            title=self.title_edit.text().strip(),
            note=self.note_edit.toPlainText().strip(),
            kind=kind,
            category=cat,
            enabled=True,
            completed=False,
            time_str=time_str,
            workdays_only=workdays,
            interval_minutes=interval_mins,
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        _paint_soft_shadow(p, QRectF(self.shell.geometry()), 16.0, self._theme)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 64:
            wh = self.windowHandle()
            if wh is not None and wh.startSystemMove():
                event.accept()
                return
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)


class ControlPanelWindow(QWidget):
    """Flagship frameless Bento control panel with Light/Dark themes and live sync."""

    pet_settings_changed = pyqtSignal()
    reset_pet_pos_requested = pyqtSignal()
    theme_changed = pyqtSignal(str)
    open_coach_requested = pyqtSignal()

    _SHADOW_MARGIN = 12
    _RESIZE_BORDER = 7

    _PAGE_META: list[tuple[str, str]] = [
        ("久坐提醒", ""),
        ("工位活力", ""),
        ("备忘", ""),
        ("设置", ""),
    ]

    _SOUND_SHORT_LABELS: dict[str, str] = {
        "kawaii_bubble": "泡泡",
        "music_box": "八音盒",
        "marimba_pop": "木琴",
    }

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self._theme = normalize_theme(state.settings.ui_theme)
        self._memo_filter: str = "all"
        self._current_page: int = 0
        self._drag_offset: QPoint | None = None

        self.setObjectName("ControlPanel")
        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setWindowTitle("PetClock · 控制中心")
        self.setWindowIcon(
            make_chibi_icon(
                64,
                state.settings.pet_style,
                state.settings.custom_skin_path,
                custom_config_from_settings(state.settings),
            )
        )
        self.resize(846, 738)
        self.setMinimumSize(780, 690)

        self._all_toggles: list[ToggleSwitch] = []
        self._all_steppers: list[StepperControl] = []
        self._borderless_steppers: list[StepperControl] = []
        self._audition_btns: list[tuple[QPushButton, IconName]] = []
        self._stat_chip_icons: list[tuple[QLabel, IconName]] = []
        self._timer_col_icons: list[tuple[QLabel, IconName]] = []

        self._build_ui()
        self._apply_theme_visuals()
        self.scheduler.ticked.connect(self._refresh_live_timer)
        self.scheduler.state_changed.connect(self._refresh_all)
        self._refresh_all()

    def open_tab(self, idx: int = 0) -> None:
        self._switch_page(max(0, min(idx, 3)))
        self._refresh_all()
        self.show()
        self.raise_()
        self.activateWindow()
        self.exercise_studio.set_page_active(self._current_page == 1)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if hasattr(self, "exercise_studio"):
            self.exercise_studio.set_page_active(self._current_page == 1)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if hasattr(self, "exercise_studio"):
            self.exercise_studio.set_page_active(False)

    # ------------------------------------------------------------------
    # Window Chrome, Shadow, Drag & Edge Resize
    # ------------------------------------------------------------------
    def _effective_margin(self) -> int:
        return 0 if self.isMaximized() else self._SHADOW_MARGIN

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == event.Type.WindowStateChange:
            m = self._effective_margin()
            self._outer_lay.setContentsMargins(m, m, m, m)
            self.setStyleSheet(build_panel_qss(self._theme, maximized=self.isMaximized()))
            if hasattr(self, "exercise_studio"):
                self.exercise_studio.set_page_active(
                    self._current_page == 1 and self.isVisible() and not self.isMinimized()
                )
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.isMaximized():
            p = QPainter(self)
            _paint_soft_shadow(p, QRectF(self.shell.geometry()), 16.0, self._theme)

    def _hit_resize_edges(self, pos: QPoint) -> Qt.Edge:
        if self.isMaximized():
            return Qt.Edge(0)
        r = self.shell.geometry()
        b = self._RESIZE_BORDER
        edges = Qt.Edge(0)
        if r.left() - 4 <= pos.x() <= r.left() + b:
            edges |= Qt.Edge.LeftEdge
        elif r.right() - b <= pos.x() <= r.right() + 4:
            edges |= Qt.Edge.RightEdge
        if r.top() - 4 <= pos.y() <= r.top() + b:
            edges |= Qt.Edge.TopEdge
        elif r.bottom() - b <= pos.y() <= r.bottom() + 4:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _cursor_for_edges(self, edges: Qt.Edge) -> Qt.CursorShape | None:
        left = bool(edges & Qt.Edge.LeftEdge)
        right = bool(edges & Qt.Edge.RightEdge)
        top = bool(edges & Qt.Edge.TopEdge)
        bottom = bool(edges & Qt.Edge.BottomEdge)
        if (left and top) or (right and bottom):
            return Qt.CursorShape.SizeFDiagCursor
        if (right and top) or (left and bottom):
            return Qt.CursorShape.SizeBDiagCursor
        if left or right:
            return Qt.CursorShape.SizeHorCursor
        if top or bottom:
            return Qt.CursorShape.SizeVerCursor
        return None

    def _is_in_drag_zone(self, pos: QPoint) -> bool:
        r = self.shell.geometry()
        if not r.contains(pos):
            return False
        if pos.y() - r.top() > 64:
            return False
        child = self.childAt(pos)
        while child is not None and child is not self:
            if isinstance(child, (QPushButton, QLineEdit, QComboBox, QSlider)):
                return False
            child = child.parentWidget()
        return True

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pt = event.position().toPoint()
            edges = self._hit_resize_edges(pt)
            if edges:
                wh = self.windowHandle()
                if wh is not None and wh.startSystemResize(edges):
                    event.accept()
                    return
            if self._is_in_drag_zone(pt):
                wh = self.windowHandle()
                if wh is not None and wh.startSystemMove():
                    event.accept()
                    return
                self._drag_offset = (
                    event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                )
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        pt = event.position().toPoint()
        cur = self._cursor_for_edges(self._hit_resize_edges(pt))
        if cur is not None:
            self.setCursor(QCursor(cur))
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_in_drag_zone(event.position().toPoint()):
                if self.isMaximized():
                    self.showNormal()
                else:
                    self.showMaximized()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    # ------------------------------------------------------------------
    # Shell & Sidebar Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self._outer_lay = QVBoxLayout(self)
        m = self._effective_margin()
        self._outer_lay.setContentsMargins(m, m, m, m)
        self._outer_lay.setSpacing(0)

        self.shell = QFrame(self)
        self.shell.setObjectName("WindowShell")
        self.shell.setMouseTracking(True)
        root = QHBoxLayout(self.shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Left Navigation Sidebar ---
        sidebar = QFrame(self.shell)
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(202)
        sidebar.setMouseTracking(True)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(14, 18, 14, 16)
        sl.setSpacing(6)

        # Pet Identity Header
        prof = QHBoxLayout()
        prof.setSpacing(10)

        avatar_frame = QFrame()
        avatar_frame.setObjectName("AvatarFrame")
        avatar_frame.setFixedSize(44, 44)
        afl = QVBoxLayout(avatar_frame)
        afl.setContentsMargins(2, 2, 2, 2)
        self.side_avatar = QLabel()
        self.side_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        afl.addWidget(self.side_avatar)
        prof.addWidget(avatar_frame)

        ptxt = QVBoxLayout()
        ptxt.setSpacing(2)
        self.side_name = QLabel("异色菊花梨")
        self.side_name.setObjectName("SideName")

        st_row = QHBoxLayout()
        st_row.setContentsMargins(0, 0, 0, 0)
        st_row.setSpacing(6)
        self.side_status_dot = QLabel()
        self.side_status_dot.setFixedSize(6, 6)
        self.side_status = QLabel("30:00")
        self.side_status.setObjectName("SideStatus")
        st_row.addWidget(self.side_status_dot)
        st_row.addWidget(self.side_status, 1)

        ptxt.addWidget(self.side_name)
        ptxt.addLayout(st_row)
        prof.addLayout(ptxt, 1)
        sl.addLayout(prof)

        sl.addSpacing(20)

        # Navigation Buttons
        self._nav_btns: list[tuple[QPushButton, IconName]] = []
        nav_specs: list[tuple[str, IconName, int]] = [
            ("  专注", "clock", 0),
            ("  活力", "activity", 1),
            ("  备忘", "memo", 2),
            ("  设置", "sliders", 3),
        ]
        self.memo_badge_lbl = QLabel("")
        self.memo_badge_lbl.setObjectName("BadgeCount")
        self.memo_badge_lbl.setFixedHeight(20)
        self.memo_badge_lbl.setMinimumWidth(20)
        self.memo_badge_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.memo_badge_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.memo_badge_lbl.hide()

        for label, ic, idx in nav_specs:
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.setFixedHeight(38)
            btn.setIconSize(QSize(16, 16))
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.clicked.connect(lambda _c=False, i=idx: self._switch_page(i))
            if idx == 2:
                bl = QHBoxLayout(btn)
                bl.setContentsMargins(0, 0, 10, 0)
                bl.addStretch(1)
                bl.addWidget(self.memo_badge_lbl)
            sl.addWidget(btn)
            self._nav_btns.append((btn, ic))

        sl.addStretch(1)

        # Bottom Minimal Daily Stat Card (Hero ratio + Slim bar + 3 icon chips)
        stats_card = QFrame()
        stats_card.setObjectName("Card")
        stats_card.setToolTip("今日健康进度")
        stl = QVBoxLayout(stats_card)
        stl.setContentsMargins(14, 14, 14, 13)
        stl.setSpacing(10)

        hero_stat = QHBoxLayout()
        hero_stat.setSpacing(5)
        hero_stat.setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.stat_stand_num = QLabel("0")
        self.stat_stand_num.setObjectName("StatHeroNum")
        self.stat_stand_num.setToolTip("今日起身次数")
        st_goal = QLabel("/ 8")
        st_goal.setObjectName("StatGoal")
        st_goal.setToolTip("每日目标 8 次起身")
        self.stat_date_lbl = QLabel(datetime.now().strftime("%m/%d"))
        self.stat_date_lbl.setObjectName("StatDate")
        hero_stat.addWidget(self.stat_stand_num)
        hero_stat.addWidget(st_goal)
        hero_stat.addStretch(1)
        hero_stat.addWidget(self.stat_date_lbl, alignment=Qt.AlignmentFlag.AlignTop)
        stl.addLayout(hero_stat)

        self.stand_progress_bar = MiniProgressBar(self._theme)
        stl.addWidget(self.stand_progress_bar)

        stl.addWidget(_make_hairline())

        sub_stats = QHBoxLayout()
        sub_stats.setContentsMargins(0, 0, 0, 0)
        sub_stats.setSpacing(6)

        self.stat_exercise_lbl = QLabel("0")
        self.stat_exercise_lbl.setObjectName("StatMiniVal")
        self.stat_break_val = QLabel("0m")
        self.stat_break_val.setObjectName("StatMiniVal")
        self.stat_memo_val = QLabel("0")
        self.stat_memo_val.setObjectName("StatMiniVal")

        chip_specs: list[tuple[IconName, QLabel, str]] = [
            ("activity", self.stat_exercise_lbl, "微运动"),
            ("coffee", self.stat_break_val, "累计休息"),
            ("check", self.stat_memo_val, "完成备忘"),
        ]
        for idx_c, (ic_name, val_lbl, tip_lbl) in enumerate(chip_specs):
            chip = QWidget()
            chip.setToolTip(tip_lbl)
            ch_l = QHBoxLayout(chip)
            ch_l.setContentsMargins(0, 0, 0, 0)
            ch_l.setSpacing(4)
            ic_l = QLabel()
            ic_l.setFixedSize(13, 13)
            ic_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            ch_l.addWidget(ic_l)
            ch_l.addWidget(val_lbl)
            sub_stats.addWidget(chip)
            self._stat_chip_icons.append((ic_l, ic_name))
            if idx_c < len(chip_specs) - 1:
                sub_stats.addStretch(1)

        stl.addLayout(sub_stats)

        sl.addWidget(stats_card)
        root.addWidget(sidebar)

        # --- Right Main Area (Unified Header + Stacked Pages) ---
        main_wrap = QWidget(self.shell)
        main_wrap.setObjectName("MainArea")
        main_wrap.setMouseTracking(True)
        ml = QVBoxLayout(main_wrap)
        ml.setContentsMargins(28, 20, 26, 22)
        ml.setSpacing(18)

        # Unified Top Header Strip (pure crisp title, zero subtitles)
        header = QHBoxLayout()
        header.setSpacing(8)

        self.page_title_lbl = QLabel("久坐提醒")
        self.page_title_lbl.setObjectName("PageTitle")
        self.page_sub_lbl = QLabel("")
        self.page_sub_lbl.setObjectName("PageSubtitle")
        self.page_sub_lbl.hide()
        header.addWidget(self.page_title_lbl)
        header.addStretch(1)

        # Contextual Action Slot (per page)
        self.header_action_stack = QStackedWidget()
        self.header_action_stack.setFixedHeight(34)

        w_p0 = QWidget()
        l_p0 = QHBoxLayout(w_p0)
        l_p0.setContentsMargins(0, 0, 0, 0)
        l_p0.addStretch(1)
        self.next_memo_btn = QPushButton("")
        self.next_memo_btn.setObjectName("NextMemoBtn")
        self.next_memo_btn.setIconSize(QSize(7, 7))
        self.next_memo_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.next_memo_btn.setToolTip("点击前往备忘")
        self.next_memo_btn.clicked.connect(lambda: self._switch_page(2))
        self.next_memo_btn.hide()
        l_p0.addWidget(self.next_memo_btn)
        self.header_action_stack.addWidget(w_p0)

        w_p1 = QWidget()
        l_p1 = QHBoxLayout(w_p1)
        l_p1.setContentsMargins(0, 0, 0, 0)
        l_p1.setSpacing(8)
        l_p1.addStretch(1)
        self.ex_vitality_pill = QLabel("0 · +0")
        self.ex_vitality_pill.setObjectName("VitalityPill")
        self.ex_vitality_pill.setToolTip("微运动 0 项 · 活力 +0")
        l_p1.addWidget(self.ex_vitality_pill)
        self.btn_header_rand_ex = QPushButton(" 随机")
        self.btn_header_rand_ex.setObjectName("PrimaryBtn")
        self.btn_header_rand_ex.setStyleSheet("padding: 6px 12px;")
        self.btn_header_rand_ex.setIconSize(QSize(13, 13))
        self.btn_header_rand_ex.setToolTip("随机开始一项活血跟练")
        self.btn_header_rand_ex.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_header_rand_ex.clicked.connect(
            lambda: self.scheduler.start_random_exercise()
        )
        l_p1.addWidget(self.btn_header_rand_ex)
        self.header_action_stack.addWidget(w_p1)

        w_p2 = QWidget()
        l_p2 = QHBoxLayout(w_p2)
        l_p2.setContentsMargins(0, 0, 0, 0)
        l_p2.addStretch(1)
        self.add_custom_btn = QPushButton(" 新建")
        self.add_custom_btn.setObjectName("PrimaryBtn")
        self.add_custom_btn.setIconSize(QSize(14, 14))
        self.add_custom_btn.setToolTip("新建备忘或定时提醒")
        self.add_custom_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.add_custom_btn.clicked.connect(self._on_open_new_event_dialog)
        l_p2.addWidget(self.add_custom_btn)
        self.header_action_stack.addWidget(w_p2)

        w_p3 = QWidget()
        self.header_action_stack.addWidget(w_p3)

        header.addWidget(self.header_action_stack)

        h_div = _make_vdivider(16)
        header.addWidget(h_div)

        # Theme toggle + Minimize + Close
        self.theme_toggle_btn = QPushButton()
        self.theme_toggle_btn.setObjectName("WinCtrlBtn")
        self.theme_toggle_btn.setFixedSize(32, 32)
        self.theme_toggle_btn.setIconSize(QSize(15, 15))
        self.theme_toggle_btn.setToolTip("切换浅色 / 深色主题")
        self.theme_toggle_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.theme_toggle_btn.clicked.connect(self._toggle_theme)
        header.addWidget(self.theme_toggle_btn)

        self.btn_min = QPushButton()
        self.btn_min.setObjectName("WinCtrlBtn")
        self.btn_min.setFixedSize(32, 32)
        self.btn_min.setIconSize(QSize(14, 14))
        self.btn_min.setToolTip("最小化")
        self.btn_min.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_min.clicked.connect(self.showMinimized)
        header.addWidget(self.btn_min)

        self.btn_close = QPushButton()
        self.btn_close.setObjectName("WinCloseBtn")
        self.btn_close.setFixedSize(32, 32)
        self.btn_close.setIconSize(QSize(14, 14))
        self.btn_close.setToolTip("隐藏控制中心")
        self.btn_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_close.clicked.connect(self.hide)
        header.addWidget(self.btn_close)

        ml.addLayout(header)

        # Main Pages Stack
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_timer_page())
        self.exercise_studio = ExerciseStudioPage(
            self.state, self.scheduler, self._theme
        )
        self.exercise_studio.open_coach_requested.connect(self.open_coach_requested.emit)
        self.stack.addWidget(self.exercise_studio)
        self.stack.addWidget(self._build_memo_page())
        self.stack.addWidget(self._build_settings_page())
        ml.addWidget(self.stack, 1)

        root.addWidget(main_wrap, 1)
        self._outer_lay.addWidget(self.shell)
        self._switch_page(0)

    def _switch_page(self, idx: int) -> None:
        self._current_page = idx
        self.stack.setCurrentIndex(idx)
        self.header_action_stack.setCurrentIndex(idx)
        title, sub = self._PAGE_META[idx]
        self.page_title_lbl.setText(title)
        self.page_sub_lbl.setText(sub)
        t = get_tokens(self._theme)
        for i, (btn, ic) in enumerate(self._nav_btns):
            active = i == idx
            btn.setProperty("active", active)
            btn.setIcon(make_icon(ic, t["accent"] if active else t["icon_muted"], 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if hasattr(self, "exercise_studio"):
            self.exercise_studio.set_page_active(idx == 1 and self.isVisible())

    # ------------------------------------------------------------------
    # Theme Switching
    # ------------------------------------------------------------------
    def _toggle_theme(self) -> None:
        nxt = "dark" if self._theme == "light" else "light"
        self._set_theme(nxt)

    def _set_theme(self, theme: str) -> None:
        norm = normalize_theme(theme)
        if norm == self._theme:
            return
        self._theme = norm
        self.state.settings.ui_theme = norm
        self.state.save()
        self._apply_theme_visuals()
        self.theme_changed.emit(norm)

    def _style_borderless_stepper(self, st: StepperControl) -> None:
        """Render StepperControl flush & borderless without nested rectangular frames."""
        t = get_tokens(self._theme)
        st.setFixedHeight(30)
        st.btn_dec.setFixedSize(24, 24)
        st.btn_inc.setFixedSize(24, 24)
        st.btn_dec.setIconSize(QSize(11, 11))
        st.btn_inc.setIconSize(QSize(11, 11))
        st.val_lbl.setMinimumWidth(34)
        lay = st.layout()
        if lay is not None:
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(2)
        st.setStyleSheet(
            f"""
            QFrame#StepperBox {{
                background: transparent;
                border: none;
            }}
            QPushButton#StepBtn {{
                background-color: {t["track_bg"]};
                border: none;
                border-radius: 12px;
            }}
            QPushButton#StepBtn:hover {{
                background-color: {t["accent_soft"]};
            }}
            QLabel#StepVal {{
                font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
                font-size: 13px;
                font-weight: 600;
                color: {t["text_primary"]};
                background: transparent;
                border: none;
            }}
            """
        )

    def _apply_theme_visuals(self) -> None:
        t = get_tokens(self._theme)
        self.setStyleSheet("")
        self.setStyleSheet(build_panel_qss(self._theme, maximized=self.isMaximized()))

        # Update custom widgets
        self.ring.set_theme(self._theme)
        self.stand_progress_bar.set_theme(self._theme)
        for sw in self._all_toggles:
            sw.set_theme(self._theme)
        for st in self._all_steppers:
            st.set_theme(self._theme)
        for st in self._borderless_steppers:
            self._style_borderless_stepper(st)

        # Sidebar mini stat icons & timer row icons
        for ic_lbl, ic_name in self._stat_chip_icons:
            ic_lbl.setPixmap(make_icon(ic_name, t["icon_muted"], 13, 1.9).pixmap(13, 13))
        for ic_lbl, ic_name in self._timer_col_icons:
            ic_lbl.setPixmap(make_icon(ic_name, t["icon_muted"], 13, 1.9).pixmap(13, 13))
        if hasattr(self, "_tpl_icon"):
            self._tpl_icon.setPixmap(make_icon("sparkles", t["icon_muted"], 13, 1.9).pixmap(13, 13))

        # Header & action icons
        self.theme_toggle_btn.setIcon(
            make_icon("sun" if self._theme == "dark" else "moon", t["icon_default"], 15, 1.9)
        )
        self.btn_min.setIcon(make_icon("minimize", t["icon_muted"], 14, 2.0))
        self.btn_close.setIcon(make_icon("close", t["icon_muted"], 14, 2.0))
        self.add_custom_btn.setIcon(make_icon("plus", t["primary_btn_text"], 14, 2.2))
        self.btn_header_rand_ex.setIcon(
            make_icon("shuffle", t["primary_btn_text"], 13, 2.0)
        )
        if hasattr(self, "_quick_add_btn"):
            self._quick_add_btn.setIcon(make_icon("plus", t["primary_btn_text"], 15, 2.2))
        if hasattr(self, "_empty_add_btn"):
            self._empty_add_btn.setIcon(make_icon("plus", t["accent"], 13, 2.2))
        self.next_memo_btn.setIcon(make_dot_icon(t["accent"], 7))

        self.btn_break_now.setIcon(make_icon("coffee", t["accent"], 14, 2.0))
        self.btn_stand_done.setIcon(make_icon("check", t["accent"], 14, 2.2))
        self.btn_reset.setIcon(make_icon("reset", t["icon_default"], 14, 1.9))
        self.btn_goto_exercise.setIcon(make_icon("activity", t["accent"], 13, 2.0))
        self.preview_btn.setIcon(make_icon("bell", t["icon_default"], 14, 1.9))
        self.pos_btn.setIcon(make_icon("location", t["icon_default"], 14, 1.9))
        self.test_snd_btn.setIcon(make_icon("volume", t["icon_default"], 14, 1.9))
        self.test_voice_btn.setIcon(make_icon("mic", t["icon_default"], 14, 1.9))
        for btn, ic_name in self._audition_btns:
            btn.setIcon(make_icon(ic_name, t["icon_default"], 14, 1.9))

        # Refresh theme & sound style segmented pickers in Settings
        for mode, btn in self._theme_seg_btns.items():
            btn.setProperty("active", mode == self._theme)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if hasattr(self, "_dock_mode_btns"):
            cur_dm = self.state.settings.dock_mode
            for dm_key, btn in self._dock_mode_btns.items():
                btn.setProperty("active", dm_key == cur_dm)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
        if hasattr(self, "_sound_style_btns"):
            cur_st = self.state.settings.reminder_sound_style
            for st_key, btn in self._sound_style_btns.items():
                btn.setProperty("active", st_key == cur_st)
                btn.style().unpolish(btn)
                btn.style().polish(btn)

        # Refresh custom skin icon on StyleCard
        self._refresh_custom_skin_thumb()

        self.exercise_studio.set_theme(self._theme)
        self._switch_page(self._current_page)
        self._refresh_live_timer()
        self._rebuild_event_cards()
        self.update()

    # ------------------------------------------------------------------
    # Page 0: Sedentary Timer (Minimalist Watch Dial + Hairline Config Card)
    # ------------------------------------------------------------------
    def _build_timer_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # Hero Dial Card
        hero = QFrame()
        hero.setObjectName("HeroCard")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(24, 24, 24, 22)
        hl.setSpacing(16)

        ring_row = QHBoxLayout()
        ring_row.addStretch(1)
        self.ring = CountdownRingWidget(self._theme)
        ring_row.addWidget(self.ring)
        ring_row.addStretch(1)
        hl.addLayout(ring_row)

        # Sleek Icon-First Action Dock
        act_row = QHBoxLayout()
        act_row.setSpacing(10)
        act_row.addStretch(1)

        self.btn_toggle_pause = QPushButton(" 暂停")
        self.btn_toggle_pause.setObjectName("PrimaryBtn")
        self.btn_toggle_pause.setFixedHeight(36)
        self.btn_toggle_pause.setIconSize(QSize(13, 13))
        self.btn_toggle_pause.setToolTip("暂停计时")
        self.btn_toggle_pause.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_toggle_pause.clicked.connect(self.scheduler.toggle_pause)

        self.btn_break_now = QPushButton(" 休息")
        self.btn_break_now.setObjectName("TintedBtn")
        self.btn_break_now.setFixedHeight(36)
        self.btn_break_now.setIconSize(QSize(13, 13))
        self.btn_break_now.setToolTip("立即开始休息")
        self.btn_break_now.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_break_now.clicked.connect(self._on_break_action_clicked)

        self.btn_stand_done = QPushButton(" 起身")
        self.btn_stand_done.setObjectName("GhostBtn")
        self.btn_stand_done.setFixedHeight(36)
        self.btn_stand_done.setIconSize(QSize(13, 13))
        self.btn_stand_done.setToolTip("记为已起身 +1")
        self.btn_stand_done.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_stand_done.clicked.connect(lambda: self.scheduler.complete_stand_up())

        self.btn_reset = QPushButton()
        self.btn_reset.setObjectName("GhostBtn")
        self.btn_reset.setFixedSize(36, 36)
        self.btn_reset.setStyleSheet("padding: 0;")
        self.btn_reset.setIconSize(QSize(14, 14))
        self.btn_reset.setToolTip("重置计时")
        self.btn_reset.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_reset.clicked.connect(self.scheduler.reset_sit_timer)

        for b in (
            self.btn_toggle_pause,
            self.btn_break_now,
            self.btn_stand_done,
            self.btn_reset,
        ):
            act_row.addWidget(b)
        act_row.addStretch(1)
        hl.addLayout(act_row)
        lay.addWidget(hero)

        # Single Clean Hairline-Separated Config Card (zero nested boxes)
        cfg = QFrame()
        cfg.setObjectName("Card")
        cl = QVBoxLayout(cfg)
        cl.setContentsMargins(20, 14, 20, 14)
        cl.setSpacing(12)

        # Row 1: Segmented Interval Presets (unit shown once)
        row_pre = QHBoxLayout()
        row_pre.setSpacing(8)
        ic_pre = QLabel()
        ic_pre.setFixedSize(14, 14)
        self._timer_col_icons.append((ic_pre, "clock"))
        row_pre.addWidget(ic_pre)
        lbl_pre = QLabel("间隔")
        lbl_pre.setObjectName("SectionLabel")
        row_pre.addWidget(lbl_pre)
        row_pre.addStretch(1)

        seg_track = QFrame()
        seg_track.setObjectName("SegmentedTrack")
        stl = QHBoxLayout(seg_track)
        stl.setContentsMargins(3, 3, 3, 3)
        stl.setSpacing(2)

        self._preset_btns: dict[int, QPushButton] = {}
        for mins in (15, 25, 30, 45, 60, 90):
            b = QPushButton(f"{mins}")
            b.setObjectName("SegBtn")
            b.setStyleSheet("padding: 4px 10px;")
            b.setToolTip(f"{mins} 分钟")
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.clicked.connect(lambda _c=False, m=mins: self._apply_sit_interval(m))
            stl.addWidget(b)
            self._preset_btns[mins] = b
        row_pre.addWidget(seg_track)

        unit_lbl = QLabel("min")
        unit_lbl.setObjectName("MutedText")
        row_pre.addWidget(unit_lbl)
        cl.addLayout(row_pre)

        cl.addWidget(_make_hairline())

        # Row 2: 3 Borderless Hairline-Separated Parameter Columns
        cols_row = QHBoxLayout()
        cols_row.setContentsMargins(0, 2, 0, 2)
        cols_row.setSpacing(10)

        self.sit_stepper = StepperControl(1, 240, 30, step=5, suffix="m", theme=self._theme)
        self.sit_stepper.setToolTip("自定义久坐时长（分钟）")
        self.sit_stepper.valueChanged.connect(self._apply_sit_interval)

        self.break_stepper = StepperControl(1, 30, 3, step=1, suffix="m", theme=self._theme)
        self.break_stepper.setToolTip("单次休息时长（分钟）")
        self.break_stepper.valueChanged.connect(self.scheduler.set_break_duration)

        self.snooze_stepper = StepperControl(1, 30, 5, step=1, suffix="m", theme=self._theme)
        self.snooze_stepper.setToolTip("稍后推迟时长（分钟）")
        self.snooze_stepper.valueChanged.connect(self._on_snooze_changed)

        self._all_steppers.extend([self.sit_stepper, self.break_stepper, self.snooze_stepper])
        self._borderless_steppers.extend(
            [self.sit_stepper, self.break_stepper, self.snooze_stepper]
        )

        col_specs: list[tuple[IconName, str, StepperControl, str]] = [
            ("timer", "专注", self.sit_stepper, "自定义久坐时长（分钟）"),
            ("coffee", "休息", self.break_stepper, "单次休息时长（分钟）"),
            ("clock", "推迟", self.snooze_stepper, "稍后推迟时长（分钟）"),
        ]
        for idx_col, (ic_name, col_lbl, stepper, tip) in enumerate(col_specs):
            col_w = QWidget()
            col_w.setToolTip(tip)
            c_lay = QHBoxLayout(col_w)
            c_lay.setContentsMargins(6, 0, 6, 0)
            c_lay.setSpacing(5)
            c_ic = QLabel()
            c_ic.setFixedSize(13, 13)
            self._timer_col_icons.append((c_ic, ic_name))
            c_txt = QLabel(col_lbl)
            c_txt.setObjectName("TileLabel")
            c_lay.addWidget(c_ic)
            c_lay.addWidget(c_txt)
            c_lay.addStretch(1)
            c_lay.addWidget(stepper)
            cols_row.addWidget(col_w, 1)
            if idx_col < len(col_specs) - 1:
                cols_row.addWidget(_make_vdivider(22))
        cl.addLayout(cols_row)

        cl.addWidget(_make_hairline())

        # Row 3: Auto-restart toggle + Exercise shortcut + Bell preview icon
        row_bot = QHBoxLayout()
        row_bot.setSpacing(10)
        self.auto_restart_sw = ToggleSwitch(True, self._theme)
        self.auto_restart_sw.setToolTip("休息结束后自动开启下一轮计时")
        self.auto_restart_sw.toggled.connect(self._on_auto_restart_toggled)
        self._all_toggles.append(self.auto_restart_sw)
        row_bot.addWidget(self.auto_restart_sw)

        ar_lbl = QLabel("自动续计")
        ar_lbl.setObjectName("RowTitle")
        ar_lbl.setToolTip("休息结束后自动开启下一轮计时")
        row_bot.addWidget(ar_lbl)
        row_bot.addStretch(1)

        self.btn_goto_exercise = QPushButton(" 跟练")
        self.btn_goto_exercise.setObjectName("TintedBtn")
        self.btn_goto_exercise.setFixedHeight(32)
        self.btn_goto_exercise.setStyleSheet("padding: 4px 12px;")
        self.btn_goto_exercise.setIconSize(QSize(13, 13))
        self.btn_goto_exercise.setToolTip("原地活血操")
        self.btn_goto_exercise.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_goto_exercise.clicked.connect(lambda: self._switch_page(1))
        row_bot.addWidget(self.btn_goto_exercise)

        self.preview_btn = QPushButton()
        self.preview_btn.setObjectName("GhostBtn")
        self.preview_btn.setFixedSize(32, 32)
        self.preview_btn.setStyleSheet("padding: 0;")
        self.preview_btn.setIconSize(QSize(14, 14))
        self.preview_btn.setToolTip("试看提醒")
        self.preview_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.preview_btn.clicked.connect(self.scheduler.trigger_stand_test)
        row_bot.addWidget(self.preview_btn)
        cl.addLayout(row_bot)

        cl.addWidget(_make_hairline())

        # Row 4: Automatic OS away-rest linkage toggle + borderless threshold stepper
        row_away = QHBoxLayout()
        row_away.setSpacing(10)
        self.auto_away_sw = ToggleSwitch(True, self._theme)
        self.auto_away_sw.setToolTip("无操作或锁屏时自动联动休息")
        self.auto_away_sw.toggled.connect(self.scheduler.set_auto_away_rest)
        self._all_toggles.append(self.auto_away_sw)
        row_away.addWidget(self.auto_away_sw)

        aw_lbl = QLabel("离席暂停")
        aw_lbl.setObjectName("RowTitle")
        aw_lbl.setToolTip("无操作或锁屏时自动联动休息")
        row_away.addWidget(aw_lbl)
        row_away.addStretch(1)

        self.away_idle_stepper = StepperControl(
            1, 30, 2, step=1, suffix="m", theme=self._theme
        )
        self.away_idle_stepper.setToolTip("无操作自动判定时长（分钟）")
        self.away_idle_stepper.valueChanged.connect(
            self.scheduler.set_away_idle_minutes
        )
        self._all_steppers.append(self.away_idle_stepper)
        self._borderless_steppers.append(self.away_idle_stepper)
        row_away.addWidget(self.away_idle_stepper)
        cl.addLayout(row_away)

        lay.addWidget(cfg)
        lay.addStretch(1)
        return page

    def _on_break_action_clicked(self) -> None:
        if self.scheduler.phase == "exercising":
            self.scheduler.finish_exercise_early()
        elif self.scheduler.phase == "breaking":
            self.scheduler.finish_break_early()
        elif self.scheduler.phase == "away_resting":
            self.scheduler.notify_user_returned(force=True)
        else:
            self.scheduler.start_break()

    def _apply_sit_interval(self, minutes: int) -> None:
        self.scheduler.set_sit_interval(minutes)
        self.scheduler.reset_sit_timer()

    def _on_snooze_changed(self, val: int) -> None:
        self.state.settings.snooze_minutes = val
        self.state.save()

    def _on_auto_restart_toggled(self, checked: bool) -> None:
        self.state.settings.auto_restart_after_break = checked
        self.state.save()

    # ------------------------------------------------------------------
    # Page 1: Multi-Event Memo Feed (Command Bar + Clean Cards)
    # ------------------------------------------------------------------
    def _build_memo_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # Command-Bar Style Quick Capture Card
        qbox = QFrame()
        qbox.setObjectName("Card")
        ql = QVBoxLayout(qbox)
        ql.setContentsMargins(14, 13, 14, 12)
        ql.setSpacing(10)

        in_row = QHBoxLayout()
        in_row.setSpacing(8)
        self.quick_title_edit = QLineEdit()
        self.quick_title_edit.setPlaceholderText("速记待办，按 Enter 添加")
        self.quick_title_edit.returnPressed.connect(self._on_quick_add)
        in_row.addWidget(self.quick_title_edit, 1)

        self.quick_mode_combo = QComboBox()
        self.quick_mode_combo.setMinimumWidth(92)
        self.quick_mode_combo.addItem("备忘", ("note", 0))
        self.quick_mode_combo.addItem("10m", ("countdown", 10))
        self.quick_mode_combo.addItem("30m", ("countdown", 30))
        self.quick_mode_combo.addItem("60m", ("countdown", 60))
        self.quick_mode_combo.addItem("每 45m", ("interval", 45))
        in_row.addWidget(self.quick_mode_combo)

        self._quick_add_btn = QPushButton()
        self._quick_add_btn.setObjectName("PrimaryBtn")
        self._quick_add_btn.setFixedSize(36, 36)
        self._quick_add_btn.setStyleSheet("padding: 0;")
        self._quick_add_btn.setIconSize(QSize(15, 15))
        self._quick_add_btn.setToolTip("添加")
        self._quick_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._quick_add_btn.clicked.connect(self._on_quick_add)
        in_row.addWidget(self._quick_add_btn)
        ql.addLayout(in_row)

        tpl_row = QHBoxLayout()
        tpl_row.setSpacing(6)
        self._tpl_icon = QLabel()
        self._tpl_icon.setFixedSize(14, 14)
        self._tpl_icon.setToolTip("快速模板")
        tpl_row.addWidget(self._tpl_icon)

        templates: list[tuple[str, str, EventCategory, EventKind, str, int, bool]] = [
            ("喝水 · 45m", "喝一大口温水", "健康", "interval", "", 45, False),
            ("护眼 · 60m", "远眺窗外放松眼睛", "健康", "interval", "", 60, False),
            ("午饭 · 11:50", "准备吃午饭休息", "生活", "daily", "11:50", 0, True),
            ("日报 · 17:50", "整理今日工作写日报", "工作", "daily", "17:50", 0, True),
        ]
        for label, t_title, c, k, ts, m, w in templates:
            col = CATEGORY_COLORS.get(c, "#10B981")
            chip = QPushButton(f" {label}")
            chip.setObjectName("ChipBtn")
            chip.setIcon(make_dot_icon(col, 7))
            chip.setIconSize(QSize(7, 7))
            chip.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            chip.setToolTip(f"一键添加：{t_title}")
            chip.setProperty("catColor", col)
            chip.clicked.connect(
                lambda _x=False, tt=t_title, cc=c, kk=k, tts=ts, mm=m, ww=w: self._add_template(
                    tt, cc, kk, tts, mm, ww
                )
            )
            tpl_row.addWidget(chip)
        tpl_row.addStretch(1)
        ql.addLayout(tpl_row)
        lay.addWidget(qbox)

        # Recessed Segmented Filter Bar
        frow = QHBoxLayout()
        frow.setSpacing(8)

        filter_track = QFrame()
        filter_track.setObjectName("SegmentedTrack")
        ftl = QHBoxLayout(filter_track)
        ftl.setContentsMargins(3, 3, 3, 3)
        ftl.setSpacing(3)

        self._filter_btns: dict[str, QPushButton] = {}
        for key, lbl in [
            ("all", "全部"),
            ("active", "提醒"),
            ("notes", "备忘"),
            ("done", "完成"),
        ]:
            fb = QPushButton(lbl)
            fb.setObjectName("FilterBtn")
            fb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            fb.clicked.connect(lambda _c=False, k=key: self._set_memo_filter(k))
            ftl.addWidget(fb)
            self._filter_btns[key] = fb
        frow.addWidget(filter_track)
        frow.addStretch(1)

        self.memo_count_label = QLabel("")
        self.memo_count_label.setObjectName("MutedText")
        frow.addWidget(self.memo_count_label)
        lay.addLayout(frow)

        # Scroll List
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.events_container = QWidget()
        self.events_container.setObjectName("EventsContainer")
        self.events_layout = QVBoxLayout(self.events_container)
        self.events_layout.setContentsMargins(0, 0, 2, 4)
        self.events_layout.setSpacing(8)
        self.events_layout.addStretch(1)
        scroll.setWidget(self.events_container)
        lay.addWidget(scroll, 1)

        return page

    def _on_quick_add(self) -> None:
        title = self.quick_title_edit.text().strip()
        if not title:
            return
        kind, mins = self.quick_mode_combo.currentData()
        self.scheduler.add_event(
            MemoEvent(title=title, kind=kind, category="工作", interval_minutes=mins or 30)
        )
        self.quick_title_edit.clear()

    def _add_template(
        self,
        title: str,
        category: EventCategory,
        kind: EventKind,
        time_str: str,
        mins: int,
        workdays: bool,
    ) -> None:
        self.scheduler.add_event(
            MemoEvent(
                title=title,
                category=category,
                kind=kind,
                time_str=time_str,
                interval_minutes=mins or 30,
                workdays_only=workdays,
            )
        )

    def _on_open_new_event_dialog(self) -> None:
        dlg = EventEditorDialog(theme=self._theme, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.scheduler.add_event(dlg.build_event())

    def _on_edit_event(self, ev: MemoEvent) -> None:
        dlg = EventEditorDialog(existing=ev, theme=self._theme, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.scheduler.update_event(dlg.build_event())

    def _set_memo_filter(self, key: str) -> None:
        self._memo_filter = key
        self._rebuild_event_cards()

    def _rebuild_event_cards(self) -> None:
        for k, btn in self._filter_btns.items():
            btn.setProperty("active", k == self._memo_filter)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        while self.events_layout.count() > 1:
            item = self.events_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        filtered: list[MemoEvent] = []
        for ev in self.state.events:
            if self._memo_filter == "active":
                if ev.kind != "note" and not ev.completed:
                    filtered.append(ev)
            elif self._memo_filter == "notes":
                if ev.kind == "note" and not ev.completed:
                    filtered.append(ev)
            elif self._memo_filter == "done":
                if ev.completed:
                    filtered.append(ev)
            else:
                filtered.append(ev)

        self.memo_count_label.setText(str(len(filtered)))
        self.memo_count_label.setToolTip(f"共 {len(filtered)} 项")

        if not filtered:
            self.events_layout.insertWidget(0, self._build_empty_state())
            return

        now = datetime.now()
        for idx, ev in enumerate(filtered):
            self.events_layout.insertWidget(idx, self._create_event_row(ev, now))

    def _build_empty_state(self) -> QFrame:
        t = get_tokens(self._theme)
        box = QFrame()
        box.setObjectName("EmptyCard")
        vl = QVBoxLayout(box)
        vl.setContentsMargins(24, 48, 24, 48)
        vl.setSpacing(12)
        vl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        emblem = QFrame()
        emblem.setObjectName("EmptyEmblem")
        emblem.setFixedSize(48, 48)
        el = QVBoxLayout(emblem)
        el.setContentsMargins(0, 0, 0, 0)
        ic = QLabel()
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(make_icon("sparkles", t["accent"], 20, 1.8).pixmap(20, 20))
        el.addWidget(ic)
        vl.addWidget(emblem, alignment=Qt.AlignmentFlag.AlignCenter)

        et = QLabel("暂无备忘")
        et.setObjectName("EmptyTitle")
        et.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vl.addWidget(et)

        self._empty_add_btn = QPushButton(" 新建")
        self._empty_add_btn.setObjectName("TintedBtn")
        self._empty_add_btn.setIcon(make_icon("plus", t["accent"], 13, 2.2))
        self._empty_add_btn.setIconSize(QSize(13, 13))
        self._empty_add_btn.setFixedHeight(32)
        self._empty_add_btn.setStyleSheet("padding: 4px 14px;")
        self._empty_add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._empty_add_btn.clicked.connect(self._on_open_new_event_dialog)
        vl.addWidget(self._empty_add_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        return box

    def _create_event_row(self, ev: MemoEvent, now: datetime) -> QFrame:
        t = get_tokens(self._theme)
        row = QFrame()
        row.setObjectName("EventRow")
        hl = QHBoxLayout(row)
        hl.setContentsMargins(14, 11, 12, 11)
        hl.setSpacing(11)

        done_cb = RoundCheckBox("", ev.completed, self._theme)
        done_cb.toggled.connect(
            lambda checked, eid=ev.id: self.scheduler.toggle_event_completed(eid, checked)
        )
        hl.addWidget(done_cb)

        info = QVBoxLayout()
        info.setSpacing(5)

        title_lbl = QLabel(ev.title)
        title_lbl.setObjectName("RowTitleDone" if ev.completed else "RowTitle")
        info.addWidget(title_lbl)

        # Metadata row: Category tinted pill + Schedule summary + Countdown badge + Note
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(7)

        col = CATEGORY_COLORS.get(ev.category, t["accent"])
        cat_pill = QLabel(ev.category)
        cat_bg = hex_to_rgba(col, 0.16 if self._theme == "dark" else 0.12)
        cat_pill.setStyleSheet(
            f"background-color: {cat_bg}; color: {col}; border-radius: 6px; "
            f"padding: 1px 7px; font-size: 11px; font-weight: 600;"
        )
        meta_row.addWidget(cat_pill)

        sched_lbl = QLabel(ev.schedule_summary())
        sched_lbl.setObjectName("RowSub")
        meta_row.addWidget(sched_lbl)

        if ev.kind != "note" and not ev.completed:
            if not ev.enabled:
                p_pill = QLabel("已暂停")
                p_pill.setStyleSheet(
                    f"background-color: {t['track_bg']}; color: {t['text_muted']}; "
                    f"border-radius: 6px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
                )
                meta_row.addWidget(p_pill)
            else:
                dt = ev.next_trigger_dt()
                if dt is not None:
                    diff = int((dt - now).total_seconds())
                    if diff > 0:
                        if diff < 3600:
                            due_txt = f"约 {max(1, diff // 60)} 分钟后"
                        elif dt.date() == now.date():
                            due_txt = f"今天 {dt.strftime('%H:%M')}"
                        else:
                            due_txt = dt.strftime("%m-%d %H:%M")
                        due_pill = QLabel(due_txt)
                        due_pill.setStyleSheet(
                            f"background-color: {t['accent_soft']}; color: {t['accent']}; "
                            f"border-radius: 6px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
                        )
                        meta_row.addWidget(due_pill)

        meta_row.addStretch(1)
        info.addLayout(meta_row)

        if ev.note:
            note_short = ev.note.replace("\n", " ").strip()
            note_lbl = QLabel(note_short)
            note_lbl.setObjectName("RowSub")
            note_lbl.setWordWrap(True)
            info.addWidget(note_lbl)

        hl.addLayout(info, 1)

        if ev.kind != "note" and not ev.completed:
            sw = ToggleSwitch(ev.enabled, self._theme)
            sw.toggled.connect(
                lambda checked, eid=ev.id: self.scheduler.toggle_event_enabled(eid, checked)
            )
            hl.addWidget(sw)

        edit_btn = QPushButton()
        edit_btn.setObjectName("IconBtn")
        edit_btn.setFixedSize(30, 30)
        edit_btn.setIcon(make_icon("edit", t["icon_muted"], 15))
        edit_btn.setIconSize(QSize(15, 15))
        edit_btn.setToolTip("编辑")
        edit_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        edit_btn.clicked.connect(lambda _c=False, e=ev: self._on_edit_event(e))
        hl.addWidget(edit_btn)

        del_btn = QPushButton()
        del_btn.setObjectName("DangerIconBtn")
        del_btn.setFixedSize(30, 30)
        del_btn.setIcon(make_icon("trash", t["icon_muted"], 15))
        del_btn.setIconSize(QSize(15, 15))
        del_btn.setToolTip("删除")
        del_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        del_btn.clicked.connect(lambda _c=False, eid=ev.id: self.scheduler.delete_event(eid))
        hl.addWidget(del_btn)

        return row

    # ------------------------------------------------------------------
    # Page 3: Appearance & System Settings (Ultra-Clean Minimalist Rows)
    # ------------------------------------------------------------------
    def _build_settings_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        page.setObjectName("EventsContainer")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 8, 12)
        lay.setSpacing(14)

        # Card 1: Theme + Pet Style Visual Picker
        style_card = QFrame()
        style_card.setObjectName("Card")
        scl = QVBoxLayout(style_card)
        scl.setContentsMargins(18, 16, 18, 16)
        scl.setSpacing(14)

        # Theme Switcher Row (zero subtitle!)
        th_row = QHBoxLayout()
        th_t = QLabel("外观")
        th_t.setObjectName("RowTitle")
        th_t.setToolTip("切换浅色陶瓷 / 深邃曜石主题")
        th_row.addWidget(th_t)
        th_row.addStretch(1)

        th_track = QFrame()
        th_track.setObjectName("SegmentedTrack")
        ttl = QHBoxLayout(th_track)
        ttl.setContentsMargins(3, 3, 3, 3)
        ttl.setSpacing(3)
        self._theme_seg_btns: dict[str, QPushButton] = {}
        for mode, lbl, tip in [
            ("light", "浅色", "浅色陶瓷主题"),
            ("dark", "深色", "深邃曜石主题"),
        ]:
            tb = QPushButton(lbl)
            tb.setObjectName("SegBtn")
            tb.setToolTip(tip)
            tb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            tb.clicked.connect(lambda _c=False, m=mode: self._set_theme(m))
            ttl.addWidget(tb)
            self._theme_seg_btns[mode] = tb
        th_row.addWidget(th_track)
        scl.addLayout(th_row)

        scl.addWidget(_make_hairline())

        slbl_row = QHBoxLayout()
        slbl = QLabel("伙伴")
        slbl.setObjectName("RowTitle")
        slbl_row.addWidget(slbl)
        slbl_row.addStretch(1)
        self.btn_open_avatar_studio = QPushButton(" 形象工坊")
        self.btn_open_avatar_studio.setObjectName("GhostBtn")
        self.btn_open_avatar_studio.setFixedHeight(30)
        self.btn_open_avatar_studio.setStyleSheet("padding: 4px 12px; font-size: 12px;")
        self.btn_open_avatar_studio.setIcon(
            make_icon("sparkles", get_tokens(self._theme)["accent"], 13, 2.0)
        )
        self.btn_open_avatar_studio.setIconSize(QSize(13, 13))
        self.btn_open_avatar_studio.setToolTip("支持任意照片智能去背、贴纸/亚克力立牌包装与 2.5D 活体动效")
        self.btn_open_avatar_studio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_open_avatar_studio.clicked.connect(self.open_custom_avatar_studio)
        slbl_row.addWidget(self.btn_open_avatar_studio)
        scl.addLayout(slbl_row)

        cards_grid = QGridLayout()
        cards_grid.setContentsMargins(0, 0, 0, 0)
        cards_grid.setSpacing(8)
        for col_idx in range(4):
            cards_grid.setColumnStretch(col_idx, 1)
        self._style_cards: dict[str, QPushButton] = {}
        self._style_checks: dict[str, QLabel] = {}
        style_card_specs: list[tuple[str, str, str]] = [
            (k, get_pet_spec(k).name, get_pet_spec(k).subtitle)
            for k in BUILTIN_PET_STYLES
        ] + [("custom", "自定义", "抠图 · 活体工坊")]

        for idx, (key, name, desc) in enumerate(style_card_specs):
            btn = QPushButton()
            btn.setObjectName("StyleCard")
            btn.setToolTip(desc)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setMinimumHeight(92)
            bl = QVBoxLayout(btn)
            bl.setContentsMargins(7, 7, 7, 9)
            bl.setSpacing(2)

            top_badge = QHBoxLayout()
            top_badge.setContentsMargins(0, 0, 0, 0)
            top_badge.addStretch(1)
            chk = QLabel()
            chk.setFixedSize(16, 16)
            chk.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            top_badge.addWidget(chk)
            bl.addLayout(top_badge)
            self._style_checks[key] = chk

            thumb = QLabel()
            thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumb.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            if key in BUILTIN_PET_STYLES:
                thumb.setPixmap(make_style_preview_pixmap(key, 48))
            else:
                self._custom_skin_thumb = thumb
                thumb.setPixmap(make_icon("image", "#8891A5", 26, 1.5).pixmap(26, 26))
            thumb.setFixedHeight(50)
            bl.addWidget(thumb)

            t1 = QLabel(name)
            t1.setObjectName("StyleTitle")
            t1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t1.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            bl.addWidget(t1)

            if key == "custom":
                btn.clicked.connect(self._on_custom_card_clicked)
            else:
                btn.clicked.connect(lambda _c=False, k=key: self._on_select_style(k))
            cards_grid.addWidget(btn, idx // 4, idx % 4)
            self._style_cards[key] = btn
        scl.addLayout(cards_grid)
        lay.addWidget(style_card)

        # Card 2: Display & Interaction Settings (single clean line per row!)
        disp_card = QFrame()
        disp_card.setObjectName("Card")
        dl = QVBoxLayout(disp_card)
        dl.setContentsMargins(18, 14, 18, 14)
        dl.setSpacing(12)

        r_name = QHBoxLayout()
        r_name.setSpacing(12)
        n_lbl = QLabel("昵称")
        n_lbl.setObjectName("RowTitle")
        n_lbl.setMinimumWidth(46)
        r_name.addWidget(n_lbl)
        self.name_edit = QLineEdit()
        self.name_edit.setMaximumWidth(190)
        self.name_edit.setToolTip("桌宠昵称")
        self.name_edit.editingFinished.connect(self._on_name_changed)
        r_name.addWidget(self.name_edit)
        r_name.addStretch(1)
        self.pos_btn = QPushButton()
        self.pos_btn.setObjectName("GhostBtn")
        self.pos_btn.setFixedSize(32, 32)
        self.pos_btn.setStyleSheet("padding: 0;")
        self.pos_btn.setIconSize(QSize(14, 14))
        self.pos_btn.setToolTip("重置位置到右下角")
        self.pos_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.pos_btn.clicked.connect(self.reset_pet_pos_requested.emit)
        r_name.addWidget(self.pos_btn)
        dl.addLayout(r_name)

        dl.addWidget(_make_hairline())

        r_sc = QHBoxLayout()
        r_sc.setSpacing(12)
        sc_lbl = QLabel("尺寸")
        sc_lbl.setObjectName("RowTitle")
        sc_lbl.setMinimumWidth(46)
        sc_lbl.setToolTip("桌宠显示尺寸")
        r_sc.addWidget(sc_lbl)
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(75, 160)
        self.scale_val_lbl = QLabel("100%")
        self.scale_val_lbl.setObjectName("ValuePill")
        self.scale_val_lbl.setMinimumWidth(46)
        self.scale_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        r_sc.addWidget(self.scale_slider, 1)
        r_sc.addWidget(self.scale_val_lbl)
        dl.addLayout(r_sc)

        dl.addWidget(_make_hairline())

        r_op = QHBoxLayout()
        r_op.setSpacing(12)
        op_lbl = QLabel("透明")
        op_lbl.setObjectName("RowTitle")
        op_lbl.setMinimumWidth(46)
        op_lbl.setToolTip("桌宠不透明度")
        r_op.addWidget(op_lbl)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(50, 100)
        self.opacity_val_lbl = QLabel("100%")
        self.opacity_val_lbl.setObjectName("ValuePill")
        self.opacity_val_lbl.setMinimumWidth(46)
        self.opacity_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        r_op.addWidget(self.opacity_slider, 1)
        r_op.addWidget(self.opacity_val_lbl)
        dl.addLayout(r_op)

        dl.addWidget(_make_hairline())
        self.on_top_sw = self._add_toggle_row(
            dl, "置顶", "始终悬浮在其他窗口上方", self._on_top_toggled
        )
        dl.addWidget(_make_hairline())

        dock_row = QHBoxLayout()
        dock_t = QLabel("导航栏")
        dock_t.setObjectName("RowTitle")
        dock_t.setToolTip("悬浮在桌宠下方的底部快捷时钟条")
        dock_row.addWidget(dock_t)
        dock_row.addStretch(1)

        dock_track = QFrame()
        dock_track.setObjectName("SegmentedTrack")
        dtl = QHBoxLayout(dock_track)
        dtl.setContentsMargins(3, 3, 3, 3)
        dtl.setSpacing(3)
        self._dock_mode_btns: dict[str, QPushButton] = {}
        for dm_key, dm_lbl in [("always", "常显"), ("hover", "悬停"), ("hidden", "隐藏")]:
            db = QPushButton(dm_lbl)
            db.setObjectName("SegBtn")
            db.setToolTip(f"导航栏：{dm_lbl}")
            db.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            db.clicked.connect(lambda _c=False, k=dm_key: self._on_dock_mode_selected(k))
            dtl.addWidget(db)
            self._dock_mode_btns[dm_key] = db
        dock_row.addWidget(dock_track)
        dl.addLayout(dock_row)

        dl.addWidget(_make_hairline())
        self.roam_sw = self._add_toggle_row(
            dl, "自由漫步", "允许自主散步与玩耍动作", self._on_roam_toggled
        )
        lay.addWidget(disp_card)

        # Card 3: Sound & Voice & System Settings (single clean line per row!)
        sys_card = QFrame()
        sys_card.setObjectName("Card")
        syl = QVBoxLayout(sys_card)
        syl.setContentsMargins(18, 14, 18, 14)
        syl.setSpacing(12)

        self.sound_sw = self._add_toggle_row(
            syl,
            "提示音",
            "久坐、备忘、休息及气泡弹窗时播放可爱提示音",
            self._on_sound_toggled,
        )
        syl.addWidget(_make_hairline())

        snd_style_row = QHBoxLayout()
        snd_style_t = QLabel("音色")
        snd_style_t.setObjectName("RowTitle")
        snd_style_t.setToolTip("提醒音效风格（点击切换并立即试听）")
        snd_style_row.addWidget(snd_style_t)
        snd_style_row.addStretch(1)

        snd_track = QFrame()
        snd_track.setObjectName("SegmentedTrack")
        snd_tl = QHBoxLayout(snd_track)
        snd_tl.setContentsMargins(3, 3, 3, 3)
        snd_tl.setSpacing(3)
        self._sound_style_btns: dict[str, QPushButton] = {}
        for st_key, st_label, st_desc in SOUND_STYLE_OPTIONS:
            short_lbl = self._SOUND_SHORT_LABELS.get(st_key, st_label)
            sb = QPushButton(short_lbl)
            sb.setObjectName("SegBtn")
            sb.setToolTip(f"{st_label}：{st_desc}")
            sb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            sb.clicked.connect(lambda _c=False, k=st_key: self._on_select_sound_style(k))
            snd_tl.addWidget(sb)
            self._sound_style_btns[st_key] = sb
        snd_style_row.addWidget(snd_track)
        syl.addLayout(snd_style_row)

        syl.addWidget(_make_hairline())

        aud_row = QHBoxLayout()
        aud_row.setSpacing(6)
        aud_lbl = QLabel("试听")
        aud_lbl.setObjectName("RowTitle")
        aud_lbl.setToolTip("快捷试听各类提醒音效")
        aud_row.addWidget(aud_lbl)
        aud_row.addStretch(1)
        self._audition_btns = []
        for ic_name, tip, slot in [
            (
                "timer",
                "试听久坐提醒",
                lambda: play_stand_alert(
                    self.state.settings.sound_volume,
                    style=self.state.settings.reminder_sound_style,
                ),
            ),
            (
                "memo",
                "试听备忘提醒",
                lambda: play_memo_alert(
                    self.state.settings.sound_volume,
                    style=self.state.settings.reminder_sound_style,
                    category="健康",
                ),
            ),
            (
                "sparkles",
                "试听气泡轻音",
                lambda: play_popup_chime(
                    self.state.settings.sound_volume * 0.85,
                    style=self.state.settings.reminder_sound_style,
                    force=True,
                ),
            ),
            (
                "coffee",
                "试听休息完成",
                lambda: play_break_done(
                    self.state.settings.sound_volume,
                    style=self.state.settings.reminder_sound_style,
                ),
            ),
        ]:
            chip = QPushButton()
            chip.setObjectName("GhostBtn")
            chip.setFixedSize(32, 32)
            chip.setStyleSheet("padding: 0;")
            chip.setIconSize(QSize(14, 14))
            chip.setToolTip(tip)
            chip.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            chip.clicked.connect(slot)
            aud_row.addWidget(chip)
            self._audition_btns.append((chip, ic_name))
        syl.addLayout(aud_row)

        syl.addWidget(_make_hairline())
        self.ex_sound_sw = self._add_toggle_row(
            syl, "节拍音", "跟练动作切换、闭眼/睁眼节拍音", self._on_ex_sound_toggled
        )
        syl.addWidget(_make_hairline())
        self.ex_voice_sw = self._add_toggle_row(
            syl, "语音引导", "动作引导与睁眼闭眼中文语音", self._on_ex_voice_toggled
        )
        syl.addWidget(_make_hairline())

        r_vol = QHBoxLayout()
        r_vol.setSpacing(10)
        v_lbl = QLabel("音量")
        v_lbl.setObjectName("RowTitle")
        v_lbl.setMinimumWidth(46)
        v_lbl.setToolTip("提示音与语音音量")
        r_vol.addWidget(v_lbl)
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(15, 100)
        self.vol_val_lbl = QLabel("75%")
        self.vol_val_lbl.setObjectName("ValuePill")
        self.vol_val_lbl.setMinimumWidth(46)
        self.vol_val_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        r_vol.addWidget(self.vol_slider, 1)
        r_vol.addWidget(self.vol_val_lbl)

        self.test_snd_btn = QPushButton()
        self.test_snd_btn.setObjectName("GhostBtn")
        self.test_snd_btn.setFixedSize(32, 32)
        self.test_snd_btn.setStyleSheet("padding: 0;")
        self.test_snd_btn.setIconSize(QSize(14, 14))
        self.test_snd_btn.setToolTip("试听提示音")
        self.test_snd_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.test_snd_btn.clicked.connect(
            lambda: play_stand_alert(
                self.state.settings.sound_volume,
                style=self.state.settings.reminder_sound_style,
            )
        )
        r_vol.addWidget(self.test_snd_btn)

        self.test_voice_btn = QPushButton()
        self.test_voice_btn.setObjectName("GhostBtn")
        self.test_voice_btn.setFixedSize(32, 32)
        self.test_voice_btn.setStyleSheet("padding: 0;")
        self.test_voice_btn.setIconSize(QSize(14, 14))
        self.test_voice_btn.setToolTip("试听语音引导")
        self.test_voice_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.test_voice_btn.clicked.connect(
            lambda: speak_sample(self.state.settings.sound_volume)
        )
        r_vol.addWidget(self.test_voice_btn)
        syl.addLayout(r_vol)

        syl.addWidget(_make_hairline())
        self.autostart_sw = self._add_toggle_row(
            syl, "开机自启", "登录 Windows 后自动启动", self._on_autostart_toggled
        )
        self.autostart_sw.setChecked(is_autostart_enabled())
        lay.addWidget(sys_card)

        lay.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def _add_toggle_row(
        self, parent_lay: QVBoxLayout, title: str, tooltip: str, slot
    ) -> ToggleSwitch:
        row = QHBoxLayout()
        row.setSpacing(12)
        t = QLabel(title)
        t.setObjectName("RowTitle")
        t.setToolTip(tooltip)
        row.addWidget(t)
        row.addStretch(1)
        sw = ToggleSwitch(False, self._theme)
        sw.setToolTip(tooltip)
        sw.toggled.connect(slot)
        self._all_toggles.append(sw)
        row.addWidget(sw)
        parent_lay.addLayout(row)
        return sw

    def _on_select_style(self, key: str) -> None:
        if (
            self.state.settings.pet_name in DEFAULT_PET_NAMES
            and key in PET_SPECIES
        ):
            self.state.settings.pet_name = get_pet_spec(key).name
        self.state.settings.pet_style = key
        self.state.save()
        self.pet_settings_changed.emit()
        self._refresh_sidebar()
        self._refresh_settings_widgets()
        self.exercise_studio.refresh()

    def _on_custom_card_clicked(self) -> None:
        s = self.state.settings
        if s.custom_skin_path and Path(s.custom_skin_path).exists() and s.pet_style != "custom":
            self._on_select_style("custom")
        else:
            self.open_custom_avatar_studio()

    def open_custom_avatar_studio(self) -> None:
        dlg = CustomAvatarDialog(self.state, theme=self._theme, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.pet_settings_changed.emit()
            self._refresh_sidebar()
            self._refresh_settings_widgets()
            self.exercise_studio.refresh()

    def _refresh_custom_skin_thumb(self) -> None:
        if not hasattr(self, "_custom_skin_thumb"):
            return
        s = self.state.settings
        t = get_tokens(self._theme)
        if s.custom_skin_path and Path(s.custom_skin_path).exists():
            self._custom_skin_thumb.setPixmap(
                make_style_preview_pixmap(
                    "custom",
                    52,
                    custom_path=s.custom_skin_path,
                    custom_config=custom_config_from_settings(s),
                )
            )
        else:
            self._custom_skin_thumb.setPixmap(
                make_icon("image", t["icon_muted"], 28, 1.5).pixmap(28, 28)
            )
        if hasattr(self, "btn_open_avatar_studio"):
            self.btn_open_avatar_studio.setIcon(make_icon("sparkles", t["accent"], 13, 2.0))

    def _on_name_changed(self) -> None:
        fallback = get_pet_spec(self.state.settings.pet_style).name
        name = self.name_edit.text().strip() or fallback
        self.state.settings.pet_name = name
        self.state.save()
        self._refresh_sidebar()

    def _on_scale_changed(self, val: int) -> None:
        self.scale_val_lbl.setText(f"{val}%")
        self.state.settings.pet_scale = val / 100.0
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_opacity_changed(self, val: int) -> None:
        self.opacity_val_lbl.setText(f"{val}%")
        self.state.settings.pet_opacity = val / 100.0
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_top_toggled(self, checked: bool) -> None:
        self.state.settings.always_on_top = checked
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_dock_mode_selected(self, mode: str) -> None:
        norm = mode if mode in ("always", "hover", "hidden") else "hover"
        self.state.settings.dock_mode = norm
        self.state.settings.show_clock_pill = norm == "always"
        self.state.save()
        self._refresh_settings_widgets()
        self.pet_settings_changed.emit()

    def _on_roam_toggled(self, checked: bool) -> None:
        self.state.settings.free_roam = checked
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_sound_toggled(self, checked: bool) -> None:
        self.state.settings.sound_enabled = checked
        self.state.save()
        if checked:
            play_popup_chime(
                self.state.settings.sound_volume * 0.8,
                style=self.state.settings.reminder_sound_style,
                force=True,
            )
        self.pet_settings_changed.emit()

    def _on_select_sound_style(self, style_key: str) -> None:
        self.state.settings.reminder_sound_style = style_key
        set_reminder_sound_style(style_key)
        self.state.save()
        self._refresh_settings_widgets()
        self.pet_settings_changed.emit()
        play_stand_alert(self.state.settings.sound_volume, style=style_key)

    def _on_ex_sound_toggled(self, checked: bool) -> None:
        self.state.settings.exercise_sound_enabled = checked
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_ex_voice_toggled(self, checked: bool) -> None:
        self.state.settings.exercise_voice_enabled = checked
        self.state.save()
        self.pet_settings_changed.emit()

    def _on_vol_changed(self, val: int) -> None:
        self.vol_val_lbl.setText(f"{val}%")
        self.state.settings.sound_volume = val / 100.0
        self.state.save()

    def _on_autostart_toggled(self, checked: bool) -> None:
        if not set_autostart_enabled(checked):
            QMessageBox.warning(self, "提示", "设置开机自启动失败，请检查权限。")
            self.autostart_sw.setChecked(is_autostart_enabled())

    # ------------------------------------------------------------------
    # Refresh Sync
    # ------------------------------------------------------------------
    def _refresh_all(self) -> None:
        self._refresh_sidebar()
        self._refresh_live_timer()
        self._refresh_timer_controls()
        self._rebuild_event_cards()
        self._refresh_settings_widgets()
        self.exercise_studio.refresh()

    def _refresh_sidebar(self) -> None:
        st = self.state.stats
        st.ensure_today()
        s = self.state.settings
        style = s.pet_style
        c_cfg = custom_config_from_settings(s)
        self.side_avatar.setPixmap(
            make_style_preview_pixmap(
                style if style in VALID_PET_STYLES else "juhuali_yise",
                38,
                custom_path=s.custom_skin_path,
                custom_config=c_cfg,
            )
        )
        self.setWindowIcon(make_chibi_icon(64, style, s.custom_skin_path, c_cfg))
        self.side_name.setText(self.state.settings.pet_name)
        self.stat_date_lbl.setText(datetime.now().strftime("%m/%d"))
        self.stat_stand_num.setText(str(st.stand_count))
        self.stand_progress_bar.set_progress(min(1.0, st.stand_count / 8.0))
        self.stat_exercise_lbl.setText(str(st.exercise_count))
        self.stat_exercise_lbl.setToolTip(
            f"微运动 {st.exercise_count} 项 · 活力 +{st.vitality_points}"
        )
        self.ex_vitality_pill.setText(f"{st.exercise_count} · +{st.vitality_points}")
        self.ex_vitality_pill.setToolTip(
            f"微运动 {st.exercise_count} 项 · 活力 +{st.vitality_points}"
        )
        self.stat_break_val.setText(f"{st.break_minutes}m")
        self.stat_break_val.setToolTip(f"累计休息 {st.break_minutes} 分钟")
        self.stat_memo_val.setText(str(st.memo_completed))
        self.stat_memo_val.setToolTip(f"完成备忘 {st.memo_completed} 项")

        pending_cnt = sum(1 for e in self.state.events if not e.completed)
        if pending_cnt > 0:
            self.memo_badge_lbl.setText(str(pending_cnt))
            self.memo_badge_lbl.show()
        else:
            self.memo_badge_lbl.hide()

    def _refresh_live_timer(self) -> None:
        t = get_tokens(self._theme)
        rem = self.scheduler.formatted_remaining()
        phase = self.scheduler.phase
        eta_dt = datetime.now() + timedelta(seconds=max(0, int(self.scheduler.remaining_seconds)))
        eta_str = eta_dt.strftime("%H:%M")

        if phase == "sitting":
            self.ring.set_state(
                self.scheduler.progress,
                rem,
                "",
                t["accent_light"],
                t["accent_cyan"],
                badge_text="专注",
                eta_text=eta_str,
            )
            self.ring.setToolTip(f"预计 {eta_str} 起身")
            self.side_status_dot.setStyleSheet(
                f"background-color: {t['accent_light']}; border-radius: 3px;"
            )
            self.side_status.setText(rem)
            self.side_status.setToolTip(f"专注 · {rem}")
            self.btn_toggle_pause.setText(" 暂停")
            self.btn_toggle_pause.setToolTip("暂停计时")
            self.btn_toggle_pause.setIcon(make_icon("pause", t["primary_btn_text"], 13))
            self.btn_toggle_pause.setEnabled(True)
            self.btn_break_now.setText(" 休息")
            self.btn_break_now.setToolTip("立即开始休息")
            self.btn_break_now.setIcon(make_icon("coffee", t["accent"], 13, 2.0))
        elif phase == "paused":
            self.ring.set_state(
                self.scheduler.progress,
                rem,
                "",
                "#94A3B8",
                "#64748B",
                badge_text="暂停",
                eta_text="—",
            )
            self.ring.setToolTip("计时已暂停，点击继续")
            self.side_status_dot.setStyleSheet("background-color: #94A3B8; border-radius: 3px;")
            self.side_status.setText(rem)
            self.side_status.setToolTip(f"已暂停 · {rem}")
            self.btn_toggle_pause.setText(" 继续")
            self.btn_toggle_pause.setToolTip("继续倒计时")
            self.btn_toggle_pause.setIcon(make_icon("play", t["primary_btn_text"], 13))
            self.btn_toggle_pause.setEnabled(True)
            self.btn_break_now.setText(" 休息")
            self.btn_break_now.setToolTip("立即开始休息")
            self.btn_break_now.setIcon(make_icon("coffee", t["accent"], 13, 2.0))
        elif phase == "exercising":
            cur_ex = self.scheduler.current_exercise()
            ex_name = cur_ex.name if cur_ex is not None else "活血操"
            cat_hex = (
                EXERCISE_CATEGORY_COLORS.get(cur_ex.category, t["accent"])
                if cur_ex is not None
                else t["accent"]
            )
            is_ex_paused = self.scheduler.exercise_paused
            is_prepping = self.scheduler.is_exercise_prepping()
            badge_ex = (
                "暂停"
                if is_ex_paused
                else ("准备" if is_prepping else "跟练")
            )
            self.ring.set_state(
                self.scheduler.progress,
                rem,
                "",
                "#94A3B8" if is_ex_paused else cat_hex,
                "#64748B" if is_ex_paused else t["accent_cyan"],
                badge_text=badge_ex,
                eta_text=ex_name,
            )
            self.ring.setToolTip(f"正在跟练：{ex_name}")
            self.side_status_dot.setStyleSheet(
                f"background-color: {'#94A3B8' if is_ex_paused else cat_hex}; border-radius: 3px;"
            )
            self.side_status.setText(rem)
            self.side_status.setToolTip(f"跟练 · {ex_name} · {rem}")
            self.btn_toggle_pause.setText(" 继续" if is_ex_paused else " 暂停")
            self.btn_toggle_pause.setToolTip("继续跟练" if is_ex_paused else "暂停跟练")
            self.btn_toggle_pause.setIcon(
                make_icon("play" if is_ex_paused else "pause", t["primary_btn_text"], 13)
            )
            self.btn_toggle_pause.setEnabled(True)
            self.btn_break_now.setText(" 结束")
            self.btn_break_now.setToolTip("结束跟练")
            self.btn_break_now.setIcon(make_icon("check", t["accent"], 13, 2.2))
        elif phase == "breaking":
            self.ring.set_state(
                self.scheduler.progress,
                rem,
                "",
                t["accent_light"],
                t["accent"],
                badge_text="休息",
                eta_text=eta_str,
            )
            self.ring.setToolTip(f"预计 {eta_str} 结束")
            self.side_status_dot.setStyleSheet(
                f"background-color: {t['accent_light']}; border-radius: 3px;"
            )
            self.side_status.setText(rem)
            self.side_status.setToolTip(f"休息中 · {rem}")
            self.btn_toggle_pause.setText(" 暂停")
            self.btn_toggle_pause.setToolTip("休息中不可暂停")
            self.btn_toggle_pause.setIcon(make_icon("pause", t["primary_btn_text"], 13))
            self.btn_toggle_pause.setEnabled(False)
            self.btn_break_now.setText(" 结束")
            self.btn_break_now.setToolTip("提前结束休息")
            self.btn_break_now.setIcon(make_icon("check", t["accent"], 13, 2.2))
        elif phase == "away_resting":
            break_goal = max(60, self.state.settings.break_duration_minutes * 60)
            eta_txt = (
                "已达休息时长 · 回来自动重置"
                if self.scheduler.away_elapsed_seconds >= break_goal
                else f"满 {self.state.settings.break_duration_minutes} 分钟将自动重置计时"
            )
            self.ring.set_state(
                self.scheduler.progress,
                rem,
                "",
                "#64748B",
                t["accent_cyan"],
                badge_text="陪休",
                eta_text=f"{self.state.settings.break_duration_minutes}m",
            )
            self.ring.setToolTip(eta_txt)
            self.side_status_dot.setStyleSheet("background-color: #64748B; border-radius: 3px;")
            self.side_status.setText(rem)
            self.side_status.setToolTip(f"离开自动陪休 · {rem}")
            self.btn_toggle_pause.setText(" 暂停")
            self.btn_toggle_pause.setToolTip("陪休中不可暂停")
            self.btn_toggle_pause.setIcon(make_icon("pause", t["primary_btn_text"], 13))
            self.btn_toggle_pause.setEnabled(False)
            self.btn_break_now.setText(" 结束")
            self.btn_break_now.setToolTip("结束陪休并继续计时")
            self.btn_break_now.setIcon(make_icon("play", t["accent"], 13, 2.0))
        else:
            self.ring.set_state(
                1.0,
                "00:00",
                "",
                t["danger"],
                "#E11D48",
                badge_text="起身",
                eta_text="—",
            )
            self.ring.setToolTip("伸个懒腰喝口温水吧")
            self.side_status_dot.setStyleSheet(
                f"background-color: {t['danger']}; border-radius: 3px;"
            )
            self.side_status.setText("起身")
            self.side_status.setToolTip("该起身活动了")
            self.btn_toggle_pause.setText(" 暂停")
            self.btn_toggle_pause.setToolTip("请先起身或休息")
            self.btn_toggle_pause.setIcon(make_icon("pause", t["primary_btn_text"], 13))
            self.btn_toggle_pause.setEnabled(False)
            self.btn_break_now.setText(" 休息")
            self.btn_break_now.setToolTip("立即开始休息")
            self.btn_break_now.setIcon(make_icon("coffee", t["accent"], 13, 2.0))

        upcoming = self.scheduler.next_upcoming_event()
        if upcoming:
            ev, dt = upcoming
            title_short = ev.title if len(ev.title) <= 10 else ev.title[:9] + "…"
            self.next_memo_btn.setText(f" {title_short} · {dt.strftime('%H:%M')}")
            self.next_memo_btn.setIcon(make_dot_icon(t["accent"], 7))
            self.next_memo_btn.setToolTip(f"下一提醒：{ev.title}（{dt.strftime('%H:%M')}）")
            self.next_memo_btn.show()
        else:
            self.next_memo_btn.hide()

    def _refresh_timer_controls(self) -> None:
        s = self.state.settings
        self.sit_stepper.setValue(s.sit_interval_minutes)
        self.break_stepper.setValue(s.break_duration_minutes)
        self.snooze_stepper.setValue(s.snooze_minutes)
        self.auto_restart_sw.setChecked(s.auto_restart_after_break)
        self.auto_away_sw.setChecked(s.auto_away_rest)
        self.away_idle_stepper.setValue(s.away_idle_minutes)
        self.away_idle_stepper.setEnabled(s.auto_away_rest)
        for mins, btn in self._preset_btns.items():
            btn.setProperty("active", mins == s.sit_interval_minutes)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _refresh_settings_widgets(self) -> None:
        s = self.state.settings
        t = get_tokens(self._theme)
        for k, btn in self._style_cards.items():
            active = k == s.pet_style
            btn.setProperty("active", active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            chk = self._style_checks[k]
            if active:
                chk.setStyleSheet(
                    f"background-color: {t['accent']}; border-radius: 8px;"
                )
                chk.setPixmap(make_icon("check", "#FFFFFF", 10, 2.6).pixmap(10, 10))
            else:
                chk.setStyleSheet("background: transparent;")
                chk.clear()
        self._refresh_custom_skin_thumb()

        self.name_edit.blockSignals(True)
        self.name_edit.setText(s.pet_name)
        self.name_edit.blockSignals(False)

        sc = int(round(s.pet_scale * 100))
        self.scale_slider.blockSignals(True)
        self.scale_slider.setValue(sc)
        self.scale_val_lbl.setText(f"{sc}%")
        self.scale_slider.blockSignals(False)

        op = int(round(s.pet_opacity * 100))
        self.opacity_slider.blockSignals(True)
        self.opacity_slider.setValue(op)
        self.opacity_val_lbl.setText(f"{op}%")
        self.opacity_slider.blockSignals(False)

        self.on_top_sw.setChecked(s.always_on_top)
        if hasattr(self, "_dock_mode_btns"):
            for dm_key, btn in self._dock_mode_btns.items():
                btn.setProperty("active", dm_key == s.dock_mode)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
        self.roam_sw.setChecked(s.free_roam)
        self.sound_sw.setChecked(s.sound_enabled)
        if hasattr(self, "_sound_style_btns"):
            for st_key, btn in self._sound_style_btns.items():
                btn.setProperty("active", st_key == s.reminder_sound_style)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
        self.ex_sound_sw.setChecked(s.exercise_sound_enabled)
        self.ex_voice_sw.setChecked(s.exercise_voice_enabled)

        vol = int(round(s.sound_volume * 100))
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_val_lbl.setText(f"{vol}%")
        self.vol_slider.blockSignals(False)

        self._refresh_sidebar()

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()
