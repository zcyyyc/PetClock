"""Standalone frameless floating Exercise Coach Window with Dual-Core 60 FPS stage.

Decoupled from SpeechBubbleWidget to give users a crystal-clear, always-legible
2D FK human demonstration paired with interactive 菊花梨 companionship, elastic
3-2-1 prep posture countdown, animated inline-sweep step timeline, 0.7x slow-motion
toggle, luminous ease-out beat glow waves, and 3 adaptive window modes
(Standard / Wide / Compact Mini-Bar).
"""

from __future__ import annotations

import math
import random
import time
from typing import Callable, Literal

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QKeyEvent,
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
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .chibi_renderer import ChibiRenderer
from .exercise_guide_renderer import ExerciseGuideRenderer
from .exercises import (
    EXERCISE_CATEGORY_COLORS,
    EXERCISES,
    STEALTH_LABELS,
    SeatedExercise,
    compute_cycle_state,
)
from .icons import make_icon
from .models import AppState, custom_config_from_settings
from .scheduler import SeatScheduler
from .sound import play_exercise_cue, play_pat_chime, play_prep_tick
from .theme import build_coach_qss, get_tokens, normalize_theme
from .voice_coach import (
    speak_exercise_complete,
    speak_prep,
    speak_step,
    stop_voice,
)

CoachMode = Literal["standard", "wide", "compact"]

COACH_PAT_CHEERS = [
    "加油，跟紧节拍~",
    "姿势很标准~",
    "再坚持 {rem}~",
    "状态很不错~",
]

# Harmonious bright companion highlights for category gradients & glowing arc endpoints
_ACCENT_HI_MAP: dict[str, str] = {
    "#10B981": "#34D399",
    "#0EA5E9": "#38BDF8",
    "#8B5CF6": "#A78BFA",
    "#F59E0B": "#FCD34D",
    "#06B6D4": "#22D3EE",
}


def _clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def _ease_out_cubic(u: float) -> float:
    u = _clamp01(u)
    inv = 1.0 - u
    return 1.0 - inv * inv * inv


def _ease_out_quint(u: float) -> float:
    u = _clamp01(u)
    inv = 1.0 - u
    return 1.0 - inv * inv * inv * inv * inv


def _ease_out_back(u: float, overshoot: float = 1.95) -> float:
    u = _clamp01(u)
    c3 = overshoot + 1.0
    t = u - 1.0
    return 1.0 + c3 * t * t * t + overshoot * t * t


def _mix_color(c1: QColor, c2: QColor, k: float) -> QColor:
    k = _clamp01(k)
    return QColor(
        int(round(c1.red() + (c2.red() - c1.red()) * k)),
        int(round(c1.green() + (c2.green() - c1.green()) * k)),
        int(round(c1.blue() + (c2.blue() - c1.blue()) * k)),
        int(round(c1.alpha() + (c2.alpha() - c1.alpha()) * k)),
    )


def _accent_hi(accent: QColor, is_dark: bool) -> QColor:
    mapped = _ACCENT_HI_MAP.get(accent.name().upper())
    if mapped:
        return QColor(mapped)
    return accent.lighter(128 if is_dark else 118)


def _wrap_balanced_cjk(text: str, fm: QFontMetrics, max_w: float) -> list[str]:
    """Wrap CJK/mixed text into balanced lines with natural punctuation breaks & zero 1-2 char orphans."""
    s = text.strip()
    if not s:
        return []
    if fm.horizontalAdvance(s) <= max_w:
        return [s]

    break_after = set("，。！？～、·—：； ")
    no_line_start = set("，。！？～、·—：；」』）”~!?,.;:")

    # Prefer balanced 2-line split (never leaving a 1-2 char orphan tail!)
    best_pair: tuple[float, str, str] | None = None
    n = len(s)
    for i in range(3, n - 2):
        if s[i] in no_line_start:
            continue
        left = s[:i].rstrip()
        right = s[i:].lstrip()
        if len(left) < 3 or len(right) < 3:
            continue
        wl = fm.horizontalAdvance(left)
        wr = fm.horizontalAdvance(right)
        if wl <= max_w and wr <= max_w:
            score = abs(wl - wr)
            if left[-1] in break_after:
                score -= 52.0
            if best_pair is None or score < best_pair[0]:
                best_pair = (score, left, right)
    if best_pair is not None:
        return [best_pair[1], best_pair[2]]

    # Fallback: greedy multi-line wrap with orphan protection
    lines: list[str] = []
    cur = ""
    for ch in s:
        cand = cur + ch
        if cur and fm.horizontalAdvance(cand) > max_w and ch not in no_line_start:
            lines.append(cur.rstrip())
            cur = ch.lstrip()
        else:
            cur = cand
    if cur.strip():
        lines.append(cur.strip())
    if len(lines) >= 2 and len(lines[-1]) <= 2 and len(lines[-2]) >= 5:
        shift = 3 - len(lines[-1])
        lines[-1] = lines[-2][-shift:] + lines[-1]
        lines[-2] = lines[-2][:-shift]
    return lines


def _paint_soft_shadow(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    theme: str,
    beat_k: float = 0.0,
    accent: QColor | None = None,
) -> None:
    """Paint a 4-layer ambient shadow + silky ease-out outer beat aura around a frameless shell."""
    t = get_tokens(theme)
    is_dark = theme == "dark"
    sr, sg, sb = t["shadow_rgb"]
    alphas = (42, 25, 14, 6) if is_dark else (18, 11, 6, 3)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(Qt.PenStyle.NoPen)
    for idx, alpha in enumerate(alphas):
        spread = (idx + 1) * 2.4
        dy = (idx + 1) * 1.15
        sh_r = rect.adjusted(-spread, -spread * 0.55 + dy, spread, spread + dy)
        painter.setBrush(QBrush(QColor(sr, sg, sb, alpha)))
        painter.drawRoundedRect(sh_r, radius + spread * 0.5, radius + spread * 0.5)

    # Buttery smooth outer glow halo synced to step beat (zero layout jitter!)
    if beat_k > 0.01 and accent is not None:
        eased = _ease_out_cubic(beat_k)
        for spread, alpha_scale in ((5.5, 22), (3.0, 42), (1.3, 68)):
            glow = QColor(accent)
            glow.setAlpha(int(round(alpha_scale * eased * (1.15 if is_dark else 0.85))))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 1.8))
            painter.drawRoundedRect(
                rect.adjusted(-spread, -spread, spread, spread),
                radius + spread * 0.65,
                radius + spread * 0.65,
            )
    painter.restore()


def _paint_ambient_motes(
    painter: QPainter,
    rect: QRectF,
    accent: QColor,
    accent_hi: QColor,
    t: float,
    is_dark: bool,
    dim_factor: float = 1.0,
) -> None:
    """Paint gentle drifting studio bokeh light motes along the atmospheric periphery."""
    if dim_factor <= 0.05:
        return
    # Deterministic golden-ratio peripheral anchors (stay away from center human guide!)
    specs = (
        (0.08, 0.22, 13.0, 0.21, 0.0),
        (0.92, 0.26, 15.0, 0.18, 1.4),
        (0.14, 0.68, 11.0, 0.24, 2.7),
        (0.88, 0.72, 12.5, 0.19, 3.9),
        (0.24, 0.14, 9.5, 0.27, 4.8),
        (0.78, 0.16, 10.5, 0.22, 5.6),
    )
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect.adjusted(1.0, 1.0, -1.0, -1.0), 11.5, 11.5)
    painter.setClipPath(clip)
    painter.setPen(Qt.PenStyle.NoPen)

    for idx, (xn, yn, rad, spd, phase) in enumerate(specs):
        drift_y = ((yn - (t * spd * 0.16 + phase * 0.07)) % 1.0)
        sway_x = math.sin(t * (0.65 + idx * 0.11) + phase) * 0.028
        cx = rect.left() + (xn + sway_x) * rect.width()
        cy = rect.top() + (0.08 + drift_y * 0.84) * rect.height()
        twinkle = 0.55 + 0.45 * math.sin(t * (1.3 + idx * 0.23) + phase)
        base_alpha = (34.0 if is_dark else 24.0) * twinkle * dim_factor
        col = QColor(accent_hi if idx % 2 == 0 else accent)
        col.setAlpha(int(max(2, min(46, round(base_alpha)))))
        rg = QRadialGradient(QPointF(cx, cy), rad)
        rg.setColorAt(0.0, col)
        mid_c = QColor(col)
        mid_c.setAlpha(int(col.alpha() * 0.35))
        rg.setColorAt(0.55, mid_c)
        rg.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(cx, cy), rad, rad)
    painter.restore()


def _paint_stage_glass_rim(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    is_dark: bool,
) -> None:
    """Paint a refined top glass specular hairline + delicate studio rim depth."""
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    painter.setClipPath(clip)

    # Top subtle luminous hairline (gives Porcelain / Obsidian glass depth)
    top_hi = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.top())
    hi_a = 34 if is_dark else 165
    top_hi.setColorAt(0.0, QColor(255, 255, 255, 0))
    top_hi.setColorAt(0.22, QColor(255, 255, 255, hi_a))
    top_hi.setColorAt(0.78, QColor(255, 255, 255, hi_a))
    top_hi.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setPen(QPen(QBrush(top_hi), 1.1))
    painter.drawLine(
        QPointF(rect.left() + radius * 0.7, rect.top() + 1.1),
        QPointF(rect.right() - radius * 0.7, rect.top() + 1.1),
    )

    # Whisper-soft edge vignette along bottom for studio depth
    vig = QLinearGradient(rect.left(), rect.bottom() - 22.0, rect.left(), rect.bottom())
    vig.setColorAt(0.0, QColor(0, 0, 0, 0))
    vig.setColorAt(1.0, QColor(0, 0, 0, 26 if is_dark else 10))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(vig))
    painter.drawRect(QRectF(rect.left(), rect.bottom() - 22.0, rect.width(), 22.0))
    painter.restore()


def _paint_glow_wave_border(
    painter: QPainter,
    rect: QRectF,
    radius: float,
    accent: QColor,
    accent_hi: QColor,
    wave_progress: float,
    strength: float,
    is_dark: bool,
) -> None:
    """Paint a silky multi-layer ease-out luminous rim wave (zero harsh blocky flashes)."""
    if wave_progress >= 1.0 or strength <= 0.01:
        return
    u = _clamp01(wave_progress)
    # Smooth fast rise (first 12%), silky quintic ease-out decay
    rise = _ease_out_cubic(min(1.0, u / 0.12)) if u < 0.12 else 1.0
    decay = 1.0 - _ease_out_cubic(max(0.0, (u - 0.10) / 0.90))
    intensity = rise * decay * strength
    if intensity <= 0.01:
        return

    painter.save()
    painter.setBrush(Qt.BrushStyle.NoBrush)

    grad = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
    grad.setColorAt(0.0, accent)
    grad.setColorAt(0.5, accent_hi)
    grad.setColorAt(1.0, accent)

    # Outer soft bloom stroke
    bloom_c = QColor(accent)
    bloom_c.setAlpha(int(round((54 if is_dark else 36) * intensity)))
    painter.setPen(QPen(bloom_c, 5.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), radius - 0.5, radius - 0.5)

    # Mid silk rim
    mid_c = QColor(accent_hi)
    mid_c.setAlpha(int(round((115 if is_dark else 88) * intensity)))
    painter.setPen(QPen(mid_c, 2.4))
    painter.drawRoundedRect(rect.adjusted(1.0, 1.0, -1.0, -1.0), radius, radius)

    # Crisp luminous hairline
    core_c = QColor(accent_hi if is_dark else accent)
    core_c.setAlpha(int(round((195 if is_dark else 160) * intensity)))
    painter.setPen(QPen(QBrush(grad), 1.25))
    painter.setOpacity(min(1.0, intensity * 0.92))
    painter.drawRoundedRect(rect.adjusted(0.8, 0.8, -0.8, -0.8), radius, radius)
    painter.restore()


class _LuminousProgressBar(QWidget):
    """60 FPS smoothed gradient progress rail with glowing leading-edge orb & beat bloom."""

    def __init__(
        self,
        theme: str = "light",
        accent_hex: str = "#10B981",
        height: int = 6,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self._target_progress: float = 0.0
        self._disp_progress: float = 0.0
        self._beat_bloom: float = 0.0
        self._last_t = time.monotonic()
        self.setFixedHeight(height)

    def set_progress(self, progress: float) -> None:
        val = _clamp01(float(progress))
        # Instant reset when cycling back to 0.0 so bar doesn't drag backward visually
        if val < self._target_progress - 0.25 or val <= 0.001:
            self._disp_progress = val
        self._target_progress = val
        self.update()

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_accent(self, accent_hex: str) -> None:
        self._accent = QColor(accent_hex)
        self.update()

    def trigger_beat(self, strength: float = 0.85) -> None:
        self._beat_bloom = max(self._beat_bloom, _clamp01(strength))
        self.update()

    def tick_smooth(self, dt: float) -> None:
        changed = False
        diff = self._target_progress - self._disp_progress
        if abs(diff) > 0.0015:
            alpha = 1.0 - math.exp(-min(0.05, max(0.004, dt)) * 18.0)
            self._disp_progress += diff * alpha
            changed = True
        elif self._disp_progress != self._target_progress:
            self._disp_progress = self._target_progress
            changed = True
        if self._beat_bloom > 0.0:
            self._beat_bloom = max(0.0, self._beat_bloom - dt * 2.1)
            changed = True
        if changed:
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_t))
        self._last_t = now
        if self._beat_bloom > 0.0:
            self._beat_bloom = max(0.0, self._beat_bloom - dt * 1.9)

        t = get_tokens(self._theme)
        is_dark = self._theme == "dark"
        ac = self._accent
        ac_hi = _accent_hi(ac, is_dark)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = float(self.width()), float(self.height())
        cy = h * 0.5
        bar_h = max(4.0, h - 2.0)
        r = QRectF(0.0, cy - bar_h * 0.5, w, bar_h)
        rad = bar_h * 0.5

        # Recessed track
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(t["track_bg"])))
        p.drawRoundedRect(r, rad, rad)

        prog = max(self._disp_progress, self._target_progress if self._disp_progress <= 0.001 else self._disp_progress)
        if prog > 0.005:
            fw = min(w, max(bar_h, w * prog))
            fr = QRectF(0.0, r.top(), fw, bar_h)

            # Soft outer bloom during beat
            if self._beat_bloom > 0.02:
                glow = QColor(ac_hi)
                glow.setAlpha(int(round(68 * _ease_out_cubic(self._beat_bloom))))
                p.setBrush(QBrush(glow))
                p.drawRoundedRect(fr.adjusted(0.0, -1.2, 1.5, 1.2), rad + 1.2, rad + 1.2)

            grad = QLinearGradient(fr.left(), 0.0, fr.right(), 0.0)
            grad.setColorAt(0.0, ac)
            grad.setColorAt(1.0, ac_hi)
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(fr, rad, rad)

            # Crisp glowing leading-edge tip orb
            tx = min(w - rad, max(rad, fw - rad * 0.4))
            orb_glow = QColor(ac_hi)
            orb_glow.setAlpha(110 if is_dark else 85)
            p.setBrush(QBrush(orb_glow))
            p.drawEllipse(QPointF(tx, cy), rad + 1.8, rad + 1.8)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(QPointF(tx, cy), max(1.3, rad * 0.48), max(1.3, rad * 0.48))


