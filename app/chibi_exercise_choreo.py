"""Shared 2.5D exercise choreography contract, math curves, and dispatcher for 菊花梨.

This module defines the frozen data contract (`LimbPose`, `ChibiExerciseTarget`,
`FaceMode`), biomechanical easing curves matching the 3D demonstrator, the exact
1:1 screen-normalized `ex_eye_track` orb/gaze trajectory, and the lazy registry
dispatcher `compute_chibi_exercise_pose(...)`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Literal

FaceMode = Literal[
    "happy",
    "open",
    "bliss",
    "effort",
    "shocked",
    "dizzy",
    "cry",
    "sleepy",
    "yawn",
    "flustered",
    "calm_closed",
]


@dataclass
class LimbPose:
    """Per-limb 2.5D articulation target in 993x993 rig coordinate space."""

    deg: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    sx: float = 1.0
    sy: float = 1.0


@dataclass
class ChibiExerciseTarget:
    """Full 2.5D exercise pose target consumed by `ChibiRenderer`."""

    bob_y: float = 0.0
    body_dx: float = 0.0
    tilt: float = 0.0
    shear_x: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    arm_l: LimbPose = field(default_factory=LimbPose)
    arm_r: LimbPose = field(default_factory=LimbPose)
    foot_l: LimbPose = field(default_factory=LimbPose)
    foot_r: LimbPose = field(default_factory=LimbPose)
    crown_deg: float = 0.0
    crown_dx: float = 0.0
    crown_dy: float = 0.0
    crown_sc: float = 1.0
    stamen_deg: float = 0.0
    stamen_sc: float = 1.0
    face_dx: float = 0.0
    face_dy: float = 0.0
    mouth_y: float = 0.0
    face_mode: FaceMode = "happy"
    gaze: tuple[float, float] = (0.0, 0.0)
    blush: float = 0.25
    breath_puff: float = 0.0
    breath_phase: str = ""
    emit_spec: tuple[str, float, float, int, float] | None = None


ChibiChoreoFn = Callable[[str, float, float, float, float], ChibiExerciseTarget]


# ---------------------------------------------------------------------------
# Shared Biomechanical & Organic Motion Curve Helpers
# ---------------------------------------------------------------------------
def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Clamp `x` to `[lo, hi]`."""
    return lo if x < lo else (hi if x > hi else x)


def smooth(p: float) -> float:
    """Cubic Hermite smoothstep on `[0, 1]`."""
    p = clamp(p)
    return p * p * (3.0 - 2.0 * p)


def smoother(p: float) -> float:
    """C2-continuous quintic smootherstep on `[0, 1]`."""
    p = clamp(p)
    return p * p * p * (p * (p * 6.0 - 15.0) + 10.0)


def lerp(a: float, b: float, k: float) -> float:
    """Linear interpolation between `a` and `b` at factor `k`."""
    return a + (b - a) * k


def vol_scale(sy: float, puff: float = 0.0) -> tuple[float, float]:
    """Gentle volume-conserving squash-and-stretch that preserves 菊花梨's cute pear silhouette.

    Clamps `sy` to `[0.91, 1.10]` and `sx` to `[0.91, 1.11]` with aspect ratio `<= 1.16`.
    """
    sy_c = clamp(sy, 0.91, 1.10)
    sx = 1.0 + (1.0 - sy_c) * 0.78 + puff
    sx_c = clamp(sx, 0.91, 1.11)
    # Enforce coupled aspect-ratio guard so pear never stretches into a stick or flattens into a pancake
    max_ar = 1.16
    if sx_c / sy_c > max_ar:
        mid = math.sqrt(sx_c * sy_c)
        sx_c = mid * math.sqrt(max_ar)
        sy_c = mid / math.sqrt(max_ar)
    elif sy_c / sx_c > max_ar:
        mid = math.sqrt(sx_c * sy_c)
        sy_c = mid * math.sqrt(max_ar)
        sx_c = mid / math.sqrt(max_ar)
    return (clamp(sx_c, 0.90, 1.12), clamp(sy_c, 0.90, 1.12))


