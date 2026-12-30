"""2.5D expressive 菊花梨 choreography for the 9 Lower-Limb, Core & Spine exercises.

Exercises covered (exported in ``LOWER_CHIBI_CHOREO``):
  1. ex_ankle_pump      — 踝泵促循环 (up / down, 3/4-left profile)
  2. ex_heel_raise      — 坐姿提踵 (up / down, 3/4-left profile)
  3. ex_ankle_circle    — 脚踝画圈 (circle_cw / circle_ccw, 3/4-left profile)
  4. ex_leg_extend      — 直腿勾脚 (left / right, 3/4-left profile)
  5. ex_knee_march      — 坐姿踏步 (left / right, 3/4-left profile)
  6. ex_glute_squeeze   — 臀肌激活 (hold / release, 3/4-left profile)
  7. ex_chest_open      — W字扩胸 (open / close, front mirror)
  8. ex_seated_twist    — 脊柱扭转 (left / center / right / center, front mirror)
  9. ex_seated_cat_cow  — 猫牛波浪背 (open / close, 3/4-left profile)

Coordinate & rig geometry conventions (verified against ``assets/juhuali/rig_yise``):
- Base stage space: ``260x264``, ``+X`` = screen-right, ``+Y`` = screen-down.
- Limb/face/crown offsets: ``993x993`` rig artwork space.
- Both ``left_foot`` (pivot 204,818) and ``right_foot`` (pivot 484,862) point screen-left
  on the 3/4-left pear: ``+deg`` (CW) lifts toes UP (dorsiflexion), ``-deg`` (CCW) points
  toes DOWN (plantarflexion).
- Both ``left_arm`` (pivot 264,608) and ``right_arm`` (pivot 604,676) naturally point UP:
  ``left_arm`` ``-deg`` opens outward-left, ``+deg`` tucks inward; ``right_arm`` ``+deg``
  opens outward-right, ``-deg`` tucks inward.
- ``tilt`` & ``shear_x``: negative leans/twists screen-left; positive leans/twists screen-right.
- All values stay strictly within verified deformation-free PNG rig attachment bounds via
  ``clamp_exercise_target``.
"""

from __future__ import annotations

import math

from .chibi_exercise_choreo import (
    ChibiChoreoFn,
    ChibiExerciseTarget,
    FaceMode,
    LimbPose,
    clamp,
    clamp_exercise_target,
    layered_breath,
    layered_sway,
    lerp,
    pump_drive,
    smooth,
    smoother,
    stretch_melt,
    vol_scale,
    wave_transition,
    weighted_orbit,
)


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------
def _live_pulse(t: float, freq1: float = 3.25, freq2: float = 6.5) -> float:
    """Subtle multi-harmonic pulse that cleanly returns 0.0 when frozen/paused (``t == 0.0``)."""
    if t == 0.0:
        return 0.0
    return 0.65 * math.sin(t * freq1) + 0.35 * math.sin(t * freq2 + 0.7)


# ---------------------------------------------------------------------------
# 1. ex_ankle_pump — 踝泵促循环 (up / down)
# ---------------------------------------------------------------------------
def ex_ankle_pump(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)
    pulse = _live_pulse(t)

    # Match 3D choreography_lower.ex_ankle_pump timing 1:1
    drive = pump_drive(p, ant=0.07, drive=0.46, surge=0.14)
    is_down = step_phase == "down"

    # Signed pump factor v in [-1.0, +1.0]: +1.0 = "up" (勾脚尖), -1.0 = "down" (绷脚尖)
    if is_down:
        v = lerp(0.90, -1.0, drive)
    else:
        v = lerp(-0.90, 1.0, drive)

    up_amt = clamp(v, 0.0, 1.0)
    dn_amt = clamp(-v, 0.0, 1.0)

    # Gentle torso counter-rock preserving cute pear proportions
    bob_y = -6.5 * up_amt + 5.5 * dn_amt + br * 0.9
    body_dx = 4.5 * v
    tilt = 7.8 * v + sw * 1.3
    shear_x = 0.042 * up_amt - 0.045 * dn_amt
    sx, sy = vol_scale(1.0 + 0.042 * up_amt - 0.042 * dn_amt - br * 0.010)

    # Both feet clearly dorsiflex (+deg) vs plantarflex (-deg) with seamless hip/belly attachment
    foot_l = LimbPose(
        deg=36.0 * up_amt - 25.0 * dn_amt + pulse * 2.0,
        dx=-5.0 * up_amt + 2.5 * dn_amt,
        dy=-11.5 * up_amt + 5.5 * dn_amt,
        sx=1.0 + 0.03 * up_amt + 0.06 * dn_amt,
        sy=1.0 + 0.07 * up_amt - 0.02 * dn_amt,
    )
    foot_r = LimbPose(
        deg=36.0 * up_amt - 26.0 * dn_amt + pulse * 1.8,
        dx=-6.5 * up_amt - 2.0 * dn_amt,
        dy=-12.0 * up_amt + 6.0 * dn_amt,
        sx=1.0 + 0.03 * up_amt + 0.06 * dn_amt,
        sy=1.0 + 0.07 * up_amt - 0.02 * dn_amt,
    )

    # Arms counterbalance naturally without seam detachment
    arm_l = LimbPose(
        deg=-22.0 * up_amt + 14.0 * dn_amt + br * 2.4,
        dx=-7.0 * up_amt + 8.0 * dn_amt,
        dy=-8.0 * up_amt + 7.0 * dn_amt,
        sx=1.0 + 0.04 * up_amt - 0.02 * dn_amt,
        sy=1.0 + 0.04 * up_amt + 0.02 * dn_amt,
    )
    arm_r = LimbPose(
        deg=22.0 * up_amt - 14.0 * dn_amt - br * 2.2,
        dx=7.0 * up_amt - 8.0 * dn_amt,
        dy=-8.0 * up_amt + 7.0 * dn_amt,
        sx=1.0 + 0.04 * up_amt - 0.02 * dn_amt,
        sy=1.0 + 0.04 * up_amt + 0.02 * dn_amt,
    )

    crown_deg = 7.0 * v + sw * 2.0
    crown_dx = 4.0 * v
    crown_dy = -4.5 * up_amt + 4.5 * dn_amt + br * 0.6
    crown_sc = 1.0 + 0.035 * up_amt - 0.02 * dn_amt
    stamen_deg = 18.0 * v + sw * 4.0
    stamen_sc = 1.0 + 0.06 * up_amt - 0.02 * dn_amt

    face_dx = -6.0 * up_amt - 8.0 * dn_amt
    face_dy = 2.5 * up_amt + 5.5 * dn_amt
    gaze = (-0.42 - 0.14 * dn_amt, 0.36 + 0.22 * dn_amt)

    if is_down:
        face_mode: FaceMode = "bliss" if dn_amt > 0.35 else "happy"
        mouth_y = 0.86 + 0.08 * dn_amt
        blush = 0.38 + 0.14 * dn_amt
        breath_phase = "exhale"
    else:
        face_mode = "open" if p < 0.26 else "happy"
        mouth_y = 0.94 + 0.12 * up_amt
        blush = 0.28 + 0.16 * up_amt
        breath_phase = "inhale"

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase=breath_phase,
            emit_spec=("pollen", 94.0, 214.0, 1, 0.56),
        )
    )


