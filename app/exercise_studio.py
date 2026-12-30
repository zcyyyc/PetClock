"""Interactive Seated Blood-Circulation Exercise Studio with Dual-Core 60 FPS Preview."""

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
from .exercise_guide_renderer import ExerciseGuideRenderer, render_exercise_thumbnail
from .exercises import (
    EXERCISE_CATEGORIES,
    EXERCISE_CATEGORY_COLORS,
    EXERCISE_ROUTINES,
    EXERCISES,
    STEALTH_LABELS,
    ExerciseRoutine,
    SeatedExercise,
    compute_cycle_state,
    format_duration_cn,
    pick_recommended_exercise,
    routine_total_seconds,
)
from .icons import make_icon
from .models import AppState, custom_config_from_settings
from .scheduler import SeatScheduler
from .theme import get_tokens, hex_to_rgba, normalize_theme


class DualPreviewStageWidget(QWidget):
    """Full-width 60 FPS Dual-Core preview stage with studio lighting, rhythm ring & silky freeze transitions."""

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

        # Silky freeze-frame indicator transition + beat rim glow + smooth rhythm ring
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
        self.setFixedHeight(196)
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
        target = 1.0 if step_idx is not None else 0.0
        # Snap cleanly when page timer isn't running (e.g. offscreen snapshot); ease smoothly when live!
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
            elapsed = self.scheduler.exercise_item_elapsed() if is_live else self._preview_accum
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

        # Advance silky freeze-frame crossfade (240ms)
        target_f = 1.0 if self._frozen_step_idx is not None else 0.0
        if abs(target_f - self._freeze_blend) > 0.004:
            self._freeze_blend += (target_f - self._freeze_blend) * (1.0 - math.exp(-dt * 15.0))
        else:
            self._freeze_blend = target_f

        if self._beat_wave_t < 1.0:
            self._beat_wave_t = min(1.0, self._beat_wave_t + dt / 0.56)

        # Emit live step sync for Hero step chips
        ex = self._exercise
        if self._frozen_step_idx is None:
            live_cur = self.scheduler.current_exercise()
            is_live = (
                self.scheduler.phase == "exercising"
                and live_cur is not None
                and live_cur.id == ex.id
                and not self.scheduler.is_exercise_prepping()
            )
            elapsed = self.scheduler.exercise_item_elapsed() if is_live else self._preview_accum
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

        # Blended visual freeze intensity (crisp amber semantic tint + silky ease-out bloom wave!)
        fk = 1.0 if frozen else 0.0
        bloom_fk = _ease_out_cubic(self._freeze_blend) if self._page_active else fk
        ring_col = amber if frozen else accent
        ring_hi = amber_hi if frozen else accent_hi

        if frozen and self._frozen_step_idx is not None:
            idx = max(0, min(len(ex.cycle_steps) - 1, self._frozen_step_idx))
            step = ex.cycle_steps[idx]
            step_phase = step.anim_phase
            step_prog = 0.72
            pill_txt = f"定格第 {idx + 1} 步 · {step.label}（再点恢复）"
        else:
            elapsed = (
                self.scheduler.exercise_item_elapsed()
                if is_live
                else self._preview_accum
            )
            cyc = compute_cycle_state(ex, elapsed)
            step_phase = cyc.step.anim_phase
            step_prog = cyc.step_progress
            tempo = max(0.5, self.scheduler.exercise_tempo)
            rem_s = max(1, int(math.ceil(cyc.step_remaining_sec / tempo)))
            tempo_tag = " · 0.7x" if tempo < 0.85 else ""
            pill_txt = (
                f"已暂停 · {cyc.step.label}"
                if paused
                else f"{cyc.step.label} · {rem_s}s{tempo_tag}"
            )

        # Smooth ring progress
        if step_prog < self._ring_prog - 0.35 or frozen:
            self._ring_prog = step_prog
        else:
            self._ring_prog += (step_prog - self._ring_prog) * (1.0 - math.exp(-dt * 18.0))

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        mote_t = 0.0 if (paused or frozen) else anim_t

        if ex.view_mode == "vision_field":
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
            _paint_stage_glass_rim(painter, guide_r, 12.0, is_dark)

            pet_sz = min(88.0, h * 0.44)
            pet_seat = QRectF(w - pet_sz - 8.0, h - pet_sz - 6.0, pet_sz, pet_sz)
            seat_bg = QColor(t_tok["card_bg"])
            seat_bg.setAlpha(206 if is_dark else 226)
            bd_c = _mix_color(QColor(t_tok["card_border"]), ring_col, 0.25 + 0.50 * fk)
            painter.setPen(QPen(bd_c, 1.05))
            painter.setBrush(QBrush(seat_bg))
            painter.drawRoundedRect(pet_seat, 12.0, 12.0)

            # Subtle circular rhythm ring inside corner dock
            rcx, rcy = pet_seat.center().x(), pet_seat.center().y()
            rr = min(pet_seat.width(), pet_seat.height()) * 0.44
            rrect = QRectF(rcx - rr, rcy - rr, rr * 2.0, rr * 2.0)
            tr_c = QColor(ring_col)
            tr_c.setAlpha(38 if is_dark else 30)
            painter.setPen(QPen(tr_c, 1.9))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rrect)
            eff_p = 1.0 if frozen else max(0.02, self._ring_prog)
            painter.setPen(QPen(ring_hi if is_dark else ring_col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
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
            gap = 8.0
            pet_w = max(120.0, min(152.0, w * 0.29))
            guide_w = max(160.0, w - pet_w - gap)
            guide_r = QRectF(0.5, 0.5, guide_w, h - 1.0)
            pet_seat = QRectF(guide_w + gap, 0.5, pet_w - 0.5, h - 1.0)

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
            _paint_stage_glass_rim(painter, guide_r, 12.0, is_dark)

            # Studio-lit 菊花梨 Preview Seat with luminous pedestal & smooth outer rhythm ring!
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

        # Silky freeze-frame warm amber studio border highlight + luminous focus bloom
        if frozen or bloom_fk > 0.02:
            rim_k = max(0.78 if frozen else 0.0, bloom_fk)
            f_rim = QColor(amber_hi if is_dark else amber)
            f_rim.setAlpha(int(round((165 if is_dark else 135) * rim_k)))
            painter.setPen(QPen(f_rim, 1.6))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(guide_r.adjusted(0.8, 0.8, -0.8, -0.8), 11.5, 11.5)
            if frozen and bloom_fk < 0.96:
                wave_a = int(round((72 if is_dark else 46) * (1.0 - bloom_fk)))
                w_col = QColor(amber_hi)
                w_col.setAlpha(wave_a)
                painter.setPen(QPen(w_col, 4.4))
                painter.drawRoundedRect(guide_r.adjusted(1.4, 1.4, -1.4, -1.4), 11.0, 11.0)

        # Gentle step-transition rim glow wave on live preview
        if self._beat_wave_t < 1.0 and not frozen:
            _paint_glow_wave_border(
                painter,
                guide_r,
                12.0,
                accent,
                accent_hi,
                self._beat_wave_t,
                self._beat_strength * 0.72,
                is_dark,
            )

        # Floating frosted rhythm cue pill at bottom-left of human guide stage
        self._paint_preview_pill(
            painter, guide_r, pill_txt, ring_col, ring_hi, is_dark, t_tok, paused or frozen, now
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
        clip.addRoundedRect(pet_seat, 12.0, 12.0)

        bg_grad = QLinearGradient(pet_seat.left(), pet_seat.top(), pet_seat.left(), pet_seat.bottom())
        if is_dark:
            bg_grad.setColorAt(0.0, QColor("#171C2A"))
            bg_grad.setColorAt(1.0, QColor("#10141F"))
        else:
            bg_grad.setColorAt(0.0, QColor("#FCFDFE"))
            bg_grad.setColorAt(1.0, QColor("#F2F5FA"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg_grad))
        painter.drawPath(clip)

        painter.save()
        painter.setClipPath(clip)

        # Soft radial studio halo behind 菊花梨
        pet_box = pet_seat.adjusted(3.0, 6.0, -3.0, -18.0)
        rcx, rcy = pet_box.center().x(), pet_box.center().y()
        spot = QRadialGradient(QPointF(rcx, rcy), max(pet_seat.width(), pet_seat.height()) * 0.62)
        sc = QColor(ring_col)
        sc.setAlpha(44 if is_dark else 26)
        spot.setColorAt(0.0, sc)
        spot.setColorAt(0.65, QColor(sc.red(), sc.green(), sc.blue(), int(sc.alpha() * 0.25)))
        spot.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(spot))
        painter.drawRect(pet_seat)

        # Smooth outer rhythm ring around 菊花梨
        ring_r = min(pet_box.width(), pet_box.height()) * 0.49
        ring_rect = QRectF(rcx - ring_r, rcy - ring_r, ring_r * 2.0, ring_r * 2.0)

        tr_c = QColor(t_tok["ring_track"])
        tr_c.setAlpha(185 if is_dark else 210)
        painter.setPen(QPen(tr_c, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(ring_rect)

        eff_prog = 1.0 if frozen else max(0.015, self._ring_prog)
        span = -int(round(eff_prog * 360.0 * 16.0))

        bl_c = QColor(ring_col)
        bl_c.setAlpha(46 if is_dark else 28)
        painter.setPen(QPen(bl_c, 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(ring_rect, 90 * 16, span)

        arc_grad = QLinearGradient(ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom())
        arc_grad.setColorAt(0.0, ring_col)
        arc_grad.setColorAt(1.0, ring_hi)
        painter.setPen(QPen(QBrush(arc_grad), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(ring_rect, 90 * 16, span)

        if not frozen and eff_prog > 0.01:
            tip_ang = math.radians(-90.0 + eff_prog * 360.0)
            tx = rcx + math.cos(tip_ang) * ring_r
            ty = rcy + math.sin(tip_ang) * ring_r
            og = QColor(ring_hi)
            og.setAlpha(95 if is_dark else 75)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(og))
            painter.drawEllipse(QPointF(tx, ty), 5.0, 5.0)
            painter.setBrush(QBrush(ring_hi))
            painter.drawEllipse(QPointF(tx, ty), 2.9, 2.9)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(tx, ty), 1.35, 1.35)

        # Luminous studio pedestal directly beneath 菊花梨's feet
        ped_y = rcy + ring_r * 0.56
        ped_rx = min(pet_seat.width() * 0.34, 37.0)
        ped_ry = 6.2
        ped = QRadialGradient(QPointF(rcx, ped_y), ped_rx * 1.1)
        pc = QColor(ring_hi if is_dark else ring_col)
        pc.setAlpha(58 if is_dark else 42)
        ped.setColorAt(0.0, pc)
        ped.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(ped))
        painter.drawEllipse(QPointF(rcx, ped_y), ped_rx * 1.1, ped_ry * 1.4)

        painter.setBrush(QBrush(QColor(0, 0, 0, 68 if is_dark else 24)))
        painter.drawEllipse(QPointF(rcx, ped_y + 0.8), ped_rx * 0.62, ped_ry * 0.5)

        self.chibi_renderer.render(
            painter,
            pet_box.adjusted(2.0, 2.0, -2.0, -2.0),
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

        cap_r = QRectF(pet_seat.left() + 4.0, pet_seat.bottom() - 18.0, pet_seat.width() - 8.0, 15.0)
        painter.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold))
        painter.setPen(
            _mix_color(QColor(t_tok["text_muted"]), QColor("#FBBF24" if is_dark else "#B45309"), freeze_k)
        )
        painter.drawText(
            cap_r,
            Qt.AlignmentFlag.AlignCenter,
            "定格" if frozen else "伴练",
        )
        painter.restore()  # end clip

        _paint_stage_glass_rim(painter, pet_seat, 12.0, is_dark)

        bd_col = _mix_color(QColor(t_tok["card_border"]), ring_col, 0.55 * freeze_k)
        painter.setPen(QPen(bd_col, 1.0 + 0.45 * freeze_k))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(pet_seat, 12.0, 12.0)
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
        font = QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold)
        painter.setFont(font)
        tw = painter.fontMetrics().horizontalAdvance(pill_txt)
        pw = min(guide_r.width() - 16.0, tw + 28.0)
        ph = 22.0
        pr = QRectF(guide_r.left() + 8.0, guide_r.bottom() - ph - 7.0, pw, ph)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 34 if is_dark else 14)))
        painter.drawRoundedRect(pr.translated(0.0, 1.4), 9.5, 9.5)

        bg = QColor(t_tok["card_bg"])
        bg.setAlpha(232 if is_dark else 242)
        fg = pill_hi if is_dark else pill_col
        bd = QColor(fg)
        bd.setAlpha(142 if is_dark else 112)
        painter.setPen(QPen(bd, 1.0))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(pr, 9.5, 9.5)

        # Live indicator dot
        dot_x = pr.left() + 10.5
        dot_y = pr.center().y()
        breath = 0.45 if static_mode else (0.55 + 0.45 * math.sin(now * 3.6))
        halo = QColor(fg)
        halo.setAlpha(int(round(56 + 52 * breath)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(dot_x, dot_y), 4.4, 4.4)
        painter.setBrush(QBrush(fg))
        painter.drawEllipse(QPointF(dot_x, dot_y), 2.3, 2.3)

        painter.setPen(fg)
        painter.drawText(
            QRectF(pr.left() + 18.0, pr.top(), pr.width() - 24.0, ph),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            pill_txt,
        )
        painter.restore()


class _StudioStepChip(QPushButton):
    """Interactive freeze-frame step chip with silky live preview sweep & warm amber freeze state."""

    def __init__(
        self,
        step_index: int,
        label: str,
        duration_text: str,
        theme: str = "light",
        accent_hex: str = "#10B981",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(f"{step_index + 1}. {label} · {duration_text}", parent)
        self._step_index = step_index
        self._step_label = label
        self._dur_text = duration_text
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self._is_active: bool = False
        self._is_frozen: bool = False
        self._progress: float = 0.0
        self._hovered: bool = False

        self.setObjectName("StepChipBtn")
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
        self.setProperty("active", active)
        self.setProperty("frozen", frozen)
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
        rect = QRectF(0.75, 0.75, self.width() - 1.5, self.height() - 1.5)
        rad = 8.5
        clip = QPainterPath()
        clip.addRoundedRect(rect, rad, rad)

        if self._is_frozen:
            bg = QColor(245, 158, 11, 46 if is_dark else 28)
            bd = QColor("#F59E0B")
            bd_w = 1.4
            fg = QColor("#FBBF24" if is_dark else "#B45309")
            dur_fg = QColor("#FCD34D" if is_dark else "#D97706")
        elif self._is_active:
            bg = QColor(ac)
            bg.setAlpha(24 if is_dark else 14)
            bd = ac_hi if is_dark else ac
            bd_w = 1.25
            fg = ac_hi if is_dark else ac.darker(112)
            dur_fg = QColor(fg)
            dur_fg.setAlpha(205)
        else:
            bg = QColor(ac if self._hovered else t["subcard_bg"])
            if self._hovered:
                bg.setAlpha(22 if is_dark else 14)
            bd = QColor(ac) if self._hovered else QColor(t["card_border"])
            if self._hovered:
                bd.setAlpha(125 if is_dark else 95)
            bd_w = 1.0
            fg = QColor(t["text_primary"] if self._hovered else t["text_secondary"])
            dur_fg = QColor(t["text_muted"])

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawPath(clip)

        # Silky live progress sweep inside active preview chip
        if self._is_active and not self._is_frozen:
            sw = rect.width() * max(0.02, self._progress)
            p.save()
            p.setClipPath(clip)
            fg_grad = QLinearGradient(rect.left(), 0.0, rect.left() + max(10.0, sw), 0.0)
            c0 = QColor(ac)
            c0.setAlpha(36 if is_dark else 20)
            c1 = QColor(ac_hi)
            c1.setAlpha(68 if is_dark else 44)
            fg_grad.setColorAt(0.0, c0)
            fg_grad.setColorAt(1.0, c1)
            p.setBrush(QBrush(fg_grad))
            p.drawRect(QRectF(rect.left(), rect.top(), sw, rect.height()))

            rail = QLinearGradient(rect.left(), 0.0, rect.left() + max(10.0, sw), 0.0)
            rail.setColorAt(0.0, ac)
            rail.setColorAt(1.0, ac_hi)
            p.setBrush(QBrush(rail))
            p.drawRect(QRectF(rect.left(), rect.bottom() - 2.0, sw, 2.0))
            p.restore()

        p.setPen(QPen(bd, bd_w))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, rad, rad)

        weight = QFont.Weight.Bold if (self._is_active or self._is_frozen) else QFont.Weight.Medium
        font = QFont("Microsoft YaHei UI", 8, weight)
        fm = QFontMetrics(font)
        dur_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold if (self._is_active or self._is_frozen) else QFont.Weight.Normal)
        dur_w = QFontMetrics(dur_font).horizontalAdvance(self._dur_text)

        pad_l = 9.0
        pad_r = 9.0
        dot_space = 0.0
        if self._is_active or self._is_frozen:
            dc = QColor("#F59E0B") if self._is_frozen else (ac_hi if is_dark else ac)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(dc))
            p.drawEllipse(QPointF(rect.left() + pad_l + 2.0, rect.center().y()), 2.3, 2.3)
            dot_space = 9.5

        avail_w = max(24.0, rect.width() - pad_l - pad_r - dot_space - dur_w - 6.0)
        lbl = fm.elidedText(f"{self._step_index + 1}. {self._step_label}", Qt.TextElideMode.ElideRight, int(avail_w))
        p.setFont(font)
        p.setPen(fg)
        p.drawText(
            QRectF(rect.left() + pad_l + dot_space, rect.top(), avail_w + 2.0, rect.height()),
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
    """QFrame that emits `clicked` on left mouse click outside child buttons."""

    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _RoutineCardWidget(_ClickableFrame):
    """Elevated Bento routine card with refined left category accent bar & hover glow."""

    def __init__(
        self,
        accent_hex: str,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._accent = QColor(accent_hex)
        self._theme = normalize_theme(theme)
        self._hovered: bool = False
        self.setObjectName("RoutineCard")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        is_dark = self._theme == "dark"
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)

        clip = QPainterPath()
        clip.addRoundedRect(rect, 11.0, 11.0)
        p.setClipPath(clip)

        # Subtle ambient corner sheen on hover
        if self._hovered:
            rg = QRadialGradient(QPointF(rect.right() - 12.0, rect.top() + 10.0), rect.width() * 0.72)
            glow = QColor(self._accent)
            glow.setAlpha(32 if is_dark else 20)
            rg.setColorAt(0.0, glow)
            rg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(rg))
            p.drawRect(rect)

        # Crisp 3px vertical category accent bar on left edge
        bar_c = QColor(self._accent)
        bar_c.setAlpha(235 if self._hovered else (175 if is_dark else 155))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bar_c))
        p.drawRoundedRect(QRectF(rect.left() + 3.0, rect.top() + 10.0, 3.0, rect.height() - 20.0), 1.5, 1.5)


