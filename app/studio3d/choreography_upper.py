"""Organic 3D choreography for the 9 upper-body, hand/wrist, breathing, and vision exercises.

Exercises covered (matching `app.exercises.EXERCISES` anim_ids):
10. `ex_neck_tilt`      - 慢速颈部侧倾 (left, center, right, center)
11. `ex_chin_tuck`      - 收下巴天鹅颈 (hold, release)
12. `ex_shoulder_roll`  - 双肩画圈绕环 (circle_cw, circle_ccw)
13. `ex_shoulder_shrug` - 耸肩蓄力泄压 (up, down)
14. `ex_wrist_shake`    - 腕绕环与抖手 (circle_cw, shake)
15. `ex_finger_spread`  - 握拳弹指手泵 (close, open)
16. `ex_overhead_reach` - 双臂擎天伸懒腰 (up, left, right, down)
17. `ex_belly_breath`   - 4-2-6 腹式呼吸 (inhale, hold, exhale)
18. `ex_eye_track`      - 追光点护眼操 (left, right, close)

Coordinate system (verified on assets/models/athlete.glb):
- Right-handed Y-up, meters, floor Y=0.0, character faces +Z, +X = Character LEFT.
- Character-space deltas `(pitch_x, yaw_y, roll_z)` in degrees (extrinsic X -> Y -> Z):
  - +pitch_x: upward bones (spine, neck, head) flex FORWARD; downward bones swing BACKWARD.
  - +yaw_y:   turn/twist toward Character LEFT (+X); left clavicle retracts (-Z) with +yaw_y,
              right clavicle retracts (-Z) with -yaw_y.
  - +roll_z:  upward bones tilt toward Character RIGHT (-X), so -roll_z tilts LEFT (+X);
              left clavicle/arm lifts UP with +roll_z, right clavicle/arm lifts UP with -roll_z.
"""

from __future__ import annotations

import math
from typing import Callable

from .pose_types import (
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
    clamp,
    ease_in_out_sine,
    gravity_drop_rebound,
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
    deltas: dict[str, tuple[float, float, float]],
    bone: str,
    dx: float = 0.0,
    dy: float = 0.0,
    dz: float = 0.0,
) -> None:
    """Accumulate a character-space Euler delta onto an existing bone delta."""
    ox, oy, oz = deltas.get(bone, (0.0, 0.0, 0.0))
    deltas[bone] = (ox + dx, oy + dy, oz + dz)


def _apply_cleared_hanging_arms(
    frame: ExercisePoseFrame,
    hand_y_offset: float = 0.0,
    hand_z_offset: float = 0.0,
    extra_x: float = 0.0,
) -> None:
    """Hang both arms naturally & cleanly OUTSIDE the torso, thighs, and office chair seat.

    Uses calibrated 2-bone IK outside chair cushion width (|X| >= 0.31m > 0.23m) with soft
    relaxed elbows and anatomically neutral hanging palms so shoulder orbits & shrugs never
    clip into the ribcage, thighs, or seat cushion.
    """
    hx = 0.322 + max(0.0, extra_x)
    hy = 0.564 + hand_y_offset
    hz = 0.095 + hand_z_offset
    frame.ik_targets["left_hand"] = IKTarget(
        pos=(+hx, hy, hz),
        pole=(+0.94, -0.16, -0.30),
        weight=1.0,
    )
    frame.ik_targets["right_hand"] = IKTarget(
        pos=(-hx, hy, hz),
        pole=(-0.94, -0.16, -0.30),
        weight=1.0,
    )
    frame.bone_deltas["hand_l"] = (-38.0, +42.0, -34.0)
    frame.bone_deltas["hand_r"] = (-38.0, -42.0, +34.0)
    apply_hand_curl(frame.bone_deltas, "l", curl=0.22, spread=0.04, thumb_curl=0.18)
    apply_hand_curl(frame.bone_deltas, "r", curl=0.22, spread=0.04, thumb_curl=0.18)


def _arc_points(
    center: tuple[float, float, float],
    rx: float,
    ry: float,
    rz: float,
    start_rad: float,
    end_rad: float,
    plane: str = "xy",
    segments: int = 16,
) -> list[tuple[float, float, float]]:
    """Sample a smooth 3D elliptical arc in 'xy', 'yz', or 'xz' plane."""
    cx, cy, cz = center
    pts: list[tuple[float, float, float]] = []
    n = max(4, segments)
    for i in range(n + 1):
        u = i / n
        ang = lerp(start_rad, end_rad, u)
        ca, sa = math.cos(ang), math.sin(ang)
        if plane == "xy":
            pts.append((cx + rx * ca, cy + ry * sa, cz + rz * math.sin(u * math.pi)))
        elif plane == "yz":
            pts.append((cx + rx * math.sin(u * math.pi), cy + ry * sa, cz + rz * ca))
        else:  # xz
            pts.append((cx + rx * ca, cy + ry * math.sin(u * math.pi), cz + rz * sa))
    return pts