# ---------------------------------------------------------------------------
# 2. ex_heel_raise — 坐姿提踵 (up / down)
# ---------------------------------------------------------------------------
def ex_heel_raise(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)
    pulse = _live_pulse(t)

    is_down = step_phase == "down"
    if is_down:
        # Controlled eccentric descent -> grounded cushioned landing squash & rebound
        u = smoother(clamp((p - 0.04) / 0.72))
        lift = lerp(0.93, 0.0, u)
        land = math.sin(((p - 0.64) / 0.36) * math.pi) if p > 0.64 else 0.0
        settle = smooth(clamp((p - 0.55) / 0.45))
    else:
        # Preload dip -> buoyant tiptoe shoot-up -> active calf peak hold
        lift = clamp(pump_drive(p, ant=0.06, drive=0.44, surge=0.14), -0.12, 1.0)
        land = max(0.0, -lift) * 2.2
        settle = 0.0

    lift_pos = max(0.0, lift)

    # Clear buoyant tiptoe height delta while keeping pear silhouette cute & plump
    bob_y = -20.0 * lift_pos + 7.5 * land + 2.0 * settle + br * 0.8
    body_dx = -2.5 * lift_pos + sw * 1.0
    tilt = -4.2 * lift_pos + 3.0 * land + sw * 1.3
    shear_x = -0.025 * lift_pos + 0.020 * land
    sy_raw = 1.0 + 0.072 * lift_pos - 0.055 * land - 0.015 * settle - br * 0.008
    sx, sy = vol_scale(sy_raw)

    # Clean tiptoe point without dropping below pear bottom outline or creating heel notch
    foot_l = LimbPose(
        deg=-25.0 * lift_pos + 6.0 * land - pulse * 1.6 * lift_pos,
        dx=3.5 * lift_pos - 2.0 * land,
        dy=6.0 * lift_pos + 2.0 * land,
        sx=1.0 - 0.03 * lift_pos + 0.04 * land,
        sy=1.0 + 0.07 * lift_pos - 0.04 * land,
    )
    foot_r = LimbPose(
        deg=-26.0 * lift_pos + 5.0 * land - pulse * 1.5 * lift_pos,
        dx=3.0 * lift_pos - 2.0 * land,
        dy=6.5 * lift_pos + 2.0 * land,
        sx=1.0 - 0.03 * lift_pos + 0.04 * land,
        sy=1.0 + 0.07 * lift_pos - 0.04 * land,
    )

    # Arms open gracefully for tiptoe balance, then drape softly on descent
    arm_l = LimbPose(
        deg=-32.0 * lift_pos + 12.0 * land + 6.0 * settle + br * 2.4,
        dx=-7.5 * lift_pos + 5.0 * land + 3.0 * settle,
        dy=-10.0 * lift_pos + 7.0 * land + 4.0 * settle,
        sx=1.0 + 0.06 * lift_pos - 0.02 * land,
        sy=1.0 + 0.05 * lift_pos - 0.02 * land,
    )
    arm_r = LimbPose(
        deg=32.0 * lift_pos - 12.0 * land - 6.0 * settle - br * 2.2,
        dx=9.0 * lift_pos - 5.0 * land - 3.0 * settle,
        dy=-10.0 * lift_pos + 7.0 * land + 4.0 * settle,
        sx=1.0 + 0.06 * lift_pos - 0.02 * land,
        sy=1.0 + 0.05 * lift_pos - 0.02 * land,
    )

    crown_dy = -6.0 * lift_pos + 4.5 * land + 1.5 * settle + br * 0.5
    crown_deg = -4.5 * lift_pos + 4.0 * land + sw * 2.0
    crown_dx = -2.5 * lift_pos + 2.0 * land
    crown_sc = 1.0 + 0.05 * lift_pos - 0.02 * land
    stamen_deg = -14.0 * lift_pos + 12.0 * land + sw * 4.0
    stamen_sc = 1.0 + 0.08 * lift_pos

    face_dy = -6.5 * lift_pos + 4.0 * land
    gaze = (0.0, -0.24 * lift_pos + 0.12 * land)

    if is_down:
        face_mode: FaceMode = "bliss" if p > 0.34 else "happy"
        mouth_y = 0.86 + 0.08 * lift_pos
        blush = 0.42 + 0.12 * land
        breath_phase = "inhale"
        emit_spec = ("dust", 130.0, 232.0, 2, 0.38) if land > 0.45 else None
    else:
        face_mode = "open" if p < 0.44 else "happy"
        mouth_y = 0.92 + 0.14 * lift_pos
        blush = 0.30 + 0.16 * lift_pos
        breath_phase = "exhale"
        emit_spec = ("pollen", 130.0, 218.0, 2, 0.44) if 0.18 < p < 0.78 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=0.0,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase=breath_phase,
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 3. ex_ankle_circle — 脚踝画圈 (circle_cw / circle_ccw)
# ---------------------------------------------------------------------------
def ex_ankle_circle(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)

    # Match 3D choreography_lower.ex_ankle_circle 1:1 (1 full weighted orbit per 4s step)
    theta = weighted_orbit(p, turns=1.0, drag_phase=0.35, drag_amp=0.16)
    is_ccw = step_phase == "circle_ccw"
    sgn = -1.0 if is_ccw else 1.0
    ang = sgn * theta

    # Screen-space CW starting at top: x = +sin(ang), y = -cos(ang)
    c = math.cos(ang)  # +1 at top (dorsiflex), -1 at bottom (plantarflex)
    s = math.sin(ang)  # +1 at right, -1 at left

    # Tiny natural phase offset on front right foot for organic circular flow
    c_r = math.cos(ang - 0.18 * sgn)
    s_r = math.sin(ang - 0.18 * sgn)

    # Smooth circular ankle sweeps strictly inside seamless-attachment bounds (zero detachment!)
    foot_l = LimbPose(
        deg=28.0 * c + 6.0 * s,
        dx=2.0 + 6.0 * s,
        dy=-2.5 - 9.0 * c,
        sx=1.02 + 0.05 * abs(s) + 0.03 * max(0.0, -c),
        sy=1.02 + 0.06 * max(0.0, c),
    )
    foot_r = LimbPose(
        deg=28.0 * c_r + 6.0 * s_r,
        dx=8.0 * s_r,
        dy=-3.0 - 9.5 * c_r,
        sx=1.02 + 0.05 * abs(s_r) + 0.03 * max(0.0, -c_r),
        sy=1.02 + 0.06 * max(0.0, c_r),
    )

    # Playful hip sway counter-balancing the orbiting feet
    bob_y = -4.5 - 4.5 * c + br * 0.8
    body_dx = -6.5 * s
    tilt = -8.0 * s + sw * 1.2
    shear_x = -0.042 * s
    sx, sy = vol_scale(1.0 + 0.035 * c - br * 0.008)

    # Arms sway smoothly with the hip rhythm
    arm_l = LimbPose(
        deg=-12.0 - 12.0 * c - 10.0 * s + br * 2.0,
        dx=-3.0 - 5.5 * s,
        dy=-3.0 - 6.0 * c,
        sx=1.02 + 0.03 * abs(s),
        sy=1.02 + 0.03 * max(0.0, c),
    )
    arm_r = LimbPose(
        deg=12.0 + 12.0 * c - 10.0 * s - br * 2.0,
        dx=3.0 - 5.5 * s,
        dy=-3.0 - 6.0 * c,
        sx=1.02 + 0.03 * abs(s),
        sy=1.02 + 0.03 * max(0.0, c),
    )

    crown_deg = -7.5 * s + sw * 1.8
    crown_dx = -4.5 * s
    crown_dy = -4.5 * c + br * 0.5
    crown_sc = 1.02 + 0.03 * c
    stamen_deg = -20.0 * s + sw * 3.5
    stamen_sc = 1.03 + 0.04 * c

    face_dx = 8.5 * s
    face_dy = 3.5 - 3.5 * c
    gaze = (0.55 * s, 0.40 - 0.22 * c)

    face_mode: FaceMode = "bliss" if is_ccw else "happy"
    mouth_y = 0.94 + 0.08 * abs(c)
    blush = 0.34 + 0.10 * abs(s)

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase="",
            emit_spec=("pollen", 118.0 + s * 42.0, 212.0 - c * 16.0, 1, 0.54),
        )
    )


