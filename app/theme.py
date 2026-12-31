"""Unified design tokens & theme-aware QSS generator (Warm Alabaster Light & Velvety Obsidian Dark)."""

from __future__ import annotations

from typing import Any, Literal

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMenu

from .models import get_app_root

ThemeMode = Literal["light", "dark"]

UI_FONT_FAMILY = '"Segoe UI", "Microsoft YaHei UI", "Noto Sans SC", "DengXian", sans-serif'
DISPLAY_FONT_FAMILY = '"Segoe UI", "Microsoft YaHei UI", "Noto Sans SC", "DengXian", sans-serif'

THEME_TOKENS: dict[ThemeMode, dict[str, Any]] = {
    "light": {
        # Surfaces (Warm Alabaster — Apple / Things 3 / Linear)
        "shell_bg": "#F5F5F3",
        "shell_border": "#E5E5E1",
        "sidebar_bg": "#EFEFED",
        "sidebar_border": "#E7E7E3",
        "card_bg": "#FFFFFF",
        "card_border": "#ECECE8",
        "card_hover_border": "#D6D6D0",
        "subcard_bg": "#F3F3F1",
        "track_bg": "#EAEAE6",
        "input_bg": "#F4F4F2",
        "input_focus_bg": "#FFFFFF",
        "input_border": "#E4E4DF",
        # Translucent hairline borders (QSS-ready, safe float alphas in PyQt6)
        "shell_hairline": "rgba(17, 24, 39, 0.08)",
        "sidebar_hairline": "rgba(17, 24, 39, 0.055)",
        "hairline": "rgba(17, 24, 39, 0.065)",
        "hairline_soft": "rgba(17, 24, 39, 0.045)",
        "hairline_strong": "rgba(17, 24, 39, 0.115)",
        "input_hairline": "rgba(17, 24, 39, 0.08)",
        "focus_ring": "rgba(59, 122, 114, 0.48)",
        # Typography
        "text_primary": "#1A1D21",
        "text_secondary": "#575B63",
        "text_muted": "#8E9299",
        # Dialed-back refined sage-teal accent (calm, organic with 3D clay art)
        "accent": "#3B7A72",
        "accent_light": "#4C8E85",
        "accent_cyan": "#4E868E",
        "accent_soft": "rgba(59, 122, 114, 0.09)",
        "accent_soft_hover": "rgba(59, 122, 114, 0.14)",
        "accent_border": "rgba(59, 122, 114, 0.22)",
        # Primary CTA & secondary neutral controls
        "primary_btn_bg": "#1D2026",
        "primary_btn_hover": "#2E323B",
        "primary_btn_text": "#FFFFFF",
        "ghost_bg": "#F4F4F2",
        "ghost_hover": "#EAEAE6",
        "ghost_border": "#E6E6E2",
        "ghost_text": "#2C3037",
        # Navigation
        "nav_hover": "rgba(26, 29, 33, 0.045)",
        "nav_active_bg": "#FFFFFF",
        "nav_active_border": "#E8E8E4",
        # Semantic
        "danger": "#C94A5A",
        "danger_soft": "rgba(201, 74, 90, 0.09)",
        # Dial ring
        "ring_disc_top": "#FFFFFF",
        "ring_disc_bot": "#F7F7F5",
        "ring_track": "#EAEAE6",
        "ring_tick": "rgba(26, 29, 33, 0.14)",
        "ring_tick_major": "rgba(26, 29, 33, 0.30)",
        # Sliders
        "slider_groove": "rgba(0, 0, 0, 0.08)",
        "slider_fill": "#1D2026",
        "slider_handle": "#1D2026",
        "slider_handle_hover": "#3B7A72",
        "slider_handle_ring": "rgba(255, 255, 255, 0.96)",
        # Chrome & overlays
        "divider": "#ECECE8",
        "scrollbar": "rgba(26, 29, 33, 0.14)",
        "scrollbar_hover": "rgba(26, 29, 33, 0.28)",
        "notif_bg": "rgba(255, 255, 255, 248)",
        "notif_border": "rgba(17, 24, 39, 0.08)",
        "menu_bg": "#FFFFFF",
        "menu_border": "#E6E6E2",
        "menu_hover": "#F2F2EF",
        "icon_default": "#4A4E56",
        "icon_muted": "#8E9299",
        "switch_off": "#DCDCD8",
        "switch_off_hover": "#CECECA",
        "shadow_rgb": (20, 22, 26),
        "tooltip_bg": "#1D2026",
        "tooltip_text": "#F5F5F3",
        "tooltip_border": "#2E323B",
    },
    "dark": {
        # Surfaces (Velvety Obsidian — Linear / macOS Dark)
        "shell_bg": "#0F1116",
        "shell_border": "#252932",
        "sidebar_bg": "#13161C",
        "sidebar_border": "#1F232C",
        "card_bg": "#181B22",
        "card_border": "#282C35",
        "card_hover_border": "#363C49",
        "subcard_bg": "#20242D",
        "track_bg": "#1C2028",
        "input_bg": "#20242D",
        "input_focus_bg": "#252A34",
        "input_border": "#2E3340",
        # Translucent hairline borders (QSS-ready, safe float alphas in PyQt6)
        "shell_hairline": "rgba(255, 255, 255, 0.08)",
        "sidebar_hairline": "rgba(255, 255, 255, 0.055)",
        "hairline": "rgba(255, 255, 255, 0.07)",
        "hairline_soft": "rgba(255, 255, 255, 0.05)",
        "hairline_strong": "rgba(255, 255, 255, 0.125)",
        "input_hairline": "rgba(255, 255, 255, 0.08)",
        "focus_ring": "rgba(107, 179, 168, 0.52)",
        # Typography
        "text_primary": "#F2F3F5",
        "text_secondary": "#A6AAB3",
        "text_muted": "#6E737E",
        # Dialed-back misty sage-teal accent
        "accent": "#6BB3A8",
        "accent_light": "#7CC0B5",
        "accent_cyan": "#74ABB3",
        "accent_soft": "rgba(107, 179, 168, 0.13)",
        "accent_soft_hover": "rgba(107, 179, 168, 0.20)",
        "accent_border": "rgba(107, 179, 168, 0.26)",
        # Primary CTA & secondary neutral controls
        "primary_btn_bg": "#F2F2EE",
        "primary_btn_hover": "#E2E2DC",
        "primary_btn_text": "#14161B",
        "ghost_bg": "#20242D",
        "ghost_hover": "#282D38",
        "ghost_border": "#2C313D",
        "ghost_text": "#D4D7DD",
        # Navigation
        "nav_hover": "rgba(255, 255, 255, 0.045)",
        "nav_active_bg": "#222630",
        "nav_active_border": "#2F3440",
        # Semantic
        "danger": "#E07180",
        "danger_soft": "rgba(224, 113, 128, 0.13)",
        # Dial ring
        "ring_disc_top": "#1D2129",
        "ring_disc_bot": "#15181F",
        "ring_track": "#242833",
        "ring_tick": "rgba(255, 255, 255, 0.10)",
        "ring_tick_major": "rgba(255, 255, 255, 0.24)",
        # Sliders
        "slider_groove": "rgba(255, 255, 255, 0.12)",
        "slider_fill": "#E8E8E3",
        "slider_handle": "#F2F2EE",
        "slider_handle_hover": "#7CC0B5",
        "slider_handle_ring": "rgba(24, 27, 34, 0.92)",
        # Chrome & overlays
        "divider": "#252932",
        "scrollbar": "rgba(255, 255, 255, 0.13)",
        "scrollbar_hover": "rgba(255, 255, 255, 0.26)",
        "notif_bg": "rgba(24, 27, 34, 246)",
        "notif_border": "rgba(255, 255, 255, 0.09)",
        "menu_bg": "#1B1F27",
        "menu_border": "#2D323E",
        "menu_hover": "#252A35",
        "icon_default": "#A6AAB3",
        "icon_muted": "#6E737E",
        "switch_off": "#2D323D",
        "switch_off_hover": "#383E4C",
        "shadow_rgb": (0, 0, 0),
        "tooltip_bg": "#242934",
        "tooltip_text": "#F2F3F5",
        "tooltip_border": "#343A48",
    },
}


