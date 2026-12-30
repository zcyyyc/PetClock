"""Organic 3D choreography for the 9 Lower-Limb + Lumbar/Spine/Core exercises.

Exercises covered (exported in ``LOWER_CHOREO``):
  1. ex_ankle_pump      — 踝泵促循环 (foot_closeup)
  2. ex_heel_raise      — 坐姿提踵点脚 (foot_closeup)
  3. ex_ankle_circle    — 脚踝360°画圈 (foot_closeup)
  4. ex_leg_extend      — 交替直腿勾脚 (side_seated)
  5. ex_knee_march      — 坐姿抬膝踏步 (side_seated)
  6. ex_glute_squeeze   — 臀肌等长激活 (side_seated)
  7. ex_chest_open      — W字扩胸开背 (front_upper, mirror_x=True)
  8. ex_seated_twist    — 坐姿脊柱微扭转 (front_upper, mirror_x=True)
  9. ex_seated_cat_cow  — 坐姿猫牛波浪背 (side_seated)

Coordinate & rotation conventions (verified against assets/models/athlete.glb):
- Right-handed Y-up, meters, floor at Y = 0.0, facing +Z, +X = Character LEFT.
- Extrinsic character-space (pitch_x, yaw_y, roll_z) degrees:
  +pitch_x: spine/neck/head flex FORWARD; foot/ball point DOWN (plantarflex);
            thigh/calf/upperarm swing BACKWARD.
  +yaw_y:   turn/twist toward Character LEFT; -yaw_y toward Character RIGHT.
  +roll_z:  spine/neck/head tilt RIGHT; left arm/clavicle lifts UP (+roll_z),
            right arm/clavicle lifts UP (-roll_z).
"""

from __future__ import annotations

import math
from typing import Callable

from app.studio3d.pose_types import (
    THIGH_REST_HAND_DELTA_L,
    THIGH_REST_HAND_DELTA_R,
    THIGH_REST_HAND_POLE_L,
    THIGH_REST_HAND_POLE_R,
    THIGH_REST_HAND_POS_L,
    THIGH_REST_HAND_POS_R,
    CameraSpec,
    ExercisePoseFrame,
    IKTarget,
    RibbonSpec,
    apply_hand_curl,
    apply_resting_thigh_hand,
    clamp,
    ease_in_out_sine,
    lag_p,
    lerp,
    make_seated_base_frame,
    pump_drive,
    smootherstep,
    smoothstep,
    stretch_melt,
    weighted_orbit,
)

ChoreoFn = Callable[[str, float, float, bool, str], ExercisePoseFrame]


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------
def _add_delta(
    bone_deltas: dict[str, tuple[float, float, float]],
    bone: str,
    dp: float = 0.0,
    dy: float = 0.0,
    dz: float = 0.0,
) -> None:
    """Accumulate character-space Euler delta degrees onto an existing bone delta."""
    cur = bone_deltas.get(bone)
    if cur is None:
        bone_deltas[bone] = (dp, dy, dz)
    else:
        bone_deltas[bone] = (cur[0] + dp, cur[1] + dy, cur[2] + dz)


def _lerp3(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    u: float,
) -> tuple[float, float, float]:
    return (lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u))