# ---------------------------------------------------------------------------
# 4. ex_leg_extend — 直腿勾脚 (left / right)
# ---------------------------------------------------------------------------
def ex_leg_extend(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)
    pulse = _live_pulse(t)

    # Match 3D choreography_lower.ex_leg_extend 1:1 (rise 0..0.36, peak hold 0.36..0.76, lower 0.76..1.0)
    if p < 0.36:
        ext = smoother(p / 0.36) * 0.94
    elif p < 0.76:
        u = (p - 0.36) / 0.40
        ext = 0.94 + 0.06 * (0.5 - 0.5 * math.cos(math.pi * u))
    else:
        u = (p - 0.76) / 0.24
        ext = lerp(1.0, 0.0, smoother(u))

    dorsi = smooth(clamp((ext - 0.18) / 0.82))
    is_left = step_phase != "right"

    sx, sy = vol_scale(1.0 + 0.045 * ext - br * 0.010)

    if is_left:
        # Left leg kicks cleanly forward-left & up with hooked toes!
        bob_y = -7.5 * ext + br * 0.8
        body_dx = 7.5 * ext
        tilt = 10.5 * ext + sw * 1.2
        shear_x = 0.052 * ext

        foot_l = LimbPose(
            deg=35.0 * ext + 4.0 * dorsi + pulse * 1.8 * ext,
            dx=-7.0 * ext,
            dy=-13.0 * ext,
            sx=1.0 + 0.08 * ext,
            sy=1.0 + 0.08 * ext,
        )
        foot_r = LimbPose(
            deg=-8.0 * ext,
            dx=4.0 * ext,
            dy=4.0 * ext,
            sx=1.0 - 0.02 * ext,
            sy=1.0 - 0.02 * ext,
        )
        arm_l = LimbPose(
            deg=-30.0 * ext + br * 2.2,
            dx=-8.0 * ext,
            dy=-9.0 * ext,
            sx=1.0 + 0.06 * ext,
            sy=1.0 + 0.04 * ext,
        )
        arm_r = LimbPose(
            deg=24.0 * ext - br * 2.0,
            dx=7.0 * ext,
            dy=-6.0 * ext,
            sx=1.0 + 0.05 * ext,
            sy=1.0 + 0.03 * ext,
        )
        crown_deg = 7.5 * ext + sw * 2.0
        crown_dx = 4.5 * ext
        crown_dy = -5.0 * ext + br * 0.5
        stamen_deg = 20.0 * ext + sw * 3.8
        face_dx = -9.0 * ext
        face_dy = 3.5 * ext
        gaze = (-0.65 * ext, 0.36 * ext)
        star_x = 76.0
    else:
        # Right leg kicks cleanly high-front with hooked toes & opposite counter-lean!
        bob_y = -8.0 * ext + br * 0.8
        body_dx = -7.0 * ext
        tilt = -10.0 * ext + sw * 1.2
        shear_x = -0.048 * ext

        foot_r = LimbPose(
            deg=35.0 * ext + 3.0 * dorsi + pulse * 1.8 * ext,
            dx=-10.5 * ext,
            dy=-13.5 * ext,
            sx=1.0 + 0.08 * ext,
            sy=1.0 + 0.08 * ext,
        )
        foot_l = LimbPose(
            deg=-8.0 * ext,
            dx=4.5 * ext,
            dy=4.5 * ext,
            sx=1.0 - 0.02 * ext,
            sy=1.0 - 0.02 * ext,
        )
        arm_r = LimbPose(
            deg=30.0 * ext - br * 2.2,
            dx=8.0 * ext,
            dy=-10.0 * ext,
            sx=1.0 + 0.06 * ext,
            sy=1.0 + 0.04 * ext,
        )
        arm_l = LimbPose(
            deg=-22.0 * ext + br * 2.0,
            dx=-6.0 * ext,
            dy=-5.0 * ext,
            sx=1.0 + 0.04 * ext,
            sy=1.0 + 0.03 * ext,
        )
        crown_deg = -7.5 * ext + sw * 2.0
        crown_dx = -4.5 * ext
        crown_dy = -5.0 * ext + br * 0.5
        stamen_deg = -19.0 * ext + sw * 3.8
        face_dx = 10.0 * ext
        face_dy = 4.0 * ext
        gaze = (0.55 * ext, 0.38 * ext)
        star_x = 166.0

    crown_sc = 1.0 + 0.04 * ext
    stamen_sc = 1.0 + 0.06 * ext
    face_mode: FaceMode = "open" if ext > 0.42 else "happy"
    mouth_y = 0.90 + 0.14 * ext
    blush = 0.26 + 0.22 * ext
    emit_spec = ("star", star_x, 206.0, 1, 0.56) if ext > 0.62 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase="exhale" if ext > 0.4 else "inhale",
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 5. ex_knee_march — 坐姿踏步 (left / right)
# ---------------------------------------------------------------------------
def ex_knee_march(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)

    # Match 3D choreography_lower.ex_knee_march brisk buoyant bell curve 1:1
    if p < 0.42:
        lift = smoother(p / 0.42)
    elif p < 0.58:
        u = (p - 0.42) / 0.16
        lift = 1.0 + 0.03 * math.sin(u * math.pi)
    else:
        u = (p - 0.58) / 0.42
        lift = lerp(1.0, 0.0, smoother(u))
    lift_c = clamp(lift)
    land = math.sin(((p - 0.80) / 0.20) * math.pi) if p > 0.80 else 0.0

    is_left = step_phase != "right"
    sgn = 1.0 if is_left else -1.0

    # Bouncy rhythmic hop & playful side tilt
    bob_y = -14.5 * lift_c + 4.0 * land
    body_dx = sgn * 6.5 * lift_c
    tilt = sgn * (10.5 * lift_c - 2.2 * land)
    shear_x = sgn * 0.050 * lift_c
    sx, sy = vol_scale(1.0 + 0.058 * lift_c - 0.045 * land)

    # Active foot marches up crisply while opposite arm pumps happily up!
    if is_left:
        foot_l = LimbPose(
            deg=35.0 * lift_c + 4.0 * land,
            dx=-6.0 * lift_c,
            dy=-13.0 * lift_c + 2.0 * land,
            sx=1.0 + 0.05 * lift_c,
            sy=1.0 + 0.09 * lift_c,
        )
        foot_r = LimbPose(
            deg=-14.0 * lift_c - 4.0 * land,
            dx=4.0 * lift_c,
            dy=5.0 * lift_c,
            sx=1.0 - 0.02 * lift_c,
            sy=1.0 + 0.03 * lift_c,
        )
        # Left knee up -> RIGHT arm pumps HIGH, LEFT arm swings down/tucked
        arm_r = LimbPose(
            deg=16.0 * lift_c - br * 1.8,
            dx=6.0 * lift_c,
            dy=-13.0 * lift_c,
            sx=1.0 + 0.05 * lift_c,
            sy=1.0 + 0.08 * lift_c,
        )
        arm_l = LimbPose(
            deg=16.0 * lift_c + br * 1.8,
            dx=8.0 * lift_c,
            dy=9.0 * lift_c,
            sx=1.0 - 0.03 * lift_c,
            sy=1.0 + 0.02 * lift_c,
        )
    else:
        foot_r = LimbPose(
            deg=35.0 * lift_c + 4.0 * land,
            dx=-8.0 * lift_c,
            dy=-13.5 * lift_c + 2.0 * land,
            sx=1.0 + 0.05 * lift_c,
            sy=1.0 + 0.09 * lift_c,
        )
        foot_l = LimbPose(
            deg=-14.0 * lift_c - 4.0 * land,
            dx=4.0 * lift_c,
            dy=5.0 * lift_c,
            sx=1.0 - 0.02 * lift_c,
            sy=1.0 + 0.03 * lift_c,
        )
        # Right knee up -> LEFT arm pumps HIGH, RIGHT arm swings down/tucked
        arm_l = LimbPose(
            deg=-18.0 * lift_c + br * 1.8,
            dx=-6.0 * lift_c,
            dy=-13.0 * lift_c,
            sx=1.0 + 0.05 * lift_c,
            sy=1.0 + 0.08 * lift_c,
        )
        arm_r = LimbPose(
            deg=-16.0 * lift_c - br * 1.8,
            dx=-8.0 * lift_c,
            dy=9.0 * lift_c,
            sx=1.0 - 0.03 * lift_c,
            sy=1.0 + 0.02 * lift_c,
        )

    crown_deg = sgn * 8.0 * lift_c
    crown_dx = sgn * 4.5 * lift_c
    crown_dy = -5.5 * lift_c + 3.5 * land
    crown_sc = 1.0 + 0.045 * lift_c - 0.02 * land
    stamen_deg = sgn * (22.0 * lift_c + 6.0 * land)
    stamen_sc = 1.0 + 0.075 * lift_c

    face_dx = -sgn * 6.5 * lift_c
    face_dy = -5.0 * lift_c + 2.0 * land
    gaze = (-sgn * 0.28 * lift_c, -0.16 * lift_c)

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=0.90 + 0.20 * lift_c,
            face_mode="happy",
            gaze=gaze,
            blush=0.36 + 0.18 * lift_c,
            breath_puff=0.0,
            breath_phase="",
            emit_spec=("note", 198.0, 86.0, 1, 0.48),
        )
    )