def normalize_theme(theme: str | None) -> ThemeMode:
    return "dark" if theme == "dark" else "light"


def get_tokens(theme: str | None) -> dict[str, Any]:
    return THEME_TOKENS[normalize_theme(theme)]


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return f"rgba(59, 122, 114, {alpha:.2f})"
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def build_panel_qss(theme: str | None = "light", maximized: bool = False) -> str:
    norm = normalize_theme(theme)
    is_dark = norm == "dark"
    t = get_tokens(norm)
    assets_dir = (get_app_root() / "assets").as_posix()
    up_url = f"{assets_dir}/arrow_up.png"
    down_url = f"{assets_dir}/arrow_down.png"
    shell_r = 0 if maximized else 16
    inner_r = 0 if maximized else 15

    seg_active_bg = "#2A2F3A" if is_dark else "#FFFFFF"
    seg_active_bd = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(17, 24, 39, 0.06)"
    ex_hover_bg = "#1D212A" if is_dark else "#FFFFFF"
    ex_active_bg = "rgba(107, 179, 168, 0.10)" if is_dark else "rgba(59, 122, 114, 0.055)"
    ex_running_bg = "rgba(124, 192, 181, 0.12)" if is_dark else "rgba(76, 142, 133, 0.07)"
    avoid_bg = "rgba(229, 184, 92, 0.11)" if is_dark else "rgba(180, 122, 32, 0.075)"
    avoid_fg = "#E5B85C" if is_dark else "#92601A"
    frozen_bg = "rgba(217, 149, 28, 0.15)" if is_dark else "rgba(217, 149, 28, 0.11)"
    frozen_bd = "rgba(229, 184, 92, 0.55)" if is_dark else "rgba(180, 122, 32, 0.42)"
    frozen_fg = "#F0C975" if is_dark else "#8C5A12"

    return f"""
QWidget#ControlPanel, QDialog#EventDialog {{
    background: transparent;
    font-family: {UI_FONT_FAMILY};
    color: {t["text_primary"]};
}}
QWidget, QLabel, QPushButton, QCheckBox, QRadioButton, QAbstractItemView {{
    font-family: {UI_FONT_FAMILY};
}}
QFrame#WindowShell {{
    background-color: {t["shell_bg"]};
    border: 1px solid {t["shell_hairline"]};
    border-radius: {shell_r}px;
}}
QFrame#DialogShell {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["shell_hairline"]};
    border-radius: 16px;
}}
QFrame#Sidebar {{
    background-color: {t["sidebar_bg"]};
    border-right: 1px solid {t["sidebar_hairline"]};
    border-top-left-radius: {inner_r}px;
    border-bottom-left-radius: {inner_r}px;
}}
QWidget#MainArea {{
    background-color: {t["shell_bg"]};
    border-top-right-radius: {inner_r}px;
    border-bottom-right-radius: {inner_r}px;
}}

/* Elevated Cards & Quiet Borderless Wells */
QFrame#Card, QFrame#HeroCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["hairline"]};
    border-radius: 16px;
}}
QFrame#BentoTile {{
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 12px;
}}
QFrame#SubCard {{
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 12px;
}}
QFrame#AvatarFrame {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["hairline"]};
    border-radius: 22px;
}}
QFrame#SegmentedTrack {{
    background-color: {t["track_bg"]};
    border: none;
    border-radius: 10px;
}}
QFrame#Hairline {{
    background-color: {t["hairline"]};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}
QFrame#VDivider {{
    background-color: {t["hairline"]};
    border: none;
    max-width: 1px;
    min-width: 1px;
}}
QFrame#EventRow {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["hairline"]};
    border-radius: 12px;
}}
QFrame#EventRow:hover {{
    border-color: {t["hairline_strong"]};
}}
QFrame#EmptyCard {{
    background-color: {t["card_bg"]};
    border: 1px dashed {t["hairline_strong"]};
    border-radius: 16px;
}}
QFrame#EmptyEmblem {{
    background-color: {t["accent_soft"]};
    border: none;
    border-radius: 24px;
}}
QFrame#StageBox {{
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 14px;
}}

/* Exercise Studio Cards & Chips */
QFrame#ExerciseCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["hairline"]};
    border-radius: 14px;
}}
QFrame#ExerciseCard:hover {{
    background-color: {ex_hover_bg};
    border-color: {t["hairline_strong"]};
}}
QFrame#ExerciseCard[active="true"] {{
    background-color: {ex_active_bg};
    border: 1.5px solid {t["accent"]};
}}
QFrame#ExerciseCard[running="true"] {{
    background-color: {ex_running_bg};
    border: 1.5px solid {t["accent_light"]};
}}
QFrame#RoutineCard {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["hairline"]};
    border-radius: 14px;
}}
QFrame#RoutineCard:hover {{
    background-color: {ex_hover_bg};
    border-color: {t["hairline_strong"]};
}}
QLabel#VitalityPill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 11.5px;
    font-weight: 600;
    color: {t["accent"]};
    background-color: {t["accent_soft"]};
    border: none;
    border-radius: 11px;
    padding: 4px 10px;
}}
QLabel#StepChip {{
    font-size: 11px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 8px;
    padding: 3px 8px;
}}
QPushButton#StepChipBtn {{
    font-size: 11.5px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 10px;
    text-align: left;
}}
QPushButton#StepChipBtn:hover {{
    background-color: {t["track_bg"]};
    color: {t["text_primary"]};
}}
QPushButton#StepChipBtn[active="true"] {{
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    color: {t["accent"]};
    font-weight: 600;
}}
QPushButton#StepChipBtn[frozen="true"] {{
    background-color: {frozen_bg};
    border: 1px solid {frozen_bd};
    color: {frozen_fg};
    font-weight: 600;
}}
QFrame#ThumbBox {{
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 10px;
}}
QLabel#AvoidTipLabel {{
    font-size: 11.5px;
    color: {avoid_fg};
    background-color: {avoid_bg};
    border: none;
    border-radius: 8px;
    padding: 4px 9px;
}}
QPushButton#TempoPillBtn {{
    background-color: {t["subcard_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 5px 11px;
    font-size: 11.5px;
    font-weight: 600;
}}
QPushButton#TempoPillBtn:hover {{
    background-color: {t["track_bg"]};
    color: {t["text_primary"]};
}}
QPushButton#TempoPillBtn[slow="true"] {{
    background-color: {t["accent_soft"]};
    border: 1px solid {t["accent_border"]};
    color: {t["accent"]};
}}
QLabel#StealthBadge {{
    font-size: 10.5px;
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {t["track_bg"]};
    border: none;
    border-radius: 6px;
    padding: 2px 6px;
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
    border: none;
    border-radius: 9px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 600;
}}
QPushButton#MicroPlayBtn:hover {{
    background-color: {t["accent_soft_hover"]};
}}

/* Semantic Typography */
QLabel {{
    background: transparent;
    font-family: {UI_FONT_FAMILY};
    color: {t["text_primary"]};
}}
QLabel#PageTitle {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.3px;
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
    font-size: 12.5px;
    font-weight: 500;
    color: {t["text_secondary"]};
}}
QLabel#TileLabel {{
    font-size: 11.5px;
    font-weight: 500;
    color: {t["text_secondary"]};
}}
QLabel#RowTitle {{
    font-size: 13px;
    font-weight: 600;
    color: {t["text_primary"]};
}}
QLabel#RowTitleDone {{
    font-size: 13px;
    font-weight: 500;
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
    font-size: 13.5px;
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
    border: none;
    border-radius: 6px;
    padding: 2px 6px;
}}
QLabel#StatHeroNum {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 26px;
    font-weight: 700;
    letter-spacing: -0.5px;
    color: {t["text_primary"]};
}}
QLabel#StatUnit {{
    font-size: 12px;
    font-weight: 500;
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
    font-weight: 600;
    color: {t["accent"]};
    background-color: {t["accent_soft"]};
    border: none;
    border-radius: 9px;
    padding: 1px 6px;
}}
QLabel#ValuePill {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 12px;
    font-weight: 600;
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 7px;
    padding: 3px 9px;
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
    padding: 8px 11px;
    border: 1px solid transparent;
    border-radius: 9px;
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
    border: 1px solid {t["hairline_soft"]};
    color: {t["text_primary"]};
    font-weight: 600;
}}

/* Action Buttons — Refined Calm Pills */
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
    border: none;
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
    border: 1px solid {t["hairline_soft"]};
    border-radius: 9px;
    padding: 7px 14px;
    font-size: 12.5px;
    font-weight: 500;
}}
QPushButton#GhostBtn:hover {{
    background-color: {t["ghost_hover"]};
    border-color: {t["hairline"]};
    color: {t["text_primary"]};
}}

/* Segmented Controls — Borderless Track + Crisp Elevated Thumb */
QPushButton#SegBtn, QPushButton#FilterBtn {{
    background: transparent;
    color: {t["text_secondary"]};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#SegBtn:hover, QPushButton#FilterBtn:hover {{
    color: {t["text_primary"]};
}}
QPushButton#SegBtn[active="true"], QPushButton#FilterBtn[active="true"] {{
    background-color: {seg_active_bg};
    border: 1px solid {seg_active_bd};
    color: {t["text_primary"]};
    font-weight: 600;
}}

/* Chips & Pills */
QPushButton#ChipBtn {{
    background-color: {t["subcard_bg"]};
    color: {t["text_secondary"]};
    border: none;
    border-radius: 10px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 500;
}}
QPushButton#ChipBtn:hover {{
    background-color: {t["accent_soft"]};
    color: {t["accent"]};
}}
QPushButton#NextMemoBtn {{
    background-color: {t["card_bg"]};
    color: {t["text_secondary"]};
    border: 1px solid {t["hairline"]};
    border-radius: 13px;
    min-height: 26px;
    padding: 3px 12px;
    font-size: 11.5px;
    font-weight: 500;
}}
QPushButton#NextMemoBtn:hover {{
    border-color: {t["hairline_strong"]};
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
}}

/* Icon & Window Controls */
QPushButton#IconBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 5px;
}}
QPushButton#IconBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#DangerIconBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 5px;
}}
QPushButton#DangerIconBtn:hover {{
    background-color: {t["danger_soft"]};
}}
QPushButton#WinCtrlBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
}}
QPushButton#WinCtrlBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#WinCloseBtn {{
    background: transparent;
    border: none;
    border-radius: 8px;
}}
QPushButton#WinCloseBtn:hover {{
    background-color: {t["danger_soft"]};
}}

/* Style Picker Cards */
QPushButton#StyleCard {{
    background-color: {t["subcard_bg"]};
    border: 1.5px solid transparent;
    border-radius: 13px;
    padding: 10px 8px;
    text-align: center;
}}
QPushButton#StyleCard:hover {{
    border-color: {t["hairline_strong"]};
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
    border: 1px solid transparent;
    border-radius: 13px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#CatPillBtn:hover {{
    background-color: {t["track_bg"]};
    color: {t["text_primary"]};
}}

/* Inputs — Quiet Surface & Soft Focus Ring */
QLineEdit, QComboBox, QTimeEdit, QDateTimeEdit, QSpinBox, QTextEdit {{
    background-color: {t["input_bg"]};
    border: 1px solid {t["input_hairline"]};
    border-radius: 9px;
    padding: 7px 11px;
    font-family: {UI_FONT_FAMILY};
    font-size: 12.5px;
    color: {t["text_primary"]};
    selection-background-color: {t["accent"]};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus, QTimeEdit:focus, QDateTimeEdit:focus, QSpinBox:focus, QTextEdit:focus {{
    border: 1px solid {t["focus_ring"]};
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
    border: 1px solid {t["hairline_strong"]};
    border-radius: 10px;
    padding: 4px;
    color: {t["text_primary"]};
    selection-background-color: {t["menu_hover"]};
    selection-color: {t["text_primary"]};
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
    background-color: transparent;
    border-left: 1px solid {t["hairline_soft"]};
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QTimeEdit::up-button:hover, QTimeEdit::down-button:hover,
QDateTimeEdit::up-button:hover, QDateTimeEdit::down-button:hover {{
    background-color: {t["nav_hover"]};
}}
QSpinBox::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-position: top right;
    border-top-right-radius: 8px;
    border-bottom: 0.5px solid {t["hairline_soft"]};
}}
QSpinBox::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-position: bottom right;
    border-bottom-right-radius: 8px;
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
    selection-background-color: {t["primary_btn_bg"]};
    selection-color: {t["primary_btn_text"]};
    outline: none;
}}

/* Precision 4px Slider with Solid 14px Circle Handle */
QSlider::groove:horizontal {{
    height: 4px;
    background: {t["slider_groove"]};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {t["slider_fill"]};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {t["slider_handle"]};
    border: 1px solid {t["slider_handle_ring"]};
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: {t["slider_handle_hover"]};
}}

/* Ultra-thin 5px Soft Pill Scrollbar */
QScrollArea {{
    border: none;
    background: transparent;
}}
QWidget#EventsContainer {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 5px;
    margin: 4px 0;
}}
QScrollBar::handle:vertical {{
    background: {t["scrollbar"]};
    border-radius: 2px;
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
    height: 5px;
    margin: 0 4px;
}}
QScrollBar::handle:horizontal {{
    background: {t["scrollbar"]};
    border-radius: 2px;
    min-width: 28px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {t["scrollbar_hover"]};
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
    border-radius: 8px;
    padding: 5px 9px;
    font-family: {UI_FONT_FAMILY};
    font-size: 11.5px;
}}
"""