def _arc_points_yz(
    x: float,
    cy: float,
    cz: float,
    ry: float,
    rz: float,
    deg_start: float,
    deg_end: float,
    steps: int = 14,
) -> list[tuple[float, float, float]]:
    """Build a smooth 3D arc in a constant-X YZ plane."""
    pts: list[tuple[float, float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(lerp(deg_start, deg_end, i / steps))
        pts.append((x, cy + ry * math.sin(ang), cz + rz * math.cos(ang)))
    return pts


def _arc_points_xz(
    cx: float,
    y: float,
    cz: float,
    rx: float,
    rz: float,
    deg_start: float,
    deg_end: float,
    steps: int = 16,
) -> list[tuple[float, float, float]]:
    """Build a smooth horizontal 3D arc in a constant-Y XZ plane."""
    pts: list[tuple[float, float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(lerp(deg_start, deg_end, i / steps))
        pts.append((cx + rx * math.sin(ang), y, cz + rz * math.cos(ang)))
    return pts


def _orbit_points_xy(
    cx: float,
    cy: float,
    z: float,
    rx: float,
    ry: float,
    deg_start: float,
    deg_end: float,
    steps: int = 22,
) -> list[tuple[float, float, float]]:
    """Build a smooth 3D orbital ellipse arc in a constant-Z XY plane."""
    pts: list[tuple[float, float, float]] = []
    for i in range(steps + 1):
        ang = math.radians(lerp(deg_start, deg_end, i / steps))
        pts.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang), z))
    return pts


# ---------------------------------------------------------------------------
# 1. ex_ankle_pump — 踝泵促循环 (up / down, foot_closeup)
# ---------------------------------------------------------------------------
def ex_ankle_pump(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.80, 0.42, 1.18),
        target=(0.0, 0.235, 0.62),
        fov_deg=33.0,
    )
    frame.show_chair = False
    frame.chair_alpha = 0.0

    p = clamp(step_progress)
    drive = pump_drive(p, ant=0.07, drive=0.46, surge=0.14)
    toe_drive = pump_drive(lag_p(p, 0.06), ant=0.07, drive=0.46, surge=0.14)

    # Continuous transition between dorsiflexion (-28 deg) and plantarflexion (+36 deg)
    # Foot hovers high enough (Y ≈ 0.235..0.248m) that fully pointed toes always clear Y = 0.0!
    if step_phase == "down":
        ankle_pitch = lerp(-26.0, 36.0, drive)
        toe_pitch = lerp(-8.5, 14.0, toe_drive)
        micro_y = lerp(0.000, 0.016, clamp(drive))
        calf_glow = 0.32 + 0.64 * clamp(drive)
        # Downward arc ribbon beside outer left forefoot
        arc_pts = _arc_points_yz(
            x=0.232,
            cy=0.235,
            cz=0.695,
            ry=0.112,
            rz=0.112,
            deg_start=44.0,
            deg_end=-36.0,
            steps=14,
        )
    else:
        # "up" (勾脚尖 — strong dorsiflexion)
        ankle_pitch = lerp(33.0, -28.0, drive)
        toe_pitch = lerp(12.5, -9.5, toe_drive)
        micro_y = lerp(0.016, 0.000, clamp(drive))
        calf_glow = 0.28 + 0.56 * clamp(drive)
        # Upward arc ribbon beside outer left forefoot
        arc_pts = _arc_points_yz(
            x=0.232,
            cy=0.235,
            cz=0.695,
            ry=0.112,
            rz=0.112,
            deg_start=-34.0,
            deg_end=48.0,
            steps=14,
        )

    # Both legs extended forward with ample floor clearance even at peak plantarflexion
    foot_y = 0.232 + micro_y
    foot_z = 0.665
    frame.ik_targets["left_foot"] = IKTarget(
        pos=(0.115, foot_y, foot_z),
        pole=(0.0, 0.18, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    frame.ik_targets["right_foot"] = IKTarget(
        pos=(-0.115, foot_y, foot_z),
        pole=(0.0, 0.18, 1.0),
        weight=1.0,
        keep_end_level=True,
    )

    # Hands track the lifted extended thighs cleanly on top (pitched slightly up to match thigh slope)
    apply_resting_thigh_hand(
        frame, "l", pos=(0.148, 0.746, 0.252), wrist_delta=(-10.0, -10.0, 82.0)
    )
    apply_resting_thigh_hand(
        frame, "r", pos=(-0.148, 0.746, 0.252), wrist_delta=(-10.0, 10.0, -82.0)
    )

    # Tiny natural bilateral asymmetry when live for organic feel
    asym = math.sin(t * 2.1) * 0.8 if is_live else 0.0
    _add_delta(frame.bone_deltas, "foot_l", ankle_pitch + asym, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "foot_r", ankle_pitch - asym, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "ball_l", toe_pitch, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "ball_r", toe_pitch, 0.0, 0.0)

    # Subtle posture stability
    _add_delta(frame.bone_deltas, "spine_02", -1.5, 0.0, 0.0)

    frame.ribbons.append(
        RibbonSpec(
            kind="arc",
            points=arc_pts,
            radius=0.0075,
            alpha=0.78,
            arrow_head=True,
        )
    )
    frame.muscle_glow["M_Muscle_calves"] = clamp(calf_glow)
    return frame


# ---------------------------------------------------------------------------
# 2. ex_heel_raise — 坐姿提踵点脚 (up / down, foot_closeup)
# ---------------------------------------------------------------------------
def ex_heel_raise(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.76, 0.34, 0.96),
        target=(0.0, 0.20, 0.48),
        fov_deg=33.0,
    )
    frame.show_chair = False
    frame.chair_alpha = 0.0

    p = clamp(step_progress)
    if step_phase == "down":
        # Controlled eccentric lowering — never slams down
        u = smootherstep(clamp((p - 0.04) / 0.82))
        lift = lerp(0.93, 0.0, u)
        calf_glow = lerp(0.84, 0.18, u)
        arc_pts = _arc_points_yz(
            x=0.235,
            cy=0.145,
            cz=0.41,
            ry=0.075,
            rz=0.025,
            deg_start=72.0,
            deg_end=-65.0,
            steps=12,
        )
    else:
        # "up" — strong concentric heel raise with alive peak hold
        lift = clamp(pump_drive(p, ant=0.06, drive=0.44, surge=0.14), 0.0, 1.0)
        calf_glow = 0.22 + 0.74 * lift
        arc_pts = _arc_points_yz(
            x=0.235,
            cy=0.145,
            cz=0.41,
            ry=0.075,
            rz=0.025,
            deg_start=-65.0,
            deg_end=72.0,
            steps=12,
        )

    # Exact rigid-body pivot around grounded ball of foot (ball_y=0.0082, ball_z=0.5723;
    # ankle offset from ball in rest foot = (dy=+0.0668, dz=-0.1323)) so forefoot stays
    # squarely planted on the studio floor (Y ≈ 0.000..0.002m) throughout heel raise!
    plantar_deg = 30.0 * lift
    th = math.radians(plantar_deg)
    ankle_y = 0.0082 + 0.0668 * math.cos(th) + 0.1323 * math.sin(th)
    ankle_z = 0.5723 + 0.0668 * math.sin(th) - 0.1323 * math.cos(th)

    frame.ik_targets["left_foot"] = IKTarget(
        pos=(0.135, ankle_y, ankle_z),
        pole=(0.0, 0.05, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    frame.ik_targets["right_foot"] = IKTarget(
        pos=(-0.135, ankle_y, ankle_z),
        pole=(0.0, 0.05, 1.0),
        weight=1.0,
        keep_end_level=True,
    )

    _add_delta(frame.bone_deltas, "foot_l", plantar_deg, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "foot_r", plantar_deg, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "ball_l", -plantar_deg, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "ball_r", -plantar_deg, 0.0, 0.0)

    # Flat palms track the gently rising thighs cleanly on top
    hand_y = THIGH_REST_HAND_POS_L[1] + 0.044 * lift
    hand_z = THIGH_REST_HAND_POS_L[2] + 0.014 * lift
    apply_resting_thigh_hand(
        frame, "l", pos=(0.152, hand_y, hand_z), wrist_delta=(1.0 - 6.0 * lift, -10.0, 82.0)
    )
    apply_resting_thigh_hand(
        frame, "r", pos=(-0.152, hand_y, hand_z), wrist_delta=(1.0 - 6.0 * lift, 10.0, -82.0)
    )

    frame.ribbons.append(
        RibbonSpec(
            kind="arc",
            points=arc_pts,
            radius=0.007,
            alpha=0.76,
            arrow_head=True,
        )
    )
    frame.muscle_glow["M_Muscle_calves"] = clamp(calf_glow)
    return frame


# ---------------------------------------------------------------------------
# 3. ex_ankle_circle — 脚踝360°画圈 (circle_cw / circle_ccw, foot_closeup)
# ---------------------------------------------------------------------------
def ex_ankle_circle(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.59, 0.37, 1.24),
        target=(0.0, 0.185, 0.64),
        fov_deg=32.0,
    )
    frame.show_chair = False
    frame.chair_alpha = 0.0

    p = clamp(step_progress)
    theta = weighted_orbit(p, turns=1.0, drag_phase=0.35, drag_amp=0.16)
    is_ccw = step_phase == "circle_ccw"
    sgn = -1.0 if is_ccw else 1.0

    # From viewer at +Z looking toward origin:
    # +X is viewer-left, -X is viewer-right, +Y is up.
    # Clockwise: Top (-pitch) -> Viewer-Right (-yaw) -> Bottom (+pitch) -> Viewer-Left (+yaw)
    ang = sgn * theta
    pitch = -24.0 * math.cos(ang) + 2.0
    yaw = -22.0 * math.sin(ang)
    roll = 14.0 * math.sin(ang)

    # Subtle toe follow-through lagging slightly behind the ankle orbit
    ang_lag = sgn * weighted_orbit(lag_p(p, 0.05), turns=1.0, drag_phase=0.35, drag_amp=0.16)
    toe_pitch = -8.5 * math.cos(ang_lag) + 2.5
    toe_yaw = -6.0 * math.sin(ang_lag)

    # Keep shins steady with barely perceptible counter-stabilization & generous floor clearance
    micro_x = 0.004 * math.sin(ang)
    micro_y = 0.004 * math.cos(ang)
    frame.ik_targets["left_foot"] = IKTarget(
        pos=(0.122 + micro_x, 0.205 + micro_y, 0.650),
        pole=(0.0, 0.16, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    frame.ik_targets["right_foot"] = IKTarget(
        pos=(-0.122 + micro_x, 0.205 + micro_y, 0.650),
        pole=(0.0, 0.16, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    apply_resting_thigh_hand(
        frame, "l", pos=(0.148, 0.736, 0.256), wrist_delta=(-8.0, -10.0, 82.0)
    )
    apply_resting_thigh_hand(
        frame, "r", pos=(-0.148, 0.736, 0.256), wrist_delta=(-8.0, 10.0, -82.0)
    )

    _add_delta(frame.bone_deltas, "foot_l", pitch, yaw, roll)
    _add_delta(frame.bone_deltas, "foot_r", pitch, yaw, roll)
    _add_delta(frame.bone_deltas, "ball_l", toe_pitch, toe_yaw, 0.0)
    _add_delta(frame.bone_deltas, "ball_r", toe_pitch, toe_yaw, 0.0)

    # Clean translucent 3D orbital ribbon hovering cleanly IN FRONT of the left toes (Z=0.915 > max_z 0.865)
    # showing clockwise (descending angle in standard XY) or counter-clockwise sweep.
    # Remember: viewer at +Z sees +X on left and -X on right, so standard math angle
    # (cos(a), sin(a)) going 0 -> 90 moves (+X -> +Y) = viewer-left -> top = CLOCKWISE!
    phase_deg = math.degrees(theta) * (1.0 if not is_ccw else -1.0)
    if not is_ccw:
        # CW from viewer (+Z): increasing angle in (+X, +Y) plane
        deg_start = 25.0 + phase_deg * 0.25
        deg_end = deg_start + 275.0
    else:
        # CCW from viewer (+Z): decreasing angle in (+X, +Y) plane
        deg_start = 155.0 + phase_deg * 0.25
        deg_end = deg_start - 275.0

    orbit_pts = _orbit_points_xy(
        cx=0.160,
        cy=0.195,
        z=0.915,
        rx=0.062,
        ry=0.060,
        deg_start=deg_start,
        deg_end=deg_end,
        steps=24,
    )
    frame.ribbons.append(
        RibbonSpec(
            kind="orbit",
            points=orbit_pts,
            radius=0.0068,
            alpha=0.76,
            arrow_head=True,
        )
    )

    # Calf pulses strongest during the plantarflexed lower half of the circle
    plantar_phase = 0.5 * (1.0 - math.cos(ang))
    frame.muscle_glow["M_Muscle_calves"] = clamp(0.46 + 0.42 * plantar_phase)
    return frame


# ---------------------------------------------------------------------------
# 4. ex_leg_extend — 交替直腿勾脚 (left / right, side_seated)
# ---------------------------------------------------------------------------
def ex_leg_extend(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(1.94, 0.98, 1.76),
        target=(0.0, 0.74, 0.28),
        fov_deg=36.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    # Full organic repetition within each 4.0s step:
    # 0.00..0.36 smooth weighted rise, 0.36..0.76 alive peak hold with slight melt,
    # 0.76..0.98 controlled lowering so alternating left -> right has zero snapping!
    if p < 0.36:
        ext = smootherstep(p / 0.36) * 0.94
    elif p < 0.76:
        u = (p - 0.36) / 0.40
        ext = 0.94 + 0.06 * ease_in_out_sine(u)
    else:
        u = (p - 0.76) / 0.24
        ext = lerp(1.0, 0.0, smootherstep(u))

    # Dorsiflexion ramps in crisply as the leg nears horizontal extension
    dorsi_u = clamp((ext - 0.22) / 0.78)
    dorsi_deg = -21.0 * smoothstep(dorsi_u)
    toe_deg = -7.0 * smoothstep(dorsi_u)

    # Natural circular pendulum swing around knee (Y≈0.515, Z≈0.440, shin R≈0.435m)
    # angle = -90 deg (hanging straight down at Z=0.44, Y=0.075) -> -6 deg (extended at Z=0.86, Y=0.47)
    is_right = step_phase == "right"
    sgn = -1.0 if is_right else 1.0
    ang = math.radians(lerp(-90.0, -6.0, ext))
    foot_x = sgn * lerp(0.135, 0.130, ext)
    foot_y = 0.515 + 0.440 * math.sin(ang)
    foot_z = 0.435 + 0.430 * math.cos(ang)

    active_foot = "right_foot" if is_right else "left_foot"
    active_foot_bone = "foot_r" if is_right else "foot_l"
    active_ball_bone = "ball_r" if is_right else "ball_l"

    frame.ik_targets[active_foot] = IKTarget(
        pos=(foot_x, foot_y, foot_z),
        pole=(0.0, 0.22 * ext, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    _add_delta(frame.bone_deltas, active_foot_bone, dorsi_deg, 0.0, 0.0)
    _add_delta(frame.bone_deltas, active_ball_bone, toe_deg, 0.0, 0.0)

    # Stable upright torso braced gently against chair back (no leaning backward!)
    _add_delta(frame.bone_deltas, "spine_01", -1.2 * ext, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", -1.6 * ext, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_03", -1.0 * ext, 0.0, 0.0)

    # Hands rest flat & lightly on upper thighs (active hand rises & pitches with extending thigh)
    active_side = "r" if is_right else "l"
    apply_resting_thigh_hand(
        frame,
        active_side,
        pos=(sgn * 0.148, THIGH_REST_HAND_POS_L[1] + 0.072 * ext, 0.272 - 0.025 * ext),
        wrist_delta=(1.0 - 15.0 * ext, -10.0 * sgn, 82.0 * sgn),
    )

    # Subtle curved upward arc ribbon under/beside the extending shin
    ribbon_x = sgn * 0.235
    arc_pts = _arc_points_yz(
        x=ribbon_x,
        cy=0.515,
        cz=0.435,
        ry=0.415,
        rz=0.410,
        deg_start=-68.0,
        deg_end=-16.0,
        steps=16,
    )
    frame.ribbons.append(
        RibbonSpec(
            kind="arc",
            points=arc_pts,
            radius=0.0085,
            alpha=0.72 * (0.45 + 0.55 * ext),
            arrow_head=True,
        )
    )

    frame.muscle_glow["M_Muscle_quads"] = clamp(0.18 + 0.78 * ext)
    frame.muscle_glow["M_Muscle_calves"] = clamp(0.10 + 0.48 * dorsi_u)
    return frame


# ---------------------------------------------------------------------------
# 5. ex_knee_march — 坐姿抬膝踏步 (left / right, side_seated)
# ---------------------------------------------------------------------------
def ex_knee_march(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(1.88, 0.98, 1.82),
        target=(0.0, 0.74, 0.22),
        fov_deg=36.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    # Brisk, buoyant marching bell curve: lively lift -> brief peak hover -> soft quiet landing
    if p < 0.42:
        lift = smootherstep(p / 0.42)
    elif p < 0.58:
        u = (p - 0.42) / 0.16
        lift = 1.0 + 0.03 * math.sin(u * math.pi)
    else:
        u = (p - 0.58) / 0.42
        lift = lerp(1.0, 0.0, smootherstep(u))
    lift_c = clamp(lift)

    is_right = step_phase == "right"
    sgn = -1.0 if is_right else 1.0  # +1 for left knee up, -1 for right knee up

    # Sit slightly forward on seat cushion with tall, buoyant core posture
    frame.pelvis_offset = (0.0, -0.412 + 0.009 * lift_c, 0.085)

    # Active foot lifts cleanly off floor (raising knee high); opposite foot planted
    active_foot = "right_foot" if is_right else "left_foot"
    active_foot_bone = "foot_r" if is_right else "foot_l"
    frame.ik_targets[active_foot] = IKTarget(
        pos=(sgn * 0.135, lerp(0.075, 0.275, lift_c), lerp(0.440, 0.465, lift_c)),
        pole=(0.0, 0.12 * lift_c, 1.0),
        weight=1.0,
        keep_end_level=True,
    )
    # Airborne foot relaxes slightly downward (natural gravity hang)
    _add_delta(frame.bone_deltas, active_foot_bone, 12.0 * lift_c, 0.0, 0.0)

    # Natural opposite-arm bent-elbow marching swing held cleanly outside thighs & waist:
    # Left knee up (sgn=+1) -> RIGHT arm swings forward/up, LEFT arm swings back/down
    arm_swing = sgn * lift_c  # +1: R fwd, L back; -1: L fwd, R back
    l_fwd = -arm_swing
    r_fwd = +arm_swing

    left_hand_pos = (
        0.285 - 0.010 * max(0.0, l_fwd),
        0.810 + 0.095 * max(0.0, l_fwd) - 0.032 * max(0.0, -l_fwd),
        0.235 + 0.125 * l_fwd,
    )
    right_hand_pos = (
        -0.285 + 0.010 * max(0.0, r_fwd),
        0.810 + 0.095 * max(0.0, r_fwd) - 0.032 * max(0.0, -r_fwd),
        0.235 + 0.125 * r_fwd,
    )
    frame.ik_targets["left_hand"] = IKTarget(
        pos=left_hand_pos,
        pole=(0.72, -0.45, -0.52),
        weight=1.0,
    )
    frame.ik_targets["right_hand"] = IKTarget(
        pos=right_hand_pos,
        pole=(-0.72, -0.45, -0.52),
        weight=1.0,
    )
    # Orient wrists forward along forearms so loose marching fists never droop into thighs
    _add_delta(frame.bone_deltas, "hand_l", -42.0, +54.0, -14.0)
    _add_delta(frame.bone_deltas, "hand_r", -42.0, -54.0, +14.0)
    # Athletic soft-curled fists
    apply_hand_curl(frame.bone_deltas, "l", curl=0.58, spread=0.0, thumb_curl=0.48)
    apply_hand_curl(frame.bone_deltas, "r", curl=0.58, spread=0.0, thumb_curl=0.48)

    # Subtle tall rhythmic counter-rotation in upper torso + head stability
    _add_delta(frame.bone_deltas, "spine_01", -2.5, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", -2.0, -3.0 * sgn * lift_c, 1.2 * sgn * lift_c)
    _add_delta(frame.bone_deltas, "spine_03", -1.5, -4.5 * sgn * lift_c, 0.0)
    _add_delta(frame.bone_deltas, "neck_01", 1.0, 3.0 * sgn * lift_c, 0.0)
    _add_delta(frame.bone_deltas, "head", 1.0, 4.0 * sgn * lift_c, 0.0)

    # Upward rhythmic arc cue beside the rising knee
    knee_arc = _arc_points_yz(
        x=sgn * 0.235,
        cy=0.59,
        cz=0.44,
        ry=0.11,
        rz=0.04,
        deg_start=-65.0,
        deg_end=68.0,
        steps=12,
    )
    frame.ribbons.append(
        RibbonSpec(
            kind="arc",
            points=knee_arc,
            radius=0.008,
            alpha=0.72 * (0.40 + 0.60 * lift_c),
            arrow_head=True,
        )
    )

    frame.muscle_glow["M_Muscle_quads"] = clamp(0.24 + 0.68 * lift_c)
    frame.muscle_glow["M_Muscle_abs"] = clamp(0.18 + 0.56 * lift_c)
    return frame


# ---------------------------------------------------------------------------
# 6. ex_glute_squeeze — 臀肌等长激活 (hold / release, side_seated)
# ---------------------------------------------------------------------------
def ex_glute_squeeze(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    # Clean 3/4 side-slightly-front full-body framing showing tall posture lift + glute activation
    frame.camera = CameraSpec(
        eye=(2.20, 0.98, 1.18),
        target=(0.0, 0.72, 0.14),
        fov_deg=36.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    if step_phase == "release":
        u = smootherstep(clamp((p - 0.04) / 0.82))
        squeeze = lerp(0.92, 0.0, u)
        arrow_up = False
    else:
        # "hold" — smooth isometric contraction + subtle alive tension pulse
        squeeze = clamp(pump_drive(p, ant=0.06, drive=0.38, surge=0.14), 0.0, 1.0)
        if is_live:
            squeeze = clamp(squeeze + 0.025 * math.sin(t * 3.2) * squeeze)
        arrow_up = True

    # Classic seated glute squeeze lift: pelvis rises subtly (+2.6 cm) with gentle posterior tilt
    frame.pelvis_offset = (
        0.0,
        -0.413 + 0.026 * squeeze,
        0.045 + 0.008 * squeeze,
    )

    # Posterior pelvic tilt balanced by tall, relaxed elongated spine (shoulders stay calm & low!)
    _add_delta(frame.bone_deltas, "pelvis", -5.5 * squeeze, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_01", 3.5 * squeeze, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", -1.5 * squeeze, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_03", -2.0 * squeeze, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "clavicle_l", 0.0, 0.0, -1.5 * squeeze)
    _add_delta(frame.bone_deltas, "clavicle_r", 0.0, 0.0, 1.5 * squeeze)
    _add_delta(frame.bone_deltas, "head", 1.2 * squeeze, 0.0, 0.0)

    # Flat palms lift gently with thighs
    hand_y = THIGH_REST_HAND_POS_L[1] + 0.024 * squeeze
    apply_resting_thigh_hand(frame, "l", pos=(0.155, hand_y, 0.275))
    apply_resting_thigh_hand(frame, "r", pos=(-0.155, hand_y, 0.275))

    # Subtle vertical lift/settle cue arc beside the outer hip
    hip_arc = _arc_points_yz(
        x=0.265,
        cy=0.58,
        cz=0.02,
        ry=0.072,
        rz=0.022,
        deg_start=-65.0 if arrow_up else 65.0,
        deg_end=65.0 if arrow_up else -65.0,
        steps=12,
    )
    frame.ribbons.append(
        RibbonSpec(
            kind="arc",
            points=hip_arc,
            radius=0.0075,
            alpha=0.70 * (0.38 + 0.62 * squeeze),
            arrow_head=True,
        )
    )

    # Warm synced glow on glutes + glute medius + shorts glute region + lower core
    frame.muscle_glow["M_Muscle_glutes"] = clamp(0.16 + 0.84 * squeeze)
    frame.muscle_glow["M_Muscle_gluteMedius"] = clamp(0.14 + 0.76 * squeeze)
    frame.muscle_glow["M_Shorts_glutes"] = clamp(0.12 + 0.74 * squeeze)
    frame.muscle_glow["M_Muscle_abs"] = clamp(0.10 + 0.48 * squeeze)
    return frame


# ---------------------------------------------------------------------------
# 7. ex_chest_open — W字扩胸开背 (open / close, front_upper, mirror_x=True)
# ---------------------------------------------------------------------------
def ex_chest_open(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.22, 1.12, 1.78),
        target=(0.0, 1.02, 0.06),
        fov_deg=34.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    if step_phase == "close":
        u = smootherstep(clamp((p - 0.04) / 0.86))
        op = lerp(0.94, 0.0, u)
        op_spine = lerp(0.94, 0.0, smootherstep(clamp((p - 0.08) / 0.86)))
    else:
        # "open" — sculptural W-shape chest opening with smooth exhale melt
        op = clamp(stretch_melt(p, ant=0.07, drive=0.42, melt=0.18), 0.0, 1.0)
        op_spine = clamp(
            stretch_melt(lag_p(p, 0.06), ant=0.07, drive=0.44, melt=0.18),
            0.0,
            1.0,
        )

    # Ready ("close") vs crisp upright W ("open"):
    # Hands lifted above shoulder height & moderately wide while elbows tuck lower & back,
    # keeping elbows outside backrest width (|X| > 0.28) with zero clipping!
    l_hand = _lerp3((0.24, 0.96, 0.30), (0.35, 1.18, 0.04), op)
    r_hand = _lerp3((-0.24, 0.96, 0.30), (-0.35, 1.18, 0.04), op)
    l_pole = _lerp3((0.62, -0.68, -0.35), (0.68, -0.82, -0.58), op)
    r_pole = _lerp3((-0.62, -0.68, -0.35), (-0.68, -0.82, -0.58), op)

    frame.ik_targets["left_hand"] = IKTarget(pos=l_hand, pole=l_pole, weight=1.0)
    frame.ik_targets["right_hand"] = IKTarget(pos=r_hand, pole=r_pole, weight=1.0)

    # Rotate wrists so open palms face cleanly forward (+Z) in the W stretch
    _add_delta(frame.bone_deltas, "hand_l", -12.0 * op, 72.0 * op, -14.0 * op)
    _add_delta(frame.bone_deltas, "hand_r", -12.0 * op, -72.0 * op, 14.0 * op)

    # Open relaxed fingers in the W stretch
    curl = lerp(0.32, 0.08, op)
    spread = 0.28 * op
    apply_hand_curl(frame.bone_deltas, "l", curl=curl, spread=spread, thumb_curl=curl * 0.8)
    apply_hand_curl(frame.bone_deltas, "r", curl=curl, spread=spread, thumb_curl=curl * 0.8)

    # Retract and gently depress scapulae/clavicles (no shoulder shrugging!)
    # +yaw_y moves +X (left clavicle) toward -Z (back); -yaw_y moves -X (right clavicle) toward -Z
    _add_delta(frame.bone_deltas, "clavicle_l", 0.0, 10.5 * op, -4.0 * op)
    _add_delta(frame.bone_deltas, "clavicle_r", 0.0, -10.5 * op, 4.0 * op)

    # Thoracic extension opening the chest + poised gentle chin lift
    _add_delta(frame.bone_deltas, "spine_01", -2.0 * op_spine, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", -6.5 * op_spine, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_03", -8.5 * op_spine, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "neck_01", 2.5 * op_spine, 0.0, 0.0)
    _add_delta(frame.bone_deltas, "head", -3.0 * op_spine, 0.0, 0.0)

    frame.breath_expand = 0.55 * op_spine

    # Clear, sweeping curved 3D chest-opening arc ribbons framing cleanly OUTSIDE both elbows
    if step_phase != "close":
        arc_l = _arc_points_xz(
            cx=0.0,
            y=0.90,
            cz=0.04,
            rx=0.56,
            rz=0.40,
            deg_start=46.0,
            deg_end=98.0,
            steps=16,
        )
        arc_r = _arc_points_xz(
            cx=0.0,
            y=0.90,
            cz=0.04,
            rx=0.56,
            rz=0.40,
            deg_start=-46.0,
            deg_end=-98.0,
            steps=16,
        )
        rib_alpha = 0.78 * (0.40 + 0.60 * op)
        frame.ribbons.append(RibbonSpec(kind="arc", points=arc_l, radius=0.009, alpha=rib_alpha, arrow_head=True))
        frame.ribbons.append(RibbonSpec(kind="arc", points=arc_r, radius=0.009, alpha=rib_alpha, arrow_head=True))

    frame.muscle_glow["M_Muscle_chest"] = clamp(0.16 + 0.80 * op)
    frame.muscle_glow["M_Muscle_upperBack"] = clamp(0.18 + 0.76 * op)
    frame.muscle_glow["M_Muscle_rearDelts"] = clamp(0.15 + 0.74 * op)
    return frame


# ---------------------------------------------------------------------------
# 8. ex_seated_twist — 坐姿脊柱微扭转 (left / center / right / center, front_upper)
# ---------------------------------------------------------------------------
def ex_seated_twist(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.22, 1.06, 2.16),
        target=(0.0, 0.88, 0.16),
        fov_deg=35.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    # Signed twist factor in [-1.0, +1.0]: +1 = Character LEFT, -1 = Character RIGHT
    if step_phase == "left":
        s1 = clamp(stretch_melt(p, ant=0.06, drive=0.40, melt=0.18), 0.0, 1.0)
        s2 = clamp(stretch_melt(lag_p(p, 0.05), ant=0.06, drive=0.42, melt=0.18), 0.0, 1.0)
        s3 = clamp(stretch_melt(lag_p(p, 0.10), ant=0.06, drive=0.44, melt=0.18), 0.0, 1.0)
        s4 = clamp(stretch_melt(lag_p(p, 0.16), ant=0.06, drive=0.46, melt=0.18), 0.0, 1.0)
    elif step_phase == "right":
        s1 = -clamp(stretch_melt(p, ant=0.06, drive=0.40, melt=0.18), 0.0, 1.0)
        s2 = -clamp(stretch_melt(lag_p(p, 0.05), ant=0.06, drive=0.42, melt=0.18), 0.0, 1.0)
        s3 = -clamp(stretch_melt(lag_p(p, 0.10), ant=0.06, drive=0.44, melt=0.18), 0.0, 1.0)
        s4 = -clamp(stretch_melt(lag_p(p, 0.16), ant=0.06, drive=0.46, melt=0.18), 0.0, 1.0)
    else:
        # "center" — smoothly unwind from whichever side preceded it
        start_sgn = 1.0 if prev_phase == "left" else (-1.0 if prev_phase == "right" else 0.0)
        u_base = smootherstep(clamp(p / 0.90))
        u_head = smootherstep(clamp(lag_p(p, 0.06) / 0.90))
        s1 = start_sgn * lerp(0.94, 0.0, u_base)
        s2 = start_sgn * lerp(0.94, 0.0, u_base)
        s3 = start_sgn * lerp(0.94, 0.0, u_base)
        s4 = start_sgn * lerp(0.94, 0.0, u_head)

    mag = abs(s2)

    # Sit slightly forward so the twisting upper torso & trailing arm always clear the backrest
    frame.pelvis_offset = (0.0, -0.412, 0.095)

    # Pelvis & knees remain squarely planted forward (pelvis yaw stays 0!)
    # Cascade rotational wave smoothly up spine -> chest -> neck -> head
    _add_delta(frame.bone_deltas, "spine_01", -1.2 * abs(s1), 8.5 * s1, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", -1.2 * abs(s2), 13.5 * s2, 1.0 * s2)
    _add_delta(frame.bone_deltas, "spine_03", -1.0 * abs(s3), 15.0 * s3, 0.8 * s3)
    _add_delta(frame.bone_deltas, "neck_01", 0.0, 9.5 * s4, 0.0)
    _add_delta(frame.bone_deltas, "head", 0.0, 11.5 * s4, 0.0)

    # Hand IK: opposite hand glides cleanly ABOVE thighs with a forward+upward clearance arc
    # onto the outer-top of the opposite thigh; trailing hand sweeps wide OUTSIDE the chair seat
    # to brace behind the rear hip (`Z=-0.075`, fingers down/back -> >42cm separation from front hand!).
    rest_l = (0.156, 0.696, 0.282)
    rest_r = (-0.156, 0.696, 0.282)
    pole_rest_l = THIGH_REST_HAND_POLE_L
    pole_rest_r = THIGH_REST_HAND_POLE_R
    # Monotonic positive/negative roll_z transitions keep wrists natural & clear mid-sweep
    w_rest_l = THIGH_REST_HAND_DELTA_L
    w_rest_r = THIGH_REST_HAND_DELTA_R
    w_cross_r = (60.0, -50.0, -85.0)
    w_cross_l = (60.0, 50.0, 85.0)
    w_trail_l = (40.0, -40.0, 20.0)
    w_trail_r = (40.0, 40.0, -20.0)

    if s2 >= 0.0:
        # Twisting LEFT: right hand -> squarely atop left knee (pointing +Z),
        # left hand -> rises & clears outward past outer thigh BEFORE descending behind rear seat edge!
        u = clamp(s2)
        u_trail_w = smoothstep(clamp((u - 0.42) / 0.58))
        u_trail_drop = smoothstep(clamp((u - 0.38) / 0.62))
        u_trail_out = smoothstep(clamp(u / 0.32))
        arc_lift = 0.095 * math.sin(math.pi * u)
        arc_fwd = 0.065 * math.sin(math.pi * u)
        r_pos = _lerp3(rest_r, (0.115, 0.698, 0.355), u)
        r_pos = (r_pos[0], r_pos[1] + arc_lift, r_pos[2] + arc_fwd)
        r_pole = _lerp3(pole_rest_r, (-0.36, -0.18, 0.92), u)
        w_r = _lerp3(w_rest_r, w_cross_r, u)

        l_pos = (
            lerp(rest_l[0], 0.305, u_trail_out) + 0.065 * math.sin(math.pi * u),
            lerp(rest_l[1], 0.585, u_trail_drop) + 0.085 * math.sin(math.pi * u),
            lerp(rest_l[2], -0.075, u),
        )
        l_pole = _lerp3(pole_rest_l, (0.68, -0.35, -0.64), u)
        w_l = _lerp3(w_rest_l, w_trail_l, u_trail_w)
    else:
        # Twisting RIGHT: left hand -> squarely atop right knee (pointing +Z),
        # right hand -> rises & clears outward past outer thigh BEFORE descending behind rear seat edge!
        u = clamp(-s2)
        u_trail_w = smoothstep(clamp((u - 0.42) / 0.58))
        u_trail_drop = smoothstep(clamp((u - 0.38) / 0.62))
        u_trail_out = smoothstep(clamp(u / 0.32))
        arc_lift = 0.095 * math.sin(math.pi * u)
        arc_fwd = 0.065 * math.sin(math.pi * u)
        l_pos = _lerp3(rest_l, (-0.115, 0.698, 0.355), u)
        l_pos = (l_pos[0], l_pos[1] + arc_lift, l_pos[2] + arc_fwd)
        l_pole = _lerp3(pole_rest_l, (0.36, -0.18, 0.92), u)
        w_l = _lerp3(w_rest_l, w_cross_l, u)

        r_pos = (
            lerp(rest_r[0], -0.305, u_trail_out) - 0.065 * math.sin(math.pi * u),
            lerp(rest_r[1], 0.585, u_trail_drop) + 0.085 * math.sin(math.pi * u),
            lerp(rest_r[2], -0.075, u),
        )
        r_pole = _lerp3(pole_rest_r, (-0.68, -0.35, -0.64), u)
        w_r = _lerp3(w_rest_r, w_trail_r, u_trail_w)

    frame.ik_targets["left_hand"] = IKTarget(pos=l_pos, pole=l_pole, weight=1.0)
    frame.ik_targets["right_hand"] = IKTarget(pos=r_pos, pole=r_pole, weight=1.0)
    frame.bone_deltas["hand_l"] = w_l
    frame.bone_deltas["hand_r"] = w_r
    apply_hand_curl(frame.bone_deltas, "l", curl=0.18, spread=0.04, thumb_curl=0.16)
    apply_hand_curl(frame.bone_deltas, "r", curl=0.18, spread=0.04, thumb_curl=0.16)

    # Subtle curved horizontal 3D twist ribbon sweeping cleanly across front chest/sternum
    if step_phase in ("left", "right"):
        twist_sgn = 1.0 if step_phase == "left" else -1.0
        # +X is Character LEFT; arc sweeps crisply across front chest, clear of trailing arm/elbow
        twist_pts = _arc_points_xz(
            cx=0.0,
            y=0.985,
            cz=0.16,
            rx=0.27,
            rz=0.24,
            deg_start=8.0 * twist_sgn,
            deg_end=64.0 * twist_sgn,
            steps=16,
        )
        frame.ribbons.append(
            RibbonSpec(
                kind="arc",
                points=twist_pts,
                radius=0.008,
                alpha=0.74 * (0.35 + 0.65 * mag),
                arrow_head=True,
            )
        )

    frame.muscle_glow["M_Muscle_obliques"] = clamp(0.16 + 0.78 * mag)
    frame.muscle_glow["M_Muscle_lowerBack"] = clamp(0.14 + 0.64 * mag)
    frame.muscle_glow["M_Muscle_lats"] = clamp(0.12 + 0.58 * mag)
    return frame


# ---------------------------------------------------------------------------
# 9. ex_seated_cat_cow — 坐姿猫牛波浪背 (open / close, side_seated)
# ---------------------------------------------------------------------------
def ex_seated_cat_cow(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(2.05, 1.02, 1.56),
        target=(0.0, 0.74, 0.18),
        fov_deg=36.0,
    )
    frame.show_chair = True

    p = clamp(step_progress)
    is_close = step_phase == "close"

    # Sequential spinal wave propagating from pelvis -> lumbar -> thoracic -> shoulders -> head!
    # Signed value `s` in [-1.0, +1.0]: +1.0 = Cow (吸气挺胸微仰), -1.0 = Cat (呼气含胸拱背).
    def _seg_wave(lag: float) -> float:
        u = clamp(stretch_melt(lag_p(p, lag), ant=0.06, drive=0.44, melt=0.18), 0.0, 1.0)
        if is_close:
            return lerp(0.92, -1.0, u)
        return lerp(-0.92, 1.0, u)

    s_pel = _seg_wave(0.00)
    s_sp1 = _seg_wave(0.04)
    s_sp2 = _seg_wave(0.09)
    s_sp3 = _seg_wave(0.14)
    s_shl = _seg_wave(0.15)
    s_nck = _seg_wave(0.19)
    s_hed = _seg_wave(0.23)

    # Sit slightly forward on the seat cushion so the rounding back always has generous
    # clearance in front of the ergonomic backrest and zero seat-cushion sink!
    frame.pelvis_offset = (
        0.0,
        -0.405 + 0.008 * max(0.0, s_pel),
        0.100 + 0.012 * s_pel,
    )

    # Helper mapping signed s (+1=Cow, -1=Cat) to asymmetric anatomical angles
    def _cow_cat(s: float, cow_deg: float, cat_deg: float) -> float:
        if s >= 0.0:
            return cow_deg * s
        return cat_deg * (-s)

    # Pelvis: anterior tilt (+10 deg) in Cow; posterior tuck (-12 deg) in Cat
    _add_delta(frame.bone_deltas, "pelvis", _cow_cat(s_pel, 10.0, -12.0), 0.0, 0.0)
    # Spine wave: arch back (-pitch) in Cow; round smoothly forward (+pitch) in Cat
    _add_delta(frame.bone_deltas, "spine_01", _cow_cat(s_sp1, -10.0, 14.0), 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_02", _cow_cat(s_sp2, -12.0, 16.0), 0.0, 0.0)
    _add_delta(frame.bone_deltas, "spine_03", _cow_cat(s_sp3, -11.0, 14.0), 0.0, 0.0)

    # Shoulders roll back (retract) in Cow, protract softly forward in Cat
    clav_yaw = _cow_cat(s_shl, 9.5, -11.5)
    clav_roll = _cow_cat(s_shl, -3.5, 2.5)
    _add_delta(frame.bone_deltas, "clavicle_l", 0.0, clav_yaw, clav_roll)
    _add_delta(frame.bone_deltas, "clavicle_r", 0.0, -clav_yaw, -clav_roll)

    # Neck & head: gentle upward gaze in Cow (no over-extension), soft chin tuck in Cat
    _add_delta(frame.bone_deltas, "neck_01", _cow_cat(s_nck, -5.5, 8.5), 0.0, 0.0)
    _add_delta(frame.bone_deltas, "head", _cow_cat(s_hed, -7.5, 11.5), 0.0, 0.0)

    # Ribcage breath expansion on Cow inhale
    cow_amt = clamp(s_sp2, 0.0, 1.0)
    cat_amt = clamp(-s_sp2, 0.0, 1.0)
    frame.breath_expand = 0.55 * cow_amt

    # Both palms anchored flat & comfortably reachable ON TOP of thighs/knees throughout the wave
    cc_hand_y = lerp(0.706, 0.688, cat_amt)
    cc_hand_z = lerp(0.300, 0.340, cat_amt)
    cc_wrist_p = lerp(-10.0, 1.0, cat_amt)
    apply_resting_thigh_hand(
        frame,
        "l",
        pos=(0.162, cc_hand_y, cc_hand_z),
        pole=(0.82, -0.10, -0.56),
        wrist_delta=(cc_wrist_p, -10.0, 82.0),
    )
    apply_resting_thigh_hand(
        frame,
        "r",
        pos=(-0.162, cc_hand_y, cc_hand_z),
        pole=(-0.82, -0.10, -0.56),
        wrist_delta=(cc_wrist_p, 10.0, -82.0),
    )

    # Subtle 3D spinal wave ribbon floating cleanly outside left-rear flank (clear of torso, arm & backrest)
    wave_pts: list[tuple[float, float, float]] = []
    n_pts = 14
    for i in range(n_pts + 1):
        u_h = i / n_pts
        wy = lerp(0.60, 1.04, u_h)
        bulge = math.sin(math.pi * u_h)
        wz = -0.055 + 0.060 * s_sp2 * bulge
        wave_pts.append((0.285, wy, wz))
    if is_close:
        wave_pts.reverse()
    frame.ribbons.append(
        RibbonSpec(
            kind="wave",
            points=wave_pts,
            radius=0.008,
            alpha=0.72,
            arrow_head=True,
        )
    )

    # Dynamic multi-group glow shifting between back/chest (Cow) and abs/upper-back (Cat)
    frame.muscle_glow["M_Muscle_lowerBack"] = clamp(0.24 + 0.64 * cow_amt + 0.34 * cat_amt)
    frame.muscle_glow["M_Muscle_upperBack"] = clamp(0.22 + 0.42 * cow_amt + 0.62 * cat_amt)
    frame.muscle_glow["M_Muscle_chest"] = clamp(0.10 + 0.72 * cow_amt)
    frame.muscle_glow["M_Muscle_abs"] = clamp(0.12 + 0.76 * cat_amt)
    return frame


# ---------------------------------------------------------------------------
# Exported Registry
# ---------------------------------------------------------------------------
LOWER_CHOREO: dict[str, ChoreoFn] = {
    "ex_ankle_pump": ex_ankle_pump,
    "ex_heel_raise": ex_heel_raise,
    "ex_ankle_circle": ex_ankle_circle,
    "ex_leg_extend": ex_leg_extend,
    "ex_knee_march": ex_knee_march,
    "ex_glute_squeeze": ex_glute_squeeze,
    "ex_chest_open": ex_chest_open,
    "ex_seated_twist": ex_seated_twist,
    "ex_seated_cat_cow": ex_seated_cat_cow,
}