def clamp_limb_pose(
    pose: LimbPose,
    deg_lim: tuple[float, float],
    dx_lim: tuple[float, float],
    dy_lim: tuple[float, float],
    sc_lim: tuple[float, float] = (0.92, 1.12),
    max_scale_diff: float = 0.08,
) -> LimbPose:
    """Clamp per-limb articulation to verified seamless-attachment rig bounds."""
    sx = clamp(pose.sx, sc_lim[0], sc_lim[1])
    sy = clamp(pose.sy, sc_lim[0], sc_lim[1])
    if abs(sx - sy) > max_scale_diff:
        mid = 0.5 * (sx + sy)
        half = 0.5 * max_scale_diff
        if sx > sy:
            sx, sy = mid + half, mid - half
        else:
            sx, sy = mid - half, mid + half
    return LimbPose(
        deg=clamp(pose.deg, deg_lim[0], deg_lim[1]),
        dx=clamp(pose.dx, dx_lim[0], dx_lim[1]),
        dy=clamp(pose.dy, dy_lim[0], dy_lim[1]),
        sx=clamp(sx, sc_lim[0], sc_lim[1]),
        sy=clamp(sy, sc_lim[0], sc_lim[1]),
    )


def clamp_exercise_target(target: ChibiExerciseTarget) -> ChibiExerciseTarget:
    """Enforce verified deformation-free PNG rig attachment bounds across all 2.5D channels."""
    target.bob_y = clamp(target.bob_y, -22.0, 14.0)
    target.body_dx = clamp(target.body_dx, -16.0, 16.0)
    target.tilt = clamp(target.tilt, -17.0, 17.0)
    target.shear_x = clamp(target.shear_x, -0.075, 0.075)

    sx = clamp(target.sx, 0.90, 1.12)
    sy = clamp(target.sy, 0.90, 1.12)
    max_ar = 1.16
    if sx / sy > max_ar:
        mid = math.sqrt(sx * sy)
        sx = mid * math.sqrt(max_ar)
        sy = mid / math.sqrt(max_ar)
    elif sy / sx > max_ar:
        mid = math.sqrt(sx * sy)
        sy = mid * math.sqrt(max_ar)
        sx = mid / math.sqrt(max_ar)
    target.sx = clamp(sx, 0.90, 1.12)
    target.sy = clamp(sy, 0.90, 1.12)

    target.arm_l = clamp_limb_pose(target.arm_l, (-40.0, 24.0), (-8.0, 14.0), (-14.0, 12.0))
    target.arm_r = clamp_limb_pose(target.arm_r, (-24.0, 40.0), (-14.0, 12.0), (-14.0, 12.0))

    fl_dx_lo = -3.0 if target.foot_l.deg < -10.0 else -8.0
    target.foot_l = clamp_limb_pose(target.foot_l, (-28.0, 40.0), (fl_dx_lo, 10.0), (-14.0, 8.0))
    target.foot_r = clamp_limb_pose(target.foot_r, (-28.0, 40.0), (-12.0, 10.0), (-14.0, 8.0))

    target.crown_deg = clamp(target.crown_deg, -10.0, 10.0)
    target.crown_dx = clamp(target.crown_dx, -6.0, 6.0)
    target.crown_dy = clamp(target.crown_dy, -7.0, 7.0)
    target.crown_sc = clamp(target.crown_sc, 0.95, 1.08)

    target.stamen_deg = clamp(target.stamen_deg, -28.0, 28.0)
    target.stamen_sc = clamp(target.stamen_sc, 0.94, 1.12)

    # Asymmetric face margins match the 3/4-left cream face cutout (x=298..630, y=374..644)
    target.face_dx = clamp(target.face_dx, -14.0, 18.0)
    target.face_dy = clamp(target.face_dy, -12.0, 8.0)
    if target.mouth_y > 0.01:
        target.mouth_y = clamp(target.mouth_y, 0.65, 1.25)
    target.gaze = (clamp(target.gaze[0], -1.0, 1.0), clamp(target.gaze[1], -1.0, 1.0))
    target.blush = clamp(target.blush, 0.0, 1.0)
    target.breath_puff = clamp(target.breath_puff, 0.0, 1.0)
    return target


