"""Data models and JSON persistence for PetClock desktop pet."""

from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

EventKind = Literal["once", "daily", "interval", "countdown", "note"]
EventCategory = Literal["健康", "工作", "会议", "生活", "其他"]

CATEGORY_COLORS: dict[str, str] = {
    "健康": "#10B981",
    "工作": "#6366F1",
    "会议": "#A855F7",
    "生活": "#06B6D4",
    "其他": "#F59E0B",
}


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_app_root() -> Path:
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_user_data_dir() -> Path:
    override = os.environ.get("PETCLOCK_DATA_DIR", "").strip()
    if override:
        d = Path(override)
    elif is_frozen():
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        d = (Path(base) / "PetClock") if base else (Path.home() / ".petclock")
    else:
        d = Path(__file__).resolve().parent.parent / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_data_path() -> Path:
    return get_user_data_dir() / "state.json"


def get_custom_avatars_dir() -> Path:
    d = get_user_data_dir() / "custom_avatars"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_models_dir() -> Path:
    d = get_user_data_dir() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_bundled_models_dir() -> Path:
    return get_app_root() / "assets" / "models"


@dataclass
class MemoEvent:
    """A memo or scheduled reminder event."""

    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    title: str = ""
    note: str = ""
    kind: EventKind = "once"  # once | daily | interval | countdown | note
    category: EventCategory = "工作"
    enabled: bool = True
    completed: bool = False
    # For 'once': ISO string "YYYY-MM-DD HH:MM"
    # For 'daily': "HH:MM"
    time_str: str = ""
    # For 'daily': restrict to Mon-Fri
    workdays_only: bool = False
    # For 'interval' or 'countdown': minutes
    interval_minutes: int = 30
    # Runtime ISO timestamp of next scheduled firing ("YYYY-MM-DDTHH:MM:SS")
    next_trigger_iso: str = ""
    # Last date triggered ("YYYY-MM-DD") to avoid double-triggering daily events
    last_triggered_date: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    def compute_initial_next_trigger(self, now: datetime | None = None) -> str:
        """Compute the next trigger timestamp ISO string based on kind."""
        now = now or datetime.now()
        if not self.enabled or self.completed or self.kind == "note":
            return ""

        if self.kind == "once":
            try:
                target = datetime.strptime(self.time_str.strip(), "%Y-%m-%d %H:%M")
            except ValueError:
                return ""
            return target.isoformat(timespec="seconds")

        if self.kind == "daily":
            try:
                parts = self.time_str.strip().split(":")
                hour, minute = int(parts[0]), int(parts[1])
            except (ValueError, IndexError):
                return ""
            candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            today_str = now.strftime("%Y-%m-%d")
            if candidate <= now or self.last_triggered_date == today_str:
                candidate += timedelta(days=1)
            if self.workdays_only:
                while candidate.weekday() >= 5:  # Sat=5, Sun=6
                    candidate += timedelta(days=1)
            return candidate.isoformat(timespec="seconds")

        if self.kind in ("interval", "countdown"):
            mins = max(1, int(self.interval_minutes))
            target = now + timedelta(minutes=mins)
            return target.isoformat(timespec="seconds")

        return ""

    def next_trigger_dt(self) -> datetime | None:
        if not self.next_trigger_iso:
            return None
        try:
            return datetime.fromisoformat(self.next_trigger_iso)
        except ValueError:
            return None

    def schedule_summary(self) -> str:
        if self.kind == "note":
            return "普通备忘"
        if self.kind == "once":
            return f"定点 {self.time_str}"
        if self.kind == "daily":
            suffix = "（工作日）" if self.workdays_only else "（每天）"
            return f"每日 {self.time_str}{suffix}"
        if self.kind == "interval":
            return f"每 {self.interval_minutes} 分钟循环"
        if self.kind == "countdown":
            dt = self.next_trigger_dt()
            if dt and not self.completed:
                return f"倒计时至 {dt.strftime('%H:%M')}"
            return f"{self.interval_minutes} 分钟倒计时"
        return ""


