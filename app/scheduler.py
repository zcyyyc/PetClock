"""Core sedentary timer and multi-event memo scheduler."""

from __future__ import annotations

import math
import time
from datetime import datetime, timedelta
from typing import Literal

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .activity_monitor import ActivityMonitor, WindowsActivityMonitor
from .exercises import (
    SeatedExercise,
    compute_cycle_state,
    get_exercise,
    get_routine,
    pick_recommended_exercise,
    routine_exercises,
)
from .models import AppState, MemoEvent

TimerPhase = Literal[
    "sitting",
    "paused",
    "stand_alert",
    "breaking",
    "away_resting",
    "exercising",
]


class SeatScheduler(QObject):
    """Manages sedentary countdown, break countdown, guided seated exercises, away-rest sync, and memo alerts."""

    EXERCISE_PREP_SECONDS: float = 3.0

    ticked = pyqtSignal()  # Fired every second for UI refresh
    stand_reminder_triggered = pyqtSignal(int)  # sit_minutes
    stand_alert_dismissed = pyqtSignal()  # Fired whenever leaving stand_alert
    rest_started = pyqtSignal(str)  # "manual" | "away_idle" | "away_locked"
    break_finished = pyqtSignal(int)  # break_minutes
    break_ended_early = pyqtSignal(int, bool)  # elapsed_seconds, counted_as_rest
    away_rest_resumed = pyqtSignal(int, bool)  # elapsed_seconds, counted_as_rest
    exercise_started = pyqtSignal(object)  # SeatedExercise
    exercise_step_changed = pyqtSignal(object, int, int)  # SeatedExercise, index, total
    exercise_phase_changed = pyqtSignal(object, int, bool)  # SeatedExercise, step_index, is_new_rep
    exercise_prep_tick = pyqtSignal(int)  # remaining whole seconds: 3, 2, 1
    exercise_prep_finished = pyqtSignal(object)  # SeatedExercise
    exercise_tempo_changed = pyqtSignal(float)  # 1.0 | 0.7
    exercise_finished = pyqtSignal(object, int, int, int)  # last_ex, completed_count, total_secs, vitality_gained
    exercise_cancelled = pyqtSignal()
    memo_triggered = pyqtSignal(object)  # MemoEvent
    state_changed = pyqtSignal()  # Fired on config / events / stats update

    def __init__(
        self,
        state: AppState,
        parent: QObject | None = None,
        activity_monitor: ActivityMonitor | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.activity_monitor: ActivityMonitor = activity_monitor or WindowsActivityMonitor()
        self.phase: TimerPhase = "sitting"
        self.total_seconds: int = max(60, state.settings.sit_interval_minutes * 60)
        self.remaining_seconds: int = self.total_seconds

        # Away-rest synchronization runtime state
        self.away_elapsed_seconds: int = 0
        self.away_reason: str = ""
        self._pre_away_phase: TimerPhase = "sitting"
        self._pre_away_remaining: int = self.total_seconds
        self._away_counted_via_break: bool = False
        self._lock_consecutive_ticks: int = 0
        self._last_tick_wall: datetime = datetime.now()

        # Guided seated circulation exercise runtime state
        self.exercise_queue: list[SeatedExercise] = []
        self.exercise_index: int = 0
        self.exercise_routine_name: str = ""
        self.exercise_paused: bool = False
        self.exercise_paused_by_memo: bool = False
        self.exercise_tempo: float = (
            0.7 if float(state.settings.exercise_tempo) < 0.85 else 1.0
        )
        self._in_exercise_prep: bool = False
        self._exercise_prep_total: float = 0.0
        self._exercise_prep_accum: float = 0.0
        self._exercise_prep_started_mono: float = 0.0
        self._last_prep_sec_emitted: int = 0
        self._last_emitted_phase_key: tuple[str, int, int] = ("", -1, -1)
        self._exercise_item_started_mono: float = 0.0
        self._exercise_item_accum: float = 0.0
        self._exercise_item_real_accum: float = 0.0
        self._exercise_session_elapsed: int = 0
        self._exercise_session_completed: int = 0
        self._exercise_session_vitality: int = 0
        self._pre_exercise_phase: TimerPhase = "sitting"
        self._pre_exercise_remaining: int = self.total_seconds
        self._post_exercise_grace_mono: float = 0.0

        # Initialize missing next_trigger_iso on startup
        self._normalize_events_on_startup()

        self._exercise_sync_timer = QTimer(self)
        self._exercise_sync_timer.setInterval(50)
        self._exercise_sync_timer.timeout.connect(self._on_exercise_fast_tick)

        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._on_tick)
        self._ticker.start()

    def _normalize_events_on_startup(self) -> None:
        now = datetime.now()
        dirty = False
        for ev in self.state.events:
            if ev.kind == "note" or ev.completed or not ev.enabled:
                continue
            dt = ev.next_trigger_dt()
            if ev.kind == "daily":
                # Recompute if stale from a previous day or missing
                if dt is None or dt < now - timedelta(minutes=1):
                    ev.next_trigger_iso = ev.compute_initial_next_trigger(now)
                    dirty = True
            elif ev.kind == "interval":
                if dt is None or dt <= now:
                    ev.next_trigger_iso = ev.compute_initial_next_trigger(now)
                    dirty = True
            elif ev.kind in ("once", "countdown"):
                if dt is None and ev.time_str:
                    ev.next_trigger_iso = ev.compute_initial_next_trigger(now)
                    dirty = True
        if dirty:
            self.state.save()

    # ------------------------------------------------------------------
    # Sedentary Timer Controls
    # ------------------------------------------------------------------
    @property
    def progress(self) -> float:
        """Elapsed fraction in [0.0, 1.0]."""
        if self.phase == "exercising":
            cur = self.current_exercise()
            if cur is None or cur.duration_sec <= 0:
                return 0.0
            return max(0.0, min(1.0, self.exercise_item_elapsed() / cur.duration_sec))
        if self.phase == "away_resting":
            goal = max(60, self.state.settings.break_duration_minutes * 60)
            return max(0.0, min(1.0, self.away_elapsed_seconds / goal))
        if self.total_seconds <= 0:
            return 0.0
        elapsed = self.total_seconds - self.remaining_seconds
        return max(0.0, min(1.0, elapsed / self.total_seconds))

    @staticmethod
    def _format_seconds(secs: int) -> str:
        secs = max(0, int(secs))
        hours, rem = divmod(secs, 3600)
        mins, sec = divmod(rem, 60)
        if hours > 0:
            return f"{hours:02d}:{mins:02d}:{sec:02d}"
        return f"{mins:02d}:{sec:02d}"

    def formatted_remaining(self) -> str:
        if self.phase == "exercising":
            cur = self.current_exercise()
            if cur is not None:
                return self._format_seconds(self.exercise_remaining_real_seconds())
        if self.phase == "away_resting":
            return self._format_seconds(self.away_elapsed_seconds)
        return self._format_seconds(self.remaining_seconds)

    def _clear_exercise_state(self) -> None:
        if hasattr(self, "_exercise_sync_timer") and self._exercise_sync_timer.isActive():
            self._exercise_sync_timer.stop()
        self.exercise_queue = []
        self.exercise_index = 0
        self.exercise_routine_name = ""
        self.exercise_paused = False
        self.exercise_paused_by_memo = False
        self._in_exercise_prep = False
        self._exercise_prep_total = 0.0
        self._exercise_prep_accum = 0.0
        self._exercise_prep_started_mono = 0.0
        self._last_prep_sec_emitted = 0
        self._last_emitted_phase_key = ("", -1, -1)
        self._exercise_item_started_mono = 0.0
        self._exercise_item_accum = 0.0
        self._exercise_item_real_accum = 0.0
        self._exercise_session_elapsed = 0
        self._exercise_session_completed = 0
        self._exercise_session_vitality = 0

    def _clear_away_state(self) -> None:
        self.away_elapsed_seconds = 0
        self.away_reason = ""
        self._away_counted_via_break = False

    def _dismiss_stand_if_needed(self, old_phase: TimerPhase) -> None:
        if old_phase == "stand_alert":
            self.stand_alert_dismissed.emit()

    def set_sit_interval(self, minutes: int) -> None:
        minutes = max(1, min(240, int(minutes)))
        self.state.settings.sit_interval_minutes = minutes
        self.state.save()
        if self.phase in ("sitting", "paused"):
            self.total_seconds = minutes * 60
            self.remaining_seconds = self.total_seconds
        self.state_changed.emit()
        self.ticked.emit()

    def set_break_duration(self, minutes: int) -> None:
        minutes = max(1, min(30, int(minutes)))
        self.state.settings.break_duration_minutes = minutes
        self.state.save()
        self.state_changed.emit()

    def set_auto_away_rest(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.state.settings.auto_away_rest = enabled
        self.state.save()
        if not enabled and self.phase == "away_resting":
            self.notify_user_returned(force=True)
            return
        self.state_changed.emit()

    def set_away_idle_minutes(self, minutes: int) -> None:
        minutes = max(1, min(30, int(minutes)))
        self.state.settings.away_idle_minutes = minutes
        self.state.save()
        self.state_changed.emit()

    def toggle_pause(self) -> None:
        if self.phase == "exercising":
            self.toggle_exercise_pause()
            return
        if self.phase == "sitting":
            self.phase = "paused"
        elif self.phase == "paused":
            self.phase = "sitting"
        self.state_changed.emit()
        self.ticked.emit()

    def reset_sit_timer(self) -> None:
        old_phase = self.phase
        self._clear_away_state()
        self._clear_exercise_state()
        self.phase = "sitting"
        self.total_seconds = max(60, self.state.settings.sit_interval_minutes * 60)
        self.remaining_seconds = self.total_seconds
        self._dismiss_stand_if_needed(old_phase)
        if old_phase == "exercising":
            self.exercise_cancelled.emit()
        self.state_changed.emit()
        self.ticked.emit()

    def snooze_stand_reminder(self, minutes: int | None = None) -> None:
        old_phase = self.phase
        self._clear_away_state()
        self._clear_exercise_state()
        snooze_min = max(1, int(minutes or self.state.settings.snooze_minutes))
        self.phase = "sitting"
        self.total_seconds = snooze_min * 60
        self.remaining_seconds = self.total_seconds
        self._dismiss_stand_if_needed(old_phase)
        if old_phase == "exercising":
            self.exercise_cancelled.emit()
        self.state_changed.emit()
        self.ticked.emit()

    def start_break(self) -> None:
        old_phase = self.phase
        self._clear_away_state()
        self._clear_exercise_state()
        self.phase = "breaking"
        self.total_seconds = max(60, self.state.settings.break_duration_minutes * 60)
        self.remaining_seconds = self.total_seconds
        self._dismiss_stand_if_needed(old_phase)
        if old_phase == "exercising":
            self.exercise_cancelled.emit()
        self.rest_started.emit("manual")
        self.state_changed.emit()
        self.ticked.emit()

    def finish_break_early(self) -> None:
        """End a manual break early, counting it if at least 1 minute elapsed."""
        if self.phase != "breaking":
            return
        elapsed = max(0, self.total_seconds - self.remaining_seconds)
        counted = False
        if elapsed >= 60:
            self.state.stats.ensure_today()
            self.state.stats.stand_count += 1
            self.state.stats.break_minutes += max(1, elapsed // 60)
            self.state.save()
            counted = True
        self._clear_away_state()
        self.phase = "sitting"
        self.total_seconds = max(60, self.state.settings.sit_interval_minutes * 60)
        self.remaining_seconds = self.total_seconds
        self.break_ended_early.emit(elapsed, counted)
        self.state_changed.emit()
        self.ticked.emit()

    def complete_stand_up(self, counted_break_minutes: int = 0) -> None:
        """Mark that the user stood up / stretched and restart the sit cycle."""
        self.state.stats.ensure_today()
        self.state.stats.stand_count += 1
        if counted_break_minutes > 0:
            self.state.stats.break_minutes += counted_break_minutes
        self.state.save()
        self.reset_sit_timer()

    def _enter_away_rest(
        self,
        reason: str,
        initial_elapsed: int,
        counted_via_break: bool = False,
    ) -> None:
        old_phase = self.phase
        self._pre_away_phase = (
            old_phase if old_phase in ("sitting", "stand_alert") else "sitting"
        )
        self._pre_away_remaining = self.remaining_seconds
        self.phase = "away_resting"
        self.away_reason = reason
        self.away_elapsed_seconds = max(0, int(initial_elapsed))
        self._away_counted_via_break = counted_via_break
        self._dismiss_stand_if_needed(old_phase)
        self.rest_started.emit(reason)
        self.state_changed.emit()
        self.ticked.emit()

    def notify_user_returned(self, force: bool = False) -> None:
        """Exit away_resting and synchronize the sedentary timer upon user return."""
        if self.phase != "away_resting":
            return
        elapsed = self.away_elapsed_seconds
        break_goal = max(60, self.state.settings.break_duration_minutes * 60)
        counted = self._away_counted_via_break or (elapsed >= break_goal)
        already_counted = self._away_counted_via_break
        prev_phase = self._pre_away_phase
        prev_remaining = self._pre_away_remaining

        self._clear_away_state()
        self._lock_consecutive_ticks = 0

        restore_stand_alert = False
        if counted:
            if not already_counted:
                self.state.stats.ensure_today()
                self.state.stats.stand_count += 1
                self.state.stats.break_minutes += min(30, max(1, elapsed // 60))
                self.state.save()
            self.phase = "sitting"
            self.total_seconds = max(60, self.state.settings.sit_interval_minutes * 60)
            self.remaining_seconds = self.total_seconds
        else:
            self.phase = prev_phase
            if self.phase == "sitting":
                self.total_seconds = max(
                    60, self.state.settings.sit_interval_minutes * 60
                )
                self.remaining_seconds = max(
                    1, min(self.total_seconds, prev_remaining)
                )
            else:
                self.remaining_seconds = 0
                restore_stand_alert = True

        self.away_rest_resumed.emit(elapsed, counted)
        if restore_stand_alert:
            self.stand_reminder_triggered.emit(
                self.state.settings.sit_interval_minutes
            )
        self.state_changed.emit()
        self.ticked.emit()

    def trigger_stand_test(self) -> None:
        """Manually trigger a sedentary reminder right away (for preview/testing)."""
        if self.phase == "exercising":
            self._clear_exercise_state()
            self.exercise_cancelled.emit()
        self.phase = "stand_alert"
        self.remaining_seconds = 0
        self.stand_reminder_triggered.emit(self.state.settings.sit_interval_minutes)
        self.state_changed.emit()
        self.ticked.emit()

    # ------------------------------------------------------------------
    # Guided Seated Circulation Exercise Engine
    # ------------------------------------------------------------------
    def current_exercise(self) -> SeatedExercise | None:
        if self.phase != "exercising" or not self.exercise_queue:
            return None
        if 0 <= self.exercise_index < len(self.exercise_queue):
            return self.exercise_queue[self.exercise_index]
        return None

    def is_exercise_prepping(self) -> bool:
        return self.phase == "exercising" and self._in_exercise_prep

    def exercise_prep_remaining(self) -> float:
        """Remaining seconds in the 3-2-1 prep posture buffer."""
        if not self.is_exercise_prepping():
            return 0.0
        if self.exercise_paused:
            return max(0.0, self._exercise_prep_total - self._exercise_prep_accum)
        elapsed = self._exercise_prep_accum + max(
            0.0, time.monotonic() - self._exercise_prep_started_mono
        )
        return max(0.0, self._exercise_prep_total - elapsed)

    def exercise_item_elapsed(self) -> float:
        """High-resolution logical elapsed seconds inside the current exercise item (tempo-synced)."""
        if self.phase != "exercising" or self._in_exercise_prep:
            return 0.0
        if self.exercise_paused:
            return max(0.0, self._exercise_item_accum)
        return max(
            0.0,
            self._exercise_item_accum
            + max(0.0, time.monotonic() - self._exercise_item_started_mono)
            * self.exercise_tempo,
        )

    def exercise_item_real_elapsed(self) -> float:
        """True active wall-clock seconds spent in the current exercise item across tempo switches."""
        if self.phase != "exercising" or self._in_exercise_prep:
            return 0.0
        if self.exercise_paused:
            return max(0.0, self._exercise_item_real_accum)
        return max(
            0.0,
            self._exercise_item_real_accum
            + max(0.0, time.monotonic() - self._exercise_item_started_mono),
        )

    def exercise_remaining_real_seconds(self) -> int:
        """Wall-clock remaining seconds for the current exercise item (accounts for 0.7x tempo)."""
        cur = self.current_exercise()
        if cur is None:
            return 0
        tempo = max(0.5, float(self.exercise_tempo))
        if self._in_exercise_prep:
            return max(1, int(math.ceil(cur.duration_sec / tempo)))
        logical_rem = max(0.0, cur.duration_sec - self.exercise_item_elapsed())
        return max(0, int(math.ceil(logical_rem / tempo)))

    def set_exercise_tempo(self, tempo: float) -> None:
        """Switch exercise playback speed between 1.0x and 0.7x without any timeline jump."""
        norm = 0.7 if float(tempo) < 0.85 else 1.0
        if abs(norm - self.exercise_tempo) < 1e-6:
            return
        if (
            self.phase == "exercising"
            and not self.exercise_paused
            and not self._in_exercise_prep
        ):
            now_m = time.monotonic()
            real_dt = max(0.0, now_m - self._exercise_item_started_mono)
            self._exercise_item_accum += real_dt * self.exercise_tempo
            self._exercise_item_real_accum += real_dt
            self._exercise_item_started_mono = now_m
        self.exercise_tempo = norm
        self.state.settings.exercise_tempo = norm
        self.state.save()
        if self.phase == "exercising":
            self.remaining_seconds = self.exercise_remaining_real_seconds()
        self.exercise_tempo_changed.emit(norm)
        self.state_changed.emit()
        self.ticked.emit()

    def toggle_exercise_tempo(self) -> float:
        nxt = 0.7 if self.exercise_tempo >= 0.85 else 1.0
        self.set_exercise_tempo(nxt)
        return self.exercise_tempo

    def _begin_current_exercise_clock(self, with_prep: bool | None = None) -> None:
        cur = self.current_exercise()
        now_m = time.monotonic()
        use_prep = (
            bool(self.state.settings.exercise_prep_enabled)
            if with_prep is None
            else bool(with_prep)
        )
        self._exercise_item_accum = 0.0
        self._exercise_item_real_accum = 0.0
        self._exercise_item_started_mono = now_m
        self.exercise_paused = False
        self.exercise_paused_by_memo = False
        self._last_emitted_phase_key = ("", -1, -1)

        if use_prep:
            self._in_exercise_prep = True
            self._exercise_prep_total = self.EXERCISE_PREP_SECONDS
            self._exercise_prep_accum = 0.0
            self._exercise_prep_started_mono = now_m
            self._last_prep_sec_emitted = int(math.ceil(self._exercise_prep_total))
        else:
            self._in_exercise_prep = False
            self._exercise_prep_total = 0.0
            self._exercise_prep_accum = 0.0
            self._exercise_prep_started_mono = now_m
            self._last_prep_sec_emitted = 0

        if cur is not None:
            self.total_seconds = max(1, cur.duration_sec)
            self.remaining_seconds = self.exercise_remaining_real_seconds()
        if not self._exercise_sync_timer.isActive():
            self._exercise_sync_timer.start()

    def skip_exercise_prep(self) -> None:
        """Immediately skip the 3-second prep countdown and begin the active exercise."""
        if self.phase != "exercising" or not self._in_exercise_prep:
            return
        now_m = time.monotonic()
        self._in_exercise_prep = False
        self._exercise_prep_accum = self._exercise_prep_total
        self._exercise_item_accum = 0.0
        self._exercise_item_real_accum = 0.0
        self._exercise_item_started_mono = now_m
        self.exercise_paused = False
        self.exercise_paused_by_memo = False
        cur = self.current_exercise()
        if cur is not None:
            self.remaining_seconds = self.exercise_remaining_real_seconds()
            self._last_emitted_phase_key = (cur.id, 0, 1)
            self.exercise_prep_finished.emit(cur)
            self.exercise_phase_changed.emit(cur, 0, True)
        self.state_changed.emit()
        self.ticked.emit()

    def start_exercise_list(
        self, exercises: list[SeatedExercise], routine_name: str = ""
    ) -> bool:
        if not exercises:
            return False
        old_phase = self.phase
        if old_phase in ("sitting", "paused", "stand_alert"):
            self._pre_exercise_phase = old_phase
            self._pre_exercise_remaining = self.remaining_seconds
        elif old_phase != "exercising":
            self._pre_exercise_phase = "sitting"
            self._pre_exercise_remaining = max(
                60, self.state.settings.sit_interval_minutes * 60
            )

        self._clear_away_state()
        self._clear_exercise_state()
        self.exercise_queue = list(exercises)
        self.exercise_index = 0
        self.exercise_routine_name = routine_name
        self.phase = "exercising"
        self._begin_current_exercise_clock()
        self._dismiss_stand_if_needed(old_phase)

        cur = self.exercise_queue[0]
        self.exercise_started.emit(cur)
        if self._in_exercise_prep:
            self.exercise_prep_tick.emit(self._last_prep_sec_emitted)
        else:
            self._last_emitted_phase_key = (cur.id, 0, 1)
            self.exercise_phase_changed.emit(cur, 0, True)
        self.state_changed.emit()
        self.ticked.emit()
        return True

    def start_exercise(self, exercise_id: str) -> bool:
        ex = get_exercise(exercise_id)
        if ex is None:
            return False
        return self.start_exercise_list([ex], routine_name="")

    def start_routine(self, routine_id: str) -> bool:
        routine = get_routine(routine_id)
        if routine is None:
            return False
        exs = routine_exercises(routine)
        if not exs:
            return False
        return self.start_exercise_list(exs, routine_name=routine.name)

    def start_random_exercise(self, exclude_id: str = "") -> SeatedExercise:
        ex = pick_recommended_exercise(
            self.state.settings.recent_exercises,
            self.state.settings.favorite_exercises,
            exclude_id=exclude_id,
        )
        self.start_exercise_list([ex], routine_name="")
        return ex

    def _pause_exercise_clock(self) -> None:
        now_m = time.monotonic()
        if self._in_exercise_prep:
            self._exercise_prep_accum += max(0.0, now_m - self._exercise_prep_started_mono)
        else:
            real_dt = max(0.0, now_m - self._exercise_item_started_mono)
            self._exercise_item_accum += real_dt * self.exercise_tempo
            self._exercise_item_real_accum += real_dt
        self.exercise_paused = True

    def _resume_exercise_clock(self) -> None:
        now_m = time.monotonic()
        if self._in_exercise_prep:
            self._exercise_prep_started_mono = now_m
        else:
            self._exercise_item_started_mono = now_m
        self.exercise_paused = False

    def toggle_exercise_pause(self) -> None:
        if self.phase != "exercising":
            return
        self.exercise_paused_by_memo = False
        if not self.exercise_paused:
            self._pause_exercise_clock()
        else:
            self._resume_exercise_clock()
        self.state_changed.emit()
        self.ticked.emit()

    def pause_exercise_for_memo(self) -> None:
        """Auto-pause active exercise when a memo triggers so countdown never drains unseen."""
        if self.phase != "exercising" or self.exercise_paused:
            return
        self._pause_exercise_clock()
        self.exercise_paused_by_memo = True
        self.state_changed.emit()
        self.ticked.emit()

    def resume_exercise_after_memo(self) -> None:
        """Automatically resume exercise ONLY if it was auto-paused by a memo alert."""
        if (
            self.phase != "exercising"
            or not self.exercise_paused
            or not self.exercise_paused_by_memo
        ):
            return
        self.exercise_paused_by_memo = False
        self._resume_exercise_clock()
        self.state_changed.emit()
        self.ticked.emit()

    def _on_exercise_fast_tick(self) -> None:
        if self.phase != "exercising":
            self._exercise_sync_timer.stop()
            return
        self._advance_exercise_runtime()

    def _advance_exercise_runtime(self) -> None:
        if self.phase != "exercising":
            return
        cur_ex = self.current_exercise()
        if cur_ex is None:
            self.stop_exercise()
            return
        if self.exercise_paused:
            return

        if self._in_exercise_prep:
            prep_rem = self.exercise_prep_remaining()
            if prep_rem <= 0.0:
                now_m = time.monotonic()
                self._in_exercise_prep = False
                self._exercise_prep_accum = self._exercise_prep_total
                self._exercise_item_accum = 0.0
                self._exercise_item_real_accum = 0.0
                self._exercise_item_started_mono = now_m
                self.remaining_seconds = self.exercise_remaining_real_seconds()
                self._last_emitted_phase_key = (cur_ex.id, 0, 1)
                self.exercise_prep_finished.emit(cur_ex)
                self.exercise_phase_changed.emit(cur_ex, 0, True)
                self.state_changed.emit()
                self.ticked.emit()
            else:
                prep_ceil = int(math.ceil(prep_rem))
                if 1 <= prep_ceil < self._last_prep_sec_emitted:
                    self._last_prep_sec_emitted = prep_ceil
                    self.exercise_prep_tick.emit(prep_ceil)
            return

        el = self.exercise_item_elapsed()
        self.remaining_seconds = self.exercise_remaining_real_seconds()
        if el >= cur_ex.duration_sec:
            done_real = max(
                cur_ex.duration_sec,
                int(round(self.exercise_item_real_elapsed())),
            )
            self._record_exercise_completion(cur_ex, done_real, cur_ex.vitality_reward)
            if self.exercise_index + 1 < len(self.exercise_queue):
                self.exercise_index += 1
                self._begin_current_exercise_clock()
                nxt_ex = self.exercise_queue[self.exercise_index]
                self.exercise_step_changed.emit(
                    nxt_ex, self.exercise_index, len(self.exercise_queue)
                )
                if self._in_exercise_prep:
                    self.exercise_prep_tick.emit(self._last_prep_sec_emitted)
                else:
                    self._last_emitted_phase_key = (nxt_ex.id, 0, 1)
                    self.exercise_phase_changed.emit(nxt_ex, 0, True)
                self.state_changed.emit()
                self.ticked.emit()
            else:
                self._finish_exercise_session(cur_ex)
            return

        cyc = compute_cycle_state(cur_ex, el)
        key = (cur_ex.id, cyc.step_index, cyc.rep_number)
        if key != self._last_emitted_phase_key:
            is_new_rep = cyc.step_index == 0
            self._last_emitted_phase_key = key
            self.exercise_phase_changed.emit(cur_ex, cyc.step_index, is_new_rep)

    def _record_exercise_completion(
        self, ex: SeatedExercise, done_seconds: int, vitality: int
    ) -> None:
        self.state.stats.ensure_today()
        self.state.stats.exercise_count += 1
        self.state.stats.exercise_seconds += max(1, int(done_seconds))
        self.state.stats.vitality_points += max(1, int(vitality))
        rec = [r for r in self.state.settings.recent_exercises if r != ex.id]
        rec.append(ex.id)
        self.state.settings.recent_exercises = rec[-8:]
        self._exercise_session_completed += 1
        self._exercise_session_elapsed += max(1, int(done_seconds))
        self._exercise_session_vitality += max(1, int(vitality))
        self.state.save()

    def _finish_exercise_session(self, last_ex: SeatedExercise) -> None:
        completed_cnt = max(1, self._exercise_session_completed)
        total_secs = max(1, self._exercise_session_elapsed)
        total_vit = max(1, self._exercise_session_vitality)

        self.state.stats.ensure_today()
        self.state.stats.stand_count += 1
        self.state.stats.break_minutes += max(1, int(round(total_secs / 60.0)))
        self.state.save()

        self._clear_exercise_state()
        self._clear_away_state()
        self._post_exercise_grace_mono = time.monotonic()

        self.total_seconds = max(60, self.state.settings.sit_interval_minutes * 60)
        self.remaining_seconds = self.total_seconds
        self.phase = (
            "sitting" if self.state.settings.auto_restart_after_break else "paused"
        )
        self.exercise_finished.emit(last_ex, completed_cnt, total_secs, total_vit)
        self.state_changed.emit()
        self.ticked.emit()

    def next_or_swap_exercise(self) -> None:
        """Advance to the next item in a routine, or swap to a fresh single exercise."""
        if self.phase != "exercising" or not self.exercise_queue:
            return
        cur = self.current_exercise()
        if self.exercise_index + 1 < len(self.exercise_queue):
            self.exercise_index += 1
            self._begin_current_exercise_clock()
            nxt = self.exercise_queue[self.exercise_index]
            self.exercise_step_changed.emit(
                nxt, self.exercise_index, len(self.exercise_queue)
            )
            if self._in_exercise_prep:
                self.exercise_prep_tick.emit(self._last_prep_sec_emitted)
            else:
                self._last_emitted_phase_key = (nxt.id, 0, 1)
                self.exercise_phase_changed.emit(nxt, 0, True)
            self.state_changed.emit()
            self.ticked.emit()
            return

        # Single exercise (or last item): swap to a fresh recommended exercise
        exclude = cur.id if cur is not None else ""
        fresh = pick_recommended_exercise(
            self.state.settings.recent_exercises,
            self.state.settings.favorite_exercises,
            exclude_id=exclude,
        )
        self.exercise_queue = [fresh]
        self.exercise_index = 0
        self.exercise_routine_name = ""
        self._begin_current_exercise_clock()
        self.exercise_step_changed.emit(fresh, 0, 1)
        if self._in_exercise_prep:
            self.exercise_prep_tick.emit(self._last_prep_sec_emitted)
        else:
            self._last_emitted_phase_key = (fresh.id, 0, 1)
            self.exercise_phase_changed.emit(fresh, 0, True)
        self.state_changed.emit()
        self.ticked.emit()

    def finish_exercise_early(self) -> None:
        """Finish current seated exercise session early; credit if >= 15s total active."""
        if self.phase != "exercising":
            return
        cur = self.current_exercise()
        logical_elapsed = self.exercise_item_elapsed()
        real_cur_elapsed = int(round(self.exercise_item_real_elapsed()))
        total_active = self._exercise_session_elapsed + real_cur_elapsed
        if cur is not None and (total_active >= 15 or self._exercise_session_completed > 0):
            if real_cur_elapsed >= 15 or self._exercise_session_completed == 0:
                ratio = min(1.0, max(0.35, logical_elapsed / max(1, cur.duration_sec)))
                vit = max(4, int(round(cur.vitality_reward * ratio)))
                self._record_exercise_completion(cur, max(15, real_cur_elapsed), vit)
            self._finish_exercise_session(cur)
            return
        self.stop_exercise()

    def stop_exercise(self) -> None:
        """Cancel/exit seated exercise; credit if items were already completed, else restore timer."""
        if self.phase != "exercising":
            return
        cur = self.current_exercise()
        if self._exercise_session_completed > 0 and cur is not None:
            self._finish_exercise_session(cur)
            return

        prev_phase = self._pre_exercise_phase
        prev_rem = self._pre_exercise_remaining
        self._clear_exercise_state()
        self._post_exercise_grace_mono = time.monotonic()

        if prev_phase == "stand_alert":
            self.phase = "stand_alert"
            self.remaining_seconds = 0
            self.exercise_cancelled.emit()
            self.stand_reminder_triggered.emit(
                self.state.settings.sit_interval_minutes
            )
        else:
            self.phase = "paused" if prev_phase == "paused" else "sitting"
            self.total_seconds = max(60, self.state.settings.sit_interval_minutes * 60)
            self.remaining_seconds = max(1, min(self.total_seconds, prev_rem))
            self.exercise_cancelled.emit()
        self.state_changed.emit()
        self.ticked.emit()

    def toggle_favorite_exercise(self, exercise_id: str) -> bool:
        favs = self.state.settings.favorite_exercises
        if exercise_id in favs:
            favs.remove(exercise_id)
            is_fav = False
        else:
            favs.append(exercise_id)
            is_fav = True
        self.state.save()
        self.state_changed.emit()
        return is_fav

    # ------------------------------------------------------------------
    # Multi-Event Memo CRUD
    # ------------------------------------------------------------------
    def add_event(self, ev: MemoEvent) -> MemoEvent:
        ev.next_trigger_iso = ev.compute_initial_next_trigger()
        self.state.events.insert(0, ev)
        self.state.save()
        self.state_changed.emit()
        return ev

    def update_event(self, updated: MemoEvent) -> None:
        for idx, existing in enumerate(self.state.events):
            if existing.id == updated.id:
                updated.next_trigger_iso = updated.compute_initial_next_trigger()
                self.state.events[idx] = updated
                self.state.save()
                self.state_changed.emit()
                return

    def delete_event(self, event_id: str) -> None:
        self.state.events = [e for e in self.state.events if e.id != event_id]
        self.state.save()
        self.state_changed.emit()

    def toggle_event_enabled(self, event_id: str, enabled: bool) -> None:
        for ev in self.state.events:
            if ev.id == event_id:
                ev.enabled = enabled
                if enabled and not ev.completed:
                    ev.next_trigger_iso = ev.compute_initial_next_trigger()
                else:
                    ev.next_trigger_iso = ""
                self.state.save()
                self.state_changed.emit()
                return

    def toggle_event_completed(self, event_id: str, completed: bool) -> None:
        for ev in self.state.events:
            if ev.id == event_id:
                was_completed = ev.completed
                ev.completed = completed
                if completed:
                    ev.next_trigger_iso = ""
                    if not was_completed:
                        self.state.stats.ensure_today()
                        self.state.stats.memo_completed += 1
                else:
                    if ev.enabled:
                        ev.next_trigger_iso = ev.compute_initial_next_trigger()
                self.state.save()
                self.state_changed.emit()
                return

    def snooze_event(self, event_id: str, minutes: int = 5) -> None:
        now = datetime.now()
        for ev in self.state.events:
            if ev.id == event_id:
                ev.completed = False
                ev.enabled = True
                ev.next_trigger_iso = (now + timedelta(minutes=max(1, minutes))).isoformat(
                    timespec="seconds"
                )
                self.state.save()
                self.state_changed.emit()
                return

    def next_upcoming_event(self) -> tuple[MemoEvent, datetime] | None:
        now = datetime.now()
        best: tuple[MemoEvent, datetime] | None = None
        for ev in self.state.events:
            if not ev.enabled or ev.completed or ev.kind == "note":
                continue
            dt = ev.next_trigger_dt()
            if dt is None or dt < now - timedelta(seconds=5):
                continue
            if best is None or dt < best[1]:
                best = (ev, dt)
        return best

    # ------------------------------------------------------------------
    # 1-Second Tick Loop
    # ------------------------------------------------------------------
    def _on_tick(self) -> None:
        self.state.stats.ensure_today()
        now = datetime.now()
        wall_gap = (now - self._last_tick_wall).total_seconds()
        self._last_tick_wall = now

        skip_phase_tick = False
        break_decremented_by_gap = False

        # 0. Detect OS sleep / hibernate wake jump
        if wall_gap >= 30.0:
            if self.phase == "exercising" and not self.exercise_paused:
                # Freeze exercise right where user left off instead of auto-completing across OS sleep
                if self._in_exercise_prep:
                    self._exercise_prep_started_mono += wall_gap
                else:
                    self._exercise_item_started_mono += wall_gap
                self._pause_exercise_clock()
                self.state_changed.emit()
                skip_phase_tick = True
            elif self.phase == "away_resting":
                self.away_elapsed_seconds += int(wall_gap)
            elif self.state.settings.auto_away_rest:
                if self.phase == "breaking":
                    self.remaining_seconds = max(
                        0, self.remaining_seconds - int(wall_gap)
                    )
                    break_decremented_by_gap = True
                elif self.phase in ("sitting", "stand_alert") and wall_gap >= max(
                    60, self.state.settings.away_idle_minutes * 60
                ):
                    break_goal = max(
                        60, self.state.settings.break_duration_minutes * 60
                    )
                    if wall_gap >= break_goal:
                        old_phase = self.phase
                        self.state.stats.stand_count += 1
                        self.state.stats.break_minutes += min(
                            30, max(1, int(wall_gap) // 60)
                        )
                        self.state.save()
                        self._clear_away_state()
                        self.phase = "sitting"
                        self.total_seconds = max(
                            60, self.state.settings.sit_interval_minutes * 60
                        )
                        self.remaining_seconds = self.total_seconds
                        self._dismiss_stand_if_needed(old_phase)
                        self.away_rest_resumed.emit(int(wall_gap), True)
                        self.state_changed.emit()
                        skip_phase_tick = True

        # 0.5. Query OS user activity / lock state for automatic co-rest sync
        is_locked = False
        idle_secs = 0.0
        user_away_now = False
        if self.state.settings.auto_away_rest:
            is_locked = self.activity_monitor.is_screen_locked()
            idle_secs = self.activity_monitor.idle_seconds()
            self._lock_consecutive_ticks = (
                self._lock_consecutive_ticks + 1 if is_locked else 0
            )
            idle_threshold = max(60, self.state.settings.away_idle_minutes * 60)
            # Prevent false away-rest right after hands-free seated exercises
            if self._post_exercise_grace_mono > 0.0:
                if idle_secs < 5.0:
                    self._post_exercise_grace_mono = 0.0
                    effective_idle = idle_secs
                else:
                    since_finish = max(
                        0.0, time.monotonic() - self._post_exercise_grace_mono
                    )
                    effective_idle = min(idle_secs, since_finish)
            else:
                effective_idle = idle_secs
            user_away_now = (self._lock_consecutive_ticks >= 3) or (
                effective_idle >= idle_threshold
            )

            if not skip_phase_tick:
                if self.phase == "away_resting":
                    if not is_locked and idle_secs < 5.0:
                        self.notify_user_returned()
                        skip_phase_tick = True
                    elif wall_gap < 30.0:
                        self.away_elapsed_seconds += 1
                        skip_phase_tick = True
                elif self.phase in ("sitting", "stand_alert") and user_away_now:
                    reason = (
                        "away_locked"
                        if self._lock_consecutive_ticks >= 3
                        else "away_idle"
                    )
                    self._enter_away_rest(reason, max(3, int(effective_idle)))
                    skip_phase_tick = True
        else:
            self._lock_consecutive_ticks = 0
            if self.phase == "away_resting":
                self.notify_user_returned(force=True)
                skip_phase_tick = True

        # 1. Sedentary / Break / Guided Exercise countdown
        if not skip_phase_tick:
            if self.phase == "exercising":
                self._advance_exercise_runtime()
            elif self.phase == "sitting":
                if self.remaining_seconds > 0:
                    self.remaining_seconds -= 1
                if self.remaining_seconds <= 0:
                    self.phase = "stand_alert"
                    self.stand_reminder_triggered.emit(
                        self.state.settings.sit_interval_minutes
                    )
                    self.state_changed.emit()
            elif self.phase == "breaking":
                if not break_decremented_by_gap and self.remaining_seconds > 0:
                    self.remaining_seconds -= 1
                if self.remaining_seconds <= 0:
                    break_mins = self.state.settings.break_duration_minutes
                    self.state.stats.stand_count += 1
                    self.state.stats.break_minutes += break_mins
                    self.state.save()
                    if (
                        self.state.settings.auto_restart_after_break
                        and self.state.settings.auto_away_rest
                        and user_away_now
                    ):
                        reason = (
                            "away_locked"
                            if self._lock_consecutive_ticks >= 3
                            else "away_idle"
                        )
                        self._enter_away_rest(
                            reason,
                            break_mins * 60,
                            counted_via_break=True,
                        )
                    else:
                        if self.state.settings.auto_restart_after_break:
                            self.phase = "sitting"
                            self.total_seconds = max(
                                60, self.state.settings.sit_interval_minutes * 60
                            )
                            self.remaining_seconds = self.total_seconds
                        else:
                            self.phase = "paused"
                            self.total_seconds = max(
                                60, self.state.settings.sit_interval_minutes * 60
                            )
                            self.remaining_seconds = self.total_seconds
                        self.break_finished.emit(break_mins)
                        self.state_changed.emit()

        # 2. Check due memo events
        dirty = False
        due_events: list[MemoEvent] = []
        for ev in self.state.events:
            if not ev.enabled or ev.completed or ev.kind == "note":
                continue
            dt = ev.next_trigger_dt()
            if dt is None:
                continue
            if now >= dt:
                due_events.append(ev)
                if ev.kind == "daily":
                    ev.last_triggered_date = now.strftime("%Y-%m-%d")
                    ev.next_trigger_iso = ev.compute_initial_next_trigger(
                        now + timedelta(seconds=2)
                    )
                elif ev.kind == "interval":
                    mins = max(1, int(ev.interval_minutes))
                    ev.next_trigger_iso = (now + timedelta(minutes=mins)).isoformat(
                        timespec="seconds"
                    )
                else:  # once | countdown
                    ev.completed = True
                    ev.next_trigger_iso = ""
                dirty = True

        if dirty:
            self.state.save()
            self.state_changed.emit()

        if due_events and self.phase == "exercising" and not self.exercise_paused:
            self.pause_exercise_for_memo()

        for ev in due_events:
            self.memo_triggered.emit(ev)

        self.ticked.emit()
