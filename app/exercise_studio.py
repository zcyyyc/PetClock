"""Minimalist Seated Exercise Studio featuring 3D matte-clay artwork & live 60 FPS preview."""

from __future__ import annotations

import math
import time

from PyQt6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .alert_cards import load_alert_card_pixmap, rounded_top_rect_path
from .chibi_renderer import ChibiRenderer
from .exercise_coach_window import (
    _accent_hi,
    _clamp01,
    _ease_out_cubic,
    _mix_color,
    _paint_ambient_motes,
    _paint_glow_wave_border,
    _paint_stage_glass_rim,
)
from .exercise_guide_renderer import ExerciseGuideRenderer
from .exercises import (
    EXERCISE_CATEGORIES,
    EXERCISE_CATEGORY_COLORS,
    EXERCISE_ROUTINES,
    EXERCISES,
    ExerciseRoutine,
    SeatedExercise,
    compute_cycle_state,
    pick_recommended_exercise,
    routine_total_seconds,
)
from .icons import IconName, draw_vector_icon, make_icon
from .models import AppState, custom_config_from_settings
from .scheduler import SeatScheduler
from .theme import DISPLAY_FONT_FAMILY, get_tokens, hex_to_rgba, normalize_theme

_UI_FONT_NAME = "Microsoft YaHei UI"
_NUM_FONT_NAME = "Segoe UI"
_CLAY_ASPECT = 744.0 / 462.0  # Exact native ratio (~1.61:1) of assets/alert_cards/*.jpg

_ROUTINE_DISPLAY_META: dict[str, tuple[str, IconName, bool]] = {
    "lower_circulation": ("下肢回血流", "activity", True),
    "neck_shoulder_relief": ("肩颈解压操", "sparkles", False),
    "stealth_meeting": ("静音摸鱼操", "hide", True),
    "eye_brain_refresh": ("护眼醒脑波", "eye", False),
    "full_desk_recharge": ("全身满血操", "flame", False),
}

_SHORT_CAT_LABELS: dict[str, str] = {
    "下肢循环": "下肢",
    "肩颈放松": "肩颈",
    "腰背舒展": "腰背",
    "手腕上肢": "手腕",
    "呼吸护眼": "护眼",
}


def _fmt_mmss(seconds: int) -> str:
    """Compact tabular duration like `2:21` or `48s`."""
    secs = max(0, int(seconds))
    mins, rem = divmod(secs, 60)
    if mins <= 0:
        return f"{rem}s"
    return f"{mins}:{rem:02d}"


def _primary_ink(is_dark: bool) -> QColor:
    return QColor("#F2F2EE" if is_dark else "#1D2026")


def _primary_fg(is_dark: bool) -> QColor:
    return QColor("#14171D" if is_dark else "#FFFFFF")


def _exercise_tooltip(ex: SeatedExercise) -> str:
    lines = [
        f"{ex.name} · {ex.duration_sec}s · +{ex.vitality_reward} 活力",
        ex.benefit,
        ex.how_to,
        f"注意：{ex.avoid_tip}",
    ]
    return "\n".join(line for line in lines if line)


def _paint_cover_pixmap(
    painter: QPainter,
    rect: QRectF,
    pm: QPixmap | None,
    *,
    is_dark: bool,
    zoom: float = 1.0,
    fallback_hex: str = "#64748B",
    top_scrim_px: float = 34.0,
    top_scrim_alpha: int = 26,
    dark_glaze_alpha: int = 84,
) -> None:
    """Cover-crop a studio clay illustration into `rect` with calm dark-mode obsidian glaze."""
    if pm is not None and not pm.isNull():
        pw, ph = max(1.0, float(pm.width())), max(1.0, float(pm.height()))
        base_scale = max(rect.width() / pw, rect.height() / ph)
        eff_scale = base_scale * max(1.0, zoom)
        dw, dh = pw * eff_scale, ph * eff_scale
        dx = min(rect.left(), max(rect.right() - dw, rect.center().x() - dw * 0.5))
        dy = min(rect.top(), max(rect.bottom() - dh, rect.center().y() - dh * 0.5))
        painter.drawPixmap(QRectF(dx, dy, dw, dh), pm, QRectF(0.0, 0.0, pw, ph))

        if is_dark:
            painter.fillRect(rect, QBrush(QColor(12, 15, 22, dark_glaze_alpha)))
            vig = QRadialGradient(
                rect.center(), max(rect.width(), rect.height()) * 0.74
            )
            vig.setColorAt(0.0, QColor(12, 15, 22, 0))
            vig.setColorAt(0.68, QColor(12, 15, 22, 22))
            vig.setColorAt(1.0, QColor(8, 10, 16, 92))
            painter.fillRect(rect, QBrush(vig))
        else:
            if top_scrim_px > 1.0 and top_scrim_alpha > 0:
                sh = min(top_scrim_px, rect.height() * 0.45)
                scrim = QLinearGradient(0.0, rect.top(), 0.0, rect.top() + sh)
                scrim.setColorAt(0.0, QColor(16, 20, 28, top_scrim_alpha))
                scrim.setColorAt(1.0, QColor(16, 20, 28, 0))
                painter.fillRect(
                    QRectF(rect.left(), rect.top(), rect.width(), sh), QBrush(scrim)
                )
            vig = QRadialGradient(
                rect.center(), max(rect.width(), rect.height()) * 0.80
            )
            vig.setColorAt(0.0, QColor(0, 0, 0, 0))
            vig.setColorAt(0.76, QColor(0, 0, 0, 0))
            vig.setColorAt(1.0, QColor(20, 18, 16, 18))
            painter.fillRect(rect, QBrush(vig))
    else:
        ac = QColor(fallback_hex)
        bg = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        if is_dark:
            bg.setColorAt(0.0, _mix_color(ac, QColor("#1A202E"), 0.76))
            bg.setColorAt(1.0, QColor("#121620"))
        else:
            bg.setColorAt(0.0, _mix_color(ac, QColor("#FFFFFF"), 0.78))
            bg.setColorAt(1.0, _mix_color(ac, QColor("#F4F5F7"), 0.86))
        painter.fillRect(rect, QBrush(bg))
        rad = min(rect.width(), rect.height()) * 0.24
        orb = QRadialGradient(
            QPointF(rect.center().x() - rad * 0.28, rect.center().y() - rad * 0.3),
            rad * 1.45,
        )
        orb.setColorAt(0.0, QColor("#FFFFFF") if not is_dark else _mix_color(ac, QColor("#FFFFFF"), 0.35))
        orb.setColorAt(1.0, _mix_color(ac, QColor("#181C26" if is_dark else "#EAECEF"), 0.45))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(orb))
        painter.drawEllipse(rect.center(), rad, rad)


def _paint_frosted_pill(
    painter: QPainter,
    rect: QRectF,
    is_dark: bool,
    *,
    hovered: bool = False,
    radius: float | None = None,
) -> None:
    r = rect.height() * 0.5 if radius is None else radius
    if is_dark:
        bg = QColor(24, 29, 40, 212 if hovered else 176)
        bd = QColor(255, 255, 255, 58 if hovered else 36)
    else:
        bg = QColor(255, 255, 255, 238 if hovered else 204)
        bd = QColor(17, 19, 24, 28 if hovered else 18)
    painter.setPen(QPen(bd, 0.9))
    painter.setBrush(QBrush(bg))
    painter.drawRoundedRect(rect, r, r)


