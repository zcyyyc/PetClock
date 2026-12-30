"""Pop Mart x Jellycat 3D flocked plushie 17-frame Live 2.5D rig for 奶油小水貂 (`mink`).

Uses 17 studio-rendered transparent 512x512 3D flocked velvet plushie PNG sprites in
`assets/pets/mink/` driven by `SpriteAnimalRig` + 60 FPS GPU soft-body
mesh deformation (`Live25DMeshEngine`) with elastic frame-swap recoil.
"""

from __future__ import annotations

import math

from PyQt6.QtGui import QColor, QPainter

from .base import AnimalRenderState, clamp, draw_sparkle_star, smoothstep
from .sprite_rig import ActionChoreo, BonePose, FrameAnatomy, RigAnatomy, SpriteAnimalRig


class MinkRig(SpriteAnimalRig):
    """Multi-frame Pop Mart × Jellycat 3D flocked plushie sprite rig for 奶油小水貂."""

    style_key: str = "mink"
    exhale_mouth_xy: tuple[float, float] = (116.0, 124.0)
    tear_xy: tuple[float, float] = (126.0, 106.0)

    def custom_handles_rest_nest(self) -> bool:
        return True

    anatomy: RigAnatomy = RigAnatomy(
        head_pivot_uv=(0.41, 0.56),
        head_radius_uv=0.26,
        ear_l_uv=(0.27, 0.84),
        ear_l_pivot_uv=(0.30, 0.79),
        ear_r_uv=(0.55, 0.84),
        ear_r_pivot_uv=(0.52, 0.79),
        ear_radius_uv=0.10,
        ear_strength=1.0,
        tail_uv=(0.67, 0.16),
        tail_pivot_uv=(0.55, 0.22),
        tail_radius_uv=0.18,
        tail_strength=1.0,
        paw_l_uv=(0.32, 0.37),
        paw_l_pivot_uv=(0.34, 0.46),
        paw_r_uv=(0.44, 0.37),
        paw_r_pivot_uv=(0.45, 0.46),
        paw_radius_uv=0.11,
        paw_strength=1.0,
        muzzle_uv=(0.34, 0.66),
        muzzle_radius_uv=0.11,
        eye_l_uv=(0.28, 0.71),
        eye_r_uv=(0.44, 0.71),
        eye_radius_uv=0.06,
        foot_lock_v=0.09,
        frame_anatomy={
            "happy": FrameAnatomy(
                head_pivot_uv=(0.46, 0.55),
                ear_l_uv=(0.30, 0.84),
                ear_r_uv=(0.60, 0.84),
                tail_uv=(0.72, 0.17),
                tail_pivot_uv=(0.58, 0.22),
                paw_l_uv=(0.36, 0.36),
                paw_r_uv=(0.56, 0.36),
                muzzle_uv=(0.45, 0.65),
                eye_l_uv=(0.35, 0.71),
                eye_r_uv=(0.55, 0.71),
            ),
            "walk_hop": FrameAnatomy(
                head_pivot_uv=(0.32, 0.50),
                head_radius_uv=0.24,
                ear_l_uv=(0.14, 0.74),
                ear_r_uv=(0.42, 0.78),
                tail_uv=(0.82, 0.64),
                tail_pivot_uv=(0.72, 0.48),
                tail_radius_uv=0.19,
                paw_l_uv=(0.16, 0.32),
                paw_l_pivot_uv=(0.26, 0.42),
                paw_r_uv=(0.34, 0.30),
                paw_r_pivot_uv=(0.38, 0.40),
                muzzle_uv=(0.22, 0.60),
                eye_l_uv=(0.16, 0.66),
                eye_r_uv=(0.34, 0.67),
                foot_lock_v=0.0,
            ),
            "sleepy_rest": FrameAnatomy(
                head_pivot_uv=(0.34, 0.45),
                head_radius_uv=0.22,
                ear_l_uv=(0.20, 0.58),
                ear_r_uv=(0.44, 0.63),
                tail_uv=(0.64, 0.32),
                tail_pivot_uv=(0.54, 0.36),
                muzzle_uv=(0.30, 0.42),
                eye_l_uv=(0.24, 0.47),
                eye_r_uv=(0.38, 0.47),
                paw_strength=0.10,
                prop_lock_rect=(0.06, 0.06, 0.94, 0.30),
                motion_scale=0.60,
            ),
            "yawn_stretch": FrameAnatomy(
                head_pivot_uv=(0.28, 0.36),
                head_radius_uv=0.24,
                ear_l_uv=(0.14, 0.50),
                ear_r_uv=(0.41, 0.52),
                tail_uv=(0.84, 0.24),
                tail_pivot_uv=(0.76, 0.36),
                tail_radius_uv=0.18,
                paw_l_uv=(0.16, 0.14),
                paw_l_pivot_uv=(0.28, 0.24),
                paw_r_uv=(0.36, 0.12),
                paw_r_pivot_uv=(0.40, 0.24),
                muzzle_uv=(0.25, 0.31),
                eye_l_uv=(0.18, 0.40),
                eye_r_uv=(0.34, 0.40),
            ),
            "grabbed": FrameAnatomy(
                head_pivot_uv=(0.50, 0.60),
                head_radius_uv=0.22,
                ear_l_uv=(0.37, 0.85),
                ear_r_uv=(0.63, 0.85),
                tail_uv=(0.48, 0.16),
                tail_pivot_uv=(0.50, 0.28),
                paw_l_uv=(0.39, 0.42),
                paw_r_uv=(0.61, 0.42),
                muzzle_uv=(0.50, 0.70),
                eye_l_uv=(0.42, 0.74),
                eye_r_uv=(0.58, 0.74),
                foot_lock_v=0.0,
            ),
            "cry_pout": FrameAnatomy(
                head_pivot_uv=(0.45, 0.55),
                paw_l_uv=(0.26, 0.54),
                paw_l_pivot_uv=(0.32, 0.40),
                paw_r_uv=(0.52, 0.54),
                paw_r_pivot_uv=(0.50, 0.40),
                tail_uv=(0.70, 0.18),
                tail_pivot_uv=(0.58, 0.22),
                muzzle_uv=(0.36, 0.65),
                eye_l_uv=(0.30, 0.71),
                eye_r_uv=(0.47, 0.71),
            ),
            "exercise_up": FrameAnatomy(
                head_pivot_uv=(0.48, 0.56),
                paw_l_uv=(0.24, 0.63),
                paw_l_pivot_uv=(0.36, 0.50),
                paw_r_uv=(0.72, 0.63),
                paw_r_pivot_uv=(0.60, 0.50),
                tail_uv=(0.74, 0.18),
                tail_pivot_uv=(0.62, 0.22),
                muzzle_uv=(0.48, 0.66),
                eye_l_uv=(0.38, 0.72),
                eye_r_uv=(0.57, 0.72),
            ),
            "exercise_lean": FrameAnatomy(
                head_pivot_uv=(0.42, 0.54),
                paw_l_uv=(0.24, 0.68),
                paw_l_pivot_uv=(0.35, 0.50),
                paw_r_uv=(0.48, 0.36),
                paw_r_pivot_uv=(0.46, 0.46),
                tail_uv=(0.72, 0.26),
                tail_pivot_uv=(0.60, 0.20),
                muzzle_uv=(0.36, 0.65),
                eye_l_uv=(0.30, 0.71),
                eye_r_uv=(0.46, 0.71),
            ),
            "noodle_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.62),
                head_radius_uv=0.23,
                ear_l_uv=(0.34, 0.85),
                ear_r_uv=(0.56, 0.86),
                tail_uv=(0.76, 0.40),
                tail_pivot_uv=(0.66, 0.28),
                tail_radius_uv=0.18,
                paw_l_uv=(0.23, 0.68),
                paw_l_pivot_uv=(0.36, 0.56),
                paw_r_uv=(0.70, 0.68),
                paw_r_pivot_uv=(0.59, 0.56),
                muzzle_uv=(0.43, 0.71),
                eye_l_uv=(0.36, 0.76),
                eye_r_uv=(0.51, 0.76),
            ),
            "noodle_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.63),
                head_radius_uv=0.22,
                ear_l_uv=(0.36, 0.86),
                ear_r_uv=(0.59, 0.86),
                tail_uv=(0.68, 0.36),
                tail_pivot_uv=(0.58, 0.24),
                tail_radius_uv=0.18,
                paw_l_uv=(0.30, 0.72),
                paw_l_pivot_uv=(0.40, 0.58),
                paw_r_uv=(0.67, 0.66),
                paw_r_pivot_uv=(0.58, 0.55),
                muzzle_uv=(0.46, 0.73),
                eye_l_uv=(0.40, 0.78),
                eye_r_uv=(0.54, 0.77),
            ),
            "noodle_d": FrameAnatomy(
                head_pivot_uv=(0.48, 0.56),
                head_radius_uv=0.24,
                motion_scale=0.50,
            ),
            "wardance_a": FrameAnatomy(
                head_pivot_uv=(0.31, 0.42),
                head_radius_uv=0.24,
                ear_l_uv=(0.14, 0.58),
                ear_r_uv=(0.41, 0.62),
                tail_uv=(0.77, 0.60),
                tail_pivot_uv=(0.68, 0.42),
                tail_radius_uv=0.19,
                paw_l_uv=(0.24, 0.14),
                paw_l_pivot_uv=(0.26, 0.26),
                paw_r_uv=(0.40, 0.14),
                paw_r_pivot_uv=(0.42, 0.26),
                muzzle_uv=(0.22, 0.42),
                eye_l_uv=(0.16, 0.49),
                eye_r_uv=(0.33, 0.49),
                foot_lock_v=0.0,
            ),
            "wardance_b": FrameAnatomy(
                head_pivot_uv=(0.38, 0.56),
                head_radius_uv=0.25,
                ear_l_uv=(0.18, 0.78),
                ear_r_uv=(0.45, 0.83),
                tail_uv=(0.76, 0.72),
                tail_pivot_uv=(0.70, 0.54),
                tail_radius_uv=0.19,
                paw_l_uv=(0.18, 0.48),
                paw_l_pivot_uv=(0.30, 0.49),
                paw_r_uv=(0.54, 0.66),
                paw_r_pivot_uv=(0.48, 0.52),
                muzzle_uv=(0.32, 0.63),
                eye_l_uv=(0.25, 0.70),
                eye_r_uv=(0.40, 0.72),
                foot_lock_v=0.0,
            ),
            "wardance_c": FrameAnatomy(
                foot_lock_v=0.0,
                motion_scale=0.40,
            ),
            "wardance_d": FrameAnatomy(
                foot_lock_v=0.0,
                motion_scale=0.40,
            ),
            "scarf_a": FrameAnatomy(
                head_pivot_uv=(0.50, 0.50),
                head_radius_uv=0.10,
                ear_strength=0.0,
                tail_uv=(0.76, 0.58),
                tail_pivot_uv=(0.71, 0.44),
                tail_radius_uv=0.18,
                paw_l_uv=(0.68, 0.16),
                paw_l_pivot_uv=(0.64, 0.28),
                paw_r_uv=(0.84, 0.22),
                paw_r_pivot_uv=(0.76, 0.30),
                paw_radius_uv=0.12,
                prop_lock_rect=(0.06, 0.18, 0.52, 0.66),
            ),
            "scarf_b": FrameAnatomy(
                head_pivot_uv=(0.44, 0.54),
                head_radius_uv=0.26,
                ear_l_uv=(0.29, 0.84),
                ear_r_uv=(0.61, 0.84),
                tail_uv=(0.82, 0.24),
                tail_pivot_uv=(0.70, 0.30),
                tail_radius_uv=0.16,
                paw_l_uv=(0.30, 0.42),
                paw_r_uv=(0.46, 0.42),
                muzzle_uv=(0.38, 0.64),
                eye_l_uv=(0.32, 0.70),
                eye_r_uv=(0.48, 0.70),
                prop_lock_rect=(0.09, 0.06, 0.68, 0.38),
            ),
            "gem_a": FrameAnatomy(
                head_pivot_uv=(0.42, 0.56),
                ear_l_uv=(0.28, 0.84),
                ear_r_uv=(0.56, 0.84),
                tail_uv=(0.72, 0.18),
                tail_pivot_uv=(0.58, 0.22),
                paw_l_uv=(0.30, 0.40),
                paw_r_uv=(0.48, 0.40),
                muzzle_uv=(0.34, 0.66),
                eye_l_uv=(0.28, 0.71),
                eye_r_uv=(0.46, 0.71),
            ),
            "gem_b": FrameAnatomy(
                head_pivot_uv=(0.47, 0.56),
                ear_l_uv=(0.32, 0.84),
                ear_r_uv=(0.60, 0.84),
                tail_uv=(0.72, 0.18),
                tail_pivot_uv=(0.58, 0.22),
                paw_l_uv=(0.34, 0.40),
                paw_r_uv=(0.52, 0.40),
                muzzle_uv=(0.45, 0.65),
                eye_l_uv=(0.36, 0.71),
                eye_r_uv=(0.54, 0.71),
            ),
            "gem_c": FrameAnatomy(
                motion_scale=0.45,
            ),
        },
    )

    def compute_bone_motion(self, st: AnimalRenderState, frame_key: str) -> BonePose | None:
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)
        t = st.t

        if pose == "mink_noodle_stretch":
            # Signature long liquid-ferret traveling spine wave + tall paw reach + flowing tail!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.13)
            spine_env = smoothstep(p / 0.12) * smoothstep((0.80 - p) / 0.14)
            wave = math.sin(t * 7.2)
            b_k = smoothstep((p - 0.38) / 0.12)
            return BonePose(
                head_rot_deg=9.0 * wave * env,
                head_dy=(0.022 + 0.012 * math.sin(t * 5.0)) * env,
                head_dx=0.016 * wave * env,
                ear_l_rot_deg=12.0 * math.sin(t * 10.0) * env,
                ear_r_rot_deg=-12.0 * math.sin(t * 10.0 + 0.8) * env,
                tail_rot_deg=28.0 * math.sin(t * 8.5 - 1.1) * env,
                tail_sway_x=0.052 * math.sin(t * 8.5 - 1.1) * env,
                tail_sway_y=0.020 * math.cos(t * 8.5 - 1.1) * env,
                paw_l_rot_deg=20.0 * math.sin(t * 9.0) * env,
                paw_r_rot_deg=-20.0 * math.sin(t * 9.0 + 0.6) * env,
                paw_l_dy=(0.028 + 0.014 * math.sin(t * 7.2)) * env,
                paw_r_dy=(0.028 - 0.014 * math.sin(t * 7.2)) * env,
                spine_wave_amp=(0.018 + 0.008 * b_k) * spine_env,
                spine_wave_freq=1.35,
                spine_wave_phase=t * 7.2,
                eye_squint=0.30 * b_k * env,
            )

        if pose == "mink_war_dance":
            # Wild iconic ferret war dance: bouncy S-curve spine wave, crazy kicking paws, whipping tail!
            env = smoothstep(p / 0.08) * smoothstep((1.0 - p) / 0.12)
            spine_env = smoothstep(p / 0.10) * smoothstep((0.80 - p) / 0.14)
            wd = math.sin(t * 14.5)
            wd2 = math.sin(t * 14.5 + math.pi)
            return BonePose(
                head_rot_deg=13.0 * wd * env,
                head_dx=0.026 * math.sin(t * 7.2) * env,
                head_dy=0.018 * abs(wd) * env,
                ear_l_rot_deg=16.0 * wd * env,
                ear_r_rot_deg=16.0 * wd2 * env,
                tail_rot_deg=32.0 * wd * env,
                tail_sway_x=0.058 * wd * env,
                tail_sway_y=0.028 * math.cos(t * 14.5) * env,
                paw_l_rot_deg=28.0 * wd * env,
                paw_r_rot_deg=-28.0 * wd2 * env,
                paw_l_dx=0.022 * wd * env,
                paw_l_dy=0.038 * max(0.0, wd) * env,
                paw_r_dx=-0.022 * wd2 * env,
                paw_r_dy=0.038 * max(0.0, wd2) * env,
                muzzle_sniff_y=0.014 * math.sin(t * 19.0) * env,
                spine_wave_amp=0.024 * spine_env,
                spine_wave_freq=1.55,
                spine_wave_phase=t * 11.5,
                chest_pant=0.45 * abs(wd) * env,
            )

        if pose == "mink_scarf_peek":
            # Scarf itself is ROCK-SOLID locked via FrameAnatomy.prop_lock_rect!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.14)
            if p < 0.44:
                # Only cute tail wag & kicking hind paws sticking out of the scarf tube!
                kick = math.sin(t * 12.5)
                return BonePose(
                    tail_rot_deg=28.0 * math.sin(t * 11.0) * env,
                    tail_sway_x=0.048 * math.sin(t * 11.0) * env,
                    paw_l_rot_deg=20.0 * kick * env,
                    paw_r_rot_deg=-20.0 * kick * env,
                    paw_l_dy=0.026 * max(0.0, kick) * env,
                    paw_r_dy=0.026 * max(0.0, -kick) * env,
                    ear_strength=0.0,
                )
            # Peek out happily above locked lower scarf coil!
            peek = math.sin(t * 5.2)
            return BonePose(
                head_rot_deg=8.0 * peek * env,
                head_dy=(0.016 + 0.008 * abs(peek)) * env,
                ear_l_rot_deg=11.0 * math.sin(t * 9.5) * env,
                ear_r_rot_deg=-11.0 * math.sin(t * 9.5 + 0.6) * env,
                tail_rot_deg=22.0 * math.sin(t * 12.0) * env,
                tail_sway_x=0.036 * math.sin(t * 12.0) * env,
                paw_l_dy=0.014 * max(0.0, math.sin(t * 7.5)) * env,
                paw_r_dy=0.014 * max(0.0, math.sin(t * 7.5 + math.pi)) * env,
                muzzle_sniff_y=0.011 * math.sin(t * 13.0) * env,
                eye_squint=0.35 * env,
            )

        if pose == "mink_gem_hoard":
            # Proudly clutching & admiring sparkling star gem with happy purring tail swish!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.13)
            g = math.sin(t * 6.8)
            b_k = smoothstep((p - 0.36) / 0.12)
            return BonePose(
                head_rot_deg=7.5 * g * env,
                head_dy=0.010 * abs(g) * env,
                ear_l_rot_deg=10.0 * math.sin(t * 11.0) * env,
                ear_r_rot_deg=-10.0 * math.sin(t * 11.0 + 0.5) * env,
                tail_rot_deg=26.0 * math.sin(t * 15.0) * env,
                tail_sway_x=0.044 * math.sin(t * 15.0) * env,
                paw_l_dy=0.014 * (0.5 + 0.5 * g) * env,
                paw_r_dy=0.014 * (0.5 + 0.5 * g) * env,
                paw_l_rot_deg=8.0 * g * env,
                paw_r_rot_deg=-8.0 * g * env,
                muzzle_sniff_y=0.008 * math.sin(t * 11.0) * env,
                eye_squint=0.38 * b_k * env,
            )

        return None

    actions: dict[str, ActionChoreo] = {
        "mink_noodle_stretch": ActionChoreo(
            frame_a="noodle_a",
            frame_b="noodle_b",
            seq=("noodle_a", "noodle_c", "noodle_b", "noodle_c", "noodle_d"),
            mode="story",
            a_start=0.09,
            b_start=0.43,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=5,
            secondary_burst_kind="petal",
            bob_a=-2.4,
            bob_b=-4.2,
            tilt_a=-3.0,
            tilt_b=3.5,
            sx_a=0.976,
            sy_a=1.024,
            sx_b=0.968,
            sy_b=1.032,
            sway_amp=0.022,
            blush=0.35,
            rim_rgb=(0.56, 0.94, 0.78),
        ),
        "mink_war_dance": ActionChoreo(
            frame_a="wardance_a",
            frame_b="wardance_b",
            seq=("wardance_a", "wardance_c", "wardance_b", "wardance_d"),
            mode="cycle",
            smooth_cycle=True,
            cycle_cycles=2.5,
            cycle_hz=1.8,
            a_start=0.09,
            b_start=0.45,
            end_recover=0.82,
            end_frame="happy",
            burst_kind="note",
            burst_count=4,
            secondary_burst_kind="star",
            bob_a=1.8,
            bob_b=-11.5,
            tilt_a=-4.0,
            tilt_b=6.0,
            sx_a=1.028,
            sy_a=0.972,
            sx_b=0.972,
            sy_b=1.028,
            sway_amp=0.024,
            blush=0.45,
            rim_rgb=(0.98, 0.86, 0.44),
        ),
        "mink_scarf_peek": ActionChoreo(
            frame_a="scarf_a",
            frame_b="scarf_b",
            loop_seq=("scarf_c", "scarf_a"),
            loop_cycles=1.8,
            seq=("scarf_b", "scarf_d", "scarf_b"),
            mode="story",
            a_start=0.09,
            b_start=0.46,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="heart",
            burst_count=4,
            bob_a=0.8,
            bob_b=-1.5,
            tilt_a=-2.0,
            tilt_b=2.0,
            sx_a=1.005,
            sy_a=0.995,
            sx_b=0.995,
            sy_b=1.005,
            sway_amp=0.008,
            rigid_prop=True,
            blush=0.42,
            rim_rgb=(0.54, 0.92, 0.76),
        ),
        "mink_gem_hoard": ActionChoreo(
            frame_a="gem_a",
            frame_b="gem_b",
            seq=("gem_c:flip", "gem_a", "gem_b", "gem_d", "gem_b"),
            mode="story",
            a_start=0.09,
            b_start=0.43,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=5,
            secondary_burst_kind="heart",
            bob_a=-1.6,
            bob_b=-3.4,
            tilt_a=-3.0,
            tilt_b=3.4,
            sx_a=1.022,
            sy_a=0.978,
            sx_b=1.026,
            sy_b=0.974,
            sway_amp=0.018,
            blush=0.55,
            rim_rgb=(1.0, 0.88, 0.56),
        ),
    }

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Draw subtle luminous champagne-gold sparkle accents complementing plushie poses."""
        p = clamp(st.action_progress, 0.0, 1.0)
        if st.pose == "mink_gem_hoard" and 0.13 <= p <= 0.85:
            env = math.sin(clamp((p - 0.13) / 0.72, 0.0, 1.0) * math.pi)
            al = int(225 * env)
            if al > 10:
                sp1 = (6.0 + 1.6 * math.sin(st.t * 8.5)) * (0.55 + 0.45 * env)
                sp2 = (4.6 + 1.3 * math.cos(st.t * 7.6 + 1.0)) * (0.55 + 0.45 * env)
                sx_off = -st.body_dx if st.facing_right else st.body_dx
                draw_sparkle_star(
                    painter, 76.0 + sx_off * 0.5, 130.0 + st.bob_y * 0.6, sp1, QColor(253, 230, 138, al)
                )
                draw_sparkle_star(
                    painter, 178.0 + sx_off * 0.5, 114.0 + st.bob_y * 0.6, sp2, QColor(254, 243, 199, al)
                )
                draw_sparkle_star(
                    painter, 94.0 + sx_off * 0.5, 184.0 + st.bob_y * 0.6, sp2 * 0.85, QColor(167, 243, 208, al)
                )
        elif st.pose == "mink_noodle_stretch" and 0.43 <= p <= 0.84:
            env = math.sin(clamp((p - 0.43) / 0.41, 0.0, 1.0) * math.pi)
            al = int(205 * env)
            if al > 10:
                sp = (5.6 + 1.4 * math.sin(st.t * 9.0)) * (0.55 + 0.45 * env)
                draw_sparkle_star(painter, 62.0, 74.0, sp, QColor(253, 230, 138, al))
                draw_sparkle_star(painter, 196.0, 86.0, sp * 0.82, QColor(167, 243, 208, al))
