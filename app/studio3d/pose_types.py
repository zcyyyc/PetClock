"""Shared pose frame types, biomechanical easing curves, and seated base rig helpers.

Coordinate system (verified against assets/models/athlete.glb):
- Right-handed Y-up, meters, floor at Y = 0.0.
- Character faces +Z; +X = Character LEFT; -X = Character RIGHT; +Y = UP.
- Character-space delta rotations are `(pitch_x, yaw_y, roll_z)` in DEGREES,
  applied extrinsically X -> Y -> Z (`Q_z(roll) * Q_y(yaw) * Q_x(pitch)`):
    - +pitch_x: upward bones (spine, neck, head) flex FORWARD;
                forward bones (foot, ball) point DOWN (plantarflex);
                downward bones (thigh, calf, upperarm) swing BACKWARD.
    - +yaw_y:   turn/twist toward Character LEFT; -yaw_y toward Character RIGHT.
    - +roll_z:  upward bones tilt toward Character RIGHT (-roll_z tilts LEFT);
                left arm/clavicle lifts UP with +roll_z, right with -roll_z.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class CameraSpec:
    """Studio perspective camera definition in meters."""

    eye: tuple[float, float, float] = (0.28, 1.02, 1.92)
    target: tuple[float, float, float] = (0.0, 0.78, 0.14)
    fov_deg: float = 34.0


@dataclass
class RibbonSpec:
    """3D translucent motion cue ribbon / orbital trail."""

    kind: Literal["arc", "orbit", "wave", "orb_trail"]
    points: list[tuple[float, float, float]]
    radius: float = 0.010
    color_hex: str | None = None
    alpha: float = 0.78
    arrow_head: bool = True


@dataclass
class IKTarget:
    """2-bone analytical IK end-effector target and pole direction in world space."""

    pos: tuple[float, float, float]
    pole: tuple[float, float, float]
    weight: float = 1.0
    keep_end_level: bool = False


@dataclass
class ExercisePoseFrame:
    """Complete parametric 3D pose, lighting/accent, camera, and motion cues for one frame."""

    pelvis_offset: tuple[float, float, float] = (0.0, 0.0, 0.0)
    bone_deltas: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    ik_targets: dict[str, IKTarget] = field(default_factory=dict)
    muscle_glow: dict[str, float] = field(default_factory=dict)
    camera: CameraSpec = field(default_factory=CameraSpec)
    show_chair: bool = True
    chair_alpha: float = 1.0
    ribbons: list[RibbonSpec] = field(default_factory=list)
    orb_pos: tuple[float, float, float] | None = None
    orb_glow: float = 0.0
    breath_expand: float = 0.0
    scene_dim: float = 0.0
    mirror_x: bool = False


# ---------------------------------------------------------------------------
# Organic Biomechanical Easing Helpers
# ---------------------------------------------------------------------------
def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(x: float) -> float:
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x: float) -> float:
    """C2-continuous quintic smoothstep for silkier launches and landings."""
    x = clamp(x)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ease_in_out_sine(x: float) -> float:
    x = clamp(x)
    return 0.5 - 0.5 * math.cos(x * math.pi)


def stretch_melt(
    p: float,
    ant: float = 0.08,
    drive: float = 0.46,
    melt: float = 0.18,
) -> float:
    """Alive stretch curve: anticipation -> weighted drive -> exhale melt -> soft pre-release."""
    p = clamp(p)
    ant = clamp(ant, 0.03, 0.16)
    drive = clamp(drive, ant + 0.15, 0.72)
    base_hi = 1.0 - clamp(melt, 0.06, 0.30)
    if p < ant:
        u = p / ant
        return -0.055 * math.sin(u * math.pi)
    if p < drive:
        u = (p - ant) / (drive - ant)
        return base_hi * smootherstep(u)
    if p < 0.88:
        u = (p - drive) / (0.88 - drive)
        eased = 0.65 * u + 0.35 * ease_in_out_sine(u)
        return base_hi + (1.0 - base_hi) * eased
    u = (p - 0.88) / 0.12
    return 1.0 - 0.055 * ease_in_out_sine(u)


def pump_drive(
    p: float,
    ant: float = 0.09,
    drive: float = 0.48,
    surge: float = 0.14,
) -> float:
    """Alive concentric pump curve: preload dip -> weighted drive -> contraction surge -> yield."""
    p = clamp(p)
    ant = clamp(ant, 0.03, 0.16)
    drive = clamp(drive, ant + 0.15, 0.72)
    base_hi = 1.0 - clamp(surge, 0.06, 0.28)
    if p < ant:
        u = p / ant
        return -0.06 * math.sin(u * math.pi)
    if p < drive:
        u = (p - ant) / (drive - ant)
        return base_hi * smootherstep(u)
    if p < 0.86:
        u = (p - drive) / (0.86 - drive)
        eased = 0.62 * u + 0.38 * ease_in_out_sine(u)
        return base_hi + (1.0 - base_hi) * eased
    u = (p - 0.86) / 0.14
    return 1.0 - 0.08 * ease_in_out_sine(u)


def gravity_drop_rebound(p: float) -> float:
    """Weighted exhale drop: top pause -> gravity drop -> elastic rebound -> long sigh melt."""
    p = clamp(p)
    if p < 0.06:
        u = p / 0.06
        return 0.025 * smoothstep(u)
    if p < 0.23:
        u = (p - 0.06) / 0.17
        return 0.025 + 0.885 * (u ** 2.15)
    if p < 0.45:
        u = (p - 0.23) / 0.22
        base = lerp(0.91, 0.88, smoothstep(u))
        bounce = math.sin(u * math.pi * 1.95) * math.exp(-u * 2.2) * 0.19
        return base + bounce
    u = (p - 0.45) / 0.55
    return 0.88 + 0.22 * (0.62 * u + 0.38 * ease_in_out_sine(u))


def weighted_orbit(
    p: float,
    turns: float = 1.0,
    drag_phase: float = 0.0,
    drag_amp: float = 0.18,
) -> float:
    """Anatomically weighted orbital angle (heavier uphill resistance, freer downhill sweep)."""
    p_c = clamp(p)
    eased_p = lerp(p_c, ease_in_out_sine(p_c), 0.26)
    theta = 2.0 * math.pi * turns * eased_p
    return theta + drag_amp * math.sin(theta - drag_phase)


def lag_p(p: float, lag: float) -> float:
    """Uncompressed temporal lag `clamp(p - lag)` for organic multi-segment wave propagation."""
    lag_c = clamp(lag, 0.0, 0.32)
    if lag_c <= 1e-6:
        return clamp(p)
    return clamp(p - lag_c)


# ---------------------------------------------------------------------------
# Calibrated Seated Base Frame & Articulated Hand Helpers
# ---------------------------------------------------------------------------
# Calibrated wrist Euler deltas `(pitch_x, yaw_y, roll_z)` so palms lie flat & naturally
# on top of the thighs without downward fingertip clipping into the thigh mesh.
THIGH_REST_HAND_DELTA_L: tuple[float, float, float] = (1.0, -10.0, 82.0)
THIGH_REST_HAND_DELTA_R: tuple[float, float, float] = (1.0, 10.0, -82.0)
THIGH_REST_HAND_POS_L: tuple[float, float, float] = (0.152, 0.688, 0.272)
THIGH_REST_HAND_POS_R: tuple[float, float, float] = (-0.152, 0.688, 0.272)
THIGH_REST_HAND_POLE_L: tuple[float, float, float] = (0.68, -0.25, -0.68)
THIGH_REST_HAND_POLE_R: tuple[float, float, float] = (-0.68, -0.25, -0.68)


def apply_resting_thigh_hand(
    frame: ExercisePoseFrame,
    side: Literal["l", "r"],
    pos: tuple[float, float, float] | None = None,
    pole: tuple[float, float, float] | None = None,
    wrist_delta: tuple[float, float, float] | None = None,
    curl: float = 0.14,
    spread: float = 0.05,
    thumb_curl: float = 0.12,
) -> None:
    """Place one hand flat & naturally resting on top of the thigh with zero mesh clipping."""
    is_l = side == "l"
    ik_key = "left_hand" if is_l else "right_hand"
    bone_key = "hand_l" if is_l else "hand_r"
    p_use = pos if pos is not None else (THIGH_REST_HAND_POS_L if is_l else THIGH_REST_HAND_POS_R)
    pl_use = pole if pole is not None else (THIGH_REST_HAND_POLE_L if is_l else THIGH_REST_HAND_POLE_R)
    w_use = wrist_delta if wrist_delta is not None else (THIGH_REST_HAND_DELTA_L if is_l else THIGH_REST_HAND_DELTA_R)
    frame.ik_targets[ik_key] = IKTarget(
        pos=p_use,
        pole=pl_use,
        weight=1.0,
        keep_end_level=False,
    )
    frame.bone_deltas[bone_key] = w_use
    apply_hand_curl(frame.bone_deltas, side, curl=curl, spread=spread, thumb_curl=thumb_curl)


def make_seated_base_frame(
    t: float,
    is_live: bool,
    mirror_x: bool = False,
    hands_on_thighs: bool = True,
) -> ExercisePoseFrame:
    """Return a calibrated seated neutral pose on the studio office chair (seat top Y=0.475m).

    Calibrated athlete.glb seated heights:
    - Pelvis: Y ≈ 0.570m (offset Y = -0.413m from standing Y = 0.983m; 0mm cushion penetration)
    - Knees:  X ≈ ±0.14m, Y ≈ 0.53m, Z ≈ 0.44m
    - Feet:   X = ±0.135m, Y = 0.075m, Z = 0.44m (soles resting squarely on Y = 0.0)
    - Shoulders: Y ≈ 1.075m, Neck: Y ≈ 1.152m, Head: Y ≈ 1.252m, Crown: Y ≈ 1.407m
    """
    bone_deltas: dict[str, tuple[float, float, float]] = {}

    # Subtle organic micro-breathing when live so the figure never feels like a statue
    if is_live:
        br = math.sin(t * 1.65)
        br_lag = math.sin(t * 1.65 - 0.55)
        sway = math.sin(t * 0.72) * 0.45
        bone_deltas["spine_02"] = (-0.85 * br, sway * 0.35, sway * 0.25)
        bone_deltas["spine_03"] = (-1.15 * br_lag, 0.0, 0.0)
        bone_deltas["clavicle_l"] = (0.0, 0.0, 0.95 * br_lag)
        bone_deltas["clavicle_r"] = (0.0, 0.0, -0.95 * br_lag)
        bone_deltas["neck_01"] = (0.55 * br_lag, 0.0, 0.0)
        bone_deltas["head"] = (0.75 * br_lag, -sway * 0.4, 0.0)

    ik_targets: dict[str, IKTarget] = {
        "left_foot": IKTarget(
            pos=(0.135, 0.075, 0.44),
            pole=(0.0, 0.0, 1.0),
            weight=1.0,
            keep_end_level=True,
        ),
        "right_foot": IKTarget(
            pos=(-0.135, 0.075, 0.44),
            pole=(0.0, 0.0, 1.0),
            weight=1.0,
            keep_end_level=True,
        ),
    }

    frame = ExercisePoseFrame(
        pelvis_offset=(0.0, -0.413, 0.04),
        bone_deltas=bone_deltas,
        ik_targets=ik_targets,
        muscle_glow={},
        camera=CameraSpec(eye=(0.28, 1.02, 1.92), target=(0.0, 0.78, 0.14), fov_deg=34.0),
        show_chair=True,
        chair_alpha=1.0,
        ribbons=[],
        orb_pos=None,
        orb_glow=0.0,
        breath_expand=0.0,
        scene_dim=0.0,
        mirror_x=mirror_x,
    )

    if hands_on_thighs:
        apply_resting_thigh_hand(frame, "l")
        apply_resting_thigh_hand(frame, "r")

    return frame


def apply_hand_curl(
    bone_deltas: dict[str, tuple[float, float, float]],
    side: Literal["l", "r"],
    curl: float,
    spread: float = 0.0,
    thumb_curl: float | None = None,
) -> None:
    """Apply smooth anatomical finger flexion & splay in athlete.glb rest-hand frame.

    Parameters
    ----------
    bone_deltas : dict
        Mutable mapping of bone name -> `(pitch_x, yaw_y, roll_z)` in degrees.
    side : "l" or "r"
        Anatomical hand side.
    curl : float
        0.0 = fully open extended fingers, 1.0 = tight fist.
    spread : float
        0.0 = fingers together, 1.0 = wide energetic splay.
    thumb_curl : float | None
        Optional independent thumb flexion (defaults to `curl * 0.85`).
    """
    c = clamp(curl, -0.25, 1.15)
    sp = clamp(spread, -0.2, 1.2)
    tc = clamp(c * 0.85 if thumb_curl is None else thumb_curl, -0.25, 1.15)

    # Verified from athlete.glb rest hand geometry:
    # Left palm faces (-0.82, -0.56, -0.09); left knuckle curl axis is (+0.38, -0.44, -0.81).
    # Right hand mirrors across X -> curl axis (+0.38, +0.44, +0.81), palm normal (+0.82, -0.56, -0.09).
    sgn = 1.0 if side == "l" else -1.0
    cx, cy, cz = 0.38, -0.44 * sgn, -0.81 * sgn
    # Palm normal for abduction/splay around knuckle plane
    px, py, pz = -0.82 * sgn, -0.56, -0.09

    # Graduated flexion per finger (pinky curls slightly tighter naturally) and phalanx
    finger_specs = (
        ("index", 0.94, +1.00),
        ("middle", 1.00, +0.18),
        ("ring", 1.04, -0.48),
        ("pinky", 1.10, -1.12),
    )
    seg_angles = (78.0, 92.0, 66.0)  # MCP, PIP, DIP degrees at curl=1.0

    for fname, f_scale, splay_w in finger_specs:
        # Slight hyper-extension when spread is high and curl is near zero
        open_ext = -7.0 * sp * (1.0 - clamp(c))
        for seg_idx, max_deg in enumerate(seg_angles, start=1):
            ang = c * max_deg * f_scale + (open_ext if seg_idx == 1 else open_ext * 0.45)
            dx = cx * ang
            dy = cy * ang
            dz = cz * ang
            if seg_idx == 1 and abs(sp) > 1e-4:
                splay_deg = sp * 16.0 * splay_w
                dx += px * splay_deg
                dy += py * splay_deg
                dz += pz * splay_deg
            bone_deltas[f"{fname}_0{seg_idx}_{side}"] = (dx, dy, dz)

    # Thumb opposition + flexion (thumb sits anteromedially and sweeps across palm)
    # Left thumb curls inward with (+pitch, -yaw, +roll) approx; splay opens opposite
    t1_flex = tc * 36.0 - sp * 18.0
    t2_flex = tc * 44.0 - sp * 8.0
    t3_flex = tc * 52.0 - sp * 4.0
    bone_deltas[f"thumb_01_{side}"] = (
        0.55 * t1_flex,
        -0.70 * sgn * t1_flex,
        0.35 * sgn * t1_flex,
    )
    bone_deltas[f"thumb_02_{side}"] = (
        0.48 * t2_flex,
        -0.75 * sgn * t2_flex,
        0.30 * sgn * t2_flex,
    )
    bone_deltas[f"thumb_03_{side}"] = (
        0.45 * t3_flex,
        -0.78 * sgn * t3_flex,
        0.28 * sgn * t3_flex,
    )
