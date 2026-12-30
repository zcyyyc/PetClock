"""3D Flocked Plushie (Pop Mart x Jellycat) 17-frame Live 2.5D Shiba Inu ("奶黄柴犬").

Powered by 17 halo-free transparent 512x512 3D flocked plushie sprites in
`assets/pets/shiba/` and 60 FPS GPU matte-velvet soft-body deformation
(`Live25DMeshEngine` via `SpriteAnimalRig`).
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QRadialGradient

from .base import AnimalRenderState, clamp, draw_sparkle_star, smoothstep
from .sprite_rig import ActionChoreo, BonePose, FrameAnatomy, RigAnatomy, SpriteAnimalRig


class ShibaRig(SpriteAnimalRig):
    """Multi-frame Pop Mart × Jellycat 3D flocked plushie sprite rig for 奶黄柴犬."""

    style_key: str = "shiba"
    exhale_mouth_xy: tuple[float, float] = (112.0, 131.0)
    tear_xy: tuple[float, float] = (118.0, 125.0)

    def custom_handles_rest_nest(self) -> bool:
        return True

    anatomy: RigAnatomy = RigAnatomy(
        head_pivot_uv=(0.45, 0.47),
        head_radius_uv=0.30,
        ear_l_uv=(0.35, 0.84),
        ear_l_pivot_uv=(0.37, 0.76),
        ear_r_uv=(0.61, 0.83),
        ear_r_pivot_uv=(0.57, 0.76),
        ear_radius_uv=0.14,
        ear_strength=1.0,
        tail_uv=(0.74, 0.28),
        tail_pivot_uv=(0.65, 0.28),
        tail_radius_uv=0.14,
        tail_strength=1.0,
        paw_l_uv=(0.32, 0.16),
        paw_l_pivot_uv=(0.35, 0.28),
        paw_r_uv=(0.61, 0.16),
        paw_r_pivot_uv=(0.57, 0.28),
        paw_radius_uv=0.13,
        paw_strength=1.0,
        muzzle_uv=(0.40, 0.62),
        muzzle_radius_uv=0.12,
        eye_l_uv=(0.35, 0.68),
        eye_r_uv=(0.52, 0.67),
        eye_radius_uv=0.06,
        foot_lock_v=0.09,
        frame_anatomy={
            "happy": FrameAnatomy(
                head_pivot_uv=(0.50, 0.46),
                ear_l_uv=(0.37, 0.83),
                ear_l_pivot_uv=(0.40, 0.75),
                ear_r_uv=(0.63, 0.83),
                ear_r_pivot_uv=(0.60, 0.75),
                paw_l_uv=(0.38, 0.40),
                paw_l_pivot_uv=(0.36, 0.28),
                paw_r_uv=(0.61, 0.40),
                paw_r_pivot_uv=(0.61, 0.28),
                muzzle_uv=(0.45, 0.62),
                eye_l_uv=(0.38, 0.68),
                eye_r_uv=(0.55, 0.68),
                tail_uv=(0.74, 0.27),
                tail_pivot_uv=(0.66, 0.27),
            ),
            "walk_hop": FrameAnatomy(
                head_pivot_uv=(0.40, 0.44),
                ear_l_uv=(0.25, 0.83),
                ear_l_pivot_uv=(0.29, 0.75),
                ear_r_uv=(0.52, 0.83),
                ear_r_pivot_uv=(0.49, 0.75),
                tail_uv=(0.78, 0.62),
                tail_pivot_uv=(0.70, 0.50),
                tail_radius_uv=0.16,
                paw_l_uv=(0.18, 0.18),
                paw_l_pivot_uv=(0.32, 0.30),
                paw_r_uv=(0.46, 0.16),
                paw_r_pivot_uv=(0.50, 0.30),
                paw_radius_uv=0.14,
                muzzle_uv=(0.29, 0.56),
                eye_l_uv=(0.24, 0.64),
                eye_r_uv=(0.41, 0.63),
                foot_lock_v=0.0,
            ),
            "sleepy_rest": FrameAnatomy(
                head_pivot_uv=(0.40, 0.39),
                head_radius_uv=0.22,
                ear_l_uv=(0.20, 0.54),
                ear_l_pivot_uv=(0.26, 0.50),
                ear_r_uv=(0.38, 0.64),
                ear_r_pivot_uv=(0.37, 0.56),
                tail_uv=(0.78, 0.36),
                tail_pivot_uv=(0.68, 0.36),
                muzzle_uv=(0.30, 0.44),
                eye_l_uv=(0.26, 0.47),
                eye_r_uv=(0.36, 0.49),
                paw_strength=0.15,
                prop_lock_rect=(0.06, 0.06, 0.94, 0.24),
                motion_scale=0.65,
            ),
            "yawn_stretch": FrameAnatomy(
                head_pivot_uv=(0.40, 0.40),
                head_radius_uv=0.26,
                ear_l_uv=(0.24, 0.65),
                ear_l_pivot_uv=(0.29, 0.58),
                ear_r_uv=(0.48, 0.68),
                ear_r_pivot_uv=(0.46, 0.60),
                tail_uv=(0.72, 0.72),
                tail_pivot_uv=(0.69, 0.56),
                tail_radius_uv=0.18,
                paw_l_uv=(0.20, 0.14),
                paw_l_pivot_uv=(0.32, 0.26),
                paw_r_uv=(0.44, 0.14),
                paw_r_pivot_uv=(0.48, 0.26),
                muzzle_uv=(0.31, 0.40),
                eye_l_uv=(0.26, 0.49),
                eye_r_uv=(0.41, 0.49),
            ),
            "grabbed": FrameAnatomy(
                head_pivot_uv=(0.50, 0.51),
                head_radius_uv=0.25,
                ear_l_uv=(0.34, 0.84),
                ear_l_pivot_uv=(0.38, 0.77),
                ear_r_uv=(0.61, 0.84),
                ear_r_pivot_uv=(0.57, 0.77),
                tail_uv=(0.70, 0.31),
                tail_pivot_uv=(0.63, 0.30),
                paw_l_uv=(0.35, 0.14),
                paw_l_pivot_uv=(0.39, 0.28),
                paw_r_uv=(0.60, 0.14),
                paw_r_pivot_uv=(0.56, 0.28),
                muzzle_uv=(0.44, 0.64),
                eye_l_uv=(0.38, 0.70),
                eye_r_uv=(0.54, 0.70),
                foot_lock_v=0.0,
            ),
            "cry_pout": FrameAnatomy(
                head_pivot_uv=(0.46, 0.48),
                ear_l_uv=(0.27, 0.76),
                ear_l_pivot_uv=(0.34, 0.82),
                ear_r_uv=(0.67, 0.76),
                ear_r_pivot_uv=(0.60, 0.82),
                eye_l_uv=(0.36, 0.66),
                eye_r_uv=(0.53, 0.66),
                muzzle_uv=(0.41, 0.60),
            ),
            "exercise_up": FrameAnatomy(
                head_pivot_uv=(0.50, 0.47),
                ear_l_uv=(0.36, 0.83),
                ear_l_pivot_uv=(0.39, 0.76),
                ear_r_uv=(0.64, 0.83),
                ear_r_pivot_uv=(0.61, 0.76),
                paw_l_uv=(0.24, 0.60),
                paw_l_pivot_uv=(0.36, 0.48),
                paw_r_uv=(0.76, 0.60),
                paw_r_pivot_uv=(0.64, 0.48),
                paw_radius_uv=0.13,
                tail_uv=(0.73, 0.28),
                tail_pivot_uv=(0.66, 0.28),
                muzzle_uv=(0.50, 0.62),
                eye_l_uv=(0.41, 0.67),
                eye_r_uv=(0.59, 0.67),
            ),
            "exercise_lean": FrameAnatomy(
                head_pivot_uv=(0.46, 0.45),
                ear_l_uv=(0.25, 0.74),
                ear_l_pivot_uv=(0.30, 0.69),
                ear_r_uv=(0.54, 0.82),
                ear_r_pivot_uv=(0.50, 0.75),
                paw_l_uv=(0.32, 0.34),
                paw_l_pivot_uv=(0.39, 0.41),
                paw_r_uv=(0.72, 0.72),
                paw_r_pivot_uv=(0.61, 0.50),
                tail_uv=(0.77, 0.34),
                tail_pivot_uv=(0.68, 0.34),
                muzzle_uv=(0.46, 0.58),
                eye_l_uv=(0.38, 0.64),
                eye_r_uv=(0.53, 0.66),
            ),
            "airplane_a": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                ear_l_uv=(0.25, 0.80),
                ear_l_pivot_uv=(0.36, 0.79),
                ear_r_uv=(0.73, 0.80),
                ear_r_pivot_uv=(0.62, 0.79),
                ear_radius_uv=0.16,
                tail_uv=(0.75, 0.28),
                tail_pivot_uv=(0.66, 0.28),
                muzzle_uv=(0.42, 0.64),
                eye_l_uv=(0.37, 0.70),
                eye_r_uv=(0.56, 0.69),
            ),
            "airplane_b": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                ear_l_uv=(0.25, 0.80),
                ear_l_pivot_uv=(0.36, 0.79),
                ear_r_uv=(0.73, 0.80),
                ear_r_pivot_uv=(0.62, 0.79),
                ear_radius_uv=0.16,
                tail_uv=(0.75, 0.28),
                tail_pivot_uv=(0.66, 0.28),
                muzzle_uv=(0.46, 0.64),
                eye_l_uv=(0.37, 0.70),
                eye_r_uv=(0.56, 0.69),
            ),
            "chase_a": FrameAnatomy(
                head_pivot_uv=(0.46, 0.47),
                ear_l_uv=(0.28, 0.78),
                ear_l_pivot_uv=(0.33, 0.72),
                ear_r_uv=(0.48, 0.84),
                ear_r_pivot_uv=(0.46, 0.77),
                tail_uv=(0.78, 0.64),
                tail_pivot_uv=(0.72, 0.50),
                tail_radius_uv=0.17,
                muzzle_uv=(0.55, 0.59),
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.54, 0.66),
            ),
            "chase_b": FrameAnatomy(
                head_pivot_uv=(0.45, 0.54),
                head_radius_uv=0.25,
                ear_l_uv=(0.24, 0.78),
                ear_l_pivot_uv=(0.29, 0.72),
                ear_r_uv=(0.50, 0.84),
                ear_r_pivot_uv=(0.48, 0.76),
                tail_uv=(0.73, 0.44),
                tail_pivot_uv=(0.63, 0.30),
                tail_radius_uv=0.19,
                paw_l_uv=(0.38, 0.41),
                paw_l_pivot_uv=(0.34, 0.30),
                paw_r_uv=(0.64, 0.36),
                paw_r_pivot_uv=(0.58, 0.25),
                muzzle_uv=(0.55, 0.58),
                eye_l_uv=(0.38, 0.63),
                eye_r_uv=(0.50, 0.63),
            ),
            "chase_c": FrameAnatomy(
                head_pivot_uv=(0.54, 0.47),
                ear_l_uv=(0.52, 0.84),
                ear_l_pivot_uv=(0.54, 0.77),
                ear_r_uv=(0.72, 0.78),
                ear_r_pivot_uv=(0.67, 0.72),
                tail_uv=(0.22, 0.64),
                tail_pivot_uv=(0.28, 0.50),
                tail_radius_uv=0.17,
                muzzle_uv=(0.45, 0.59),
                eye_l_uv=(0.46, 0.66),
                eye_r_uv=(0.60, 0.66),
                motion_scale=0.50,
            ),
            "dig_a": FrameAnatomy(
                head_pivot_uv=(0.62, 0.42),
                head_radius_uv=0.24,
                ear_l_uv=(0.53, 0.71),
                ear_l_pivot_uv=(0.56, 0.64),
                ear_r_uv=(0.80, 0.70),
                ear_r_pivot_uv=(0.76, 0.63),
                tail_uv=(0.26, 0.74),
                tail_pivot_uv=(0.27, 0.57),
                tail_radius_uv=0.18,
                paw_l_uv=(0.56, 0.22),
                paw_l_pivot_uv=(0.55, 0.34),
                paw_r_uv=(0.76, 0.21),
                paw_r_pivot_uv=(0.73, 0.34),
                paw_radius_uv=0.13,
                muzzle_uv=(0.73, 0.40),
                eye_l_uv=(0.62, 0.50),
                eye_r_uv=(0.76, 0.49),
                prop_lock_rect=(0.40, 0.06, 0.94, 0.16),
            ),
            "dig_c": FrameAnatomy(
                head_pivot_uv=(0.62, 0.42),
                head_radius_uv=0.24,
                ear_l_uv=(0.53, 0.71),
                ear_l_pivot_uv=(0.56, 0.64),
                ear_r_uv=(0.80, 0.70),
                ear_r_pivot_uv=(0.76, 0.63),
                tail_uv=(0.26, 0.74),
                tail_pivot_uv=(0.27, 0.57),
                tail_radius_uv=0.18,
                paw_l_uv=(0.56, 0.22),
                paw_l_pivot_uv=(0.55, 0.34),
                paw_r_uv=(0.76, 0.21),
                paw_r_pivot_uv=(0.73, 0.34),
                paw_radius_uv=0.13,
                muzzle_uv=(0.73, 0.40),
                eye_l_uv=(0.62, 0.50),
                eye_r_uv=(0.76, 0.49),
                prop_lock_rect=(0.40, 0.06, 0.94, 0.16),
                motion_scale=0.65,
            ),
            "dig_d": FrameAnatomy(
                head_pivot_uv=(0.38, 0.42),
                head_radius_uv=0.24,
                ear_l_uv=(0.20, 0.70),
                ear_l_pivot_uv=(0.24, 0.63),
                ear_r_uv=(0.47, 0.71),
                ear_r_pivot_uv=(0.44, 0.64),
                tail_uv=(0.74, 0.74),
                tail_pivot_uv=(0.73, 0.57),
                tail_radius_uv=0.18,
                paw_l_uv=(0.24, 0.21),
                paw_l_pivot_uv=(0.27, 0.34),
                paw_r_uv=(0.44, 0.22),
                paw_r_pivot_uv=(0.45, 0.34),
                paw_radius_uv=0.13,
                muzzle_uv=(0.27, 0.40),
                eye_l_uv=(0.24, 0.49),
                eye_r_uv=(0.38, 0.50),
                prop_lock_rect=(0.06, 0.06, 0.60, 0.16),
                motion_scale=0.65,
            ),
            "dig_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.47),
                ear_l_uv=(0.32, 0.83),
                ear_l_pivot_uv=(0.36, 0.75),
                ear_r_uv=(0.64, 0.83),
                ear_r_pivot_uv=(0.59, 0.75),
                tail_uv=(0.76, 0.28),
                tail_pivot_uv=(0.67, 0.28),
                muzzle_uv=(0.42, 0.56),
                eye_l_uv=(0.37, 0.66),
                eye_r_uv=(0.54, 0.65),
            ),
            "squish_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                ear_l_uv=(0.34, 0.84),
                ear_l_pivot_uv=(0.38, 0.76),
                ear_r_uv=(0.61, 0.84),
                ear_r_pivot_uv=(0.57, 0.76),
                tail_uv=(0.74, 0.28),
                tail_pivot_uv=(0.65, 0.28),
                muzzle_uv=(0.43, 0.62),
                muzzle_radius_uv=0.16,
                eye_l_uv=(0.38, 0.68),
                eye_r_uv=(0.54, 0.68),
            ),
            "squish_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                ear_l_uv=(0.34, 0.84),
                ear_l_pivot_uv=(0.38, 0.76),
                ear_r_uv=(0.61, 0.84),
                ear_r_pivot_uv=(0.57, 0.76),
                tail_uv=(0.74, 0.28),
                tail_pivot_uv=(0.65, 0.28),
                muzzle_uv=(0.43, 0.62),
                muzzle_radius_uv=0.16,
                eye_l_uv=(0.38, 0.68),
                eye_r_uv=(0.54, 0.68),
            ),
        },
    )

    def compute_bone_motion(self, st: AnimalRenderState, frame_key: str) -> BonePose | None:
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)
        t = st.t

        if pose == "shiba_tail_chase":
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.12)
            wag_hz = 16.0 if p < 0.43 else 22.0
            tail_w = math.sin(t * wag_hz)
            if p < 0.43:
                # Alert peek back at curled tail with rapid propeller wag
                return BonePose(
                    head_rot_deg=-10.0 * env + 4.5 * math.sin(t * 7.5) * env,
                    head_yaw_deg=11.0 * env,
                    head_dx=0.014 * env,
                    ear_l_rot_deg=(12.0 + 7.0 * math.sin(t * 11.0)) * env,
                    ear_r_rot_deg=(-6.0 + 6.0 * math.sin(t * 11.0 + 1.1)) * env,
                    tail_rot_deg=26.0 * tail_w * env,
                    tail_sway_x=0.042 * tail_w * env,
                    tail_sway_y=0.018 * abs(tail_w) * env,
                    paw_l_dy=0.014 * max(0.0, math.sin(t * 9.0)) * env,
                    paw_r_dy=0.014 * max(0.0, math.sin(t * 9.0 + math.pi)) * env,
                    muzzle_sniff_y=0.010 * math.sin(t * 14.0) * env,
                )
            # Curled happy ball bouncing with tail wagging wildly!
            spin_pulse = math.sin(t * 13.0)
            return BonePose(
                head_rot_deg=8.0 * spin_pulse * env,
                head_pitch_deg=4.5 * env,
                head_dy=0.012 * abs(spin_pulse) * env,
                ear_l_rot_deg=14.0 * math.sin(t * 16.0) * env,
                ear_r_rot_deg=-14.0 * math.sin(t * 16.0 + 0.5) * env,
                tail_rot_deg=30.0 * tail_w * env,
                tail_sway_x=0.052 * tail_w * env,
                tail_sway_y=0.022 * math.cos(t * wag_hz) * env,
                paw_l_rot_deg=16.0 * spin_pulse * env,
                paw_r_rot_deg=-16.0 * spin_pulse * env,
                eye_squint=0.35 * env,
                chest_pant=0.45 * math.sin(t * 12.0) * env,
            )

        if pose == "shiba_dig_bone":
            env = smoothstep(p / 0.08) * smoothstep((1.0 - p) / 0.12)
            if p < 0.45:
                # Vigorous alternating digging paddles above locked dirt mound!
                dig_ph = t * 18.0
                s_l = math.sin(dig_ph)
                s_r = math.sin(dig_ph + math.pi)
                tail_w = math.sin(t * 20.0)
                return BonePose(
                    head_rot_deg=5.0 * math.sin(dig_ph * 0.5) * env,
                    head_pitch_deg=9.0 * env,
                    head_dy=-0.014 * abs(s_l) * env,
                    ear_l_rot_deg=(12.0 + 9.0 * s_l) * env,
                    ear_r_rot_deg=(-12.0 + 9.0 * s_r) * env,
                    tail_rot_deg=28.0 * tail_w * env,
                    tail_sway_x=0.048 * tail_w * env,
                    tail_sway_y=0.018 * abs(tail_w) * env,
                    paw_l_rot_deg=26.0 * s_l * env,
                    paw_r_rot_deg=-26.0 * s_r * env,
                    paw_l_dx=0.018 * s_l * env,
                    paw_l_dy=0.036 * max(0.0, s_l) * env,
                    paw_r_dx=-0.018 * s_r * env,
                    paw_r_dy=0.036 * max(0.0, s_r) * env,
                    muzzle_sniff_y=0.016 * math.sin(t * 22.0) * env,
                    chest_pant=0.55 * math.sin(t * 15.0) * env,
                )
            # Proud bone reveal! Happy head bob + big propeller tail wag
            proud = math.sin(t * 10.5)
            return BonePose(
                head_rot_deg=7.5 * proud * env,
                head_dy=0.014 * abs(proud) * env,
                ear_l_rot_deg=(6.0 + 10.0 * math.sin(t * 12.0)) * env,
                ear_r_rot_deg=(-6.0 - 10.0 * math.sin(t * 12.0 + 0.4)) * env,
                tail_rot_deg=28.0 * math.sin(t * 18.0) * env,
                tail_sway_x=0.048 * math.sin(t * 18.0) * env,
                paw_l_dy=0.015 * max(0.0, math.sin(t * 10.0)) * env,
                paw_r_dy=0.015 * max(0.0, math.sin(t * 10.0 + math.pi)) * env,
                muzzle_chew=0.45 * math.sin(t * 12.0) * env,
                eye_squint=0.30 * env,
            )

        if pose == "shiba_airplane_ears":
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.14)
            # Iconic flattened airplane ears flapping happily with cute side-to-side head sway!
            flap = math.sin(t * 11.0)
            b_k = smoothstep((p - 0.35) / 0.12)
            return BonePose(
                head_rot_deg=7.0 * math.sin(t * 4.8) * env,
                head_pitch_deg=4.5 * env,
                head_dy=(-0.010 + 0.008 * math.sin(t * 6.2)) * env,
                ear_l_rot_deg=(22.0 + 8.0 * flap) * env,
                ear_r_rot_deg=(-22.0 - 8.0 * flap) * env,
                ear_l_dy=(-0.024 + 0.008 * flap) * env,
                ear_r_dy=(-0.024 + 0.008 * flap) * env,
                tail_rot_deg=26.0 * math.sin(t * (14.0 + 6.0 * b_k)) * env,
                tail_sway_x=0.044 * math.sin(t * (14.0 + 6.0 * b_k)) * env,
                paw_l_dy=0.010 * max(0.0, math.sin(t * 7.0)) * env,
                paw_r_dy=0.010 * max(0.0, math.sin(t * 7.0 + math.pi)) * env,
                muzzle_squish_x=0.10 * env,
                muzzle_sniff_y=0.008 * math.sin(t * 12.0) * env,
                eye_squint=0.45 * b_k * env,
            )

        if pose == "shiba_cheek_squish":
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.14)
            squish_wave = 0.5 - 0.5 * math.cos(t * 7.8)
            b_k = smoothstep((p - 0.35) / 0.12)
            return BonePose(
                head_rot_deg=6.0 * math.sin(t * 5.2) * env,
                head_dy=-0.012 * squish_wave * env,
                ear_l_rot_deg=(14.0 + 6.0 * squish_wave) * env,
                ear_r_rot_deg=(-14.0 - 6.0 * squish_wave) * env,
                ear_l_dy=-0.012 * squish_wave * env,
                ear_r_dy=-0.012 * squish_wave * env,
                tail_rot_deg=22.0 * math.sin(t * 13.5) * env,
                tail_sway_x=0.036 * math.sin(t * 13.5) * env,
                muzzle_squish_x=(0.20 * (0.45 + 0.55 * squish_wave)) * env,
                muzzle_squish_y=(-0.14 * (0.45 + 0.55 * squish_wave)) * env,
                muzzle_chew=0.28 * math.sin(t * 9.0) * env,
                eye_squint=(0.25 + 0.40 * b_k * squish_wave) * env,
            )

        return None

    actions: dict[str, ActionChoreo] = {
        "shiba_tail_chase": ActionChoreo(
            frame_a="chase_a",
            frame_b="chase_b",
            loop_seq=("chase_a", "chase_c"),
            loop_cycles=2.5,
            seq=("chase_b",),
            mode="story",
            a_start=0.08,
            b_start=0.58,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=4,
            secondary_burst_kind="dust",
            bob_a=-1.8,
            bob_b=-5.5,
            tilt_a=-5.0,
            tilt_b=6.0,
            sx_a=1.028,
            sy_a=0.972,
            sx_b=0.972,
            sy_b=1.030,
            sway_amp=0.024,
            badge_a="quest",
            blush=0.25,
            rim_rgb=(1.0, 0.85, 0.45),
        ),
        "shiba_dig_bone": ActionChoreo(
            frame_a="dig_a",
            frame_b="dig_b",
            loop_seq=("dig_a", "dig_c", "dig_d:flip", "dig_c"),
            loop_cycles=2.2,
            seq=("dig_b",),
            mode="story",
            a_start=0.08,
            b_start=0.52,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=5,
            secondary_burst_kind="dust",
            bob_a=1.2,
            bob_b=-6.0,
            tilt_a=-2.5,
            tilt_b=3.5,
            sx_a=1.008,
            sy_a=0.992,
            sx_b=0.976,
            sy_b=1.026,
            sway_amp=0.018,
            badge_b="excl",
            blush=0.35,
            rim_rgb=(1.0, 0.86, 0.42),
        ),
        "shiba_airplane_ears": ActionChoreo(
            frame_a="airplane_a",
            frame_b="airplane_b",
            seq=("airplane_a", "airplane_d", "airplane_b", "airplane_c"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=1.8,
            a_start=0.09,
            b_start=0.43,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="heart",
            burst_count=5,
            bob_a=1.4,
            bob_b=-2.0,
            tilt_a=-4.0,
            tilt_b=4.0,
            sx_a=1.024,
            sy_a=0.976,
            sx_b=1.026,
            sy_b=0.974,
            sway_amp=0.018,
            blush=0.65,
            rim_rgb=(1.0, 0.72, 0.78),
        ),
        "shiba_cheek_squish": ActionChoreo(
            frame_a="squish_a",
            frame_b="squish_b",
            seq=("squish_a", "squish_c", "squish_b", "squish_d"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=2.2,
            a_start=0.09,
            b_start=0.43,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=5,
            bob_a=1.4,
            bob_b=2.6,
            tilt_a=-3.0,
            tilt_b=3.5,
            sx_a=1.026,
            sy_a=0.974,
            sx_b=1.030,
            sy_b=0.970,
            sway_amp=0.016,
            blush=0.45,
            rim_rgb=(1.0, 0.88, 0.50),
        ),
    }

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Subtle anime accent sparkles & floating hearts complementing the 4 signature actions."""
        p = clamp(st.action_progress, 0.0, 1.0)
        if st.pose == "shiba_dig_bone" and 0.45 <= p <= 0.88:
            env = smoothstep((p - 0.45) / 0.08) * smoothstep((0.88 - p) / 0.10)
            pulse = 0.82 + 0.18 * math.sin(st.t * 10.0)
            draw_sparkle_star(painter, 56.0, 108.0, 6.8 * env * pulse, "#F59E0B")
            draw_sparkle_star(painter, 198.0, 96.0, 6.2 * env * (1.5 - pulse * 0.5), "#FBBF24")
            draw_sparkle_star(painter, 184.0, 62.0, 4.8 * env * pulse, "#FDE047")
        elif st.pose == "shiba_airplane_ears" and 0.40 <= p <= 0.88:
            env = smoothstep((p - 0.40) / 0.09) * smoothstep((0.88 - p) / 0.10)
            self._draw_floating_hearts(painter, st.t, env)
        elif st.pose == "shiba_cheek_squish" and 0.41 <= p <= 0.86:
            env = smoothstep((p - 0.41) / 0.08) * smoothstep((0.86 - p) / 0.10)
            pulse = 0.82 + 0.18 * math.sin(st.t * 11.0)
            draw_sparkle_star(painter, 48.0, 102.0, 6.6 * env * pulse, "#F59E0B")
            draw_sparkle_star(painter, 206.0, 98.0, 6.0 * env * (1.5 - pulse * 0.5), "#FBBF24")

    @staticmethod
    def _draw_floating_hearts(painter: QPainter, t: float, env: float) -> None:
        if env <= 0.04:
            return
        painter.save()
        for hx, hy, sz, rot, col_hex, ph in (
            (58.0, 62.0, 7.8, -14.0, "#FF85A2", 0.0),
            (196.0, 56.0, 8.6, 12.0, "#FF6B91", 1.8),
            (172.0, 42.0, 5.8, 8.0, "#FFA8BE", 3.3),
        ):
            float_y = math.sin(t * 4.2 + ph) * 4.5
            s = sz * env * (0.88 + 0.12 * math.sin(t * 6.0 + ph))
            if s < 0.8:
                continue
            painter.save()
            painter.translate(hx, hy + float_y)
            painter.rotate(rot)
            hp = QPainterPath()
            hp.moveTo(0.0, s * 0.85)
            hp.cubicTo(-s * 1.2, s * 0.1, -s * 1.15, -s * 0.95, 0.0, -s * 0.25)
            hp.cubicTo(s * 1.15, -s * 0.95, s * 1.2, s * 0.1, 0.0, s * 0.85)
            hp.closeSubpath()
            col = QColor(col_hex)
            hg = QRadialGradient(QPointF(-s * 0.25, -s * 0.25), s * 1.45)
            hg.setColorAt(0.0, QColor(255, 224, 232, int(245 * env)))
            hg.setColorAt(0.42, QColor(col.red(), col.green(), col.blue(), int(238 * env)))
            hg.setColorAt(1.0, QColor(max(0, col.red() - 32), max(0, col.green() - 28), max(0, col.blue() - 18), int(225 * env)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(hg))
            painter.drawPath(hp)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(185 * env))))
            painter.drawEllipse(QPointF(-s * 0.34, -s * 0.24), s * 0.20, s * 0.15)
            painter.restore()
        painter.restore()