def build_menu_qss(theme: str | None = "light") -> str:
    t = get_tokens(theme)
    return f"""
QMenu {{
    background-color: {t["menu_bg"]};
    border: 1px solid {t["hairline_strong"]};
    border-radius: 12px;
    padding: 5px;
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
    color: {t["text_primary"]};
}}
QMenu::separator {{
    height: 1px;
    background: {t["hairline"]};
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
    norm = normalize_theme(theme)
    is_dark = norm == "dark"
    t = get_tokens(norm)
    badge_bg = hex_to_rgba(accent_hex, 0.14 if is_dark else 0.10)
    badge_border = hex_to_rgba(accent_hex, 0.24 if is_dark else 0.18)
    tinted_bg = hex_to_rgba(accent_hex, 0.15 if is_dark else 0.10)
    tinted_hover = hex_to_rgba(accent_hex, 0.22 if is_dark else 0.16)
    return f"""
QFrame#NotifCard {{
    background-color: {t["notif_bg"]};
    border: 1px solid {t["notif_border"]};
    border-radius: 16px;
}}
QFrame#NotifBadge {{
    background-color: {badge_bg};
    border: none;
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
    border: none;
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
    border: 1px solid {t["hairline_soft"]};
    border-radius: 9px;
    padding: 6px 10px;
}}
QPushButton#BtnGhost:hover {{
    background-color: {t["ghost_hover"]};
    color: {t["text_primary"]};
}}
QFrame#StandRecBox {{
    background-color: {t["subcard_bg"]};
    border: none;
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
    border: none;
    border-radius: 7px;
    padding: 2px 8px;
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
    border: none;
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
    badge_bg = hex_to_rgba(accent_hex, 0.16 if is_dark else 0.10)
    badge_border = hex_to_rgba(accent_hex, 0.30 if is_dark else 0.22)
    tinted_bg = hex_to_rgba(accent_hex, 0.16 if is_dark else 0.10)
    tinted_hover = hex_to_rgba(accent_hex, 0.23 if is_dark else 0.16)
    avoid_bg = "rgba(229, 184, 92, 0.12)" if is_dark else "rgba(180, 122, 32, 0.08)"
    avoid_hover = "rgba(229, 184, 92, 0.20)" if is_dark else "rgba(180, 122, 32, 0.14)"
    avoid_bd = "rgba(229, 184, 92, 0.28)" if is_dark else "rgba(180, 122, 32, 0.22)"
    avoid_fg = "#E5B85C" if is_dark else "#92601A"

    return f"""
QWidget#ExerciseCoachWindow {{
    background: transparent;
    font-family: {UI_FONT_FAMILY};
    color: {t["text_primary"]};
}}
QWidget#ExerciseCoachWindow QLabel, QWidget#ExerciseCoachWindow QPushButton {{
    font-family: {UI_FONT_FAMILY};
}}
QFrame#CoachShell {{
    background-color: {t["card_bg"]};
    border: 1px solid {t["shell_hairline"]};
    border-radius: 16px;
}}
QFrame#CoachShell[pulse="true"] {{
    border: 1px solid {accent_hex};
}}
QFrame#CoachBadge {{
    background-color: {badge_bg};
    border: none;
    border-radius: 9px;
}}
QLabel#CoachBadgeText {{
    font-size: 11px;
    font-weight: 600;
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
    border: none;
    border-radius: 8px;
    padding: 2px 7px;
}}
QLabel#CoachTimerBig {{
    font-family: {DISPLAY_FONT_FAMILY};
    font-size: 13px;
    font-weight: 700;
    color: {t["text_primary"]};
    background-color: {t["subcard_bg"]};
    border: none;
    border-radius: 9px;
    padding: 3px 9px;
}}
QFrame#CoachTipBox {{
    background-color: {t["subcard_bg"]};
    border: none;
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
    border: none;
    border-radius: 7px;
    padding: 3px 8px;
}}
QPushButton#CoachTipInfoBtn {{
    font-size: 11px;
    font-weight: 600;
    color: {avoid_fg};
    background-color: {avoid_bg};
    border: none;
    border-radius: 7px;
    padding: 2px 7px;
}}
QPushButton#CoachTipInfoBtn:hover {{
    background-color: {avoid_hover};
}}
QLabel#CoachCheerBanner {{
    font-size: 11.5px;
    font-weight: 600;
    color: {accent_hex};
    background-color: {badge_bg};
    border: none;
    border-radius: 8px;
    padding: 4px 10px;
}}
QPushButton#CoachStepBtn {{
    font-size: 11px;
    font-weight: 500;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 4px 8px;
}}
QPushButton#CoachStepBtn:hover {{
    background-color: {t["track_bg"]};
    color: {t["text_primary"]};
}}
QPushButton#CoachStepBtn[active="true"] {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    color: {accent_hex};
    font-weight: 600;
}}
QPushButton#CoachStepBtn[frozen="true"] {{
    background-color: {avoid_bg};
    border: 1px solid {avoid_bd};
    color: {avoid_fg};
    font-weight: 600;
}}
QPushButton#CoachWinBtn {{
    background: transparent;
    border: none;
    border-radius: 7px;
}}
QPushButton#CoachWinBtn:hover {{
    background-color: {t["nav_hover"]};
}}
QPushButton#CoachWinBtn[active="true"] {{
    background-color: {badge_bg};
}}
QPushButton#CoachCloseBtn {{
    background: transparent;
    border: none;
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
    border: none;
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
    border: 1px solid {t["hairline_soft"]};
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
    font-weight: 600;
    color: {t["text_secondary"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 4px 7px;
    min-width: 0px;
}}
QPushButton#CoachTempoBtn:hover {{
    background-color: {t["track_bg"]};
    color: {t["text_primary"]};
}}
QPushButton#CoachTempoBtn[slow="true"] {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    color: {accent_hex};
}}
QPushButton#CoachAudioBtn {{
    font-size: 11.5px;
    font-weight: 600;
    color: {t["text_muted"]};
    background-color: {t["subcard_bg"]};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 4px 7px;
    min-width: 0px;
}}
QPushButton#CoachAudioBtn:hover {{
    background-color: {t["track_bg"]};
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
}}
QPushButton#UnfreezePillBtn {{
    font-size: 10.5px;
    font-weight: 700;
    color: #FFFFFF;
    background-color: #C7821D;
    border: none;
    border-radius: 10px;
    padding: 2px 10px;
}}
QPushButton#UnfreezePillBtn:hover {{
    background-color: #D99528;
}}
QPushButton#CoachCompactExpandBtn {{
    font-size: 11px;
    font-weight: 600;
    color: {t["ghost_text"]};
    background-color: {t["ghost_bg"]};
    border: 1px solid {t["hairline_soft"]};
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