@dataclass
class AppSettings:
    """User preferences for the desktop pet and sedentary timer."""

    sit_interval_minutes: int = 30
    break_duration_minutes: int = 3
    snooze_minutes: int = 5
    auto_restart_after_break: bool = True
    auto_away_rest: bool = True
    away_idle_minutes: int = 2
    sound_enabled: bool = True
    sound_volume: float = 0.75
    reminder_sound_style: str = "kawaii_bubble"  # kawaii_bubble | music_box | marimba_pop
    always_on_top: bool = True
    show_clock_pill: bool = True
    dock_mode: str = "hover"  # always | hover | hidden
    free_roam: bool = True  # Autonomous walking, hopping & playful behaviors
    pet_scale: float = 1.0  # 0.75 to 1.6
    pet_opacity: float = 1.0  # 0.5 to 1.0
    pet_x: int = -1  # -1 means auto-place bottom-right
    pet_y: int = -1
    pet_style: str = "juhuali_yise"  # juhuali_yise | juhuali_normal | shiba | capybara | mink | red_panda | lop_bunny | custom
    custom_skin_path: str = ""  # Optional custom PNG/GIF/WebP skin (active processed file)
    custom_source_path: str = ""  # Original unedited photo path for re-editing in Studio
    custom_avatar_style: str = "sticker"  # sticker | acrylic | cutout | crystal_orb | polaroid
    custom_matting_engine: str = "silueta"  # silueta | u2netp | grabcut | none
    custom_border_px: int = 10  # 0..18
    custom_border_color: str = "#FFFFFF"
    custom_edge_softness: float = 0.35  # 0.0..1.0
    custom_decontaminate: float = 0.85  # 0.0..1.0
    custom_jelly_strength: float = 1.0  # 0.0..1.5
    custom_enable_3d_tilt: bool = True
    custom_auto_palette: bool = True
    custom_palette: list[str] = field(default_factory=list)
    custom_crop_zoom: float = 1.0  # 0.6..2.4
    custom_crop_dx: float = 0.0  # -1.0..1.0
    custom_crop_dy: float = 0.0  # -1.0..1.0
    pet_name: str = "异色菊花梨"
    ui_theme: str = "light"  # light | dark
    favorite_exercises: list[str] = field(default_factory=list)
    recent_exercises: list[str] = field(default_factory=list)
    coach_window_x: int = -1
    coach_window_y: int = -1
    coach_window_mode: str = "standard"  # standard | wide | compact
    exercise_tempo: float = 1.0  # 1.0 | 0.7
    exercise_prep_enabled: bool = True
    exercise_sound_enabled: bool = True
    exercise_voice_enabled: bool = True


@dataclass
class DailyStats:
    """Daily stand-up, seated circulation exercise & stretch statistics."""

    date_str: str = field(default_factory=lambda: date.today().isoformat())
    stand_count: int = 0
    break_minutes: int = 0
    memo_completed: int = 0
    exercise_count: int = 0
    exercise_seconds: int = 0
    vitality_points: int = 0

    def ensure_today(self) -> None:
        today = date.today().isoformat()
        if self.date_str != today:
            self.date_str = today
            self.stand_count = 0
            self.break_minutes = 0
            self.memo_completed = 0
            self.exercise_count = 0
            self.exercise_seconds = 0
            self.vitality_points = 0


