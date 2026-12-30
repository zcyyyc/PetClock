"""Unified design tokens & theme-aware QSS generator (Porcelain Studio Light & Obsidian Linear Dark)."""

from __future__ import annotations

from typing import Any, Literal

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMenu

from .models import get_app_root

ThemeMode = Literal["light", "dark"]

UI_FONT_FAMILY = '"Segoe UI Variable Text", "Microsoft YaHei UI", "Segoe UI", sans-serif'
DISPLAY_FONT_FAMILY = '"Segoe UI Variable Display", "Segoe UI", "Microsoft YaHei UI", sans-serif'

THEME_TOKENS: dict[ThemeMode, dict[str, Any]] = {
    "light": {
        "shell_bg": "#F5F6F8",
        "shell_border": "#DFE3EA",
        "sidebar_bg": "#EFF1F5",
        "sidebar_border": "#E4E7EE",
        "card_bg": "#FFFFFF",
        "card_border": "#E6E9F0",
        "card_hover_border": "#CFD6E2",
        "subcard_bg": "#F8F9FB",
        "track_bg": "#ECEFF4",
        "input_bg": "#F8F9FB",
        "input_focus_bg": "#FFFFFF",
        "input_border": "#DFE4EC",
        "text_primary": "#111318",
        "text_secondary": "#4E5668",
        "text_muted": "#8891A5",
        "accent": "#0D9488",
        "accent_light": "#10B981",
        "accent_cyan": "#06B6D4",
        "accent_soft": "rgba(13, 148, 136, 0.11)",
        "accent_soft_hover": "rgba(13, 148, 136, 0.18)",
        "accent_border": "rgba(13, 148, 136, 0.28)",
        "primary_btn_bg": "#14171F",
        "primary_btn_hover": "#252A38",
        "primary_btn_text": "#FFFFFF",
        "ghost_bg": "#FFFFFF",
        "ghost_hover": "#F3F5F8",
        "ghost_border": "#E0E4EC",
        "ghost_text": "#343B4B",
        "nav_hover": "rgba(17, 19, 24, 0.045)",
        "nav_active_bg": "#FFFFFF",
        "nav_active_border": "#E2E6EE",
        "danger": "#E11D48",
        "danger_soft": "rgba(225, 29, 72, 0.10)",
        "ring_disc_top": "#FFFFFF",
        "ring_disc_bot": "#F7F9FC",
        "ring_track": "#E8ECF2",
        "ring_tick": "rgba(100, 116, 139, 0.24)",
        "ring_tick_major": "rgba(71, 85, 105, 0.42)",
        "divider": "#ECEFF4",
        "scrollbar": "rgba(100, 116, 139, 0.28)",
        "scrollbar_hover": "rgba(100, 116, 139, 0.48)",
        "notif_bg": "rgba(255, 255, 255, 250)",
        "notif_border": "rgba(209, 217, 228, 220)",
        "menu_bg": "#FFFFFF",
        "menu_border": "#E2E6EE",
        "menu_hover": "#F2F4F8",
        "icon_default": "#4E5668",
        "icon_muted": "#8891A5",
        "switch_off": "#D3D8E2",
        "switch_off_hover": "#C3CAD6",
        "shadow_rgb": (15, 23, 42),
        "tooltip_bg": "#14171F",
        "tooltip_text": "#F8FAFC",
        "tooltip_border": "#262B38",
    },
    "dark": {
        "shell_bg": "#0C0E14",
        "shell_border": "#232836",
        "sidebar_bg": "#10131B",
        "sidebar_border": "#1D2230",
        "card_bg": "#151923",
        "card_border": "#222836",
        "card_hover_border": "#323B4F",
        "subcard_bg": "#11151E",
        "track_bg": "#0E1118",
        "input_bg": "#0F131B",
        "input_focus_bg": "#161B26",
        "input_border": "#252C3B",
        "text_primary": "#F3F5F9",
        "text_secondary": "#A6B0C3",
        "text_muted": "#697389",
        "accent": "#2DD4BF",
        "accent_light": "#34D399",
        "accent_cyan": "#22D3EE",
        "accent_soft": "rgba(45, 212, 191, 0.14)",
        "accent_soft_hover": "rgba(45, 212, 191, 0.22)",
        "accent_border": "rgba(45, 212, 191, 0.30)",
        "primary_btn_bg": "#F3F5F9",
        "primary_btn_hover": "#DDE2EC",
        "primary_btn_text": "#0C0E14",
        "ghost_bg": "#1B202C",
        "ghost_hover": "#232938",
        "ghost_border": "#2A3142",
        "ghost_text": "#CBD3E1",
        "nav_hover": "rgba(255, 255, 255, 0.05)",
        "nav_active_bg": "#1C212E",
        "nav_active_border": "#2B3244",
        "danger": "#FB7185",
        "danger_soft": "rgba(251, 113, 133, 0.14)",
        "ring_disc_top": "#1A1F2C",
        "ring_disc_bot": "#121620",
        "ring_track": "#222838",
        "ring_tick": "rgba(148, 163, 184, 0.18)",
        "ring_tick_major": "rgba(148, 163, 184, 0.38)",
        "divider": "#1F2533",
        "scrollbar": "rgba(148, 163, 184, 0.22)",
        "scrollbar_hover": "rgba(148, 163, 184, 0.42)",
        "notif_bg": "rgba(21, 25, 35, 246)",
        "notif_border": "rgba(56, 66, 88, 210)",
        "menu_bg": "#161B26",
        "menu_border": "#283042",
        "menu_hover": "#212838",
        "icon_default": "#A6B0C3",
        "icon_muted": "#697389",
        "switch_off": "#2B3242",
        "switch_off_hover": "#363F52",
        "shadow_rgb": (0, 0, 0),
        "tooltip_bg": "#1E2433",
        "tooltip_text": "#F3F5F9",
        "tooltip_border": "#30394E",
    },
}