class _ExerciseCardWidget(_ClickableFrame):
    """Persistent reusable Bento card with 40x40 pose thumbnail, category accent framing & zero-flicker state updates."""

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

        self.setObjectName("ExerciseCard")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 9, 10, 9)
        lay.setSpacing(6)

        # Row 1: Category pill + stealth tag + duration + star button
        top = QHBoxLayout()
        top.setSpacing(5)
        self.cat_lbl = QLabel(exercise.category)
        top.addWidget(self.cat_lbl)

        self.stealth_lbl: QLabel | None = None
        if exercise.stealth_level == "stealth":
            self.stealth_lbl = QLabel("隐蔽")
            self.stealth_lbl.setObjectName("StealthBadge")
            top.addWidget(self.stealth_lbl)

        top.addStretch(1)

        self.dur_lbl = QLabel(format_duration_cn(exercise.duration_sec))
        self.dur_lbl.setObjectName("RowSub")
        top.addWidget(self.dur_lbl)

        self.star_btn = QPushButton()
        self.star_btn.setObjectName("StarBtn")
        self.star_btn.setFixedSize(22, 22)
        self.star_btn.setIconSize(QSize(13, 13))
        self.star_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.star_btn.clicked.connect(lambda: self.star_clicked.emit(self.exercise.id))
        top.addWidget(self.star_btn)
        lay.addLayout(top)

        # Row 2: Crisp 40x40 Pose Thumbnail + Title & Concise Benefit
        mid = QHBoxLayout()
        mid.setSpacing(9)

        self.thumb_box = QFrame()
        self.thumb_box.setObjectName("ThumbBox")
        self.thumb_box.setFixedSize(44, 44)
        tbl = QVBoxLayout(self.thumb_box)
        tbl.setContentsMargins(2, 2, 2, 2)
        self.thumb_lbl = QLabel()
        self.thumb_lbl.setFixedSize(40, 40)
        self.thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tbl.addWidget(self.thumb_lbl)
        mid.addWidget(self.thumb_box, 0, Qt.AlignmentFlag.AlignVCenter)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(3)
        txt_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.title_lbl = QLabel(exercise.name)
        self.title_lbl.setObjectName("RowTitle")
        self.benefit_lbl = QLabel(exercise.benefit)
        self.benefit_lbl.setObjectName("RowSub")
        self.benefit_lbl.setWordWrap(False)
        txt_col.addWidget(self.title_lbl)
        txt_col.addWidget(self.benefit_lbl)
        mid.addLayout(txt_col, 1)
        lay.addLayout(mid)

        # Row 3: Footer (vitality + quick launch)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.vit_lbl = QLabel(f"活力 +{exercise.vitality_reward}")
        self.vit_lbl.setObjectName("RowSub")
        foot.addWidget(self.vit_lbl)
        foot.addStretch(1)

        self.play_btn = QPushButton(" 跟练")
        self.play_btn.setObjectName("MicroPlayBtn")
        self.play_btn.setIconSize(QSize(11, 11))
        self.play_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.play_btn.clicked.connect(lambda: self.play_clicked.emit(self.exercise.id))
        foot.addWidget(self.play_btn)
        lay.addLayout(foot)

        self.apply_theme(self._theme)

    def enterEvent(self, event: QEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not (self._is_selected or self._is_running or self._hovered):
            return
        is_dark = self._theme == "dark"
        cat_col = QColor(EXERCISE_CATEGORY_COLORS.get(self.exercise.category, "#10B981"))
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 11.0, 11.0)
        p.setClipPath(clip)

        # Subtle top radial category wash on hover / active
        if self._is_selected or self._is_running or self._hovered:
            rg = QRadialGradient(QPointF(rect.left() + 30.0, rect.top() + 26.0), rect.width() * 0.72)
            glow = QColor(cat_col)
            if self._is_selected or self._is_running:
                glow.setAlpha(30 if is_dark else 16)
            else:
                glow.setAlpha(20 if is_dark else 11)
            rg.setColorAt(0.0, glow)
            rg.setColorAt(1.0, QColor(0, 0, 0, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(rg))
            p.drawRect(rect)

        # Delicate top-left active/running pill accent stripe
        if self._is_selected or self._is_running:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(cat_col))
            p.drawRoundedRect(QRectF(rect.left() + 14.0, rect.top(), 32.0, 2.6), 1.3, 1.3)

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        t = get_tokens(self._theme)
        cat_col = EXERCISE_CATEGORY_COLORS.get(self.exercise.category, t["accent"])
        cat_bg = hex_to_rgba(cat_col, 0.17 if self._theme == "dark" else 0.12)
        self.cat_lbl.setStyleSheet(
            f"background-color: {cat_bg}; color: {cat_col}; border-radius: 5px; "
            f"padding: 1px 6px; font-size: 10.5px; font-weight: 600;"
        )
        self.thumb_lbl.setPixmap(render_exercise_thumbnail(self.exercise, 40, self._theme))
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
            self.style().unpolish(self)
            self.style().polish(self)

            # Frame the 40x40 pose thumbnail subtly with category accent when active/running
            cat_col = EXERCISE_CATEGORY_COLORS.get(self.exercise.category, t["accent"])
            if is_selected or is_running:
                bd = hex_to_rgba(cat_col, 0.58 if self._theme == "dark" else 0.45)
                bg = hex_to_rgba(cat_col, 0.14 if self._theme == "dark" else 0.08)
                self.thumb_box.setStyleSheet(
                    f"QFrame#ThumbBox {{ background-color: {bg}; border: 1.2px solid {bd}; border-radius: 10px; }}"
                )
            else:
                self.thumb_box.setStyleSheet("")

            self.play_btn.setText(" 跟练中" if is_running else " 跟练")
            self.play_btn.setIcon(
                make_icon("activity" if is_running else "play", t["accent"], 11, 2.1)
            )
            self.update()
        if force or is_fav != self._is_fav:
            self._is_fav = is_fav
            self.star_btn.setIcon(
                make_icon(
                    "star_filled" if is_fav else "star",
                    "#F59E0B" if is_fav else t["icon_muted"],
                    13,
                    1.9,
                )
            )