class _BeatIndicatorDot(QWidget):
    """Subtle silent-friendly visual rhythm pulse indicator for Compact Stealth Mini-Bar."""

    def __init__(self, accent_hex: str = "#10B981", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._accent = QColor(accent_hex)
        self._paused: bool = False
        self._pulse: float = 0.0
        self._last_t = time.monotonic()
        self.setFixedSize(14, 14)

    def set_accent(self, accent_hex: str) -> None:
        self._accent = QColor(accent_hex)
        self.update()

    def set_paused(self, paused: bool) -> None:
        if self._paused != paused:
            self._paused = paused
            self.update()

    def trigger_beat(self, strong: bool = False) -> None:
        self._pulse = 1.0 if strong else 0.78
        self.update()

    def tick(self, dt: float) -> None:
        if self._pulse > 0.0:
            self._pulse = max(0.0, self._pulse - dt * 1.9)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        now = time.monotonic()
        self._last_t = now
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() * 0.5, self.height() * 0.5
        col = QColor("#F59E0B") if self._paused else self._accent

        # Expanding beat ripple ring
        if self._pulse > 0.02 and not self._paused:
            u = 1.0 - self._pulse
            ring_r = 3.2 + 3.8 * _ease_out_cubic(u)
            rc = QColor(col)
            rc.setAlpha(int(round(170 * self._pulse)))
            p.setPen(QPen(rc, 1.3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)

        # Gentle breathing ambient halo
        breath = 0.55 + 0.45 * math.sin(now * 3.4) if not self._paused else 0.35
        halo = QColor(col)
        halo.setAlpha(int(round(48 + 44 * max(breath * 0.5, self._pulse))))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(cx, cy), 4.8 + 1.0 * self._pulse, 4.8 + 1.0 * self._pulse)

        # Crisp core dot
        p.setBrush(QBrush(col))
        p.drawEllipse(QPointF(cx, cy), 3.0, 3.0)
        p.setBrush(QBrush(QColor(255, 255, 255, 165)))
        p.drawEllipse(QPointF(cx - 0.8, cy - 0.8), 1.0, 1.0)


class _AnimatedStepPill(QPushButton):
    """Custom-painted interactive timeline step button with silky 60 FPS inline fill progress sweep."""

    def __init__(
        self,
        step_index: int,
        label: str,
        duration_text: str,
        theme: str = "light",
        accent_hex: str = "#10B981",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(f"{step_index + 1}. {label} {duration_text}", parent)
        self._step_index = step_index
        self._step_label = label
        self._dur_text = duration_text
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self._is_active: bool = False
        self._is_frozen: bool = False
        self._is_completed: bool = False
        self._hovered: bool = False
        self._hover_k: float = 0.0
        self._target_prog: float = 0.0
        self._disp_prog: float = 0.0
        self._beat_flash: float = 0.0

        self.setObjectName("CoachStepBtn")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(28)

    def set_theme_and_accent(self, theme: str, accent_hex: str) -> None:
        self._theme = normalize_theme(theme)
        self._accent = QColor(accent_hex)
        self.update()

    def set_step_state(
        self,
        active: bool,
        frozen: bool,
        completed: bool = False,
        progress: float = 0.0,
        just_activated: bool = False,
    ) -> None:
        was_active = self._is_active
        self._is_active = active
        self._is_frozen = frozen
        self._is_completed = completed
        self.setProperty("active", active)
        self.setProperty("frozen", frozen)
        if active:
            clamped = _clamp01(progress)
            if not was_active or clamped < self._target_prog - 0.35:
                self._disp_prog = clamped
            self._target_prog = clamped
            if just_activated or not was_active:
                self._beat_flash = 1.0
        else:
            self._target_prog = 0.0
            self._disp_prog = 0.0
        self.update()

    def set_live_progress(self, progress: float) -> None:
        clamped = _clamp01(progress)
        if clamped < self._target_prog - 0.35:
            self._disp_prog = clamped
        self._target_prog = clamped

    def tick_smooth(self, dt: float) -> None:
        changed = False
        if self._is_active and not self._is_frozen:
            diff = self._target_prog - self._disp_prog
            if abs(diff) > 0.0015:
                k = 1.0 - math.exp(-min(0.05, max(0.004, dt)) * 20.0)
                self._disp_prog += diff * k
                changed = True
            elif self._disp_prog != self._target_prog:
                self._disp_prog = self._target_prog
                changed = True
        ht = 1.0 if self._hovered else 0.0
        if abs(ht - self._hover_k) > 0.01:
            k = 1.0 - math.exp(-min(0.05, max(0.004, dt)) * 18.0)
            self._hover_k += (ht - self._hover_k) * k
            changed = True
        if self._beat_flash > 0.0:
            self._beat_flash = max(0.0, self._beat_flash - dt * 2.4)
            changed = True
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

        # Clip region for silky inline fill sweep
        clip = QPainterPath()
        clip.addRoundedRect(rect, rad, rad)

        if self._is_frozen:
            amber = QColor("#F59E0B")
            bg = QColor(245, 158, 11, 44 if is_dark else 26)
            border_c = amber
            border_w = 1.4
            fg = QColor("#FBBF24" if is_dark else "#B45309")
            dur_fg = QColor("#FCD34D" if is_dark else "#D97706")
        elif self._is_active:
            bg = QColor(ac)
            bg.setAlpha(24 if is_dark else 16)
            border_c = _mix_color(ac, ac_hi, 0.45 * self._beat_flash)
            border_w = 1.35
            fg = ac_hi if is_dark else ac.darker(112)
            dur_fg = QColor(fg)
            dur_fg.setAlpha(215)
        else:
            base_bg = QColor(t["subcard_bg"])
            hov_bg = QColor(ac)
            hov_bg.setAlpha(24 if is_dark else 16)
            bg = _mix_color(base_bg, hov_bg, self._hover_k * 0.75)
            base_bd = QColor(t["card_border"])
            hov_bd = QColor(ac)
            hov_bd.setAlpha(135 if is_dark else 110)
            border_c = _mix_color(base_bd, hov_bd, self._hover_k)
            border_w = 1.0
            fg = _mix_color(QColor(t["text_secondary"]), QColor(t["text_primary"]), self._hover_k)
            dur_fg = QColor(t["text_muted"])

        # Base pill fill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(bg))
        p.drawPath(clip)

        # Inline silky progress fill sweep + bottom luminous micro-rail when active!
        if self._is_active and not self._is_frozen:
            prog = max(self._disp_prog, 0.02)
            sweep_w = rect.width() * prog
            p.save()
            p.setClipPath(clip)

            # Soft gradient sweep fill
            fill_grad = QLinearGradient(rect.left(), rect.top(), rect.left() + max(12.0, sweep_w), rect.top())
            c0 = QColor(ac)
            c0.setAlpha(42 if is_dark else 26)
            c1 = QColor(ac_hi)
            c1.setAlpha(int((76 if is_dark else 52) + 28 * self._beat_flash))
            fill_grad.setColorAt(0.0, c0)
            fill_grad.setColorAt(1.0, c1)
            p.setBrush(QBrush(fill_grad))
            p.drawRect(QRectF(rect.left(), rect.top(), sweep_w, rect.height()))

            # Delicate glowing vertical leading-edge sheen
            edge_x = rect.left() + sweep_w
            shimmer = QLinearGradient(edge_x - 10.0, 0.0, edge_x + 2.0, 0.0)
            shimmer.setColorAt(0.0, QColor(ac_hi.red(), ac_hi.green(), ac_hi.blue(), 0))
            shimmer.setColorAt(0.85, QColor(ac_hi.red(), ac_hi.green(), ac_hi.blue(), 110 if is_dark else 75))
            shimmer.setColorAt(1.0, QColor(255, 255, 255, 95 if is_dark else 115))
            p.setBrush(QBrush(shimmer))
            p.drawRect(QRectF(edge_x - 10.0, rect.top(), 12.0, rect.height()))

            # Bottom 2px luminous progress rail
            rail_grad = QLinearGradient(rect.left(), 0.0, edge_x, 0.0)
            rail_grad.setColorAt(0.0, ac)
            rail_grad.setColorAt(1.0, ac_hi)
            p.setBrush(QBrush(rail_grad))
            p.drawRect(QRectF(rect.left(), rect.bottom() - 2.2, sweep_w, 2.2))

            p.restore()

            # Brief ease-out outer border glow on activation
            if self._beat_flash > 0.03:
                fl_c = QColor(ac_hi)
                fl_c.setAlpha(int(round(90 * _ease_out_cubic(self._beat_flash))))
                p.setPen(QPen(fl_c, 2.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect, rad, rad)

        # Crisp pill border
        p.setPen(QPen(border_c, border_w))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, rad, rad)

        # Inner content: small status dot + crisp label + subtle tabular duration on right
        weight = QFont.Weight.Bold if (self._is_active or self._is_frozen) else QFont.Weight.Medium
        font = QFont("Microsoft YaHei UI", 8, weight)
        p.setFont(font)
        fm = QFontMetrics(font)

        dur_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold if self._is_active else QFont.Weight.Normal)
        dur_fm = QFontMetrics(dur_font)
        dur_w = dur_fm.horizontalAdvance(self._dur_text)

        pad_l = 8.0
        pad_r = 8.0
        cy = rect.center().y()

        # Left indicator dot (glowing active dot / amber lock dot / subtle done check dot)
        dot_space = 0.0
        if self._is_active or self._is_frozen or self._is_completed:
            dot_x = rect.left() + pad_l + 2.5
            dot_c = QColor("#F59E0B") if self._is_frozen else (ac_hi if is_dark else ac)
            if self._is_completed and not self._is_active and not self._is_frozen:
                dot_c = QColor(ac)
                dot_c.setAlpha(155)
            p.setPen(Qt.PenStyle.NoPen)
            if self._is_active and not self._is_frozen:
                halo = QColor(dot_c)
                halo.setAlpha(85)
                p.setBrush(QBrush(halo))
                p.drawEllipse(QPointF(dot_x, cy), 4.2, 4.2)
            p.setBrush(QBrush(dot_c))
            p.drawEllipse(QPointF(dot_x, cy), 2.4, 2.4)
            dot_space = 10.0

        avail_label_w = max(24.0, rect.width() - pad_l - pad_r - dot_space - dur_w - 6.0)
        label_full = f"{self._step_index + 1}. {self._step_label}"
        elided_lbl = fm.elidedText(label_full, Qt.TextElideMode.ElideRight, int(avail_label_w))

        p.setPen(fg)
        p.setFont(font)
        p.drawText(
            QRectF(rect.left() + pad_l + dot_space, rect.top(), avail_label_w + 2.0, rect.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided_lbl,
        )

        p.setPen(dur_fg)
        p.setFont(dur_font)
        p.drawText(
            QRectF(rect.right() - pad_r - dur_w - 2.0, rect.top(), dur_w + 2.0, rect.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            self._dur_text,
        )


class DualExerciseStageWidget(QWidget):
    """60 FPS Dual-Core stage: studio-lit 2D FK human guide + animated 菊花梨 coach seat + elastic prep overlay."""

    pet_patted = pyqtSignal()
    prep_skip_clicked = pyqtSignal()
    unfreeze_clicked = pyqtSignal()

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
        self._frozen_step_idx: int | None = None

        # Silky ease-out beat wave state
        self._beat_wave_t: float = 1.0
        self._beat_strength: float = 0.0

        # Smooth cheer / intro toast animation state
        self._cheer_text: str = ""
        self._cheer_shown_mono: float = 0.0
        self._cheer_until: float = 0.0

        # Interactive 菊花梨 coach seat hover & pat bounce state
        self._pet_seat_rect = QRectF()
        self._seat_hovered: bool = False
        self._seat_hover_k: float = 0.0
        self._pat_pop_mono: float = -10.0

        # Elastic 3-2-1 → GO prep countdown animation state
        self._was_prepping: bool = False
        self._prep_last_digit: int = -1
        self._prep_digit_mono: float = -10.0
        self._prep_last_rem: float = 3.0
        self._prep_go_mono: float = -10.0

        # Smooth rhythm ring progress & tempo-synced continuous animation clock
        self._ring_prog: float = 0.0
        self._anim_t: float = 0.0
        self._last_render_t = time.monotonic()

        self.guide_renderer = ExerciseGuideRenderer()
        self.chibi_renderer = ChibiRenderer()
        self.chibi_renderer.set_style(
            state.settings.pet_style,
            state.settings.custom_skin_path,
            custom_config=custom_config_from_settings(state.settings),
        )
        self.setMinimumHeight(188)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

        # Floating skip button centered cleanly during 3-2-1 prep posture countdown
        self.btn_prep_skip = QPushButton("跳过", self)
        self.btn_prep_skip.setObjectName("PrepSkipBtn")
        self.btn_prep_skip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_prep_skip.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_prep_skip.setFixedHeight(30)
        self.btn_prep_skip.clicked.connect(self.prep_skip_clicked.emit)
        self.btn_prep_skip.hide()

        # Slim floating resume pill aligned cleanly to bottom-left rhythm pill baseline
        self.btn_unfreeze = QPushButton("继续跟练", self)
        self.btn_unfreeze.setObjectName("UnfreezePillBtn")
        self.btn_unfreeze.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_unfreeze.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_unfreeze.setFixedHeight(22)
        self.btn_unfreeze.clicked.connect(self.unfreeze_clicked.emit)
        self.btn_unfreeze.hide()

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
        self._exercise = ex
        self._frozen_step_idx = None
        self._beat_wave_t = 1.0
        self._beat_strength = 0.0
        self._was_prepping = False
        self._prep_last_digit = -1
        self._prep_go_mono = -10.0
        self._ring_prog = 0.0
        self._anim_t = 0.0
        self.sync_overlay_buttons()
        self.update()

    def set_frozen_step(self, step_idx: int | None) -> None:
        self._frozen_step_idx = step_idx
        self.sync_overlay_buttons()
        self.update()

    def trigger_beat_pulse(self, strong: bool = False) -> None:
        self._beat_wave_t = 0.0
        self._beat_strength = 1.0 if strong else 0.78
        self.update()

    def show_cheer_toast(self, text: str, duration_ms: int = 2800) -> None:
        now = time.monotonic()
        self._cheer_text = text.strip()
        self._cheer_shown_mono = now
        self._cheer_until = now + max(1.0, duration_ms / 1000.0)
        self.update()

    def clear_cheer_toast(self) -> None:
        self._cheer_text = ""
        self._cheer_until = 0.0
        self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.sync_overlay_buttons()

    def sync_overlay_buttons(self) -> None:
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        prepping = self.scheduler.is_exercise_prepping()
        if prepping:
            self.btn_prep_skip.adjustSize()
            bw = max(76, self.btn_prep_skip.sizeHint().width() + 14)
            self.btn_prep_skip.setFixedWidth(bw)
            self.btn_prep_skip.move((w - bw) // 2, min(h - 38, int(h * 0.77)))
            if not self.btn_prep_skip.isVisible():
                self.btn_prep_skip.show()
            if self.btn_unfreeze.isVisible():
                self.btn_unfreeze.hide()
        else:
            if self.btn_prep_skip.isVisible():
                self.btn_prep_skip.hide()
            if self._frozen_step_idx is not None:
                self.btn_unfreeze.adjustSize()
                bw = max(78, self.btn_unfreeze.sizeHint().width() + 6)
                self.btn_unfreeze.setFixedWidth(bw)
                self.btn_unfreeze.move(8, h - 29)
                if not self.btn_unfreeze.isVisible():
                    self.btn_unfreeze.show()
            elif self.btn_unfreeze.isVisible():
                self.btn_unfreeze.hide()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        over = (
            self._pet_seat_rect.contains(event.position())
            and not self.scheduler.is_exercise_prepping()
        )
        if over != self._seat_hovered:
            self._seat_hovered = over
            self.update()
        if over:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        if self._seat_hovered:
            self._seat_hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._pet_seat_rect.contains(event.position())
            and not self.scheduler.is_exercise_prepping()
        ):
            self._pat_pop_mono = time.monotonic()
            self.chibi_renderer.trigger_pat_impulse()
            self.chibi_renderer.s_stamen_deg.kick(random.choice([-1, 1]) * 145.0)
            self.chibi_renderer.emit_burst("heart", 130.0, 82.0, count=3)
            self.chibi_renderer.emit_burst("star", 130.0, 72.0, count=3)
            self.pet_patted.emit()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_render_t))
        self._last_render_t = now

        # Advance silky beat wave (0 -> 1 over ~0.60s)
        if self._beat_wave_t < 1.0:
            self._beat_wave_t = min(1.0, self._beat_wave_t + dt / 0.60)

        # Smooth interactive seat hover interpolation
        ht = 1.0 if self._seat_hovered else 0.0
        if abs(ht - self._seat_hover_k) > 0.004:
            self._seat_hover_k += (ht - self._seat_hover_k) * (1.0 - math.exp(-dt * 16.0))
        else:
            self._seat_hover_k = ht

        ex = self._exercise
        accent_hex = EXERCISE_CATEGORY_COLORS.get(ex.category, "#10B981")
        accent = QColor(accent_hex)
        accent_hi = _accent_hi(accent, self._theme == "dark")
        t_tok = get_tokens(self._theme)
        is_dark = self._theme == "dark"

        prepping = self.scheduler.is_exercise_prepping()
        paused = self.scheduler.exercise_paused
        frozen = self._frozen_step_idx is not None
        tempo = max(0.5, float(self.scheduler.exercise_tempo))
        live_unpaused = (
            self.scheduler.phase == "exercising"
            and not prepping
            and not paused
            and not frozen
        )
        self._anim_t += dt * (tempo if live_unpaused else 1.0)
        anim_t = self._anim_t

        # Detect natural 3-2-1 -> GO transition (vs immediate manual skip)
        if prepping:
            self._prep_last_rem = self.scheduler.exercise_prep_remaining()
            self._was_prepping = True
        elif self._was_prepping:
            self._was_prepping = False
            if self._prep_last_rem <= 0.45:
                self._prep_go_mono = now
            self._beat_wave_t = 0.0
            self._beat_strength = 1.0

        if frozen and self._frozen_step_idx is not None:
            idx = max(0, min(len(ex.cycle_steps) - 1, self._frozen_step_idx))
            step = ex.cycle_steps[idx]
            step_phase = step.anim_phase
            step_prog = 0.72
            cyc_label = f"定格第 {idx + 1} 步 · {step.label}"
        elif prepping:
            step = ex.cycle_steps[0]
            step_phase = step.anim_phase
            step_prog = 0.0
            cyc_label = ""
        else:
            cyc = compute_cycle_state(ex, self.scheduler.exercise_item_elapsed())
            step_phase = cyc.step.anim_phase
            step_prog = cyc.step_progress
            rem_s = max(1, int(math.ceil(cyc.step_remaining_sec / tempo)))
            cyc_label = (
                f"已暂停 · {cyc.step.label}"
                if paused
                else f"{cyc.step.label} · {rem_s}s"
            )

        # Smooth ring progress without visual backward snap
        if prepping or step_prog < self._ring_prog - 0.35 or frozen:
            self._ring_prog = step_prog
        else:
            self._ring_prog += (step_prog - self._ring_prog) * (1.0 - math.exp(-dt * 18.0))

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w, h = float(self.width()), float(self.height())
        full_r = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        mote_t = 0.0 if (paused or frozen) else anim_t

        # Layout split: Vision field uses full width + corner companion dock; others use ~71.5% / 28.5% split!
        if ex.view_mode == "vision_field":
            guide_r = full_r
            pet_sz = min(96.0, h * 0.44)
            self._pet_seat_rect = QRectF(w - pet_sz - 8.0, h - pet_sz - 6.0, pet_sz, pet_sz)
            self.guide_renderer.render(
                painter,
                guide_r,
                exercise=ex,
                step_phase=step_phase,
                step_progress=step_prog,
                t=anim_t,
                theme=self._theme,
                paused=paused or prepping,
                frozen=frozen,
                detail_level="full",
                draw_backdrop=True,
            )
            _paint_stage_glass_rim(painter, guide_r, 12.0, is_dark)
            self._paint_vision_companion_dock(
                painter,
                self._pet_seat_rect,
                ex,
                step_phase,
                step_prog,
                anim_t,
                accent,
                accent_hi,
                is_dark,
                t_tok,
                paused or prepping,
                frozen,
            )
        else:
            gap = 8.0
            pet_w = max(116.0, min(148.0, w * 0.285))
            guide_w = max(160.0, w - pet_w - gap)
            guide_r = QRectF(0.5, 0.5, guide_w, h - 1.0)
            self._pet_seat_rect = QRectF(guide_w + gap, 0.5, pet_w - 0.5, h - 1.0)

            self.guide_renderer.render(
                painter,
                guide_r,
                exercise=ex,
                step_phase=step_phase,
                step_progress=step_prog,
                t=anim_t,
                theme=self._theme,
                paused=paused or prepping,
                frozen=frozen,
                detail_level="full",
                draw_backdrop=True,
            )
            _paint_ambient_motes(
                painter,
                guide_r,
                accent,
                accent_hi,
                mote_t,
                is_dark,
                dim_factor=0.35 if (paused or frozen) else 0.90,
            )
            _paint_stage_glass_rim(painter, guide_r, 12.0, is_dark)

            self._paint_coach_seat(
                painter,
                self._pet_seat_rect,
                ex,
                step_phase,
                step_prog,
                now,
                anim_t,
                accent,
                accent_hi,
                is_dark,
                t_tok,
                paused or prepping,
                frozen,
                prepping,
            )

        # Live step rhythm badge floating at bottom-left of guide stage (when active & not prepping/frozen)
        if cyc_label and not prepping and not frozen:
            self._paint_live_rhythm_pill(
                painter, guide_r, cyc_label, accent, accent_hi, is_dark, t_tok, paused, now
            )

        # Silky multi-pass ease-out visual beat glow wave on step transitions (works 100% silently!)
        if self._beat_wave_t < 1.0 and not prepping:
            _paint_glow_wave_border(
                painter,
                guide_r,
                12.0,
                accent,
                accent_hi,
                self._beat_wave_t,
                self._beat_strength,
                is_dark,
            )
            if ex.view_mode != "vision_field":
                _paint_glow_wave_border(
                    painter,
                    self._pet_seat_rect,
                    12.0,
                    accent,
                    accent_hi,
                    self._beat_wave_t,
                    self._beat_strength * 0.75,
                    is_dark,
                )

        # Floating animated balanced multi-line cheer / intro toast bubble (ZERO overlap or orphan wraps!)
        if self._cheer_text and now < self._cheer_until and not prepping:
            self._paint_cheer_toast(
                painter, full_r, guide_r, ex, accent, accent_hi, is_dark, t_tok, frozen, now
            )
        elif self._cheer_text and now >= self._cheer_until:
            self._cheer_text = ""

        # 3-2-1 Prep Posture Overlay (+ natural GO burst dissolve!)
        go_elapsed = now - self._prep_go_mono
        if prepping:
            self._paint_prep_overlay(
                painter, full_r, ex, accent, accent_hi, is_dark, t_tok, now, go_u=None
            )
        elif 0.0 <= go_elapsed < 0.42:
            self._paint_prep_overlay(
                painter,
                full_r,
                ex,
                accent,
                accent_hi,
                is_dark,
                t_tok,
                now,
                go_u=go_elapsed / 0.42,
            )

    def _paint_coach_seat(
        self,
        painter: QPainter,
        seat_r: QRectF,
        ex: SeatedExercise,
        step_phase: str,
        step_prog: float,
        now: float,
        anim_t: float,
        accent: QColor,
        accent_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        chibi_paused: bool,
        frozen: bool,
        prepping: bool,
    ) -> None:
        """Paint the studio-lit 菊花梨 coach seat: gradient backdrop, pedestal, rhythm ring & hover affordance."""
        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(seat_r, 12.0, 12.0)

        # 1. Refined vertical studio gradient backdrop + subtle accent spotlight
        bg_grad = QLinearGradient(seat_r.left(), seat_r.top(), seat_r.left(), seat_r.bottom())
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

        # Ambient studio spotlight radial behind 菊花梨
        ring_col = QColor("#F59E0B") if frozen else accent
        ring_hi = QColor("#FCD34D") if frozen else accent_hi
        pet_box = seat_r.adjusted(3.0, 8.0, -3.0, -12.0)
        rcx, rcy = pet_box.center().x(), pet_box.center().y()
        spot_cx = rcx
        spot_cy = rcy
        spot_rad = max(seat_r.width(), seat_r.height()) * 0.62
        spot = QRadialGradient(QPointF(spot_cx, spot_cy), spot_rad)
        sc = QColor(ring_col)
        sc.setAlpha(int((42 if is_dark else 26) + (24 if is_dark else 16) * self._seat_hover_k))
        spot.setColorAt(0.0, sc)
        spot.setColorAt(0.62, QColor(sc.red(), sc.green(), sc.blue(), int(sc.alpha() * 0.25)))
        spot.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(spot))
        painter.drawRect(seat_r)

        # Top studio spotlight cone sheen
        cone = QLinearGradient(spot_cx, seat_r.top(), spot_cx, seat_r.top() + seat_r.height() * 0.45)
        cone.setColorAt(0.0, QColor(255, 255, 255, 22 if is_dark else 115))
        cone.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(QBrush(cone))
        painter.drawRect(QRectF(seat_r.left(), seat_r.top(), seat_r.width(), seat_r.height() * 0.45))

        # 2. Outer Smooth Rhythm Ring around 菊花梨's stage box
        ring_r = min(pet_box.width(), pet_box.height()) * 0.47
        ring_rect = QRectF(rcx - ring_r, rcy - ring_r, ring_r * 2.0, ring_r * 2.0)

        # Track groove
        track_c = QColor(t_tok["ring_track"])
        track_c.setAlpha(185 if is_dark else 210)
        painter.setPen(QPen(track_c, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(ring_rect)

        # Continuous sweeping luminous arc + glowing endpoint orb
        eff_prog = 1.0 if frozen else (0.0 if prepping else max(0.015, self._ring_prog))
        if eff_prog > 0.005:
            span = -int(round(eff_prog * 360.0 * 16.0))

            bloom_c = QColor(ring_col)
            bloom_c.setAlpha(int((48 if is_dark else 30) + 22 * self._seat_hover_k))
            painter.setPen(QPen(bloom_c, 6.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring_rect, 90 * 16, span)

            arc_grad = QLinearGradient(ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom())
            arc_grad.setColorAt(0.0, ring_col)
            arc_grad.setColorAt(1.0, ring_hi)
            painter.setPen(QPen(QBrush(arc_grad), 2.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring_rect, 90 * 16, span)

        if not frozen and eff_prog > 0.01:
            tip_ang = math.radians(-90.0 + eff_prog * 360.0)
            tx = rcx + math.cos(tip_ang) * ring_r
            ty = rcy + math.sin(tip_ang) * ring_r
            orb_h = QColor(ring_hi)
            orb_h.setAlpha(100 if is_dark else 78)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(orb_h))
            painter.drawEllipse(QPointF(tx, ty), 5.2, 5.2)
            painter.setBrush(QBrush(ring_hi))
            painter.drawEllipse(QPointF(tx, ty), 3.0, 3.0)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(tx, ty), 1.4, 1.4)

        # 3. Luminous Studio Pedestal directly beneath 菊花梨's feet
        ped_y = rcy + ring_r * 0.56
        ped_rx = min(seat_r.width() * 0.34, 37.0)
        ped_ry = 6.4
        breath_k = 0.5 + 0.5 * math.sin(now * 2.8)
        ped_glow = QRadialGradient(QPointF(rcx, ped_y), ped_rx * 1.15)
        pc = QColor(ring_hi if is_dark else ring_col)
        pc.setAlpha(int((56 if is_dark else 42) + 22 * self._seat_hover_k + 16 * breath_k))
        ped_glow.setColorAt(0.0, pc)
        ped_glow.setColorAt(0.68, QColor(pc.red(), pc.green(), pc.blue(), int(pc.alpha() * 0.32)))
        ped_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(ped_glow))
        painter.drawEllipse(QPointF(rcx, ped_y), ped_rx * 1.15, ped_ry * 1.45)

        # Crisp pedestal floor ellipse & subtle contact shadow
        sh_c = QColor(0, 0, 0, 72 if is_dark else 26)
        painter.setBrush(QBrush(sh_c))
        painter.drawEllipse(QPointF(rcx, ped_y + 0.8), ped_rx * 0.64, ped_ry * 0.52)

        rim_c = QColor(ring_hi if is_dark else ring_col)
        rim_c.setAlpha(int((115 if is_dark else 90) + 55 * self._seat_hover_k))
        painter.setPen(QPen(rim_c, 1.05))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(
            QRectF(rcx - ped_rx * 0.82, ped_y - ped_ry * 0.62, ped_rx * 1.64, ped_ry * 1.24),
            195 * 16,
            150 * 16,
        )

        # Expanding joyful pat ripple ring when clicked
        pat_dt = now - self._pat_pop_mono
        pat_scale = 0.0
        if 0.0 <= pat_dt < 0.45:
            pu = pat_dt / 0.45
            pat_scale = math.sin(pu * math.pi) * math.exp(-pu * 2.2) * 0.065
            rip_r = ring_r * (0.65 + 0.55 * _ease_out_cubic(pu))
            rip_c = QColor(ring_hi)
            rip_c.setAlpha(int(round(165 * (1.0 - pu))))
            painter.setPen(QPen(rip_c, 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(rcx, rcy), rip_r, rip_r)

        # 4. Render 菊花梨 with gentle interactive hover & pat elastic scale!
        scale_k = 1.0 + 0.036 * self._seat_hover_k + pat_scale
        painter.save()
        painter.translate(rcx, rcy)
        painter.scale(scale_k, scale_k)
        painter.translate(-rcx, -rcy)
        self.chibi_renderer.render(
            painter,
            pet_box.adjusted(2.0, 2.0, -2.0, -2.0),
            pose="exercise",
            t=anim_t,
            facing_right=False,
            exercise_anim_id=ex.anim_id,
            exercise_step_phase=step_phase,
            exercise_step_progress=step_prog,
            exercise_paused=chibi_paused,
            exercise_frozen=frozen,
            exercise_suppress_ring=True,
        )
        painter.restore()

        # 5. Interactive affordance pill caption ("点我打气") — only visible on hover
        if self._seat_hover_k > 0.05:
            cap_w = min(seat_r.width() - 14.0, 68.0)
            cap_h = 19.0
            cap_r = QRectF(
                rcx - cap_w * 0.5,
                seat_r.bottom() - cap_h - 6.0,
                cap_w,
                cap_h,
            )
            painter.save()
            painter.setOpacity(painter.opacity() * self._seat_hover_k)
            pill_bg = QColor(ring_col)
            pill_bg.setAlpha(44 if is_dark else 28)
            pill_bd = QColor(ring_col)
            pill_bd.setAlpha(110 if is_dark else 85)
            painter.setPen(QPen(pill_bd, 0.9))
            painter.setBrush(QBrush(pill_bg))
            painter.drawRoundedRect(cap_r, cap_h * 0.5, cap_h * 0.5)

            cap_fg = ring_hi if is_dark else ring_col
            painter.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold))
            painter.setPen(cap_fg)
            painter.drawText(cap_r, Qt.AlignmentFlag.AlignCenter, "点我打气")
            painter.restore()

        painter.restore()  # end clip

        _paint_stage_glass_rim(painter, seat_r, 12.0, is_dark)

        # Seat border (smoothly illuminates on hover!)
        bd_base = QColor(t_tok["card_border"])
        bd_hov = QColor(ring_col)
        bd_hov.setAlpha(185 if is_dark else 145)
        painter.setPen(QPen(_mix_color(bd_base, bd_hov, self._seat_hover_k), 1.0 + 0.35 * self._seat_hover_k))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(seat_r, 12.0, 12.0)
        painter.restore()

    def _paint_vision_companion_dock(
        self,
        painter: QPainter,
        dock_r: QRectF,
        ex: SeatedExercise,
        step_phase: str,
        step_prog: float,
        now: float,
        accent: QColor,
        accent_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        chibi_paused: bool,
        frozen: bool,
    ) -> None:
        """Paint the corner frosted companion dock for `vision_field` (`eye_track`) mode."""
        painter.save()
        ring_col = QColor("#F59E0B") if frozen else accent
        ring_hi = QColor("#FCD34D") if frozen else accent_hi

        # Translucent frosted glass dock card
        seat_bg = QColor(t_tok["card_bg"])
        seat_bg.setAlpha(206 if is_dark else 226)
        bd_col = _mix_color(QColor(t_tok["card_border"]), ring_col, 0.25 + 0.65 * self._seat_hover_k)
        painter.setPen(QPen(bd_col, 1.05 + 0.3 * self._seat_hover_k))
        painter.setBrush(QBrush(seat_bg))
        painter.drawRoundedRect(dock_r, 13.0, 13.0)

        # Subtle outer circular rhythm ring inside dock
        rcx, rcy = dock_r.center().x(), dock_r.center().y()
        rr = min(dock_r.width(), dock_r.height()) * 0.44
        rrect = QRectF(rcx - rr, rcy - rr, rr * 2.0, rr * 2.0)
        tr_c = QColor(ring_col)
        tr_c.setAlpha(38 if is_dark else 30)
        painter.setPen(QPen(tr_c, 2.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(rrect)

        eff_prog = 1.0 if frozen else self._ring_prog
        if eff_prog > 0.005:
            painter.setPen(QPen(ring_hi if is_dark else ring_col, 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(rrect, 90 * 16, -int(round(eff_prog * 360.0 * 16.0)))

        # Soft mini luminous pedestal under 菊花梨
        ped_y = dock_r.bottom() - 9.0
        ped = QRadialGradient(QPointF(rcx, ped_y), dock_r.width() * 0.36)
        pc = QColor(ring_col)
        pc.setAlpha(52 if is_dark else 36)
        ped.setColorAt(0.0, pc)
        ped.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(ped))
        painter.drawEllipse(QPointF(rcx, ped_y), dock_r.width() * 0.34, 5.5)

        scale_k = 1.0 + 0.04 * self._seat_hover_k
        painter.save()
        painter.translate(rcx, rcy)
        painter.scale(scale_k, scale_k)
        painter.translate(-rcx, -rcy)
        self.chibi_renderer.render(
            painter,
            dock_r.adjusted(2.0, 2.0, -2.0, -2.0),
            pose="exercise",
            t=now,
            facing_right=False,
            exercise_anim_id=ex.anim_id,
            exercise_step_phase=step_phase,
            exercise_step_progress=step_prog,
            exercise_paused=chibi_paused,
            exercise_frozen=frozen,
            exercise_suppress_orb=True,
            exercise_suppress_ring=True,
        )
        painter.restore()
        painter.restore()

    def _paint_live_rhythm_pill(
        self,
        painter: QPainter,
        guide_r: QRectF,
        cyc_label: str,
        accent: QColor,
        accent_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        paused: bool,
        now: float,
    ) -> None:
        """Paint the refined frosted glass live rhythm pill with breathing status dot."""
        painter.save()
        font = QFont("Microsoft YaHei UI", 8, QFont.Weight.DemiBold)
        painter.setFont(font)
        tw = painter.fontMetrics().horizontalAdvance(cyc_label)
        pw = min(guide_r.width() - 16.0, tw + 28.0)
        ph = 23.0
        pr = QRectF(guide_r.left() + 8.0, guide_r.bottom() - ph - 8.0, pw, ph)

        # Subtle soft drop shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 38 if is_dark else 16)))
        painter.drawRoundedRect(pr.translated(0.0, 1.5), 10.0, 10.0)

        bg = QColor(t_tok["card_bg"])
        bg.setAlpha(232 if is_dark else 242)
        dot_c = QColor("#F59E0B") if paused else (accent_hi if is_dark else accent)
        bd = QColor(dot_c)
        bd.setAlpha(145 if is_dark else 112)
        painter.setPen(QPen(bd, 1.05))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(pr, 10.0, 10.0)

        # Breathing live dot inside pill
        dot_x = pr.left() + 10.5
        dot_y = pr.center().y()
        breath = 0.55 + 0.45 * math.sin(now * 3.8) if not paused else 0.4
        halo = QColor(dot_c)
        halo.setAlpha(int(round(60 + 55 * breath)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(QPointF(dot_x, dot_y), 4.6, 4.6)
        painter.setBrush(QBrush(dot_c))
        painter.drawEllipse(QPointF(dot_x, dot_y), 2.5, 2.5)

        painter.setPen(dot_c)
        painter.drawText(
            QRectF(pr.left() + 18.0, pr.top(), pr.width() - 24.0, ph),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            cyc_label,
        )
        painter.restore()

    def _paint_cheer_toast(
        self,
        painter: QPainter,
        full_r: QRectF,
        guide_r: QRectF,
        ex: SeatedExercise,
        accent: QColor,
        accent_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        frozen: bool,
        now: float,
    ) -> None:
        """Paint 菊花梨's smooth fade + upward float-in cheer/intro bubble (zero head overlap & zero orphan wrap!)."""
        age = max(0.0, now - self._cheer_shown_mono)
        rem_toast = max(0.0, self._cheer_until - now)

        enter_u = _clamp01(age / 0.30)
        exit_u = _clamp01(rem_toast / 0.36)
        alpha_k = _ease_out_cubic(enter_u) * _ease_out_cubic(exit_u)
        if alpha_k <= 0.01:
            return

        # Silky upward float-in (+9px -> 0) and gentle dissolve drift (0 -> -5px)
        float_dy = (1.0 - _ease_out_back(enter_u, 1.4)) * 9.0 - (1.0 - exit_u) * 5.0

        painter.save()
        painter.setOpacity(alpha_k)
        c_font = QFont("Microsoft YaHei UI")
        c_font.setPixelSize(10)
        c_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(c_font)
        fm = QFontMetrics(c_font)

        dot_pad = 16.0
        pad_x = 9.0
        pad_y = 4.5
        line_h = float(fm.height())
        line_gap = 2.0

        if ex.view_mode == "vision_field":
            max_box_w = min(guide_r.width() - 40.0, 420.0)
            align_mode = "center"
            anchor_right = guide_r.right() - 8.0
            top_y = guide_r.top() + 7.0
        else:
            # Anchor top-right over 菊花梨's open studio sky + clear right sky of guide_r (x >= guide_r.right() - 86)!
            # Guaranteed ZERO overlap with human head, mirror badge, callouts, AND 菊花梨's rhythm ring!
            safe_guide_intrusion = 84.0
            pet_span = max(0.0, full_r.right() - guide_r.right())
            max_box_w = min(full_r.width() - 16.0, max(186.0, pet_span + safe_guide_intrusion))
            align_mode = "right"
            anchor_right = full_r.right() - 7.0
            top_y = full_r.top() + (32.0 if frozen else 5.0)

        max_text_w = max(110.0, max_box_w - dot_pad - pad_x)
        lines = _wrap_balanced_cjk(self._cheer_text, fm, max_text_w)
        if not lines:
            painter.restore()
            return

        text_w = max(float(fm.horizontalAdvance(ln)) for ln in lines) + 2.0
        text_h = len(lines) * line_h + max(0, len(lines) - 1) * line_gap
        pw = text_w + dot_pad + pad_x
        ph = text_h + pad_y * 2.0

        if align_mode == "center":
            bx = guide_r.center().x() - pw * 0.5
        else:
            bx = anchor_right - pw
        by = top_y + float_dy
        tr = QRectF(bx, by, pw, ph)

        # Delicate floating shadow
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(0, 0, 0, 44 if is_dark else 18)))
        painter.drawRoundedRect(tr.translated(0.0, 2.0), 10.0, 10.0)

        # Frosted glass bubble surface
        tbg = QColor(t_tok["card_bg"])
        tbg.setAlpha(244 if is_dark else 250)
        tbd = QColor(accent_hi if is_dark else accent)
        tbd.setAlpha(155 if is_dark else 125)
        painter.setPen(QPen(tbd, 1.05))
        painter.setBrush(QBrush(tbg))
        painter.drawRoundedRect(tr, 10.0, 10.0)

        # Delicate glowing sparkle dot aligned to first text line
        dot_x = tr.left() + 9.5
        dot_y = tr.top() + pad_y + line_h * 0.5
        spark_c = accent_hi if is_dark else accent
        sh = QColor(spark_c)
        sh.setAlpha(72)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(sh))
        painter.drawEllipse(QPointF(dot_x, dot_y), 4.0, 4.0)
        painter.setBrush(QBrush(spark_c))
        painter.drawEllipse(QPointF(dot_x, dot_y), 2.1, 2.1)

        # Draw each balanced line cleanly (100% readable, zero orphan char, zero ellipsis!)
        painter.setPen(QColor(t_tok["text_primary"]) if is_dark else accent.darker(118))
        y_cursor = tr.top() + pad_y
        for ln in lines:
            painter.drawText(
                QRectF(tr.left() + dot_pad, y_cursor, text_w + 2.0, line_h + 1.0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                ln,
            )
            y_cursor += line_h + line_gap
        painter.restore()

    def _paint_prep_overlay(
        self,
        painter: QPainter,
        rect: QRectF,
        ex: SeatedExercise,
        accent: QColor,
        accent_hi: QColor,
        is_dark: bool,
        t_tok: dict,
        now: float,
        go_u: float | None = None,
    ) -> None:
        """Paint the studio-grade elastic 3-2-1 → GO prep countdown with sweeping glowing arc."""
        is_go = go_u is not None
        if is_go:
            u_go = _clamp01(go_u or 0.0)
            scrim_alpha_k = 1.0 - _ease_out_cubic(u_go)
            frac = 0.0
            digit_str = "GO"
            pop_u = _clamp01(u_go / 0.55)
            ripple_u = u_go
        else:
            rem = self.scheduler.exercise_prep_remaining()
            total = max(0.1, self.scheduler.EXERCISE_PREP_SECONDS)
            frac = _clamp01(rem / total)
            digit = max(1, int(math.ceil(rem)))
            if digit != self._prep_last_digit:
                self._prep_last_digit = digit
                self._prep_digit_mono = now
            digit_str = str(digit)
            scrim_alpha_k = 1.0
            pop_u = _clamp01((now - self._prep_digit_mono) / 0.38)
            ripple_u = _clamp01((now - self._prep_digit_mono) / 0.72)

        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 12.0, 12.0)
        painter.setClipPath(clip)

        # 1. Soft frosted glass scrim with gentle radial accent center glow
        veil_grad = QLinearGradient(rect.left(), rect.top(), rect.left(), rect.bottom())
        if is_dark:
            c_top = QColor(14, 18, 28, int(round(224 * scrim_alpha_k)))
            c_bot = QColor(10, 13, 20, int(round(236 * scrim_alpha_k)))
        else:
            c_top = QColor(251, 252, 255, int(round(232 * scrim_alpha_k)))
            c_bot = QColor(242, 246, 251, int(round(242 * scrim_alpha_k)))
        veil_grad.setColorAt(0.0, c_top)
        veil_grad.setColorAt(1.0, c_bot)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(veil_grad))
        painter.drawRoundedRect(rect, 12.0, 12.0)

        cx = rect.center().x()
        ring_cy = rect.top() + rect.height() * 0.33
        ring_r = 30.0 * (1.0 + 0.16 * _ease_out_cubic(go_u or 0.0) if is_go else 1.0)
        ring_rect = QRectF(cx - ring_r, ring_cy - ring_r, ring_r * 2.0, ring_r * 2.0)

        # Center studio radial spotlight behind dial
        rad_spot = QRadialGradient(QPointF(cx, ring_cy), ring_r * 2.9)
        sp_c = QColor(accent_hi if is_dark else accent)
        sp_c.setAlpha(int(round((46 if is_dark else 30) * scrim_alpha_k)))
        rad_spot.setColorAt(0.0, sp_c)
        rad_spot.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(rad_spot))
        painter.drawEllipse(QPointF(cx, ring_cy), ring_r * 2.9, ring_r * 2.9)

        # 2. Expanding translucent beat shockwave ripple on each 3 → 2 → 1 → GO transition!
        if ripple_u < 1.0:
            rip_r = ring_r + (24.0 if is_go else 18.0) * _ease_out_cubic(ripple_u)
            rip_c = QColor(accent_hi if is_dark else accent)
            rip_c.setAlpha(int(round((150 if is_go else 115) * (1.0 - ripple_u) * scrim_alpha_k)))
            painter.setPen(QPen(rip_c, 2.2 * (1.0 - ripple_u * 0.5)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, ring_cy), rip_r, rip_r)

        painter.setOpacity(scrim_alpha_k)

        # 3. Precision micro-ticks around outer rim of countdown dial
        tick_c = QColor(148, 163, 184, 62 if is_dark else 76)
        for i in range(24):
            ang = math.radians(i * 15.0 - 90.0)
            maj = (i % 6) == 0
            r_in = ring_r + (6.0 if maj else 6.8)
            r_out = ring_r + (9.5 if maj else 8.6)
            painter.setPen(QPen(tick_c, 1.2 if maj else 0.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(
                QPointF(cx + math.cos(ang) * r_in, ring_cy + math.sin(ang) * r_in),
                QPointF(cx + math.cos(ang) * r_out, ring_cy + math.sin(ang) * r_out),
            )

        # 4. Inner glass disc + recessed track groove
        disc_grad = QLinearGradient(ring_rect.left(), ring_rect.top(), ring_rect.left(), ring_rect.bottom())
        disc_grad.setColorAt(0.0, QColor(t_tok["ring_disc_top"]))
        disc_grad.setColorAt(1.0, QColor(t_tok["ring_disc_bot"]))
        tr_c = QColor(accent)
        tr_c.setAlpha(42 if is_dark else 32)
        painter.setPen(QPen(tr_c, 5.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QBrush(disc_grad))
        painter.drawEllipse(ring_rect)

        # 5. Continuous sweeping luminous radial countdown arc + glowing tip orb!
        if not is_go and frac > 0.004:
            span = -int(round(frac * 360.0 * 16.0))
            # Soft bloom pass
            bl_c = QColor(accent)
            bl_c.setAlpha(58 if is_dark else 38)
            painter.setPen(QPen(bl_c, 11.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(ring_rect, 90 * 16, span)

            # Main gradient sweep arc
            arc_grad = QLinearGradient(ring_rect.left(), ring_rect.top(), ring_rect.right(), ring_rect.bottom())
            arc_grad.setColorAt(0.0, accent)
            arc_grad.setColorAt(1.0, accent_hi)
            painter.setPen(QPen(QBrush(arc_grad), 5.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring_rect, 90 * 16, span)

            # Glowing endpoint orb tracking the sweeping tip
            tip_ang = math.radians(-90.0 + frac * 360.0)
            tx = cx + math.cos(tip_ang) * ring_r
            ty = ring_cy + math.sin(tip_ang) * ring_r
            og = QColor(accent_hi)
            og.setAlpha(115 if is_dark else 88)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(og))
            painter.drawEllipse(QPointF(tx, ty), 6.8, 6.8)
            painter.setBrush(QBrush(accent_hi))
            painter.drawEllipse(QPointF(tx, ty), 4.0, 4.0)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(tx, ty), 1.9, 1.9)
        elif is_go:
            # Full radiant completion ring during GO burst
            painter.setPen(QPen(accent_hi, 4.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(ring_rect)

        # 6. Elastic spring pop-in digit (`3 -> 2 -> 1 -> GO`)
        pop_scale = 0.62 + 0.38 * _ease_out_back(pop_u, overshoot=2.2)
        painter.save()
        painter.translate(cx, ring_cy)
        painter.scale(pop_scale, pop_scale)
        font_sz = 17 if is_go else 22
        d_font = QFont("Segoe UI", font_sz, QFont.Weight.Bold)
        painter.setFont(d_font)
        if is_dark:
            glow_txt = QColor(accent_hi)
            glow_txt.setAlpha(95)
            painter.setPen(glow_txt)
            painter.drawText(QRectF(-34.0, -24.0, 68.0, 48.0), Qt.AlignmentFlag.AlignCenter, digit_str)
        painter.setPen(accent_hi if is_dark else accent)
        painter.drawText(QRectF(-34.0, -25.0, 68.0, 48.0), Qt.AlignmentFlag.AlignCenter, digit_str)
        painter.restore()

        # 7. Crisp exercise title + prep_cue instruction (fade cleanly with scrim)
        if not is_go:
            painter.setPen(QColor(t_tok["text_primary"]))
            painter.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold))
            painter.drawText(
                QRectF(rect.left() + 18.0, ring_rect.bottom() + 9.0, rect.width() - 36.0, 20.0),
                Qt.AlignmentFlag.AlignCenter,
                ex.name,
            )

            painter.setPen(QColor(t_tok["text_secondary"]))
            painter.setFont(QFont("Microsoft YaHei UI", 9, QFont.Weight.Medium))
            painter.drawText(
                QRectF(rect.left() + 22.0, ring_rect.bottom() + 30.0, rect.width() - 44.0, 36.0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                ex.prep_cue,
            )

        painter.restore()


class CompactGuideThumbWidget(QWidget):
    """Live 60 FPS miniature 2D FK human guide with beat rim glow for Compact Stealth Mini-Bar mode."""

    def __init__(
        self,
        scheduler: SeatScheduler,
        theme: str = "light",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.scheduler = scheduler
        self._theme = normalize_theme(theme)
        self._exercise: SeatedExercise = EXERCISES[0]
        self._renderer = ExerciseGuideRenderer()
        self._beat_wave_t: float = 1.0
        self._beat_strength: float = 0.0
        self._anim_t: float = 0.0
        self._last_t = time.monotonic()
        self.setFixedSize(68, 68)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.update()

    def set_exercise(self, ex: SeatedExercise) -> None:
        self._exercise = ex
        self._beat_wave_t = 1.0
        self._anim_t = 0.0
        self.update()

    def trigger_beat_pulse(self, strong: bool = False) -> None:
        self._beat_wave_t = 0.0
        self._beat_strength = 1.0 if strong else 0.78
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_t))
        self._last_t = now
        if self._beat_wave_t < 1.0:
            self._beat_wave_t = min(1.0, self._beat_wave_t + dt / 0.55)

        ex = self._exercise
        is_dark = self._theme == "dark"
        accent = QColor(EXERCISE_CATEGORY_COLORS.get(ex.category, "#10B981"))
        accent_hi = _accent_hi(accent, is_dark)

        prepping = self.scheduler.is_exercise_prepping()
        paused = self.scheduler.exercise_paused
        tempo = max(0.5, float(self.scheduler.exercise_tempo))
        live_unpaused = (
            self.scheduler.phase == "exercising" and not prepping and not paused
        )
        self._anim_t += dt * (tempo if live_unpaused else 1.0)

        if prepping:
            step_phase = ex.cycle_steps[0].anim_phase
            step_prog = 0.0
        else:
            cyc = compute_cycle_state(ex, self.scheduler.exercise_item_elapsed())
            step_phase = cyc.step.anim_phase
            step_prog = cyc.step_progress

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, float(self.width()) - 1.0, float(self.height()) - 1.0)
        self._renderer.render(
            p,
            rect,
            exercise=ex,
            step_phase=step_phase,
            step_progress=step_prog,
            t=self._anim_t,
            theme=self._theme,
            paused=paused or prepping,
            frozen=False,
            detail_level="compact",
            draw_backdrop=True,
        )
        _paint_stage_glass_rim(p, rect, 8.0, is_dark)
        if self._beat_wave_t < 1.0 and not prepping:
            _paint_glow_wave_border(
                p, rect, 8.0, accent, accent_hi, self._beat_wave_t, self._beat_strength, is_dark
            )


class ExerciseCoachWindow(QWidget):
    """Standalone frameless floating exercise coach window with 3 modes & 60 FPS guidance."""

    open_panel_requested = pyqtSignal(int)

    _SHADOW_MARGIN = 12

    def __init__(
        self,
        state: AppState,
        scheduler: SeatScheduler,
        pet_rect_provider: Callable[[], QRect] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.scheduler = scheduler
        self._pet_rect_provider = pet_rect_provider
        self._theme = normalize_theme(state.settings.ui_theme)
        self._accent: str = "#10B981"
        self._exercise: SeatedExercise = EXERCISES[0]

        saved_mode = state.settings.coach_window_mode
        self._user_mode: CoachMode = (
            saved_mode if saved_mode in ("standard", "wide", "compact") else "standard"
        )
        self._effective_mode: CoachMode = self._user_mode
        self._auto_wide_active: bool = False
        self._vision_wide_override: bool = False
        self._placed_once: bool = False
        self._drag_offset: QPoint | None = None

        self._frozen_step_idx: int | None = None
        self._paused_for_inspect: bool = False
        self._just_finished_prep_mono: float = 0.0
        self._showing_memo_toast: bool = False
        self._last_always_on_top: bool = bool(state.settings.always_on_top)
        self._last_pet_style: tuple[str, str] = (
            state.settings.pet_style,
            state.settings.custom_skin_path,
        )
        self._last_audio_flags: tuple[bool, bool] = (
            bool(state.settings.exercise_sound_enabled),
            bool(state.settings.exercise_voice_enabled),
        )
        self._last_exercise_paused: bool = False
        self._cue_raw_text: str = ""
        self._last_ui_sync: float = 0.0
        self._last_tick_mono: float = time.monotonic()
        self._last_step_idx: int = -1
        self._shell_beat_k: float = 0.0
        self._step_btns: list[_AnimatedStepPill] = []

        self.setObjectName("ExerciseCoachWindow")
        self.setWindowTitle("PetClock · 工位活力跟练")
        self._apply_window_flags(initial=True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._cheer_timer = QTimer(self)
        self._cheer_timer.setSingleShot(True)
        self._cheer_timer.timeout.connect(self._hide_cheer)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setSingleShot(True)
        self._pulse_timer.timeout.connect(self._clear_shell_pulse)

        self._anim_timer = QTimer(self)
        self._anim_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._anim_timer.setInterval(16)  # Precise 60 FPS pacing while visible!
        self._anim_timer.timeout.connect(self._on_anim_tick)

        self._build_ui()
        self._apply_theme_styles()
        self._connect_scheduler()

    # ------------------------------------------------------------------
    # Window Flags & Geometry
    # ------------------------------------------------------------------
    def _apply_window_flags(self, initial: bool = False) -> None:
        was_visible = self.isVisible()
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.state.settings.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if not initial and was_visible:
            self.show()

    def apply_settings(self) -> None:
        self._last_always_on_top = bool(self.state.settings.always_on_top)
        self._last_pet_style = (
            self.state.settings.pet_style,
            self.state.settings.custom_skin_path,
        )
        self._last_audio_flags = (
            bool(self.state.settings.exercise_sound_enabled),
            bool(self.state.settings.exercise_voice_enabled),
        )
        self._apply_window_flags(initial=False)
        self.stage.sync_style()
        self._sync_tempo_button()
        self._sync_audio_buttons()
        self.update()

    def apply_theme(self, theme: str) -> None:
        self._theme = normalize_theme(theme)
        self.stage.set_theme(self._theme)
        self.compact_thumb.set_theme(self._theme)
        self.step_bar.set_theme(self._theme)
        self.total_bar.set_theme(self._theme)
        self.compact_bar.set_theme(self._theme)
        for btn in self._step_btns:
            btn.set_theme_and_accent(self._theme, self._accent)
        self._apply_theme_styles()
        self.update()

    # ------------------------------------------------------------------
    # UI Construction (Full Mode + Compact Stealth Mini-Bar Stack)
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        m = self._SHADOW_MARGIN
        outer = QVBoxLayout(self)
        outer.setContentsMargins(m, m, m, m)
        outer.setSpacing(0)

        self.shell = QFrame(self)
        self.shell.setObjectName("CoachShell")
        shell_lay = QVBoxLayout(self.shell)
        shell_lay.setContentsMargins(0, 0, 0, 0)
        shell_lay.setSpacing(0)

        self.mode_stack = QStackedWidget(self.shell)
        self.mode_stack.addWidget(self._build_full_page())
        self.mode_stack.addWidget(self._build_compact_page())
        shell_lay.addWidget(self.mode_stack)
        outer.addWidget(self.shell)

    def _build_full_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(14, 11, 14, 12)
        lay.setSpacing(8)

        # 1. Top Draggable Header Bar
        hdr = QHBoxLayout()
        hdr.setSpacing(6)

        self.badge_frame = QFrame()
        self.badge_frame.setObjectName("CoachBadge")
        bfl = QHBoxLayout(self.badge_frame)
        bfl.setContentsMargins(7, 2, 8, 2)
        bfl.setSpacing(5)
        self.badge_dot = QLabel()
        self.badge_dot.setFixedSize(8, 8)
        self.badge_lbl = QLabel("下肢循环")
        self.badge_lbl.setObjectName("CoachBadgeText")
        bfl.addWidget(self.badge_dot)
        bfl.addWidget(self.badge_lbl)
        hdr.addWidget(self.badge_frame)

        self.title_lbl = QLabel("踝泵促循环")
        self.title_lbl.setObjectName("CoachTitle")
        self.title_lbl.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred
        )
        hdr.addWidget(self.title_lbl)

        self.routine_pill = QLabel("1/3")
        self.routine_pill.setObjectName("CoachMetaPill")
        self.routine_pill.hide()
        hdr.addWidget(self.routine_pill)

        self.rep_pill = QLabel("1/8组")
        self.rep_pill.setObjectName("CoachMetaPill")
        hdr.addWidget(self.rep_pill)

        hdr.addStretch(1)

        self.timer_lbl = QLabel("00:48")
        self.timer_lbl.setObjectName("CoachTimerBig")
        hdr.addWidget(self.timer_lbl)

        self.btn_mode_compact = QPushButton()
        self.btn_mode_compact.setObjectName("CoachWinBtn")
        self.btn_mode_compact.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_mode_compact.setFixedSize(26, 26)
        self.btn_mode_compact.setIconSize(QSize(13, 13))
        self.btn_mode_compact.setToolTip("迷你摸鱼条（隐蔽模式）")
        self.btn_mode_compact.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_compact.clicked.connect(lambda: self.set_mode("compact", persist=True))
        hdr.addWidget(self.btn_mode_compact)

        self.btn_mode_wide = QPushButton()
        self.btn_mode_wide.setObjectName("CoachWinBtn")
        self.btn_mode_wide.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_mode_wide.setFixedSize(26, 26)
        self.btn_mode_wide.setIconSize(QSize(13, 13))
        self.btn_mode_wide.setToolTip("切换标准 / 宽屏影院模式")
        self.btn_mode_wide.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_mode_wide.clicked.connect(self._toggle_standard_wide)
        hdr.addWidget(self.btn_mode_wide)

        self.btn_close = QPushButton()
        self.btn_close.setObjectName("CoachCloseBtn")
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setIconSize(QSize(13, 13))
        self.btn_close.setToolTip("停止本次跟练 (Esc)")
        self.btn_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_close.clicked.connect(self.scheduler.stop_exercise)
        hdr.addWidget(self.btn_close)
        lay.addLayout(hdr)

        # 2. Dual-Core 60 FPS Stage (Human FK Guide + Interactive 菊花梨 Seat + Prep Overlay)
        self.stage = DualExerciseStageWidget(self.state, self.scheduler, self._theme)
        self.stage.pet_patted.connect(self._on_stage_pet_patted)
        self.stage.prep_skip_clicked.connect(self.scheduler.skip_exercise_prep)
        self.stage.unfreeze_clicked.connect(lambda: self._exit_freeze_inspect(force_resume=True))
        lay.addWidget(self.stage, 1)

        # 3. Interactive Clickable Multi-Step Timeline with live inline fill progress sweep!
        self.steps_grid = QGridLayout()
        self.steps_grid.setContentsMargins(0, 0, 0, 0)
        self.steps_grid.setHorizontalSpacing(6)
        self.steps_grid.setVerticalSpacing(5)
        lay.addLayout(self.steps_grid)

        # Thin luminous step + total progress rails
        bars_row = QHBoxLayout()
        bars_row.setSpacing(7)
        self.step_bar = _LuminousProgressBar(self._theme, self._accent, height=7)
        self.total_bar = _LuminousProgressBar(self._theme, self._accent, height=7)
        bars_row.addWidget(self.step_bar, 2)
        bars_row.addWidget(self.total_bar, 3)
        lay.addLayout(bars_row)

        # 4. Sleek Single-Line Active Cue Strip + Inline Avoid Tip Button
        tip_box = QFrame()
        tip_box.setObjectName("CoachTipBox")
        tl = QHBoxLayout(tip_box)
        tl.setContentsMargins(10, 6, 10, 6)
        tl.setSpacing(8)

        self.cue_lbl = QLabel("")
        self.cue_lbl.setObjectName("CoachHowTo")
        self.cue_lbl.setWordWrap(False)
        self.cue_lbl.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )
        self.cue_lbl.setFixedHeight(22)
        tl.addWidget(self.cue_lbl, 1)

        self.btn_tip_info = QPushButton("注意")
        self.btn_tip_info.setObjectName("CoachTipInfoBtn")
        self.btn_tip_info.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_tip_info.setFixedHeight(22)
        self.btn_tip_info.setIconSize(QSize(12, 12))
        self.btn_tip_info.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_tip_info.clicked.connect(self._on_tip_info_clicked)
        tl.addWidget(self.btn_tip_info, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(tip_box)

        # 5. Controls Bar (Tempo, SFX, Voice | Pause/Resume, Next/Swap, Finish)
        ctrl = QHBoxLayout()
        ctrl.setSpacing(4)

        self.btn_tempo = QPushButton(" 1.0x")
        self.btn_tempo.setObjectName("CoachTempoBtn")
        self.btn_tempo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_tempo.setFixedHeight(32)
        self.btn_tempo.setIconSize(QSize(13, 13))
        self.btn_tempo.setToolTip("切换 0.7x 慢速 / 1.0x 正常节拍")
        self.btn_tempo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_tempo.clicked.connect(self.scheduler.toggle_exercise_tempo)
        ctrl.addWidget(self.btn_tempo)

        self.btn_sfx = QPushButton(" 音效")
        self.btn_sfx.setObjectName("CoachAudioBtn")
        self.btn_sfx.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sfx.setFixedHeight(32)
        self.btn_sfx.setIconSize(QSize(13, 13))
        self.btn_sfx.setToolTip("开关动作音效提示")
        self.btn_sfx.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_sfx.clicked.connect(self._toggle_exercise_sound)
        ctrl.addWidget(self.btn_sfx)

        self.btn_voice = QPushButton(" 语音")
        self.btn_voice.setObjectName("CoachAudioBtn")
        self.btn_voice.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_voice.setFixedHeight(32)
        self.btn_voice.setIconSize(QSize(13, 13))
        self.btn_voice.setToolTip("开关中文语音播报")
        self.btn_voice.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_voice.clicked.connect(self._toggle_exercise_voice)
        ctrl.addWidget(self.btn_voice)

        ctrl.addStretch(1)

        self.btn_pause = QPushButton(" 暂停")
        self.btn_pause.setObjectName("CoachTintedBtn")
        self.btn_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pause.setFixedHeight(32)
        self.btn_pause.setIconSize(QSize(13, 13))
        self.btn_pause.setToolTip("暂停 / 继续 (Space)")
        self.btn_pause.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_pause.clicked.connect(self._on_pause_btn_clicked)
        ctrl.addWidget(self.btn_pause)

        self.btn_next = QPushButton(" 换一个")
        self.btn_next.setObjectName("CoachGhostBtn")
        self.btn_next.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_next.setFixedHeight(32)
        self.btn_next.setIconSize(QSize(13, 13))
        self.btn_next.setToolTip("下一项 / 换一个动作 (N)")
        self.btn_next.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_next.clicked.connect(self.scheduler.next_or_swap_exercise)
        ctrl.addWidget(self.btn_next)

        self.btn_finish = QPushButton(" 完成")
        self.btn_finish.setObjectName("CoachPrimaryBtn")
        self.btn_finish.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_finish.setFixedHeight(32)
        self.btn_finish.setIconSize(QSize(13, 13))
        self.btn_finish.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_finish.clicked.connect(self.scheduler.finish_exercise_early)
        ctrl.addWidget(self.btn_finish)

        lay.addLayout(ctrl)
        return page

    def _build_compact_page(self) -> QWidget:
        """Compact Stealth Mini-Bar (~326x118) with glowing micro-progress & live beat indicator."""
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(9)

        self.compact_thumb = CompactGuideThumbWidget(self.scheduler, self._theme)
        lay.addWidget(self.compact_thumb, 0, Qt.AlignmentFlag.AlignVCenter)

        mid = QVBoxLayout()
        mid.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(5)
        self.compact_beat_dot = _BeatIndicatorDot(self._accent)
        top.addWidget(self.compact_beat_dot, 0, Qt.AlignmentFlag.AlignVCenter)

        self.compact_title = QLabel("踝泵促循环")
        self.compact_title.setObjectName("CompactTitle")
        top.addWidget(self.compact_title, 1)

        self.compact_timer = QLabel("00:48")
        self.compact_timer.setObjectName("CoachMetaPill")
        top.addWidget(self.compact_timer)
        mid.addLayout(top)

        self.compact_cue = QLabel("勾脚尖向上 · 3s")
        self.compact_cue.setObjectName("CompactCue")
        mid.addWidget(self.compact_cue)

        self.compact_bar = _LuminousProgressBar(self._theme, self._accent, height=7)
        mid.addWidget(self.compact_bar)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        self.btn_c_pause = QPushButton()
        self.btn_c_pause.setObjectName("CoachWinBtn")
        self.btn_c_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_pause.setFixedSize(26, 24)
        self.btn_c_pause.setIconSize(QSize(12, 12))
        self.btn_c_pause.setToolTip("暂停 / 继续 (Space)")
        self.btn_c_pause.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_pause.clicked.connect(self._on_pause_btn_clicked)

        self.btn_c_next = QPushButton()
        self.btn_c_next.setObjectName("CoachWinBtn")
        self.btn_c_next.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_next.setFixedSize(26, 24)
        self.btn_c_next.setIconSize(QSize(12, 12))
        self.btn_c_next.setToolTip("下一项 / 换一个 (N)")
        self.btn_c_next.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_next.clicked.connect(self.scheduler.next_or_swap_exercise)

        self.btn_c_sfx = QPushButton()
        self.btn_c_sfx.setObjectName("CoachWinBtn")
        self.btn_c_sfx.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_sfx.setFixedSize(24, 24)
        self.btn_c_sfx.setIconSize(QSize(12, 12))
        self.btn_c_sfx.setToolTip("开关动作音效")
        self.btn_c_sfx.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_sfx.clicked.connect(self._toggle_exercise_sound)

        self.btn_c_voice = QPushButton()
        self.btn_c_voice.setObjectName("CoachWinBtn")
        self.btn_c_voice.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_voice.setFixedSize(24, 24)
        self.btn_c_voice.setIconSize(QSize(12, 12))
        self.btn_c_voice.setToolTip("开关中文语音播报")
        self.btn_c_voice.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_voice.clicked.connect(self._toggle_exercise_voice)

        self.btn_c_expand = QPushButton(" 展开")
        self.btn_c_expand.setObjectName("CoachCompactExpandBtn")
        self.btn_c_expand.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_expand.setFixedHeight(24)
        self.btn_c_expand.setIconSize(QSize(11, 11))
        self.btn_c_expand.setToolTip("展开完整示范窗")
        self.btn_c_expand.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_expand.clicked.connect(lambda: self.set_mode("standard", persist=True))

        self.btn_c_close = QPushButton()
        self.btn_c_close.setObjectName("CoachCloseBtn")
        self.btn_c_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_c_close.setFixedSize(24, 24)
        self.btn_c_close.setIconSize(QSize(11, 11))
        self.btn_c_close.setToolTip("停止跟练 (Esc)")
        self.btn_c_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_c_close.clicked.connect(self.scheduler.stop_exercise)

        btn_row.addWidget(self.btn_c_pause)
        btn_row.addWidget(self.btn_c_next)
        btn_row.addWidget(self.btn_c_sfx)
        btn_row.addWidget(self.btn_c_voice)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_c_expand)
        btn_row.addWidget(self.btn_c_close)
        mid.addLayout(btn_row)

        lay.addLayout(mid, 1)
        return page

    # ------------------------------------------------------------------
    # Scheduler Signal Wiring
    # ------------------------------------------------------------------
    def _connect_scheduler(self) -> None:
        self.scheduler.exercise_started.connect(self._on_exercise_started)
        self.scheduler.exercise_step_changed.connect(self._on_exercise_switched)
        self.scheduler.exercise_phase_changed.connect(self._on_phase_changed)
        self.scheduler.exercise_prep_tick.connect(self._on_prep_tick)
        self.scheduler.exercise_prep_finished.connect(self._on_prep_finished)
        self.scheduler.exercise_tempo_changed.connect(lambda _t: self._sync_tempo_button())
        self.scheduler.exercise_finished.connect(self._on_exercise_ended)
        self.scheduler.exercise_cancelled.connect(self._on_exercise_cancelled)
        self.scheduler.state_changed.connect(self._on_scheduler_state_changed)

    def _on_exercise_started(self, ex: SeatedExercise) -> None:
        self._load_exercise(ex)
        self._ensure_placed()
        self.show()
        self.raise_()
        if not self._anim_timer.isActive():
            self._last_tick_mono = time.monotonic()
            self._anim_timer.start()

    def _on_exercise_switched(self, ex: SeatedExercise, idx: int, total: int) -> None:
        stop_voice()
        self._load_exercise(ex)
        if not self.isVisible():
            self._ensure_placed()
            self.show()
        self.raise_()
        if not self._anim_timer.isActive():
            self._last_tick_mono = time.monotonic()
            self._anim_timer.start()

    def _on_phase_changed(self, ex: SeatedExercise, step_idx: int, is_new_rep: bool) -> None:
        if not self.isVisible():
            return
        step_phase = (
            ex.cycle_steps[step_idx].anim_phase
            if 0 <= step_idx < len(ex.cycle_steps)
            else ""
        )
        if (
            0 <= step_idx < len(ex.cycle_steps)
            and not self.scheduler.exercise_paused
            and self._frozen_step_idx is None
        ):
            self._set_cue_text(ex.cycle_steps[step_idx].detail or ex.how_to)

        # Silky ease-out visual beat glow waves (works 100% silently!)
        self.stage.trigger_beat_pulse(strong=is_new_rep)
        if step_phase and not self.scheduler.exercise_paused and self._frozen_step_idx is None:
            self.stage.chibi_renderer.trigger_exercise_beat_kick(
                ex.anim_id, step_phase, strong=is_new_rep
            )
        self.compact_thumb.trigger_beat_pulse(strong=is_new_rep)
        self.compact_beat_dot.trigger_beat(strong=is_new_rep)
        self.step_bar.trigger_beat(1.0 if is_new_rep else 0.78)
        self.compact_bar.trigger_beat(1.0 if is_new_rep else 0.78)
        self._shell_beat_k = 1.0 if is_new_rep else 0.72
        self.update()

        self.shell.setProperty("pulse", True)
        self.shell.style().unpolish(self.shell)
        self.shell.style().polish(self.shell)
        self._pulse_timer.start(360)

        vol = self.state.settings.sound_volume
        cyc = compute_cycle_state(ex, self.scheduler.exercise_item_elapsed())

        # Semantic exercise SFX (skip within 250ms of prep GO/eyes_open so winsound never truncates it!)
        if (
            self.state.settings.exercise_sound_enabled
            and (time.monotonic() - self._just_finished_prep_mono) >= 0.25
        ):
            cue = (
                getattr(ex.cycle_steps[step_idx], "cue_sound", "center")
                if 0 <= step_idx < len(ex.cycle_steps)
                else "center"
            )
            play_exercise_cue(cue, is_new_rep=is_new_rep, volume=vol)

        # Chinese voice coaching (always announces step 0 even right after prep_finished!)
        if self.state.settings.exercise_voice_enabled:
            speak_step(
                ex,
                step_idx,
                is_new_rep=is_new_rep,
                rep_number=cyc.rep_number,
                volume=vol,
            )

    def _on_prep_tick(self, sec: int) -> None:
        vol = self.state.settings.sound_volume
        if self.state.settings.exercise_sound_enabled and sec > 0:
            play_prep_tick(final_go=False, volume=vol * 0.45)
        if self.state.settings.exercise_voice_enabled and sec > 0:
            speak_prep(sec, volume=vol)
        self.stage.sync_overlay_buttons()
        self.stage.update()

    def _on_prep_finished(self, ex: SeatedExercise) -> None:
        self._just_finished_prep_mono = time.monotonic()
        vol = self.state.settings.sound_volume
        if self.state.settings.exercise_sound_enabled:
            if (
                ex.cycle_steps
                and getattr(ex.cycle_steps[0], "cue_sound", "") == "eyes_open"
            ):
                play_exercise_cue("eyes_open", is_new_rep=True, volume=vol)
            else:
                play_prep_tick(final_go=True, volume=vol * 0.55)
        self.stage.sync_overlay_buttons()
        self.stage.update()
        self._sync_live_widgets(force=True)

    def _on_exercise_ended(self, *args) -> None:
        if (
            self.state.settings.exercise_voice_enabled
            and args
            and isinstance(args[0], SeatedExercise)
        ):
            speak_exercise_complete(args[0], volume=self.state.settings.sound_volume)
        self._cleanup_and_hide()

    def _on_exercise_cancelled(self) -> None:
        stop_voice()
        self._cleanup_and_hide()

    def _cleanup_and_hide(self) -> None:
        self._frozen_step_idx = None
        self._paused_for_inspect = False
        self._showing_memo_toast = False
        self._last_exercise_paused = False
        self._shell_beat_k = 0.0
        self._anim_timer.stop()
        self._cheer_timer.stop()
        self._pulse_timer.stop()
        self._clear_shell_pulse()
        self.stage.clear_cheer_toast()
        self.hide()

    def _on_scheduler_state_changed(self) -> None:
        # Keep pet_style, always_on_top & audio toggles synced across windows/menus!
        cur_top = bool(self.state.settings.always_on_top)
        cur_style = (
            self.state.settings.pet_style,
            self.state.settings.custom_skin_path,
        )
        cur_audio = (
            bool(self.state.settings.exercise_sound_enabled),
            bool(self.state.settings.exercise_voice_enabled),
        )
        if cur_top != self._last_always_on_top or cur_style != self._last_pet_style:
            self.apply_settings()
        elif cur_audio != self._last_audio_flags:
            self._last_audio_flags = cur_audio
            if not cur_audio[1]:
                stop_voice()
            self._sync_audio_buttons()

        cur_paused = bool(
            self.scheduler.phase == "exercising" and self.scheduler.exercise_paused
        )
        if cur_paused and not self._last_exercise_paused:
            stop_voice()
        self._last_exercise_paused = cur_paused

        if self.scheduler.phase == "exercising":
            # If resumed externally (tray/pet/panel) while frozen on a step, exit freeze!
            if self._frozen_step_idx is not None and not self.scheduler.exercise_paused:
                self._frozen_step_idx = None
                self._paused_for_inspect = False
                self.stage.set_frozen_step(None)
                self._sync_step_button_states()

            if self.scheduler.exercise_paused_by_memo:
                if not self._showing_memo_toast:
                    self._showing_memo_toast = True
                    self.show_cheer("备忘提醒 · 已暂停", duration_ms=5200)
            elif self._showing_memo_toast:
                self._showing_memo_toast = False
                self._cheer_timer.stop()
                self._hide_cheer()

            if self.isVisible():
                self._sync_live_widgets(force=True)

    # ------------------------------------------------------------------
    # Exercise Loading, Mode Switching & Placement
    # ------------------------------------------------------------------
    def _load_exercise(self, ex: SeatedExercise) -> None:
        self._exercise = ex
        self._frozen_step_idx = None
        self._paused_for_inspect = False
        self._vision_wide_override = False
        self._showing_memo_toast = False
        self._last_step_idx = -1
        self._shell_beat_k = 0.0
        self._accent = EXERCISE_CATEGORY_COLORS.get(ex.category, "#10B981")
        self._pulse_timer.stop()
        self._cheer_timer.stop()
        self.shell.setProperty("pulse", False)
        self.stage.clear_cheer_toast()

        self.stage.set_exercise(ex)
        self.compact_thumb.set_exercise(ex)
        self.step_bar.set_accent(self._accent)
        self.total_bar.set_accent(self._accent)
        self.compact_bar.set_accent(self._accent)
        self.compact_beat_dot.set_accent(self._accent)

        # Auto-widen for wide eye-track vision field (unless user is in stealth compact bar!)
        if ex.view_mode == "vision_field" and self._user_mode != "compact":
            self._auto_wide_active = True
            self._apply_mode_geometry("wide", is_vision_wide=True)
        else:
            self._auto_wide_active = False
            self._apply_mode_geometry(self._user_mode, is_vision_wide=False)

        self._update_header_badges()
        self.title_lbl.setText(ex.name)
        self.title_lbl.setToolTip(
            f"{ex.name} · {STEALTH_LABELS.get(ex.stealth_level, '')} · {ex.target_area}"
        )
        self.compact_title.setText(ex.name)
        self._set_cue_text(ex.how_to)
        self.btn_tip_info.setToolTip(f"避坑：{ex.avoid_tip}" if ex.avoid_tip else "")
        self.btn_tip_info.setVisible(bool(ex.avoid_tip))

        self._apply_theme_styles()

    def _update_header_badges(self) -> None:
        """Keep header compact in Standard mode so long routine & exercise titles never clip."""
        ex = self._exercise
        total_items = len(self.scheduler.exercise_queue)
        item_idx = self.scheduler.exercise_index
        routine_name = self.scheduler.exercise_routine_name
        if total_items > 1:
            if self._effective_mode == "wide":
                self.badge_lbl.setText(routine_name or ex.category)
                self.badge_frame.setToolTip(routine_name or ex.category)
                self.routine_pill.setText(f"{item_idx + 1}/{total_items}")
                self.routine_pill.show()
            else:
                self.badge_lbl.setText(f"套餐 {item_idx + 1}/{total_items}")
                self.badge_frame.setToolTip(
                    f"{routine_name}（第 {item_idx + 1}/{total_items} 项）"
                    if routine_name
                    else f"套餐第 {item_idx + 1}/{total_items} 项"
                )
                self.routine_pill.hide()
        else:
            self.badge_lbl.setText(ex.category)
            self.badge_frame.setToolTip(ex.category)
            self.routine_pill.hide()

    def _rebuild_step_timeline(self, ex: SeatedExercise) -> None:
        while self.steps_grid.count():
            it = self.steps_grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._step_btns = []

        n = len(ex.cycle_steps)
        cols = 2 if (n >= 4 and self._effective_mode != "wide") else max(1, n)
        for c in range(4):
            self.steps_grid.setColumnStretch(c, 1 if c < cols else 0)

        for idx, step in enumerate(ex.cycle_steps):
            sec_txt = (
                f"{int(step.duration_sec)}s"
                if float(step.duration_sec).is_integer()
                else f"{step.duration_sec:.1f}s"
            )
            btn = _AnimatedStepPill(idx, step.label, sec_txt, self._theme, self._accent)
            btn.setToolTip("点击定格查看这一步的标准姿势")
            btn.clicked.connect(lambda _c=False, i=idx: self._on_step_pill_clicked(i))
            self.steps_grid.addWidget(btn, idx // cols, idx % cols)
            self._step_btns.append(btn)

    def _on_step_pill_clicked(self, idx: int) -> None:
        if self.scheduler.is_exercise_prepping():
            self.scheduler.skip_exercise_prep()
        if self._frozen_step_idx == idx:
            self._exit_freeze_inspect(force_resume=False)
            return
        self._frozen_step_idx = idx
        stop_voice()
        if self.scheduler.phase == "exercising" and not self.scheduler.exercise_paused:
            self.scheduler.toggle_exercise_pause()
            self._paused_for_inspect = True
        self.stage.set_frozen_step(idx)
        self._set_cue_text(self._exercise.how_to)
        self._sync_step_button_states()
        self.stage.update()

    def _exit_freeze_inspect(self, force_resume: bool = False) -> None:
        if self._frozen_step_idx is None:
            return
        self._frozen_step_idx = None
        self.stage.set_frozen_step(None)
        should_resume = force_resume or self._paused_for_inspect
        self._paused_for_inspect = False
        if (
            should_resume
            and self.scheduler.phase == "exercising"
            and self.scheduler.exercise_paused
        ):
            self.scheduler.toggle_exercise_pause()
        self._sync_step_button_states()
        self._sync_live_widgets(force=True)
        self.stage.update()

    def set_mode(
        self,
        mode: CoachMode,
        persist: bool = True,
        explicit_toggle: bool = False,
    ) -> None:
        self._user_mode = mode
        if persist:
            self.state.settings.coach_window_mode = mode
            self.state.save()
        if explicit_toggle:
            self._vision_wide_override = (
                self._exercise.view_mode == "vision_field" and mode == "standard"
            )
        elif mode == "compact":
            self._vision_wide_override = False

        use_vision_wide = (
            self._exercise.view_mode == "vision_field"
            and mode != "compact"
            and not self._vision_wide_override
        )
        self._auto_wide_active = use_vision_wide and mode != "wide"
        eff_mode: CoachMode = "wide" if use_vision_wide else mode
        self._apply_mode_geometry(eff_mode, is_vision_wide=use_vision_wide)
        self._update_header_badges()
        self._apply_theme_styles()

    def _toggle_standard_wide(self) -> None:
        if self._effective_mode == "wide":
            self.set_mode("standard", persist=True, explicit_toggle=True)
        else:
            self.set_mode("wide", persist=True, explicit_toggle=True)

    def summon_or_expand(self) -> None:
        """Surface the floating coach window (expanding out of compact bar if invoked explicitly)."""
        cur = self.scheduler.current_exercise()
        if cur is None:
            return
        if cur.id != self._exercise.id:
            self._load_exercise(cur)
        if self._effective_mode == "compact":
            self.set_mode("standard", persist=True)
        self._ensure_placed()
        self.show()
        self.raise_()
        self.activateWindow()
        if not self._anim_timer.isActive():
            self._last_tick_mono = time.monotonic()
            self._anim_timer.start()

    def _apply_mode_geometry(self, mode: CoachMode, is_vision_wide: bool = False) -> None:
        self._effective_mode = mode
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        m2 = self._SHADOW_MARGIN * 2

        if mode == "compact":
            self.mode_stack.setCurrentIndex(1)
            target_w = min(330, avail.width() - 24)
            target_h = 118
        elif mode == "wide":
            self.mode_stack.setCurrentIndex(0)
            base_w = 668 if is_vision_wide else 586
            target_w = min(base_w, avail.width() - 28)
            target_h = min(456, avail.height() - 40)
        else:  # standard
            self.mode_stack.setCurrentIndex(0)
            target_w = min(468, avail.width() - 28)
            extra_row = 31 if len(self._exercise.cycle_steps) >= 4 else 0
            target_h = min(424 + extra_row, avail.height() - 40)

        # Keep anchor stable around center when resizing between modes
        old_center = self.geometry().center()
        self.setFixedSize(target_w + m2, target_h + m2)
        if mode != "compact":
            self._rebuild_step_timeline(self._exercise)
            self._sync_step_button_states()
            QTimer.singleShot(0, self._refresh_cue_elide)
        if self._placed_once:
            nx = old_center.x() - self.width() // 2
            ny = old_center.y() - self.height() // 2
            self.move(nx, ny)
            self._clamp_to_screen()

    def _ensure_placed(self) -> None:
        if self._placed_once:
            self._clamp_to_screen()
            return
        self._placed_once = True
        s = self.state.settings
        # (-1, -1) is the unset sentinel; preserve negative coordinates for left/top multi-monitors!
        if not (s.coach_window_x == -1 and s.coach_window_y == -1):
            self.move(s.coach_window_x, s.coach_window_y)
            self._clamp_to_screen()
            return

        # Smart non-overlapping initial screen placement!
        pet_rect = self._pet_rect_provider() if self._pet_rect_provider else QRect()
        screen = (
            QApplication.screenAt(pet_rect.center())
            if not pet_rect.isNull()
            else None
        ) or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        # Prefer upper-center-right so it feels natural & avoids desktop pet bottom-right corner
        candidates = [
            QPoint(
                avail.center().x() - self.width() // 2,
                avail.top() + max(36, int(avail.height() * 0.14)),
            ),
            QPoint(
                avail.right() - self.width() - 32,
                avail.top() + 48,
            ),
            QPoint(
                avail.left() + 36,
                avail.top() + 48,
            ),
        ]
        chosen = candidates[0]
        if not pet_rect.isNull():
            expanded_pet = pet_rect.adjusted(-16, -16, 16, 16)
            for cand in candidates:
                cand_rect = QRect(cand, self.size())
                if not cand_rect.intersects(expanded_pet):
                    chosen = cand
                    break

        self.move(chosen)
        self._clamp_to_screen()

    def _clamp_to_screen(self) -> None:
        center = self.geometry().center()
        screen = QApplication.screenAt(center)
        if screen is None:
            screens = QApplication.screens()
            if screens:
                screen = min(
                    screens,
                    key=lambda sc: (
                        (sc.availableGeometry().center().x() - center.x()) ** 2
                        + (sc.availableGeometry().center().y() - center.y()) ** 2
                    ),
                )
            else:
                screen = QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = max(avail.left() + 4, min(self.x(), avail.right() - self.width() - 4))
        y = max(avail.top() + 4, min(self.y(), avail.bottom() - self.height() - 4))
        if x != self.x() or y != self.y():
            self.move(x, y)

    # ------------------------------------------------------------------
    # Live Animation & Widget Sync
    # ------------------------------------------------------------------
    def _on_anim_tick(self) -> None:
        if not self.isVisible() or self.scheduler.phase != "exercising":
            return
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_tick_mono))
        self._last_tick_mono = now

        # Smooth shell outer glow aura decay
        if self._shell_beat_k > 0.0:
            self._shell_beat_k = max(0.0, self._shell_beat_k - dt * 1.85)
            self.update()

        if self._effective_mode == "compact":
            self.compact_thumb.update()
            self.compact_bar.tick_smooth(dt)
            self.compact_beat_dot.tick(dt)
        else:
            self.stage.update()
            self.step_bar.tick_smooth(dt)
            self.total_bar.tick_smooth(dt)

            # 60 FPS inline fill progress sweep on the active step pill!
            cur = self.scheduler.current_exercise()
            if cur is not None and not self.scheduler.is_exercise_prepping() and self._frozen_step_idx is None:
                cyc = compute_cycle_state(cur, self.scheduler.exercise_item_elapsed())
                if 0 <= cyc.step_index < len(self._step_btns):
                    self._step_btns[cyc.step_index].set_live_progress(cyc.step_progress)
            for btn in self._step_btns:
                btn.tick_smooth(dt)

        if now - self._last_ui_sync >= 0.08:
            self._last_ui_sync = now
            self._sync_live_widgets(force=False)

    def _sync_live_widgets(self, force: bool = False) -> None:
        cur = self.scheduler.current_exercise()
        if cur is None:
            return
        prepping = self.scheduler.is_exercise_prepping()
        paused = self.scheduler.exercise_paused
        rem_str = self.scheduler.formatted_remaining()
        has_next = (self.scheduler.exercise_index + 1) < len(self.scheduler.exercise_queue)

        self.timer_lbl.setText(rem_str)
        self.compact_timer.setText(rem_str)
        self.compact_beat_dot.set_paused(paused or prepping)
        self.stage.sync_overlay_buttons()

        if prepping:
            prep_s = max(1, int(math.ceil(self.scheduler.exercise_prep_remaining())))
            self.rep_pill.setText(f"准备 {prep_s}s")
            self.compact_cue.setText(f"准备姿势 · {prep_s}s")
            self._set_cue_text(cur.how_to)
            self.step_bar.set_progress(0.0)
            self.total_bar.set_progress(0.0)
            self.compact_bar.set_progress(0.0)
            if self._last_step_idx != -1 or force:
                self._last_step_idx = -1
                self._sync_step_button_states()
        else:
            cyc = compute_cycle_state(cur, self.scheduler.exercise_item_elapsed())
            tempo = max(0.5, self.scheduler.exercise_tempo)
            step_rem = max(1, int(math.ceil(cyc.step_remaining_sec / tempo)))
            self.rep_pill.setText(f"{cyc.rep_number}/{cyc.total_reps}组")
            self._set_cue_text(
                cur.how_to
                if (paused or self._frozen_step_idx is not None)
                else (cyc.step.detail or cur.how_to)
            )
            self.compact_cue.setText(
                (
                    f"备忘暂停 · {cyc.step.label}"
                    if self.scheduler.exercise_paused_by_memo
                    else f"已暂停 · {cyc.step.label}"
                )
                if paused
                else f"{cyc.step.label} · {step_rem}s"
            )
            self.step_bar.set_progress(cyc.step_progress)
            self.total_bar.set_progress(self.scheduler.progress)
            self.compact_bar.set_progress(self.scheduler.progress)
            step_switched = cyc.step_index != self._last_step_idx
            if step_switched or force:
                self._last_step_idx = cyc.step_index
                self._sync_step_button_states(
                    step_progress=cyc.step_progress,
                    just_activated=step_switched,
                )
            elif 0 <= cyc.step_index < len(self._step_btns) and self._frozen_step_idx is None:
                self._step_btns[cyc.step_index].set_live_progress(cyc.step_progress)

        # Sync button states & icons
        t = get_tokens(self._theme)
        pause_txt = " 继续" if paused else " 暂停"
        if self.btn_pause.text() != pause_txt or force:
            self.btn_pause.setText(pause_txt)
            self.btn_pause.setIcon(
                make_icon("play" if paused else "pause", self._accent, 13, 2.0)
            )
            self.btn_c_pause.setIcon(
                make_icon("play" if paused else "pause", t["icon_default"], 12, 2.0)
            )

        next_txt = " 下一项" if has_next else " 换一个"
        if self.btn_next.text() != next_txt or force:
            self.btn_next.setText(next_txt)
            ic_n = "skip_next" if has_next else "shuffle"
            self.btn_next.setIcon(make_icon(ic_n, t["icon_default"], 13, 1.9))
            self.btn_c_next.setIcon(make_icon(ic_n, t["icon_default"], 12, 1.9))

    def _sync_step_button_states(
        self,
        step_progress: float | None = None,
        just_activated: bool = False,
    ) -> None:
        if step_progress is None and not self.scheduler.is_exercise_prepping():
            cur = self.scheduler.current_exercise()
            if cur is not None:
                step_progress = compute_cycle_state(
                    cur, self.scheduler.exercise_item_elapsed()
                ).step_progress
        eff_prog = float(step_progress or 0.0)
        for idx, btn in enumerate(self._step_btns):
            is_frozen = self._frozen_step_idx == idx
            is_active = (self._frozen_step_idx is None) and (idx == self._last_step_idx)
            is_done = (
                self._frozen_step_idx is None
                and self._last_step_idx >= 0
                and idx < self._last_step_idx
            )
            btn.set_step_state(
                active=is_active,
                frozen=is_frozen,
                completed=is_done,
                progress=eff_prog if is_active else 0.0,
                just_activated=just_activated and is_active,
            )

    def _sync_tempo_button(self) -> None:
        is_slow = self.scheduler.exercise_tempo < 0.85
        t = get_tokens(self._theme)
        self.btn_tempo.setText(" 0.7x" if is_slow else " 1.0x")
        self.btn_tempo.setProperty("slow", is_slow)
        self.btn_tempo.setIcon(
            make_icon("gauge", self._accent if is_slow else t["icon_default"], 13, 2.0)
        )
        self.btn_tempo.style().unpolish(self.btn_tempo)
        self.btn_tempo.style().polish(self.btn_tempo)

    def _sync_audio_buttons(self) -> None:
        t = get_tokens(self._theme)
        sfx_on = bool(self.state.settings.exercise_sound_enabled)
        voice_on = bool(self.state.settings.exercise_voice_enabled)

        self.btn_sfx.setProperty("active", sfx_on)
        self.btn_sfx.setIcon(
            make_icon(
                "volume" if sfx_on else "mute",
                self._accent if sfx_on else t["icon_muted"],
                13,
                2.0,
            )
        )
        self.btn_sfx.style().unpolish(self.btn_sfx)
        self.btn_sfx.style().polish(self.btn_sfx)

        self.btn_voice.setProperty("active", voice_on)
        self.btn_voice.setIcon(
            make_icon(
                "mic" if voice_on else "mic_off",
                self._accent if voice_on else t["icon_muted"],
                13,
                2.0,
            )
        )
        self.btn_voice.style().unpolish(self.btn_voice)
        self.btn_voice.style().polish(self.btn_voice)

        self.btn_c_sfx.setProperty("active", sfx_on)
        self.btn_c_sfx.setIcon(
            make_icon(
                "volume" if sfx_on else "mute",
                self._accent if sfx_on else t["icon_muted"],
                12,
                2.0,
            )
        )
        self.btn_c_sfx.style().unpolish(self.btn_c_sfx)
        self.btn_c_sfx.style().polish(self.btn_c_sfx)

        self.btn_c_voice.setProperty("active", voice_on)
        self.btn_c_voice.setIcon(
            make_icon(
                "mic" if voice_on else "mic_off",
                self._accent if voice_on else t["icon_muted"],
                12,
                2.0,
            )
        )
        self.btn_c_voice.style().unpolish(self.btn_c_voice)
        self.btn_c_voice.style().polish(self.btn_c_voice)

    def _toggle_exercise_sound(self) -> None:
        self.state.settings.exercise_sound_enabled = not bool(
            self.state.settings.exercise_sound_enabled
        )
        self._last_audio_flags = (
            bool(self.state.settings.exercise_sound_enabled),
            bool(self.state.settings.exercise_voice_enabled),
        )
        self.state.save()
        self._sync_audio_buttons()
        self.scheduler.state_changed.emit()

    def _toggle_exercise_voice(self) -> None:
        new_val = not bool(self.state.settings.exercise_voice_enabled)
        self.state.settings.exercise_voice_enabled = new_val
        self._last_audio_flags = (
            bool(self.state.settings.exercise_sound_enabled),
            new_val,
        )
        if not new_val:
            stop_voice()
        self.state.save()
        self._sync_audio_buttons()
        self.scheduler.state_changed.emit()

    def _on_tip_info_clicked(self) -> None:
        if self._exercise.avoid_tip:
            self.show_cheer(f"注意：{self._exercise.avoid_tip}", duration_ms=2600)

    def _set_cue_text(self, text: str) -> None:
        raw = (text or "").strip()
        if raw == self._cue_raw_text and self.cue_lbl.text():
            return
        self._cue_raw_text = raw
        self._refresh_cue_elide()

    def _refresh_cue_elide(self) -> None:
        raw = self._cue_raw_text
        if not raw:
            self.cue_lbl.setText("")
            self.cue_lbl.setToolTip("")
            return
        avail_w = self.cue_lbl.width()
        if avail_w <= 20:
            avail_w = max(180, self.width() - self._SHADOW_MARGIN * 2 - 110)
        fm = QFontMetrics(self.cue_lbl.font())
        elided = fm.elidedText(raw, Qt.TextElideMode.ElideRight, avail_w)
        self.cue_lbl.setText(elided)
        self.cue_lbl.setToolTip(raw if elided != raw else "")

    def _apply_theme_styles(self) -> None:
        t = get_tokens(self._theme)
        self.badge_dot.setStyleSheet(
            f"background-color: {self._accent}; border-radius: 4px;"
        )
        self.step_bar.set_accent(self._accent)
        self.total_bar.set_accent(self._accent)
        self.compact_bar.set_accent(self._accent)
        self.compact_beat_dot.set_accent(self._accent)
        for btn in self._step_btns:
            btn.set_theme_and_accent(self._theme, self._accent)

        self.setStyleSheet(build_coach_qss(self._theme, self._accent))
        self.ensurePolished()
        for w in [self, self.shell, *self.shell.findChildren(QWidget)]:
            st = w.style()
            if st is not None:
                st.unpolish(w)
                st.polish(w)
            w.update()

        self.btn_mode_compact.setIcon(make_icon("compress", t["icon_muted"], 13, 2.0))
        is_wide = self._effective_mode == "wide"
        self.btn_mode_wide.setProperty("active", is_wide)
        self.btn_mode_wide.setIcon(
            make_icon("expand", self._accent if is_wide else t["icon_muted"], 13, 2.0)
        )
        self.btn_mode_wide.style().unpolish(self.btn_mode_wide)
        self.btn_mode_wide.style().polish(self.btn_mode_wide)

        self.btn_close.setIcon(make_icon("close", t["icon_muted"], 13, 2.0))
        self.btn_c_close.setIcon(make_icon("close", t["icon_muted"], 11, 2.0))
        self.btn_c_expand.setIcon(make_icon("expand", t["icon_default"], 11, 2.0))
        self.btn_finish.setIcon(make_icon("check", t["primary_btn_text"], 13, 2.2))
        self.btn_tip_info.setIcon(
            make_icon(
                "info",
                "#FBBF24" if self._theme == "dark" else "#B45309",
                12,
                1.9,
            )
        )

        self._sync_tempo_button()
        self._sync_audio_buttons()
        self._sync_live_widgets(force=True)
        self._sync_step_button_states()
        QTimer.singleShot(0, self._refresh_cue_elide)

    # ------------------------------------------------------------------
    # Cheer Banner & Interactive Actions
    # ------------------------------------------------------------------
    def _on_stage_pet_patted(self) -> None:
        if self.state.settings.sound_enabled:
            play_pat_chime(
                self.state.settings.sound_volume * 0.55,
                style=self.state.settings.reminder_sound_style,
                pet_style=self.state.settings.pet_style,
                mood="pat",
            )
        msg = random.choice(COACH_PAT_CHEERS).format(
            rem=self.scheduler.formatted_remaining()
        )
        self.show_cheer(msg, duration_ms=3000)

    def show_cheer(self, text: str, duration_ms: int = 3000) -> None:
        if not text:
            return
        self.stage.show_cheer_toast(text, duration_ms=duration_ms)
        self._cheer_timer.start(duration_ms)

    def _hide_cheer(self) -> None:
        self.stage.clear_cheer_toast()

    def _clear_shell_pulse(self) -> None:
        self.shell.setProperty("pulse", False)
        self.shell.style().unpolish(self.shell)
        self.shell.style().polish(self.shell)

    def _on_pause_btn_clicked(self) -> None:
        if self._frozen_step_idx is not None:
            self._exit_freeze_inspect(force_resume=True)
            return
        if not self.scheduler.exercise_paused:
            stop_voice()
        self.scheduler.toggle_exercise_pause()

    # ------------------------------------------------------------------
    # Painting, Dragging & Keyboard Shortcuts
    # ------------------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        _paint_soft_shadow(
            p,
            QRectF(self.shell.geometry()),
            16.0,
            self._theme,
            beat_k=self._shell_beat_k,
            accent=QColor(self._accent),
        )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Space:
            if self.scheduler.is_exercise_prepping():
                self.scheduler.skip_exercise_prep()
            elif self._frozen_step_idx is not None:
                self._exit_freeze_inspect(force_resume=True)
            else:
                if not self.scheduler.exercise_paused:
                    stop_voice()
                self.scheduler.toggle_exercise_pause()
            event.accept()
            return
        if key == Qt.Key.Key_N:
            self.scheduler.next_or_swap_exercise()
            event.accept()
            return
        if key == Qt.Key.Key_Escape:
            if self._frozen_step_idx is not None:
                self._exit_freeze_inspect(force_resume=False)
            else:
                self.scheduler.stop_exercise()
            event.accept()
            return
        super().keyPressEvent(event)

    def _is_drag_area(self, pos: QPoint) -> bool:
        child = self.childAt(pos)
        while child is not None and child is not self:
            if isinstance(child, QPushButton):
                return False
            if child is self.stage and self.stage._pet_seat_rect.contains(
                QPointF(self.stage.mapFrom(self, pos))
            ):
                return False
            child = child.parentWidget()
        return self.shell.geometry().contains(pos)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pt = event.position().toPoint()
            if self._is_drag_area(pt):
                self._drag_offset = (
                    event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                )
                self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self.unsetCursor()
            self._clamp_to_screen()
            self.state.settings.coach_window_x = self.x()
            self.state.settings.coach_window_y = self.y()
            self.state.save()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._refresh_cue_elide()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._refresh_cue_elide)

    def hideEvent(self, event) -> None:
        self._anim_timer.stop()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        stop_voice()
        self._anim_timer.stop()
        super().closeEvent(event)