class DualPreviewStageWidget(QWidget):
    """Gallery hero stage combining 3D matte-clay cover art, live 60 FPS guide & companion ring."""

    preview_cycle_updated = pyqtSignal(int, float)

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self._theme = normalize_theme(theme)
        self._exercise: SeatedExercise = EXERCISES[0]
        self._page_active: bool = False
        self._frozen_step_idx: int | None = None
        self._preview_accum: float = 0.0
        self._preview_last_mono: float = time.monotonic()

        # Default to serene matte-clay showcase; auto-switches to live guide on step freeze or toggle
        self._stage_mode: str = "clay"
        self._mode_btn_rect = QRectF()
        self._mode_btn_hovered: bool = False
        self._stage_hovered: bool = False
        self.setMouseTracking(True)

        self._freeze_blend: float = 0.0
        self._beat_wave_t: float = 1.0
        self._beat_strength: float = 0.0
        self._last_preview_step: int = -1
        self._ring_prog: float = 0.0
        self._anim_t: float = 0.0
        self._last_paint_mono: float = time.monotonic()

        self.guide_renderer = ExerciseGuideRenderer()
        self.chibi_renderer = ChibiRenderer()
        self.chibi_renderer.set_style(
            state.settings.pet_style,
            state.settings.custom_skin_path,
            custom_config=custom_config_from_settings(state.settings),
        )
        self.setFixedHeight(192)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_tick)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def sync_style(self) -> None:
        self.chibi_renderer.set_style(
            self.state.settings.pet_style,
            self.state.settings.custom_skin_path,
            custom_config=custom_config_from_settings(self.state.settings),
        )
        self.update()

    def set_exercise(self, ex: SeatedExercise) -> None:
        if ex.id != self._exercise.id:
            self._exercise = ex
            self._frozen_step_idx = None
            self._stage_mode = "clay"
            self._freeze_blend = 0.0
            self._preview_accum = 0.0
            self._anim_t = 0.0
            self._last_preview_step = -1
            self._ring_prog = 0.0
            self._beat_wave_t = 1.0
            self._preview_last_mono = time.monotonic()
            if ex.cycle_steps:
                self.chibi_renderer.trigger_exercise_beat_kick(
                    ex.anim_id, ex.cycle_steps[0].anim_phase, strong=True
                )
            self._sync_timer()
            self.update()

    def set_frozen_step(self, step_idx: int | None) -> None:
        was_frozen = self._frozen_step_idx
        self._frozen_step_idx = step_idx
        if step_idx is not None:
            self._stage_mode = "guide"
        target = 1.0 if step_idx is not None else 0.0
        if not self._page_active or not self.isVisible():
            self._freeze_blend = target
        self._preview_last_mono = time.monotonic()
        if step_idx is None and was_frozen is not None and self._exercise.cycle_steps:
            ex = self._exercise
            live_cur = self.scheduler.current_exercise()
            is_live = (
                self.scheduler.phase == "exercising"
                and live_cur is not None
                and live_cur.id == ex.id
                and not self.scheduler.is_exercise_prepping()
            )
            elapsed = (
                self.scheduler.exercise_item_elapsed() if is_live else self._preview_accum
            )
            cyc = compute_cycle_state(ex, elapsed)
            self.chibi_renderer.trigger_exercise_beat_kick(
                ex.anim_id, cyc.step.anim_phase, strong=False
            )
        self._sync_timer()
        self.update()

    def set_active(self, active: bool) -> None:
        self._page_active = bool(active)
        self._preview_last_mono = time.monotonic()
        self._sync_timer()

    def _needs_transition_ticks(self) -> bool:
        target_freeze = 1.0 if self._frozen_step_idx is not None else 0.0
        return abs(self._freeze_blend - target_freeze) > 0.015 or self._beat_wave_t < 1.0

    def _sync_timer(self) -> None:
        win = self.window()
        win_minimized = bool(win is not None and win.isMinimized())
        should_run = (
            self._page_active
            and self.isVisible()
            and not win_minimized
            and (self._frozen_step_idx is None or self._needs_transition_ticks())
        )
        if should_run and not self._timer.isActive():
            self._preview_last_mono = time.monotonic()
            self._timer.start()
        elif not should_run and self._timer.isActive():
            self._timer.stop()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._preview_last_mono))
        self._preview_last_mono = now
        if self._frozen_step_idx is None:
            self._preview_accum += dt * max(0.5, self.scheduler.exercise_tempo)

        target_f = 1.0 if self._frozen_step_idx is not None else 0.0
        if abs(target_f - self._freeze_blend) > 0.004:
            self._freeze_blend += (target_f - self._freeze_blend) * (
                1.0 - math.exp(-dt * 15.0)
            )
        else:
            self._freeze_blend = target_f

        if self._beat_wave_t < 1.0:
            self._beat_wave_t = min(1.0, self._beat_wave_t + dt / 0.56)

        ex = self._exercise
        if self._frozen_step_idx is None:
            live_cur = self.scheduler.current_exercise()
            is_live = (
                self.scheduler.phase == "exercising"
                and live_cur is not None
                and live_cur.id == ex.id
                and not self.scheduler.is_exercise_prepping()
            )
            elapsed = (
                self.scheduler.exercise_item_elapsed() if is_live else self._preview_accum
            )
            cyc = compute_cycle_state(ex, elapsed)
            if self._last_preview_step != -1 and cyc.step_index != self._last_preview_step:
                self._beat_wave_t = 0.0
                self._beat_strength = 0.72
                self.chibi_renderer.trigger_exercise_beat_kick(
                    ex.anim_id,
                    cyc.step.anim_phase,
                    strong=(cyc.step_index == 0),
                )
            self._last_preview_step = cyc.step_index
            self.preview_cycle_updated.emit(cyc.step_index, cyc.step_progress)
        elif not self._needs_transition_ticks():
            self._sync_timer()

        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        in_btn = self._mode_btn_rect.contains(event.position())
        if in_btn != self._mode_btn_hovered:
            self._mode_btn_hovered = in_btn
            self.setCursor(
                QCursor(
                    Qt.CursorShape.PointingHandCursor
                    if in_btn
                    else Qt.CursorShape.ArrowCursor
                )
            )
            self.setToolTip("切换动态示范" if self._stage_mode == "clay" else "返回艺术封面")
            self.update()
        super().mouseMoveEvent(event)

    def enterEvent(self, event: QEvent) -> None:
        self._stage_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._stage_hovered = False
        if self._mode_btn_hovered:
            self._mode_btn_hovered = False
            self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        self.setToolTip("")
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._mode_btn_rect.contains(event.position())
        ):
            self._stage_mode = "guide" if self._stage_mode == "clay" else "clay"
            self.setToolTip("切换动态示范" if self._stage_mode == "clay" else "返回艺术封面")
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._sync_timer()

    def paintEvent(self, event: QPaintEvent) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_paint_mono))
        self._last_paint_mono = now

        t_tok = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        ex = self._exercise
        cat_hex = EXERCISE_CATEGORY_COLORS.get(ex.category, "#10B981")
        accent = QColor(cat_hex)
        accent_hi = _accent_hi(accent, is_dark)
        amber = QColor("#F59E0B")
        amber_hi = QColor("#FCD34D")

        live_cur = self.scheduler.current_exercise()
        is_live = (
            self.scheduler.phase == "exercising"
            and live_cur is not None
            and live_cur.id == ex.id
            and not self.scheduler.is_exercise_prepping()
        )
        frozen = self._frozen_step_idx is not None
        paused = is_live and self.scheduler.exercise_paused
        tempo = max(0.5, float(self.scheduler.exercise_tempo))
        live_unpaused = (not paused) and (not frozen)
        self._anim_t += dt * (tempo if live_unpaused else 1.0)
        anim_t = self._anim_t

        fk = 1.0 if frozen else 0.0
        bloom_fk = _ease_out_cubic(self._freeze_blend) if self._page_active else fk
        ring_col = amber if frozen else accent
        ring_hi = amber_hi if frozen else accent_hi

        if frozen and self._frozen_step_idx is not None:
            idx = max(0, min(len(ex.cycle_steps) - 1, self._frozen_step_idx))
            step = ex.cycle_steps[idx]
            step_phase = step.anim_phase
            step_prog = 0.72
            pill_txt = f"{step.label} · 定格"
        else:
            elapsed = (
                self.scheduler.exercise_item_elapsed() if is_live else self._preview_accum
            )
            cyc = compute_cycle_state(ex, elapsed)
            step_phase = cyc.step.anim_phase
            step_prog = cyc.step_progress
            rem_s = max(1, int(math.ceil(cyc.step_remaining_sec / tempo)))
            pill_txt = (
                f"{cyc.step.label} · 暂停"
                if paused
                else f"{cyc.step.label} · {rem_s}s"
            )

        if step_prog < self._ring_prog - 0.35 or frozen:
            self._ring_prog = step_prog
        else:
            self._ring_prog += (step_prog - self._ring_prog) * (
                1.0 - math.exp(-dt * 18.0)
            )

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        mote_t = 0.0 if (paused or frozen) else anim_t
        show_clay = self._stage_mode == "clay" and not frozen

        if ex.view_mode == "vision_field" and not show_clay:
            guide_r = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
            self.guide_renderer.render(
                painter,
                guide_r,
                exercise=ex,
                step_phase=step_phase,
                step_progress=step_prog,
                t=anim_t,
                theme=self._theme,
                paused=paused,
                frozen=frozen,
                detail_level="full",
                draw_backdrop=True,
            )
            _paint_stage_glass_rim(painter, guide_r, 13.0, is_dark)

            pet_sz = min(84.0, h * 0.44)
            pet_seat = QRectF(w - pet_sz - 9.0, h - pet_sz - 8.0, pet_sz, pet_sz)
            seat_bg = QColor(t_tok["card_bg"])
            seat_bg.setAlpha(210 if is_dark else 230)
            bd_c = _mix_color(QColor(t_tok["card_border"]), ring_col, 0.25 + 0.45 * fk)
            painter.setPen(QPen(bd_c, 1.0))
            painter.setBrush(QBrush(seat_bg))
            painter.drawRoundedRect(pet_seat, 13.0, 13.0)

            rcx, rcy = pet_seat.center().x(), pet_seat.center().y()
            rr = min(pet_seat.width(), pet_seat.height()) * 0.43
            rrect = QRectF(rcx - rr, rcy - rr, rr * 2.0, rr * 2.0)
            tr_c = QColor(ring_col)
            tr_c.setAlpha(36 if is_dark else 28)
            painter.setPen(QPen(tr_c, 1.9))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rrect)
            eff_p = 1.0 if frozen else max(0.02, self._ring_prog)
            painter.setPen(
                QPen(
                    ring_hi if is_dark else ring_col,
                    2.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawArc(rrect, 90 * 16, -int(round(eff_p * 360.0 * 16.0)))

            self.chibi_renderer.render(
                painter,
                pet_seat.adjusted(2.0, 2.0, -2.0, -2.0),
                pose="exercise",
                t=anim_t,
                facing_right=False,
                exercise_anim_id=ex.anim_id,
                exercise_step_phase=step_phase,
                exercise_step_progress=step_prog,
                exercise_paused=paused,
                exercise_frozen=frozen,
                exercise_suppress_orb=True,
                exercise_suppress_ring=True,
            )
        else:
            gap = 10.0
            # Size left pane near exact 1.61:1 clay art aspect so heads & feet never clip
            ideal_left = (h - 1.0) * _CLAY_ASPECT
            guide_w = max(180.0, min(ideal_left, w - 148.0 - gap))
            pet_w = max(130.0, w - guide_w - gap - 1.0)
            guide_r = QRectF(0.5, 0.5, guide_w, h - 1.0)
            pet_seat = QRectF(guide_w + gap + 0.5, 0.5, pet_w, h - 1.0)

            if show_clay:
                painter.save()
                clip = QPainterPath()
                clip.addRoundedRect(guide_r, 13.0, 13.0)
                painter.setClipPath(clip)
                breathe = 0.5 - 0.5 * math.cos(2.0 * math.pi * (anim_t / 6.8))
                zoom = 1.01 + 0.015 * breathe + (0.022 if self._stage_hovered else 0.0)
                _paint_cover_pixmap(
                    painter,
                    guide_r,
                    load_alert_card_pixmap(ex.id),
                    is_dark=is_dark,
                    zoom=zoom,
                    fallback_hex=cat_hex,
                    top_scrim_px=34.0,
                    top_scrim_alpha=18,
                    dark_glaze_alpha=76,
                )
                painter.restore()
                edge_col = QColor(255, 255, 255, 18) if is_dark else QColor(17, 19, 24, 16)
                painter.setPen(QPen(edge_col, 1.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(guide_r, 13.0, 13.0)
            else:
                self.guide_renderer.render(
                    painter,
                    guide_r,
                    exercise=ex,
                    step_phase=step_phase,
                    step_progress=step_prog,
                    t=anim_t,
                    theme=self._theme,
                    paused=paused,
                    frozen=frozen,
                    detail_level="full",
                    draw_backdrop=True,
                )
                _paint_ambient_motes(
                    painter,
                    guide_r,
                    ring_col,
                    ring_hi,
                    mote_t,
                    is_dark,
                    dim_factor=0.35 if (paused or frozen) else 0.85,
                )
                _paint_stage_glass_rim(painter, guide_r, 13.0, is_dark)

            self._paint_preview_pet_seat(
                painter,
                pet_seat,
                ex,
                step_phase,
                step_prog,
                anim_t,
                ring_col,
                ring_hi,
                fk,
                is_dark,
                t_tok,
                paused,
                frozen,
            )

        if not show_clay and (frozen or bloom_fk > 0.02):
            rim_k = max(0.78 if frozen else 0.0, bloom_fk)
            f_rim = QColor(amber_hi if is_dark else amber)
            f_rim.setAlpha(int(round((160 if is_dark else 132) * rim_k)))
            painter.setPen(QPen(f_rim, 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(
                guide_r.adjusted(0.8, 0.8, -0.8, -0.8), 12.5, 12.5
            )
            if frozen and bloom_fk < 0.96:
                wave_a = int(round((68 if is_dark else 42) * (1.0 - bloom_fk)))
                w_col = QColor(amber_hi)
                w_col.setAlpha(wave_a)
                painter.setPen(QPen(w_col, 4.0))
                painter.drawRoundedRect(
                    guide_r.adjusted(1.4, 1.4, -1.4, -1.4), 12.0, 12.0
                )

        if not show_clay and self._beat_wave_t < 1.0 and not frozen:
            _paint_glow_wave_border(
                painter,
                guide_r,
                13.0,
                accent,
                accent_hi,
                self._beat_wave_t,
                self._beat_strength * 0.68,
                is_dark,
            )

        # In live guide mode show minimal whisper pill; keep clay art completely serene & unobstructed
        if not show_clay:
            self._paint_preview_pill(
                painter,
                guide_r,
                pill_txt,
                ring_col,
                ring_hi,
                is_dark,
                t_tok,
                paused or frozen,
                now,
            )

        # Crisp frosted circular mode-toggle icon button (never overlaps guide_renderer badges!)
        btn_sz = 28.0
        if show_clay:
            bx = guide_r.right() - btn_sz - 10.0
            by = guide_r.top() + 10.0
        elif ex.view_mode == "vision_field":
            pet_sz = min(84.0, h * 0.44)
            bx = guide_r.right() - pet_sz - btn_sz - 18.0
            by = guide_r.bottom() - btn_sz - 8.0
        else:
            bx = guide_r.right() - btn_sz - 9.0
            by = guide_r.bottom() - btn_sz - 8.0
        self._mode_btn_rect = QRectF(bx, by, btn_sz, btn_sz)
        _paint_frosted_pill(
            painter, self._mode_btn_rect, is_dark, hovered=self._mode_btn_hovered
        )
        ic_name: IconName = "activity" if show_clay else "image"
        ic_col = QColor("#F3F5F9" if is_dark else "#1D2026")
        if self._mode_btn_hovered:
            ic_col = accent_hi if is_dark else accent
        draw_vector_icon(
            painter,
            ic_name,
            self._mode_btn_rect.adjusted(7.0, 7.0, -7.0, -7.0),
            ic_col,
            1.95,
        )

    def _paint_preview_pet_seat(
        self,
        painter: QPainter,
        pet_seat: QRectF,
        ex: SeatedExercise,
        step_phase: str,
        step_prog: float,
        now: float,
        ring_col: QColor,
        ring_hi: QColor,
        freeze_k: float,
        is_dark: bool,
        t_tok: dict,
        chibi_paused: bool,
        frozen: bool,
    ) -> None:
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(pet_seat, 13.0, 13.0)

        bg_grad = QLinearGradient(
            pet_seat.left(), pet_seat.top(), pet_seat.left(), pet_seat.bottom()
        )
        if is_dark:
            bg_grad.setColorAt(0.0, QColor(t_tok["subcard_bg"]))
            bg_grad.setColorAt(1.0, QColor(t_tok["card_bg"]))
        else:
            bg_grad.setColorAt(0.0, _mix_color(QColor(t_tok["subcard_bg"]), QColor("#FFFFFF"), 0.55))
            bg_grad.setColorAt(1.0, QColor(t_tok["subcard_bg"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg_grad))
        painter.drawPath(clip)

        painter.save()
        painter.setClipPath(clip)

        pet_box = pet_seat.adjusted(6.0, 10.0, -6.0, -10.0)
        rcx, rcy = pet_box.center().x(), pet_box.center().y()
        spot = QRadialGradient(
            QPointF(rcx, rcy), max(pet_seat.width(), pet_seat.height()) * 0.60
        )
        sc = QColor(ring_col)
        sc.setAlpha(36 if is_dark else 20)
        spot.setColorAt(0.0, sc)
        spot.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(spot))
        painter.drawRect(pet_seat)

        ring_r = min(pet_box.width(), pet_box.height()) * 0.46
        ring_rect = QRectF(rcx - ring_r, rcy - ring_r, ring_r * 2.0, ring_r * 2.0)

        tr_c = QColor(t_tok["ring_track"])
        tr_c.setAlpha(155 if is_dark else 190)
        painter.setPen(QPen(tr_c, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(ring_rect)

        eff_prog = 1.0 if frozen else max(0.015, self._ring_prog)
        span = -int(round(eff_prog * 360.0 * 16.0))
        arc_grad = QLinearGradient(
            ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom()
        )
        arc_grad.setColorAt(0.0, ring_col)
        arc_grad.setColorAt(1.0, ring_hi)
        painter.setPen(
            QPen(QBrush(arc_grad), 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawArc(ring_rect, 90 * 16, span)

        if not frozen and eff_prog > 0.01:
            tip_ang = math.radians(-90.0 + eff_prog * 360.0)
            tx = rcx + math.cos(tip_ang) * ring_r
            ty = rcy + math.sin(tip_ang) * ring_r
            og = QColor(ring_hi)
            og.setAlpha(82 if is_dark else 64)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(og))
            painter.drawEllipse(QPointF(tx, ty), 4.4, 4.4)
            painter.setBrush(QBrush(ring_hi))
            painter.drawEllipse(QPointF(tx, ty), 2.4, 2.4)

        ped_y = rcy + ring_r * 0.56
        ped_rx = min(pet_seat.width() * 0.30, 34.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 62 if is_dark else 18)))
        painter.drawEllipse(QPointF(rcx, ped_y + 1.0), ped_rx * 0.62, 3.2)

        self.chibi_renderer.render(
            painter,
            pet_box.adjusted(4.0, 4.0, -4.0, -4.0),
            pose="exercise",
            t=now,
            facing_right=False,
            exercise_anim_id=ex.anim_id,
            exercise_step_phase=step_phase,
            exercise_step_progress=step_prog,
            exercise_paused=chibi_paused,
            exercise_frozen=frozen,
            exercise_suppress_ring=True,
        )
        painter.restore()

        bd_col = _mix_color(
            QColor(t_tok["card_border"]), ring_col, 0.50 * freeze_k
        )
        if freeze_k < 0.05:
            bd_col.setAlpha(155 if is_dark else 180)
        painter.setPen(QPen(bd_col, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(pet_seat, 13.0, 13.0)
        painter.restore()

    def _paint_preview_pill(
        self,
        painter: QPainter,
        guide_r: QRectF,
        pill_txt: str,
        pill_col: QColor,
        pill_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        static_mode: bool,
        now: float,
    ) -> None:
        painter.save()
        font = QFont(_UI_FONT_NAME, 8, QFont.Weight.DemiBold)
        painter.setFont(font)
        tw = painter.fontMetrics().horizontalAdvance(pill_txt)
        pw = min(guide_r.width() - 18.0, tw + 26.0)
        ph = 21.0
        pr = QRectF(guide_r.left() + 9.0, guide_r.bottom() - ph - 8.0, pw, ph)
        _paint_frosted_pill(painter, pr, is_dark)

        fg = pill_hi if is_dark else pill_col
        dot_x = pr.left() + 10.0
        dot_y = pr.center().y()
        breath = 0.45 if static_mode else (0.55 + 0.45 * math.sin(now * 3.6))
        halo = QColor(fg)
        halo.setAlpha(int(round(48 + 46 * breath)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(dot_x, dot_y), 4.0, 4.0)
        painter.setBrush(QBrush(fg))
        painter.drawEllipse(QPointF(dot_x, dot_y), 2.1, 2.1)

        painter.setPen(QColor(t_tok["text_primary"]))
        painter.drawText(
            QRectF(pr.left() + 17.0, pr.top(), pr.width() - 23.0, ph),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            pill_txt,
        )
        painter.restore()


class _StudioStepChip(QPushButton):
    """Minimal borderless-tonal step chip with live sweep & warm amber freeze highlight."""

    def __init__(
        self,
        step_index: int,
        label: str,
        duration_text: str,
        theme: str = "light",
        accent_hex: str = "#10B981",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(f"{step_index + 1} · {label}", parent)
        self._step_index = step_index
        self._step_label = label
        self._dur_text = duration_text
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self._is_active: bool = False
        self._is_frozen: bool = False
        self._progress: float = 0.0
        self._hovered: bool = False

        self.setObjectName("StudioStepPill")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(28)

    def set_theme_and_accent(self, theme: str, accent_hex: str) -> None:
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self.update()

    def set_chip_state(self, active: bool, frozen: bool, progress: float = 0.0) -> None:
        changed = (
            active != self._is_active
            or frozen != self._is_frozen
            or (active and abs(progress - self._progress) > 0.008)
        )
        self._is_active = active
        self._is_frozen = frozen
        self._progress = _clamp01(progress) if active else 0.0
        if changed:
            self.update()

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        ac = self._accent
        ac_hi = _accent_hi(ac, is_dark)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        rad = 9.0
        clip = QPainterPath()
        clip.addRoundedRect(rect, rad, rad)

        if self._is_frozen:
            bg = QColor(245, 158, 11, 40 if is_dark else 24)
            bd = QColor(245, 158, 11, 185 if is_dark else 160)
            bd_w = 1.2
            fg = QColor("#FBBF24" if is_dark else "#B45309")
            dur_fg = QColor("#FCD34D" if is_dark else "#D97706")
        elif self._is_active:
            bg = QColor(t["track_bg"]) if is_dark else _mix_color(QColor(t["subcard_bg"]), QColor("#FFFFFF"), 0.3)
            bd = QColor(ac_hi if is_dark else ac)
            bd.setAlpha(110 if is_dark else 82)
            bd_w = 1.0
            fg = QColor(t["text_primary"])
            dur_fg = QColor(ac_hi if is_dark else ac.darker(108))
        else:
            bg = QColor(t["track_bg"] if self._hovered else t["subcard_bg"])
            bd = QColor(0, 0, 0, 0)
            bd_w = 0.0
            fg = QColor(t["text_primary"] if self._hovered else t["text_secondary"])
            dur_fg = QColor(t["text_muted"])

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawPath(clip)

        if self._is_active and not self._is_frozen:
            sw = rect.width() * max(0.02, self._progress)
            p.save()
            p.setClipPath(clip)
            fill = QLinearGradient(rect.left(), 0.0, rect.left() + max(8.0, sw), 0.0)
            c0 = QColor(ac)
            c0.setAlpha(28 if is_dark else 14)
            c1 = QColor(ac_hi)
            c1.setAlpha(52 if is_dark else 30)
            fill.setColorAt(0.0, c0)
            fill.setColorAt(1.0, c1)
            p.setBrush(QBrush(fill))
            p.drawRect(QRectF(rect.left(), rect.top(), sw, rect.height()))
            rail = QLinearGradient(rect.left(), 0.0, rect.left() + max(8.0, sw), 0.0)
            rail.setColorAt(0.0, ac)
            rail.setColorAt(1.0, ac_hi)
            p.setBrush(QBrush(rail))
            p.drawRect(QRectF(rect.left(), rect.bottom() - 2.0, sw, 2.0))
            p.restore()

        if bd_w > 0.0:
            p.setPen(QPen(bd, bd_w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, rad, rad)

        weight = QFont.Weight.DemiBold if (self._is_active or self._is_frozen) else QFont.Weight.Medium
        font = QFont(_UI_FONT_NAME, 8, weight)
        fm = QFontMetrics(font)
        dur_font = QFont(_NUM_FONT_NAME, 8, QFont.Weight.Medium)
        dur_w = QFontMetrics(dur_font).horizontalAdvance(self._dur_text)

        pad_l = 10.0
        pad_r = 10.0
        avail_w = max(24.0, rect.width() - pad_l - pad_r - dur_w - 8.0)
        lbl = fm.elidedText(
            f"{self._step_index + 1} · {self._step_label}",
            Qt.TextElideMode.ElideRight,
            int(avail_w),
        )
        p.setFont(font)
        p.setPen(fg)
        p.drawText(
            QRectF(rect.left() + pad_l, rect.top(), avail_w + 2.0, rect.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            lbl,
        )
        p.setFont(dur_font)
        p.setPen(dur_fg)
        p.drawText(
            QRectF(rect.right() - pad_r - dur_w - 2.0, rect.top(), dur_w + 2.0, rect.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            self._dur_text,
        )


class _ClickableFrame(QFrame):
    """QFrame that emits `clicked` on left mouse release."""

    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _IconCircleButton(QPushButton):
    """Crisp circular vector icon button with zero QSS noise."""

    def __init__(
        self,
        icon_name: IconName,
        *,
        size: int = 28,
        icon_px: int = 12,
        stroke_width: float = 2.0,
        theme: str = "light",
        variant: str = "tonal",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._icon_name: IconName = icon_name
        self._icon_px = icon_px
        self._stroke_w = stroke_width
        self._theme = normalize_theme(theme)
        self._variant = variant  # "primary" | "accent" | "tonal" | "ghost"
        self._accent = QColor("#0D9488")
        self._hovered = False
        self._pressed = False
        self._icon_color_override: QColor | None = None

        self.setFixedSize(size, size)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def configure(
        self,
        *,
        icon_name: IconName | None = None,
        theme: str | None = None,
        variant: str | None = None,
        accent_hex: str | None = None,
        icon_color: QColor | None = None,
        clear_icon_color: bool = False,
    ) -> None:
        if icon_name is not None:
            self._icon_name = icon_name
        if theme is not None:
            self._theme = normalize_theme(theme)
        if variant is not None:
            self._variant = variant
        if accent_hex is not None:
            self._accent = QColor(accent_hex)
        if clear_icon_color:
            self._icon_color_override = None
        elif icon_color is not None:
            self._icon_color_override = QColor(icon_color)
        self.update()

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        is_dark = self._theme == "dark"
        t = get_tokens(self._theme)
        rect = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if self._variant == "primary":
            base = _primary_ink(is_dark)
            if self._pressed:
                bg = base.darker(112) if not is_dark else base.darker(115)
            elif self._hovered:
                bg = QColor("#E4E4DE" if is_dark else "#2F3440")
            else:
                bg = base
            bd = Qt.PenStyle.NoPen
            bd_col = QColor(0, 0, 0, 0)
            fg = _primary_fg(is_dark)
        elif self._variant == "accent":
            bg = QColor(self._accent)
            if self._hovered:
                bg = bg.lighter(108)
            bd = Qt.PenStyle.NoPen
            bd_col = QColor(0, 0, 0, 0)
            fg = QColor("#0E1318" if is_dark else "#FFFFFF")
        elif self._variant == "tonal":
            bg = QColor(t["track_bg"] if self._hovered else t["subcard_bg"])
            bd = Qt.PenStyle.NoPen
            bd_col = QColor(0, 0, 0, 0)
            fg = QColor(t["text_primary"] if self._hovered else t["text_secondary"])
        else:  # ghost
            bg = QColor(255, 255, 255, 18) if (self._hovered and is_dark) else (
                QColor(17, 19, 24, 14) if self._hovered else QColor(0, 0, 0, 0)
            )
            bd = Qt.PenStyle.NoPen
            bd_col = QColor(0, 0, 0, 0)
            fg = QColor(t["text_primary"] if self._hovered else t["text_muted"])

        if self._icon_color_override is not None:
            fg = self._icon_color_override

        p.setPen(QPen(bd_col, 0.9) if bd != Qt.PenStyle.NoPen else Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawEllipse(rect)

        cx, cy = rect.center().x(), rect.center().y()
        # Optical center tweak (+0.8px) for triangular play icon
        ox = 0.8 if self._icon_name == "play" else 0.0
        half = self._icon_px * 0.5
        ic_rect = QRectF(cx - half + ox, cy - half, self._icon_px, self._icon_px)
        draw_vector_icon(p, self._icon_name, ic_rect, fg, self._stroke_w)


class _RoutineCardWidget(_ClickableFrame):
    """Quiet-luxury single-row routine card: icon well + title + right-aligned tabular duration."""

    def __init__(
        self,
        title: str,
        meta_text: str,
        icon_name: IconName,
        accent_hex: str,
        *,
        is_stealth: bool = False,
        show_arrow: bool = False,
        theme: str = "light",
        tooltip: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._accent = QColor(accent_hex)
        self._theme = normalize_theme(theme)
        self._hovered: bool = False
        self._icon_name = icon_name
        self._show_arrow = show_arrow
        self.setObjectName("StudioRoutineCard")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(48)
        if tooltip:
            self.setToolTip(tooltip)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 12, 0)
        lay.setSpacing(10)

        self._icon_well = QLabel()
        self._icon_well.setFixedSize(28, 28)
        self._icon_well.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._icon_well)

        self._title_lbl = QLabel(title)
        t_font = QFont(_UI_FONT_NAME, 9, QFont.Weight.DemiBold)
        t_font.setPixelSize(13)
        self._title_lbl.setFont(t_font)
        lay.addWidget(self._title_lbl)

        self._stealth_ic: QLabel | None = None
        if is_stealth:
            self._stealth_ic = QLabel()
            self._stealth_ic.setFixedSize(13, 13)
            self._stealth_ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._stealth_ic.setToolTip("全隐蔽可做")
            lay.addWidget(self._stealth_ic)

        lay.addStretch(1)

        if show_arrow:
            self._meta_lbl = QLabel()
            self._meta_lbl.setFixedSize(14, 14)
            self._meta_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(self._meta_lbl)
        else:
            self._meta_lbl = QLabel(meta_text)
            m_font = QFont(_NUM_FONT_NAME, 9, QFont.Weight.Medium)
            m_font.setPixelSize(11)
            self._meta_lbl.setFont(m_font)
            lay.addWidget(self._meta_lbl)

        self.apply_theme(self._theme)

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        soft_ac = _mix_color(self._accent, QColor(t["text_secondary"]), 0.24 if is_dark else 0.28)
        well_bg = hex_to_rgba(soft_ac.name(), 0.16 if is_dark else 0.11)
        ic_col = _accent_hi(soft_ac, is_dark).name() if is_dark else soft_ac.darker(108).name()
        self._icon_well.setStyleSheet(
            f"background-color: {well_bg}; border-radius: 8px; border: none;"
        )
        self._icon_well.setPixmap(
            make_icon(self._icon_name, ic_col, 14, 1.95).pixmap(14, 14)
        )
        self._title_lbl.setStyleSheet(f"color: {t['text_primary']}; background: transparent;")
        if self._stealth_ic is not None:
            self._stealth_ic.setPixmap(
                make_icon("hide", t["icon_muted"], 12, 1.9).pixmap(12, 12)
            )
        if self._show_arrow:
            self._meta_lbl.setPixmap(
                make_icon("arrow_right", t["icon_muted"], 13, 1.9).pixmap(13, 13)
            )
        else:
            self._meta_lbl.setStyleSheet(f"color: {t['text_muted']}; background: transparent;")
        self.update()

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.6, 0.6, self.width() - 1.2, self.height() - 1.2)
        rad = 12.0

        if self._hovered:
            bg = _mix_color(QColor(t["card_bg"]), QColor(t["text_primary"]), 0.03) if is_dark else QColor(t["card_bg"])
            bd = _mix_color(QColor(t["card_border"]), self._accent, 0.34 if is_dark else 0.28)
        else:
            bg = QColor(t["subcard_bg"])
            bd = QColor(t["card_border"])
            bd.setAlpha(150 if is_dark else 165)

        p.setPen(QPen(bd, 1.0))
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(rect, rad, rad)

        if self._hovered:
            clip = QPainterPath()
            clip.addRoundedRect(rect, rad, rad)
            p.setClipPath(clip)
            rg = QRadialGradient(
                QPointF(rect.left() + 24.0, rect.center().y()), rect.width() * 0.55
            )
            glow = QColor(self._accent)
            glow.setAlpha(24 if is_dark else 14)
            rg.setColorAt(0.0, glow)
            rg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(rg))
            p.drawRect(rect)


class _ClayArtHeader(QWidget):
    """Edge-to-edge top-rounded 3D matte-clay artwork header with whisper frosted pills."""

    star_clicked = pyqtSignal()

    def __init__(
        self,
        exercise: SeatedExercise,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.exercise = exercise
        self._theme = normalize_theme(theme)
        self._hovered: bool = False
        self._is_fav: bool = False
        self._star_hovered: bool = False
        self._star_rect = QRectF()
        self.setMouseTracking(True)
        self.setFixedHeight(152)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_hovered(self, hovered: bool) -> None:
        if self._hovered != hovered:
            self._hovered = hovered
            self.update()

    def set_fav(self, is_fav: bool) -> None:
        if self._is_fav != is_fav:
            self._is_fav = is_fav
            self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.width() >= 180:
            target_h = max(140, min(220, int(round(self.width() / _CLAY_ASPECT))))
            if abs(target_h - self.height()) >= 6:
                self.setFixedHeight(target_h)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        in_star = self._star_rect.contains(event.position())
        if in_star != self._star_hovered:
            self._star_hovered = in_star
            self.setToolTip("取消收藏" if self._is_fav else "收藏" if in_star else "")
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        if self._star_hovered:
            self._star_hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._star_rect.contains(event.position())
        ):
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._star_rect.contains(event.position())
        ):
            self.star_clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        is_dark = self._theme == "dark"
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 1.0)
        cat_hex = EXERCISE_CATEGORY_COLORS.get(self.exercise.category, "#10B981")

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        clip = rounded_top_rect_path(rect, 13.0)
        p.save()
        p.setClipPath(clip)
        _paint_cover_pixmap(
            p,
            rect,
            load_alert_card_pixmap(self.exercise.id),
            is_dark=is_dark,
            zoom=1.045 if self._hovered else 1.005,
            fallback_hex=cat_hex,
            top_scrim_px=34.0,
            top_scrim_alpha=24,
            dark_glaze_alpha=84,
        )
        p.restore()

        # Subtle bottom seam separation between illustration and crisp footer bar
        seam = QColor(255, 255, 255, 14) if is_dark else QColor(17, 19, 24, 14)
        p.setPen(QPen(seam, 0.8))
        p.drawLine(QPointF(rect.left(), rect.bottom() - 0.4), QPointF(rect.right(), rect.bottom() - 0.4))

        # Top-left frosted duration pill (`48s`) — zero loud category text!
        dur_txt = f"{self.exercise.duration_sec}s"
        dur_font = QFont(_NUM_FONT_NAME, 8, QFont.Weight.DemiBold)
        dur_font.setPixelSize(10)
        p.setFont(dur_font)
        tw = QFontMetrics(dur_font).horizontalAdvance(dur_txt)
        ph = 21.0
        pw = tw + 13.0
        dur_rect = QRectF(rect.left() + 9.0, rect.top() + 9.0, pw, ph)
        _paint_frosted_pill(p, dur_rect, is_dark)
        p.setPen(QColor("#F3F5F9" if is_dark else "#1D2026"))
        p.drawText(dur_rect, Qt.AlignmentFlag.AlignCenter, dur_txt)

        # Optional tiny frosted eye-off circle if stealth exercise
        if self.exercise.stealth_level == "stealth":
            st_rect = QRectF(dur_rect.right() + 5.0, rect.top() + 9.0, ph, ph)
            _paint_frosted_pill(p, st_rect, is_dark)
            draw_vector_icon(
                p,
                "hide",
                st_rect.adjusted(5.0, 5.0, -5.0, -5.0),
                QColor("#E5E9F2" if is_dark else "#343B4B"),
                1.95,
            )

        # Top-right frosted favorite star circle (`26×26`)
        ssz = 26.0
        self._star_rect = QRectF(
            rect.right() - ssz - 9.0, rect.top() + 8.0, ssz, ssz
        )
        _paint_frosted_pill(p, self._star_rect, is_dark, hovered=self._star_hovered)
        star_col = (
            QColor("#F59E0B")
            if self._is_fav
            else QColor("#E2E6EE" if is_dark else "#4E5668")
        )
        draw_vector_icon(
            p,
            "star_filled" if self._is_fav else "star",
            self._star_rect.adjusted(6.5, 6.5, -6.5, -6.5),
            star_col,
            1.9,
        )


class _ExerciseCardWidget(_ClickableFrame):
    """Apple Fitness+ inspired showcase card: full-bleed 3D clay art + single clean footer row."""

    star_clicked = pyqtSignal(str)
    play_clicked = pyqtSignal(str)

    def __init__(
        self,
        exercise: SeatedExercise,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.exercise = exercise
        self._theme = normalize_theme(theme)
        self._is_selected = False
        self._is_running = False
        self._is_fav = False
        self._hovered = False

        self.setObjectName("StudioExerciseCard")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(_exercise_tooltip(exercise))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.art_header = _ClayArtHeader(exercise, self._theme, self)
        self.art_header.star_clicked.connect(lambda: self.star_clicked.emit(self.exercise.id))
        lay.addWidget(self.art_header)

        footer = QWidget(self)
        footer.setFixedHeight(46)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(13, 0, 10, 0)
        fl.setSpacing(8)

        self.title_lbl = QLabel(exercise.name)
        t_font = QFont(_UI_FONT_NAME, 10, QFont.Weight.DemiBold)
        t_font.setPixelSize(13)
        self.title_lbl.setFont(t_font)
        fl.addWidget(self.title_lbl, 1)

        self.play_btn = _IconCircleButton(
            "play",
            size=28,
            icon_px=11,
            stroke_width=2.0,
            theme=self._theme,
            variant="primary",
        )
        self.play_btn.setToolTip("开始跟练")
        self.play_btn.clicked.connect(lambda: self.play_clicked.emit(self.exercise.id))
        fl.addWidget(self.play_btn)
        lay.addWidget(footer)

        self.apply_theme(self._theme)

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.art_header.set_hovered(True)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.art_header.set_hovered(False)
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        is_dark = self._theme == "dark"
        t = get_tokens(self._theme)
        cat_col = QColor(EXERCISE_CATEGORY_COLORS.get(self.exercise.category, t["accent"]))

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        rad = 14.0

        # Card shell background (footer reads crisp and calm beneath clay illustration)
        bg = (
            _mix_color(QColor(t["card_bg"]), QColor(t["text_primary"]), 0.035)
            if (is_dark and self._hovered)
            else QColor(t["card_bg"])
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(rect, rad, rad)

        # Delicate border framing (elevates on hover; crisp hairline glow when selected/running)
        if self._is_running:
            bd = QColor(t["accent_light"])
            bd_w = 1.5
        elif self._is_selected:
            bd = QColor(t["accent"])
            bd.setAlpha(205 if is_dark else 185)
            bd_w = 1.4
        elif self._hovered:
            bd = _mix_color(QColor(t["card_hover_border"]), cat_col, 0.20)
            bd_w = 1.1
        else:
            bd = QColor(t["card_border"])
            bd.setAlpha(160 if is_dark else 185)
            bd_w = 1.0

        p.setPen(QPen(bd, bd_w))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, rad, rad)

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        self.art_header.set_theme(self._theme)
        self.title_lbl.setStyleSheet(f"color: {t['text_primary']}; background: transparent;")
        self.update_state(self._is_selected, self._is_running, self._is_fav, force=True)

    def update_state(
        self,
        is_selected: bool,
        is_running: bool,
        is_fav: bool,
        force: bool = False,
    ) -> None:
        t = get_tokens(self._theme)
        if force or is_selected != self._is_selected or is_running != self._is_running:
            self._is_selected = is_selected
            self._is_running = is_running
            self.setProperty("active", is_selected)
            self.setProperty("running", is_running)
            self.play_btn.configure(
                icon_name="activity" if is_running else "play",
                theme=self._theme,
                variant="accent" if is_running else "primary",
                accent_hex=t["accent_light"],
            )
            self.play_btn.setToolTip("唤回示范窗" if is_running else "开始跟练")
            self.update()
        if force or is_fav != self._is_fav:
            self._is_fav = is_fav
            self.art_header.set_fav(is_fav)


class _SegmentedFilterBar(QFrame):
    """Borderless tonal segmented track matching Apple Fitness+ / Linear quiet polish."""

    def __init__(self, theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self.setObjectName("StudioFilterTrack")

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        t = get_tokens(self._theme)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(t["track_bg"])))
        p.drawRoundedRect(QRectF(self.rect()), 11.0, 11.0)


class ExerciseStudioPage(QWidget):
    """Minimalist showcase studio for browsing 3D matte-clay cards and launching seated exercises."""

    open_coach_requested = pyqtSignal()

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self._theme = normalize_theme(theme)
        self._selected: SeatedExercise = EXERCISES[0]
        self._filter_key: str = "all"
        self._page_active: bool = False
        self._frozen_step_idx: int | None = None
        self._preview_step_idx: int = 0
        self._preview_step_prog: float = 0.0
        self._last_synced_live_id: str = ""
        self._steps_built_for_id: str = ""
        self._step_btns: list[_StudioStepChip] = []
        self._cards_by_id: dict[str, _ExerciseCardWidget] = {}
        self._routine_cards: list[_RoutineCardWidget] = []
        self._empty_card: QFrame | None = None

        self._build_ui()
        self.set_theme(self._theme)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("EventsContainer")
        self._main_lay = QVBoxLayout(content)
        self._main_lay.setContentsMargins(0, 0, 8, 12)
        self._main_lay.setSpacing(14)

        # --------------------------------------------------------------
        # 1. Gallery Hero Card (Clay Art + Companion Ring + Clean Controls)
        # --------------------------------------------------------------
        hero = QFrame()
        hero.setObjectName("HeroCard")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(13, 13, 13, 14)
        hl.setSpacing(11)

        self.stage = DualPreviewStageWidget(self.state, self.scheduler, self._theme)
        self.stage.preview_cycle_updated.connect(self._on_preview_cycle_updated)
        hl.addWidget(self.stage)

        # Ultra-clean single header row: Title + `48s` + optional stealth icon ... `i` + `★`
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.hero_title = QLabel("踝泵促循环")
        self.hero_title.setObjectName("PageTitle")
        title_row.addWidget(self.hero_title)

        self.hero_dur_lbl = QLabel("48s")
        df = QFont(_NUM_FONT_NAME, 10, QFont.Weight.Medium)
        df.setPixelSize(12)
        self.hero_dur_lbl.setFont(df)
        title_row.addWidget(self.hero_dur_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self.hero_stealth_icon = QLabel()
        self.hero_stealth_icon.setFixedSize(16, 16)
        self.hero_stealth_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hero_stealth_icon.setToolTip("隐蔽可做")
        title_row.addWidget(self.hero_stealth_icon, 0, Qt.AlignmentFlag.AlignVCenter)

        title_row.addStretch(1)

        self.hero_info_btn = _IconCircleButton(
            "info",
            size=28,
            icon_px=14,
            stroke_width=1.85,
            theme=self._theme,
            variant="ghost",
        )
        self.hero_info_btn.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
        title_row.addWidget(self.hero_info_btn)

        self.hero_star_btn = _IconCircleButton(
            "star",
            size=28,
            icon_px=15,
            stroke_width=1.85,
            theme=self._theme,
            variant="ghost",
        )
        self.hero_star_btn.setToolTip("收藏")
        self.hero_star_btn.clicked.connect(self._on_toggle_hero_star)
        title_row.addWidget(self.hero_star_btn)
        hl.addLayout(title_row)

        # Compact step pills (2-col grid, no noisy section heading!)
        self.steps_grid = QGridLayout()
        self.steps_grid.setContentsMargins(0, 0, 0, 0)
        self.steps_grid.setHorizontalSpacing(7)
        self.steps_grid.setVerticalSpacing(6)
        self.steps_grid.setColumnStretch(0, 1)
        self.steps_grid.setColumnStretch(1, 1)
        hl.addLayout(self.steps_grid)

        # Calm luxury action bar: `▶ 跟练` + `1.0×` + icon-only shuffle
        act_row = QHBoxLayout()
        act_row.setSpacing(8)

        self.btn_start_hero = QPushButton(" 跟练")
        self.btn_start_hero.setFixedHeight(34)
        self.btn_start_hero.setIconSize(QSize(12, 12))
        self.btn_start_hero.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_start_hero.clicked.connect(self._on_hero_primary_clicked)

        self.btn_summon_coach = QPushButton(" 唤回")
        self.btn_summon_coach.setObjectName("TintedBtn")
        self.btn_summon_coach.setFixedHeight(34)
        self.btn_summon_coach.setIconSize(QSize(12, 12))
        self.btn_summon_coach.setToolTip("唤回示范窗")
        self.btn_summon_coach.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_summon_coach.clicked.connect(self.open_coach_requested.emit)
        self.btn_summon_coach.hide()

        self.btn_hero_stop = _IconCircleButton(
            "stop",
            size=34,
            icon_px=11,
            stroke_width=2.0,
            theme=self._theme,
            variant="tonal",
        )
        self.btn_hero_stop.setToolTip("停止")
        self.btn_hero_stop.clicked.connect(self.scheduler.stop_exercise)
        self.btn_hero_stop.hide()

        self.btn_tempo_preview = QPushButton("1.0×")
        self.btn_tempo_preview.setFixedHeight(34)
        self.btn_tempo_preview.setToolTip("切换 0.7× / 1.0× 节奏")
        self.btn_tempo_preview.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_tempo_preview.clicked.connect(self.scheduler.toggle_exercise_tempo)

        self.btn_random_pick = _IconCircleButton(
            "shuffle",
            size=34,
            icon_px=14,
            stroke_width=1.95,
            theme=self._theme,
            variant="tonal",
        )
        self.btn_random_pick.setToolTip("换一个")
        self.btn_random_pick.clicked.connect(self._on_pick_random_preview)

        act_row.addWidget(self.btn_start_hero)
        act_row.addWidget(self.btn_summon_coach)
        act_row.addWidget(self.btn_hero_stop)
        act_row.addWidget(self.btn_tempo_preview)
        act_row.addWidget(self.btn_random_pick)
        act_row.addStretch(1)
        hl.addLayout(act_row)

        self._main_lay.addWidget(hero)

        # --------------------------------------------------------------
        # 2. Quiet Luxury 2×3 Routine Grid (Zero Subtitles / Zero Loud Badges)
        # --------------------------------------------------------------
        rt_card = QFrame()
        rt_card.setObjectName("Card")
        rtl = QVBoxLayout(rt_card)
        rtl.setContentsMargins(13, 12, 13, 13)
        rtl.setSpacing(10)

        rt_hdr = QHBoxLayout()
        rt_title = QLabel("组合套餐")
        rt_title.setObjectName("SectionLabel")
        rt_hdr.addWidget(rt_title)
        rt_hdr.addStretch(1)
        rtl.addLayout(rt_hdr)

        self._routine_grid = QGridLayout()
        self._routine_grid.setContentsMargins(0, 0, 0, 0)
        self._routine_grid.setHorizontalSpacing(9)
        self._routine_grid.setVerticalSpacing(8)
        self._routine_grid.setColumnStretch(0, 1)
        self._routine_grid.setColumnStretch(1, 1)
        rtl.addLayout(self._routine_grid)
        self._main_lay.addWidget(rt_card)

        # --------------------------------------------------------------
        # 3. Borderless Segmented Filter Bar + Icon Pills + Quiet Count
        # --------------------------------------------------------------
        f_row = QHBoxLayout()
        f_row.setSpacing(8)

        self._filter_track = _SegmentedFilterBar(self._theme)
        ftl = QHBoxLayout(self._filter_track)
        ftl.setContentsMargins(3, 3, 3, 3)
        ftl.setSpacing(2)

        self._filter_btns: dict[str, QPushButton] = {}
        filter_specs: list[tuple[str, str]] = [
            ("all", "全部"),
            *((cat, _SHORT_CAT_LABELS.get(cat, cat)) for cat in EXERCISE_CATEGORIES),
            ("stealth", ""),
            ("fav", ""),
        ]
        for key, label in filter_specs:
            fb = QPushButton(label)
            fb.setObjectName("StudioFilterPill")
            fb.setFixedHeight(26)
            if key in ("stealth", "fav"):
                fb.setFixedWidth(30)
                fb.setIconSize(QSize(13, 13))
                fb.setToolTip("隐蔽可做" if key == "stealth" else "收藏")
            else:
                fb.setToolTip(key if key in EXERCISE_CATEGORIES else label)
            fb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            fb.clicked.connect(lambda _c=False, k=key: self._set_filter(k))
            ftl.addWidget(fb)
            self._filter_btns[key] = fb
        f_row.addWidget(self._filter_track)
        f_row.addStretch(1)

        self.grid_count_lbl = QLabel(str(len(EXERCISES)))
        cf = QFont(_NUM_FONT_NAME, 10, QFont.Weight.Medium)
        cf.setPixelSize(12)
        self.grid_count_lbl.setFont(cf)
        f_row.addWidget(self.grid_count_lbl)
        self._main_lay.addLayout(f_row)

        # --------------------------------------------------------------
        # 4. Persistent 2-Column 3D Clay Artwork Grid (18 Cards)
        # --------------------------------------------------------------
        self._ex_grid_wrap = QWidget()
        self._ex_grid_wrap.setObjectName("EventsContainer")
        self._ex_grid = QGridLayout(self._ex_grid_wrap)
        self._ex_grid.setContentsMargins(0, 0, 0, 6)
        self._ex_grid.setHorizontalSpacing(12)
        self._ex_grid.setVerticalSpacing(12)
        self._ex_grid.setColumnStretch(0, 1)
        self._ex_grid.setColumnStretch(1, 1)
        self._main_lay.addWidget(self._ex_grid_wrap)

        for ex in EXERCISES:
            card = _ExerciseCardWidget(ex, self._theme, self._ex_grid_wrap)
            card.clicked.connect(lambda e=ex: self._select_exercise(e))
            card.star_clicked.connect(self.scheduler.toggle_favorite_exercise)
            card.play_clicked.connect(self._on_card_play_clicked)
            self._cards_by_id[ex.id] = card

        self._empty_card = QFrame(self._ex_grid_wrap)
        self._empty_card.setObjectName("EmptyCard")
        el = QVBoxLayout(self._empty_card)
        el.setContentsMargins(20, 32, 20, 32)
        el.setSpacing(6)
        self._empty_ic = QLabel()
        self._empty_ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        et = QLabel("暂无收藏")
        et.setObjectName("EmptyTitle")
        et.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(self._empty_ic)
        el.addWidget(et)
        self._empty_card.hide()

        self._main_lay.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

        self._layout_filtered_cards()

    # ------------------------------------------------------------------
    # Public Sync API (100% preserved)
    # ------------------------------------------------------------------
    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        self.stage.set_theme(self._theme)
        self._filter_track.set_theme(self._theme)
        self.hero_dur_lbl.setStyleSheet(f"color: {t['text_muted']}; background: transparent;")
        self.grid_count_lbl.setStyleSheet(f"color: {t['text_muted']}; background: transparent;")
        self.hero_stealth_icon.setPixmap(
            make_icon("hide", t["icon_muted"], 14, 1.9).pixmap(14, 14)
        )
        self._empty_ic.setPixmap(make_icon("star", t["icon_muted"], 24, 1.6).pixmap(24, 24))
        self.btn_hero_stop.configure(theme=self._theme, variant="tonal")
        self.btn_random_pick.configure(theme=self._theme, variant="tonal")
        self.hero_info_btn.configure(theme=self._theme, variant="ghost")
        self._rebuild_routines()
        for card in self._cards_by_id.values():
            card.apply_theme(self._theme)
        self._style_filter_buttons()
        self._refresh_hero()
        self._update_card_states()

    def set_page_active(self, active: bool) -> None:
        self._page_active = bool(active)
        self.stage.set_active(self._page_active)

    def refresh(self) -> None:
        self.stage.sync_style()
        live = self.scheduler.current_exercise()
        if self.scheduler.phase == "exercising" and live is not None:
            if live.id != self._last_synced_live_id:
                self._last_synced_live_id = live.id
                self._selected = live
                self._frozen_step_idx = None
                self.stage.set_exercise(live)
        else:
            self._last_synced_live_id = ""
        self._refresh_hero()
        if self._filter_key == "fav":
            self._layout_filtered_cards()
        else:
            self._update_card_states()

    def _on_preview_cycle_updated(self, step_idx: int, step_prog: float) -> None:
        self._preview_step_idx = step_idx
        self._preview_step_prog = step_prog
        self._sync_step_button_styles()

    def _select_exercise(self, ex: SeatedExercise) -> None:
        self._selected = ex
        self._frozen_step_idx = None
        self._preview_step_idx = 0
        self._preview_step_prog = 0.0
        self.stage.set_exercise(ex)
        self._refresh_hero()
        self._update_card_states()

    def _set_filter(self, key: str) -> None:
        self._filter_key = key
        self._layout_filtered_cards()

    def _on_toggle_hero_star(self) -> None:
        self.scheduler.toggle_favorite_exercise(self._selected.id)

    def _on_step_freeze_clicked(self, idx: int) -> None:
        if self._frozen_step_idx == idx:
            self._frozen_step_idx = None
        else:
            self._frozen_step_idx = idx
        self.stage.set_frozen_step(self._frozen_step_idx)
        self._sync_step_button_styles()

    def _on_card_play_clicked(self, ex_id: str) -> None:
        live = self.scheduler.current_exercise()
        if (
            self.scheduler.phase == "exercising"
            and live is not None
            and live.id == ex_id
        ):
            self.open_coach_requested.emit()
            return
        self._frozen_step_idx = None
        self.stage.set_frozen_step(None)
        self.scheduler.start_exercise(ex_id)

    def _on_hero_primary_clicked(self) -> None:
        live = self.scheduler.current_exercise()
        if (
            self.scheduler.phase == "exercising"
            and live is not None
            and live.id == self._selected.id
        ):
            self.scheduler.toggle_exercise_pause()
        else:
            self._frozen_step_idx = None
            self.stage.set_frozen_step(None)
            self.scheduler.start_exercise(self._selected.id)

    def _on_pick_random_preview(self) -> None:
        ex = pick_recommended_exercise(
            self.state.settings.recent_exercises,
            self.state.settings.favorite_exercises,
            exclude_id=self._selected.id,
        )
        self._select_exercise(ex)

    # ------------------------------------------------------------------
    # Hero, Routine & Persistent Grid Rendering
    # ------------------------------------------------------------------
    def _style_filter_buttons(self) -> None:
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        active_bg = _mix_color(QColor(t["card_bg"]), QColor(t["text_primary"]), 0.08).name() if is_dark else t["card_bg"]
        active_fg = t["text_primary"]
        idle_fg = t["text_secondary"]
        hover_fg = t["text_primary"]
        for key, btn in self._filter_btns.items():
            active = key == self._filter_key
            if key in ("stealth", "fav"):
                pad = "0px"
                if key == "stealth":
                    ic_col = active_fg if active else t["icon_muted"]
                    btn.setIcon(make_icon("hide", ic_col, 13, 1.95))
                else:
                    ic_name: IconName = "star_filled" if active else "star"
                    ic_col = "#F59E0B" if active else t["icon_muted"]
                    btn.setIcon(make_icon(ic_name, ic_col, 13, 1.95))
            else:
                pad = "0px 10px"
            if active:
                btn.setStyleSheet(
                    f"QPushButton#StudioFilterPill {{"
                    f" background-color: {active_bg}; color: {active_fg};"
                    f" border: none; border-radius: 8px; padding: {pad};"
                    f" font-size: 11.5px; font-weight: 600; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton#StudioFilterPill {{"
                    f" background: transparent; color: {idle_fg};"
                    f" border: none; border-radius: 8px; padding: {pad};"
                    f" font-size: 11.5px; font-weight: 500; }}"
                    f"QPushButton#StudioFilterPill:hover {{ color: {hover_fg}; }}"
                )

    def _refresh_hero(self) -> None:
        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        ex = self._selected
        cat_col = EXERCISE_CATEGORY_COLORS.get(ex.category, t["accent"])

        self.hero_title.setText(ex.name)
        self.hero_dur_lbl.setText(f"{ex.duration_sec}s")
        self.hero_stealth_icon.setVisible(ex.stealth_level == "stealth")
        self.hero_info_btn.setToolTip(_exercise_tooltip(ex))

        is_fav = ex.id in self.state.settings.favorite_exercises
        self.hero_star_btn.configure(
            icon_name="star_filled" if is_fav else "star",
            theme=self._theme,
            variant="ghost",
            icon_color=QColor("#F59E0B") if is_fav else None,
            clear_icon_color=not is_fav,
        )
        self.hero_star_btn.setToolTip("取消收藏" if is_fav else "收藏")

        # Rebuild step chips only when selected exercise changes
        if self._steps_built_for_id != ex.id:
            self._steps_built_for_id = ex.id
            while self.steps_grid.count():
                it = self.steps_grid.takeAt(0)
                w = it.widget()
                if w is not None:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()
            self._step_btns = []

            for idx, step in enumerate(ex.cycle_steps):
                sec_txt = (
                    f"{int(step.duration_sec)}s"
                    if float(step.duration_sec).is_integer()
                    else f"{step.duration_sec:.1f}s"
                )
                btn = _StudioStepChip(idx, step.label, sec_txt, self._theme, cat_col)
                btn.setToolTip(f"{step.detail} · 点击定格预览")
                btn.clicked.connect(
                    lambda _c=False, i=idx: self._on_step_freeze_clicked(i)
                )
                self.steps_grid.addWidget(btn, idx // 2, idx % 2)
                self._step_btns.append(btn)
        else:
            for btn in self._step_btns:
                btn.set_theme_and_accent(self._theme, cat_col)
        self._sync_step_button_styles()

        # Calm luxury primary pill (`#1D2026` light / `#F2F2EE` dark)
        p_bg = _primary_ink(is_dark).name()
        p_hov = "#E3E3DD" if is_dark else "#2E333E"
        p_fg = _primary_fg(is_dark).name()
        self.btn_start_hero.setStyleSheet(
            f"QPushButton {{ background-color: {p_bg}; color: {p_fg}; border: none;"
            f" border-radius: 17px; padding: 0px 18px; font-size: 12.5px; font-weight: 600; }}"
            f"QPushButton:hover {{ background-color: {p_hov}; }}"
        )

        # Quiet tonal tempo pill (`1.0×` / `0.7×`)
        is_slow = self.scheduler.exercise_tempo < 0.85
        self.btn_tempo_preview.setText("0.7×" if is_slow else "1.0×")
        if is_slow:
            tb_bg = hex_to_rgba(t["accent"], 0.16 if is_dark else 0.11)
            tb_fg = t["accent"]
        else:
            tb_bg = t["subcard_bg"]
            tb_fg = t["text_secondary"]
        tb_hov = t["track_bg"]
        self.btn_tempo_preview.setStyleSheet(
            f"QPushButton {{ background-color: {tb_bg}; color: {tb_fg}; border: none;"
            f" border-radius: 17px; padding: 0px 14px; font-family: {DISPLAY_FONT_FAMILY};"
            f" font-size: 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background-color: {tb_hov}; color: {t['text_primary']}; }}"
        )

        live = self.scheduler.current_exercise()
        is_any_running = self.scheduler.phase == "exercising" and live is not None
        is_running_this = is_any_running and live is not None and live.id == ex.id
        if is_running_this:
            paused = self.scheduler.exercise_paused
            self.btn_start_hero.setText(" 继续" if paused else " 暂停")
            self.btn_start_hero.setIcon(
                make_icon("play" if paused else "pause", p_fg, 12, 2.0)
            )
            self.btn_summon_coach.setIcon(make_icon("monitor", t["accent"], 12, 2.0))
            self.btn_summon_coach.show()
            self.btn_hero_stop.show()
            self.btn_random_pick.hide()
        else:
            self.btn_start_hero.setText(" 跟练")
            self.btn_start_hero.setIcon(make_icon("play", p_fg, 12, 2.0))
            if is_any_running:
                self.btn_summon_coach.setIcon(make_icon("monitor", t["accent"], 12, 2.0))
                self.btn_summon_coach.show()
                self.btn_random_pick.hide()
            else:
                self.btn_summon_coach.hide()
                self.btn_random_pick.show()
            self.btn_hero_stop.hide()

    def _sync_step_button_styles(self) -> None:
        for idx, btn in enumerate(self._step_btns):
            is_frozen = self._frozen_step_idx == idx
            is_active = (self._frozen_step_idx is None) and (idx == self._preview_step_idx)
            btn.set_chip_state(
                active=is_active,
                frozen=is_frozen,
                progress=self._preview_step_prog if is_active else 0.0,
            )

    def _rebuild_routines(self) -> None:
        t = get_tokens(self._theme)
        while self._routine_grid.count():
            it = self._routine_grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._routine_cards = []

        for idx, rt in enumerate(EXERCISE_ROUTINES):
            card = self._create_routine_card(rt)
            self._routine_grid.addWidget(card, idx // 2, idx % 2)
            self._routine_cards.append(card)

        rand_card = _RoutineCardWidget(
            "随机一组",
            "",
            "shuffle",
            t["accent"],
            show_arrow=True,
            theme=self._theme,
            tooltip="随机一组 · 避开刚做，立即开练",
        )
        rand_card.clicked.connect(lambda: self.scheduler.start_random_exercise())
        self._routine_grid.addWidget(rand_card, 2, 1)
        self._routine_cards.append(rand_card)

    def _create_routine_card(self, rt: ExerciseRoutine) -> _RoutineCardWidget:
        title, ic_name, is_stealth = _ROUTINE_DISPLAY_META.get(
            rt.id, (rt.name, "activity", False)
        )
        total_sec = routine_total_seconds(rt)
        meta_txt = f"{len(rt.exercise_ids)} · {_fmt_mmss(total_sec)}"
        tip = f"{rt.name}\n{rt.subtitle}\n{len(rt.exercise_ids)} 项 · {_fmt_mmss(total_sec)}"
        card = _RoutineCardWidget(
            title,
            meta_txt,
            ic_name,
            rt.accent_hex,
            is_stealth=is_stealth,
            theme=self._theme,
            tooltip=tip,
        )
        card.clicked.connect(lambda rid=rt.id: self.scheduler.start_routine(rid))
        return card

    def _layout_filtered_cards(self) -> None:
        self._style_filter_buttons()

        while self._ex_grid.count():
            self._ex_grid.takeAt(0)

        favs = set(self.state.settings.favorite_exercises)
        filtered: list[SeatedExercise] = []
        for ex in EXERCISES:
            if self._filter_key == "all":
                filtered.append(ex)
            elif self._filter_key == "stealth":
                if ex.stealth_level == "stealth":
                    filtered.append(ex)
            elif self._filter_key == "fav":
                if ex.id in favs:
                    filtered.append(ex)
            elif ex.category == self._filter_key:
                filtered.append(ex)

        self.grid_count_lbl.setText(str(len(filtered)))
        visible_ids = {ex.id for ex in filtered}

        for eid, card in self._cards_by_id.items():
            if eid not in visible_ids:
                card.hide()

        if not filtered:
            if self._empty_card is not None:
                self._ex_grid.addWidget(self._empty_card, 0, 0, 1, 2)
                self._empty_card.show()
            return

        if self._empty_card is not None:
            self._empty_card.hide()

        for idx, ex in enumerate(filtered):
            card = self._cards_by_id[ex.id]
            self._ex_grid.addWidget(card, idx // 2, idx % 2)
            card.show()

        self._update_card_states()

    def _update_card_states(self) -> None:
        favs = set(self.state.settings.favorite_exercises)
        live_cur = (
            self.scheduler.current_exercise()
            if self.scheduler.phase == "exercising"
            else None
        )
        for ex in EXERCISES:
            card = self._cards_by_id[ex.id]
            card.update_state(
                is_selected=(ex.id == self._selected.id),
                is_running=(live_cur is not None and live_cur.id == ex.id),
                is_fav=(ex.id in favs),
            )