class ExerciseStudioPage(QWidget):
    """Flagship Bento studio for browsing, studying freeze-frames, and launching seated exercises."""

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
        self._main_lay.setContentsMargins(0, 0, 8, 10)
        self._main_lay.setSpacing(12)

        # --------------------------------------------------------------
        # 1. Vertical Stacked Hero (Full-Width Dual-Core Stage + Details)
        # --------------------------------------------------------------
        hero = QFrame()
        hero.setObjectName("HeroCard")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(13, 12, 13, 13)
        hl.setSpacing(9)

        # Full-width Dual-Core Live Preview Stage (zero horizontal overflow at 780x690!)
        self.stage = DualPreviewStageWidget(self.state, self.scheduler, self._theme)
        self.stage.preview_cycle_updated.connect(self._on_preview_cycle_updated)
        hl.addWidget(self.stage)

        # Badges + favorite star row
        badge_row = QHBoxLayout()
        badge_row.setSpacing(5)
        self.hero_cat_pill = QLabel("下肢循环")
        self.hero_stealth_pill = QLabel("隐蔽可做")
        self.hero_stealth_pill.setObjectName("StealthBadge")
        self.hero_dur_pill = QLabel("48秒 · +12活力")
        self.hero_dur_pill.setObjectName("StealthBadge")

        badge_row.addWidget(self.hero_cat_pill)
        badge_row.addWidget(self.hero_stealth_pill)
        badge_row.addWidget(self.hero_dur_pill)
        badge_row.addStretch(1)

        self.hero_star_btn = QPushButton()
        self.hero_star_btn.setObjectName("StarBtn")
        self.hero_star_btn.setFixedSize(28, 28)
        self.hero_star_btn.setIconSize(QSize(16, 16))
        self.hero_star_btn.setToolTip("收藏 / 取消收藏此动作")
        self.hero_star_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.hero_star_btn.clicked.connect(self._on_toggle_hero_star)
        badge_row.addWidget(self.hero_star_btn)
        hl.addLayout(badge_row)

        # Title + Target Area inline header
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.hero_title = QLabel("踝泵促循环")
        self.hero_title.setObjectName("PageTitle")
        self.hero_target_lbl = QLabel("· 小腿腓肠肌 · 踝关节")
        self.hero_target_lbl.setObjectName("RowSub")
        title_row.addWidget(self.hero_title)
        title_row.addWidget(self.hero_target_lbl, 1)
        hl.addLayout(title_row)

        self.hero_howto = QLabel("")
        self.hero_howto.setObjectName("RowSub")
        self.hero_howto.setWordWrap(True)
        hl.addWidget(self.hero_howto)

        self.hero_avoid = QLabel("")
        self.hero_avoid.setObjectName("AvoidTipLabel")
        self.hero_avoid.setWordWrap(True)
        hl.addWidget(self.hero_avoid)

        # Interactive clickable freeze-frame step buttons (2-col grid)
        step_hdr = QLabel("步骤预览 · 点击定格")
        step_hdr.setObjectName("RowSub")
        hl.addWidget(step_hdr)

        self.steps_grid = QGridLayout()
        self.steps_grid.setContentsMargins(0, 0, 0, 2)
        self.steps_grid.setHorizontalSpacing(6)
        self.steps_grid.setVerticalSpacing(6)
        self.steps_grid.setColumnStretch(0, 1)
        self.steps_grid.setColumnStretch(1, 1)
        hl.addLayout(self.steps_grid)

        # Action row (compact & guaranteed zero overflow at 780x690)
        act_row = QHBoxLayout()
        act_row.setSpacing(7)

        self.btn_start_hero = QPushButton(" 开始跟练")
        self.btn_start_hero.setObjectName("PrimaryBtn")
        self.btn_start_hero.setFixedHeight(35)
        self.btn_start_hero.setIconSize(QSize(13, 13))
        self.btn_start_hero.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_start_hero.clicked.connect(self._on_hero_primary_clicked)

        self.btn_summon_coach = QPushButton(" 唤回示范窗")
        self.btn_summon_coach.setObjectName("TintedBtn")
        self.btn_summon_coach.setFixedHeight(35)
        self.btn_summon_coach.setIconSize(QSize(13, 13))
        self.btn_summon_coach.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_summon_coach.clicked.connect(self.open_coach_requested.emit)
        self.btn_summon_coach.hide()

        self.btn_hero_stop = QPushButton(" 停止")
        self.btn_hero_stop.setObjectName("GhostBtn")
        self.btn_hero_stop.setFixedHeight(35)
        self.btn_hero_stop.setIconSize(QSize(12, 12))
        self.btn_hero_stop.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_hero_stop.clicked.connect(self.scheduler.stop_exercise)
        self.btn_hero_stop.hide()

        self.btn_tempo_preview = QPushButton(" 0.7x")
        self.btn_tempo_preview.setObjectName("TempoPillBtn")
        self.btn_tempo_preview.setFixedHeight(35)
        self.btn_tempo_preview.setIconSize(QSize(13, 13))
        self.btn_tempo_preview.setToolTip("切换 0.7x 慢速预览与慢速跟练")
        self.btn_tempo_preview.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_tempo_preview.clicked.connect(self.scheduler.toggle_exercise_tempo)

        self.btn_random_pick = QPushButton(" 换一个")
        self.btn_random_pick.setObjectName("TintedBtn")
        self.btn_random_pick.setFixedHeight(35)
        self.btn_random_pick.setIconSize(QSize(13, 13))
        self.btn_random_pick.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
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
        # 2. Curated Multi-Step Routines Card (3x2 Symmetrical Grid)
        # --------------------------------------------------------------
        rt_card = QFrame()
        rt_card.setObjectName("Card")
        rtl = QVBoxLayout(rt_card)
        rtl.setContentsMargins(14, 11, 14, 12)
        rtl.setSpacing(9)

        rt_hdr = QHBoxLayout()
        rt_title = QLabel("组合跟练套餐")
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
        # 3. Category / Stealth / Favorites Filter Bar (fits cleanly in 460px)
        # --------------------------------------------------------------
        f_row = QHBoxLayout()
        f_row.setSpacing(6)

        f_track = QFrame()
        f_track.setObjectName("SegmentedTrack")
        ftl = QHBoxLayout(f_track)
        ftl.setContentsMargins(3, 3, 3, 3)
        ftl.setSpacing(2)

        self._filter_btns: dict[str, QPushButton] = {}
        short_labels = {
            "下肢循环": "下肢",
            "肩颈放松": "肩颈",
            "腰背舒展": "腰背",
            "手腕上肢": "手腕",
            "呼吸护眼": "呼眼",
        }
        filter_specs: list[tuple[str, str]] = [
            ("all", "全部"),
            *((cat, short_labels.get(cat, cat)) for cat in EXERCISE_CATEGORIES),
            ("stealth", "隐蔽"),
            ("fav", "收藏"),
        ]
        for key, label in filter_specs:
            fb = QPushButton(label)
            fb.setObjectName("FilterBtn")
            fb.setStyleSheet("padding: 4px 6px; font-size: 11px;")
            fb.setToolTip(key if key in EXERCISE_CATEGORIES else label)
            fb.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            fb.clicked.connect(lambda _c=False, k=key: self._set_filter(k))
            ftl.addWidget(fb)
            self._filter_btns[key] = fb
        f_row.addWidget(f_track)
        f_row.addStretch(1)

        self.grid_count_lbl = QLabel(f"{len(EXERCISES)}项")
        self.grid_count_lbl.setObjectName("MutedText")
        f_row.addWidget(self.grid_count_lbl)
        self._main_lay.addLayout(f_row)

        # --------------------------------------------------------------
        # 4. Persistent 2-Column Bento Exercise Library Grid (18 Cards)
        # --------------------------------------------------------------
        self._ex_grid_wrap = QWidget()
        self._ex_grid_wrap.setObjectName("EventsContainer")
        self._ex_grid = QGridLayout(self._ex_grid_wrap)
        self._ex_grid.setContentsMargins(0, 0, 0, 4)
        self._ex_grid.setHorizontalSpacing(9)
        self._ex_grid.setVerticalSpacing(9)
        self._ex_grid.setColumnStretch(0, 1)
        self._ex_grid.setColumnStretch(1, 1)
        self._main_lay.addWidget(self._ex_grid_wrap)

        # Create persistent card widgets ONCE (zero GC churn / flicker on click or refresh!)
        for ex in EXERCISES:
            card = _ExerciseCardWidget(ex, self._theme, self._ex_grid_wrap)
            card.clicked.connect(lambda e=ex: self._select_exercise(e))
            card.star_clicked.connect(self.scheduler.toggle_favorite_exercise)
            card.play_clicked.connect(self._on_card_play_clicked)
            self._cards_by_id[ex.id] = card

        self._empty_card = QFrame(self._ex_grid_wrap)
        self._empty_card.setObjectName("EmptyCard")
        el = QVBoxLayout(self._empty_card)
        el.setContentsMargins(20, 26, 20, 26)
        el.setSpacing(6)
        et = QLabel("还没有收藏的动作")
        et.setObjectName("EmptyTitle")
        et.setAlignment(Qt.AlignmentFlag.AlignCenter)
        es = QLabel("点击任意动作卡片右上角的星星，即可把常做的工位活血操收藏到这里")
        es.setObjectName("EmptySub")
        es.setAlignment(Qt.AlignmentFlag.AlignCenter)
        es.setWordWrap(True)
        el.addWidget(et)
        el.addWidget(es)
        self._empty_card.hide()

        self._main_lay.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll)

        self._layout_filtered_cards()

    # ------------------------------------------------------------------
    # Public Sync API
    # ------------------------------------------------------------------
    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.stage.set_theme(self._theme)
        self._rebuild_routines()
        for card in self._cards_by_id.values():
            card.apply_theme(self._theme)
        self._refresh_hero()
        self._update_card_states()

    def set_page_active(self, active: bool) -> None:
        self._page_active = bool(active)
        self.stage.set_active(self._page_active)

    def refresh(self) -> None:
        self.stage.sync_style()
        live = self.scheduler.current_exercise()
        if self.scheduler.phase == "exercising" and live is not None:
            # Auto-highlight ONLY when a NEW exercise starts/switches — never override manual browsing!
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
        """Launch exercise, or summon/expand coach window if this exact exercise is already running."""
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
    # Hero & Routine & Persistent Card Grid Updates
    # ------------------------------------------------------------------
    def _refresh_hero(self) -> None:
        t = get_tokens(self._theme)
        ex = self._selected
        cat_col = EXERCISE_CATEGORY_COLORS.get(ex.category, t["accent"])
        cat_bg = hex_to_rgba(cat_col, 0.17 if self._theme == "dark" else 0.12)

        self.hero_cat_pill.setText(ex.category)
        self.hero_cat_pill.setStyleSheet(
            f"background-color: {cat_bg}; color: {cat_col}; border-radius: 6px; "
            f"padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
        self.hero_stealth_pill.setText(STEALTH_LABELS.get(ex.stealth_level, "隐蔽可做"))
        self.hero_stealth_pill.setVisible(ex.stealth_level == "stealth")
        self.hero_dur_pill.setText(
            f"{format_duration_cn(ex.duration_sec)} · +{ex.vitality_reward}活力"
        )

        is_fav = ex.id in self.state.settings.favorite_exercises
        self.hero_star_btn.setIcon(
            make_icon(
                "star_filled" if is_fav else "star",
                "#F59E0B" if is_fav else t["icon_muted"],
                16,
                1.9,
            )
        )

        self.hero_title.setText(ex.name)
        self.hero_target_lbl.setText(f"· {ex.target_area}")
        self.hero_howto.setText(ex.how_to)
        self.hero_avoid.setText(f"注意：{ex.avoid_tip}")

        # Rebuild clickable step freeze-frame buttons ONLY when selected exercise changes (no widget churn!)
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
                btn.setToolTip(f"{step.detail}（点击定格预览此步姿势）")
                btn.clicked.connect(lambda _c=False, i=idx: self._on_step_freeze_clicked(i))
                self.steps_grid.addWidget(btn, idx // 2, idx % 2)
                self._step_btns.append(btn)
        else:
            for btn in self._step_btns:
                btn.set_theme_and_accent(self._theme, cat_col)
        self._sync_step_button_styles()

        # Sync tempo pill
        is_slow = self.scheduler.exercise_tempo < 0.85
        self.btn_tempo_preview.setText(" 0.7x" if is_slow else " 1.0x")
        self.btn_tempo_preview.setProperty("slow", is_slow)
        self.btn_tempo_preview.setIcon(
            make_icon("gauge", t["accent"] if is_slow else t["icon_default"], 13, 2.0)
        )
        self.btn_tempo_preview.style().unpolish(self.btn_tempo_preview)
        self.btn_tempo_preview.style().polish(self.btn_tempo_preview)

        live = self.scheduler.current_exercise()
        is_any_running = self.scheduler.phase == "exercising" and live is not None
        is_running_this = is_any_running and live is not None and live.id == ex.id
        if is_running_this:
            paused = self.scheduler.exercise_paused
            self.btn_start_hero.setText(" 继续" if paused else " 暂停")
            self.btn_start_hero.setIcon(
                make_icon("play" if paused else "pause", t["primary_btn_text"], 13)
            )
            self.btn_summon_coach.setIcon(make_icon("monitor", t["accent"], 13, 2.0))
            self.btn_summon_coach.show()
            self.btn_hero_stop.setIcon(make_icon("stop", t["icon_default"], 12))
            self.btn_hero_stop.show()
            self.btn_random_pick.hide()
        else:
            self.btn_start_hero.setText(" 开始跟练")
            self.btn_start_hero.setIcon(
                make_icon("play", t["primary_btn_text"], 13, 2.0)
            )
            if is_any_running:
                self.btn_summon_coach.setIcon(make_icon("monitor", t["accent"], 13, 2.0))
                self.btn_summon_coach.show()
                self.btn_random_pick.hide()
            else:
                self.btn_summon_coach.hide()
                self.btn_random_pick.show()
            self.btn_hero_stop.hide()

        self.btn_random_pick.setIcon(make_icon("shuffle", t["accent"], 13, 2.0))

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

        for idx, rt in enumerate(EXERCISE_ROUTINES):
            card = self._create_routine_card(rt)
            self._routine_grid.addWidget(card, idx // 2, idx % 2)

        # 6th slot: Mystery/Random Workout card for 2x3 symmetry
        rand_card = _RoutineCardWidget(t["accent"], self._theme)
        rand_card.clicked.connect(lambda: self.scheduler.start_random_exercise())
        rl = QVBoxLayout(rand_card)
        rl.setContentsMargins(13, 9, 11, 9)
        rl.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(5)
        badge = QLabel("盲盒推荐")
        bg = hex_to_rgba(t["accent"], 0.18 if self._theme == "dark" else 0.12)
        badge.setStyleSheet(
            f"background-color: {bg}; color: {t['accent']}; border-radius: 5px; "
            f"padding: 1px 6px; font-size: 10px; font-weight: 600;"
        )
        top.addWidget(badge)
        top.addStretch(1)
        ic = QLabel()
        ic.setPixmap(make_icon("shuffle", t["accent"], 13, 2.0).pixmap(13, 13))
        top.addWidget(ic)
        rl.addLayout(top)

        title = QLabel("随机一组")
        title.setObjectName("RowTitle")
        rl.addWidget(title)

        sub = QLabel("避开刚做，立即开练")
        sub.setObjectName("RowSub")
        sub.setWordWrap(True)
        rl.addWidget(sub)

        self._routine_grid.addWidget(rand_card, 2, 1)

    def _create_routine_card(self, rt: ExerciseRoutine) -> QFrame:
        card = _RoutineCardWidget(rt.accent_hex, self._theme)
        card.clicked.connect(lambda rid=rt.id: self.scheduler.start_routine(rid))

        lay = QVBoxLayout(card)
        lay.setContentsMargins(13, 9, 11, 9)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(5)
        badge = QLabel(rt.badge)
        bg = hex_to_rgba(rt.accent_hex, 0.19 if self._theme == "dark" else 0.12)
        badge.setStyleSheet(
            f"background-color: {bg}; color: {rt.accent_hex}; border-radius: 5px; "
            f"padding: 1px 6px; font-size: 10px; font-weight: 600;"
        )
        top.addWidget(badge)
        top.addStretch(1)

        meta = QLabel(
            f"{len(rt.exercise_ids)}项 · {format_duration_cn(routine_total_seconds(rt))}"
        )
        meta.setObjectName("RowSub")
        top.addWidget(meta)
        lay.addLayout(top)

        title = QLabel(rt.name)
        title.setObjectName("RowTitle")
        lay.addWidget(title)

        sub = QLabel(rt.subtitle)
        sub.setObjectName("RowSub")
        sub.setWordWrap(True)
        lay.addWidget(sub)
        return card

    def _layout_filtered_cards(self) -> None:
        for k, btn in self._filter_btns.items():
            btn.setProperty("active", k == self._filter_key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Detach from layout WITHOUT destroying persistent cards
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

        self.grid_count_lbl.setText(f"{len(filtered)}项")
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