# ---------------------------------------------------------------------------
# 6. ex_glute_squeeze — 臀肌激活 (hold / release)
# ---------------------------------------------------------------------------
def ex_glute_squeeze(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)

    is_release = step_phase == "release"
    if is_release:
        u = smoother(clamp((p - 0.04) / 0.80))
        squeeze = lerp(0.92, 0.0, u)
        melt = smooth(clamp((p - 0.34) / 0.66))
        settle = math.sin(((p - 0.30) / 0.38) * math.pi) if 0.30 < p < 0.68 else 0.0
        trem = 0.0
    else:
        squeeze = clamp(pump_drive(p, ant=0.06, drive=0.38, surge=0.14), 0.0, 1.0)
        melt = 0.0
        settle = 0.0
        # Subtle alive isometric tremor ONLY when live (t > 0)
        trem = (
            (0.65 * math.sin(t * 16.5) + 0.35 * math.sin(t * 25.0)) * squeeze
            if t > 0.0
            else 0.0
        )

    # Clear upright squeeze vs cozy relaxed melt while keeping pear proportions adorable!
    bob_y = -12.0 * squeeze + 7.5 * melt + 2.5 * settle + br * 0.8
    body_dx = trem * 1.1
    tilt = -3.8 * squeeze + 3.2 * melt + trem * 1.1 + sw * 1.1
    shear_x = -0.028 * squeeze + 0.025 * melt
    sy_raw = lerp(1.0 - 0.055 * melt, 1.068, squeeze) - 0.015 * settle - br * 0.008
    sx, sy = vol_scale(sy_raw)

    # Arms tuck neatly inward during squeeze, drape softly outward during melt
    arm_l = LimbPose(
        deg=lerp(-18.0 * melt, 20.0, squeeze) + br * 2.0,
        dx=lerp(-7.0 * melt, 11.0, squeeze),
        dy=lerp(8.0 * melt, 5.0, squeeze),
        sx=lerp(1.0 + 0.04 * melt, 0.95, squeeze),
        sy=lerp(1.0 - 0.03 * melt, 1.03, squeeze),
    )
    arm_r = LimbPose(
        deg=lerp(18.0 * melt, -20.0, squeeze) - br * 2.0,
        dx=lerp(7.0 * melt, -11.0, squeeze),
        dy=lerp(8.0 * melt, 5.0, squeeze),
        sx=lerp(1.0 + 0.04 * melt, 0.95, squeeze),
        sy=lerp(1.0 - 0.03 * melt, 1.03, squeeze),
    )

    # Feet brace gently inward during squeeze, relax comfortably on release
    foot_l = LimbPose(
        deg=lerp(-8.0 * melt, 14.0, squeeze),
        dx=lerp(-2.5 * melt, 7.0, squeeze),
        dy=lerp(3.0 * melt, 2.0, squeeze),
        sx=lerp(1.0 + 0.03 * melt, 0.96, squeeze),
        sy=lerp(1.0 - 0.02 * melt, 1.04, squeeze),
    )
    foot_r = LimbPose(
        deg=lerp(8.0 * melt, -14.0, squeeze),
        dx=lerp(4.0 * melt, -7.0, squeeze),
        dy=lerp(3.0 * melt, 2.0, squeeze),
        sx=lerp(1.0 + 0.03 * melt, 0.96, squeeze),
        sy=lerp(1.0 - 0.02 * melt, 1.04, squeeze),
    )

    crown_dy = -5.5 * squeeze + 5.0 * melt + 1.5 * settle
    crown_deg = -4.0 * squeeze + 4.0 * melt + trem * 1.8 + sw * 1.8
    crown_dx = trem * 1.5
    crown_sc = 1.0 + 0.045 * squeeze - 0.02 * melt
    stamen_deg = -11.0 * squeeze + 10.0 * melt + trem * 4.5 + sw * 3.2
    stamen_sc = 1.0 + 0.07 * squeeze

    face_dy = -5.5 * squeeze + 5.0 * melt
    gaze = (0.0, -0.10 * squeeze + 0.08 * melt)

    if is_release:
        face_mode: FaceMode = "bliss"
        mouth_y = 0.86
        blush = 0.54 - 0.14 * melt
        breath_phase = "inhale"
        emit_spec = ("star", 130.0, 190.0, 2, 0.38) if 0.10 < p < 0.58 else None
    else:
        face_mode = "effort" if squeeze > 0.36 else "open"
        mouth_y = 0.80 + 0.10 * squeeze
        blush = 0.28 + 0.38 * squeeze
        breath_phase = "exhale"
        emit_spec = None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=0.0,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase=breath_phase,
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 7. ex_chest_open — W字扩胸 (open / close, mirror_x=True)
# ---------------------------------------------------------------------------
def ex_chest_open(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)

    is_close = step_phase == "close"
    if is_close:
        u = smoother(clamp((p - 0.04) / 0.86))
        op = lerp(0.94, 0.0, u)
    else:
        op = clamp(stretch_melt(p, ant=0.07, drive=0.42, melt=0.18), -0.08, 1.0)

    op_pos = max(0.0, op)
    rest = 1.0 - op_pos

    # Proud open-chest bloom vs cozy relaxed neutral!
    bob_y = -11.0 * op + 2.5 * rest + br * 0.8
    body_dx = sw * 0.9
    tilt = -5.5 * op + 1.5 * rest + sw * 1.2
    shear_x = -0.036 * op
    sx = 1.0 + 0.085 * op - br * 0.006
    sy = 1.0 + 0.062 * op - br * 0.006

    # Both arms spread joyfully wide & seamless (zero exposed seams or stretched paddles)
    arm_l = LimbPose(
        deg=-36.0 * op + 10.0 * rest + br * 2.2,
        dx=-7.5 * op + 6.0 * rest,
        dy=-9.5 * op + 5.5 * rest,
        sx=1.0 + 0.08 * op_pos,
        sy=1.0 + 0.06 * op_pos,
    )
    arm_r = LimbPose(
        deg=36.0 * op - 10.0 * rest - br * 2.2,
        dx=9.0 * op - 6.0 * rest,
        dy=-9.5 * op + 5.5 * rest,
        sx=1.0 + 0.08 * op_pos,
        sy=1.0 + 0.06 * op_pos,
    )

    foot_l = LimbPose(
        deg=-10.0 * op + 3.0 * rest,
        dx=-3.0 * op,
        dy=2.5 * op,
        sx=1.0 + 0.03 * op_pos,
        sy=1.0,
    )
    foot_r = LimbPose(
        deg=10.0 * op - 3.0 * rest,
        dx=4.0 * op,
        dy=2.5 * op,
        sx=1.0 + 0.03 * op_pos,
        sy=1.0,
    )

    # Crown & face lift joyously upward while staying 100% seated!
    crown_dy = -6.0 * op + 2.5 * rest + br * 0.5
    crown_deg = -6.0 * op + sw * 2.0
    crown_dx = -2.5 * op
    crown_sc = 1.0 + 0.068 * op_pos
    stamen_deg = -16.0 * op + sw * 4.0
    stamen_sc = 1.0 + 0.10 * op_pos

    face_dy = -9.5 * op + 2.5 * rest
    gaze = (0.0, -0.32 * op_pos)

    if is_close:
        face_mode: FaceMode = "bliss" if op_pos > 0.25 else "happy"
        mouth_y = 0.88 + 0.08 * op_pos
        blush = 0.34 + 0.14 * op_pos
        breath_phase = "exhale"
        emit_spec = None
    else:
        face_mode = "open" if p < 0.42 else "bliss"
        mouth_y = 0.94 + 0.18 * op_pos
        blush = 0.34 + 0.24 * op_pos
        breath_phase = "inhale"
        emit_spec = ("star", 130.0, 114.0, 2, 0.40) if op_pos > 0.35 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=0.0,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=0.0,
            breath_phase=breath_phase,
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 8. ex_seated_twist — 脊柱扭转 (left / center / right / center, mirror_x=True)
# ---------------------------------------------------------------------------
def ex_seated_twist(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = eye_morph
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)

    # Signed screen-direction twist tw in [-1.0, +1.0]:
    # "left"  -> tw < 0 (screen-left, matching mirror_x=True 3D demonstrator!)
    # "right" -> tw > 0 (screen-right)
    # "center" -> smooth unwind from prev_dir (-1.0 or +1.0)
    if step_phase == "left":
        k = clamp(stretch_melt(p, ant=0.06, drive=0.42, melt=0.18), 0.0, 1.0)
        tw = -k
        tw_head = -clamp(stretch_melt(clamp(p - 0.05), ant=0.06, drive=0.45, melt=0.18), 0.0, 1.0)
    elif step_phase == "right":
        k = clamp(stretch_melt(p, ant=0.06, drive=0.42, melt=0.18), 0.0, 1.0)
        tw = k
        tw_head = clamp(stretch_melt(clamp(p - 0.05), ant=0.06, drive=0.45, melt=0.18), 0.0, 1.0)
    else:
        start_dir = -1.0 if prev_dir < -0.1 else (1.0 if prev_dir > 0.1 else 0.0)
        u = smoother(clamp(p / 0.88))
        u_h = smoother(clamp(clamp(p - 0.05) / 0.88))
        tw = start_dir * lerp(0.94, 0.0, u)
        tw_head = start_dir * lerp(0.94, 0.0, u_h)

    mag = abs(tw)
    mag_h = abs(tw_head)

    # Crisp 2.5D torso twist without shear collapse or face/crown separation
    bob_y = -6.5 * mag + br * 0.8
    body_dx = 8.0 * tw
    tilt = 11.5 * tw + sw * 1.1
    shear_x = 0.068 * tw
    sx = 1.0 - 0.050 * mag
    sy = 1.0 + 0.045 * mag - br * 0.008

    # Clean cross-body reach + opposite arm tuck within seamless contour bounds
    if tw < 0.0:
        u_l = -tw
        # Twisting screen-left: right arm reaches cleanly inward-left, left arm wraps gently back
        arm_r = LimbPose(
            deg=-22.0 * u_l - br * 2.0,
            dx=-13.0 * u_l,
            dy=-3.0 * u_l,
            sx=1.0 + 0.06 * u_l,
            sy=1.0 + 0.03 * u_l,
        )
        arm_l = LimbPose(
            deg=18.0 * u_l + br * 2.0,
            dx=11.0 * u_l,
            dy=6.0 * u_l,
            sx=1.0 - 0.05 * u_l,
            sy=1.0 - 0.03 * u_l,
        )
    elif tw > 0.0:
        u_r = tw
        # Twisting screen-right: left arm reaches cleanly across, right arm wraps gently back
        arm_l = LimbPose(
            deg=22.0 * u_r + br * 2.0,
            dx=13.0 * u_r,
            dy=-3.0 * u_r,
            sx=1.0 + 0.06 * u_r,
            sy=1.0 + 0.03 * u_r,
        )
        arm_r = LimbPose(
            deg=-20.0 * u_r - br * 2.0,
            dx=-12.0 * u_r,
            dy=6.0 * u_r,
            sx=1.0 - 0.05 * u_r,
            sy=1.0 - 0.03 * u_r,
        )
    else:
        arm_l = LimbPose(deg=br * 2.0)
        arm_r = LimbPose(deg=-br * 2.0)

    # Feet stay squarely planted forward to anchor the pelvis against the spinal twist!
    foot_l = LimbPose(deg=-8.0 * tw, dx=-3.0 * tw, dy=2.5 * mag)
    foot_r = LimbPose(deg=-8.0 * tw, dx=-3.0 * tw, dy=2.5 * mag)

    # Clean asymmetric parallax keeping eyes 100% inside cream face & clear of crown petals!
    face_dx = 15.0 * tw_head if tw_head >= 0.0 else 12.5 * tw_head
    face_dy = -3.0 * mag_h
    crown_dx = 5.5 * tw_head
    crown_deg = 8.5 * tw_head + sw * 1.8
    crown_dy = -3.0 * mag_h + br * 0.5
    crown_sc = 1.0 + 0.03 * mag_h
    stamen_deg = 24.0 * tw_head + sw * 3.8
    stamen_sc = 1.0 + 0.05 * mag_h

    gaze = (clamp(tw_head * 0.95, -1.0, 1.0), -0.05)

    if step_phase in ("left", "right"):
        face_mode: FaceMode = "open" if p < 0.72 else "happy"
        breath_phase = "exhale"
    else:
        face_mode = "happy"
        breath_phase = "inhale"

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=0.90 + 0.08 * mag,
            face_mode=face_mode,
            gaze=gaze,
            blush=0.28 + 0.20 * mag,
            breath_puff=0.0,
            breath_phase=breath_phase,
            emit_spec=None,
        )
    )