def stretch_melt(
    p: float,
    ant: float = 0.08,
    drive: float = 0.46,
    melt: float = 0.18,
) -> float:
    """Alive stretch curve: anticipation -> weighted drive -> exhale melt -> soft pre-release."""
    p = clamp(p)
    ant = clamp(ant, 0.01, 0.20)
    drive = clamp(drive, ant + 0.12, 0.78)
    base = 1.0 - clamp(melt, 0.04, 0.34)
    if p < ant:
        return -0.07 * math.sin((p / max(1e-4, ant)) * math.pi)
    if p < drive:
        u = (p - ant) / max(1e-4, drive - ant)
        return base * smoother(u)
    if p < 0.88:
        u = (p - drive) / max(1e-4, 0.88 - drive)
        return base + (1.0 - base) * smooth(u)
    u = (p - 0.88) / 0.12
    return 1.0 - 0.06 * smooth(u)


def pump_drive(
    p: float,
    ant: float = 0.09,
    drive: float = 0.48,
    surge: float = 0.14,
) -> float:
    """Alive concentric pump: preload dip -> weighted drive -> contraction surge -> yield."""
    p = clamp(p)
    ant = clamp(ant, 0.01, 0.20)
    drive = clamp(drive, ant + 0.12, 0.78)
    base = 1.0 - clamp(surge, 0.04, 0.32)
    if p < ant:
        return -0.09 * math.sin((p / max(1e-4, ant)) * math.pi)
    if p < drive:
        u = (p - ant) / max(1e-4, drive - ant)
        return base * smoother(u)
    if p < 0.86:
        u = (p - drive) / max(1e-4, 0.86 - drive)
        return base + (1.0 - base) * smooth(u)
    u = (p - 0.86) / 0.14
    return 1.0 - 0.08 * smooth(u)


def gravity_drop_rebound(p: float) -> float:
    """Weighted gravity fall (0..0.24) -> elastic bottom rebound (0.24..0.46) -> sigh melt."""
    p = clamp(p)
    if p < 0.06:
        return 0.0
    if p < 0.24:
        u = (p - 0.06) / 0.18
        return math.pow(u, 2.2)
    if p < 0.46:
        v = (p - 0.24) / 0.22
        return 1.0 + 0.24 * math.sin(v * math.pi) * math.exp(-1.5 * v)
    w = (p - 0.46) / 0.54
    return 1.0 + 0.24 * smooth(w)


def wave_transition(
    p: float,
    a: float,
    b: float,
    ant: float = 0.08,
    drive: float = 0.46,
    melt: float = 0.18,
) -> float:
    """Endpoint-continuous transition from `a` to `b` with anticipation, drive, and melt."""
    k = stretch_melt(p, ant=ant, drive=drive, melt=melt)
    return a + (b - a) * k


def weighted_orbit(
    p: float,
    turns: float = 1.0,
    drag_phase: float = 0.0,
    drag_amp: float = 0.18,
) -> float:
    """Anatomically weighted orbital angle (heavier uphill climb, freer downhill sweep)."""
    p = clamp(p)
    eased_p = p - math.sin(p * math.pi * 2.0) / (math.pi * 2.0)
    theta = turns * math.pi * 2.0 * eased_p
    return theta + drag_amp * math.sin(theta - drag_phase)


def bell_hold(
    p: float,
    rise_end: float = 0.28,
    hold_end: float = 0.78,
) -> float:
    """C2 smooth lift -> progressive surge hold -> controlled return to 0.0."""
    p = clamp(p)
    if p < 0.08:
        return -0.06 * math.sin((p / 0.08) * math.pi)
    if p < rise_end:
        return 0.84 * smoother((p - 0.08) / max(1e-4, rise_end - 0.08))
    if p <= hold_end:
        u = (p - rise_end) / max(1e-4, hold_end - rise_end)
        return 0.84 + 0.18 * smooth(u)
    return 1.02 * (1.0 - smoother((p - hold_end) / max(1e-4, 1.0 - hold_end)))


def layered_breath(t: float) -> float:
    """Multi-harmonic living micro-breathing (returns 0.0 when `t == 0.0`)."""
    if t == 0.0:
        return 0.0
    return 0.68 * math.sin(t * 2.15) + 0.32 * math.sin(t * 4.30 + 0.85)


def layered_sway(t: float) -> float:
    """Gentle layered secondary posture sway (returns 0.0 when `t == 0.0`)."""
    if t == 0.0:
        return 0.0
    return 0.65 * math.sin(t * 1.48) + 0.35 * math.sin(t * 2.96 - 0.55)