# ---------------------------------------------------------------------------
# 10. ex_neck_tilt — 慢速颈部侧倾 (left, center, right, center)
# ---------------------------------------------------------------------------
def ex_neck_tilt(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.14, 1.20, 1.28),
        target=(0.0, 1.17, 0.04),
        fov_deg=31.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    # side_sign: -1.0 -> Character LEFT (+X, -roll_z); +1.0 -> Character RIGHT (-X, +roll_z)
    if step_phase == "left":
        side = -1.0
        a_neck = stretch_melt(p, ant=0.07, drive=0.46, melt=0.19)
        a_head = stretch_melt(lag_p(p, 0.055), ant=0.06, drive=0.48, melt=0.18)
        a_dep = stretch_melt(lag_p(p, 0.03), ant=0.06, drive=0.44, melt=0.16)
        glow_intensity = clamp(a_neck)
    elif step_phase == "right":
        side = +1.0
        a_neck = stretch_melt(p, ant=0.07, drive=0.46, melt=0.19)
        a_head = stretch_melt(lag_p(p, 0.055), ant=0.06, drive=0.48, melt=0.18)
        a_dep = stretch_melt(lag_p(p, 0.03), ant=0.06, drive=0.44, melt=0.16)
        glow_intensity = clamp(a_neck)
    else:
        # Smooth organic return to neutral from previous side
        prev_side = -1.0 if prev_phase == "left" else (+1.0 if prev_phase == "right" else 0.0)
        unwind_neck = 1.0 - smootherstep(clamp(p / 0.86))
        unwind_head = 1.0 - smootherstep(clamp(lag_p(p, 0.05) / 0.88))
        side = prev_side
        a_neck = unwind_neck * 0.94
        a_head = unwind_head * 0.94
        a_dep = unwind_neck * 0.85
        glow_intensity = abs(prev_side) * unwind_neck * 0.55

    if abs(side) > 1e-4:
        # Subtle thoracic counter-grounding + smooth cervical lateral flexion
        _add_delta(d, "spine_03", -1.2 * a_neck, 0.0, -1.8 * side * a_neck)
        _add_delta(d, "neck_01", 1.8 * a_neck, -2.4 * side * a_neck, 18.0 * side * a_neck)
        _add_delta(d, "head", 1.4 * a_head, -3.4 * side * a_head, 19.2 * side * a_head)

        # Actively depress the OPPOSITE shoulder so user clearly sees shoulder staying down
        if side < 0.0:
            # Tilting left: depress right clavicle (+roll_z lowers right shoulder)
            _add_delta(d, "clavicle_r", 0.0, 0.0, +5.4 * a_dep)
            _add_delta(d, "clavicle_l", 0.0, 0.0, -1.4 * a_dep)
        else:
            # Tilting right: depress left clavicle (-roll_z lowers left shoulder)
            _add_delta(d, "clavicle_l", 0.0, 0.0, -5.4 * a_dep)
            _add_delta(d, "clavicle_r", 0.0, 0.0, +1.4 * a_dep)

    # Subtle curved 3D arc ribbon hovering cleanly above head showing tilt direction
    if step_phase in ("left", "right"):
        # -roll_z tilts crown toward +X (left); +roll_z tilts crown toward -X (right)
        dir_x = +1.0 if step_phase == "left" else -1.0
        arc_pts: list[tuple[float, float, float]] = []
        segs = 16
        for i in range(segs + 1):
            u = i / segs
            ang = lerp(math.pi * 0.52, math.pi * 0.52 - dir_x * 0.56, u)
            x = 0.22 * math.cos(ang)
            y = 1.215 + 0.215 * math.sin(ang)
            z = 0.075 + 0.014 * math.sin(u * math.pi)
            arc_pts.append((x, y, z))
        ribbon_alpha = 0.40 + 0.44 * clamp(a_neck)
        frame.ribbons.append(
            RibbonSpec(
                kind="arc",
                points=arc_pts,
                radius=0.0085,
                alpha=ribbon_alpha,
                arrow_head=True,
            )
        )

    frame.muscle_glow["M_Muscle_upperBack"] = clamp(0.24 + 0.66 * glow_intensity)
    frame.muscle_glow["M_Muscle_sideDelts"] = clamp(0.14 + 0.38 * glow_intensity)
    return frame


# ---------------------------------------------------------------------------
# 11. ex_chin_tuck — 收下巴天鹅颈 (hold, release)
# ---------------------------------------------------------------------------
def ex_chin_tuck(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.98, 1.22, 0.36),
        target=(0.0, 1.18, 0.05),
        fov_deg=30.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    if step_phase == "hold":
        a = stretch_melt(p, ant=0.06, drive=0.42, melt=0.18)
        a_spine = stretch_melt(lag_p(p, 0.03), ant=0.05, drive=0.44, melt=0.16)
    else:
        # Smooth controlled release from retracted swan-neck back to soft neutral desk posture
        a = (1.0 - smootherstep(p)) * 0.94 + 0.04 * math.sin(p * math.pi)
        a_spine = (1.0 - smootherstep(lag_p(p, 0.04))) * 0.94

    # Neutral resting baseline shows realistic mild desk forward-head (+8.0° neck, -6.5° head)
    # Retracting pulls neck_01 straight BACK (-14.5°) while head counter-nods (+20.5°)
    # compensating spine_02/03 (-6.6°) + neck_01 (-14.5°) so gaze stays strictly horizontal!
    neck_pitch = lerp(+8.0, -14.5, a)
    head_pitch = lerp(-6.5, +20.5, a)

    _add_delta(d, "spine_02", -2.0 * a_spine, 0.0, 0.0)
    _add_delta(d, "spine_03", -4.6 * a_spine, 0.0, 0.0)
    _add_delta(d, "neck_01", neck_pitch, 0.0, 0.0)
    _add_delta(d, "head", head_pitch, 0.0, 0.0)

    # Gentle scapular glide back and down (+yaw_y retracts left, -yaw_y retracts right)
    _add_delta(d, "clavicle_l", 0.0, +4.0 * a_spine, -2.6 * a_spine)
    _add_delta(d, "clavicle_r", 0.0, -4.0 * a_spine, +2.6 * a_spine)

    # Subtle horizontal 3D arrow ribbon clearly in front of chin with clean air gap pointing back (-Z)
    if step_phase == "hold" or a > 0.25:
        pts: list[tuple[float, float, float]] = []
        z_start = 0.310
        z_end = 0.195
        for i in range(13):
            u = i / 12
            z = lerp(z_start, z_end, u)
            y = 1.185 + 0.004 * math.sin(u * math.pi)
            pts.append((0.145, y, z))
        alpha = 0.34 + 0.48 * clamp(a) if step_phase == "hold" else 0.35 * clamp(a)
        frame.ribbons.append(
            RibbonSpec(
                kind="arc",
                points=pts,
                radius=0.0075,
                alpha=alpha,
                arrow_head=True,
            )
        )

    frame.muscle_glow["M_Muscle_upperBack"] = clamp(0.22 + 0.72 * clamp(a))
    return frame