# ---------------------------------------------------------------------------
# 9. ex_seated_cat_cow — 猫牛波浪背 (open / close, 3/4-left profile)
# ---------------------------------------------------------------------------
def ex_seated_cat_cow(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    p = clamp(p)
    br = layered_breath(t)
    sw = layered_sway(t)

    # Sequential spinal wave s in [-1.0, +1.0]:
    # +1.0 = Cow ("open", 吸气挺胸 — proud upward arch!)
    # -1.0 = Cat ("close", 呼气拱背 — cute cozy curled dumpling!)
    is_close = step_phase == "close"
    if is_close:
        s = wave_transition(p, 0.92, -1.0, ant=0.06, drive=0.44, melt=0.18)
        s_head = wave_transition(clamp(p - 0.06), 0.92, -1.0, ant=0.06, drive=0.44, melt=0.18)
    else:
        s = wave_transition(p, -0.92, 1.0, ant=0.06, drive=0.44, melt=0.18)
        s_head = wave_transition(clamp(p - 0.06), -0.92, 1.0, ant=0.06, drive=0.44, melt=0.18)

    cow = clamp(s, 0.0, 1.0)
    cat = clamp(-s, 0.0, 1.0)
    cow_h = clamp(s_head, 0.0, 1.0)
    cat_h = clamp(-s_head, 0.0, 1.0)

    # Expressive, adorable contrast between proud Cow arch and cozy curled Cat without shear collapse!
    bob_y = -11.5 * cow + 9.0 * cat + br * 0.8
    body_dx = -5.5 * cow + 6.5 * cat
    tilt = -9.5 * cow + 11.5 * cat + sw * 1.1
    shear_x = -0.055 * cow + 0.065 * cat
    sx = 1.0 + 0.048 * cow + 0.062 * cat
    sy = 1.0 + 0.072 * cow - 0.062 * cat - br * 0.008

    # Arms open warmly in Cow vs hug neatly inward in Cat
    arm_l = LimbPose(
        deg=-32.0 * cow + 20.0 * cat + br * 2.2,
        dx=-7.5 * cow + 12.0 * cat,
        dy=-9.0 * cow + 9.0 * cat,
        sx=1.0 + 0.06 * cow - 0.04 * cat,
        sy=1.0 + 0.05 * cow - 0.03 * cat,
    )
    arm_r = LimbPose(
        deg=32.0 * cow - 20.0 * cat - br * 2.2,
        dx=9.0 * cow - 12.0 * cat,
        dy=-9.0 * cow + 9.0 * cat,
        sx=1.0 + 0.06 * cow - 0.04 * cat,
        sy=1.0 + 0.05 * cow - 0.03 * cat,
    )

    # Feet rock gently with the pelvic wave
    foot_l = LimbPose(
        deg=12.0 * cow - 10.0 * cat,
        dx=-4.0 * cow + 5.0 * cat,
        dy=-4.0 * cow + 4.0 * cat,
        sx=1.0 + 0.03 * cow - 0.02 * cat,
        sy=1.0 + 0.03 * cow - 0.02 * cat,
    )
    foot_r = LimbPose(
        deg=12.0 * cow - 10.0 * cat,
        dx=-4.0 * cow + 5.0 * cat,
        dy=-4.0 * cow + 4.0 * cat,
        sx=1.0 + 0.03 * cow - 0.02 * cat,
        sy=1.0 + 0.03 * cow - 0.02 * cat,
    )

    # Head/face/crown follow the lagged spinal wave while staying 100% seated & inside cream face
    face_dx = -6.0 * cow_h + 6.5 * cat_h
    face_dy = -9.5 * cow_h + 7.5 * cat_h
    crown_dx = -4.0 * cow_h + 4.5 * cat_h
    crown_dy = -5.8 * cow_h + 6.0 * cat_h + br * 0.5
    crown_deg = -8.0 * cow_h + 8.5 * cat_h + sw * 1.8
    crown_sc = 1.0 + 0.055 * cow_h - 0.035 * cat_h
    stamen_deg = -18.0 * cow_h + 21.0 * cat_h + sw * 3.8
    stamen_sc = 1.0 + 0.08 * cow_h - 0.04 * cat_h

    gaze = (-0.16 * cow_h + 0.12 * cat_h, -0.42 * cow_h + 0.48 * cat_h)

    if is_close:
        face_mode: FaceMode = "calm_closed" if cat_h > 0.35 else "bliss"
        mouth_y = 0.80 + 0.06 * cow
        blush = 0.44 + 0.14 * cat
        breath_phase = "exhale"
        breath_puff = (
            math.sin(((p - 0.22) / 0.62) * math.pi) * 0.82
            if 0.22 < p < 0.84
            else 0.0
        )
    else:
        face_mode = "open" if cow_h > 0.30 and p < 0.58 else ("happy" if cow_h >= 0.0 else "bliss")
        mouth_y = 0.88 + 0.16 * cow
        blush = 0.32 + 0.16 * cow
        breath_phase = "inhale"
        breath_puff = 0.0

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=bob_y,
            body_dx=body_dx,
            tilt=tilt,
            shear_x=shear_x,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=foot_l,
            foot_r=foot_r,
            crown_deg=crown_deg,
            crown_dx=crown_dx,
            crown_dy=crown_dy,
            crown_sc=crown_sc,
            stamen_deg=stamen_deg,
            stamen_sc=stamen_sc,
            face_dx=face_dx,
            face_dy=face_dy,
            mouth_y=mouth_y,
            face_mode=face_mode,
            gaze=gaze,
            blush=blush,
            breath_puff=breath_puff,
            breath_phase=breath_phase,
            emit_spec=None,
        )
    )


# ---------------------------------------------------------------------------
# Exported Registry
# ---------------------------------------------------------------------------
LOWER_CHIBI_CHOREO: dict[str, ChibiChoreoFn] = {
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