def normalize_theme(theme: str | None) -> ThemeMode:
    return "dark" if theme == "dark" else "light"


def get_tokens(theme: str | None) -> dict[str, Any]:
    return THEME_TOKENS[normalize_theme(theme)]


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return f"rgba(13, 148, 136, {alpha:.2f})"
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def build_panel_qss(theme: str | None = "light", maximized: bool = False) -> str:
    t = get_tokens(theme)
    assets_dir = (get_app_root() / "assets").as_posix()
    up_url = f"{assets_dir}/arrow_up.png"
    down_url = f"{assets_dir}/arrow_down.png"
    shell_r = 0 if maximized else 16
    inner_r = 0 if maximized else 15

    return f"""
QWidget#ControlPanel, QDialog#EventDialog {{
    background: transparent;
    font-family: {UI_FONT_FAMILY};
    color: {t["text_primary"]};
}}
QFrame#WindowShell {{
    background-color: {t["shell_bg"]};
    border: 1px solid {t["shell_border"]};
    border-radius: {shell_r}px;
}}
QFrame#DialogShell {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["shell_border"]};
    border-radius: 16px;
}}
QFrame#Sidebar {{
    background-color: {t["sidebar_bg"]};
    border-right: 1px solid {t["sidebar_border"]};
    border-top-left-radius: {inner_r}px;
    border-bottom-left-radius: {inner_r}px;
}}
QWidget#MainArea {{
    background-color: {t["shell_bg"]};
    border-top-right-radius: {inner_r}px;
    border-bottom-right-radius: {inner_r}px;
}}
QFrame#Card, QFrame#HeroCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 14px;
}}
QFrame#BentoTile {{
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
}}
QFrame#SubCard {{
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
}}
QFrame#AvatarFrame {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 22px;
}}
QFrame#SegmentedTrack {{
    background-color: {t["track_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 10px;
}}
QFrame#Hairline {{
    background-color: {t["divider"]};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}
QFrame#VDivider {{
    background-color: {t["divider"]};
    border: none;
    max-width: 1px;
    min-width: 1px;
}}
QFrame#EventRow {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
}}
QFrame#EventRow:hover {{
    border-color: {t["card_hover_border"]};
}}
QFrame#EmptyCard {{
    background-color: {t["card_bg"]};
    border: 1px dashed {t["card_hover_border"]};
    border-radius: 14px;
}}
QFrame#EmptyEmblem {{
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 24px;
}}
QFrame#StageBox {{
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 14px;
}}
QFrame#ExerciseCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 13px;
}}
QFrame#ExerciseCard:hover {{
    background-color: {"#191F2C" if normalize_theme(theme) == "dark" else "#FFFFFF"};
    border-color: {"#384359" if normalize_theme(theme) == "dark" else "#C8D1E0"};
}}
QFrame#ExerciseCard[active="true"] {{
    background-color: {"rgba(45, 212, 191, 0.11)" if normalize_theme(theme) == "dark" else "rgba(13, 148, 136, 0.075)"};
    border: 1.5px solid {t["accent"]};
}}
QFrame#ExerciseCard[running="true"] {{
    background-color: {"rgba(52, 211, 153, 0.13)" if normalize_theme(theme) == "dark" else "rgba(16, 185, 129, 0.09)"};
    border: 1.5px solid {t["accent_light"]};
}}
QFrame#RoutineCard {{
    background-color: {"#131823" if normalize_theme(theme) == "dark" else "#F9FAFC"};
    border: 1px solid {t["card_border"]};
    border-radius: 13px;
}}
QFrame#RoutineCard:hover {{
    background-color: {"#19202F" if normalize_theme(theme) == "dark" else "#FFFFFF"};
    border-color: {t["accent_border"]};
}}
QLabel#VitalityPill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 600;
    color: {t["accent"]};
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 12px;
    padding: 3px 10px;
}}
QLabel#StepChip {{
    font-size: 11px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 8px;
    padding: 2px 8px;
}}
QPushButton#StepChipBtn {{
    font-size: 11px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 8px;
    padding: 4px 9px;
    text-align: left;
}}
QPushButton#StepChipBtn:hover {{
    background-color: {t["accent_soft"]};
    border-color: {t["accent_border"]};
    color: {t["text_primary"]};
}}
QPushButton#StepChipBtn[active="true"] {{
    background-color: {t["accent_soft"]};
    border: 1.5px solid {t["accent"]};
    color: {t["accent"]};
    font-weight: 600;
}}
QPushButton#StepChipBtn[frozen="true"] {{
    background-color: rgba(245, 158, 11, 0.16);
    border: 1.5px solid #F59E0B;
    color: {"#FBBF24" if normalize_theme(theme) == "dark" else "#B45309"};
    font-weight: 700;
}}
QFrame#ThumbBox {{
    background-color: {"#0F131D" if normalize_theme(theme) == "dark" else "#F4F6FA"};
    border: 1px solid {"#283144" if normalize_theme(theme) == "dark" else "#E2E7F0"};
    border-radius: 10px;
}}
QLabel#AvoidTipLabel {{
    font-size: 11.5px;
    color: {"#FBBF24" if normalize_theme(theme) == "dark" else "#B45309"};
    background-color: {"rgba(245, 158, 11, 0.13)" if normalize_theme(theme) == "dark" else "rgba(245, 158, 11, 0.09)"};
    border: 1px solid {"rgba(245, 158, 11, 0.28)" if normalize_theme(theme) == "dark" else "rgba(245, 158, 11, 0.24)"};
    border-radius: 8px;
    padding: 4px 8px;
}}
QPushButton#TempoPillBtn {{
    background-color: {t["subcard_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["card_border"]};
    border-radius: 9px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
}}
QPushButton#TempoPillBtn:hover {{
    border-color: {t["accent_border"]};
    color: {t["text_primary"]};
}}
QPushButton#TempoPillBtn[slow="true"] {{
    background-color: {t["accent_soft"]};
    border: 1.5px solid {t["accent"]};
    color: {t["accent"]};
}}
QLabel#StealthBadge {{
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {t["track_bg"]};
    border-radius: 6px;
    padding: 1px 6px;
}}
QPushButton#StarBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 3px;
}}
QPushButton#StarBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#MicroPlayBtn {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 9px;
    padding: 3px 10px;
    font-size: 11.5px;
    font-weight: 600;
}}
QPushButton#MicroPlayBtn:hover {{
    background-color: {t["accent_soft_hover"]};
    border-color: {t["accent"]};
}}

/* Semantic Typography */
QLabel {{
    background: transparent;
    color: {t["text_primary"]};
}}
QLabel#PageTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 20px;
    font-weight: 700;
    color: {t["text_primary"]};
}}
QLabel#PageSubtitle {{
    font-size: 12px;
    color: {t["text_muted"]};
}}
QLabel#DialogTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 15px;
    font-weight: 700;
    color: {t["text_primary"]};
}}
QLabel#SectionLabel {{
    font-size: 13px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#FieldLabel {{
    font-size: 12px;
    font-weight: 600;
    color: {t["text_secondary"]};
}}
QLabel#TileLabel {{
    font-size: 11.5px;
    font-weight: 600;
    color: {t["text_secondary"]};
}}
QLabel#RowTitle {{
    font-size: 13px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#RowTitleDone {{
    font-size: 13px;
    font-weight: 600;
    color: {t["text_muted"]};
    text-decoration: line-through;
}}
QLabel#RowSub {{
    font-size: 11.5px;
    color: {t["text_muted"]};
}}
QLabel#MutedText {{
    font-size: 12px;
    color: {t["text_muted"]};
}}
QLabel#SideName {{
    font-size: 14px;
    font-weight: 700;
    color: {t["text_primary"]};
}}
QLabel#SideStatus {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 500;
    color: {t["text_secondary"]};
}}
QLabel#StatHeader {{
    font-size: 11px;
    font-weight: 600;
    color: {t["text_muted"]};
}}
QLabel#StatDate {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_muted"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 6px;
    padding: 1px 6px;
}}
QLabel#StatHeroNum {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 26px;
    font-weight: 700;
    color: {t["text_primary"]};
}}
QLabel#StatUnit {{
    font-size: 12px;
    font-weight: 600;
    color: {t["text_secondary"]};
}}
QLabel#StatGoal {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11.5px;
    color: {t["text_muted"]};
}}
QLabel#StatMiniVal {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12.5px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#StatMiniLbl {{
    font-size: 10.5px;
    color: {t["text_muted"]};
}}
QLabel#BadgeCount {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 700;
    color: {t["accent"]};
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 10px;
    padding: 0px 6px;
}}
QLabel#ValuePill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12px;
    font-weight: 600;
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 7px;
    padding: 3px 8px;
}}
QLabel#EmptyTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#EmptySub {{
    font-size: 12px;
    color: {t["text_muted"]};
}}
QLabel#StyleTitle {{
    font-size: 12.5px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#StyleDesc {{
    font-size: 11px;
    color: {t["text_muted"]};
}}

/* Navigation Buttons */
QPushButton#NavBtn {{
    text-align: left;
    padding: 9px 12px;
    border: 1px solid transparent;
    border-radius: 10px;
    background: transparent;
    color: {t["text_secondary"]};
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#NavBtn:hover {{
    background-color: {t["nav_hover"]};
    color: {t["text_primary"]};
}}
QPushButton#NavBtn[active="true"] {{
    background-color: {t["nav_active_bg"]};
    border: 1px solid {t["nav_active_border"]};
    color: {t["text_primary"]};
    font-weight: 600;
}}

/* Action Buttons */
QPushButton#PrimaryBtn {{
    background-color: {t["primary_btn_bg"]};
    color: {t["primary_btn_text"]};
    border: none;
    border-radius: 10px;
    padding: 8px 16px;
    font-size: 12.5px;
    font-weight: 600;
}}
QPushButton#PrimaryBtn:hover {{
    background-color: {t["primary_btn_hover"]};
}}
QPushButton#TintedBtn {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 10px;
    padding: 8px 15px;
    font-size: 12.5px;
    font-weight: 600;
}}
QPushButton#TintedBtn:hover {{
    background-color: {t["accent_soft_hover"]};
}}
QPushButton#GhostBtn {{
    background-color: {t["ghost_bg"]};
    color: {t["ghost_text"]};
    border: 1px solid {t["ghost_border"]};
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 500;
}}
QPushButton#GhostBtn:hover {{
    background-color: {t["ghost_hover"]};
    border-color: {t["card_hover_border"]};
    color: {t["text_primary"]};
}}

/* Segmented Controls */
QPushButton#SegBtn, QPushButton#FilterBtn {{
    background: transparent;
    color: {t["text_secondary"]};
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#SegBtn:hover, QPushButton#FilterBtn:hover {{
    color: {t["text_primary"]};
}}
QPushButton#SegBtn[active="true"], QPushButton#FilterBtn[active="true"] {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["card_border"]};
    color: {t["text_primary"]};
    font-weight: 600;
}}

/* Chips & Pills */
QPushButton#ChipBtn {{
    background-color: {t["subcard_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["card_border"]};
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 500;
}}
QPushButton#ChipBtn:hover {{
    background-color: {t["accent_soft"]};
    border-color: {t["accent_border"]};
    color: {t["accent"]};
}}
QPushButton#NextMemoBtn {{
    background-color: {t["card_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["card_border"]};
    border-radius: 13px;
    min-height: 26px;
    padding: 3px 12px;
    font-size: 11.5px;
    font-weight: 500;
}}
QPushButton#NextMemoBtn:hover {{
    border-color: {t["accent_border"]};
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
}}

/* Icon & Window Controls */
QPushButton#IconBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
}}
QPushButton#IconBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#DangerIconBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
}}
QPushButton#DangerIconBtn:hover {{
    background-color: {t["danger_soft"]};
}}
QPushButton#WinCtrlBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
}}
QPushButton#WinCtrlBtn:hover {{
    background-color: {t["nav_hover"]};
    border-color: {t["card_border"]};
}}
QPushButton#WinCloseBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
}}
QPushButton#WinCloseBtn:hover {{
    background-color: {t["danger_soft"]};
}}

/* Style Picker Cards */
QPushButton#StyleCard {{
    background-color: {t["subcard_bg"]};
    border: 1.5px solid {t["card_border"]};
    border-radius: 13px;
    padding: 10px 8px;
    text-align: center;
}}
QPushButton#StyleCard:hover {{
    border-color: {t["card_hover_border"]};
    background-color: {t["card_bg"]};
}}
QPushButton#StyleCard[active="true"] {{
    background-color: {t["accent_soft"]};
    border: 1.5px solid {t["accent"]};
}}

/* Category Pill Selector in Dialog */
QPushButton#CatPillBtn {{
    background-color: {t["subcard_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["card_border"]};
    border-radius: 14px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#CatPillBtn:hover {{
    border-color: {t["card_hover_border"]};
    color: {t["text_primary"]};
}}

/* Inputs */
QLineEdit, QComboBox, QTimeEdit, QDateTimeEdit, QSpinBox, QTextEdit {{
    background-color: {t["input_bg"]};
    border: 1px solid {t["input_border"]};
    border-radius: 10px;
    padding: 7px 11px;
    font-size: 12.5px;
    color: {t["text_primary"]};
    selection-background-color: {t["accent"]};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus, QTimeEdit:focus, QDateTimeEdit:focus, QSpinBox:focus, QTextEdit:focus {{
    border: 1.5px solid {t["accent"]};
    background-color: {t["input_focus_bg"]};
}}
QComboBox::drop-down, QDateTimeEdit::drop-down {{
    border: none;
    background: transparent;
    width: 26px;
    subcontrol-origin: padding;
    subcontrol-position: center right;
}}
QComboBox::down-arrow, QDateTimeEdit::down-arrow {{
    image: url("{down_url}");
    width: 10px;
    height: 7px;
}}
QComboBox QAbstractItemView {{
    background-color: {t["menu_bg"]};
    border: 1px solid {t["menu_border"]};
    border-radius: 10px;
    padding: 4px;
    color: {t["text_primary"]};
    selection-background-color: {t["accent_soft"]};
    selection-color: {t["accent"]};
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 6px 10px;
    border-radius: 6px;
    min-height: 22px;
}}
QSpinBox, QTimeEdit, QDateTimeEdit {{
    padding-right: 24px;
}}
QSpinBox::up-button, QSpinBox::down-button,
QTimeEdit::up-button, QTimeEdit::down-button,
QDateTimeEdit::up-button, QDateTimeEdit::down-button {{
    subcontrol-origin: border;
    width: 22px;
    background-color: {t["track_bg"]};
    border-left: 1px solid {t["input_border"]};
}}
QSpinBox::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-position: top right;
    border-top-right-radius: 9px;
    border-bottom: 0.5px solid {t["input_border"]};
}}
QSpinBox::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-position: bottom right;
    border-bottom-right-radius: 9px;
}}
QSpinBox::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {{
    image: url("{up_url}");
    width: 9px;
    height: 6px;
}}
QSpinBox::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url("{down_url}");
    width: 9px;
    height: 6px;
}}

/* Calendar Popup */
QCalendarWidget QWidget {{
    background-color: {t["card_bg"]};
    color: {t["text_primary"]};
}}
QCalendarWidget QToolButton {{
    color: {t["text_primary"]};
    background: transparent;
    border-radius: 6px;
    padding: 4px 8px;
    font-weight: 600;
}}
QCalendarWidget QToolButton:hover {{
    background-color: {t["nav_hover"]};
}}
QCalendarWidget QAbstractItemView {{
    background-color: {t["card_bg"]};
    color: {t["text_primary"]};
    selection-background-color: {t["accent"]};
    selection-color: #FFFFFF;
    outline: none;
}}

/* Modern Slim Slider */
QSlider::groove:horizontal {{
    height: 5px;
    background: {t["track_bg"]};
    border-radius: 2.5px;
}}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {t["accent_light"]}, stop:1 {t["accent_cyan"]});
    border-radius: 2.5px;
}}
QSlider::handle:horizontal {{
    background: {t["card_bg"]};
    border: 2px solid {t["accent"]};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: {t["accent_soft"]};
}}

/* Sleek Scrollbar */
QScrollArea {{
    border: none;
    background: transparent;
}}
QWidget#EventsContainer {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {t["scrollbar"]};
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: {t["scrollbar_hover"]};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0px;
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    margin: 0 2px;
}}
QScrollBar::handle:horizontal {{
    background: {t["scrollbar"]};
    border-radius: 3px;
    min-width: 28px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0px;
    background: transparent;
}}

/* Tooltip */
QToolTip {{
    background-color: {t["tooltip_bg"]};
    color: {t["tooltip_text"]};
    border: 1px solid {t["tooltip_border"]};
    border-radius: 7px;
    padding: 4px 8px;
    font-size: 11.5px;
}}
"""


