"""Pop Mart x Jellycat 3D flocked cashmere plushie rig for 糯米垂耳兔 (Holland Lop Bunny).

Backed by 17 studio 3D flocked plushie transparent 512x512 PNG sprites in
`assets/pets/lop_bunny/` and driven at 60 FPS by `SpriteAnimalRig` + `Live25DMeshEngine`
matte-velvet soft-body deformation, elastic frame-swap squash-stretch recoil, and bespoke
signature choreography:
- `bunny_carrot_munch` (抱胡萝卜咔嚓啃): rhythmic `carrot_a` <-> `carrot_b` cycle + star sparkles
- `bunny_binky_jump`   (开心螺旋兔跳): springy crouch `binky_a` -> joyful high helicopter-ear leap `binky_b` + petal & star bursts
- `bunny_ear_groom`    (洗脸理长耳朵): tender `groom_a` <-> `groom_b` cycle + floating hearts & blush
- `bunny_loaf_melt`    (融化成兔兔麻薯): cozy settle `loaf_a` -> melted mochi loaf `loaf_b` + hearts & blush
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QRadialGradient

from .base import BASE_CX, AnimalRenderState, clamp, draw_sparkle_star, ink_pen, smoothstep
from .sprite_rig import ActionChoreo, BonePose, FrameAnatomy, RigAnatomy, SpriteAnimalRig


class LopBunnyRig(SpriteAnimalRig):
    """Multi-frame Pop Mart × Jellycat 3D flocked plushie sprite rig for 糯米垂耳兔."""

    style_key: str = "lop_bunny"
    exhale_mouth_xy: tuple[float, float] = (118.0, 126.0)
    tear_xy: tuple[float, float] = (122.0, 118.0)
    camera_distance_override: float | None = 2.75

    def custom_handles_rest_nest(self) -> bool:
        return True

    anatomy: RigAnatomy = RigAnatomy(
        head_pivot_uv=(0.44, 0.50),
        head_radius_uv=0.28,
        ear_l_uv=(0.25, 0.58),
        ear_l_pivot_uv=(0.32, 0.80),
        ear_r_uv=(0.72, 0.58),
        ear_r_pivot_uv=(0.63, 0.80),
        ear_radius_uv=0.18,
        ear_strength=1.0,
        tail_uv=(0.73, 0.26),
        tail_pivot_uv=(0.66, 0.26),
        tail_radius_uv=0.10,
        tail_strength=1.0,
        paw_l_uv=(0.33, 0.24),
        paw_l_pivot_uv=(0.36, 0.36),
        paw_r_uv=(0.54, 0.24),
        paw_r_pivot_uv=(0.54, 0.36),
        paw_radius_uv=0.12,
        paw_strength=1.0,
        muzzle_uv=(0.38, 0.59),
        muzzle_radius_uv=0.11,
        eye_l_uv=(0.32, 0.66),
        eye_r_uv=(0.51, 0.65),
        eye_radius_uv=0.06,
        foot_lock_v=0.09,
        frame_anatomy={
            "happy": FrameAnatomy(
                head_pivot_uv=(0.48, 0.49),
                ear_l_uv=(0.26, 0.58),
                ear_l_pivot_uv=(0.35, 0.80),
                ear_r_uv=(0.72, 0.58),
                ear_r_pivot_uv=(0.65, 0.80),
                ear_radius_uv=0.18,
                muzzle_uv=(0.45, 0.60),
                eye_l_uv=(0.38, 0.66),
                eye_r_uv=(0.57, 0.66),
                paw_l_uv=(0.38, 0.34),
                paw_r_uv=(0.58, 0.34),
            ),
            "walk_hop": FrameAnatomy(
                head_pivot_uv=(0.44, 0.50),
                ear_l_uv=(0.20, 0.65),
                ear_l_pivot_uv=(0.33, 0.78),
                ear_r_uv=(0.78, 0.64),
                ear_r_pivot_uv=(0.62, 0.78),
                ear_radius_uv=0.20,
                tail_uv=(0.73, 0.32),
                tail_pivot_uv=(0.66, 0.32),
                paw_l_uv=(0.26, 0.44),
                paw_l_pivot_uv=(0.36, 0.46),
                paw_r_uv=(0.62, 0.46),
                paw_r_pivot_uv=(0.56, 0.46),
                muzzle_uv=(0.38, 0.58),
                eye_l_uv=(0.33, 0.66),
                eye_r_uv=(0.51, 0.66),
                foot_lock_v=0.0,
            ),
            "sleepy_rest": FrameAnatomy(
                head_pivot_uv=(0.38, 0.36),
                head_radius_uv=0.24,
                ear_l_uv=(0.18, 0.36),
                ear_l_pivot_uv=(0.28, 0.52),
                ear_r_uv=(0.52, 0.36),
                ear_r_pivot_uv=(0.48, 0.56),
                ear_radius_uv=0.16,
                tail_uv=(0.78, 0.36),
                tail_pivot_uv=(0.70, 0.36),
                muzzle_uv=(0.34, 0.34),
                eye_l_uv=(0.29, 0.41),
                eye_r_uv=(0.43, 0.42),
                paw_strength=0.10,
                prop_lock_rect=(0.06, 0.06, 0.94, 0.24),
                motion_scale=0.65,
            ),
            "yawn_stretch": FrameAnatomy(
                head_pivot_uv=(0.36, 0.30),
                head_radius_uv=0.24,
                ear_l_uv=(0.16, 0.32),
                ear_l_pivot_uv=(0.28, 0.46),
                ear_r_uv=(0.58, 0.30),
                ear_r_pivot_uv=(0.46, 0.46),
                ear_radius_uv=0.18,
                tail_uv=(0.76, 0.64),
                tail_pivot_uv=(0.72, 0.54),
                tail_radius_uv=0.12,
                paw_l_uv=(0.24, 0.14),
                paw_l_pivot_uv=(0.32, 0.24),
                paw_r_uv=(0.44, 0.14),
                paw_r_pivot_uv=(0.44, 0.24),
                muzzle_uv=(0.32, 0.28),
                eye_l_uv=(0.26, 0.35),
                eye_r_uv=(0.41, 0.35),
            ),
            "grabbed": FrameAnatomy(
                head_pivot_uv=(0.50, 0.55),
                ear_l_uv=(0.26, 0.56),
                ear_l_pivot_uv=(0.36, 0.80),
                ear_r_uv=(0.73, 0.56),
                ear_r_pivot_uv=(0.64, 0.80),
                ear_radius_uv=0.18,
                paw_l_uv=(0.38, 0.34),
                paw_r_uv=(0.62, 0.34),
                tail_uv=(0.73, 0.28),
                tail_pivot_uv=(0.66, 0.28),
                muzzle_uv=(0.46, 0.63),
                eye_l_uv=(0.40, 0.69),
                eye_r_uv=(0.57, 0.69),
                foot_lock_v=0.0,
            ),
            "cry_pout": FrameAnatomy(
                head_pivot_uv=(0.46, 0.49),
                ear_l_uv=(0.24, 0.56),
                ear_l_pivot_uv=(0.34, 0.80),
                ear_r_uv=(0.72, 0.56),
                ear_r_pivot_uv=(0.62, 0.80),
                ear_radius_uv=0.18,
                muzzle_uv=(0.40, 0.59),
                eye_l_uv=(0.34, 0.66),
                eye_r_uv=(0.53, 0.66),
            ),
            "exercise_up": FrameAnatomy(
                head_pivot_uv=(0.48, 0.50),
                ear_l_uv=(0.24, 0.60),
                ear_l_pivot_uv=(0.36, 0.80),
                ear_r_uv=(0.76, 0.60),
                ear_r_pivot_uv=(0.64, 0.80),
                ear_radius_uv=0.18,
                paw_l_uv=(0.26, 0.52),
                paw_l_pivot_uv=(0.38, 0.46),
                paw_r_uv=(0.72, 0.52),
                paw_r_pivot_uv=(0.60, 0.46),
                muzzle_uv=(0.48, 0.61),
                eye_l_uv=(0.40, 0.67),
                eye_r_uv=(0.56, 0.67),
            ),
            "exercise_lean": FrameAnatomy(
                head_pivot_uv=(0.46, 0.49),
                ear_l_uv=(0.24, 0.58),
                ear_l_pivot_uv=(0.36, 0.78),
                ear_r_uv=(0.74, 0.60),
                ear_r_pivot_uv=(0.62, 0.78),
                ear_radius_uv=0.18,
                paw_l_uv=(0.24, 0.66),
                paw_l_pivot_uv=(0.36, 0.48),
                paw_r_uv=(0.72, 0.34),
                paw_r_pivot_uv=(0.62, 0.46),
                muzzle_uv=(0.48, 0.58),
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.56, 0.65),
            ),
            "binky_a": FrameAnatomy(
                head_pivot_uv=(0.56, 0.42),
                head_radius_uv=0.25,
                ear_l_uv=(0.34, 0.44),
                ear_l_pivot_uv=(0.48, 0.70),
                ear_r_uv=(0.82, 0.46),
                ear_r_pivot_uv=(0.74, 0.68),
                ear_radius_uv=0.19,
                tail_uv=(0.14, 0.54),
                tail_pivot_uv=(0.22, 0.50),
                paw_l_uv=(0.48, 0.16),
                paw_r_uv=(0.64, 0.16),
                muzzle_uv=(0.68, 0.46),
                eye_l_uv=(0.57, 0.54),
                eye_r_uv=(0.74, 0.53),
                foot_lock_v=0.0,
            ),
            "binky_b": FrameAnatomy(
                head_pivot_uv=(0.46, 0.54),
                head_radius_uv=0.26,
                ear_l_uv=(0.20, 0.68),
                ear_l_pivot_uv=(0.36, 0.72),
                ear_r_uv=(0.76, 0.70),
                ear_r_pivot_uv=(0.60, 0.72),
                ear_radius_uv=0.22,
                paw_l_uv=(0.28, 0.42),
                paw_l_pivot_uv=(0.38, 0.48),
                paw_r_uv=(0.66, 0.44),
                paw_r_pivot_uv=(0.56, 0.48),
                muzzle_uv=(0.40, 0.58),
                eye_l_uv=(0.36, 0.65),
                eye_r_uv=(0.53, 0.65),
                foot_lock_v=0.0,
            ),
            "binky_c": FrameAnatomy(
                head_pivot_uv=(0.46, 0.54),
                head_radius_uv=0.26,
                ear_l_uv=(0.20, 0.68),
                ear_l_pivot_uv=(0.36, 0.72),
                ear_r_uv=(0.76, 0.70),
                ear_r_pivot_uv=(0.60, 0.72),
                ear_radius_uv=0.22,
                paw_l_uv=(0.28, 0.42),
                paw_l_pivot_uv=(0.38, 0.48),
                paw_r_uv=(0.66, 0.44),
                paw_r_pivot_uv=(0.56, 0.48),
                muzzle_uv=(0.40, 0.58),
                eye_l_uv=(0.36, 0.65),
                eye_r_uv=(0.53, 0.65),
                foot_lock_v=0.0,
                motion_scale=0.50,
            ),
            "binky_d": FrameAnatomy(
                head_pivot_uv=(0.46, 0.50),
                head_radius_uv=0.26,
                ear_l_uv=(0.20, 0.54),
                ear_l_pivot_uv=(0.34, 0.68),
                ear_r_uv=(0.76, 0.56),
                ear_r_pivot_uv=(0.60, 0.68),
                ear_radius_uv=0.20,
                foot_lock_v=0.0,
                motion_scale=0.50,
            ),
            "carrot_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.51),
                ear_l_uv=(0.26, 0.62),
                ear_l_pivot_uv=(0.36, 0.81),
                ear_r_uv=(0.74, 0.62),
                ear_r_pivot_uv=(0.66, 0.81),
                ear_radius_uv=0.18,
                paw_l_uv=(0.42, 0.40),
                paw_r_uv=(0.64, 0.36),
                muzzle_uv=(0.54, 0.60),
                muzzle_radius_uv=0.13,
                eye_l_uv=(0.45, 0.66),
                eye_r_uv=(0.62, 0.66),
            ),
            "carrot_b": FrameAnatomy(
                head_pivot_uv=(0.44, 0.50),
                ear_l_uv=(0.24, 0.60),
                ear_l_pivot_uv=(0.33, 0.80),
                ear_r_uv=(0.70, 0.60),
                ear_r_pivot_uv=(0.60, 0.80),
                ear_radius_uv=0.18,
                paw_l_uv=(0.32, 0.40),
                paw_r_uv=(0.50, 0.40),
                muzzle_uv=(0.40, 0.59),
                muzzle_radius_uv=0.14,
                eye_l_uv=(0.34, 0.66),
                eye_r_uv=(0.51, 0.66),
            ),
            "groom_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.50),
                ear_l_uv=(0.28, 0.58),
                ear_l_pivot_uv=(0.36, 0.80),
                ear_r_uv=(0.69, 0.58),
                ear_r_pivot_uv=(0.61, 0.80),
                ear_radius_uv=0.19,
                paw_l_uv=(0.38, 0.44),
                paw_l_pivot_uv=(0.40, 0.32),
                paw_r_uv=(0.60, 0.44),
                paw_r_pivot_uv=(0.58, 0.32),
                muzzle_uv=(0.44, 0.60),
                eye_l_uv=(0.38, 0.66),
                eye_r_uv=(0.56, 0.66),
            ),
            "groom_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.50),
                ear_l_uv=(0.28, 0.58),
                ear_l_pivot_uv=(0.36, 0.80),
                ear_r_uv=(0.69, 0.58),
                ear_r_pivot_uv=(0.61, 0.80),
                ear_radius_uv=0.19,
                paw_l_uv=(0.38, 0.44),
                paw_l_pivot_uv=(0.40, 0.32),
                paw_r_uv=(0.60, 0.44),
                paw_r_pivot_uv=(0.58, 0.32),
                muzzle_uv=(0.44, 0.60),
                eye_l_uv=(0.38, 0.66),
                eye_r_uv=(0.56, 0.66),
            ),
            "loaf_a": FrameAnatomy(
                head_pivot_uv=(0.45, 0.40),
                head_radius_uv=0.25,
                ear_l_uv=(0.22, 0.40),
                ear_l_pivot_uv=(0.32, 0.58),
                ear_r_uv=(0.70, 0.40),
                ear_r_pivot_uv=(0.60, 0.58),
                ear_radius_uv=0.18,
                paw_l_uv=(0.34, 0.16),
                paw_r_uv=(0.54, 0.16),
                muzzle_uv=(0.38, 0.40),
                eye_l_uv=(0.32, 0.48),
                eye_r_uv=(0.52, 0.48),
                foot_lock_v=0.10,
            ),
            "loaf_b": FrameAnatomy(
                head_pivot_uv=(0.45, 0.24),
                head_radius_uv=0.25,
                ear_l_uv=(0.20, 0.26),
                ear_l_pivot_uv=(0.30, 0.42),
                ear_r_uv=(0.72, 0.26),
                ear_r_pivot_uv=(0.62, 0.42),
                ear_radius_uv=0.20,
                paw_strength=0.15,
                muzzle_uv=(0.42, 0.21),
                eye_l_uv=(0.35, 0.28),
                eye_r_uv=(0.53, 0.28),
                foot_lock_v=0.10,
                motion_scale=0.80,
            ),
        },
    )

    def compute_bone_motion(self, st: AnimalRenderState, frame_key: str) -> BonePose | None:
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)
        t = st.t

        if pose == "bunny_carrot_munch":
            # Rapid twitchy bunny-nose nibbling + carrot-paw bounce + gentle floppy ear sway!
            env = smoothstep(p / 0.09) * smoothstep((1.0 - p) / 0.12)
            nibble = math.sin(t * 16.5)
            sway = math.sin(t * 6.0)
            return BonePose(
                head_rot_deg=4.0 * sway * env,
                head_pitch_deg=4.2 * math.cos(t * 16.5) * env,
                ear_l_rot_deg=(-10.0 * sway + 5.0 * nibble) * env,
                ear_r_rot_deg=(-10.0 * sway - 5.0 * nibble) * env,
                tail_rot_deg=18.0 * math.sin(t * 13.0) * env,
                tail_sway_x=0.024 * math.sin(t * 13.0) * env,
                paw_l_dy=0.018 * (0.5 + 0.5 * math.cos(t * 16.5)) * env,
                paw_r_dy=0.018 * (0.5 - 0.5 * math.cos(t * 16.5)) * env,
                paw_l_rot_deg=9.0 * nibble * env,
                paw_r_rot_deg=-9.0 * nibble * env,
                muzzle_chew=0.95 * nibble * env,
                muzzle_sniff_y=0.018 * math.sin(t * 21.0) * env,
                muzzle_squish_x=0.14 * max(0.0, nibble) * env,
                muzzle_squish_y=-0.10 * max(0.0, nibble) * env,
                eye_squint=0.25 * env,
            )

        if pose == "bunny_binky_jump":
            env = smoothstep(p / 0.09) * smoothstep((1.0 - p) / 0.12)
            if p < 0.41:
                # Springy crouch anticipation: floppy ears tuck down, nose twitches excitedly!
                coil = smoothstep((p - 0.09) / 0.30)
                return BonePose(
                    head_pitch_deg=6.0 * coil * env,
                    head_dy=-0.016 * coil * env,
                    ear_l_rot_deg=14.0 * coil * env,
                    ear_r_rot_deg=-14.0 * coil * env,
                    tail_rot_deg=22.0 * math.sin(t * 16.0) * env,
                    tail_sway_y=0.018 * math.sin(t * 16.0) * env,
                    paw_l_dy=-0.014 * coil * env,
                    paw_r_dy=-0.014 * coil * env,
                    muzzle_sniff_y=0.018 * math.sin(t * 20.0) * env,
                )
            # HUGE helicopter-ear mid-air binky flop! (Hanging ears: -L/+R swings outward & UP!)
            flap = math.sin(t * 14.5)
            kick = math.sin(t * 12.0)
            return BonePose(
                head_rot_deg=9.0 * math.sin(t * 7.8) * env,
                head_dy=0.016 * abs(flap) * env,
                ear_l_rot_deg=(-22.0 - 10.0 * flap) * env,
                ear_r_rot_deg=(22.0 + 10.0 * flap) * env,
                ear_l_dy=0.028 * (0.5 + 0.5 * flap) * env,
                ear_r_dy=0.028 * (0.5 + 0.5 * flap) * env,
                tail_rot_deg=28.0 * flap * env,
                tail_sway_x=0.032 * flap * env,
                paw_l_rot_deg=26.0 * kick * env,
                paw_r_rot_deg=-26.0 * kick * env,
                paw_l_dy=0.028 * max(0.0, kick) * env,
                paw_r_dy=0.028 * max(0.0, -kick) * env,
                muzzle_sniff_y=0.012 * math.sin(t * 18.0) * env,
            )

        if pose == "bunny_ear_groom":
            # Tender rhythmic paw-combing strokes down those iconic long floppy lop ears!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.12)
            comb = math.sin(t * 8.4)
            return BonePose(
                head_rot_deg=(-6.0 + 4.5 * comb) * env,
                head_pitch_deg=3.5 * comb * env,
                ear_l_rot_deg=(12.0 + 12.0 * comb) * env,
                ear_r_rot_deg=(-12.0 - 12.0 * comb) * env,
                ear_l_dy=-0.016 * max(0.0, -comb) * env,
                ear_r_dy=-0.016 * max(0.0, -comb) * env,
                paw_l_dy=(0.026 * comb) * env,
                paw_r_dy=(0.026 * math.sin(t * 8.4 + 0.45)) * env,
                paw_l_rot_deg=18.0 * comb * env,
                paw_r_rot_deg=-18.0 * math.sin(t * 8.4 + 0.45) * env,
                muzzle_sniff_y=0.010 * math.sin(t * 14.0) * env,
                eye_squint=0.38 * env,
            )

        if pose == "bunny_loaf_melt":
            # Soft melting mochi loaf: long ears splay gently flat on the floor, sleepy sighs!
            env = smoothstep(p / 0.12) * smoothstep((1.0 - p) / 0.15)
            melt = smoothstep((p - 0.15) / 0.35)
            sigh = math.sin(t * 2.5)
            return BonePose(
                head_rot_deg=3.2 * sigh * env,
                head_dy=(-0.014 * melt + 0.008 * sigh) * env,
                ear_l_rot_deg=(-18.0 * melt + 5.0 * sigh) * env,
                ear_r_rot_deg=(18.0 * melt - 5.0 * sigh) * env,
                ear_l_dy=-0.018 * melt * env,
                ear_r_dy=-0.018 * melt * env,
                tail_rot_deg=10.0 * math.sin(t * 4.0) * env,
                muzzle_squish_x=0.14 * melt * env,
                muzzle_squish_y=-0.10 * melt * env,
                muzzle_sniff_y=0.006 * math.sin(t * 4.2) * env,
                eye_squint=0.45 * melt * env,
                chest_pant=0.28 * sigh * env,
            )

        return None

    actions: dict[str, ActionChoreo] = {
        "bunny_carrot_munch": ActionChoreo(
            frame_a="carrot_a",
            frame_b="carrot_b",
            seq=("carrot_a", "carrot_c", "carrot_b:flip", "carrot_d:flip"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=3.0,
            cycle_hz=4.0,
            a_start=0.09,
            b_start=0.45,
            end_recover=0.82,
            end_frame="happy",
            burst_kind="star",
            burst_count=4,
            bob_a=0.8,
            bob_b=-2.2,
            tilt_a=-2.4,
            tilt_b=2.6,
            sx_a=1.020,
            sy_a=0.980,
            sx_b=1.024,
            sy_b=0.976,
            sway_amp=0.014,
            blush=0.45,
            rim_rgb=(1.0, 0.80, 0.48),
        ),
        "bunny_binky_jump": ActionChoreo(
            frame_a="binky_a",
            frame_b="binky_b",
            seq=("binky_a:flip", "binky_b", "binky_c", "binky_d", "binky_b", "binky_c", "binky_d"),
            mode="story",
            a_start=0.09,
            b_start=0.41,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="petal",
            burst_count=5,
            secondary_burst_kind="star",
            bob_a=3.0,
            bob_b=-14.0,
            tilt_a=-4.0,
            tilt_b=7.0,
            sx_a=1.032,
            sy_a=0.968,
            sx_b=0.968,
            sy_b=1.032,
            sway_amp=0.024,
            blush=0.50,
            rim_rgb=(1.0, 0.80, 0.88),
        ),
        "bunny_ear_groom": ActionChoreo(
            frame_a="groom_a",
            frame_b="groom_b",
            seq=("groom_a", "groom_c", "groom_b", "groom_d"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=2.8,
            cycle_hz=3.4,
            a_start=0.10,
            b_start=0.45,
            end_recover=0.82,
            end_frame="happy",
            burst_kind="heart",
            burst_count=4,
            bob_a=0.8,
            bob_b=-1.4,
            tilt_a=-3.2,
            tilt_b=-1.0,
            sx_a=1.018,
            sy_a=0.982,
            sx_b=0.980,
            sy_b=1.020,
            sway_amp=0.014,
            blush=0.55,
            rim_rgb=(1.0, 0.78, 0.88),
        ),
        "bunny_loaf_melt": ActionChoreo(
            frame_a="loaf_a",
            frame_b="loaf_b",
            seq=("loaf_a", "loaf_c", "loaf_b", "loaf_d"),
            mode="story",
            a_start=0.10,
            b_start=0.45,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="heart",
            burst_count=4,
            bob_a=1.6,
            bob_b=3.4,
            tilt_a=-2.0,
            tilt_b=1.8,
            sx_a=1.024,
            sy_a=0.976,
            sx_b=1.030,
            sy_b=0.970,
            sway_amp=0.012,
            blush=0.60,
            rim_rgb=(1.0, 0.82, 0.90),
        ),
    }

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Subtle luminous anime accents that complement the hand-illustrated sprites."""
        p = clamp(st.action_progress, 0.0, 1.0)
        if st.pose == "bunny_carrot_munch" and 0.11 <= p <= 0.82:
            env = math.sin(((p - 0.11) / 0.71) * math.pi)
            for sx, sy, r, ph in (
                (56.0, 128.0, 6.8, 0.0),
                (204.0, 118.0, 6.0, 1.5),
                (70.0, 186.0, 5.0, 2.8),
            ):
                pulse = 0.72 + 0.28 * math.sin(st.t * 8.5 + ph)
                draw_sparkle_star(
                    painter,
                    sx,
                    sy + math.sin(st.t * 4.2 + ph) * 2.5,
                    r * pulse,
                    QColor(255, 206, 78, int(230 * env * pulse)),
                )
            return

        if st.pose == "bunny_binky_jump" and 0.39 <= p <= 0.84:
            env = math.sin(((p - 0.39) / 0.45) * math.pi)
            for sx, sy, r, hx, ph in (
                (42.0, 66.0, 8.2, "#FFD24D", 0.0),
                (218.0, 62.0, 7.6, "#FF9EBB", 1.2),
                (48.0, 166.0, 6.2, "#FFB86C", 2.4),
                (212.0, 160.0, 6.6, "#FFD24D", 3.5),
            ):
                pulse = 0.75 + 0.25 * math.sin(st.t * 11.0 + ph)
                col = QColor(hx)
                col.setAlpha(int(235 * env * pulse))
                draw_sparkle_star(painter, sx, sy, r * env * pulse, col)
            return

        if st.pose == "bunny_ear_groom" and 0.12 <= p <= 0.82:
            env = math.sin(((p - 0.12) / 0.70) * math.pi)
            sign = -1.0 if st.facing_right else 1.0
            painter.save()
            for dx, by, r, ph in (
                (66.0, 108.0, 6.0, 0.0),
                (78.0, 134.0, 4.6, 1.7),
                (54.0, 80.0, 4.2, 3.1),
            ):
                bx = BASE_CX + sign * dx
                fy = by - ((st.t * 9.0 + ph * 5.0) % 12.0) * 0.6
                al = int(205 * env)
                bg = QRadialGradient(QPointF(bx - r * 0.28, fy - r * 0.28), r * 1.15)
                bg.setColorAt(0.0, QColor(255, 255, 255, al))
                bg.setColorAt(0.6, QColor(255, 210, 228, int(al * 0.62)))
                bg.setColorAt(1.0, QColor(248, 166, 198, int(al * 0.82)))
                painter.setPen(ink_pen(QColor(232, 138, 174, al), 1.15))
                painter.setBrush(QBrush(bg))
                painter.drawEllipse(QPointF(bx, fy), r, r)
            painter.restore()