# ---------------------------------------------------------------------------
# 12. ex_shoulder_roll — 双肩画圈绕环 (circle_cw, circle_ccw)
# ---------------------------------------------------------------------------
def ex_shoulder_roll(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    # Arms hang freely at sides so shoulders orbit cleanly with zero hand-on-thigh pinning
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.24, 1.13, 1.58),
        target=(0.0, 1.03, 0.06),
        fov_deg=32.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    # Continuous full circular scapular orbit split across the 2 phases:
    # circle_cw  (向前向上绕环): forward (+Z, theta=0) -> high up (+Y, theta=pi/2) -> upper-back
    # circle_ccw (向后向下打开): back retraction (-Z, theta=pi) -> deep melt down (-Y, theta=3pi/2) -> neutral
    if step_phase == "circle_cw":
        # Weighted uphill sweep (slight resistance near the peak)
        u = lerp(p, ease_in_out_sine(p), 0.32)
        theta = lerp(-0.12 * math.pi, 0.96 * math.pi, u)
        theta += 0.14 * math.sin(theta)
    else:
        # Freer chest-opening back-and-down release sweep
        u = lerp(p, ease_in_out_sine(p), 0.28)
        theta = lerp(0.96 * math.pi, 1.88 * math.pi, u)
        theta -= 0.10 * math.sin(theta - math.pi)

    fwd = math.cos(theta)   # +1 = forward protraction, -1 = backward retraction
    elev = math.sin(theta)  # +1 = elevated up, -1 = depressed down

    # Clavicle full 3D orbital excursion (~35% richer amplitude for unmistakable readability):
    # Left clavicle:  -yaw_y = forward, +yaw_y = back; +roll_z = up, -roll_z = down
    # Right clavicle: +yaw_y = forward, -yaw_y = back; -roll_z = up, +roll_z = down
    yaw_mag = 14.5 * fwd
    roll_mag = 15.0 * elev
    pitch_mag = -2.5 * elev

    _add_delta(d, "clavicle_l", pitch_mag, -yaw_mag, +roll_mag)
    _add_delta(d, "clavicle_r", pitch_mag, +yaw_mag, -roll_mag)

    # Organic thoracic coupling: chest opens vividly on back-down half, softens on forward half
    chest_open = max(0.0, -fwd)
    chest_round = max(0.0, fwd)
    _add_delta(d, "spine_02", -4.4 * chest_open + 2.0 * chest_round, 0.0, 0.0)
    _add_delta(d, "spine_03", -5.8 * chest_open + 2.6 * chest_round, 0.0, 0.0)
    # Keep head calm and poised above moving shoulders
    _add_delta(d, "neck_01", 2.4 * chest_open - 1.1 * chest_round, 0.0, 0.0)

    # Arms hang relaxed OUTSIDE torso & chair seat, following shoulder orbit smoothly
    _apply_cleared_hanging_arms(
        frame,
        hand_y_offset=0.048 * elev,
        hand_z_offset=0.042 * fwd,
        extra_x=0.014 * max(0.0, -elev),
    )

    frame.breath_expand = clamp(0.25 + 0.35 * max(0.0, elev) + 0.25 * chest_open)

    # Two crisp translucent 3D orbital ribbons hovering cleanly OUTSIDE both shoulders
    # (angled gently outward so circles read clearly from the front camera with 0mm arm clipping)
    for sgn in (+1.0, -1.0):
        orbit_pts: list[tuple[float, float, float]] = []
        segs = 22
        arc_span = 1.65 * math.pi
        start_a = theta - arc_span
        for i in range(segs + 1):
            ang = lerp(start_a, theta, i / segs)
            ca, sa = math.cos(ang), math.sin(ang)
            x = sgn * (0.378 + 0.034 * ca)
            y = 1.078 + 0.092 * sa
            z = 0.064 + 0.080 * ca
            orbit_pts.append((x, y, z))
        frame.ribbons.append(
            RibbonSpec(
                kind="orbit",
                points=orbit_pts,
                radius=0.0082,
                alpha=0.72,
                arrow_head=True,
            )
        )

    # Dynamic deltoid & upper-back glow tracking the active half of the circle
    frame.muscle_glow["M_Muscle_upperBack"] = clamp(0.32 + 0.56 * (0.55 * max(0.0, elev) + 0.65 * chest_open))
    frame.muscle_glow["M_Muscle_frontDelts"] = clamp(0.18 + 0.62 * max(0.0, fwd * 0.65 + elev * 0.55))
    frame.muscle_glow["M_Muscle_rearDelts"] = clamp(0.18 + 0.68 * chest_open)
    return frame


# ---------------------------------------------------------------------------
# 13. ex_shoulder_shrug — 耸肩蓄力泄压 (up, down)
# ---------------------------------------------------------------------------
def ex_shoulder_shrug(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.18, 1.15, 1.48),
        target=(0.0, 1.07, 0.06),
        fov_deg=32.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    if step_phase == "up":
        a = pump_drive(p, ant=0.08, drive=0.45, surge=0.16)
        elev_deg = 20.0 * a
        inhale = clamp(a)
        glow_peak = clamp(0.28 + 0.68 * a)
    else:
        # Weighted gravity drop -> bottom elastic rebound -> long deep depressed sigh (-4.5 deg)
        drop = gravity_drop_rebound(p)
        elev_deg = lerp(20.0, -4.5, clamp(drop / 1.10, 0.0, 1.08))
        inhale = clamp(1.0 - drop * 1.05)
        glow_peak = clamp(0.14 + 0.58 * max(0.0, 1.0 - drop * 1.15))

    # Hike clavicles high toward ears in `up`, depress deeply in `down`
    _add_delta(d, "clavicle_l", -1.8 * inhale, -2.6 * inhale, +elev_deg)
    _add_delta(d, "clavicle_r", -1.8 * inhale, +2.6 * inhale, -elev_deg)

    # Subtle inhale ribcage lift while keeping head tall & calm (no poking forward!)
    _add_delta(d, "spine_02", -2.2 * inhale, 0.0, 0.0)
    _add_delta(d, "spine_03", -3.0 * inhale, 0.0, 0.0)
    _add_delta(d, "neck_01", +1.4 * inhale, 0.0, 0.0)
    _add_delta(d, "head", +1.0 * inhale, 0.0, 0.0)

    # Arms hang heavy and loose OUTSIDE torso & chair seat, rising/dropping naturally with shrug
    shrug_u = elev_deg / 23.0
    _apply_cleared_hanging_arms(
        frame,
        hand_y_offset=0.052 * shrug_u,
        hand_z_offset=0.0,
        extra_x=0.010 * max(0.0, -shrug_u),
    )

    frame.breath_expand = clamp(0.70 * inhale)

    # Directional vertical ribbons outside shoulders (upward arrows in `up`, releasing downward in `down`)
    if step_phase == "up":
        alpha = 0.35 + 0.45 * inhale
        for sgn in (+1.0, -1.0):
            pts = [
                (sgn * (0.315 + 0.012 * math.sin(i / 10 * math.pi)), lerp(1.03, 1.175, i / 10), 0.068)
                for i in range(11)
            ]
            frame.ribbons.append(
                RibbonSpec(kind="arc", points=pts, radius=0.008, alpha=alpha, arrow_head=True)
            )
    elif p < 0.72:
        fade = 1.0 - smoothstep(clamp((p - 0.35) / 0.37))
        alpha = 0.65 * fade
        if alpha > 0.08:
            for sgn in (+1.0, -1.0):
                pts = [
                    (sgn * (0.315 + 0.012 * math.sin(i / 10 * math.pi)), lerp(1.17, 1.01, i / 10), 0.068)
                    for i in range(11)
                ]
                frame.ribbons.append(
                    RibbonSpec(kind="arc", points=pts, radius=0.008, alpha=alpha, arrow_head=True)
                )

    frame.muscle_glow["M_Muscle_upperBack"] = glow_peak
    frame.muscle_glow["M_Muscle_sideDelts"] = clamp(glow_peak * 0.78)
    return frame