@dataclass
class AppState:
    """Top-level persisted application state."""

    settings: AppSettings = field(default_factory=AppSettings)
    events: list[MemoEvent] = field(default_factory=list)
    stats: DailyStats = field(default_factory=DailyStats)

    def save(self, path: Path | None = None) -> None:
        target = path or get_data_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "settings": asdict(self.settings),
            "events": [asdict(ev) for ev in self.events],
            "stats": asdict(self.stats),
        }
        tmp_path = target.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, target)

    @classmethod
    def load(cls, path: Path | None = None) -> "AppState":
        target = path or get_data_path()
        if not target.exists():
            state = cls()
            state.stats.ensure_today()
            return state
        try:
            with open(target, "r", encoding="utf-8") as f:
                raw: dict[str, Any] = json.load(f)
        except (OSError, json.JSONDecodeError):
            state = cls()
            state.stats.ensure_today()
            return state

        settings_raw = raw.get("settings", {})
        valid_settings = {
            k: v for k, v in settings_raw.items() if k in AppSettings.__dataclass_fields__
        }
        if "pet_style" in valid_settings:
            ps_val = str(valid_settings["pet_style"]).strip()
            if ps_val not in (
                "juhuali_yise",
                "juhuali_normal",
                "shiba",
                "capybara",
                "mink",
                "red_panda",
                "lop_bunny",
                "custom",
            ):
                valid_settings["pet_style"] = "juhuali_yise"
            else:
                valid_settings["pet_style"] = ps_val
        for list_key in ("favorite_exercises", "recent_exercises", "custom_palette"):
            if list_key in valid_settings:
                val = valid_settings[list_key]
                valid_settings[list_key] = (
                    [str(x) for x in val if isinstance(x, str)]
                    if isinstance(val, list)
                    else []
                )
        if "custom_avatar_style" in valid_settings:
            cas = str(valid_settings["custom_avatar_style"])
            if cas not in ("sticker", "acrylic", "cutout", "crystal_orb", "polaroid"):
                valid_settings["custom_avatar_style"] = "sticker"
        if "custom_matting_engine" in valid_settings:
            cme = str(valid_settings["custom_matting_engine"])
            if cme not in ("silueta", "u2netp", "grabcut", "none"):
                valid_settings["custom_matting_engine"] = "silueta"
        if "custom_border_px" in valid_settings:
            try:
                valid_settings["custom_border_px"] = max(0, min(18, int(valid_settings["custom_border_px"])))
            except (TypeError, ValueError):
                valid_settings["custom_border_px"] = 10
        if "custom_border_color" in valid_settings:
            bc = str(valid_settings["custom_border_color"]).strip()
            if not (bc.startswith("#") and len(bc) in (7, 9)):
                valid_settings["custom_border_color"] = "#FFFFFF"
            else:
                valid_settings["custom_border_color"] = bc
        for fkey, lo, hi, default_v in [
            ("custom_edge_softness", 0.0, 1.0, 0.35),
            ("custom_decontaminate", 0.0, 1.0, 0.85),
            ("custom_jelly_strength", 0.0, 1.5, 1.0),
            ("custom_crop_zoom", 0.6, 2.4, 1.0),
            ("custom_crop_dx", -1.0, 1.0, 0.0),
            ("custom_crop_dy", -1.0, 1.0, 0.0),
        ]:
            if fkey in valid_settings:
                try:
                    fv = float(valid_settings[fkey])
                except (TypeError, ValueError):
                    fv = default_v
                valid_settings[fkey] = max(lo, min(hi, fv))
        for bkey in ("custom_enable_3d_tilt", "custom_auto_palette"):
            if bkey in valid_settings:
                valid_settings[bkey] = bool(valid_settings[bkey])
        if "reminder_sound_style" in valid_settings:
            st_val = str(valid_settings["reminder_sound_style"])
            if st_val not in ("kawaii_bubble", "music_box", "marimba_pop"):
                valid_settings["reminder_sound_style"] = "kawaii_bubble"
        if "dock_mode" in settings_raw:
            dm_val = str(valid_settings.get("dock_mode", ""))
            if dm_val not in ("always", "hover", "hidden"):
                dm_val = "always" if bool(valid_settings.get("show_clock_pill", True)) else "hover"
            valid_settings["dock_mode"] = dm_val
        else:
            valid_settings["dock_mode"] = (
                "always" if bool(valid_settings.get("show_clock_pill", True)) else "hover"
            )
        valid_settings["show_clock_pill"] = valid_settings["dock_mode"] == "always"
        if "coach_window_mode" in valid_settings:
            mode_val = str(valid_settings["coach_window_mode"])
            if mode_val not in ("standard", "wide", "compact"):
                valid_settings["coach_window_mode"] = "standard"
        if "exercise_tempo" in valid_settings:
            try:
                tv = float(valid_settings["exercise_tempo"])
            except (TypeError, ValueError):
                tv = 1.0
            valid_settings["exercise_tempo"] = 0.7 if tv < 0.85 else 1.0
        for bool_key in ("exercise_sound_enabled", "exercise_voice_enabled"):
            if bool_key in valid_settings:
                val = valid_settings[bool_key]
                if isinstance(val, str):
                    valid_settings[bool_key] = val.strip().lower() not in (
                        "0",
                        "false",
                        "no",
                        "off",
                        "",
                    )
                elif val is None:
                    valid_settings[bool_key] = True
                else:
                    valid_settings[bool_key] = bool(val)
        settings = AppSettings(**valid_settings)

        events: list[MemoEvent] = []
        for ev_raw in raw.get("events", []):
            if not isinstance(ev_raw, dict):
                continue
            valid_ev = {
                k: v for k, v in ev_raw.items() if k in MemoEvent.__dataclass_fields__
            }
            events.append(MemoEvent(**valid_ev))

        stats_raw = raw.get("stats", {})
        valid_stats = {
            k: v for k, v in stats_raw.items() if k in DailyStats.__dataclass_fields__
        }
        stats = DailyStats(**valid_stats)
        stats.ensure_today()

        return cls(settings=settings, events=events, stats=stats)


def custom_config_from_settings(settings: AppSettings) -> dict[str, Any]:
    """Build a clean rendering config dict for custom live 2.5D avatars."""
    return {
        "avatar_style": settings.custom_avatar_style,
        "matting_engine": settings.custom_matting_engine,
        "border_px": settings.custom_border_px,
        "border_color": settings.custom_border_color,
        "edge_softness": settings.custom_edge_softness,
        "decontaminate": settings.custom_decontaminate,
        "jelly_strength": settings.custom_jelly_strength,
        "enable_3d_tilt": settings.custom_enable_3d_tilt,
        "auto_palette": settings.custom_auto_palette,
        "palette": list(settings.custom_palette),
        "crop_zoom": settings.custom_crop_zoom,
        "crop_dx": settings.custom_crop_dx,
        "crop_dy": settings.custom_crop_dy,
    }
