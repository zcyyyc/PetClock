"""Pop Mart × Jellycat 3D flocked plushie 17-frame Live 2.5D rig for 软萌小熊猫 (`red_panda`).

Uses 17 transparent 512x512 3D velvet plushie PNG sprites in `assets/pets/red_panda/`
driven by `SpriteAnimalRig` (`Live25DMeshEngine` 60 FPS GPU soft-body deformation with
elastic frame-swap recoil and pixel-aligned mipmapped CPU fallback).
"""

from __future__ import annotations

import math
from typing import Callable

from PyQt6.QtGui import QColor, QPainter

from .base import (
    BASE_CX,
    AnimalPoseTargets,
    AnimalRenderState,
    clamp,
    draw_action_lines,
    smoothstep,
)
from .sprite_rig import ActionChoreo, BonePose, FrameAnatomy, RigAnatomy, SpriteAnimalRig


def _smootherstep_local(x: float) -> float:
    """C2-continuous quintic smootherstep on `[0.0, 1.0]`."""
    u = clamp(x, 0.0, 1.0)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


class RedPandaRig(SpriteAnimalRig):
    """Multi-frame Pop Mart × Jellycat 3D flocked plushie sprite rig for 软萌小熊猫."""

    style_key: str = "red_panda"
    exhale_mouth_xy: tuple[float, float] = (118.0, 128.0)
    tear_xy: tuple[float, float] = (122.0, 114.0)

    def custom_handles_rest_nest(self) -> bool:
        return True

    anatomy: RigAnatomy = RigAnatomy(
        head_pivot_uv=(0.44, 0.48),
        head_radius_uv=0.30,
        ear_l_uv=(0.29, 0.83),
        ear_l_pivot_uv=(0.32, 0.76),
        ear_r_uv=(0.61, 0.83),
        ear_r_pivot_uv=(0.57, 0.76),
        ear_radius_uv=0.14,
        ear_strength=1.0,
        tail_uv=(0.76, 0.36),
        tail_pivot_uv=(0.64, 0.28),
        tail_radius_uv=0.22,
        tail_strength=1.0,
        paw_l_uv=(0.21, 0.47),
        paw_l_pivot_uv=(0.32, 0.46),
        paw_r_uv=(0.57, 0.34),
        paw_r_pivot_uv=(0.57, 0.46),
        paw_radius_uv=0.14,
        paw_strength=1.0,
        muzzle_uv=(0.39, 0.60),
        muzzle_radius_uv=0.12,
        eye_l_uv=(0.34, 0.66),
        eye_r_uv=(0.50, 0.66),
        eye_radius_uv=0.06,
        foot_lock_v=0.09,
        frame_anatomy={
            "happy": FrameAnatomy(
                head_pivot_uv=(0.44, 0.48),
                ear_l_uv=(0.29, 0.83),
                ear_r_uv=(0.61, 0.83),
                tail_uv=(0.76, 0.36),
                tail_pivot_uv=(0.64, 0.28),
                tail_radius_uv=0.22,
                paw_l_uv=(0.21, 0.47),
                paw_l_pivot_uv=(0.32, 0.46),
                paw_r_uv=(0.57, 0.34),
                paw_r_pivot_uv=(0.57, 0.46),
            ),
            "walk_hop": FrameAnatomy(
                head_pivot_uv=(0.44, 0.49),
                ear_l_uv=(0.28, 0.84),
                ear_r_uv=(0.58, 0.84),
                tail_uv=(0.78, 0.40),
                tail_pivot_uv=(0.65, 0.28),
                tail_radius_uv=0.22,
                paw_l_uv=(0.19, 0.49),
                paw_l_pivot_uv=(0.32, 0.46),
                paw_r_uv=(0.66, 0.45),
                paw_r_pivot_uv=(0.56, 0.46),
                foot_lock_v=0.0,
            ),
            "sleepy_rest": FrameAnatomy(
                head_pivot_uv=(0.36, 0.40),
                head_radius_uv=0.26,
                ear_l_uv=(0.17, 0.57),
                ear_r_uv=(0.45, 0.67),
                tail_uv=(0.66, 0.29),
                tail_pivot_uv=(0.55, 0.30),
                tail_radius_uv=0.22,
                muzzle_uv=(0.34, 0.40),
                eye_l_uv=(0.28, 0.45),
                eye_r_uv=(0.41, 0.47),
                paw_strength=0.10,
                prop_lock_rect=(0.06, 0.06, 0.94, 0.22),
                motion_scale=0.65,
            ),
            "yawn_stretch": FrameAnatomy(
                head_pivot_uv=(0.46, 0.50),
                ear_l_uv=(0.32, 0.83),
                ear_r_uv=(0.64, 0.82),
                tail_uv=(0.76, 0.30),
                tail_pivot_uv=(0.63, 0.24),
                tail_radius_uv=0.21,
                paw_l_uv=(0.22, 0.53),
                paw_l_pivot_uv=(0.34, 0.48),
                paw_r_uv=(0.72, 0.52),
                paw_r_pivot_uv=(0.58, 0.48),
                muzzle_uv=(0.43, 0.60),
                eye_l_uv=(0.36, 0.67),
                eye_r_uv=(0.54, 0.67),
            ),
            "grabbed": FrameAnatomy(
                head_pivot_uv=(0.48, 0.56),
                head_radius_uv=0.24,
                ear_l_uv=(0.35, 0.84),
                ear_r_uv=(0.61, 0.84),
                tail_uv=(0.64, 0.18),
                tail_pivot_uv=(0.58, 0.34),
                tail_radius_uv=0.18,
                paw_l_uv=(0.35, 0.40),
                paw_r_uv=(0.60, 0.40),
                muzzle_uv=(0.43, 0.65),
                eye_l_uv=(0.38, 0.71),
                eye_r_uv=(0.54, 0.71),
                foot_lock_v=0.0,
            ),
            "cry_pout": FrameAnatomy(
                head_pivot_uv=(0.45, 0.49),
                paw_l_uv=(0.27, 0.50),
                paw_l_pivot_uv=(0.32, 0.36),
                paw_r_uv=(0.54, 0.50),
                paw_r_pivot_uv=(0.52, 0.36),
                tail_uv=(0.74, 0.34),
                tail_pivot_uv=(0.62, 0.26),
                muzzle_uv=(0.39, 0.60),
                eye_l_uv=(0.34, 0.66),
                eye_r_uv=(0.51, 0.66),
            ),
            "exercise_up": FrameAnatomy(
                head_pivot_uv=(0.48, 0.50),
                ear_l_uv=(0.32, 0.83),
                ear_r_uv=(0.64, 0.83),
                paw_l_uv=(0.20, 0.60),
                paw_l_pivot_uv=(0.34, 0.48),
                paw_r_uv=(0.75, 0.60),
                paw_r_pivot_uv=(0.60, 0.48),
                tail_uv=(0.78, 0.36),
                tail_pivot_uv=(0.66, 0.26),
                muzzle_uv=(0.47, 0.61),
                eye_l_uv=(0.38, 0.67),
                eye_r_uv=(0.57, 0.67),
            ),
            "exercise_lean": FrameAnatomy(
                head_pivot_uv=(0.42, 0.46),
                ear_l_uv=(0.18, 0.72),
                ear_r_uv=(0.53, 0.82),
                paw_l_uv=(0.28, 0.34),
                paw_l_pivot_uv=(0.36, 0.44),
                paw_r_uv=(0.67, 0.72),
                paw_r_pivot_uv=(0.57, 0.50),
                tail_uv=(0.82, 0.34),
                tail_pivot_uv=(0.68, 0.26),
                muzzle_uv=(0.43, 0.58),
                eye_l_uv=(0.35, 0.64),
                eye_r_uv=(0.50, 0.67),
            ),
            "scare_a": FrameAnatomy(
                head_pivot_uv=(0.46, 0.49),
                ear_l_uv=(0.30, 0.83),
                ear_r_uv=(0.62, 0.83),
                paw_l_uv=(0.18, 0.46),
                paw_l_pivot_uv=(0.33, 0.48),
                paw_r_uv=(0.66, 0.44),
                paw_r_pivot_uv=(0.57, 0.48),
                paw_radius_uv=0.15,
                tail_uv=(0.78, 0.36),
                tail_pivot_uv=(0.66, 0.28),
                tail_radius_uv=0.22,
                muzzle_uv=(0.42, 0.60),
                eye_l_uv=(0.37, 0.66),
                eye_r_uv=(0.52, 0.66),
            ),
            "scare_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.50),
                ear_l_uv=(0.31, 0.83),
                ear_r_uv=(0.64, 0.83),
                paw_l_uv=(0.17, 0.53),
                paw_l_pivot_uv=(0.34, 0.48),
                paw_r_uv=(0.74, 0.53),
                paw_r_pivot_uv=(0.58, 0.48),
                paw_radius_uv=0.16,
                tail_uv=(0.79, 0.30),
                tail_pivot_uv=(0.68, 0.24),
                tail_radius_uv=0.21,
                muzzle_uv=(0.46, 0.60),
                eye_l_uv=(0.38, 0.66),
                eye_r_uv=(0.55, 0.66),
            ),
            "tailhug_a": FrameAnatomy(
                head_pivot_uv=(0.47, 0.50),
                ear_l_uv=(0.32, 0.83),
                ear_r_uv=(0.65, 0.83),
                tail_uv=(0.34, 0.26),
                tail_pivot_uv=(0.54, 0.26),
                tail_radius_uv=0.22,
                paw_l_uv=(0.34, 0.38),
                paw_r_uv=(0.60, 0.38),
                muzzle_uv=(0.42, 0.61),
                eye_l_uv=(0.37, 0.67),
                eye_r_uv=(0.53, 0.67),
            ),
            "tailhug_b": FrameAnatomy(
                head_pivot_uv=(0.46, 0.49),
                ear_l_uv=(0.30, 0.82),
                ear_r_uv=(0.62, 0.84),
                tail_uv=(0.69, 0.44),
                tail_pivot_uv=(0.60, 0.26),
                tail_radius_uv=0.22,
                paw_l_uv=(0.41, 0.34),
                paw_r_uv=(0.57, 0.36),
                muzzle_uv=(0.46, 0.59),
                eye_l_uv=(0.39, 0.65),
                eye_r_uv=(0.53, 0.66),
            ),
            "apple_a": FrameAnatomy(
                head_pivot_uv=(0.44, 0.49),
                ear_l_uv=(0.29, 0.84),
                ear_r_uv=(0.60, 0.84),
                tail_uv=(0.74, 0.34),
                tail_pivot_uv=(0.62, 0.26),
                tail_radius_uv=0.22,
                paw_l_uv=(0.28, 0.40),
                paw_l_pivot_uv=(0.32, 0.46),
                paw_r_uv=(0.48, 0.42),
                paw_r_pivot_uv=(0.54, 0.46),
                muzzle_uv=(0.38, 0.60),
                muzzle_radius_uv=0.14,
                eye_l_uv=(0.33, 0.66),
                eye_r_uv=(0.49, 0.66),
            ),
            "apple_b": FrameAnatomy(
                head_pivot_uv=(0.44, 0.49),
                ear_l_uv=(0.29, 0.84),
                ear_r_uv=(0.60, 0.84),
                tail_uv=(0.74, 0.34),
                tail_pivot_uv=(0.62, 0.26),
                tail_radius_uv=0.22,
                paw_l_uv=(0.28, 0.40),
                paw_l_pivot_uv=(0.32, 0.46),
                paw_r_uv=(0.48, 0.42),
                paw_r_pivot_uv=(0.54, 0.46),
                muzzle_uv=(0.38, 0.60),
                muzzle_radius_uv=0.14,
                eye_l_uv=(0.33, 0.66),
                eye_r_uv=(0.49, 0.66),
            ),
            "leafroll_a": FrameAnatomy(
                head_pivot_uv=(0.58, 0.46),
                head_radius_uv=0.25,
                ear_l_uv=(0.52, 0.78),
                ear_r_uv=(0.82, 0.69),
                tail_uv=(0.20, 0.38),
                tail_pivot_uv=(0.34, 0.26),
                tail_radius_uv=0.20,
                paw_l_uv=(0.42, 0.40),
                paw_r_uv=(0.62, 0.38),
                muzzle_uv=(0.61, 0.54),
                eye_l_uv=(0.54, 0.60),
                eye_r_uv=(0.68, 0.60),
                foot_lock_v=0.0,
            ),
            "leafroll_c": FrameAnatomy(
                foot_lock_v=0.0,
                motion_scale=0.35,
            ),
            "leafroll_b": FrameAnatomy(
                head_pivot_uv=(0.44, 0.48),
                head_radius_uv=0.31,
                ear_l_uv=(0.24, 0.80),
                ear_r_uv=(0.60, 0.80),
                tail_uv=(0.78, 0.30),
                tail_pivot_uv=(0.64, 0.26),
                tail_radius_uv=0.20,
                paw_l_uv=(0.28, 0.36),
                paw_r_uv=(0.54, 0.34),
                muzzle_uv=(0.38, 0.58),
                eye_l_uv=(0.33, 0.64),
                eye_r_uv=(0.49, 0.64),
            ),
        },
    )

    def compute_bone_motion(self, st: AnimalRenderState, frame_key: str) -> BonePose | None:
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)
        t = st.t

        if pose == "panda_scare_pose":
            # Iconic fierce-cute red panda scare stand: waving raised front paws + proud fluffy tail puff!
            env = smoothstep(p / 0.09) * smoothstep((1.0 - p) / 0.12)
            w = math.sin(t * 11.5)
            b_k = smoothstep((p - 0.38) / 0.10)
            return BonePose(
                head_rot_deg=6.5 * math.sin(t * 5.8) * env,
                head_dy=(0.014 * b_k + 0.008 * abs(w)) * env,
                head_pitch_deg=-5.0 * b_k * env,
                ear_l_rot_deg=(-10.0 + 10.0 * w) * env,
                ear_r_rot_deg=(10.0 - 10.0 * w) * env,
                tail_rot_deg=(24.0 * math.sin(t * 9.5)) * env,
                tail_sway_x=0.048 * math.sin(t * 9.5) * env,
                tail_sway_y=0.020 * abs(math.sin(t * 9.5)) * env,
                paw_l_rot_deg=(26.0 * (0.35 + 0.65 * w)) * env,
                paw_r_rot_deg=(-26.0 * (0.35 - 0.65 * w)) * env,
                paw_l_dy=(0.028 * b_k + 0.024 * max(0.0, w)) * env,
                paw_r_dy=(0.028 * b_k + 0.024 * max(0.0, -w)) * env,
                paw_l_dx=-0.014 * b_k * env,
                paw_r_dx=0.014 * b_k * env,
                chest_pant=(0.35 * b_k + 0.25 * abs(w)) * env,
            )

        if pose == "panda_tail_hug":
            # Cozy nuzzle into HUGE striped fluffy tail with gentle rocking sway!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.13)
            hug = math.sin(t * 4.8)
            sq = 0.5 - 0.5 * math.cos(t * 6.4)
            b_k = smoothstep((p - 0.36) / 0.12)
            return BonePose(
                head_rot_deg=(9.0 * hug + 4.0 * b_k) * env,
                head_dy=-0.010 * sq * env,
                ear_l_rot_deg=11.0 * math.sin(t * 8.0) * env,
                ear_r_rot_deg=-11.0 * math.sin(t * 8.0 + 0.5) * env,
                tail_rot_deg=(18.0 * hug + 8.0 * sq) * env,
                tail_sway_x=0.042 * hug * env,
                tail_sway_y=0.022 * sq * env,
                paw_l_dx=0.016 * sq * env,
                paw_r_dx=-0.016 * sq * env,
                paw_l_dy=0.012 * sq * env,
                paw_r_dy=0.012 * sq * env,
                eye_squint=0.45 * b_k * env,
                chest_pant=0.22 * math.sin(t * 4.0) * env,
            )

        if pose == "panda_apple_munch":
            # Crisp apple chewing + nimble apple-holding paws + happy striped-tail swish!
            env = smoothstep(p / 0.09) * smoothstep((1.0 - p) / 0.12)
            chew = math.sin(t * 13.0)
            return BonePose(
                head_rot_deg=4.5 * math.sin(t * 4.4) * env,
                head_pitch_deg=5.0 * math.cos(t * 13.0) * env,
                ear_l_rot_deg=9.0 * math.sin(t * 8.2) * env,
                ear_r_rot_deg=-9.0 * math.sin(t * 8.2 + 0.7) * env,
                tail_rot_deg=24.0 * math.sin(t * 10.0) * env,
                tail_sway_x=0.048 * math.sin(t * 10.0) * env,
                paw_l_dy=0.020 * (0.5 + 0.5 * math.cos(t * 13.0)) * env,
                paw_r_dy=0.020 * (0.5 - 0.5 * math.cos(t * 13.0)) * env,
                paw_l_rot_deg=10.0 * chew * env,
                paw_r_rot_deg=-10.0 * chew * env,
                muzzle_chew=0.95 * chew * env,
                muzzle_squish_x=0.14 * max(0.0, chew) * env,
                muzzle_squish_y=-0.10 * max(0.0, chew) * env,
                eye_squint=0.28 * env,
            )

        if pose == "panda_leaf_roll":
            # Tuck tail & ears during the 360 somersault, then pop upright waving tail with maple leaf hat!
            env = smoothstep(p / 0.08) * smoothstep((1.0 - p) / 0.12)
            if p < 0.52:
                return BonePose(
                    head_pitch_deg=10.0 * env,
                    ear_l_rot_deg=18.0 * env,
                    ear_r_rot_deg=-18.0 * env,
                    tail_rot_deg=-16.0 * env,
                    tail_sway_x=0.022 * math.sin(t * 12.0) * env,
                    paw_l_rot_deg=16.0 * env,
                    paw_r_rot_deg=-16.0 * env,
                    spine_wave_amp=0.022 * env,
                    spine_wave_freq=2.8,
                    spine_wave_phase=t * 9.0,
                )
            settle = math.sin(t * 8.2)
            return BonePose(
                head_rot_deg=6.5 * settle * env,
                head_dy=0.010 * abs(settle) * env,
                ear_l_rot_deg=11.0 * math.sin(t * 12.0) * env,
                ear_r_rot_deg=-11.0 * math.sin(t * 12.0 + 0.4) * env,
                tail_rot_deg=26.0 * math.sin(t * 14.0) * env,
                tail_sway_x=0.052 * math.sin(t * 14.0) * env,
                paw_l_dy=0.018 * max(0.0, settle) * env,
                paw_r_dy=0.018 * max(0.0, -settle) * env,
                eye_squint=0.28 * env,
            )

        return None

    actions: dict[str, ActionChoreo] = {
        "panda_scare_pose": ActionChoreo(
            frame_a="scare_a",
            frame_b="scare_b",
            loop_seq=("scare_c", "scare_a"),
            loop_cycles=1.5,
            seq=("scare_b", "scare_d", "scare_b", "scare_d"),
            mode="story",
            a_start=0.09,
            b_start=0.40,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=6,
            bob_a=1.8,
            bob_b=-8.0,
            tilt_a=-3.0,
            tilt_b=3.5,
            sx_a=1.028,
            sy_a=0.972,
            sx_b=0.972,
            sy_b=1.028,
            sway_amp=0.020,
            badge_b="excl",
            blush=0.28,
            rim_rgb=(1.0, 0.62, 0.30),
        ),
        "panda_tail_hug": ActionChoreo(
            frame_a="tailhug_a",
            frame_b="tailhug_b",
            seq=("tailhug_c", "tailhug_a", "tailhug_b", "tailhug_d", "tailhug_b"),
            mode="story",
            a_start=0.09,
            b_start=0.43,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="heart",
            burst_count=6,
            bob_a=0.8,
            bob_b=1.6,
            tilt_a=-3.5,
            tilt_b=3.5,
            sx_a=1.024,
            sy_a=0.976,
            sx_b=1.028,
            sy_b=0.972,
            sway_amp=0.018,
            blush=0.65,
            rim_rgb=(1.0, 0.72, 0.62),
        ),
        "panda_apple_munch": ActionChoreo(
            frame_a="apple_a",
            frame_b="apple_b",
            seq=("apple_a", "apple_c", "apple_d", "apple_b"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=3.0,
            a_start=0.09,
            b_start=0.45,
            end_recover=0.82,
            end_frame="happy",
            burst_kind="star",
            burst_count=4,
            bob_a=0.4,
            bob_b=-2.2,
            tilt_a=-2.4,
            tilt_b=2.6,
            sx_a=1.020,
            sy_a=0.980,
            sx_b=1.024,
            sy_b=0.976,
            sway_amp=0.014,
            blush=0.45,
            rim_rgb=(1.0, 0.76, 0.46),
        ),
        "panda_leaf_roll": ActionChoreo(
            frame_a="leafroll_a",
            frame_b="leafroll_b",
            seq=("leafroll_a", "leafroll_c", "leafroll_b", "leafroll_d"),
            mode="story",
            a_start=0.08,
            b_start=0.52,
            end_recover=0.84,
            end_frame="leafroll_d",
            burst_kind="petal",
            burst_count=7,
            secondary_burst_kind="star",
            bob_a=-8.5,
            bob_b=-2.2,
            tilt_a=-4.0,
            tilt_b=3.2,
            sx_a=0.974,
            sy_a=1.026,
            sx_b=1.024,
            sy_b=0.976,
            sway_amp=0.018,
            roll_360=True,
            roll_end=0.52,
            blush=0.42,
            rim_rgb=(1.0, 0.64, 0.30),
        ),
    }

    def compute_pose_targets(
        self,
        pose: str,
        p: float,
        t: float,
        dt: float,
        gaze_x: float,
        gaze_y: float,
        snap_immediate: bool,
        emit_fn: Callable[[str, float, float, int], None],
    ) -> AnimalPoseTargets | None:
        return super().compute_pose_targets(
            pose, p, t, dt, gaze_x, gaze_y, snap_immediate, emit_fn
        )

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        # Subtle radial comic emphasis lines during peak scare pose (`scare_b`)
        if st.pose == "panda_scare_pose":
            p = clamp(st.action_progress, 0.0, 1.0)
            if 0.43 <= p <= 0.85:
                fade_in = smoothstep((p - 0.43) / 0.09)
                fade_out = 1.0 - smoothstep((p - 0.75) / 0.10)
                env = fade_in * fade_out
                if env > 0.03:
                    draw_action_lines(
                        painter,
                        cx=BASE_CX,
                        cy=136.0,
                        radius_in=84.0,
                        radius_out=116.0,
                        count=14,
                        color=QColor(236, 118, 66, int(170 * env)),
                        t=st.t,
                    )