# ---------------------------------------------------------------------------
# 14. ex_wrist_shake — 腕绕环与抖手 (circle_cw, shake)
# ---------------------------------------------------------------------------
def ex_wrist_shake(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.0, 1.03, 1.32),
        target=(0.0, 0.91, 0.42),
        fov_deg=33.0,
    )
    frame.show_chair = False
    p = clamp(step_progress)
    d = frame.bone_deltas

    # Slight relaxed forward posture & open elbows framing both forearms cleanly
    _add_delta(d, "spine_03", -1.5, 0.0, 0.0)
    _add_delta(d, "clavicle_l", 0.0, -3.0, -2.0)
    _add_delta(d, "clavicle_r", 0.0, +3.0, +2.0)

    if step_phase == "circle_cw":
        # 2 weighted organic wrist orbits across the 5s phase
        theta = weighted_orbit(p, turns=2.0, drag_phase=0.45, drag_amp=0.14)
        st = math.sin(theta)
        ct = math.cos(theta)

        # Subtle connected forearm micro-orbit with clean spacing between hands
        recoil_y = 0.008 * st
        recoil_x = 0.007 * ct
        frame.ik_targets["left_hand"] = IKTarget(
            pos=(+0.185 + recoil_x, 0.91 + recoil_y, 0.44),
            pole=(+0.52, -0.55, -0.28),
            weight=1.0,
        )
        frame.ik_targets["right_hand"] = IKTarget(
            pos=(-0.185 - recoil_x, 0.91 + recoil_y, 0.44),
            pole=(-0.52, -0.55, -0.28),
            weight=1.0,
        )

        # Soft semi-curled loose fists orbiting cleanly around wrists
        apply_hand_curl(d, "l", curl=0.62, spread=0.02, thumb_curl=0.52)
        apply_hand_curl(d, "r", curl=0.62, spread=0.02, thumb_curl=0.52)

        _add_delta(d, "hand_l", -8.0 + 26.0 * st, +22.0 * ct, +12.0 * math.sin(theta + 0.5))
        _add_delta(d, "hand_r", -8.0 + 26.0 * st, -22.0 * ct, -12.0 * math.sin(theta + 0.5))

        # Crisp 3D wrist orbit ribbons hovering cleanly IN FRONT OF & AROUND each hand (0mm clipping!)
        for sgn in (+1.0, -1.0):
            pts: list[tuple[float, float, float]] = []
            segs = 20
            start_a = theta - 1.55 * math.pi
            for i in range(segs + 1):
                ang = lerp(start_a, theta, i / segs)
                ox = sgn * (0.212 + 0.082 * math.cos(ang))
                oy = 0.915 + 0.082 * math.sin(ang)
                oz = 0.610 + 0.010 * math.sin(ang * 2.0)
                pts.append((ox, oy, oz))
            frame.ribbons.append(
                RibbonSpec(kind="orbit", points=pts, radius=0.0065, alpha=0.72, arrow_head=True)
            )

        frame.muscle_glow["M_Muscle_forearms"] = clamp(0.45 + 0.35 * abs(st))
    else:
        # `shake`: lively ~3.5 Hz damped whippy wrist oscillation + loose staggered open fingers
        env = smoothstep(clamp(p / 0.10)) * smoothstep(clamp((1.0 - p) / 0.12))
        if not is_live:
            env = max(env, 0.92)
        # 5.0s * 3.5 Hz = 17.5 cycles -> silky smooth whippy flicks
        phase_l = p * 5.0 * 3.5 * 2.0 * math.pi
        phase_r = phase_l + 0.58  # Subtle human bilateral phase offset

        wl1, wl2 = math.sin(phase_l), math.cos(phase_l * 0.85 + 0.3)
        wr1, wr2 = math.sin(phase_r), math.cos(phase_r * 0.85 + 0.3)

        # Slightly wider separation + gentle outward yaw ensures open shaking fingertips never touch!
        frame.ik_targets["left_hand"] = IKTarget(
            pos=(+0.205 + 0.007 * env * wl2, 0.91 - 0.012 * env * math.sin(phase_l - 0.8), 0.44),
            pole=(+0.55, -0.55, -0.28),
            weight=1.0,
        )
        frame.ik_targets["right_hand"] = IKTarget(
            pos=(-0.205 - 0.007 * env * wr2, 0.91 - 0.012 * env * math.sin(phase_r - 0.8), 0.44),
            pole=(-0.55, -0.55, -0.28),
            weight=1.0,
        )

        # Loose open relaxed fingers with staggered whippy wave per finger
        apply_hand_curl(d, "l", curl=0.14, spread=0.22, thumb_curl=0.10)
        apply_hand_curl(d, "r", curl=0.14, spread=0.22, thumb_curl=0.10)

        finger_names = ("index", "middle", "ring", "pinky")
        for idx, fname in enumerate(finger_names):
            wave_l = math.sin(phase_l - 0.45 - idx * 0.32) * env
            wave_r = math.sin(phase_r - 0.45 - idx * 0.32) * env
            for seg, amp in ((1, 10.0), (2, 14.0), (3, 12.0)):
                _add_delta(d, f"{fname}_0{seg}_l", amp * wave_l, 0.0, -4.0 * wave_l)
                _add_delta(d, f"{fname}_0{seg}_r", amp * wave_r, 0.0, +4.0 * wave_r)

        _add_delta(
            d,
            "hand_l",
            -12.0 + 28.0 * env * wl1,
            +16.0 + 12.0 * env * wl2,
            +20.0 * env * math.sin(phase_l - 0.55),
        )
        _add_delta(
            d,
            "hand_r",
            -12.0 + 28.0 * env * wr1,
            -16.0 - 12.0 * env * wr2,
            -20.0 * env * math.sin(phase_r - 0.55),
        )

        # Subtle lively wave ribbons flanking cleanly outside both shaking hands
        for sgn, ph in ((+1.0, phase_l), (-1.0, phase_r)):
            pts: list[tuple[float, float, float]] = []
            for i in range(15):
                u = i / 14
                wx = sgn * (0.295 + 0.016 * math.sin(u * math.pi * 2.5 + ph * 0.5))
                wy = lerp(0.84, 0.97, u)
                wz = 0.50 + 0.012 * math.cos(u * math.pi * 2.0 + ph * 0.5)
                pts.append((wx, wy, wz))
            frame.ribbons.append(
                RibbonSpec(
                    kind="wave",
                    points=pts,
                    radius=0.006,
                    alpha=0.58 * max(0.35, env),
                    arrow_head=False,
                )
            )

        frame.muscle_glow["M_Muscle_forearms"] = clamp(0.42 + 0.42 * env * (0.5 + 0.5 * abs(wl1)))

    return frame