def build_menu_qss(theme: str | None = "light") -> str:
    t = get_tokens(theme)
    return f"""
QMenu {{
    background-color: {t["menu_bg"]};
    border: 1px solid {t["menu_border"]};
    border-radius: 12px;
    padding: 6px;
    font-family: {UI_FONT_FAMILY};
    font-size: 12.5px;
    color: {t["text_primary"]};
}}
QMenu::item {{
    padding: 7px 20px 7px 11px;
    border-radius: 7px;
    margin: 1px 0;
}}
QMenu::item:selected {{
    background-color: {t["menu_hover"]};
    color: {t["accent"]};
}}
QMenu::separator {{
    height: 1px;
    background: {t["divider"]};
    margin: 5px 8px;
}}
QMenu::indicator {{
    width: 14px;
    height: 14px;
    margin-left: 4px;
}}
"""


def style_menu(menu: QMenu, theme: str | None = "light") -> None:
    """Apply clean theme QSS and frameless translucent flags for crisp rounded corners."""
    menu.setWindowFlags(
        menu.windowFlags()
        | Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.NoDropShadowWindowHint
    )
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.setStyleSheet(build_menu_qss(theme))


def build_notif_qss(theme: str | None, accent_hex: str) -> str:
    t = get_tokens(theme)
    badge_bg = hex_to_rgba(accent_hex, 0.14 if normalize_theme(theme) == "dark" else 0.11)
    badge_border = hex_to_rgba(accent_hex, 0.28)
    tinted_bg = hex_to_rgba(accent_hex, 0.16 if normalize_theme(theme) == "dark" else 0.12)
    tinted_hover = hex_to_rgba(accent_hex, 0.24 if normalize_theme(theme) == "dark" else 0.19)
    return f"""
QFrame#NotifCard {{
    background-color: {t["notif_bg"]};
    border: 1px solid {t["notif_border"]};
    border-radius: 16px;
}}
QFrame#NotifBadge {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 10px;
}}
QLabel#NotifTag {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11px;
    font-weight: 600;
    color: {accent_hex};
    background: transparent;
}}
QLabel#QueueTag {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {t["track_bg"]};
    border-radius: 6px;
    padding: 1px 6px;
}}
QLabel#NotifTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 14px;
    font-weight: 700;
    color: {t["text_primary"]};
    background: transparent;
}}
QLabel#NotifBody {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12.5px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QPushButton#NotifCloseBtn {{
    background: transparent;
    border: none;
    border-radius: 11px;
}}
QPushButton#NotifCloseBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#BtnPrimary {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12px;
    font-weight: 600;
    color: {t["primary_btn_text"]};
    background-color: {t["primary_btn_bg"]};
    border: none;
    border-radius: 9px;
    padding: 7px 10px;
}}
QPushButton#BtnPrimary:hover {{
    background-color: {t["primary_btn_hover"]};
}}
QPushButton#BtnTinted {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12px;
    font-weight: 600;
    color: {accent_hex};
    background-color: {tinted_bg};
    border: 1px solid {badge_border};
    border-radius: 9px;
    padding: 7px 10px;
}}
QPushButton#BtnTinted:hover {{
    background-color: {tinted_hover};
}}
QPushButton#BtnGhost {{
    font-family: {UI_FONT_FAMILY};
    font-size: 12px;
    font-weight: 500;
    color: {t["ghost_text"]};
    background-color: {t["ghost_bg"]};
    border: 1px solid {t["ghost_border"]};
    border-radius: 9px;
    padding: 6px 10px;
}}
QPushButton#BtnGhost:hover {{
    background-color: {t["ghost_hover"]};
    color: {t["text_primary"]};
}}
QFrame#StandRecBox {{
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 11px;
}}
QLabel#RecLabel {{
    font-family: {UI_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_muted"]};
    background: transparent;
}}
QLabel#RecTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 13px;
    font-weight: 700;
    color: {t["text_primary"]};
    background: transparent;
}}
QLabel#RecMeta {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QPushButton#RecSwapBtn {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11px;
    font-weight: 600;
    color: {t["accent"]};
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    border-radius: 7px;
    padding: 2px 7px;
}}
QPushButton#RecSwapBtn:hover {{
    background-color: {t["accent_soft_hover"]};
}}
QFrame#CoachCueBox {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 11px;
}}
QLabel#CoachCueTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 14px;
    font-weight: 700;
    color: {accent_hex};
    background: transparent;
}}
QLabel#CoachCueDetail {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11.5px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QLabel#CoachTimerPill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12px;
    font-weight: 700;
    color: {t["text_primary"]};
    background-color: {t["track_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 7px;
    padding: 2px 7px;
}}
QLabel#CoachCheerLabel {{
    font-family: {UI_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 600;
    color: {accent_hex};
    background: transparent;
}}
"""


