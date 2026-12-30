"""Studio-illustrated 17-frame Live 2.5D Capybara rig (佛系卡皮巴拉).

Uses 17 hand-illustrated transparent 512x512 anime PNG sprites located in
`assets/pets/capybara/` rendered through `SpriteAnimalRig` (60 FPS GPU
`Live25DMeshEngine` soft-body deformation + elastic frame-swap squash-stretch
+ crisp mipmapped CPU fallback).
"""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainter, QPainterPath, QRadialGradient

from .base import (
    BASE_CX,
    AnimalRenderState,
    clamp,
    draw_sparkle_star,
    ink_pen,
    smoothstep,
)
from .sprite_rig import ActionChoreo, BonePose, FrameAnatomy, RigAnatomy, SpriteAnimalRig


class CapybaraRig(SpriteAnimalRig):
    """Multi-frame Pop Mart × Jellycat 3D flocked plushie sprite rig for 佛系卡皮巴拉."""

    style_key: str = "capybara"
    exhale_mouth_xy: tuple[float, float] = (110.0, 144.0)
    tear_xy: tuple[float, float] = (118.0, 114.0)

    def custom_handles_rest_nest(self) -> bool:
        return True

    anatomy: RigAnatomy = RigAnatomy(
        head_pivot_uv=(0.48, 0.47),
        head_radius_uv=0.32,
        ear_l_uv=(0.35, 0.75),
        ear_l_pivot_uv=(0.38, 0.72),
        ear_r_uv=(0.67, 0.75),
        ear_r_pivot_uv=(0.63, 0.72),
        ear_radius_uv=0.09,
        ear_strength=1.0,
        tail_uv=(0.72, 0.22),
        tail_pivot_uv=(0.66, 0.22),
        tail_radius_uv=0.10,
        tail_strength=0.0,
        paw_l_uv=(0.36, 0.28),
        paw_l_pivot_uv=(0.38, 0.40),
        paw_r_uv=(0.59, 0.28),
        paw_r_pivot_uv=(0.58, 0.40),
        paw_radius_uv=0.12,
        paw_strength=1.0,
        muzzle_uv=(0.40, 0.56),
        muzzle_radius_uv=0.13,
        eye_l_uv=(0.39, 0.67),
        eye_r_uv=(0.56, 0.66),
        eye_radius_uv=0.06,
        foot_lock_v=0.10,
        frame_anatomy={
            "happy": FrameAnatomy(
                head_pivot_uv=(0.50, 0.47),
                ear_l_uv=(0.35, 0.76),
                ear_l_pivot_uv=(0.38, 0.73),
                ear_r_uv=(0.65, 0.76),
                ear_r_pivot_uv=(0.62, 0.73),
                muzzle_uv=(0.50, 0.56),
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.60, 0.66),
                paw_l_uv=(0.40, 0.30),
                paw_r_uv=(0.60, 0.30),
            ),
            "walk_hop": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                ear_l_uv=(0.34, 0.76),
                ear_r_uv=(0.64, 0.76),
                paw_l_uv=(0.25, 0.31),
                paw_l_pivot_uv=(0.34, 0.41),
                paw_r_uv=(0.74, 0.31),
                paw_r_pivot_uv=(0.65, 0.41),
                muzzle_uv=(0.42, 0.57),
                eye_l_uv=(0.41, 0.67),
                eye_r_uv=(0.58, 0.66),
                foot_lock_v=0.0,
            ),
            "sleepy_rest": FrameAnatomy(
                head_pivot_uv=(0.48, 0.46),
                head_radius_uv=0.29,
                ear_l_uv=(0.34, 0.68),
                ear_l_pivot_uv=(0.37, 0.64),
                ear_r_uv=(0.66, 0.66),
                ear_r_pivot_uv=(0.63, 0.62),
                muzzle_uv=(0.42, 0.51),
                eye_l_uv=(0.38, 0.59),
                eye_r_uv=(0.56, 0.58),
                paw_strength=0.0,
                tail_strength=0.0,
                prop_lock_rect=(0.08, 0.06, 0.92, 0.40),
                motion_scale=0.65,
            ),
            "onsen_a": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                head_radius_uv=0.30,
                ear_l_uv=(0.44, 0.84),
                ear_l_pivot_uv=(0.46, 0.79),
                ear_r_uv=(0.68, 0.83),
                ear_r_pivot_uv=(0.65, 0.78),
                muzzle_uv=(0.46, 0.62),
                eye_l_uv=(0.43, 0.71),
                eye_r_uv=(0.61, 0.71),
                paw_strength=0.0,
                tail_strength=0.0,
                prop_lock_rect=(0.08, 0.06, 0.92, 0.42),
                motion_scale=0.72,
            ),
            "onsen_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.47),
                head_radius_uv=0.31,
                ear_l_uv=(0.34, 0.69),
                ear_l_pivot_uv=(0.37, 0.65),
                ear_r_uv=(0.67, 0.67),
                ear_r_pivot_uv=(0.64, 0.63),
                muzzle_uv=(0.42, 0.53),
                eye_l_uv=(0.39, 0.60),
                eye_r_uv=(0.56, 0.59),
                paw_strength=0.0,
                tail_strength=0.0,
                prop_lock_rect=(0.10, 0.06, 0.90, 0.41),
                motion_scale=0.68,
            ),
            "onsen_c": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                head_radius_uv=0.30,
                ear_l_uv=(0.44, 0.84),
                ear_l_pivot_uv=(0.46, 0.79),
                ear_r_uv=(0.68, 0.83),
                ear_r_pivot_uv=(0.65, 0.78),
                muzzle_uv=(0.46, 0.62),
                eye_l_uv=(0.43, 0.71),
                eye_r_uv=(0.61, 0.71),
                paw_strength=0.0,
                tail_strength=0.0,
                prop_lock_rect=(0.08, 0.06, 0.92, 0.42),
                motion_scale=0.68,
            ),
            "onsen_d": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                head_radius_uv=0.30,
                ear_l_uv=(0.44, 0.84),
                ear_l_pivot_uv=(0.46, 0.79),
                ear_r_uv=(0.68, 0.83),
                ear_r_pivot_uv=(0.65, 0.78),
                muzzle_uv=(0.46, 0.62),
                eye_l_uv=(0.43, 0.71),
                eye_r_uv=(0.61, 0.71),
                paw_strength=0.0,
                tail_strength=0.0,
                prop_lock_rect=(0.08, 0.06, 0.92, 0.42),
                motion_scale=0.68,
            ),
            "stack_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.46),
                head_radius_uv=0.36,
                ear_l_uv=(0.33, 0.68),
                ear_l_pivot_uv=(0.36, 0.64),
                ear_r_uv=(0.66, 0.66),
                ear_r_pivot_uv=(0.63, 0.62),
                ear_radius_uv=0.075,
                muzzle_uv=(0.40, 0.51),
                eye_l_uv=(0.38, 0.58),
                eye_r_uv=(0.56, 0.58),
                foot_lock_v=0.14,
                motion_scale=0.60,
            ),
            "stack_b": FrameAnatomy(
                head_pivot_uv=(0.50, 0.46),
                head_radius_uv=0.40,
                ear_l_uv=(0.34, 0.62),
                ear_l_pivot_uv=(0.37, 0.59),
                ear_r_uv=(0.66, 0.62),
                ear_r_pivot_uv=(0.63, 0.59),
                ear_radius_uv=0.075,
                muzzle_uv=(0.45, 0.46),
                eye_l_uv=(0.42, 0.54),
                eye_r_uv=(0.58, 0.54),
                foot_lock_v=0.14,
                motion_scale=0.52,
            ),
            "munch_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                head_radius_uv=0.31,
                ear_l_uv=(0.35, 0.76),
                ear_r_uv=(0.67, 0.76),
                paw_l_uv=(0.40, 0.34),
                paw_l_pivot_uv=(0.38, 0.42),
                paw_r_uv=(0.58, 0.34),
                paw_r_pivot_uv=(0.60, 0.42),
                muzzle_uv=(0.42, 0.55),
                muzzle_radius_uv=0.15,
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.58, 0.66),
            ),
            "munch_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                head_radius_uv=0.31,
                ear_l_uv=(0.35, 0.76),
                ear_r_uv=(0.67, 0.76),
                paw_l_uv=(0.40, 0.34),
                paw_l_pivot_uv=(0.38, 0.42),
                paw_r_uv=(0.58, 0.34),
                paw_r_pivot_uv=(0.60, 0.42),
                muzzle_uv=(0.44, 0.55),
                muzzle_radius_uv=0.15,
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.58, 0.66),
            ),
            "bird_a": FrameAnatomy(
                head_pivot_uv=(0.48, 0.47),
                head_radius_uv=0.30,
                ear_l_uv=(0.36, 0.74),
                ear_l_pivot_uv=(0.39, 0.71),
                ear_r_uv=(0.66, 0.75),
                ear_r_pivot_uv=(0.63, 0.72),
                ear_radius_uv=0.075,
                muzzle_uv=(0.42, 0.56),
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.58, 0.66),
            ),
            "bird_b": FrameAnatomy(
                head_pivot_uv=(0.48, 0.47),
                head_radius_uv=0.32,
                ear_l_uv=(0.34, 0.74),
                ear_l_pivot_uv=(0.37, 0.71),
                ear_r_uv=(0.67, 0.74),
                ear_r_pivot_uv=(0.64, 0.71),
                ear_radius_uv=0.075,
                muzzle_uv=(0.44, 0.55),
                eye_l_uv=(0.40, 0.65),
                eye_r_uv=(0.58, 0.65),
            ),
            "yawn_stretch": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                head_radius_uv=0.31,
                paw_l_uv=(0.24, 0.54),
                paw_l_pivot_uv=(0.36, 0.46),
                paw_r_uv=(0.76, 0.54),
                paw_r_pivot_uv=(0.64, 0.46),
                muzzle_uv=(0.46, 0.56),
                eye_l_uv=(0.41, 0.67),
                eye_r_uv=(0.59, 0.67),
            ),
            "grabbed": FrameAnatomy(
                head_pivot_uv=(0.50, 0.50),
                paw_l_uv=(0.26, 0.42),
                paw_l_pivot_uv=(0.36, 0.48),
                paw_r_uv=(0.74, 0.42),
                paw_r_pivot_uv=(0.64, 0.48),
                muzzle_uv=(0.50, 0.56),
                eye_l_uv=(0.42, 0.67),
                eye_r_uv=(0.58, 0.67),
                foot_lock_v=0.0,
            ),
            "cry_pout": FrameAnatomy(
                head_pivot_uv=(0.48, 0.48),
                paw_l_uv=(0.34, 0.52),
                paw_l_pivot_uv=(0.36, 0.36),
                paw_r_uv=(0.61, 0.52),
                paw_r_pivot_uv=(0.60, 0.36),
                muzzle_uv=(0.43, 0.57),
                eye_l_uv=(0.40, 0.66),
                eye_r_uv=(0.57, 0.66),
            ),
            "exercise_up": FrameAnatomy(
                head_pivot_uv=(0.50, 0.48),
                paw_l_uv=(0.24, 0.57),
                paw_l_pivot_uv=(0.36, 0.46),
                paw_r_uv=(0.76, 0.57),
                paw_r_pivot_uv=(0.64, 0.46),
                muzzle_uv=(0.50, 0.58),
                eye_l_uv=(0.42, 0.68),
                eye_r_uv=(0.58, 0.68),
            ),
            "exercise_lean": FrameAnatomy(
                head_pivot_uv=(0.44, 0.46),
                ear_l_uv=(0.28, 0.67),
                ear_r_uv=(0.59, 0.76),
                paw_l_uv=(0.30, 0.34),
                paw_l_pivot_uv=(0.38, 0.42),
                paw_r_uv=(0.70, 0.66),
                paw_r_pivot_uv=(0.60, 0.50),
                muzzle_uv=(0.46, 0.55),
                eye_l_uv=(0.40, 0.64),
                eye_r_uv=(0.55, 0.67),
            ),
        },
    )

    def compute_bone_motion(self, st: AnimalRenderState, frame_key: str) -> BonePose | None:
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)
        t = st.t

        if pose == "capy_onsen_soak":
            # Wooden tub is rock-solid locked via FrameAnatomy.prop_lock_rect!
            # Only head/ears/muzzle/towel/tangerine softly breathe & nod in pure zen bliss.
            env = smoothstep(p / 0.12) * smoothstep((1.0 - p) / 0.14)
            zen = math.sin(t * 2.2)
            ear_tw = math.pow(max(0.0, math.sin(t * 1.4)), 14.0) * math.sin(t * 16.0)
            b_k = smoothstep((p - 0.36) / 0.12)
            return BonePose(
                head_rot_deg=3.4 * zen * env,
                head_dy=0.011 * math.sin(t * 1.7) * env,
                head_pitch_deg=3.0 * math.sin(t * 1.7 - 0.4) * env,
                ear_l_rot_deg=(5.0 * ear_tw + 2.5 * zen) * env,
                ear_r_rot_deg=(-5.0 * ear_tw - 2.5 * zen) * env,
                muzzle_sniff_y=0.005 * math.sin(t * 2.6) * env,
                eye_squint=(0.25 + 0.35 * b_k) * env,
                chest_pant=0.22 * math.sin(t * 1.7) * env,
                paw_strength=0.0,
                tail_strength=0.0,
            )

        if pose == "capy_orange_stack":
            # Delicate zen balancing sway: whole head + stacked tangerines rotate together
            # inside the wide head_radius_uv so oranges NEVER shear apart!
            env = smoothstep(p / 0.12) * smoothstep((1.0 - p) / 0.14)
            sway = math.sin(t * (3.2 if p < 0.44 else 1.8))
            amp_rot = 4.2 if p < 0.44 else 2.2
            ear_tw = math.sin(t * 6.0) * (0.45 if p < 0.44 else 0.25)
            return BonePose(
                head_rot_deg=amp_rot * sway * env,
                head_dy=0.008 * math.sin(t * 2.0) * env,
                ear_l_rot_deg=7.5 * ear_tw * env,
                ear_r_rot_deg=-7.5 * ear_tw * env,
                paw_l_dx=-0.010 * sway * env,
                paw_r_dx=-0.010 * sway * env,
                muzzle_sniff_y=0.004 * math.sin(t * 4.5) * env,
                eye_squint=0.15 * smoothstep((p - 0.40) / 0.12) * env,
            )

        if pose == "capy_munch_leaf":
            # Rhythmic calm rectangular-snout chewing + nimble leaf-holding paw bounce!
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.12)
            chew = math.sin(t * 11.5)
            chew_y = math.cos(t * 11.5)
            ear_tw = math.sin(t * 5.8)
            return BonePose(
                head_rot_deg=3.8 * math.sin(t * 3.8) * env,
                head_pitch_deg=4.5 * chew_y * env,
                head_dy=0.006 * abs(chew) * env,
                ear_l_rot_deg=7.0 * ear_tw * env,
                ear_r_rot_deg=-7.0 * math.sin(t * 5.8 + 0.6) * env,
                paw_l_dy=0.018 * (0.5 + 0.5 * chew_y) * env,
                paw_r_dy=0.018 * (0.5 - 0.5 * chew_y) * env,
                paw_l_rot_deg=9.0 * chew * env,
                paw_r_rot_deg=-9.0 * chew * env,
                muzzle_chew=0.92 * chew * env,
                muzzle_squish_x=0.15 * max(0.0, chew) * env,
                muzzle_squish_y=-0.10 * max(0.0, chew) * env,
                muzzle_sniff_y=0.009 * math.sin(t * 11.5 + 0.8) * env,
                eye_squint=0.25 * env,
            )

        if pose == "capy_bird_perch":
            env = smoothstep(p / 0.10) * smoothstep((1.0 - p) / 0.14)
            nod = math.sin(t * 3.6)
            ear_tw = math.sin(t * 9.0) * (0.8 if p < 0.42 else 0.5)
            b_k = smoothstep((p - 0.36) / 0.12)
            return BonePose(
                head_rot_deg=(5.0 * nod) * env,
                head_pitch_deg=(-4.0 if p < 0.42 else 3.5) * env,
                head_dy=0.009 * math.sin(t * 4.4) * env,
                ear_l_rot_deg=8.0 * ear_tw * env,
                ear_r_rot_deg=-9.0 * math.sin(t * 9.0 + 0.5) * env,
                paw_l_dy=0.010 * max(0.0, math.sin(t * 4.8)) * env,
                paw_r_dy=0.010 * max(0.0, math.sin(t * 4.8 + math.pi)) * env,
                muzzle_sniff_y=0.008 * math.sin(t * 8.5) * env,
                eye_squint=0.45 * b_k * env,
            )

        return None

    actions: dict[str, ActionChoreo] = {
        "capy_onsen_soak": ActionChoreo(
            frame_a="onsen_a",
            frame_b="onsen_b",
            seq=("onsen_a", "onsen_d", "onsen_a", "onsen_c", "onsen_b"),
            mode="story",
            a_start=0.08,
            b_start=0.42,
            end_recover=0.86,
            end_frame="onsen_b",
            burst_kind="star",
            burst_count=3,
            secondary_burst_kind="heart",
            bob_a=0.5,
            bob_b=1.2,
            tilt_a=-1.2,
            tilt_b=1.2,
            sx_a=1.0,
            sy_a=1.0,
            sx_b=1.0,
            sy_b=1.0,
            sway_amp=0.006,
            blush=0.55,
            rim_rgb=(0.62, 0.92, 0.90),
            rigid_prop=True,
        ),
        "capy_orange_stack": ActionChoreo(
            frame_a="stack_a",
            frame_b="stack_b",
            loop_seq=("stack_a", "stack_c"),
            loop_cycles=2.2,
            seq=("stack_b",),
            mode="story",
            a_start=0.08,
            b_start=0.50,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="star",
            burst_count=5,
            secondary_burst_kind="pollen",
            bob_a=0.5,
            bob_b=0.0,
            tilt_a=-2.2,
            tilt_b=0.5,
            sx_a=1.0,
            sy_a=1.0,
            sx_b=1.0,
            sy_b=1.0,
            sway_amp=0.010,
            badge_a="sweat",
            blush=0.35,
            rim_rgb=(1.0, 0.85, 0.35),
            rigid_prop=True,
        ),
        "capy_munch_leaf": ActionChoreo(
            frame_a="munch_a",
            frame_b="munch_b",
            seq=("munch_a", "munch_c", "munch_b", "munch_d"),
            mode="cycle",
            cycle_hz=2.8,
            smooth_cycle=True,
            cycle_cycles=3.2,
            a_start=0.09,
            b_start=0.45,
            end_recover=0.82,
            end_frame="happy",
            burst_kind="pollen",
            burst_count=2,
            bob_a=0.2,
            bob_b=1.8,
            tilt_a=-1.8,
            tilt_b=1.8,
            sx_a=1.018,
            sy_a=0.982,
            sx_b=1.022,
            sy_b=0.978,
            sway_amp=0.012,
            blush=0.32,
        ),
        "capy_bird_perch": ActionChoreo(
            frame_a="bird_a",
            frame_b="bird_b",
            seq=("bird_a", "bird_c", "bird_b", "bird_d", "bird_b"),
            mode="story",
            a_start=0.08,
            b_start=0.42,
            end_recover=0.84,
            end_frame="happy",
            burst_kind="note",
            burst_count=4,
            secondary_burst_kind="heart",
            bob_a=-1.4,
            bob_b=1.2,
            tilt_a=-2.4,
            tilt_b=2.2,
            sx_a=0.980,
            sy_a=1.020,
            sx_b=1.022,
            sy_b=0.978,
            sway_amp=0.014,
            blush=0.42,
            rim_rgb=(1.0, 0.90, 0.50),
        ),
    }

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Render subtle curling hot-spring steam wisps and golden zen stack sparkles."""
        # 1. Dreamy curling steam wisps during `capy_onsen_soak` and `break_relax`
        steam_k = 0.0
        if st.pose == "capy_onsen_soak":
            p = clamp(st.action_progress, 0.0, 1.0)
            if 0.08 < p < 0.89:
                fade_in = smoothstep(clamp((p - 0.08) / 0.12, 0.0, 1.0))
                fade_out = 1.0 - smoothstep(clamp((p - 0.77) / 0.12, 0.0, 1.0))
                steam_k = fade_in * fade_out
        elif st.pose == "break_relax" and st.rest_nest_depth > 0.15:
            steam_k = 0.72 * clamp(st.rest_nest_depth, 0.0, 1.0)

        if steam_k > 0.02:
            self._draw_onsen_steam_wisps(painter, st, steam_k)

        # 2. Gentle golden serenity sparkles around the 3-tangerine stack at climax
        if st.pose == "capy_orange_stack":
            p = clamp(st.action_progress, 0.0, 1.0)
            if 0.44 <= p <= 0.85:
                s_in = smoothstep(clamp((p - 0.44) / 0.09, 0.0, 1.0))
                s_out = 1.0 - smoothstep(clamp((p - 0.75) / 0.10, 0.0, 1.0))
                self._draw_zen_stack_sparkles(painter, st, s_in * s_out)

    @staticmethod
    def _draw_onsen_steam_wisps(
        painter: QPainter,
        st: AnimalRenderState,
        strength: float,
    ) -> None:
        dx = (-st.body_dx if st.facing_right else st.body_dx) * 0.45
        dy = st.bob_y * 0.55
        steam_specs = (
            (54.0 + dx, 146.0 + dy, 0.00, 0.96),
            (204.0 + dx, 142.0 + dy, 0.44, 0.92),
            (72.0 + dx, 114.0 + dy, 0.72, 0.78),
            (188.0 + dx, 110.0 + dy, 0.22, 0.80),
        )
        painter.save()
        for sx0, sy0, ph, sc in steam_specs:
            sp = (st.t * 0.34 + ph) % 1.0
            al = math.sin(sp * math.pi) * strength
            if al <= 0.04:
                continue
            rise = sp * 36.0 * sc
            drift = math.sin(st.t * 2.1 + ph * 6.28) * 5.0
            cx = sx0 + drift
            cy = sy0 - rise

            puff = QRadialGradient(QPointF(cx, cy), 13.5 * sc)
            puff.setColorAt(0.0, QColor(246, 254, 254, int(148 * al)))
            puff.setColorAt(0.55, QColor(174, 228, 228, int(92 * al)))
            puff.setColorAt(1.0, QColor(174, 228, 228, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(puff))
            painter.drawEllipse(QPointF(cx, cy), 13.5 * sc, 9.5 * sc)

            curl = QPainterPath()
            curl.moveTo(sx0, cy + 10.0 * sc)
            curl.cubicTo(
                sx0 - 9.5 * sc + drift,
                cy + 1.5 * sc,
                sx0 + 9.5 * sc + drift,
                cy - 9.0 * sc,
                sx0 + drift * 0.55,
                cy - 20.0 * sc,
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(ink_pen(QColor(138, 206, 208, int(135 * al)), 4.4 * sc))
            painter.drawPath(curl)
            painter.setPen(ink_pen(QColor(255, 255, 255, int(218 * al)), 2.1 * sc))
            painter.drawPath(curl)
        painter.restore()

    @staticmethod
    def _draw_zen_stack_sparkles(
        painter: QPainter,
        st: AnimalRenderState,
        strength: float,
    ) -> None:
        if strength <= 0.02:
            return
        cx = BASE_CX + (-st.body_dx if st.facing_right else st.body_dx) * 0.5
        cy = 72.0 + st.bob_y * 0.7
        stars = (
            (cx - 34.0, cy + 6.0, 7.2, 0.0),
            (cx + 36.0, cy - 6.0, 6.4, 1.8),
            (cx - 24.0, cy - 22.0, 5.4, 3.3),
            (cx + 26.0, cy + 16.0, 5.6, 4.7),
        )
        painter.save()
        for sx, sy, sr, ph in stars:
            tw = 0.65 + 0.35 * math.sin(st.t * 6.2 + ph)
            draw_sparkle_star(
                painter,
                sx,
                sy,
                sr * tw * strength,
                QColor(250, 198, 56, int(242 * strength)),
            )
        painter.restore()