# ---------------------------------------------------------------------------
# 15. ex_finger_spread — 握拳弹指手泵 (close, open)
# ---------------------------------------------------------------------------
def ex_finger_spread(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.0, 0.99, 1.30),
        target=(0.0, 0.93, 0.43),
        fov_deg=32.0,
    )
    frame.show_chair = False
    p = clamp(step_progress)
    d = frame.bone_deltas

    _add_delta(d, "spine_03", -1.2, 0.0, 0.0)
    _add_delta(d, "clavicle_l", 0.0, -3.5, -2.0)
    _add_delta(d, "clavicle_r", 0.0, +3.5, +2.0)

    if step_phase == "close":
        c_curve = pump_drive(p, ant=0.07, drive=0.38, surge=0.14)
        clench = clamp(c_curve)
        curl = lerp(0.10, 0.95, clench)
        spread = lerp(0.35, 0.0, smootherstep(clamp(p / 0.28)))
        thumb_curl = lerp(0.08, 0.85, clench)
        hand_x = lerp(0.118, 0.106, clench)
        hand_y = lerp(0.870, 0.866, clench)
        wrist_pitch = lerp(-50.0, -38.0, clench)
        palm_yaw = lerp(54.0, 46.0, clench)
        palm_roll = lerp(16.0, 10.0, clench)
        glow = clamp(0.36 + 0.56 * clench)
    else:
        # `open`: energetic burst wide open with all 10 fingers fanned upward & centered!
        o_curve = stretch_melt(p, ant=0.06, drive=0.32, melt=0.16)
        splay = clamp(o_curve)
        curl = lerp(0.95, 0.0, splay)
        spread = lerp(0.0, 1.0, splay)
        thumb_curl = lerp(0.85, 0.0, splay)
        hand_x = lerp(0.106, 0.118, splay)
        hand_y = lerp(0.866, 0.872, splay)
        wrist_pitch = lerp(-38.0, -54.0, splay)
        palm_yaw = lerp(46.0, 56.0, splay)
        palm_roll = lerp(10.0, 18.0, splay)
        glow = clamp(0.34 + 0.58 * splay)

    frame.ik_targets["left_hand"] = IKTarget(
        pos=(+hand_x, hand_y, 0.43),
        pole=(+0.36, -0.68, -0.25),
        weight=1.0,
    )
    frame.ik_targets["right_hand"] = IKTarget(
        pos=(-hand_x, hand_y, 0.43),
        pole=(-0.36, -0.68, -0.25),
        weight=1.0,
    )

    # Extrinsic X->Y->Z: pitch fingers high UP (-54°), yaw palms forward (+56°/-56°),
    # slight inward roll (+18°/-18°) so all 10 splayed fingers stay huge inside BOTH 16:10 & 1:1 thumbs!
    _add_delta(d, "hand_l", wrist_pitch, +palm_yaw, +palm_roll)
    _add_delta(d, "hand_r", wrist_pitch, -palm_yaw, -palm_roll)

    apply_hand_curl(d, "l", curl=curl, spread=spread, thumb_curl=thumb_curl)
    apply_hand_curl(d, "r", curl=curl, spread=spread, thumb_curl=thumb_curl)

    # Subtle radial splay arcs framing cleanly OUTSIDE both open hands (0mm finger clipping!)
    if step_phase == "open" and spread > 0.25:
        alpha = 0.28 + 0.46 * spread
        for sgn in (+1.0, -1.0):
            pts = _arc_points(
                center=(sgn * (hand_x + 0.084), hand_y + 0.098, 0.515),
                rx=0.092,
                ry=0.082,
                rz=0.008,
                start_rad=math.pi * (0.28 if sgn > 0 else 0.72),
                end_rad=math.pi * (0.04 if sgn > 0 else 0.96),
                plane="xy",
                segments=12,
            )
            frame.ribbons.append(
                RibbonSpec(kind="arc", points=pts, radius=0.006, alpha=alpha, arrow_head=True)
            )

    frame.muscle_glow["M_Muscle_forearms"] = glow
    return frame