def build_coach_qss(theme: str | None, accent_hex: str) -> str:
    """Theme-aware QSS for the standalone floating ExerciseCoachWindow."""
    norm = normalize_theme(theme)
    t = get_tokens(norm)
    is_dark = norm == "dark"
    badge_bg = hex_to_rgba(accent_hex, 0.18 if is_dark else 0.12)
    badge_border = hex_to_rgba(accent_hex, 0.36 if is_dark else 0.28)
    tinted_bg = hex_to_rgba(accent_hex, 0.18 if is_dark else 0.12)
    tinted_hover = hex_to_rgba(accent_hex, 0.26 if is_dark else 0.19)
    avoid_bg = "rgba(245, 158, 11, 0.14)" if is_dark else "rgba(245, 158, 11, 0.09)"
    avoid_hover = "rgba(245, 158, 11, 0.24)" if is_dark else "rgba(245, 158, 11, 0.17)"
    avoid_bd = "rgba(245, 158, 11, 0.30)" if is_dark else "rgba(245, 158, 11, 0.24)"
    avoid_fg = "#FBBF24" if is_dark else "#B45309"

    return f"""
QWidget#ExerciseCoachWindow {{
    background: transparent;
    font-family: {UI_FONT_FAMILY};
    color: {t["text_primary"]};
}}
QFrame#CoachShell {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["shell_border"]};
    border-radius: 16px;
}}
QFrame#CoachShell[pulse="true"] {{
    border: 1px solid {accent_hex};
}}
QFrame#CoachBadge {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 9px;
}}
QLabel#CoachBadgeText {{
    font-size: 11px;
    font-weight: 700;
    color: {accent_hex};
    background: transparent;
}}
QLabel#CoachTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 14.5px;
    font-weight: 700;
    color: {t["text_primary"]};
    background: transparent;
}}
QLabel#CoachMetaPill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {t["track_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 8px;
    padding: 2px 7px;
}}
QLabel#CoachTimerBig {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 13px;
    font-weight: 700;
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 9px;
    padding: 2px 9px;
}}
QFrame#CoachTipBox {{
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 11px;
}}
QLabel#CoachHowTo {{
    font-size: 11.5px;
    color: {t["text_secondary"]};
    background: transparent;
}}
QLabel#CoachAvoid {{
    font-size: 11px;
    font-weight: 600;
    color: {avoid_fg};
    background-color: {avoid_bg};
    border: 1px solid {avoid_bd};
    border-radius: 7px;
    padding: 3px 8px;
}}
QPushButton#CoachTipInfoBtn {{
    font-size: 11px;
    font-weight: 600;
    color: {avoid_fg};
    background-color: {avoid_bg};
    border: 1px solid {avoid_bd};
    border-radius: 7px;
    padding: 1px 7px;
}}
QPushButton#CoachTipInfoBtn:hover {{
    background-color: {avoid_hover};
    border-color: #F59E0B;
}}
QLabel#CoachCheerBanner {{
    font-size: 11.5px;
    font-weight: 600;
    color: {accent_hex};
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 8px;
    padding: 4px 10px;
}}
QPushButton#CoachStepBtn {{
    font-size: 11px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 8px;
    padding: 4px 8px;
}}
QPushButton#CoachStepBtn:hover {{
    border-color: {badge_border};
    color: {t["text_primary"]};
}}
QPushButton#CoachStepBtn[active="true"] {{
    background-color: {badge_bg};
    border: 1.5px solid {accent_hex};
    color: {accent_hex};
    font-weight: 700;
}}
QPushButton#CoachStepBtn[frozen="true"] {{
    background-color: {avoid_bg};
    border: 1.5px solid #F59E0B;
    color: {avoid_fg};
    font-weight: 700;
}}
QPushButton#CoachWinBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
}}
QPushButton#CoachWinBtn:hover {{
    background-color: {t["nav_hover"]};
    border-color: {t["card_border"]};
}}
QPushButton#CoachWinBtn[active="true"] {{
    background-color: {badge_bg};
    border-color: {badge_border};
}}
QPushButton#CoachCloseBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
}}
QPushButton#CoachCloseBtn:hover {{
    background-color: {t["danger_soft"]};
}}
QPushButton#CoachPrimaryBtn {{
    font-size: 11.5px;
    font-weight: 600;
    color: {t["primary_btn_text"]};
    background-color: {t["primary_btn_bg"]};
    border: none;
    border-radius: 9px;
    padding: 5px 9px;
    min-width: 0px;
}}
QPushButton#CoachPrimaryBtn:hover {{
    background-color: {t["primary_btn_hover"]};
}}
QPushButton#CoachTintedBtn {{
    font-size: 11.5px;
    font-weight: 600;
    color: {accent_hex};
    background-color: {tinted_bg};
    border: 1px solid {badge_border};
    border-radius: 9px;
    padding: 5px 8px;
    min-width: 0px;
}}
QPushButton#CoachTintedBtn:hover {{
    background-color: {tinted_hover};
}}
QPushButton#CoachGhostBtn {{
    font-size: 11.5px;
    font-weight: 500;
    color: {t["ghost_text"]};
    background-color: {t["ghost_bg"]};
    border: 1px solid {t["ghost_border"]};
    border-radius: 9px;
    padding: 5px 8px;
    min-width: 0px;
}}
QPushButton#CoachGhostBtn:hover {{
    background-color: {t["ghost_hover"]};
    color: {t["text_primary"]};
}}
QPushButton#CoachTempoBtn {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 700;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 9px;
    padding: 4px 7px;
    min-width: 0px;
}}
QPushButton#CoachTempoBtn:hover {{
    border-color: {badge_border};
    color: {t["text_primary"]};
}}
QPushButton#CoachTempoBtn[slow="true"] {{
    background-color: {badge_bg};
    border: 1.5px solid {accent_hex};
    color: {accent_hex};
}}
QPushButton#CoachAudioBtn {{
    font-size: 11.5px;
    font-weight: 600;
    color: {t["text_muted"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid {t["card_border"]};
    border-radius: 9px;
    padding: 4px 7px;
    min-width: 0px;
}}
QPushButton#CoachAudioBtn:hover {{
    border-color: {badge_border};
    color: {t["text_primary"]};
}}
QPushButton#CoachAudioBtn[active="true"] {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    color: {accent_hex};
}}
QPushButton#PrepSkipBtn {{
    font-size: 12px;
    font-weight: 700;
    color: #FFFFFF;
    background-color: {accent_hex};
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 14px;
    padding: 5px 18px;
}}
QPushButton#PrepSkipBtn:hover {{
    background-color: {t["primary_btn_bg"]};
    color: {t["primary_btn_text"]};
    border: 1px solid {badge_border};
}}
QPushButton#UnfreezePillBtn {{
    font-size: 10.5px;
    font-weight: 700;
    color: #FFFFFF;
    background-color: #D97706;
    border: 1px solid rgba(251, 191, 36, 0.65);
    border-radius: 10px;
    padding: 1px 10px;
}}
QPushButton#UnfreezePillBtn:hover {{
    background-color: #F59E0B;
    border-color: #FDE68A;
}}
QPushButton#CoachCompactExpandBtn {{
    font-size: 11px;
    font-weight: 600;
    color: {t["ghost_text"]};
    background-color: {t["ghost_bg"]};
    border: 1px solid {t["ghost_border"]};
    border-radius: 7px;
    padding: 2px 9px;
}}
QPushButton#CoachCompactExpandBtn:hover {{
    background-color: {t["ghost_hover"]};
    color: {t["text_primary"]};
}}
QLabel#CompactTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12.5px;
    font-weight: 700;
    color: {t["text_primary"]};
    background: transparent;
}}
QLabel#CompactCue {{
    font-size: 11.5px;
    font-weight: 600;
    color: {accent_hex};
    background: transparent;
}}
"""
