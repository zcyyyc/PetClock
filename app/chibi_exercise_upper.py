"""2.5D expressive 菊花梨 choreography for the 9 upper-body, hand/wrist, breathing, and vision exercises.

Exercises covered (matching `app.exercises.EXERCISES` anim_ids and `studio3d/choreography_upper.py`):
1. `ex_neck_tilt`      - 颈部侧倾 (left, center, right, center)
2. `ex_chin_tuck`      - 收下巴 (hold, release)
3. `ex_shoulder_roll`  - 双肩绕环 (circle_cw, circle_ccw)
4. `ex_shoulder_shrug` - 耸肩泄压 (up, down)
5. `ex_wrist_shake`    - 绕腕抖手 (circle_cw, shake)
6. `ex_finger_spread`  - 握拳弹指 (close, open)
7. `ex_overhead_reach` - 举臂伸懒腰 (up, left, right, down)
8. `ex_belly_breath`   - 4-2-6 呼吸 (inhale, hold, exhale)
9. `ex_eye_track`      - 追光护眼 (left, right, close)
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
    eye_track_screen_normalized,
    gravity_drop_rebound,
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


def _ease_in_out_sine(p: float) -> float:
    p_c = clamp(p)
    return 0.5 - 0.5 * math.cos(p_c * math.pi)


# ---------------------------------------------------------------------------
# 1. ex_neck_tilt — 颈部侧倾 (left, center, right, center)
# ---------------------------------------------------------------------------
def ex_neck_tilt(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = eye_morph
    l_br = layered_breath(t)
    l_br_r = layered_breath(t - 0.22) if t != 0.0 else 0.0
    l_sw = layered_sway(t)
    arc = math.sin(p * math.pi)

    if step_phase in ("left", "right"):
        # Screen-space mirror convention: "left" -> -1.0 (screen-left), "right" -> +1.0 (screen-right)
        sgn = -1.0 if step_phase == "left" else 1.0
        k = stretch_melt(p, ant=0.07, drive=0.46, melt=0.19)
        pos_k = max(0.0, k)

        sx, sy = vol_scale(1.0 - 0.025 * k - l_br * 0.010)
        bob_y = 3.0 * k + l_br * 1.0
        body_dx = sgn * 8.5 * k
        tilt = sgn * 15.0 * k + l_sw * 1.2
        shear_x = sgn * 0.055 * k

        # Opposite shoulder relaxes softly downward while near arm gently cradles the tilt
        if sgn < 0.0:
            arm_l = LimbPose(
                deg=-16.0 * k + l_br * 2.4,
                dx=-4.0 * k,
                dy=-8.0 * k,
                sx=1.0 + 0.04 * pos_k,
                sy=1.0 + 0.04 * pos_k,
            )
            arm_r = LimbPose(
                deg=+10.0 * k - l_br_r * 2.2,
                dx=+4.0 * k,
                dy=+10.0 * k,
                sx=1.0,
                sy=1.0 + 0.03 * pos_k,
            )
        else:
            arm_l = LimbPose(
                deg=-10.0 * k + l_br * 2.2,
                dx=-4.0 * k,
                dy=+10.0 * k,
                sx=1.0,
                sy=1.0 + 0.03 * pos_k,
            )
            arm_r = LimbPose(
                deg=+16.0 * k - l_br_r * 2.4,
                dx=+4.0 * k,
                dy=-8.0 * k,
                sx=1.0 + 0.04 * pos_k,
                sy=1.0 + 0.04 * pos_k,
            )

        foot_l = LimbPose(deg=sgn * 8.0 * k + l_sw * 2.4, dx=sgn * 3.0 * k, dy=2.0 * pos_k)
        foot_r = LimbPose(deg=sgn * 8.0 * k - l_sw * 2.2, dx=sgn * 3.0 * k, dy=2.0 * pos_k)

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
                crown_deg=sgn * 8.5 * k + l_sw * 1.8,
                crown_dx=sgn * 5.0 * k,
                crown_dy=2.5 * pos_k + l_br * 0.6,
                crown_sc=1.0 + 0.03 * pos_k,
                stamen_deg=sgn * 24.0 * k + l_sw * 3.5,
                stamen_sc=1.0 + 0.06 * pos_k,
                face_dx=sgn * 10.0 * k,
                face_dy=3.0 * pos_k,
                mouth_y=0.86 + 0.05 * arc,
                face_mode="bliss",
                gaze=(sgn * 0.28 * pos_k, 0.06 * pos_k),
                blush=0.50 + 0.16 * pos_k,
            )
        )

    # "center": silky unwind from previous tilt direction back to calm upright neutral
    unwind = 1.0 - smoother(clamp(p / 0.72))
    prev = clamp(prev_dir, -1.0, 1.0) * 0.94 * unwind
    abs_p = abs(prev)
    sx, sy = vol_scale(1.0 - 0.025 * abs_p - l_br * 0.012)

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=-1.5 * arc + 3.0 * abs_p + l_br * 1.2,
            body_dx=8.5 * prev,
            tilt=15.0 * prev + l_sw * 1.4,
            shear_x=0.055 * prev,
            sx=sx,
            sy=sy,
            arm_l=LimbPose(deg=-4.0 + 12.0 * prev + l_br * 2.4, dy=8.0 * max(0.0, prev)),
            arm_r=LimbPose(deg=+4.0 + 12.0 * prev - l_br_r * 2.2, dy=8.0 * max(0.0, -prev)),
            foot_l=LimbPose(deg=8.0 * prev + l_sw * 2.5),
            foot_r=LimbPose(deg=8.0 * prev - l_sw * 2.4),
            crown_deg=8.5 * prev + l_sw * 2.0,
            crown_dx=5.0 * prev,
            crown_dy=2.5 * abs_p,
            stamen_deg=22.0 * prev + l_sw * 4.0,
            face_dx=10.0 * prev,
            face_dy=3.0 * abs_p,
            mouth_y=0.90,
            face_mode="open" if p > 0.35 else "bliss",
            gaze=(prev * 0.25, 0.0),
            blush=0.26 + 0.22 * unwind,
        )
    )


# ---------------------------------------------------------------------------
# 2. ex_chin_tuck — 收下巴 (hold, release)
# ---------------------------------------------------------------------------
def ex_chin_tuck(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_br = layered_breath(t)
    l_br_r = layered_breath(t - 0.22) if t != 0.0 else 0.0
    l_sw = layered_sway(t)

    if step_phase == "hold":
        k = stretch_melt(p, ant=0.06, drive=0.42, melt=0.18)
        pos_k = max(0.0, k)
        # Poised upright swan-neck posture + subtle horizontal chin retraction
        sx, sy = vol_scale(1.0 + 0.060 * k - l_br * 0.008)
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=-10.0 * k + l_br * 0.8,
                body_dx=4.5 * k,
                tilt=4.5 * k + l_sw * 0.9,
                shear_x=0.032 * k,
                sx=sx,
                sy=sy,
                arm_l=LimbPose(
                    deg=14.0 * k + l_br * 2.2,
                    dx=9.0 * k,
                    dy=8.0 * k,
                    sx=lerp(1.0, 0.96, pos_k),
                    sy=lerp(1.0, 0.98, pos_k),
                ),
                arm_r=LimbPose(
                    deg=-14.0 * k - l_br_r * 2.0,
                    dx=-9.0 * k,
                    dy=8.0 * k,
                    sx=lerp(1.0, 0.96, pos_k),
                    sy=lerp(1.0, 0.98, pos_k),
                ),
                foot_l=LimbPose(deg=8.0 * k + l_br * 1.8, dy=3.0 * pos_k),
                foot_r=LimbPose(deg=-8.0 * k - l_br_r * 1.8, dy=3.0 * pos_k),
                crown_deg=4.5 * k + l_sw * 1.5,
                crown_dx=3.5 * k,
                crown_dy=-5.5 * k,
                crown_sc=1.0 + 0.04 * pos_k,
                stamen_deg=-11.0 * k + l_sw * 2.8,
                stamen_sc=1.0 + 0.08 * pos_k,
                # Neat retracted chin tuck inside cream face bounds
                face_dx=12.5 * k,
                face_dy=5.0 * k,
                mouth_y=0.78,
                face_mode="open",
                gaze=(0.0, 0.0),
                blush=0.30 + 0.20 * pos_k,
            )
        )

    # "release": controlled exhale unwind back into soft relaxed desk posture
    rel = smoother(clamp(p / 0.78))
    rem = 0.94 * (1.0 - rel)
    sx, sy = vol_scale(lerp(1.06, 0.98, rel) - l_br * 0.012)

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=lerp(-9.5, 3.0, rel) + l_br * 1.0,
            body_dx=lerp(4.2, -2.5, rel),
            tilt=lerp(4.2, -3.5, rel) + l_sw * 1.4,
            shear_x=lerp(0.030, -0.025, rel),
            sx=sx,
            sy=sy,
            arm_l=LimbPose(
                deg=lerp(13.0, -6.0, rel) + l_br * 2.4,
                dx=lerp(8.5, -3.0, rel),
                dy=lerp(7.5, 2.0, rel),
            ),
            arm_r=LimbPose(
                deg=lerp(-13.0, 6.0, rel) - l_br_r * 2.2,
                dx=lerp(-8.5, 3.0, rel),
                dy=lerp(7.5, 2.0, rel),
            ),
            foot_l=LimbPose(deg=lerp(7.5, -3.0, rel) + l_sw * 2.2),
            foot_r=LimbPose(deg=lerp(-7.5, 3.0, rel) - l_sw * 2.0),
            crown_deg=lerp(4.2, -3.0, rel) + l_sw * 1.8,
            crown_dx=lerp(3.2, -2.0, rel),
            crown_dy=lerp(-5.0, 3.0, rel),
            crown_sc=1.0 + 0.038 * rem,
            stamen_deg=lerp(-10.5, 6.0, rel) + l_sw * 3.8,
            stamen_sc=1.0 + 0.075 * rem,
            face_dx=lerp(12.0, -4.0, rel),
            face_dy=lerp(4.5, -1.5, rel),
            mouth_y=0.88,
            face_mode="bliss",
            gaze=(0.0, 0.0),
            blush=0.44 - 0.10 * rel,
        )
    )


# ---------------------------------------------------------------------------
# 3. ex_shoulder_roll — 双肩绕环 (circle_cw, circle_ccw)
# ---------------------------------------------------------------------------
def ex_shoulder_roll(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_br = layered_breath(t)
    l_sw = layered_sway(t)

    # Exact 1:1 orbital split with choreography_upper.py:
    # circle_cw (向前向上绕肩): -0.12*pi -> 0.96*pi
    # circle_ccw (向后展开下沉): 0.96*pi -> 1.88*pi
    if step_phase == "circle_cw":
        u = lerp(p, _ease_in_out_sine(p), 0.32)
        theta = lerp(-0.12 * math.pi, 0.96 * math.pi, u)
        theta += 0.14 * math.sin(theta)
        face_mode: FaceMode = "happy"
    else:
        u = lerp(p, _ease_in_out_sine(p), 0.28)
        theta = lerp(0.96 * math.pi, 1.88 * math.pi, u)
        theta -= 0.10 * math.sin(theta - math.pi)
        face_mode = "bliss"

    fwd = math.cos(theta)   # +1 = forward protraction/gather, -1 = backward open chest
    elev = math.sin(theta)  # +1 = lifted high up, -1 = melted deep down

    # Slight organic bilateral offset on right arm for living rhythm
    theta_r = theta - 0.14
    fwd_r = math.cos(theta_r)
    elev_r = math.sin(theta_r)

    chest_open = max(0.0, -fwd)
    chest_round = max(0.0, fwd)

    sx, sy = vol_scale(
        1.0 + 0.045 * elev - 0.020 * chest_round - l_br * 0.008,
        puff=0.045 * chest_open - 0.020 * chest_round,
    )

    # Arms trace crisp circular orbits while staying 100% seamlessly attached
    arm_l = LimbPose(
        deg=-22.0 * elev + 14.0 * fwd,
        dx=1.0 + 10.0 * fwd,
        dy=-1.0 - 11.5 * elev,
        sx=1.0 - 0.04 * chest_round + 0.06 * chest_open,
        sy=1.0 + 0.05 * abs(elev),
    )
    arm_r = LimbPose(
        deg=+22.0 * elev_r - 14.0 * fwd_r,
        dx=-1.0 - 10.0 * fwd_r,
        dy=-1.0 - 11.5 * elev_r,
        sx=1.0 - 0.04 * max(0.0, fwd_r) + 0.06 * max(0.0, -fwd_r),
        sy=1.0 + 0.05 * abs(elev_r),
    )

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=-9.0 * elev + 2.5 * chest_round + l_br * 0.8,
            body_dx=4.5 * fwd,
            tilt=6.8 * fwd + l_sw * 1.0,
            shear_x=0.040 * fwd,
            sx=sx,
            sy=sy,
            arm_l=arm_l,
            arm_r=arm_r,
            foot_l=LimbPose(deg=10.0 * fwd + 4.0 * elev, dy=-4.0 * max(0.0, elev)),
            foot_r=LimbPose(deg=-10.0 * fwd + 4.0 * elev, dy=-4.0 * max(0.0, elev)),
            crown_deg=7.5 * fwd + l_sw * 1.8,
            crown_dx=4.5 * fwd,
            crown_dy=-5.5 * elev + 2.0 * chest_round,
            crown_sc=1.0 + 0.045 * chest_open - 0.020 * chest_round,
            stamen_deg=18.0 * fwd + l_sw * 3.5,
            stamen_sc=1.0 + 0.07 * chest_open,
            face_dx=6.5 * fwd,
            face_dy=-5.5 * elev,
            mouth_y=0.88 + 0.14 * max(0.0, elev),
            face_mode=face_mode,
            gaze=(0.18 * fwd, -0.16 * elev),
            blush=0.30 + 0.24 * chest_open,
        )
    )


# ---------------------------------------------------------------------------
# 4. ex_shoulder_shrug — 耸肩泄压 (up, down)
# ---------------------------------------------------------------------------
def ex_shoulder_shrug(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_br = layered_breath(t)
    l_br_r = layered_breath(t - 0.22) if t != 0.0 else 0.0
    l_sw = layered_sway(t)

    if step_phase == "up":
        k = pump_drive(p, ant=0.08, drive=0.45, surge=0.16)
        pos_k = max(0.0, k)
        tension = smoother(clamp((p - 0.40) / 0.48))
        trem = (
            (0.60 * math.sin(t * 16.0) + 0.40 * math.sin(t * 25.0)) * 1.1 * tension
            if t != 0.0
            else 0.0
        )

        # Cute compact pear shrug: both upward arms hike high toward ears, zero bald crown gap!
        sx, sy = vol_scale(1.0 - 0.062 * k - l_br * 0.006, puff=0.015 * pos_k)
        face_mode: FaceMode = "effort" if tension > 0.30 else "happy"
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=-8.5 * k + l_br * 0.6,
                body_dx=trem * 1.0,
                tilt=trem * 1.2,
                shear_x=trem * 0.008,
                sx=sx,
                sy=sy,
                arm_l=LimbPose(
                    deg=-8.0 * k + trem * 1.8,
                    dx=+7.0 * k,
                    dy=-13.0 * k,
                    sx=lerp(1.0, 0.98, pos_k),
                    sy=1.0 + 0.08 * pos_k,
                ),
                arm_r=LimbPose(
                    deg=+8.0 * k - trem * 1.8,
                    dx=-7.0 * k,
                    dy=-13.0 * k,
                    sx=lerp(1.0, 0.98, pos_k),
                    sy=1.0 + 0.08 * pos_k,
                ),
                foot_l=LimbPose(deg=12.0 * k, dx=4.0 * pos_k, dy=-4.0 * pos_k),
                foot_r=LimbPose(deg=-12.0 * k, dx=-4.0 * pos_k, dy=-4.0 * pos_k),
                crown_deg=-2.5 * k + trem * 1.6,
                crown_dx=0.0,
                crown_dy=-3.5 * k,
                crown_sc=1.0 - 0.025 * pos_k,
                stamen_deg=trem * 5.0,
                stamen_sc=1.0 + 0.05 * tension,
                face_dx=0.0,
                face_dy=5.5 * k,
                mouth_y=0.78 + 0.08 * pos_k,
                face_mode=face_mode,
                gaze=(0.0, -0.14 * pos_k),
                blush=0.40 + 0.28 * tension,
            )
        )

    # "down": heavy gravity drop -> elastic bottom rebound -> long melting relief sigh!
    g = gravity_drop_rebound(p)
    drop = clamp(g, 0.0, 1.0)
    bounce = math.sin(((p - 0.22) / 0.24) * math.pi) if 0.22 < p < 0.46 else 0.0
    melt_p = smooth(clamp((p - 0.42) / 0.58))

    sx, sy = vol_scale(lerp(0.94, 1.03, drop) - 0.045 * bounce + 0.015 * melt_p - l_br * 0.010)
    puff_active = 0.08 < p < 0.80
    bp = clamp((p - 0.08) / 0.72) if puff_active else 0.0
    breath_puff = math.sin(bp * math.pi) * 0.88 if puff_active else 0.0
    emit_spec = ("petal", 130.0, 120.0, 2, 0.20) if 0.08 < p < 0.42 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=lerp(-8.5, 7.5, drop) + 3.5 * bounce + 1.5 * melt_p + l_br * 0.9,
            body_dx=l_sw * 1.2,
            tilt=3.5 * bounce + 1.8 * melt_p + l_sw * 1.8,
            shear_x=0.025 * bounce,
            sx=sx,
            sy=sy,
            arm_l=LimbPose(
                deg=lerp(-8.0, -22.0, drop) - 4.0 * bounce + l_br * 2.2,
                dx=lerp(+7.0, -5.0, drop),
                dy=lerp(-13.0, +10.0, drop) + 2.0 * bounce,
                sx=lerp(0.98, 1.02, drop),
                sy=lerp(1.08, 0.98, drop),
            ),
            arm_r=LimbPose(
                deg=lerp(+8.0, +22.0, drop) + 4.0 * bounce - l_br_r * 2.0,
                dx=lerp(-7.0, +5.0, drop),
                dy=lerp(-13.0, +10.0, drop) + 2.0 * bounce,
                sx=lerp(0.98, 1.02, drop),
                sy=lerp(1.08, 0.98, drop),
            ),
            foot_l=LimbPose(
                deg=lerp(12.0, -10.0, drop) - 4.0 * bounce,
                dx=lerp(4.0, -3.0, drop),
                dy=lerp(-4.0, 3.0, drop),
            ),
            foot_r=LimbPose(
                deg=lerp(-12.0, 10.0, drop) + 4.0 * bounce,
                dx=lerp(-4.0, 3.0, drop),
                dy=lerp(-4.0, 3.0, drop),
            ),
            crown_deg=4.5 * bounce + 2.0 * melt_p + l_sw * 2.6,
            crown_dx=0.0,
            crown_dy=lerp(-3.5, 5.0, drop) + 3.0 * bounce,
            crown_sc=1.0 + 0.045 * bounce + 0.02 * melt_p,
            stamen_deg=18.0 * bounce + 6.0 * melt_p + l_sw * 5.0,
            stamen_sc=1.0 + 0.06 * bounce,
            face_dx=0.0,
            face_dy=lerp(5.5, -2.0, drop) + 3.0 * bounce,
            mouth_y=0.82 + 0.14 * math.sin(min(1.0, p / 0.55) * math.pi),
            face_mode="bliss",
            gaze=(0.0, 0.08 * melt_p),
            blush=0.64 - 0.18 * p,
            breath_puff=breath_puff,
            breath_phase="exhale" if puff_active else "",
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 5. ex_wrist_shake — 绕腕抖手 (circle_cw, shake)
# ---------------------------------------------------------------------------
def ex_wrist_shake(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_br = layered_breath(t)
    l_sw = layered_sway(t)

    if step_phase == "circle_cw":
        # 2 full weighted wrist orbits synchronized with choreography_upper.py
        theta = weighted_orbit(p, turns=2.0, drag_phase=0.45, drag_amp=0.14)
        env = smoother(clamp(p / 0.10)) * smoother(clamp((1.0 - p) / 0.10))
        st, ct = math.sin(theta), math.cos(theta)
        st_r, ct_r = math.sin(theta + 0.55), math.cos(theta + 0.55)

        sx, sy = vol_scale(1.0 + 0.035 * st * env - l_br * 0.008)
        emit_spec = ("pollen", 130.0, 146.0, 2, 0.34) if env > 0.30 else None

        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=(-4.5 + 4.5 * st) * env + l_br * 0.8,
                body_dx=4.5 * ct * env,
                tilt=6.5 * ct * env + l_sw * 1.0,
                shear_x=0.035 * ct * env,
                sx=sx,
                sy=sy,
                arm_l=LimbPose(
                    deg=(-14.0 + 22.0 * st) * env,
                    dx=(-1.0 + 9.0 * ct) * env,
                    dy=(-4.0 + 9.0 * st) * env,
                    sx=1.0 + 0.05 * ct * env,
                    sy=1.0 + 0.05 * st * env,
                ),
                arm_r=LimbPose(
                    deg=(+14.0 - 22.0 * st_r) * env,
                    dx=(+1.0 - 9.0 * ct_r) * env,
                    dy=(-4.0 + 9.0 * st_r) * env,
                    sx=1.0 + 0.05 * ct_r * env,
                    sy=1.0 + 0.05 * st_r * env,
                ),
                foot_l=LimbPose(deg=10.0 * ct * env, dy=-4.0 * max(0.0, st) * env),
                foot_r=LimbPose(deg=-10.0 * ct * env, dy=-4.0 * max(0.0, -st) * env),
                crown_deg=7.5 * ct * env + l_sw * 1.6,
                crown_dx=4.5 * ct * env,
                crown_dy=-4.5 * st * env,
                crown_sc=1.0 + 0.03 * env,
                stamen_deg=18.0 * ct * env + l_sw * 3.2,
                stamen_sc=1.0 + 0.05 * env,
                face_dx=6.0 * ct * env,
                face_dy=-3.5 * st * env,
                mouth_y=0.94 + 0.10 * env,
                face_mode="happy",
                gaze=(0.24 * ct * env, 0.12 * st * env),
                blush=0.34,
                emit_spec=emit_spec,
            )
        )

    # "shake": energetic high-frequency playful hand-flutter driven by `p` (works both live & frozen!)
    env = smoother(clamp(p / 0.08)) * smoother(clamp((1.0 - p) / 0.10))
    # 5.0s * 3.5 Hz = 17.5 cycles matching 3D wrist shake frequency
    ph_l = p * 5.0 * 3.5 * 2.0 * math.pi + 0.35
    ph_r = ph_l + 1.15
    fl_l = 0.72 * math.sin(ph_l) + 0.28 * math.sin(ph_l * 1.65 + 0.6)
    fl_r = 0.72 * math.sin(ph_r) + 0.28 * math.sin(ph_r * 1.65 + 0.6)

    hip_ph = p * 5.0 * 1.4 * math.pi
    hip = math.sin(hip_ph)
    hop = abs(math.sin(hip_ph))

    sx, sy = vol_scale(1.0 + (0.048 * hop - 0.018) * env)
    emit_spec = ("star", 130.0, 142.0, 2, 0.16) if env > 0.28 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=(-9.5 * hop - 2.5) * env,
            body_dx=5.5 * hip * env,
            tilt=(7.0 * hip + 3.0 * fl_l) * env,
            shear_x=(0.042 * hip + 0.018 * fl_l) * env,
            sx=sx,
            sy=sy,
            arm_l=LimbPose(
                deg=(-16.0 + 22.0 * fl_l) * env,
                dx=(-4.0 + 6.0 * math.cos(ph_l)) * env,
                dy=(-4.0 + 9.0 * fl_l) * env,
                sx=1.0 + 0.06 * abs(fl_l) * env,
                sy=1.0 + 0.05 * fl_l * env,
            ),
            arm_r=LimbPose(
                deg=(+16.0 + 22.0 * fl_r) * env,
                dx=(+4.0 - 6.0 * math.cos(ph_r)) * env,
                dy=(-4.0 - 9.0 * fl_r) * env,
                sx=1.0 + 0.06 * abs(fl_r) * env,
                sy=1.0 - 0.05 * fl_r * env,
            ),
            foot_l=LimbPose(deg=(14.0 * hip + 6.0 * hop) * env, dy=-6.0 * hop * env),
            foot_r=LimbPose(deg=(-14.0 * hip + 6.0 * hop) * env, dy=-6.0 * hop * env),
            crown_deg=-(6.5 * hip + 3.0 * fl_l) * env,
            crown_dx=-4.0 * hip * env,
            crown_dy=-5.0 * hop * env,
            crown_sc=1.0 + 0.04 * hop * env,
            stamen_deg=-(14.0 * hip + 12.0 * fl_l) * env,
            stamen_sc=1.0 + 0.08 * hop * env,
            face_dx=5.5 * hip * env,
            face_dy=-4.0 * hop * env,
            mouth_y=0.94 + 0.18 * hop * env,
            face_mode="happy",
            gaze=(0.20 * hip * env, -0.08 * hop * env),
            blush=0.42 * env,
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 6. ex_finger_spread — 握拳弹指 (close, open)
# ---------------------------------------------------------------------------
def ex_finger_spread(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_br = layered_breath(t)
    l_sw = layered_sway(t)

    if step_phase == "close":
        c = pump_drive(p, ant=0.07, drive=0.38, surge=0.14)
        clench = clamp(c, 0.0, 1.0)
        trem = math.sin(t * 18.0) * 0.9 * clench if t != 0.0 else 0.0
        face_mode: FaceMode = "effort" if clench > 0.35 else "happy"

        # Cute compact pear clench: arms neatly tucked inward, adorable > < effort expression!
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=5.5 * clench + l_br * 0.7,
                body_dx=trem * 0.7,
                tilt=-3.5 * clench + trem * 0.7,
                shear_x=-0.025 * clench,
                sx=lerp(1.0, 0.94, clench) - l_br * 0.006,
                sy=lerp(1.0, 0.95, clench) + l_br * 0.006,
                arm_l=LimbPose(
                    deg=20.0 * clench + trem * 1.5,
                    dx=+12.0 * clench,
                    dy=+7.0 * clench,
                    sx=lerp(1.0, 0.95, clench),
                    sy=lerp(1.0, 0.95, clench),
                ),
                arm_r=LimbPose(
                    deg=-20.0 * clench - trem * 1.5,
                    dx=-12.0 * clench,
                    dy=+7.0 * clench,
                    sx=lerp(1.0, 0.95, clench),
                    sy=lerp(1.0, 0.95, clench),
                ),
                foot_l=LimbPose(deg=14.0 * clench, dx=+7.0 * clench, dy=2.0 * clench),
                foot_r=LimbPose(deg=-14.0 * clench, dx=-7.0 * clench, dy=2.0 * clench),
                crown_deg=-3.5 * clench + trem * 1.2,
                crown_dx=0.0,
                crown_dy=5.0 * clench,
                crown_sc=lerp(1.0, 0.96, clench),
                stamen_deg=trem * 4.5 + l_sw * 2.5,
                stamen_sc=lerp(1.0, 0.95, clench),
                face_dx=0.0,
                face_dy=5.0 * clench,
                mouth_y=0.78,
                face_mode=face_mode,
                gaze=(0.0, 0.12 * clench),
                blush=0.34 + 0.24 * clench,
            )
        )

    # "open": joyful floral starburst! Arms spread wide & seamless, crown blooms, stars sparkle!
    o = stretch_melt(p, ant=0.06, drive=0.32, melt=0.16)
    splay = clamp(o, 0.0, 1.0)
    pop = math.sin(clamp((p - 0.06) / 0.32) * math.pi) if 0.06 < p < 0.38 else 0.0
    emit_spec = ("star", 130.0, 140.0, 2, 0.18) if splay > 0.30 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=lerp(5.5, -12.0, splay) - 4.0 * pop + l_br * 0.8,
            body_dx=0.0,
            tilt=2.8 * pop + l_sw * 1.6,
            shear_x=0.02 * pop,
            sx=lerp(0.94, 1.09, splay) + 0.02 * pop,
            sy=lerp(0.95, 1.07, splay) + 0.02 * pop,
            arm_l=LimbPose(
                deg=lerp(18.0, -36.0, splay),
                dx=lerp(+11.0, -9.0, splay),
                dy=lerp(+6.0, -9.0, splay),
                sx=lerp(0.95, 1.09, splay),
                sy=lerp(0.95, 1.08, splay),
            ),
            arm_r=LimbPose(
                deg=lerp(-18.0, +36.0, splay),
                dx=lerp(-11.0, +9.0, splay),
                dy=lerp(+6.0, -9.0, splay),
                sx=lerp(0.95, 1.09, splay),
                sy=lerp(0.95, 1.08, splay),
            ),
            foot_l=LimbPose(
                deg=lerp(12.0, -16.0, splay),
                dx=lerp(+6.0, -2.0, splay),
                dy=-6.0 * pop,
                sx=1.0 + 0.05 * splay,
                sy=1.0 + 0.04 * splay,
            ),
            foot_r=LimbPose(
                deg=lerp(-12.0, +16.0, splay),
                dx=lerp(-6.0, +6.0, splay),
                dy=-6.0 * pop,
                sx=1.0 + 0.05 * splay,
                sy=1.0 + 0.04 * splay,
            ),
            crown_deg=3.5 * pop + l_sw * 2.4,
            crown_dx=0.0,
            crown_dy=lerp(4.5, -5.5, splay),
            crown_sc=lerp(0.96, 1.07, splay) + 0.015 * pop,
            stamen_deg=11.0 * pop + l_sw * 4.8,
            stamen_sc=lerp(0.95, 1.10, splay),
            face_dx=0.0,
            face_dy=lerp(4.5, -6.5, splay),
            mouth_y=0.96 + 0.16 * splay,
            face_mode="open" if p < 0.45 else "happy",
            gaze=(0.0, -0.10 * splay),
            blush=0.36 + 0.20 * splay,
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 7. ex_overhead_reach — 举臂伸懒腰 (up, left, right, down)
# ---------------------------------------------------------------------------
def ex_overhead_reach(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = eye_morph
    l_br = layered_breath(t)
    l_br_r = layered_breath(t - 0.22) if t != 0.0 else 0.0
    l_sw = layered_sway(t)

    if step_phase == "up":
        lift = stretch_melt(p, ant=0.06, drive=0.52, melt=0.18)
        pos_l = max(0.0, lift)
        sx, sy = vol_scale(1.0 + 0.075 * lift - l_br * 0.006)
        # Both pear arms already point UP in rest art -> hike straight UP skyward cleanly!
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=-17.0 * lift + l_br * 0.7,
                body_dx=0.0,
                tilt=l_sw * 1.2,
                shear_x=0.0,
                sx=sx,
                sy=sy,
                arm_l=LimbPose(
                    deg=-8.0 * lift + l_br * 2.0,
                    dx=+3.0 * pos_l,
                    dy=-14.0 * lift,
                    sx=1.0 + 0.04 * pos_l,
                    sy=1.0 + 0.10 * pos_l,
                ),
                arm_r=LimbPose(
                    deg=+6.0 * lift - l_br_r * 2.0,
                    dx=-3.0 * pos_l,
                    dy=-14.0 * lift,
                    sx=1.0 + 0.04 * pos_l,
                    sy=1.0 + 0.10 * pos_l,
                ),
                foot_l=LimbPose(deg=-12.0 * pos_l, dx=+2.0 * pos_l, dy=+5.0 * pos_l, sy=1.0 + 0.05 * pos_l),
                foot_r=LimbPose(deg=+12.0 * pos_l, dx=+2.0 * pos_l, dy=+5.0 * pos_l, sy=1.0 + 0.05 * pos_l),
                crown_deg=l_sw * 2.0,
                crown_dx=0.0,
                crown_dy=-6.0 * lift,
                crown_sc=1.0 + 0.055 * pos_l,
                stamen_deg=l_sw * 4.0,
                stamen_sc=1.0 + 0.10 * pos_l,
                face_dx=0.0,
                face_dy=-8.0 * lift,
                mouth_y=0.94 + 0.14 * pos_l,
                face_mode="happy",
                gaze=(0.0, -0.26 * pos_l),
                blush=0.32 + 0.20 * pos_l,
            )
        )

    if step_phase in ("left", "right"):
        if step_phase == "left":
            bend = -stretch_melt(p, ant=0.06, drive=0.45, melt=0.18)
        else:
            if prev_dir < -0.2:
                bend = wave_transition(p, -0.90, 1.0, ant=0.05, drive=0.52, melt=0.18)
            else:
                bend = stretch_melt(p, ant=0.06, drive=0.45, melt=0.18)

        mag = abs(bend)
        sx, sy = vol_scale(1.07 - 0.015 * mag - l_br * 0.006)

        # Far-side arm stretches high overhead into the bend; near-side arm stays lifted & poised
        if bend <= 0.0:
            arm_l = LimbPose(
                deg=-18.0 * mag - 8.0 * (1.0 - mag) + l_br * 1.8,
                dx=-5.0 * mag + 3.0 * (1.0 - mag),
                dy=-12.0,
                sx=1.04,
                sy=1.08,
            )
            arm_r = LimbPose(
                deg=-10.0 * mag + 6.0 * (1.0 - mag) - l_br_r * 1.8,
                dx=-8.0 * mag - 3.0 * (1.0 - mag),
                dy=-14.0,
                sx=1.04,
                sy=1.10,
            )
        else:
            arm_l = LimbPose(
                deg=+10.0 * mag - 8.0 * (1.0 - mag) + l_br * 1.8,
                dx=+8.0 * mag + 3.0 * (1.0 - mag),
                dy=-14.0,
                sx=1.04,
                sy=1.10,
            )
            arm_r = LimbPose(
                deg=+18.0 * mag + 6.0 * (1.0 - mag) - l_br_r * 1.8,
                dx=+5.0 * mag - 3.0 * (1.0 - mag),
                dy=-12.0,
                sx=1.04,
                sy=1.08,
            )

        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=-15.0 + 2.5 * mag + l_br * 0.7,
                body_dx=10.0 * bend,
                tilt=15.5 * bend + l_sw * 1.1,
                shear_x=0.058 * bend,
                sx=sx,
                sy=sy,
                arm_l=arm_l,
                arm_r=arm_r,
                foot_l=LimbPose(deg=-8.0 + 10.0 * bend, dx=4.0 * bend, dy=4.0),
                foot_r=LimbPose(deg=+8.0 + 10.0 * bend, dx=4.0 * bend, dy=4.0),
                crown_deg=8.5 * bend + l_sw * 1.8,
                crown_dx=5.0 * bend,
                crown_dy=-5.0,
                crown_sc=1.05,
                stamen_deg=24.0 * bend + l_sw * 3.8,
                stamen_sc=1.09,
                face_dx=11.0 * bend,
                face_dy=-6.0,
                mouth_y=0.94,
                face_mode="bliss",
                gaze=(0.32 * bend, -0.18),
                blush=0.52 + 0.14 * mag,
            )
        )

    # "down": wide graceful exhale arc lowering arms smoothly down to relaxed sigh settle
    unbend = smoother(clamp(p / 0.36))
    drop = smoother(clamp(p / 0.70))
    settle = math.sin(((p - 0.58) / 0.30) * math.pi) if 0.58 < p < 0.88 else 0.0
    tail = smooth(clamp((p - 0.66) / 0.34))
    lift = 1.0 - drop
    bend = clamp(prev_dir, -1.0, 1.0) * 0.90 * (1.0 - unbend)
    arc_out = math.sin(drop * math.pi)

    sx, sy = vol_scale(lerp(1.07, 0.985, drop) - 0.035 * settle - 0.01 * tail - l_br * 0.008)
    puff_active = 0.16 < p < 0.82
    bp = clamp((p - 0.16) / 0.66) if puff_active else 0.0
    breath_puff = math.sin(bp * math.pi) * 0.80 if puff_active else 0.0
    emit_spec = ("petal", 130.0, 126.0, 2, 0.28) if 0.12 < p < 0.58 else None

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=lerp(-16.0, 4.5, drop) + 3.0 * settle + 1.5 * tail + l_br * 0.8,
            body_dx=9.5 * bend,
            tilt=14.5 * bend + l_sw * 1.4,
            shear_x=0.052 * bend,
            sx=sx,
            sy=sy,
            arm_l=LimbPose(
                deg=lerp(-8.0, -24.0, arc_out) * (1.0 - drop * 0.5) + l_br * 2.2,
                dx=lerp(+3.0, -4.0, drop) - 5.0 * arc_out,
                dy=lerp(-14.0, +9.0, drop) + 2.0 * settle,
                sx=1.0 + 0.04 * lift,
                sy=1.0 + 0.08 * lift,
            ),
            arm_r=LimbPose(
                deg=lerp(+6.0, +24.0, arc_out) * (1.0 - drop * 0.5) - l_br_r * 2.0,
                dx=lerp(-3.0, +4.0, drop) + 5.0 * arc_out,
                dy=lerp(-14.0, +9.0, drop) + 2.0 * settle,
                sx=1.0 + 0.04 * lift,
                sy=1.0 + 0.08 * lift,
            ),
            foot_l=LimbPose(deg=lerp(-10.0, 4.0, drop) + 8.0 * bend, dy=lerp(4.0, 0.0, drop)),
            foot_r=LimbPose(deg=lerp(+10.0, -4.0, drop) + 8.0 * bend, dy=lerp(4.0, 0.0, drop)),
            crown_deg=8.0 * bend + l_sw * 2.2,
            crown_dx=4.5 * bend,
            crown_dy=lerp(-5.5, 4.0, drop) + 2.5 * settle,
            crown_sc=1.0 + 0.05 * lift,
            stamen_deg=22.0 * bend + l_sw * 4.2,
            stamen_sc=1.0 + 0.08 * lift,
            face_dx=10.0 * bend,
            face_dy=lerp(-7.0, 2.5, drop),
            mouth_y=0.86 + 0.08 * lift,
            face_mode="bliss",
            gaze=(0.22 * bend, 0.05 * drop),
            blush=0.54 - 0.16 * drop,
            breath_puff=breath_puff,
            breath_phase="exhale" if puff_active else "",
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 8. ex_belly_breath — 4-2-6 呼吸 (inhale, hold, exhale)
# ---------------------------------------------------------------------------
def ex_belly_breath(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = (prev_dir, eye_morph)
    l_sw = layered_sway(t)

    if step_phase == "inhale":
        b = _ease_in_out_sine(p)
        emit_spec = ("pollen", 130.0, 142.0, 2, 0.50) if b > 0.25 else None
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=lerp(6.0, -10.0, b),
                body_dx=0.0,
                tilt=lerp(1.5, -3.0, b) + l_sw * 1.1,
                shear_x=-0.020 * b,
                sx=lerp(0.94, 1.10, b),
                sy=lerp(0.95, 1.08, b),
                arm_l=LimbPose(
                    deg=lerp(12.0, -24.0, b),
                    dx=lerp(+8.0, -7.0, b),
                    dy=lerp(+8.0, -8.0, b),
                    sx=lerp(0.96, 1.07, b),
                    sy=lerp(0.97, 1.05, b),
                ),
                arm_r=LimbPose(
                    deg=lerp(-12.0, +24.0, b),
                    dx=lerp(-8.0, +7.5, b),
                    dy=lerp(+8.0, -8.0, b),
                    sx=lerp(0.96, 1.07, b),
                    sy=lerp(0.97, 1.05, b),
                ),
                foot_l=LimbPose(deg=lerp(6.0, -8.0, b), dx=lerp(4.0, -3.0, b)),
                foot_r=LimbPose(deg=lerp(-6.0, +8.0, b), dx=lerp(-4.0, +4.0, b)),
                crown_deg=lerp(2.0, -3.5, b) + l_sw * 1.6,
                crown_dx=0.0,
                crown_dy=lerp(4.5, -5.5, b),
                crown_sc=lerp(0.97, 1.06, b),
                stamen_deg=lerp(4.0, -9.0, b) + l_sw * 3.5,
                stamen_sc=lerp(0.97, 1.08, b),
                face_dx=0.0,
                face_dy=lerp(3.5, -5.5, b),
                mouth_y=0.76 + 0.18 * b,
                face_mode="open",
                gaze=(0.0, -0.14 * b),
                blush=0.24 + 0.28 * b,
                breath_puff=b,
                breath_phase="inhale",
                emit_spec=emit_spec,
            )
        )

    if step_phase == "hold":
        buoy = math.sin(p * math.pi)
        fl = (0.65 * math.sin(t * 2.4) + 0.35 * math.sin(t * 4.8 + 0.5)) if t != 0.0 else 0.0
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=-10.0 - 2.5 * buoy + fl * 0.8,
                body_dx=l_sw * 1.0,
                tilt=-3.0 - 1.0 * buoy + l_sw * 1.2,
                shear_x=-0.020 - 0.010 * buoy,
                sx=1.10 + 0.015 * buoy + fl * 0.008,
                sy=1.08 + 0.012 * buoy - fl * 0.006,
                arm_l=LimbPose(
                    deg=-24.0 - 3.0 * buoy + fl * 1.6,
                    dx=-7.0 - 0.8 * buoy,
                    dy=-8.0 - 2.0 * buoy,
                    sx=1.07 + 0.02 * buoy,
                    sy=1.05 + 0.015 * buoy,
                ),
                arm_r=LimbPose(
                    deg=+24.0 + 3.0 * buoy - fl * 1.6,
                    dx=+7.5 + 0.8 * buoy,
                    dy=-8.0 - 2.0 * buoy,
                    sx=1.07 + 0.02 * buoy,
                    sy=1.05 + 0.015 * buoy,
                ),
                foot_l=LimbPose(deg=-8.0 - 2.0 * buoy, dx=-3.0),
                foot_r=LimbPose(deg=+8.0 + 2.0 * buoy, dx=+4.0),
                crown_deg=-3.5 - 1.0 * buoy + l_sw * 2.0,
                crown_dx=0.0,
                crown_dy=-5.5 - 1.2 * buoy,
                crown_sc=1.06 + 0.015 * buoy,
                stamen_deg=-9.0 - 2.5 * buoy + l_sw * 4.0,
                stamen_sc=1.08 + 0.02 * buoy,
                face_dx=0.0,
                face_dy=-5.5 - 1.2 * buoy,
                mouth_y=0.84 + 0.06 * buoy,
                face_mode="bliss",
                gaze=(0.0, -0.10),
                blush=0.54 + 0.08 * buoy,
                breath_puff=0.95,
                breath_phase="hold",
            )
        )

    # "exhale": long 6-second deep relaxed deflate & shoulder melt
    exh = _ease_in_out_sine(p)
    emit_spec = ("petal", 130.0, 128.0, 2, 0.64) if 0.14 < p < 0.78 else None
    face_mode: FaceMode = "calm_closed" if exh > 0.35 else "bliss"

    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=lerp(-10.0, 7.0, exh),
            body_dx=0.0,
            tilt=lerp(-3.0, 2.5, exh) + l_sw * 1.5,
            shear_x=lerp(-0.020, 0.020, exh),
            sx=lerp(1.10, 0.93, exh),
            sy=lerp(1.08, 0.94, exh),
            arm_l=LimbPose(
                deg=lerp(-24.0, 14.0, exh),
                dx=lerp(-7.0, +9.0, exh),
                dy=lerp(-8.0, +9.0, exh),
                sx=lerp(1.07, 0.96, exh),
                sy=lerp(1.05, 0.97, exh),
            ),
            arm_r=LimbPose(
                deg=lerp(+24.0, -14.0, exh),
                dx=lerp(+7.5, -9.0, exh),
                dy=lerp(-8.0, +9.0, exh),
                sx=lerp(1.07, 0.96, exh),
                sy=lerp(1.05, 0.97, exh),
            ),
            foot_l=LimbPose(deg=lerp(-8.0, 8.0, exh), dx=lerp(-3.0, 4.0, exh)),
            foot_r=LimbPose(deg=lerp(+8.0, -8.0, exh), dx=lerp(+4.0, -4.0, exh)),
            crown_deg=lerp(-3.5, 3.5, exh) + l_sw * 2.2,
            crown_dx=0.0,
            crown_dy=lerp(-5.5, 5.5, exh),
            crown_sc=lerp(1.06, 0.96, exh),
            stamen_deg=lerp(-9.0, 9.0, exh) + l_sw * 4.2,
            stamen_sc=lerp(1.08, 0.96, exh),
            face_dx=0.0,
            face_dy=lerp(-5.5, 4.5, exh),
            mouth_y=0.80 + 0.12 * math.sin(p * math.pi),
            face_mode=face_mode,
            gaze=(0.0, 0.08 * exh),
            blush=0.60 - 0.18 * exh,
            breath_puff=0.0,
            breath_phase="exhale",
            emit_spec=emit_spec,
        )
    )


# ---------------------------------------------------------------------------
# 9. ex_eye_track — 追光护眼 (left, right, close)
# ---------------------------------------------------------------------------
def ex_eye_track(
    step_phase: str,
    p: float,
    t: float,
    prev_dir: float,
    eye_morph: float,
) -> ChibiExerciseTarget:
    _ = prev_dir
    l_br = layered_breath(t * 0.9) if t != 0.0 else 0.0
    l_br_r = layered_breath(t * 0.9 - 0.22) if t != 0.0 else 0.0
    l_sw = layered_sway(t * 0.9) if t != 0.0 else 0.0

    gx, gy = eye_track_screen_normalized(step_phase, p, eye_morph)

    if step_phase == "close":
        arc = math.sin(p * math.pi)
        sx, sy = vol_scale(1.0 - 0.025 * arc - l_br * 0.012)
        return clamp_exercise_target(
            ChibiExerciseTarget(
                bob_y=3.0 * arc + l_br * 1.2,
                body_dx=l_sw * 1.0,
                tilt=l_sw * 1.8,
                shear_x=l_sw * 0.015,
                sx=sx,
                sy=sy,
                arm_l=LimbPose(deg=12.0 + l_br * 2.4, dx=6.0, dy=8.0),
                arm_r=LimbPose(deg=-12.0 - l_br_r * 2.2, dx=-6.0, dy=8.0),
                foot_l=LimbPose(deg=6.0 * arc + l_sw * 2.2),
                foot_r=LimbPose(deg=-6.0 * arc - l_sw * 2.0),
                crown_deg=l_sw * 2.6,
                crown_dx=0.0,
                crown_dy=3.0 * arc,
                crown_sc=1.0,
                stamen_deg=l_sw * 5.0,
                stamen_sc=1.0,
                face_dx=0.0,
                face_dy=3.0 * arc,
                mouth_y=0.82,
                face_mode="calm_closed",
                gaze=(0.0, -0.08),
                blush=0.46 + 0.12 * arc,
            )
        )

    # "left" & "right": calm steady head ("头不动") while wide glossy irises track the orb 1:1!
    sx, sy = vol_scale(1.0 - l_br * 0.012)
    return clamp_exercise_target(
        ChibiExerciseTarget(
            bob_y=gy * 3.0 + l_br * 1.2,
            body_dx=gx * 3.5,
            tilt=gx * 4.5 + l_sw * 0.7,
            shear_x=gx * 0.025,
            sx=sx,
            sy=sy,
            arm_l=LimbPose(deg=-8.0 + gx * 6.0 + l_br * 2.0, dx=gx * 5.0, dy=gy * 4.0),
            arm_r=LimbPose(deg=+8.0 + gx * 6.0 - l_br_r * 1.8, dx=gx * 5.0, dy=gy * 4.0),
            foot_l=LimbPose(deg=gx * 6.0 + l_sw * 2.0),
            foot_r=LimbPose(deg=gx * 6.0 - l_sw * 1.8),
            crown_deg=gx * 6.0 + l_sw * 1.4,
            crown_dx=gx * 4.0,
            crown_dy=gy * 3.5,
            crown_sc=1.0,
            stamen_deg=gx * 16.0 + l_sw * 3.2,
            stamen_sc=1.0,
            face_dx=gx * 10.0,
            face_dy=gy * 5.5,
            mouth_y=0.88 + 0.06 * abs(gx),
            face_mode="open",
            gaze=(gx, gy),
            blush=0.30,
        )
    )


UPPER_CHIBI_CHOREO: dict[str, ChibiChoreoFn] = {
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