# ---------------------------------------------------------------------------
# 16. ex_overhead_reach — 双臂擎天伸懒腰 (up, left, right, down)
# ---------------------------------------------------------------------------
def ex_overhead_reach(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=True, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(0.20, 1.18, 2.84),
        target=(0.0, 1.16, 0.06),
        fov_deg=37.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    # Helper computing anatomically reachable, head-clearing overhead wrist positions along
    # the tilted shoulder frame (arm length L1+L2 = 0.548m; reach 0.478m -> 0mm IK error & 0mm head clip!)
    def _overhead_wrists(bend_val: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        tilt = math.radians(24.0 * bend_val)
        ux, uy = math.sin(tilt), math.cos(tilt)  # spine-aligned up vector
        lx, ly = math.cos(tilt), -math.sin(tilt)  # spine-aligned left vector
        mid_x = 0.145 * bend_val
        mid_y = 1.078 - 0.028 * (bend_val * bend_val)
        cx = mid_x + 0.478 * ux
        cy = mid_y + 0.478 * uy
        half_sep = 0.165
        lh = (cx + half_sep * lx, cy + half_sep * ly, 0.095)
        rh = (cx - half_sep * lx, cy - half_sep * ly, 0.095)
        return lh, rh

    # bend: +1.0 = Character LEFT (+X, -roll_z); -1.0 = Character RIGHT (-X, +roll_z)
    bend_s1 = 0.0
    bend_s2 = 0.0
    bend_s3 = 0.0
    bend_hand = 0.0

    if step_phase == "up":
        u = stretch_melt(p, ant=0.06, drive=0.52, melt=0.18)
        lift = clamp(u)
        ov_l, ov_r = _overhead_wrists(0.0)
        # Smooth wide front-side sweeping arc from flat thigh rest up to overhead
        arc_out = math.sin(lift * math.pi)
        lh_pos = (
            lerp(THIGH_REST_HAND_POS_L[0], ov_l[0], lift) + 0.19 * arc_out,
            lerp(THIGH_REST_HAND_POS_L[1], ov_l[1], smootherstep(lift)),
            lerp(THIGH_REST_HAND_POS_L[2], ov_l[2], lift) + 0.14 * arc_out,
        )
        rh_pos = (
            lerp(THIGH_REST_HAND_POS_R[0], ov_r[0], lift) - 0.19 * arc_out,
            lerp(THIGH_REST_HAND_POS_R[1], ov_r[1], smootherstep(lift)),
            lerp(THIGH_REST_HAND_POS_R[2], ov_r[2], lift) + 0.14 * arc_out,
        )
        elbow_pole_l = (
            lerp(THIGH_REST_HAND_POLE_L[0], 0.86, lift),
            lerp(THIGH_REST_HAND_POLE_L[1], 0.16, lift),
            lerp(THIGH_REST_HAND_POLE_L[2], 0.48, lift),
        )
        elbow_pole_r = (
            lerp(THIGH_REST_HAND_POLE_R[0], -0.86, lift),
            lerp(THIGH_REST_HAND_POLE_R[1], 0.16, lift),
            lerp(THIGH_REST_HAND_POLE_R[2], 0.48, lift),
        )
        reach_extend = lift
        glow_lats = clamp(0.24 + 0.62 * lift)
        glow_obl = clamp(0.15 + 0.35 * lift)
        glow_delts = clamp(0.25 + 0.62 * lift)

        # Upward stretch ribbons framing cleanly OUTSIDE the sweeping arms across the entire lift
        for sgn in (+1.0, -1.0):
            pts = [
                (sgn * 0.435, lerp(1.28, 1.62, i / 12), 0.12)
                for i in range(13)
            ]
            frame.ribbons.append(
                RibbonSpec(kind="arc", points=pts, radius=0.0085, alpha=0.25 + 0.45 * lift, arrow_head=True)
            )

    elif step_phase == "left":
        # Graceful seated C-curve side bend toward Character LEFT (+X, -roll_z) with spine wave lag
        bend_s1 = stretch_melt(p, ant=0.06, drive=0.45, melt=0.18)
        bend_s2 = stretch_melt(lag_p(p, 0.04), ant=0.06, drive=0.47, melt=0.18)
        bend_s3 = stretch_melt(lag_p(p, 0.08), ant=0.06, drive=0.50, melt=0.17)
        bend_hand = 0.35 * bend_s1 + 0.35 * bend_s2 + 0.30 * bend_s3
        reach_extend = 1.0

        lh_pos, rh_pos = _overhead_wrists(bend_hand)
        elbow_pole_l = (+0.88, 0.14, 0.46)
        elbow_pole_r = (-0.78, 0.26, 0.56)
        glow_lats = clamp(0.45 + 0.45 * clamp(bend_s2))
        glow_obl = clamp(0.30 + 0.62 * clamp(bend_s2))
        glow_delts = clamp(0.42 + 0.38 * clamp(bend_s2))

        # Curved side-bend arc ribbon hovering cleanly ABOVE fingertips pointing toward +X (left)
        arc_pts: list[tuple[float, float, float]] = []
        for i in range(15):
            u = i / 14
            ang = lerp(math.pi * 0.55, math.pi * 0.30, u)
            arc_pts.append((0.62 * math.cos(ang), 1.18 + 0.62 * math.sin(ang), 0.12))
        frame.ribbons.append(
            RibbonSpec(kind="arc", points=arc_pts, radius=0.009, alpha=0.35 + 0.42 * clamp(bend_s2), arrow_head=True)
        )

    elif step_phase == "right":
        # Smooth continuous C-curve side bend toward Character RIGHT (-X, +roll_z).
        # If transitioning live from `left`, sweep gracefully from +left through center to -right.
        if prev_phase == "left" and is_live:
            b1 = lerp(+0.88, -1.0, smootherstep(clamp(p / 0.72)))
            b2 = lerp(+0.88, -1.0, smootherstep(clamp(lag_p(p, 0.04) / 0.75)))
            b3 = lerp(+0.88, -1.0, smootherstep(clamp(lag_p(p, 0.08) / 0.78)))
            tail = smoothstep(clamp((p - 0.72) / 0.28))
            bend_s1 = b1 - 0.05 * tail
            bend_s2 = b2 - 0.05 * tail
            bend_s3 = b3 - 0.05 * tail
        else:
            bend_s1 = -stretch_melt(p, ant=0.06, drive=0.45, melt=0.18)
            bend_s2 = -stretch_melt(lag_p(p, 0.04), ant=0.06, drive=0.47, melt=0.18)
            bend_s3 = -stretch_melt(lag_p(p, 0.08), ant=0.06, drive=0.50, melt=0.17)

        bend_hand = 0.35 * bend_s1 + 0.35 * bend_s2 + 0.30 * bend_s3
        reach_extend = 1.0

        lh_pos, rh_pos = _overhead_wrists(bend_hand)
        elbow_pole_l = (+0.78, 0.26, 0.56)
        elbow_pole_r = (-0.88, 0.14, 0.46)
        mag = clamp(abs(bend_s2))
        glow_lats = clamp(0.45 + 0.45 * mag)
        glow_obl = clamp(0.30 + 0.62 * mag)
        glow_delts = clamp(0.42 + 0.38 * mag)

        # Curved side-bend arc ribbon hovering cleanly ABOVE fingertips pointing toward -X (right)
        arc_pts = []
        for i in range(15):
            u = i / 14
            ang = lerp(math.pi * 0.45, math.pi * 0.70, u)
            arc_pts.append((0.62 * math.cos(ang), 1.18 + 0.62 * math.sin(ang), 0.12))
        frame.ribbons.append(
            RibbonSpec(kind="arc", points=arc_pts, radius=0.009, alpha=0.35 + 0.42 * mag, arrow_head=True)
        )

    else:
        # `down`: sweeping relaxed exhale arc lowering arms smoothly back to flat thigh rest
        unwind = 1.0 - smootherstep(clamp(p / 0.32))
        if prev_phase == "right" and is_live:
            bend_s1 = -0.88 * unwind
            bend_s2 = -0.88 * unwind
            bend_s3 = -0.88 * unwind
        elif prev_phase == "left" and is_live:
            bend_s1 = +0.88 * unwind
            bend_s2 = +0.88 * unwind
            bend_s3 = +0.88 * unwind
        bend_hand = bend_s2

        drop = smootherstep(p)
        lift = 1.0 - drop
        arc_out = math.sin(drop * math.pi)
        ov_l, ov_r = _overhead_wrists(bend_hand)
        lh_pos = (
            lerp(ov_l[0], THIGH_REST_HAND_POS_L[0], drop) + 0.22 * arc_out,
            lerp(ov_l[1], THIGH_REST_HAND_POS_L[1], drop),
            lerp(ov_l[2], THIGH_REST_HAND_POS_L[2], drop) + 0.14 * arc_out,
        )
        rh_pos = (
            lerp(ov_r[0], THIGH_REST_HAND_POS_R[0], drop) - 0.22 * arc_out,
            lerp(ov_r[1], THIGH_REST_HAND_POS_R[1], drop),
            lerp(ov_r[2], THIGH_REST_HAND_POS_R[2], drop) + 0.14 * arc_out,
        )
        elbow_pole_l = (
            lerp(0.86, THIGH_REST_HAND_POLE_L[0], drop),
            lerp(0.16, THIGH_REST_HAND_POLE_L[1], drop),
            lerp(0.48, THIGH_REST_HAND_POLE_L[2], drop),
        )
        elbow_pole_r = (
            lerp(-0.86, THIGH_REST_HAND_POLE_R[0], drop),
            lerp(0.16, THIGH_REST_HAND_POLE_R[1], drop),
            lerp(0.48, THIGH_REST_HAND_POLE_R[2], drop),
        )
        reach_extend = lift
        glow_lats = clamp(0.14 + 0.48 * lift)
        glow_obl = clamp(0.10 + 0.32 * lift)
        glow_delts = clamp(0.12 + 0.45 * lift)

    # Apply multi-segment spine elongation + lateral C-curve (-roll_z leans Character LEFT/+X)
    _add_delta(d, "spine_01", -2.0 * reach_extend, 0.0, -6.0 * bend_s1)
    _add_delta(d, "spine_02", -3.0 * reach_extend, 0.0, -8.5 * bend_s2)
    _add_delta(d, "spine_03", -3.4 * reach_extend, 0.0, -9.5 * bend_s3)
    _add_delta(d, "neck_01", -1.4 * reach_extend, 0.0, -3.5 * bend_s3)
    _add_delta(d, "head", -2.2 * reach_extend, 0.0, -3.0 * bend_s3)

    # Elevate clavicles smoothly as arms go overhead (depress softly at end of `down`)
    clav_elev = lerp(-2.0, 12.0, reach_extend)
    _add_delta(d, "clavicle_l", 0.0, 0.0, +clav_elev)
    _add_delta(d, "clavicle_r", 0.0, 0.0, -clav_elev)

    frame.ik_targets["left_hand"] = IKTarget(pos=lh_pos, pole=elbow_pole_l, weight=1.0)
    frame.ik_targets["right_hand"] = IKTarget(pos=rh_pos, pole=elbow_pole_r, weight=1.0)

    # Blend wrist cleanly from flat-on-thigh at bottom (reach_extend=0) to open overhead palms
    rest_w = 1.0 - smoothstep(clamp(reach_extend / 0.45))
    d["hand_l"] = (
        THIGH_REST_HAND_DELTA_L[0] * rest_w,
        THIGH_REST_HAND_DELTA_L[1] * rest_w,
        THIGH_REST_HAND_DELTA_L[2] * rest_w,
    )
    d["hand_r"] = (
        THIGH_REST_HAND_DELTA_R[0] * rest_w,
        THIGH_REST_HAND_DELTA_R[1] * rest_w,
        THIGH_REST_HAND_DELTA_R[2] * rest_w,
    )

    # Softly open upward palms overhead transitioning to relaxed fingers on thighs
    finger_curl = lerp(0.14, 0.16, reach_extend)
    apply_hand_curl(d, "l", curl=finger_curl, spread=0.14 * reach_extend, thumb_curl=0.14)
    apply_hand_curl(d, "r", curl=finger_curl, spread=0.14 * reach_extend, thumb_curl=0.14)

    frame.breath_expand = clamp(0.65 * reach_extend)
    frame.muscle_glow["M_Muscle_lats"] = glow_lats
    frame.muscle_glow["M_Muscle_obliques"] = glow_obl
    frame.muscle_glow["M_Muscle_frontDelts"] = glow_delts
    return frame


# ---------------------------------------------------------------------------
# 17. ex_belly_breath — 4-2-6 腹式呼吸 (inhale, hold, exhale)
# ---------------------------------------------------------------------------
def ex_belly_breath(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=False)
    frame.camera = CameraSpec(
        eye=(1.44, 1.04, 1.38),
        target=(0.0, 0.94, 0.12),
        fov_deg=34.0,
    )
    p = clamp(step_progress)
    d = frame.bone_deltas

    # Calm diaphragmatic breath envelope (0 = empty/exhaled, 1 = full abdominal expansion)
    if step_phase == "inhale":
        b = ease_in_out_sine(p)
        shoulder_drop = 0.0
    elif step_phase == "hold":
        # Serene full pause with tiny living buoyant micro-shimmer
        b = 1.0 + 0.025 * math.sin(p * math.pi)
        shoulder_drop = 0.05 * smoothstep(p)
    else:
        # Long 6-second melting exhale releasing shoulders downward
        b = 1.0 - ease_in_out_sine(p)
        shoulder_drop = smoothstep(p)

    b_clamped = clamp(b)
    frame.breath_expand = b_clamped

    # Keep shoulders calm & low! Spine elongates subtly with diaphragmatic breath
    _add_delta(d, "spine_01", -1.4 * b_clamped, 0.0, 0.0)
    _add_delta(d, "spine_02", -2.2 * b_clamped, 0.0, 0.0)
    _add_delta(d, "spine_03", -1.6 * b_clamped, 0.0, 0.0)
    # Explicitly soften shoulders downward during exhale (zero shrugging on inhale!)
    _add_delta(d, "clavicle_l", 0.0, 0.0, -1.5 - 3.6 * shoulder_drop)
    _add_delta(d, "clavicle_r", 0.0, 0.0, +1.5 + 3.6 * shoulder_drop)
    _add_delta(d, "neck_01", +0.8 * shoulder_drop, 0.0, 0.0)
    _add_delta(d, "head", +1.2 * shoulder_drop, 0.0, 0.0)

    # Right hand rests calmly & flatly ON FRONT OF upper chest (stays still — diaphragmatic cue!)
    # Left hand rests gently & flatly ON FRONT OF belly (moves cleanly forward +0.036m in +Z on inhale!)
    # Calibrated palms parallel to torso front wall (palm normal ~ -Z) with 0mm torso penetration.
    frame.ik_targets["right_hand"] = IKTarget(
        pos=(-0.105, 0.960, 0.264 + 0.012 * b_clamped),
        pole=(-0.78, -0.35, -0.30),
        weight=1.0,
    )
    frame.ik_targets["left_hand"] = IKTarget(
        pos=(+0.114, 0.812, 0.264 + 0.036 * b_clamped),
        pole=(+0.78, -0.38, -0.26),
        weight=1.0,
    )

    # Flat open resting palms parallel to chest & belly surface
    apply_hand_curl(d, "l", curl=0.08, spread=0.04, thumb_curl=0.08)
    apply_hand_curl(d, "r", curl=0.08, spread=0.04, thumb_curl=0.08)
    d["hand_l"] = (-6.0, -10.0, -22.0)
    d["hand_r"] = (-10.0, -10.0, +42.0)

    # Clean outward diaphragmatic breath wave arcs hovering cleanly in front of belly hand
    wave_z = 0.326 + 0.048 * b_clamped
    for layer_idx, (z_off, rad_scale, a_scale) in enumerate(((0.0, 1.0, 1.0), (0.042, 1.28, 0.52))):
        pts: list[tuple[float, float, float]] = []
        for i in range(17):
            u = i / 16
            ang = lerp(-0.72, +0.72, u)
            rad_y = (0.095 + 0.032 * b_clamped) * rad_scale
            rad_z = (0.045 + 0.025 * b_clamped) * rad_scale
            pts.append(
                (
                    0.06 + 0.02 * math.cos(ang),
                    0.755 + rad_y * math.sin(ang),
                    wave_z + z_off + rad_z * math.cos(ang),
                )
            )
        frame.ribbons.append(
            RibbonSpec(
                kind="wave",
                points=pts,
                radius=0.0082 if layer_idx == 0 else 0.0062,
                color_hex="#06B6D4",
                alpha=(0.30 + 0.50 * b_clamped) * a_scale,
                arrow_head=False,
            )
        )

    frame.muscle_glow["M_Muscle_abs"] = clamp(0.20 + 0.68 * b_clamped)
    frame.muscle_glow["M_Muscle_chest"] = clamp(0.12 + 0.28 * b_clamped)
    return frame


# ---------------------------------------------------------------------------
# 18. ex_eye_track — 追光点护眼操 (left, right, close)
# ---------------------------------------------------------------------------
def _eye_orb_left_pos(u: float) -> tuple[float, float, float]:
    """Smooth horizontal sweep cleanly inside the 3D vision viewport."""
    u_c = clamp(u)
    x = -0.43 * math.cos(u_c * math.pi)
    y = 1.18 + 0.055 * math.sin(u_c * 2.0 * math.pi)
    z = 0.55 + 0.04 * math.sin(u_c * math.pi)
    return (x, y, z)


def _eye_orb_infinity_pos(theta: float) -> tuple[float, float, float]:
    """Silky continuous figure-8 Lissajous ∞ loop staying 100% inside viewport."""
    x = 0.42 * math.sin(theta)
    y = 1.18 + 0.16 * math.sin(2.0 * theta)
    z = 0.55 + 0.07 * math.cos(theta)
    return (x, y, z)


def ex_eye_track(
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    frame = make_seated_base_frame(t, is_live, mirror_x=False, hands_on_thighs=True)
    frame.camera = CameraSpec(
        eye=(0.0, 1.18, 1.88),
        target=(0.0, 1.13, 0.0),
        fov_deg=36.0,
    )
    frame.show_chair = False
    p = clamp(step_progress)
    d = frame.bone_deltas

    # CRITICAL: Head & neck stay STRICTLY steady (zero shaking or bobbing!)
    # Only tranquil micro-breathing remains in spine_02/spine_03/clavicles.
    d["neck_01"] = (0.0, 0.0, 0.0)
    d["head"] = (0.0, 0.0, 0.0)
    if is_live:
        calm_br = math.sin(t * 1.25)
        d["spine_02"] = (-0.55 * calm_br, 0.0, 0.0)
        d["spine_03"] = (-0.70 * calm_br, 0.0, 0.0)
        d["clavicle_l"] = (0.0, 0.0, +0.55 * calm_br)
        d["clavicle_r"] = (0.0, 0.0, -0.55 * calm_br)

    if step_phase == "left":
        # 视线追光横移: golden 3D firefly orb sweeps smoothly horizontally with tapered comet trail
        orb = _eye_orb_left_pos(p)
        frame.orb_pos = orb
        frame.orb_glow = 1.0
        frame.scene_dim = 0.04

        trail_span = 0.34
        u_start = max(0.0, p - trail_span)
        u_end = max(u_start + 0.035, p)
        trail_pts = [
            _eye_orb_left_pos(lerp(u_start, u_end, i / 20))
            for i in range(21)
        ]
        frame.ribbons.append(
            RibbonSpec(
                kind="orb_trail",
                points=trail_pts,
                radius=0.0115,
                color_hex="#FBBF24",
                alpha=0.84,
                arrow_head=False,
            )
        )

    elif step_phase == "right":
        # 追光画∞字: silky continuous Lissajous figure-8 ∞ orbit with glowing trail
        theta = p * 2.0 * math.pi
        orb = _eye_orb_infinity_pos(theta)
        frame.orb_pos = orb
        frame.orb_glow = 1.0
        frame.scene_dim = 0.04

        trail_pts = [
            _eye_orb_infinity_pos(lerp(theta - 1.65, theta, i / 26))
            for i in range(27)
        ]
        frame.ribbons.append(
            RibbonSpec(
                kind="orb_trail",
                points=trail_pts,
                radius=0.0115,
                color_hex="#FBBF24",
                alpha=0.86,
                arrow_head=False,
            )
        )

    else:
        # `close` (轻闭眼蓄能): orb ascends & softly fades while twilight aura dims studio peacefully
        ease = smootherstep(p)
        frame.orb_pos = (0.0, 1.24 + 0.14 * ease, 0.52)
        frame.orb_glow = lerp(0.75, 0.15, ease)
        # Smooth twilight dim easing to 0.48 and holding peacefully
        dim_in = smootherstep(clamp(p / 0.42))
        dim_out = 1.0 - 0.18 * smootherstep(clamp((p - 0.85) / 0.15))
        frame.scene_dim = clamp(0.48 * dim_in * dim_out)
        # Gentle peaceful exhale relaxation in shoulders
        _add_delta(d, "clavicle_l", 0.0, 0.0, -1.8 * dim_in)
        _add_delta(d, "clavicle_r", 0.0, 0.0, +1.8 * dim_in)

    return frame


UPPER_CHOREO: dict[str, ChoreoFn] = {
    "ex_neck_tilt": ex_neck_tilt,
    "ex_chin_tuck": ex_chin_tuck,
    "ex_shoulder_roll": ex_shoulder_roll,
    "ex_shoulder_shrug": ex_shoulder_shrug,
    "ex_wrist_shake": ex_wrist_shake,
    "ex_finger_spread": ex_finger_spread,
    "ex_overhead_reach": ex_overhead_reach,
    "ex_belly_breath": ex_belly_breath,
    "ex_eye_track": ex_eye_track,
}