# ---------------------------------------------------------------------------
# 1:1 Screen-Normalized Eye-Track Trajectory (Matched to 3D Vision Field)
# ---------------------------------------------------------------------------
def eye_track_screen_normalized(
    step_phase: str,
    p: float,
    morph: float = 0.0,
) -> tuple[float, float]:
    """Return screen-normalized `(gx, gy)` in `[-1, 1]` matching `choreography_upper.py` 1:1.

    In `choreography_upper.py`, `ex_eye_track` renders with `mirror_x=False` and camera at `+Z`
    looking toward `-Z`, so `+X` is screen-right, `-X` is screen-left, and `+Y` is screen-up
    (mapped to negative `gy` in 2D screen coordinates).
    """
    _ = morph  # Reserved for smooth blend callers; trajectory matches 3D orb 1:1 per phase.
    p_c = clamp(p)
    if step_phase == "close":
        return (0.0, -0.08)
    if step_phase == "left":
        gx = -math.cos(p_c * math.pi)
        gy = -0.35 * math.sin(2.0 * math.pi * p_c)
        return (clamp(gx, -1.0, 1.0), clamp(gy, -1.0, 1.0))
    if step_phase == "right":
        gx = math.sin(2.0 * math.pi * p_c)
        gy = -math.sin(4.0 * math.pi * p_c)
        return (clamp(gx, -1.0, 1.0), clamp(gy, -1.0, 1.0))
    return (0.0, 0.0)


# ---------------------------------------------------------------------------
# Lazy Registry & Pose Dispatcher
# ---------------------------------------------------------------------------
_REGISTRY: dict[str, ChibiChoreoFn] | None = None


def _get_registry() -> dict[str, ChibiChoreoFn]:
    """Lazily merge lower & upper exercise registries without circular imports."""
    global _REGISTRY
    if _REGISTRY is not None:
        return _REGISTRY

    reg: dict[str, ChibiChoreoFn] = {}
    loaded_all = True
    try:
        from .chibi_exercise_lower import LOWER_CHIBI_CHOREO

        reg.update(LOWER_CHIBI_CHOREO)
    except ImportError:
        loaded_all = False

    try:
        from .chibi_exercise_upper import UPPER_CHIBI_CHOREO

        reg.update(UPPER_CHIBI_CHOREO)
    except ImportError:
        loaded_all = False

    if loaded_all:
        _REGISTRY = reg
    return reg


def _fallback_exercise_pose(p: float, t: float) -> ChibiExerciseTarget:
    """Cheerful generic rhythmic fallback if an unknown `anim_id` is requested."""
    arc = math.sin(p * math.pi)
    sw = layered_sway(t)
    sx, sy = vol_scale(1.0 + 0.06 * arc)
    return ChibiExerciseTarget(
        bob_y=-8.0 * arc,
        sx=sx,
        sy=sy,
        arm_l=LimbPose(deg=-22.0 * arc, dy=-12.0 * arc),
        arm_r=LimbPose(deg=20.0 * arc, dy=-12.0 * arc),
        foot_l=LimbPose(deg=10.0 * arc),
        foot_r=LimbPose(deg=-10.0 * arc),
        crown_deg=sw * 4.5,
        stamen_deg=sw * 9.0,
        mouth_y=0.92 + 0.10 * arc,
        face_mode="happy",
        blush=0.28,
    )


def compute_chibi_exercise_pose(
    anim_id: str,
    step_phase: str,
    p: float,
    t: float,
    paused: bool = False,
    frozen: bool = False,
    prev_dir: float = 0.0,
    eye_morph: float = 0.0,
) -> ChibiExerciseTarget:
    """Evaluate 2.5D choreography for `(anim_id, step_phase, p)`.

    When `paused=True` or `frozen=True`, still evaluates the real exercise pose
    at `(anim_id, step_phase, p)` with `t=0.0` and suppresses `emit_spec` so
    paused and frozen views hold the exact matching peak posture cleanly.
    """
    p_c = clamp(p)
    eff_t = 0.0 if (paused or frozen) else float(t)

    handler = _get_registry().get(anim_id)
    if handler is not None:
        target = handler(step_phase, p_c, eff_t, prev_dir, eye_morph)
    else:
        target = _fallback_exercise_pose(p_c, eff_t)

    if paused or frozen:
        target.emit_spec = None

    return clamp_exercise_target(target)
