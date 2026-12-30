"""Hand-illustrated / 3D flocked plushie multi-frame Live 2.5D rig for PetClock's built-in animals."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Callable, Literal

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPixmap, QTransform

from ..live25d_engine import Live25DMeshEngine, Live25DParams
from ..models import get_app_root
from .base import (
    BASE_CX,
    BASE_H,
    BASE_W,
    AnimalPoseTargets,
    AnimalRenderState,
    BaseAnimalRig,
    clamp,
    draw_exhale_mist,
    smoothstep,
)
from .catalog import get_pet_spec
from .flow_morph import FlowMorphCache


def _smootherstep(x: float) -> float:
    """C2-continuous quintic smootherstep on `[0.0, 1.0]` for silky crossfades."""
    u = clamp(x, 0.0, 1.0)
    return u * u * u * (u * (u * 6.0 - 15.0) + 10.0)


def _inv_smootherstep(y: float) -> float:
    """Monotonic inverse of `_smootherstep` on `[0.0, 1.0]` via bisection."""
    yc = clamp(y, 0.0, 1.0)
    if yc <= 0.0:
        return 0.0
    if yc >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if _smootherstep(mid) < yc:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _lerp(a: float, b: float, w: float) -> float:
    return a + (b - a) * w


def _exp_alpha(dt: float, tau: float) -> float:
    if dt <= 0.0 or tau <= 0.0:
        return 1.0 if dt > 0.0 else 0.0
    return 1.0 - math.exp(-dt / tau)


def _is_same_action_pair(a: str, b: str) -> bool:
    if not a or not b or a == b:
        return False
    if a.startswith("__snap_") or b.startswith("__snap_"):
        return False
    if (a.endswith("_a") and b.endswith("_b")) or (a.endswith("_b") and b.endswith("_a")):
        return a[:-2] == b[:-2]
    return False


def _parse_frame_token(token: str) -> tuple[str, bool]:
    """Parse optional `:flip` suffix on a sprite frame key token."""
    if token.endswith(":flip"):
        return (token[:-5], True)
    return (token, False)


@dataclass(frozen=True)
class ActionChoreo:
    """Declarative multi-keyframe + soft-body choreography for a bespoke pet action."""

    frame_a: str
    frame_b: str
    mode: Literal["story", "cycle"] = "story"
    cycle_hz: float = 3.8
    a_start: float = 0.14
    b_start: float = 0.50
    end_recover: float = 0.88
    end_frame: str = "happy"
    burst_kind: str = "star"
    burst_count: int = 4
    secondary_burst_kind: str = ""
    bob_a: float = 0.0
    bob_b: float = -6.0
    tilt_a: float = -4.0
    tilt_b: float = 5.0
    sx_a: float = 1.04
    sy_a: float = 0.96
    sx_b: float = 0.96
    sy_b: float = 1.05
    sway_amp: float = 0.08
    roll_360: bool = False
    roll_end: float = 0.0
    badge_a: Literal["none", "excl", "quest", "sweat"] = "none"
    badge_b: Literal["none", "excl", "quest", "sweat"] = "none"
    blush: float = 0.0
    rim_rgb: tuple[float, float, float] | None = None
    smooth_cycle: bool = False
    cycle_cycles: float = 2.0
    rigid_prop: bool = False
    seq: tuple[str, ...] = ()
    loop_seq: tuple[str, ...] = ()
    loop_cycles: float = 2.0


def _sanitize_float(v: float, fallback: float = 0.0) -> float:
    return v if math.isfinite(v) else fallback


@dataclass(frozen=True)
class FrameAnatomy:
    """Optional per-frame UV landmark overrides & rigid prop lock for `RigAnatomy`.

    Normalized sprite UV convention:
    - `u`: 0.0 (left) -> 1.0 (right)
    - `v`: 0.0 (bottom) -> 1.0 (top); image pixel `y=0` is top, so `v = 1.0 - y / h`.
    """

    head_pivot_uv: tuple[float, float] | None = None
    head_radius_uv: float | None = None
    ear_l_uv: tuple[float, float] | None = None
    ear_l_pivot_uv: tuple[float, float] | None = None
    ear_r_uv: tuple[float, float] | None = None
    ear_r_pivot_uv: tuple[float, float] | None = None
    ear_radius_uv: float | None = None
    ear_strength: float | None = None
    tail_uv: tuple[float, float] | None = None
    tail_pivot_uv: tuple[float, float] | None = None
    tail_radius_uv: float | None = None
    tail_strength: float | None = None
    paw_l_uv: tuple[float, float] | None = None
    paw_l_pivot_uv: tuple[float, float] | None = None
    paw_r_uv: tuple[float, float] | None = None
    paw_r_pivot_uv: tuple[float, float] | None = None
    paw_radius_uv: float | None = None
    paw_strength: float | None = None
    muzzle_uv: tuple[float, float] | None = None
    muzzle_radius_uv: float | None = None
    eye_l_uv: tuple[float, float] | None = None
    eye_r_uv: tuple[float, float] | None = None
    eye_radius_uv: float | None = None
    foot_lock_v: float | None = None
    prop_lock_rect: tuple[float, float, float, float] | None = None
    motion_scale: float = 1.0


@dataclass(frozen=True)
class ResolvedAnatomy:
    """Resolved per-frame anatomical UV landmarks with no optional gaps."""

    head_pivot_uv: tuple[float, float]
    head_radius_uv: float
    ear_l_uv: tuple[float, float]
    ear_l_pivot_uv: tuple[float, float]
    ear_r_uv: tuple[float, float]
    ear_r_pivot_uv: tuple[float, float]
    ear_radius_uv: float
    ear_strength: float
    tail_uv: tuple[float, float]
    tail_pivot_uv: tuple[float, float]
    tail_radius_uv: float
    tail_strength: float
    paw_l_uv: tuple[float, float]
    paw_l_pivot_uv: tuple[float, float]
    paw_r_uv: tuple[float, float]
    paw_r_pivot_uv: tuple[float, float]
    paw_radius_uv: float
    paw_strength: float
    muzzle_uv: tuple[float, float]
    muzzle_radius_uv: float
    eye_l_uv: tuple[float, float]
    eye_r_uv: tuple[float, float]
    eye_radius_uv: float
    foot_lock_v: float
    prop_lock_rect: tuple[float, float, float, float] | None
    motion_scale: float


@dataclass(frozen=True)
class RigAnatomy:
    """Normalized sprite UV landmarks (`u: 0..1` L→R, `v: 0..1` bottom→top) for a plush pet."""

    head_pivot_uv: tuple[float, float] = (0.50, 0.44)
    head_radius_uv: float = 0.28
    ear_l_uv: tuple[float, float] = (0.30, 0.80)
    ear_l_pivot_uv: tuple[float, float] = (0.35, 0.72)
    ear_r_uv: tuple[float, float] = (0.70, 0.80)
    ear_r_pivot_uv: tuple[float, float] = (0.65, 0.72)
    ear_radius_uv: float = 0.14
    ear_strength: float = 1.0
    tail_uv: tuple[float, float] = (0.80, 0.28)
    tail_pivot_uv: tuple[float, float] = (0.68, 0.26)
    tail_radius_uv: float = 0.16
    tail_strength: float = 1.0
    paw_l_uv: tuple[float, float] = (0.38, 0.16)
    paw_l_pivot_uv: tuple[float, float] = (0.40, 0.28)
    paw_r_uv: tuple[float, float] = (0.62, 0.16)
    paw_r_pivot_uv: tuple[float, float] = (0.60, 0.28)
    paw_radius_uv: float = 0.13
    paw_strength: float = 1.0
    muzzle_uv: tuple[float, float] = (0.50, 0.54)
    muzzle_radius_uv: float = 0.11
    eye_l_uv: tuple[float, float] = (0.40, 0.61)
    eye_r_uv: tuple[float, float] = (0.60, 0.61)
    eye_radius_uv: float = 0.065
    foot_lock_v: float = 0.0
    prop_lock_rect: tuple[float, float, float, float] | None = None
    frame_anatomy: dict[str, FrameAnatomy] = field(default_factory=dict)

    def resolve(self, frame_key: str) -> ResolvedAnatomy:
        """Resolve final landmark coordinates for `frame_key`, applying smart fallbacks."""
        base_key, _ = _parse_frame_token(frame_key) if frame_key else ("", False)
        ov = self.frame_anatomy.get(base_key) if base_key else None
        if ov is None and base_key:
            if base_key == "grabbed_kick":
                g = self.frame_anatomy.get("grabbed")
                ov = replace(g, foot_lock_v=0.0) if g is not None else FrameAnatomy(foot_lock_v=0.0)
            elif base_key == "yawn_open":
                y = self.frame_anatomy.get("yawn_stretch")
                ov = replace(y, motion_scale=0.65) if y is not None else FrameAnatomy(motion_scale=0.65)
            elif base_key == "hop_crouch":
                ov = FrameAnatomy(foot_lock_v=0.0, motion_scale=0.55)
            elif base_key in ("walk_1", "walk_2", "walk_3", "walk_4"):
                wk = self.frame_anatomy.get("walk_hop")
                ov = (
                    replace(wk, foot_lock_v=0.0, motion_scale=0.42)
                    if wk is not None
                    else FrameAnatomy(foot_lock_v=0.0, motion_scale=0.42)
                )
            elif base_key in ("sing_1", "sing_2", "sing_3", "sing_4"):
                hp = self.frame_anatomy.get("happy")
                ov = replace(hp, motion_scale=0.65) if hp is not None else FrameAnatomy(motion_scale=0.65)
            elif base_key in ("sneeze_1", "sneeze_2", "sneeze_3", "sneeze_4"):
                ov = FrameAnatomy(motion_scale=0.60)
            elif base_key.endswith("_c"):
                stem_a = self.frame_anatomy.get(f"{base_key[:-2]}_a")
                if stem_a is not None:
                    ov = stem_a
            elif base_key.endswith("_d"):
                stem_b = self.frame_anatomy.get(f"{base_key[:-2]}_b")
                stem_a = self.frame_anatomy.get(f"{base_key[:-2]}_a")
                if stem_b is not None:
                    if stem_b.prop_lock_rect is None and stem_a is not None and stem_a.prop_lock_rect is not None:
                        ov = replace(stem_b, prop_lock_rect=stem_a.prop_lock_rect)
                    else:
                        ov = stem_b
                elif stem_a is not None:
                    ov = stem_a
        if ov is None:
            return ResolvedAnatomy(
                head_pivot_uv=self.head_pivot_uv,
                head_radius_uv=self.head_radius_uv,
                ear_l_uv=self.ear_l_uv,
                ear_l_pivot_uv=self.ear_l_pivot_uv,
                ear_r_uv=self.ear_r_uv,
                ear_r_pivot_uv=self.ear_r_pivot_uv,
                ear_radius_uv=self.ear_radius_uv,
                ear_strength=self.ear_strength,
                tail_uv=self.tail_uv,
                tail_pivot_uv=self.tail_pivot_uv,
                tail_radius_uv=self.tail_radius_uv,
                tail_strength=self.tail_strength,
                paw_l_uv=self.paw_l_uv,
                paw_l_pivot_uv=self.paw_l_pivot_uv,
                paw_r_uv=self.paw_r_uv,
                paw_r_pivot_uv=self.paw_r_pivot_uv,
                paw_radius_uv=self.paw_radius_uv,
                paw_strength=self.paw_strength,
                muzzle_uv=self.muzzle_uv,
                muzzle_radius_uv=self.muzzle_radius_uv,
                eye_l_uv=self.eye_l_uv,
                eye_r_uv=self.eye_r_uv,
                eye_radius_uv=self.eye_radius_uv,
                foot_lock_v=self.foot_lock_v,
                prop_lock_rect=self.prop_lock_rect,
                motion_scale=1.0,
            )
        return ResolvedAnatomy(
            head_pivot_uv=self.head_pivot_uv if ov.head_pivot_uv is None else ov.head_pivot_uv,
            head_radius_uv=self.head_radius_uv if ov.head_radius_uv is None else ov.head_radius_uv,
            ear_l_uv=self.ear_l_uv if ov.ear_l_uv is None else ov.ear_l_uv,
            ear_l_pivot_uv=self.ear_l_pivot_uv if ov.ear_l_pivot_uv is None else ov.ear_l_pivot_uv,
            ear_r_uv=self.ear_r_uv if ov.ear_r_uv is None else ov.ear_r_uv,
            ear_r_pivot_uv=self.ear_r_pivot_uv if ov.ear_r_pivot_uv is None else ov.ear_r_pivot_uv,
            ear_radius_uv=self.ear_radius_uv if ov.ear_radius_uv is None else ov.ear_radius_uv,
            ear_strength=self.ear_strength if ov.ear_strength is None else ov.ear_strength,
            tail_uv=self.tail_uv if ov.tail_uv is None else ov.tail_uv,
            tail_pivot_uv=self.tail_pivot_uv if ov.tail_pivot_uv is None else ov.tail_pivot_uv,
            tail_radius_uv=self.tail_radius_uv if ov.tail_radius_uv is None else ov.tail_radius_uv,
            tail_strength=self.tail_strength if ov.tail_strength is None else ov.tail_strength,
            paw_l_uv=self.paw_l_uv if ov.paw_l_uv is None else ov.paw_l_uv,
            paw_l_pivot_uv=self.paw_l_pivot_uv if ov.paw_l_pivot_uv is None else ov.paw_l_pivot_uv,
            paw_r_uv=self.paw_r_uv if ov.paw_r_uv is None else ov.paw_r_uv,
            paw_r_pivot_uv=self.paw_r_pivot_uv if ov.paw_r_pivot_uv is None else ov.paw_r_pivot_uv,
            paw_radius_uv=self.paw_radius_uv if ov.paw_radius_uv is None else ov.paw_radius_uv,
            paw_strength=self.paw_strength if ov.paw_strength is None else ov.paw_strength,
            muzzle_uv=self.muzzle_uv if ov.muzzle_uv is None else ov.muzzle_uv,
            muzzle_radius_uv=self.muzzle_radius_uv if ov.muzzle_radius_uv is None else ov.muzzle_radius_uv,
            eye_l_uv=self.eye_l_uv if ov.eye_l_uv is None else ov.eye_l_uv,
            eye_r_uv=self.eye_r_uv if ov.eye_r_uv is None else ov.eye_r_uv,
            eye_radius_uv=self.eye_radius_uv if ov.eye_radius_uv is None else ov.eye_radius_uv,
            foot_lock_v=self.foot_lock_v if ov.foot_lock_v is None else ov.foot_lock_v,
            prop_lock_rect=self.prop_lock_rect if ov.prop_lock_rect is None else ov.prop_lock_rect,
            motion_scale=clamp(_sanitize_float(ov.motion_scale, 1.0), 0.0, 1.5),
        )


@dataclass
class BonePose:
    """Articulated bone targets in unflipped sprite UV space (`facing_right=False`)."""

    head_rot_deg: float = 0.0
    head_dx: float = 0.0
    head_dy: float = 0.0
    head_yaw_deg: float = 0.0
    head_pitch_deg: float = 0.0
    ear_l_rot_deg: float = 0.0
    ear_r_rot_deg: float = 0.0
    ear_l_dy: float = 0.0
    ear_r_dy: float = 0.0
    ear_strength: float = 1.0
    tail_rot_deg: float = 0.0
    tail_sway_x: float = 0.0
    tail_sway_y: float = 0.0
    tail_strength: float = 1.0
    paw_l_rot_deg: float = 0.0
    paw_r_rot_deg: float = 0.0
    paw_l_dx: float = 0.0
    paw_l_dy: float = 0.0
    paw_r_dx: float = 0.0
    paw_r_dy: float = 0.0
    paw_strength: float = 1.0
    muzzle_chew: float = 0.0
    muzzle_squish_x: float = 0.0
    muzzle_squish_y: float = 0.0
    muzzle_sniff_y: float = 0.0
    eye_blink: float = 0.0
    eye_squint: float = 0.0
    spine_wave_amp: float = 0.0
    spine_wave_freq: float = 0.0
    spine_wave_phase: float = 0.0
    chest_pant: float = 0.0
    foot_lock_v: float | None = None
    prop_lock_rect: tuple[float, float, float, float] | None = None

    def copy(self) -> BonePose:
        return BonePose(**self.__dict__)

    def clamp_safe(self) -> BonePose:
        """Sanitize NaNs and clamp all articulated channels into plush-safe bounds."""
        return BonePose(
            head_rot_deg=clamp(_sanitize_float(self.head_rot_deg), -20.0, 20.0),
            head_dx=clamp(_sanitize_float(self.head_dx), -0.055, 0.055),
            head_dy=clamp(_sanitize_float(self.head_dy), -0.055, 0.055),
            head_yaw_deg=clamp(_sanitize_float(self.head_yaw_deg), -18.0, 18.0),
            head_pitch_deg=clamp(_sanitize_float(self.head_pitch_deg), -16.0, 16.0),
            ear_l_rot_deg=clamp(_sanitize_float(self.ear_l_rot_deg), -34.0, 34.0),
            ear_r_rot_deg=clamp(_sanitize_float(self.ear_r_rot_deg), -34.0, 34.0),
            ear_l_dy=clamp(_sanitize_float(self.ear_l_dy), -0.045, 0.045),
            ear_r_dy=clamp(_sanitize_float(self.ear_r_dy), -0.045, 0.045),
            ear_strength=clamp(_sanitize_float(self.ear_strength, 1.0), 0.0, 1.5),
            tail_rot_deg=clamp(_sanitize_float(self.tail_rot_deg), -38.0, 38.0),
            tail_sway_x=clamp(_sanitize_float(self.tail_sway_x), -0.075, 0.075),
            tail_sway_y=clamp(_sanitize_float(self.tail_sway_y), -0.050, 0.050),
            tail_strength=clamp(_sanitize_float(self.tail_strength, 1.0), 0.0, 1.5),
            paw_l_rot_deg=clamp(_sanitize_float(self.paw_l_rot_deg), -36.0, 36.0),
            paw_r_rot_deg=clamp(_sanitize_float(self.paw_r_rot_deg), -36.0, 36.0),
            paw_l_dx=clamp(_sanitize_float(self.paw_l_dx), -0.055, 0.055),
            paw_l_dy=clamp(_sanitize_float(self.paw_l_dy), -0.065, 0.065),
            paw_r_dx=clamp(_sanitize_float(self.paw_r_dx), -0.055, 0.055),
            paw_r_dy=clamp(_sanitize_float(self.paw_r_dy), -0.065, 0.065),
            paw_strength=clamp(_sanitize_float(self.paw_strength, 1.0), 0.0, 1.5),
            muzzle_chew=clamp(_sanitize_float(self.muzzle_chew), -1.0, 1.0),
            muzzle_squish_x=clamp(_sanitize_float(self.muzzle_squish_x), -0.20, 0.26),
            muzzle_squish_y=clamp(_sanitize_float(self.muzzle_squish_y), -0.20, 0.30),
            muzzle_sniff_y=clamp(_sanitize_float(self.muzzle_sniff_y), -0.030, 0.032),
            eye_blink=clamp(_sanitize_float(self.eye_blink), 0.0, 1.0),
            eye_squint=clamp(_sanitize_float(self.eye_squint), 0.0, 1.0),
            spine_wave_amp=clamp(_sanitize_float(self.spine_wave_amp), 0.0, 0.065),
            spine_wave_freq=clamp(_sanitize_float(self.spine_wave_freq), 0.0, 6.0),
            spine_wave_phase=_sanitize_float(self.spine_wave_phase),
            chest_pant=clamp(_sanitize_float(self.chest_pant), -1.0, 1.0),
            foot_lock_v=(
                None
                if self.foot_lock_v is None
                else clamp(_sanitize_float(self.foot_lock_v), 0.0, 1.0)
            ),
            prop_lock_rect=self.prop_lock_rect,
        )

    def scaled(self, k: float) -> BonePose:
        """Scale motion amplitudes by `k`, preserving eye blink & prop/foot locks."""
        kk = clamp(_sanitize_float(k, 1.0), 0.0, 1.5)
        return BonePose(
            head_rot_deg=self.head_rot_deg * kk,
            head_dx=self.head_dx * kk,
            head_dy=self.head_dy * kk,
            head_yaw_deg=self.head_yaw_deg * kk,
            head_pitch_deg=self.head_pitch_deg * kk,
            ear_l_rot_deg=self.ear_l_rot_deg * kk,
            ear_r_rot_deg=self.ear_r_rot_deg * kk,
            ear_l_dy=self.ear_l_dy * kk,
            ear_r_dy=self.ear_r_dy * kk,
            ear_strength=self.ear_strength,
            tail_rot_deg=self.tail_rot_deg * kk,
            tail_sway_x=self.tail_sway_x * kk,
            tail_sway_y=self.tail_sway_y * kk,
            tail_strength=self.tail_strength,
            paw_l_rot_deg=self.paw_l_rot_deg * kk,
            paw_r_rot_deg=self.paw_r_rot_deg * kk,
            paw_l_dx=self.paw_l_dx * kk,
            paw_l_dy=self.paw_l_dy * kk,
            paw_r_dx=self.paw_r_dx * kk,
            paw_r_dy=self.paw_r_dy * kk,
            paw_strength=self.paw_strength,
            muzzle_chew=self.muzzle_chew * kk,
            muzzle_squish_x=self.muzzle_squish_x * kk,
            muzzle_squish_y=self.muzzle_squish_y * kk,
            muzzle_sniff_y=self.muzzle_sniff_y * kk,
            eye_blink=self.eye_blink,
            eye_squint=self.eye_squint,
            spine_wave_amp=self.spine_wave_amp * kk,
            spine_wave_freq=self.spine_wave_freq,
            spine_wave_phase=self.spine_wave_phase,
            chest_pant=self.chest_pant * kk,
            foot_lock_v=self.foot_lock_v,
            prop_lock_rect=self.prop_lock_rect,
        )

    def lerp_to(self, target: BonePose, w: float, eye_w: float | None = None) -> BonePose:
        """Linearly interpolate all numeric bone channels toward `target`."""
        ew = w if eye_w is None else eye_w
        return BonePose(
            head_rot_deg=_lerp(self.head_rot_deg, target.head_rot_deg, w),
            head_dx=_lerp(self.head_dx, target.head_dx, w),
            head_dy=_lerp(self.head_dy, target.head_dy, w),
            head_yaw_deg=_lerp(self.head_yaw_deg, target.head_yaw_deg, w),
            head_pitch_deg=_lerp(self.head_pitch_deg, target.head_pitch_deg, w),
            ear_l_rot_deg=_lerp(self.ear_l_rot_deg, target.ear_l_rot_deg, w),
            ear_r_rot_deg=_lerp(self.ear_r_rot_deg, target.ear_r_rot_deg, w),
            ear_l_dy=_lerp(self.ear_l_dy, target.ear_l_dy, w),
            ear_r_dy=_lerp(self.ear_r_dy, target.ear_r_dy, w),
            ear_strength=_lerp(self.ear_strength, target.ear_strength, w),
            tail_rot_deg=_lerp(self.tail_rot_deg, target.tail_rot_deg, w),
            tail_sway_x=_lerp(self.tail_sway_x, target.tail_sway_x, w),
            tail_sway_y=_lerp(self.tail_sway_y, target.tail_sway_y, w),
            tail_strength=_lerp(self.tail_strength, target.tail_strength, w),
            paw_l_rot_deg=_lerp(self.paw_l_rot_deg, target.paw_l_rot_deg, w),
            paw_r_rot_deg=_lerp(self.paw_r_rot_deg, target.paw_r_rot_deg, w),
            paw_l_dx=_lerp(self.paw_l_dx, target.paw_l_dx, w),
            paw_l_dy=_lerp(self.paw_l_dy, target.paw_l_dy, w),
            paw_r_dx=_lerp(self.paw_r_dx, target.paw_r_dx, w),
            paw_r_dy=_lerp(self.paw_r_dy, target.paw_r_dy, w),
            paw_strength=_lerp(self.paw_strength, target.paw_strength, w),
            muzzle_chew=_lerp(self.muzzle_chew, target.muzzle_chew, w),
            muzzle_squish_x=_lerp(self.muzzle_squish_x, target.muzzle_squish_x, w),
            muzzle_squish_y=_lerp(self.muzzle_squish_y, target.muzzle_squish_y, w),
            muzzle_sniff_y=_lerp(self.muzzle_sniff_y, target.muzzle_sniff_y, w),
            eye_blink=_lerp(self.eye_blink, target.eye_blink, ew),
            eye_squint=_lerp(self.eye_squint, target.eye_squint, ew),
            spine_wave_amp=_lerp(self.spine_wave_amp, target.spine_wave_amp, w),
            spine_wave_freq=_lerp(self.spine_wave_freq, target.spine_wave_freq, w)
            if (self.spine_wave_amp > 0.001 and target.spine_wave_amp > 0.001)
            else target.spine_wave_freq,
            spine_wave_phase=target.spine_wave_phase,
            chest_pant=_lerp(self.chest_pant, target.chest_pant, w),
            foot_lock_v=target.foot_lock_v,
            prop_lock_rect=target.prop_lock_rect,
        )


class SpriteAnimalRig(BaseAnimalRig):
    """Multi-frame plush sprite rig with dual-texture crossfade & plush-safe kinematics."""

    style_key: str = ""
    actions: dict[str, ActionChoreo] = {}
    anatomy: RigAnatomy = RigAnatomy()
    exhale_mouth_xy: tuple[float, float] = (102.0, 146.0)
    tear_xy: tuple[float, float] = (130.0, 118.0)

    _RIGID_PROP_FRAMES: frozenset[str] = frozenset(
        {
            "onsen_a",
            "onsen_b",
            "onsen_c",
            "onsen_d",
            "sleepy_rest",
            "dig_a",
            "dig_c",
            "dig_d",
            "scarf_a",
            "scarf_b",
            "scarf_c",
            "scarf_d",
            "stack_a",
            "stack_b",
            "stack_c",
            "stack_d",
        }
    )
    _AIRBORNE_FRAMES: frozenset[str] = frozenset(
        {
            "walk_hop",
            "binky_b",
            "binky_c",
            "wardance_b",
            "wardance_c",
            "wardance_d",
            "leafroll_a",
            "leafroll_c",
            "grabbed",
            "grabbed_kick",
        }
    )
    _GENTLE_MORPH_PAIRS: frozenset[frozenset[str]] = frozenset(
        {
            frozenset({"idle", "happy"}),
            frozenset({"idle", "yawn_stretch"}),
            frozenset({"idle", "sleepy_rest"}),
            frozenset({"idle", "walk_hop"}),
            frozenset({"happy", "sleepy_rest"}),
            frozenset({"happy", "yawn_stretch"}),
            frozenset({"chase_a", "chase_b"}),
            frozenset({"dig_a", "dig_b"}),
            frozenset({"airplane_a", "airplane_b"}),
            frozenset({"squish_a", "squish_b"}),
            frozenset({"carrot_a", "carrot_b"}),
            frozenset({"binky_a", "binky_b"}),
            frozenset({"groom_a", "groom_b"}),
            frozenset({"loaf_a", "loaf_b"}),
            frozenset({"onsen_a", "onsen_b"}),
            frozenset({"stack_a", "stack_b"}),
            frozenset({"munch_a", "munch_b"}),
            frozenset({"bird_a", "bird_b"}),
            frozenset({"noodle_a", "noodle_b"}),
            frozenset({"wardance_a", "wardance_b"}),
            frozenset({"scarf_a", "scarf_b"}),
            frozenset({"gem_a", "gem_b"}),
            frozenset({"scare_a", "scare_b"}),
            frozenset({"tailhug_a", "tailhug_b"}),
            frozenset({"apple_a", "apple_b"}),
            frozenset({"leafroll_a", "leafroll_b"}),
        }
    )

    def __init__(self) -> None:
        self._pixmap_cache: dict[str, QPixmap] = {}
        self._mipmap_cache: dict[tuple[str, int], QPixmap] = {}
        self._centroid_cache: dict[str, tuple[float, float]] = {}

        # Ping-pong snapshot slots (max 3) for zero-pop mid-transition handoffs
        self._snap_pix: dict[str, QPixmap] = {}
        self._snap_ver: dict[str, int] = {}
        self._snap_centroid: dict[str, tuple[float, float]] = {}
        self._snap_slot_idx: int = 0
        self._snap_ver_seq: int = 1

        # Stateful dual-texture crossfade transition machine
        self._curr_key: str = ""
        self._curr_flip: bool = False
        self._prev_key: str = ""
        self._prev_flip: bool = False
        self._trans_elapsed: float = 0.0
        self._trans_dur: float = 0.44
        self._last_render_t: float = -1.0

        # Smooth-cycle entry crossfade tracking (no _prev_key wipe on entry!)
        self._in_smooth_pair: tuple[str, str] | None = None
        self._entry_prev_key: str = ""
        self._entry_prev_flip: bool = False
        self._entry_elapsed: float = 0.0
        self._entry_dur: float = 0.50

        # Exact visual state from the previous live frame (for lossless interruption bakes)
        self._last_blend_w: float = 1.0
        self._last_render_prev_key: str = ""
        self._last_render_prev_flip: bool = False
        self._last_render_curr_key: str = ""
        self._last_render_curr_flip: bool = False
        self._last_prev_uv: tuple[float, float] = (0.0, 0.0)
        self._last_curr_uv: tuple[float, float] = (0.0, 0.0)
        self._last_target_px: int = 384

        # Smoothed shader mood, kinematic regime, flip polarity & phase accumulator
        self._s_dim: float = 0.0
        self._s_blush: float = 0.0
        self._s_rim_glow: float = 0.0
        self._s_rim_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
        self._s_box_h: float = 1.54
        self._s_cry_alpha: float = 0.0
        self._s_rigid_w: float = 0.0
        self._s_air_w: float = 0.0
        self._s_breath_amp: float = 0.18
        self._s_grabbed_w: float = 0.0
        self._s_exercise_w: float = 0.0
        self._s_rest_bob_w: float = 0.0
        self._breath_phase: float = 0.0
        self._s_prev_uv: tuple[float, float] = (0.0, 0.0)
        self._s_curr_uv: tuple[float, float] = (0.0, 0.0)
        self._s_flip_sign: float = 1.0
        self._flip_start_sign: float = 1.0
        self._flip_target_sign: float = 1.0
        self._flip_elapsed: float = 0.26
        self._flip_dur: float = 0.26
        self._roll_active: bool = False
        self._roll_sign_latch: float = 1.0

        # Action burst trackers & elastic swap recoil
        self._last_action_pose: str = ""
        self._story_burst_fired: bool = False
        self._cycle_burst_idx: int = -1
        self._swap_pulse: float = 0.0
        self._last_smooth_pick: str = ""

        # Smoothed articulated bone state
        self._s_bone: BonePose = BonePose()
        self._bone_initialized: bool = False

    # ------------------------------------------------------------------
    # Asset Loading, Mipmap Cache & Alpha-Centroid Cache
    # ------------------------------------------------------------------
    def _sprite_dir(self):
        return get_app_root() / "assets" / "pets" / self.style_key

    def _has_frame(self, frame_key: str) -> bool:
        """Return True if `frame_key.png` exists on disk (no stale negative cache)."""
        if not frame_key:
            return False
        if frame_key.startswith("__snap_"):
            snap = self._snap_pix.get(frame_key)
            return snap is not None and not snap.isNull()
        cached = self._pixmap_cache.get(frame_key)
        if cached is not None and not cached.isNull():
            return True
        return (self._sprite_dir() / f"{frame_key}.png").exists()

    def _load_frame(self, frame_key: str) -> QPixmap | None:
        if frame_key.startswith("__snap_"):
            snap = self._snap_pix.get(frame_key)
            return snap if (snap is not None and not snap.isNull()) else None
        cached = self._pixmap_cache.get(frame_key)
        if cached is not None and not cached.isNull():
            return cached

        path = self._sprite_dir() / f"{frame_key}.png"
        if path.exists():
            pix = QPixmap(str(path))
            if not pix.isNull():
                self._pixmap_cache[frame_key] = pix
                return pix
        if frame_key != "idle":
            return self._load_fallback_idle()
        return None

    def _load_fallback_idle(self) -> QPixmap | None:
        idle = self._pixmap_cache.get("idle")
        if idle is not None:
            return idle if not idle.isNull() else None
        path = self._sprite_dir() / "idle.png"
        if path.exists():
            pix = QPixmap(str(path))
            if not pix.isNull():
                self._pixmap_cache["idle"] = pix
                return pix
        self._pixmap_cache["idle"] = QPixmap()
        return None

    def _get_crisp(self, frame_key: str, pix: QPixmap, target_px: int) -> QPixmap:
        bucket = max(128, min(512, ((int(target_px) + 31) // 32) * 32))
        if pix.width() <= bucket and pix.height() <= bucket:
            return pix
        ck = (frame_key, bucket)
        hit = self._mipmap_cache.get(ck)
        if hit is not None:
            return hit
        scaled = pix.scaled(
            bucket,
            bucket,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        if len(self._mipmap_cache) >= 36:
            self._mipmap_cache.pop(next(iter(self._mipmap_cache)))
        self._mipmap_cache[ck] = scaled
        return scaled

    def _get_tex_version(self, frame_key: str) -> int:
        if frame_key.startswith("__snap_"):
            return self._snap_ver.get(frame_key, 1)
        return 1

    def _pick_snap_slot(self, *avoid_keys: str) -> str:
        avoid = {k for k in avoid_keys if k}
        for _ in range(3):
            cand = f"__snap_{self._snap_slot_idx}"
            self._snap_slot_idx = (self._snap_slot_idx + 1) % 3
            if cand not in avoid:
                return cand
        return "__snap_0"

    def _bake_snapshot(
        self,
        prev_key: str,
        prev_flip: bool,
        curr_key: str,
        curr_flip: bool,
        blend_w: float,
        prev_uv_shift: tuple[float, float],
        curr_uv_shift: tuple[float, float],
        target_px: int,
        avoid_keys: tuple[str, ...] = (),
    ) -> str | None:
        prev_pix = self._load_frame(prev_key)
        curr_pix = self._load_frame(curr_key)
        if prev_pix is None or curr_pix is None or prev_pix.isNull() or curr_pix.isNull():
            return None
        snap_px = max(256, min(512, int(target_px)))
        comp = self._compose_cpu_blend(
            prev_key,
            prev_pix,
            curr_key,
            curr_pix,
            blend_w,
            prev_flip != curr_flip,
            prev_uv_shift,
            curr_uv_shift,
            snap_px,
        )
        slot = self._pick_snap_slot(prev_key, curr_key, *avoid_keys)
        self._snap_pix[slot] = QPixmap.fromImage(comp)
        self._snap_ver_seq += 1
        self._snap_ver[slot] = self._snap_ver_seq
        stale_mips = [ck for ck in self._mipmap_cache if ck[0] == slot]
        for ck in stale_mips:
            self._mipmap_cache.pop(ck, None)
        cp_x, cp_y = self._get_centroid(prev_key)
        if prev_flip != curr_flip:
            cp_x = 1.0 - cp_x
        cc_x, cc_y = self._get_centroid(curr_key)
        bw = clamp(blend_w, 0.0, 1.0)
        self._snap_centroid[slot] = (
            clamp(cp_x * (1.0 - bw) + cc_x * bw, 0.0, 1.0),
            clamp(cp_y * (1.0 - bw) + cc_y * bw, 0.0, 1.0),
        )
        return slot

    def _get_centroid(self, frame_key: str) -> tuple[float, float]:
        """Return lazy cached normalized alpha centroid `(cx_norm, cy_norm)` in `[0..1]`."""
        if frame_key.startswith("__snap_"):
            return self._snap_centroid.get(frame_key, (0.5, 0.5))
        cached = self._centroid_cache.get(frame_key)
        if cached is not None:
            return cached
        pix = self._load_frame(frame_key)
        if pix is None or pix.isNull():
            self._centroid_cache[frame_key] = (0.5, 0.5)
            return (0.5, 0.5)
        qimg = pix.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
        w, h = qimg.width(), qimg.height()
        if w <= 0 or h <= 0:
            self._centroid_cache[frame_key] = (0.5, 0.5)
            return (0.5, 0.5)
        ptr = qimg.bits()
        ptr.setsize(qimg.sizeInBytes())
        bpl = qimg.bytesPerLine()
        raw = np.frombuffer(ptr, dtype=np.uint8).reshape(h, bpl)[:, : w * 4]
        alpha = raw[:, 3::4]
        ys, xs = np.where(alpha > 20)
        if xs.size == 0:
            res = (0.5, 0.5)
        else:
            res = (
                clamp(float(xs.mean()) / float(w), 0.0, 1.0),
                clamp(float(ys.mean()) / float(h), 0.0, 1.0),
            )
        self._centroid_cache[frame_key] = res
        return res

    # ------------------------------------------------------------------
    # Keyframe & Smooth-Cycle Resolution
    # ------------------------------------------------------------------
    @staticmethod
    def _cycle_beat(p: float, ch: ActionChoreo) -> int:
        span = max(0.05, ch.end_recover - ch.a_start)
        local_p = clamp((p - ch.a_start) / span, 0.0, 0.9999)
        n_beats = 4 if ch.cycle_hz < 2.5 else 5
        return int(local_p * n_beats)

    @staticmethod
    def _smooth_cycle_state(
        p: float, ch: ActionChoreo
    ) -> tuple[str | None, float, float]:
        """Resolve smooth_cycle state inside `[a_start, end_recover]`.

        Returns `(single_key_or_none, w_ab, u_cycle)`:
        - `local_p < 0.10`: `(ch.frame_a, 0.0, 0.0)`
        - `0.10 <= local_p <= 0.92`: `(None, w_ab, u)` -> continuous 2-tex blend `(frame_a, frame_b, w_ab)`
        - `local_p > 0.92`: `(end_hold_frame, 1.0 or 0.0, 1.0)`
        """
        span = max(0.05, ch.end_recover - ch.a_start)
        local_p = clamp((p - ch.a_start) / span, 0.0, 1.0)
        if local_p < 0.10:
            return (ch.frame_a, 0.0, 0.0)
        if local_p <= 0.92:
            u = (local_p - 0.10) / 0.82
            w_ab = _smootherstep(0.5 - 0.5 * math.cos(u * ch.cycle_cycles * 2.0 * math.pi))
            return (None, w_ab, u)
        end_is_b = abs((ch.cycle_cycles % 1.0) - 0.5) < 0.25
        return (ch.frame_b if end_is_b else ch.frame_a, 1.0 if end_is_b else 0.0, 1.0)

    def _resolve_token_seq(self, tokens: tuple[str, ...]) -> tuple[tuple[str, bool], ...]:
        out: list[tuple[str, bool]] = []
        for tok in tokens:
            key, fl = _parse_frame_token(tok)
            if self._has_frame(key):
                out.append((key, fl))
        return tuple(out)

    def _resolve_loop_seq(self, ch: ActionChoreo) -> tuple[tuple[str, bool], ...]:
        if not ch.loop_seq:
            return ()
        return self._resolve_token_seq(ch.loop_seq)

    def _resolve_action_seq(self, ch: ActionChoreo) -> tuple[tuple[str, bool], ...]:
        """Resolve ordered `(frame_key, extra_flip)` frames for a signature `ActionChoreo`."""
        if ch.seq:
            avail = self._resolve_token_seq(ch.seq)
            if avail:
                return avail
        stem = ch.frame_a[:-2] if ch.frame_a.endswith("_a") else ""
        if stem:
            candidates = (ch.frame_a, f"{stem}_c", ch.frame_b, f"{stem}_d")
            avail = self._resolve_token_seq(candidates)
            if avail:
                return avail
        return self._resolve_token_seq((ch.frame_a, ch.frame_b)) or ((ch.frame_a, False),)

    def _resolve_frame_spec(
        self, st: AnimalRenderState
    ) -> tuple[str, bool, tuple[tuple[str, bool], tuple[str, bool], float] | None]:
        """Return `(target_key, extra_flip, optional_smooth_pair)` for flow-morph / crisp cut."""
        pose = st.pose
        p = clamp(st.action_progress, 0.0, 1.0)

        if st.is_exercise or pose == "exercise":
            phase = (st.exercise_step_phase or "").strip().lower()
            ex_p = clamp(st.exercise_step_progress, 0.0, 1.0)
            if phase == "close":
                return ("sleepy_rest", False, None)
            if phase in ("up", "inhale", "open", "hold", "reach", "cat_inhale"):
                return ("exercise_up", False, None)
            if phase in ("left", "right"):
                return ("exercise_lean", phase == "right", None)
            if phase in ("circle_cw", "circle_ccw"):
                cyc_p = (
                    ex_p
                    if (st.exercise_paused or st.exercise_frozen or ex_p > 0.001)
                    else ((max(0.0, st.t) * 0.45) % 1.0)
                )
                quads = (
                    ("exercise_up", False),
                    ("exercise_lean", phase == "circle_cw"),
                    ("idle", False),
                    ("exercise_lean", phase != "circle_cw"),
                )
                qk, qfl = quads[int(cyc_p * 4.0) % 4]
                return (qk, qfl, None)
            if phase == "cat_exhale":
                return (
                    "hop_crouch" if self._has_frame("hop_crouch") else "exercise_lean",
                    False,
                    None,
                )
            if phase == "squeeze":
                if 0.18 <= ex_p <= 0.82 and self._has_frame("idle_blink"):
                    return ("idle_blink", False, None)
                return ("happy", False, None)
            if phase in ("exhale", "relax"):
                return ("happy", False, None)
            return ("idle", False, None)

        ch = self.actions.get(pose)
        if ch is not None:
            if p < ch.a_start:
                return ("idle", False, None)
            if p >= ch.end_recover:
                ek, efl = _parse_frame_token(ch.end_frame)
                return (ek, efl, None)
            loop_seq = self._resolve_loop_seq(ch)
            if loop_seq and p < ch.b_start:
                span = max(0.05, ch.b_start - ch.a_start)
                u = clamp((p - ch.a_start) / span, 0.0, 0.9999)
                pos = u * max(1.0, ch.loop_cycles) * len(loop_seq)
                i0 = int(pos) % len(loop_seq)
                i1 = (i0 + 1) % len(loop_seq)
                frac = pos - math.floor(pos)
                (k0, fl0), (k1, fl1) = loop_seq[i0], loop_seq[i1]
                return (k0, fl0, ((k0, fl0), (k1, fl1), frac))
            seq = self._resolve_action_seq(ch)
            if loop_seq and p >= ch.b_start:
                span = max(0.05, ch.end_recover - ch.b_start)
                u = clamp((p - ch.b_start) / span, 0.0, 0.9999)
                k, fl = seq[min(len(seq) - 1, int(u * len(seq)))]
                return (k, fl, None)
            span = max(0.05, ch.end_recover - ch.a_start)
            local_p = clamp((p - ch.a_start) / span, 0.0, 0.9999)
            if ch.mode == "cycle":
                n_cycles = max(1.6, ch.cycle_cycles)
                pos = local_p * n_cycles * len(seq)
                i0 = int(pos) % len(seq)
                i1 = (i0 + 1) % len(seq)
                frac = pos - math.floor(pos)
                (k0, fl0), (k1, fl1) = seq[i0], seq[i1]
                return (k0, fl0, ((k0, fl0), (k1, fl1), frac))
            k, fl = seq[min(len(seq) - 1, int(local_p * len(seq)))]
            return (k, fl, None)

        if pose == "walk":
            walk_seq = tuple(
                k for k in ("walk_1", "walk_2", "walk_3", "walk_4") if self._has_frame(k)
            )
            if walk_seq:
                hp = clamp(st.hop_phase, 0.0, 0.9999)
                if self.style_key == "lop_bunny" and len(walk_seq) >= 4:
                    if hp < 0.20:
                        return (walk_seq[0], False, None)
                    if hp < 0.52:
                        return (walk_seq[1], False, None)
                    if hp < 0.82:
                        return (walk_seq[2], False, None)
                    return (walk_seq[3], False, None)
                ph = hp if hp > 0.001 else ((max(0.0, st.t) * 1.45) % 1.0)
                pos = ph * len(walk_seq)
                i0 = int(pos) % len(walk_seq)
                i1 = (i0 + 1) % len(walk_seq)
                frac = pos - math.floor(pos)
                k0, k1 = walk_seq[i0], walk_seq[i1]
                return (k0, False, ((k0, False), (k1, False), frac))
            return ("walk_hop", False, None)

        if pose == "remind_stand":
            return ("exercise_up" if ((max(0.0, st.t) * 1.45) % 2.0) < 1.0 else "happy", False, None)

        if pose == "memo_alert":
            return ("happy" if ((max(0.0, st.t) * 1.25) % 2.0) < 1.0 else "exercise_up", False, None)

        if pose == "sneeze":
            if self._has_frame("sneeze_1"):
                if p < 0.06 or p >= 0.90:
                    return ("idle", False, None)
                if p < 0.24:
                    return ("sneeze_1", False, None)
                if p < 0.46:
                    k = "sneeze_2" if self._has_frame("sneeze_2") else "sneeze_1"
                    return (k, False, None)
                if p < 0.68:
                    k = "sneeze_3" if self._has_frame("sneeze_3") else "happy"
                    return (k, False, None)
                k = "sneeze_4" if self._has_frame("sneeze_4") else "happy"
                return (k, False, None)
            return ("idle" if p < 0.46 else "happy", False, None)

        if pose == "sing_hum":
            sing_seq = tuple(
                k for k in ("sing_1", "sing_2", "sing_3", "sing_4") if self._has_frame(k)
            )
            if sing_seq:
                cyc = (p * 2.6) if (0.0 < p < 0.999) else (max(0.0, st.t) * 0.45)
                pos = cyc * len(sing_seq)
                i0 = int(pos) % len(sing_seq)
                i1 = (i0 + 1) % len(sing_seq)
                frac = pos - math.floor(pos)
                k0, k1 = sing_seq[i0], sing_seq[i1]
                return (k0, False, ((k0, False), (k1, False), frac))
            return ("happy", False, None)

        if pose == "yawn_stretch":
            if p < 0.10:
                return ("idle", False, None)
            if p < 0.48 and self._has_frame("yawn_open"):
                return ("yawn_open", False, None)
            if p < 0.82:
                return ("yawn_stretch", False, None)
            return ("happy", False, None)

        if pose == "joy_hop":
            crouch = "hop_crouch" if self._has_frame("hop_crouch") else "idle"
            air = "walk_hop" if self._has_frame("walk_hop") else "happy"
            if p < 0.11 or (0.34 <= p < 0.52) or (0.75 <= p < 0.85):
                return (crouch, False, None)
            if p < 0.34 or (0.52 <= p < 0.75):
                return (air, False, None)
            return ("happy", False, None)

        if pose == "grabbed":
            if self._has_frame("grabbed_kick"):
                w = _smootherstep(0.5 - 0.5 * math.cos(max(0.0, st.t) * 11.5))
                return (
                    "grabbed" if w < 0.5 else "grabbed_kick",
                    False,
                    (("grabbed", False), ("grabbed_kick", False), w),
                )
            return ("grabbed", False, None)

        if pose == "dizzy_spin":
            return ("cry_pout", False, None)

        if pose == "cry_pout":
            return ("cry_pout", False, None)

        if pose in ("sleepy", "break_relax"):
            return ("sleepy_rest", False, None)

        if pose == "petting_bliss":
            if self._has_frame("idle_blink"):
                w = _smootherstep(0.5 - 0.5 * math.cos(max(0.0, st.t) * 3.8))
                return (
                    "happy" if w < 0.5 else "idle_blink",
                    False,
                    (("happy", False), ("idle_blink", False), w),
                )
            return ("happy", False, None)

        if pose == "happy":
            if st.blink > 0.04 and self._has_frame("idle_blink"):
                bw = clamp(st.blink, 0.0, 1.0)
                return (
                    "happy" if bw < 0.5 else "idle_blink",
                    False,
                    (("happy", False), ("idle_blink", False), bw),
                )
            return ("happy", False, None)

        if pose == "roll_tumble":
            return ("walk_hop" if 0.10 <= p <= 0.88 else "idle", False, None)

        if st.blink > 0.04 and self._has_frame("idle_blink"):
            bw = clamp(st.blink, 0.0, 1.0)
            return (
                "idle" if bw < 0.5 else "idle_blink",
                False,
                (("idle", False), ("idle_blink", False), bw),
            )
        return ("idle", False, None)

    def _select_frame(self, st: AnimalRenderState) -> tuple[str, bool]:
        """Return `(frame_key, extra_horizontal_flip)` for the current render state."""
        key, flip, _pair = self._resolve_frame_spec(st)
        return (key, flip)

    # ------------------------------------------------------------------
    # Signature Action Choreography Targets & Particle Bursts
    # ------------------------------------------------------------------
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
        ch = self.actions.get(pose)
        if ch is None:
            if self._last_action_pose:
                self._last_action_pose = ""
                self._story_burst_fired = False
                self._cycle_burst_idx = -1
            return None

        p = clamp(p, 0.0, 1.0)
        if pose != self._last_action_pose or p < 0.06:
            self._last_action_pose = pose
            self._story_burst_fired = False
            self._cycle_burst_idx = -1

        roll_deg = 0.0
        roll_end = ch.roll_end if ch.roll_end > ch.a_start else ch.end_recover
        if ch.roll_360 and ch.a_start <= p <= roll_end:
            span = max(0.05, roll_end - ch.a_start)
            roll_deg = -360.0 * _smootherstep((p - ch.a_start) / span)

        sway_wave = math.sin(t * 6.4) * ch.sway_amp
        gentle_crown = sway_wave * 16.0
        gentle_stamen = sway_wave * 24.0
        rig_k = 0.25 if ch.rigid_prop else 1.0

        # Continuous C1/C2 anchor values at segment boundaries (zero step jumps!)
        ant_bob = 1.6 * rig_k
        ant_tilt = ch.tilt_a * 0.35
        ant_sx = 1.0 + 0.018 * rig_k
        ant_sy = 1.0 - 0.018 * rig_k
        ant_blush = ch.blush * 0.25
        end_happy_blush = 0.25 if ch.end_frame == "happy" else 0.0

        if p < ch.a_start:
            # Smooth plush anticipation cushion starting strictly from neutral idle
            u = _smootherstep(p / max(0.04, ch.a_start))
            return AnimalPoseTargets(
                bob_y=ant_bob * u,
                tilt=ant_tilt * u,
                shear_x=0.0,
                sx=_lerp(1.0, ant_sx, u),
                sy=_lerp(1.0, ant_sy, u),
                crown_deg=gentle_crown * 0.65 * u,
                stamen_deg=gentle_stamen * 0.65 * u,
                face_mode="open",
                blush=ant_blush * u,
                emotion_badge=ch.badge_a if u > 0.55 else "none",
            )

        if p >= ch.end_recover:
            # Soft plush settle cushion starting strictly from the previous segment's end value
            if ch.mode == "cycle":
                if ch.smooth_cycle:
                    end_is_b = abs((ch.cycle_cycles % 1.0) - 0.5) < 0.25
                else:
                    n_beats = 4 if ch.cycle_hz < 2.5 else 5
                    end_is_b = (n_beats % 2) == 1
                end_bob = ch.bob_b if end_is_b else ch.bob_a
                end_tilt = ch.tilt_b if end_is_b else ch.tilt_a
                end_sx = ch.sx_b if end_is_b else ch.sx_a
                end_sy = ch.sy_b if end_is_b else ch.sy_a
                end_blush = ch.blush * (1.0 if end_is_b else 0.70)
            else:
                end_bob = ch.bob_b
                end_tilt = ch.tilt_b
                end_sx = ch.sx_b
                end_sy = ch.sy_b
                end_blush = ch.blush

            u = _smootherstep((p - ch.end_recover) / max(0.04, 1.0 - ch.end_recover))
            settle = math.sin(u * math.pi)
            return AnimalPoseTargets(
                bob_y=_lerp(end_bob, 0.0, u) + settle * 1.2 * rig_k,
                tilt=_lerp(end_tilt, 0.0, u),
                shear_x=0.0,
                sx=_lerp(end_sx, 1.0, u) + settle * 0.012 * rig_k,
                sy=_lerp(end_sy, 1.0, u) - settle * 0.012 * rig_k,
                crown_deg=gentle_crown * (1.0 - u),
                stamen_deg=gentle_stamen * (1.0 - u),
                face_mode="happy",
                blush=_lerp(end_blush, end_happy_blush, u),
            )

        if ch.mode == "cycle":
            if ch.smooth_cycle:
                span = max(0.05, ch.end_recover - ch.a_start)
                local_p = clamp((p - ch.a_start) / span, 0.0, 1.0)
                single_k, w_ab, u_cyc = self._smooth_cycle_state(p, ch)
                if single_k is None and not snap_immediate and w_ab >= 0.72:
                    peak_idx = int(u_cyc * ch.cycle_cycles)
                    if peak_idx != self._cycle_burst_idx:
                        self._cycle_burst_idx = peak_idx
                        if ch.burst_kind and ch.burst_count > 0:
                            emit_fn(
                                ch.burst_kind,
                                130.0,
                                98.0,
                                max(1, ch.burst_count // 2),
                            )
                        if ch.secondary_burst_kind:
                            emit_fn(
                                ch.secondary_burst_kind,
                                130.0,
                                122.0,
                                max(1, ch.burst_count // 2),
                            )

                if single_k is not None and local_p < 0.10:
                    # Seamless ramp from anticipation end -> cycle pose A
                    u_pre = _smootherstep(local_p / 0.10)
                    return AnimalPoseTargets(
                        bob_y=_lerp(ant_bob, ch.bob_a, u_pre),
                        tilt=_lerp(ant_tilt, ch.tilt_a, u_pre),
                        shear_x=0.0,
                        roll_deg=roll_deg,
                        sx=_lerp(ant_sx, ch.sx_a, u_pre),
                        sy=_lerp(ant_sy, ch.sy_a, u_pre),
                        crown_deg=_lerp(gentle_crown * 0.65, gentle_crown, u_pre),
                        stamen_deg=_lerp(gentle_stamen * 0.65, gentle_stamen, u_pre),
                        face_mode="happy",
                        blush=_lerp(ant_blush, ch.blush * 0.70, u_pre),
                        emotion_badge=ch.badge_a,
                    )

                bob = _lerp(ch.bob_a, ch.bob_b, w_ab)
                tilt = _lerp(ch.tilt_a, ch.tilt_b, w_ab)
                sx = _lerp(ch.sx_a, ch.sx_b, w_ab)
                sy = _lerp(ch.sy_a, ch.sy_b, w_ab)
                return AnimalPoseTargets(
                    bob_y=bob,
                    tilt=tilt,
                    shear_x=0.0,
                    roll_deg=roll_deg,
                    sx=sx,
                    sy=sy,
                    crown_deg=gentle_crown,
                    stamen_deg=gentle_stamen,
                    face_mode="bliss" if w_ab >= 0.5 else "happy",
                    blush=ch.blush * (0.70 + 0.30 * w_ab),
                    emotion_badge=ch.badge_b if w_ab >= 0.5 else ch.badge_a,
                )

            span = max(0.05, ch.end_recover - ch.a_start)
            local_p = clamp((p - ch.a_start) / span, 0.0, 1.0)
            n_beats = 4 if ch.cycle_hz < 2.5 else 5
            beat = self._cycle_beat(p, ch)
            is_b = (beat % 2) == 1

            if not snap_immediate and beat != self._cycle_burst_idx:
                self._cycle_burst_idx = beat
                if is_b and ch.secondary_burst_kind:
                    emit_fn(
                        ch.secondary_burst_kind,
                        130.0,
                        118.0,
                        max(1, ch.burst_count // 2),
                    )
                elif ch.burst_kind:
                    emit_fn(ch.burst_kind, 130.0, 96.0, max(1, ch.burst_count // 2))

            # Smooth sinusoidal kinematics even for non-smooth cycle fallback
            w_cyc = _smootherstep(0.5 - 0.5 * math.cos(local_p * n_beats * math.pi))
            lead_u = _smootherstep(local_p / 0.12)
            pulse = math.sin(local_p * n_beats * math.pi)
            bob_c = _lerp(ch.bob_a, ch.bob_b, w_cyc) - abs(pulse) * 1.4 * lead_u * rig_k
            tilt_c = _lerp(ch.tilt_a, ch.tilt_b, w_cyc) + pulse * 1.0 * lead_u
            sx_c = _lerp(ch.sx_a, ch.sx_b, w_cyc)
            sy_c = _lerp(ch.sy_a, ch.sy_b, w_cyc)
            return AnimalPoseTargets(
                bob_y=_lerp(ant_bob, bob_c, lead_u),
                tilt=_lerp(ant_tilt, tilt_c, lead_u),
                shear_x=0.0,
                roll_deg=roll_deg,
                sx=_lerp(ant_sx, sx_c, lead_u),
                sy=_lerp(ant_sy, sy_c, lead_u),
                crown_deg=_lerp(gentle_crown * 0.65, gentle_crown, lead_u),
                stamen_deg=_lerp(gentle_stamen * 0.65, gentle_stamen, lead_u),
                face_mode="bliss" if w_cyc >= 0.5 else "happy",
                blush=_lerp(ant_blush, ch.blush * (0.70 + 0.30 * w_cyc), lead_u),
                emotion_badge=ch.badge_b if is_b else ch.badge_a,
            )

        # Story mode: Phase A -> Phase B climax (continuous across all boundaries!)
        if p < ch.b_start:
            u = _smootherstep((p - ch.a_start) / max(0.04, ch.b_start - ch.a_start))
            env_mid = math.sin(u * math.pi)
            micro = math.sin(t * 5.2) * env_mid
            return AnimalPoseTargets(
                bob_y=_lerp(ant_bob, ch.bob_a, u) + micro * 0.9 * rig_k,
                tilt=_lerp(ant_tilt, ch.tilt_a, u) + micro * 0.8,
                shear_x=0.0,
                roll_deg=roll_deg,
                sx=_lerp(ant_sx, ch.sx_a, u),
                sy=_lerp(ant_sy, ch.sy_a, u),
                crown_deg=_lerp(gentle_crown * 0.65, gentle_crown, u),
                stamen_deg=_lerp(gentle_stamen * 0.65, gentle_stamen, u),
                face_mode="open",
                blush=_lerp(ant_blush, ch.blush * 0.72, u),
                emotion_badge=ch.badge_a,
            )

        # Climax Phase B: smoothly ease from Phase A end into Phase B, hold warmly, return cleanly
        b_span = max(0.04, ch.end_recover - ch.b_start)
        u_b = clamp((p - ch.b_start) / b_span, 0.0, 1.0)
        u_in = _smootherstep(u_b / min(0.45, max(0.22, 0.14 / b_span)))
        if not snap_immediate and not self._story_burst_fired:
            self._story_burst_fired = True
            if ch.burst_kind and ch.burst_count > 0:
                emit_fn(ch.burst_kind, 130.0, 94.0, ch.burst_count)
            if ch.secondary_burst_kind:
                emit_fn(
                    ch.secondary_burst_kind,
                    130.0,
                    126.0,
                    max(2, ch.burst_count - 1),
                )

        pop_arc = math.sin(u_b * math.pi)
        return AnimalPoseTargets(
            bob_y=_lerp(ch.bob_a, ch.bob_b, u_in) - pop_arc * 1.8 * rig_k,
            tilt=_lerp(ch.tilt_a, ch.tilt_b, u_in) + math.sin(t * 4.6) * 1.0 * pop_arc,
            shear_x=0.0,
            roll_deg=roll_deg,
            sx=_lerp(ch.sx_a, ch.sx_b, u_in) - pop_arc * 0.008 * rig_k,
            sy=_lerp(ch.sy_a, ch.sy_b, u_in) + pop_arc * 0.010 * rig_k,
            crown_deg=gentle_crown,
            stamen_deg=gentle_stamen,
            face_mode="bliss" if ch.blush >= 0.35 else "happy",
            blush=_lerp(ch.blush * 0.72, ch.blush, u_in),
            emotion_badge=ch.badge_b,
        )

    # ------------------------------------------------------------------
    # Articulated Bone Choreography (Shared Poses + Poke + Default Actions)
    # ------------------------------------------------------------------
    def compute_bone_motion(
        self, st: AnimalRenderState, frame_key: str
    ) -> BonePose | None:
        """Override in species subclasses to supply bespoke articulated bone poses.

        Return a `BonePose` in unflipped sprite UV space (`facing_right=False`) for
        custom signature actions, or `None` to use the built-in articulated defaults.
        """
        return None

    def default_bone_pose(self, st: AnimalRenderState, frame_key: str) -> BonePose:
        """Compute the built-in articulated `BonePose` for `st` and `frame_key`."""
        res = self.anatomy.resolve(frame_key)
        if st.is_exercise or st.pose == "exercise":
            return self._compute_exercise_bone_pose(st)
        ch = self.actions.get(st.pose)
        if ch is not None:
            return self._compute_default_action_bone_pose(st, ch)
        return self._compute_shared_bone_pose(st, frame_key, res)

    def _compute_exercise_bone_pose(self, st: AnimalRenderState) -> BonePose:
        phase = (st.exercise_step_phase or "").strip().lower()
        ex_p = clamp(st.exercise_step_progress, 0.0, 1.0)
        t = st.t
        b = math.sin(t * 2.2)
        if st.exercise_paused or st.exercise_frozen:
            return BonePose(
                eye_blink=1.0 if phase == "close" else clamp(st.blink, 0.0, 1.0),
                eye_squint=0.35 if phase == "close" else 0.0,
                head_rot_deg=-10.0 if phase == "right" else (10.0 if phase == "left" else 0.0),
                paw_l_dy=0.044 if phase in ("up", "reach", "hold", "open") else 0.0,
                paw_r_dy=0.044 if phase in ("up", "reach", "hold", "open") else 0.0,
            )

        prog_arc = math.sin(ex_p * math.pi)
        if phase in ("up", "reach", "hold", "open"):
            lift = prog_arc * 0.72 + (0.5 + 0.5 * math.sin(t * 3.2)) * 0.28
            return BonePose(
                head_pitch_deg=-9.5 - lift * 3.5,
                head_dy=0.018 + lift * 0.012,
                head_rot_deg=math.sin(t * 2.1) * 3.0,
                ear_l_rot_deg=-10.0 - lift * 8.0,
                ear_r_rot_deg=10.0 + lift * 8.0,
                ear_l_dy=0.018 + lift * 0.010,
                ear_r_dy=0.018 + lift * 0.010,
                paw_l_dy=0.036 + lift * 0.022,
                paw_r_dy=0.036 + lift * 0.022,
                paw_l_dx=-0.022,
                paw_r_dx=0.022,
                paw_l_rot_deg=18.0 + lift * 10.0,
                paw_r_rot_deg=-18.0 - lift * 10.0,
                tail_rot_deg=math.sin(t * 5.0) * 14.0,
                chest_pant=0.35 + lift * 0.40,
                eye_squint=0.25 if phase == "hold" else 0.10,
            )

        if phase in ("left", "right"):
            side = -1.0 if phase == "left" else 1.0
            sway = 0.35 + 0.65 * prog_arc
            return BonePose(
                head_rot_deg=-side * 13.5 * sway,
                head_dx=side * 0.028 * sway,
                head_yaw_deg=side * 9.0 * sway,
                ear_l_rot_deg=-side * 18.0 * sway,
                ear_r_rot_deg=-side * 18.0 * sway,
                ear_l_dy=-side * 0.014 * sway,
                ear_r_dy=side * 0.014 * sway,
                paw_l_dx=side * 0.028 * sway,
                paw_r_dx=side * 0.028 * sway,
                paw_l_dy=0.026 * (1.0 if side < 0 else -0.35) * sway,
                paw_r_dy=0.026 * (1.0 if side > 0 else -0.35) * sway,
                paw_l_rot_deg=-side * 16.0 * sway,
                paw_r_rot_deg=-side * 16.0 * sway,
                tail_rot_deg=-side * 16.0 * sway,
                tail_sway_x=-side * 0.028 * sway,
                spine_wave_amp=0.014 * sway,
                spine_wave_freq=2.2,
                spine_wave_phase=0.0 if side > 0 else math.pi,
            )

        if phase in ("circle_cw", "circle_ccw"):
            dir_s = 1.0 if phase == "circle_cw" else -1.0
            ang = (ex_p * 2.0 * math.pi if ex_p > 0.001 else t * 2.8) * dir_s
            return BonePose(
                head_rot_deg=math.cos(ang) * 13.0,
                head_yaw_deg=math.cos(ang) * 11.0,
                head_pitch_deg=math.sin(ang) * 10.0,
                head_dx=math.cos(ang) * 0.022,
                head_dy=math.sin(ang) * 0.018,
                ear_l_rot_deg=math.cos(ang - 0.5) * 16.0,
                ear_r_rot_deg=math.cos(ang + 0.5) * 16.0,
                paw_l_rot_deg=math.sin(ang) * 16.0,
                paw_r_rot_deg=math.sin(ang + math.pi) * 16.0,
                tail_rot_deg=math.sin(ang) * 16.0,
                spine_wave_amp=0.012,
                spine_wave_freq=2.4,
                spine_wave_phase=ang,
            )

        if phase == "inhale":
            k = 0.25 + 0.75 * smoothstep(ex_p)
            return BonePose(
                head_pitch_deg=-9.5 * k,
                head_dy=0.022 * k,
                ear_l_rot_deg=-14.0 * k,
                ear_r_rot_deg=14.0 * k,
                ear_l_dy=0.018 * k,
                ear_r_dy=0.018 * k,
                muzzle_sniff_y=0.018 * k,
                muzzle_squish_x=0.08 * k,
                paw_l_dy=0.020 * k,
                paw_r_dy=0.020 * k,
                chest_pant=0.90 * k,
            )

        if phase == "exhale":
            k = 0.25 + 0.75 * smoothstep(ex_p)
            return BonePose(
                head_pitch_deg=6.0 * k,
                head_dy=-0.014 * k,
                ear_l_rot_deg=10.0 * k,
                ear_r_rot_deg=-10.0 * k,
                muzzle_chew=0.58 * k,
                muzzle_squish_y=0.14 * k,
                paw_l_dy=-0.020 * k,
                paw_r_dy=-0.020 * k,
                chest_pant=-0.70 * k,
                eye_squint=0.55,
            )

        if phase == "close":
            slow = math.sin(t * 1.45)
            return BonePose(
                eye_blink=1.0,
                eye_squint=0.38,
                head_pitch_deg=4.5 + slow * 3.0,
                ear_l_rot_deg=12.0 + slow * 3.0,
                ear_r_rot_deg=-12.0 - slow * 3.0,
                chest_pant=slow * 0.45,
                tail_rot_deg=math.sin(t * 1.3) * 6.0,
            )

        if phase == "squeeze":
            sq = 0.30 + 0.70 * prog_arc
            return BonePose(
                eye_blink=0.92 * sq,
                eye_squint=0.95 * sq,
                muzzle_squish_x=0.16 * sq,
                muzzle_squish_y=-0.12 * sq,
                ear_l_rot_deg=18.0 * sq,
                ear_r_rot_deg=-18.0 * sq,
                paw_l_dx=0.020 * sq,
                paw_r_dx=-0.020 * sq,
                chest_pant=-0.35 * sq,
            )

        if phase in ("cat_inhale", "cat_exhale"):
            is_in = phase == "cat_inhale"
            k = 0.25 + 0.75 * smoothstep(ex_p)
            return BonePose(
                head_pitch_deg=(9.5 if is_in else -9.5) * k,
                head_dy=(0.022 if is_in else -0.016) * k,
                spine_wave_amp=0.028 * k,
                spine_wave_freq=2.6,
                spine_wave_phase=0.0 if is_in else math.pi,
                tail_rot_deg=(20.0 if is_in else -16.0) * k,
                chest_pant=(0.78 if is_in else -0.58) * k,
                ear_l_rot_deg=(-12.0 if is_in else 12.0) * k,
                ear_r_rot_deg=(12.0 if is_in else -12.0) * k,
            )

        # down / relax / center
        relax_k = 0.45 + 0.55 * prog_arc
        return BonePose(
            head_rot_deg=b * 3.2 * relax_k,
            head_pitch_deg=(4.0 * relax_k) if phase == "down" else b * 2.8,
            ear_l_rot_deg=b * 5.0,
            ear_r_rot_deg=-b * 5.0,
            tail_rot_deg=math.sin(t * 2.8) * 10.0,
            chest_pant=b * 0.36,
            eye_squint=0.35 if phase == "relax" else 0.0,
        )

    def _compute_default_action_bone_pose(
        self, st: AnimalRenderState, ch: ActionChoreo
    ) -> BonePose:
        """Lively articulated fallback driven declaratively by `ActionChoreo`."""
        t = st.t
        p = clamp(st.action_progress, 0.0, 1.0)
        rig_k = 0.38 if ch.rigid_prop else 1.0
        env = smoothstep(p / max(0.06, ch.a_start)) * smoothstep(
            (1.0 - p) / max(0.06, 1.0 - ch.end_recover)
        )
        if ch.mode == "cycle":
            cyc = math.sin(t * ch.cycle_hz * math.pi)
            head_rot = cyc * 9.0 * env
            head_dy = abs(cyc) * 0.014 * env
            ear_l = -14.0 * cyc * env
            ear_r = 14.0 * cyc * env
            paw_l_dy = max(0.0, cyc) * 0.036 * env * rig_k
            paw_r_dy = max(0.0, -cyc) * 0.036 * env * rig_k
            paw_l_rot = cyc * 18.0 * env * rig_k
            paw_r_rot = -cyc * 18.0 * env * rig_k
            tail_rot = cyc * 24.0 * env * rig_k
            muzzle_chew = cyc * 0.55 * env
        else:
            climax = smoothstep((p - ch.b_start + 0.06) / 0.14) * smoothstep(
                (ch.end_recover + 0.08 - p) / 0.16
            )
            w = math.sin(t * 5.8)
            head_rot = (ch.tilt_a * (1.0 - climax) + ch.tilt_b * climax) * 1.15 * env + w * 3.0 * env
            head_dy = (0.014 * climax - 0.008 * (1.0 - climax)) * env
            ear_l = (-14.0 * climax + w * 7.0) * env
            ear_r = (14.0 * climax - w * 7.0) * env
            paw_l_dy = (0.032 * climax + max(0.0, w) * 0.014) * env * rig_k
            paw_r_dy = (0.032 * climax + max(0.0, -w) * 0.014) * env * rig_k
            paw_l_rot = (16.0 * climax + w * 10.0) * env * rig_k
            paw_r_rot = (-16.0 * climax - w * 10.0) * env * rig_k
            tail_rot = math.sin(t * 7.8) * (14.0 + 12.0 * climax) * env * rig_k
            muzzle_chew = 0.0

        return BonePose(
            head_rot_deg=head_rot,
            head_dy=head_dy,
            head_yaw_deg=clamp(st.gaze_x * 6.0, -6.0, 6.0) * (1.0 - env * 0.4),
            head_pitch_deg=clamp(st.gaze_y * 4.5, -4.5, 4.5) * (1.0 - env * 0.4),
            ear_l_rot_deg=ear_l,
            ear_r_rot_deg=ear_r,
            ear_l_dy=0.012 * env,
            ear_r_dy=0.012 * env,
            tail_rot_deg=tail_rot,
            tail_sway_x=tail_rot * 0.0018,
            paw_l_rot_deg=paw_l_rot,
            paw_r_rot_deg=paw_r_rot,
            paw_l_dy=paw_l_dy,
            paw_r_dy=paw_r_dy,
            muzzle_chew=muzzle_chew,
            eye_squint=clamp(ch.blush * 0.95 * env, 0.0, 0.85),
            chest_pant=math.sin(t * 2.4) * 0.30,
        )

    def _compute_shared_bone_pose(
        self, st: AnimalRenderState, frame_key: str, res: ResolvedAnatomy
    ) -> BonePose:
        pose = st.pose
        t = st.t
        p = clamp(st.action_progress, 0.0, 1.0)
        gx = clamp(st.gaze_x, -1.0, 1.0)
        gy = clamp(st.gaze_y, -1.0, 1.0)

        if pose == "walk":
            w = t * 9.5
            s_l = math.sin(w)
            s_r = math.sin(w + math.pi)
            c_l = math.cos(w)
            c_r = math.cos(w + math.pi)
            return BonePose(
                head_dy=-abs(s_l) * 0.016 + 0.008,
                head_rot_deg=s_l * 7.0,
                head_yaw_deg=s_l * 6.0 + gx * 5.0,
                head_pitch_deg=gy * 3.5,
                ear_l_rot_deg=-12.0 * math.sin(w - 0.55),
                ear_r_rot_deg=12.0 * math.sin(w - 0.55),
                ear_l_dy=-abs(c_l) * 0.014,
                ear_r_dy=-abs(c_r) * 0.014,
                tail_rot_deg=s_l * 22.0,
                tail_sway_x=s_l * 0.042,
                tail_sway_y=abs(c_l) * 0.014,
                paw_l_dx=c_l * 0.028,
                paw_l_dy=max(0.0, s_l) * 0.050 - max(0.0, -s_l) * 0.012,
                paw_l_rot_deg=c_l * 20.0,
                paw_r_dx=c_r * 0.028,
                paw_r_dy=max(0.0, s_r) * 0.050 - max(0.0, -s_r) * 0.012,
                paw_r_rot_deg=c_r * 20.0,
                spine_wave_amp=0.012,
                spine_wave_freq=2.6,
                spine_wave_phase=w,
                chest_pant=math.sin(w * 2.0) * 0.22,
                foot_lock_v=0.0,
            )

        if pose == "sneeze":
            if p < 0.44:
                u = _smootherstep(p / 0.44)
                trem = math.sin(t * 34.0) * u * u
                return BonePose(
                    head_pitch_deg=-13.5 * u,
                    head_dy=0.024 * u,
                    head_rot_deg=trem * 3.8,
                    muzzle_sniff_y=0.026 * u + trem * 0.006,
                    muzzle_squish_x=0.17 * u,
                    muzzle_squish_y=-0.14 * u,
                    ear_l_rot_deg=-19.0 * u,
                    ear_r_rot_deg=19.0 * u,
                    ear_l_dy=0.015 * u,
                    ear_r_dy=0.015 * u,
                    eye_blink=0.82 * u,
                    eye_squint=0.92 * u,
                    paw_l_dy=0.022 * u,
                    paw_r_dy=0.022 * u,
                    paw_l_rot_deg=-14.0 * u,
                    paw_r_rot_deg=14.0 * u,
                    tail_rot_deg=-10.0 * u,
                    chest_pant=0.88 * u,
                )
            if p < 0.68:
                u = (p - 0.44) / 0.24
                snap = math.sin(min(1.0, u * 2.1) * math.pi * 0.5) * math.exp(
                    -max(0.0, u - 0.28) * 3.2
                )
                return BonePose(
                    head_pitch_deg=15.0 * snap,
                    head_dy=-0.044 * snap,
                    head_rot_deg=-11.5 * snap,
                    ear_l_rot_deg=30.0 * snap,
                    ear_r_rot_deg=-30.0 * snap,
                    ear_l_dy=-0.032 * snap,
                    ear_r_dy=-0.032 * snap,
                    muzzle_chew=0.95 * snap,
                    muzzle_squish_y=0.25 * snap,
                    muzzle_sniff_y=-0.022 * snap,
                    eye_blink=0.98,
                    eye_squint=0.96,
                    tail_rot_deg=30.0 * snap,
                    tail_sway_y=0.032 * snap,
                    paw_l_dx=-0.040 * snap,
                    paw_r_dx=0.040 * snap,
                    paw_l_dy=0.028 * snap,
                    paw_r_dy=0.028 * snap,
                    paw_l_rot_deg=26.0 * snap,
                    paw_r_rot_deg=-26.0 * snap,
                    chest_pant=-0.82 * snap,
                    spine_wave_amp=0.030 * snap,
                    spine_wave_freq=3.0,
                    spine_wave_phase=u * 6.28318,
                )
            u = (p - 0.68) / 0.32
            decay = (1.0 - u) * (1.0 - u)
            sh = math.sin(u * 4.5 * 2.0 * math.pi) * decay
            return BonePose(
                head_rot_deg=sh * 15.0,
                head_yaw_deg=sh * 10.0,
                ear_l_rot_deg=sh * 26.0,
                ear_r_rot_deg=sh * 26.0,
                tail_rot_deg=sh * 20.0,
                muzzle_sniff_y=abs(sh) * 0.012,
                eye_blink=max(0.0, 0.72 * (1.0 - u * 2.4)),
                eye_squint=0.45 * decay,
                paw_l_rot_deg=sh * 12.0,
                paw_r_rot_deg=-sh * 12.0,
            )

        if pose == "sing_hum":
            b = t * 5.6
            sb = math.sin(b)
            return BonePose(
                head_rot_deg=sb * 12.0,
                head_dx=sb * 0.022,
                head_dy=abs(sb) * 0.016,
                ear_l_rot_deg=-15.0 * sb - 4.0,
                ear_r_rot_deg=15.0 * sb + 4.0,
                ear_l_dy=max(0.0, sb) * 0.024,
                ear_r_dy=max(0.0, -sb) * 0.024,
                paw_l_dy=max(0.0, math.sin(b + 0.4)) * 0.044,
                paw_r_dy=max(0.0, math.sin(b + math.pi + 0.4)) * 0.044,
                paw_l_rot_deg=sb * 22.0,
                paw_r_rot_deg=-sb * 22.0,
                muzzle_chew=math.sin(b * 2.0) * 0.68,
                muzzle_squish_y=(0.5 + 0.5 * math.sin(b * 2.0)) * 0.15,
                eye_squint=0.72 + 0.18 * math.sin(b * 2.0),
                tail_rot_deg=sb * 22.0,
                tail_sway_x=sb * 0.040,
                spine_wave_amp=0.012,
                spine_wave_freq=2.4,
                spine_wave_phase=b,
                chest_pant=math.sin(b * 2.0) * 0.28,
            )

        if pose == "yawn_stretch":
            env = smoothstep(p / 0.22) * smoothstep((1.0 - p) / 0.24)
            exhale = smoothstep((p - 0.66) / 0.26)
            return BonePose(
                head_pitch_deg=-13.0 * env + 4.5 * exhale * env,
                head_dy=0.024 * env - 0.010 * exhale * env,
                head_rot_deg=math.sin(t * 2.5) * 4.0 * env,
                muzzle_squish_y=0.27 * env,
                muzzle_squish_x=-0.06 * env,
                muzzle_chew=0.92 * env,
                eye_blink=0.96 * env,
                eye_squint=0.88 * env,
                ear_l_rot_deg=-18.0 * env,
                ear_r_rot_deg=18.0 * env,
                paw_l_dy=0.054 * env,
                paw_r_dy=0.054 * env,
                paw_l_dx=-0.032 * env,
                paw_r_dx=0.032 * env,
                paw_l_rot_deg=26.0 * env,
                paw_r_rot_deg=-26.0 * env,
                tail_rot_deg=-20.0 * env,
                tail_sway_x=0.036 * env,
                chest_pant=(0.86 - 1.05 * exhale) * env,
                spine_wave_amp=0.014 * env,
                spine_wave_freq=2.0,
                spine_wave_phase=p * 3.14159,
            )

        if pose == "joy_hop":
            if p < 0.85:
                # Two crisp energetic hops synced to `_resolve_frame_spec` (0.0..0.44, 0.44..0.85)
                if p < 0.44:
                    hp = p / 0.44
                else:
                    hp = (p - 0.44) / 0.41
                if hp < 0.25:
                    u = _smootherstep(hp / 0.25)
                    return BonePose(
                        head_dy=-0.024 * u,
                        head_pitch_deg=8.0 * u,
                        ear_l_rot_deg=20.0 * u,
                        ear_r_rot_deg=-20.0 * u,
                        paw_l_dy=-0.018 * u,
                        paw_r_dy=-0.018 * u,
                        tail_rot_deg=-14.0 * u,
                        chest_pant=-0.52 * u,
                        eye_squint=0.45 * u,
                    )
                if hp < 0.77:
                    u = (hp - 0.25) / 0.52
                    arc = math.sin(u * math.pi)
                    kick = math.sin(u * 3.0 * math.pi)
                    return BonePose(
                        head_dy=0.022 * arc,
                        head_pitch_deg=-9.0 * arc,
                        head_rot_deg=kick * 5.5 * arc,
                        ear_l_rot_deg=-26.0 * arc,
                        ear_r_rot_deg=26.0 * arc,
                        ear_l_dy=0.032 * arc,
                        ear_r_dy=0.032 * arc,
                        paw_l_dx=-0.044 * arc,
                        paw_r_dx=0.044 * arc,
                        paw_l_dy=-0.028 * arc + kick * 0.020 * arc,
                        paw_r_dy=-0.028 * arc - kick * 0.020 * arc,
                        paw_l_rot_deg=28.0 * arc,
                        paw_r_rot_deg=-28.0 * arc,
                        tail_rot_deg=math.sin(u * 3.0 * math.pi) * 32.0,
                        tail_sway_x=math.sin(u * 3.0 * math.pi) * 0.055,
                        eye_squint=0.88 * arc,
                        chest_pant=0.40 * arc,
                        foot_lock_v=0.0,
                    )
                u = (hp - 0.77) / 0.23
                dmp = math.sin(u * math.pi)
                return BonePose(
                    head_dy=-0.016 * dmp,
                    head_pitch_deg=6.0 * dmp,
                    ear_l_rot_deg=20.0 * dmp,
                    ear_r_rot_deg=-20.0 * dmp,
                    tail_rot_deg=18.0 * dmp,
                    eye_squint=0.40 * (1.0 - u),
                )
            u = (p - 0.85) / 0.15
            dmp = math.sin(u * 2.0 * math.pi) * (1.0 - u)
            return BonePose(
                head_dy=-0.012 * dmp,
                head_pitch_deg=4.5 * dmp,
                ear_l_rot_deg=18.0 * dmp,
                ear_r_rot_deg=-18.0 * dmp,
                ear_l_dy=-0.012 * abs(dmp),
                ear_r_dy=-0.012 * abs(dmp),
                tail_rot_deg=18.0 * dmp,
                paw_l_dy=-0.008 * max(0.0, dmp),
                paw_r_dy=-0.008 * max(0.0, dmp),
                eye_squint=0.42 * (1.0 - u),
            )

        if pose == "roll_tumble":
            if p < 0.14:
                u = _smootherstep(p / 0.14)
                return BonePose(
                    head_dy=-0.028 * u,
                    head_pitch_deg=11.0 * u,
                    ear_l_rot_deg=24.0 * u,
                    ear_r_rot_deg=-24.0 * u,
                    paw_l_dx=0.022 * u,
                    paw_r_dx=-0.022 * u,
                    paw_l_dy=0.026 * u,
                    paw_r_dy=0.026 * u,
                    tail_rot_deg=-22.0 * u,
                    chest_pant=-0.50 * u,
                    eye_squint=0.65 * u,
                    foot_lock_v=0.0,
                )
            if p <= 0.84:
                u = (p - 0.14) / 0.70
                return BonePose(
                    head_dy=-0.020,
                    head_pitch_deg=10.0,
                    ear_l_rot_deg=24.0,
                    ear_r_rot_deg=-24.0,
                    paw_l_dx=0.024,
                    paw_r_dx=-0.024,
                    paw_l_dy=0.028,
                    paw_r_dy=0.028,
                    tail_rot_deg=-20.0,
                    spine_wave_amp=0.028 * math.sin(u * math.pi),
                    spine_wave_freq=3.2,
                    spine_wave_phase=u * 4.0 * math.pi,
                    eye_squint=0.80,
                    foot_lock_v=0.0,
                )
            u = (p - 0.84) / 0.16
            sh = math.sin(u * 4.0 * math.pi) * (1.0 - u)
            return BonePose(
                head_rot_deg=sh * 15.0,
                ear_l_rot_deg=sh * 28.0,
                ear_r_rot_deg=sh * 28.0,
                tail_rot_deg=sh * 22.0,
                paw_l_dy=-0.012 * (1.0 - u),
                paw_r_dy=-0.012 * (1.0 - u),
                eye_squint=0.35 * (1.0 - u),
            )

        if pose == "cry_pout":
            vib = math.sin(t * 26.0)
            return BonePose(
                head_pitch_deg=10.5,
                head_dy=-0.024,
                head_rot_deg=vib * 4.0,
                ear_l_rot_deg=24.0 + vib * 6.5,
                ear_r_rot_deg=-24.0 - vib * 6.5,
                ear_l_dy=-0.024,
                ear_r_dy=-0.024,
                muzzle_squish_x=vib * 0.08,
                muzzle_sniff_y=math.sin(t * 14.0) * 0.012 - 0.008,
                muzzle_chew=abs(math.sin(t * 8.0)) * 0.35,
                paw_l_dx=0.030,
                paw_r_dx=-0.030,
                paw_l_dy=0.034 + vib * 0.006,
                paw_r_dy=0.034 - vib * 0.006,
                paw_l_rot_deg=-22.0,
                paw_r_rot_deg=22.0,
                eye_squint=0.82,
                eye_blink=0.28 + 0.16 * math.sin(t * 7.0),
                tail_rot_deg=-18.0 + vib * 4.5,
            )

        if pose == "dizzy_spin":
            sw = t * 10.5
            return BonePose(
                head_rot_deg=math.sin(sw) * 14.0,
                head_dx=math.cos(sw) * 0.022,
                head_dy=math.sin(sw * 0.7) * 0.014,
                ear_l_rot_deg=math.sin(sw + 0.6) * 26.0,
                ear_r_rot_deg=math.sin(sw - 0.6) * 26.0,
                tail_rot_deg=math.sin(sw * 1.1) * 24.0,
                paw_l_rot_deg=math.cos(sw) * 18.0,
                paw_r_rot_deg=-math.cos(sw) * 18.0,
                eye_squint=0.65,
                spine_wave_amp=0.020,
                spine_wave_freq=2.8,
                spine_wave_phase=sw,
            )

        if pose == "grabbed":
            k = t * 14.5
            return BonePose(
                head_rot_deg=math.sin(t * 5.8) * 10.0,
                head_yaw_deg=math.sin(t * 4.2) * 12.0,
                ear_l_rot_deg=-22.0 + math.sin(t * 7.0) * 11.0,
                ear_r_rot_deg=22.0 - math.sin(t * 7.0) * 11.0,
                ear_l_dy=0.024,
                ear_r_dy=0.024,
                paw_l_dy=-0.026 + math.sin(k) * 0.042,
                paw_r_dy=-0.026 + math.sin(k + math.pi) * 0.042,
                paw_l_dx=-0.018 + math.cos(k) * 0.022,
                paw_r_dx=0.018 + math.cos(k + math.pi) * 0.022,
                paw_l_rot_deg=math.sin(k) * 30.0,
                paw_r_rot_deg=math.sin(k + math.pi) * 30.0,
                tail_rot_deg=math.sin(t * 8.2) * 32.0,
                tail_sway_x=math.sin(t * 8.2) * 0.056,
                tail_sway_y=-0.016,
                muzzle_squish_y=0.10,
                eye_blink=0.0,
                eye_squint=0.0,
                spine_wave_amp=0.012,
                spine_wave_freq=2.2,
                spine_wave_phase=t * 8.2,
                foot_lock_v=0.0,
            )

        if pose in ("sleepy", "break_relax"):
            b = math.sin(t * 1.45)
            # Periodic cute dream twitch every 5.6s
            dream_c = t % 5.6
            dream_tw = (
                math.sin((dream_c - 4.9) / 0.45 * 3.0 * math.pi)
                * math.sin(clamp((dream_c - 4.9) / 0.45, 0.0, 1.0) * math.pi)
                if 4.9 <= dream_c <= 5.35
                else 0.0
            )
            return BonePose(
                head_pitch_deg=6.5 + b * 4.0,
                head_dy=-0.010 + b * 0.008,
                head_rot_deg=4.0 + math.sin(t * 0.7) * 2.5,
                ear_l_rot_deg=15.0 + b * 3.5 + dream_tw * 16.0,
                ear_r_rot_deg=-15.0 - b * 3.5,
                ear_l_dy=-0.012,
                ear_r_dy=-0.012,
                paw_r_dy=dream_tw * 0.022,
                paw_r_rot_deg=dream_tw * 14.0,
                tail_rot_deg=math.sin(t * 1.2) * 6.0,
                muzzle_sniff_y=b * 0.006,
                eye_blink=1.0,
                eye_squint=0.45,
                chest_pant=b * 0.68,
            )

        if pose in ("remind_stand", "memo_alert"):
            w = t * 11.0
            return BonePose(
                head_pitch_deg=math.sin(t * 7.5) * 10.5,
                head_dy=math.sin(t * 7.5) * 0.016,
                head_rot_deg=math.sin(t * 3.8) * 6.5,
                ear_l_rot_deg=-13.0 + math.sin(w) * 9.0,
                ear_r_rot_deg=13.0 - math.sin(w) * 9.0,
                ear_l_dy=0.026,
                ear_r_dy=0.026,
                paw_l_dy=0.044 + math.sin(w) * 0.024,
                paw_r_dy=0.044 + math.sin(w + math.pi) * 0.024,
                paw_l_rot_deg=math.sin(w) * 28.0,
                paw_r_rot_deg=math.sin(w + math.pi) * 28.0,
                tail_rot_deg=math.sin(t * 11.5) * 28.0,
                tail_sway_x=math.sin(t * 11.5) * 0.050,
                chest_pant=0.25 + math.sin(t * 5.0) * 0.20,
            )

        if pose == "petting_bliss":
            nuz = math.sin(t * 4.4)
            return BonePose(
                head_rot_deg=nuz * 9.0,
                head_dy=math.sin(t * 8.8) * 0.010 + 0.008,
                head_yaw_deg=gx * 8.0,
                head_pitch_deg=-4.5 + math.sin(t * 4.4) * 3.5,
                ear_l_rot_deg=13.0 + math.sin(t * 7.6) * 7.0,
                ear_r_rot_deg=-13.0 - math.sin(t * 7.6) * 7.0,
                ear_l_dy=-0.010,
                ear_r_dy=-0.010,
                tail_rot_deg=math.sin(t * 9.5) * 24.0,
                tail_sway_x=math.sin(t * 9.5) * 0.044,
                paw_l_dy=max(0.0, math.sin(t * 6.2)) * 0.022,
                paw_r_dy=max(0.0, -math.sin(t * 6.2)) * 0.022,
                muzzle_squish_x=0.07 + 0.04 * math.sin(t * 5.2),
                eye_squint=0.86,
                chest_pant=math.sin(t * 3.0) * 0.34,
            )

        if pose == "happy":
            w = math.sin(t * 5.2)
            return BonePose(
                head_rot_deg=w * 7.5,
                head_dy=abs(w) * 0.012,
                head_yaw_deg=gx * 8.0,
                head_pitch_deg=gy * 5.0,
                ear_l_rot_deg=-9.0 + w * 8.0,
                ear_r_rot_deg=9.0 + w * 8.0,
                ear_l_dy=abs(w) * 0.014,
                ear_r_dy=abs(w) * 0.014,
                tail_rot_deg=math.sin(t * 7.4) * 20.0,
                tail_sway_x=math.sin(t * 7.4) * 0.036,
                paw_l_dy=max(0.0, math.sin(t * 5.8)) * 0.020,
                paw_r_dy=max(0.0, -math.sin(t * 5.8)) * 0.020,
                eye_squint=0.40,
                chest_pant=math.sin(t * 2.5) * 0.30,
            )

        # Default: living `idle` with autonomous blink, gaze head-turn, periodic ear twitch & tail wag
        tw_c = t % 4.4
        ear_tw = (
            math.sin((tw_c - 3.7) / 0.36 * 2.0 * math.pi)
            * math.sin(clamp((tw_c - 3.7) / 0.36, 0.0, 1.0) * math.pi)
            if 3.7 <= tw_c <= 4.06
            else 0.0
        )
        tw_side = 1.0 if int(t // 4.4) % 2 == 0 else -1.0
        b = math.sin(t * 2.05)
        return BonePose(
            head_yaw_deg=gx * 9.5,
            head_pitch_deg=gy * 6.5 + b * 2.0,
            head_rot_deg=-gx * 4.5 + math.sin(t * 1.15) * 2.4,
            head_dy=b * 0.008,
            ear_l_rot_deg=b * 3.2 + (ear_tw * 19.0 if tw_side < 0 else 0.0),
            ear_r_rot_deg=-b * 3.2 + (ear_tw * -19.0 if tw_side > 0 else 0.0),
            ear_l_dy=(abs(ear_tw) * 0.012 if tw_side < 0 else 0.0),
            ear_r_dy=(abs(ear_tw) * 0.012 if tw_side > 0 else 0.0),
            tail_rot_deg=math.sin(t * 2.7) * 11.0,
            tail_sway_x=math.sin(t * 2.7) * 0.022,
            paw_l_dy=max(0.0, b) * 0.005,
            paw_r_dy=max(0.0, -b) * 0.005,
            chest_pant=b * 0.28,
            eye_blink=clamp(st.blink, 0.0, 1.0),
        )

    @staticmethod
    def _apply_poke_bones(
        bone: BonePose,
        st: AnimalRenderState,
        res: ResolvedAnatomy,
        render_curr_flip: bool,
    ) -> None:
        """Layer hit-location anatomical reactions onto `bone` from `(poke_u, poke_v, poke_amp)`."""
        amp_raw = abs(st.poke_amp)
        if amp_raw <= 0.012:
            return
        k = clamp(amp_raw / 0.22, 0.0, 1.25)
        osc = math.cos(st.poke_phase)
        wob = math.sin(st.poke_phase * 1.4)
        # Convert screen-space poke_u into unflipped sprite space to match anatomy landmarks
        flip_s = -1.0 if render_curr_flip else 1.0
        pu = 0.5 + (st.poke_u - 0.5) * flip_s
        pv = clamp(st.poke_v, 0.0, 1.0)

        def _dist(pt: tuple[float, float]) -> float:
            return math.hypot(pu - pt[0], pv - pt[1])

        d_ear_l = _dist(res.ear_l_uv)
        d_ear_r = _dist(res.ear_r_uv)
        d_tail = _dist(res.tail_uv)
        d_muzzle = _dist(res.muzzle_uv)
        d_paw_l = _dist(res.paw_l_uv)
        d_paw_r = _dist(res.paw_r_uv)

        if d_ear_l < res.ear_radius_uv * 1.35 and d_ear_l <= d_ear_r:
            bone.ear_l_rot_deg += (24.0 * wob + 10.0 * osc) * k
            bone.ear_l_dy += 0.022 * abs(osc) * k
            bone.head_rot_deg += 5.5 * wob * k
            bone.eye_squint = max(bone.eye_squint, 0.55 * k)
        elif d_ear_r < res.ear_radius_uv * 1.35:
            bone.ear_r_rot_deg -= (24.0 * wob + 10.0 * osc) * k
            bone.ear_r_dy += 0.022 * abs(osc) * k
            bone.head_rot_deg -= 5.5 * wob * k
            bone.eye_squint = max(bone.eye_squint, 0.55 * k)
        elif d_tail < res.tail_radius_uv * 1.35:
            bone.tail_rot_deg += (30.0 * math.sin(st.poke_phase * 1.9)) * k
            bone.tail_sway_x += 0.048 * math.sin(st.poke_phase * 1.9) * k
            bone.head_pitch_deg -= 5.0 * osc * k
            bone.ear_l_rot_deg -= 8.0 * osc * k
            bone.ear_r_rot_deg += 8.0 * osc * k
        elif d_muzzle < res.muzzle_radius_uv * 1.45:
            bone.muzzle_squish_x += 0.18 * osc * k
            bone.muzzle_squish_y -= 0.11 * osc * k
            bone.muzzle_sniff_y += 0.018 * abs(wob) * k
            bone.eye_squint = max(bone.eye_squint, 0.72 * k)
            bone.head_pitch_deg -= 4.5 * wob * k
        elif d_paw_l < res.paw_radius_uv * 1.35 and d_paw_l <= d_paw_r:
            bone.paw_l_dy += 0.040 * max(0.0, osc + 0.35) * k
            bone.paw_l_rot_deg += 24.0 * wob * k
            bone.head_yaw_deg -= 6.0 * k
        elif d_paw_r < res.paw_radius_uv * 1.35:
            bone.paw_r_dy += 0.040 * max(0.0, osc + 0.35) * k
            bone.paw_r_rot_deg -= 24.0 * wob * k
            bone.head_yaw_deg += 6.0 * k
        elif pv >= res.head_pivot_uv[1]:
            # Head pat: blissful nod + gentle ear fold + happy squint
            bone.head_pitch_deg += 9.5 * abs(osc) * k
            bone.head_dy -= 0.020 * abs(osc) * k
            bone.head_rot_deg += 6.0 * wob * k
            bone.ear_l_rot_deg += 14.0 * abs(osc) * k
            bone.ear_r_rot_deg -= 14.0 * abs(osc) * k
            bone.eye_squint = max(bone.eye_squint, 0.78 * k)
            bone.tail_rot_deg += 18.0 * wob * k
        else:
            # Belly / body pat: soft giggle & tail wag
            bone.chest_pant += 0.55 * osc * k
            bone.tail_rot_deg += 16.0 * wob * k
            bone.eye_squint = max(bone.eye_squint, 0.45 * k)

    def _compute_effective_bone_pose(
        self,
        st: AnimalRenderState,
        frame_key: str,
        res: ResolvedAnatomy,
        render_curr_flip: bool,
        is_rigid: bool,
        dt_step: float,
        reset_snap: bool,
    ) -> BonePose:
        custom = self.compute_bone_motion(st, frame_key)
        raw = custom.copy() if custom is not None else self.default_bone_pose(st, frame_key)

        # Preserve autonomous blinks when a pose didn't already close eyes (skip startled grabbed)
        if st.pose != "grabbed" and raw.eye_blink < st.blink:
            raw.eye_blink = clamp(st.blink, 0.0, 1.0)

        # Layer hit-location petting response
        self._apply_poke_bones(raw, st, res, render_curr_flip)

        # Apply per-frame anatomy motion_scale (softens props like tangerine stack / sleepy rest)
        if res.motion_scale != 1.0:
            raw = raw.scaled(res.motion_scale)

        # Apply rigid prop anchoring & keep lower torso/paws/spine still inside rigid props
        if raw.prop_lock_rect is None and res.prop_lock_rect is not None:
            raw.prop_lock_rect = res.prop_lock_rect
        if raw.foot_lock_v is None:
            raw.foot_lock_v = res.foot_lock_v
        if is_rigid and raw.prop_lock_rect is not None:
            raw.paw_strength *= 0.20
            raw.spine_wave_amp *= 0.15

        clamped = raw.clamp_safe()

        if st.snap_immediate or reset_snap or not self._bone_initialized:
            if not st.snap_immediate:
                self._s_bone = clamped
                self._bone_initialized = True
            return clamped

        a_body = _exp_alpha(dt_step, 0.055)
        a_eye = _exp_alpha(dt_step, 0.025)
        self._s_bone = self._s_bone.lerp_to(clamped, a_body, eye_w=a_eye).clamp_safe()
        return self._s_bone

    # ------------------------------------------------------------------
    # Live 2.5D GPU Soft-Body Dual-Texture Rendering (+ CPU Parity Fallback)
    # ------------------------------------------------------------------
    def _transition_duration(
        self,
        prev_key: str,
        curr_key: str,
        prev_flip: bool,
        curr_flip: bool,
    ) -> float:
        """Crisp flipbook frame swap — zero slow double-exposure crossfades."""
        return 0.0

    def _compose_cpu_blend(
        self,
        prev_key: str,
        prev_pix: QPixmap,
        curr_key: str,
        curr_pix: QPixmap,
        blend_w: float,
        flip_mismatch: bool,
        prev_uv_shift: tuple[float, float],
        curr_uv_shift: tuple[float, float],
        target_px: int,
    ) -> QImage:
        """Compose premultiplied RGBA dual-texture crossfade on CPU with zero alpha dip."""
        crisp_prev = self._get_crisp(prev_key, prev_pix, target_px)
        crisp_curr = self._get_crisp(curr_key, curr_pix, target_px)
        cw = max(crisp_prev.width(), crisp_curr.width(), 1)
        ch = max(crisp_prev.height(), crisp_curr.height(), 1)

        comp = QImage(cw, ch, QImage.Format.Format_ARGB32_Premultiplied)
        comp.fill(Qt.GlobalColor.transparent)

        # Layer A: prev * (1 - blend_w) in premultiplied RGBA
        cp = QPainter(comp)
        cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        cp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        cp.setOpacity(clamp(1.0 - blend_w, 0.0, 1.0))
        if flip_mismatch:
            cp.translate(cw * 0.5, 0.0)
            cp.scale(-1.0, 1.0)
            cp.translate(-cw * 0.5, 0.0)
        p_dx = -prev_uv_shift[0] * cw
        p_dy = -prev_uv_shift[1] * ch
        cp.drawPixmap(QRectF(p_dx, p_dy, cw, ch), crisp_prev, QRectF(crisp_prev.rect()))
        cp.end()

        # Layer B: curr * blend_w in premultiplied RGBA
        layer_b = QImage(cw, ch, QImage.Format.Format_ARGB32_Premultiplied)
        layer_b.fill(Qt.GlobalColor.transparent)
        bp = QPainter(layer_b)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        bp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        bp.setOpacity(clamp(blend_w, 0.0, 1.0))
        c_dx = -curr_uv_shift[0] * cw
        c_dy = -curr_uv_shift[1] * ch
        bp.drawPixmap(QRectF(c_dx, c_dy, cw, ch), crisp_curr, QRectF(crisp_curr.rect()))
        bp.end()

        # Additive premultiplied sum at opacity=1.0 -> exact mix(prev, curr, blend_w), zero alpha dip!
        ap = QPainter(comp)
        ap.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        ap.setOpacity(1.0)
        ap.drawImage(0, 0, layer_b)
        ap.end()
        return comp

    def draw_character(self, painter: QPainter, st: AnimalRenderState) -> None:
        target_key, auto_flip_extra, smooth_pair = self._resolve_frame_spec(st)
        eff_flip = bool(st.facing_right) ^ bool(auto_flip_extra)
        ch = self.actions.get(st.pose)
        ex_frozen_now = bool(st.is_exercise and (st.exercise_paused or st.exercise_frozen))

        # Target classification & mood/lighting values (computed from logical frame, never __snap_*)
        is_rigid_target = (
            (target_key in self._RIGID_PROP_FRAMES)
            or (ch is not None and ch.rigid_prop)
            or (self.anatomy.resolve(target_key).prop_lock_rect is not None)
        )
        is_air_target = (target_key in self._AIRBORNE_FRAMES) and not is_rigid_target
        target_box_h = 1.46 if st.is_exercise else 1.54
        target_cry_a = 1.0 if st.pose == "cry_pout" else 0.0
        target_grabbed_w = 1.0 if st.pose == "grabbed" else 0.0
        target_ex_w = 1.0 if st.is_exercise else 0.0
        target_rest_bob_w = 1.0 if st.pose == "break_relax" else 0.0

        if ex_frozen_now:
            target_breath_amp = 0.0
        elif is_rigid_target:
            target_breath_amp = 0.07
        elif st.pose in ("sleepy", "break_relax"):
            target_breath_amp = 0.22
        elif is_air_target:
            target_breath_amp = 0.11
        else:
            target_breath_amp = 0.15

        target_blush = clamp(st.blush, 0.0, 1.0) * 0.65
        if st.pose == "petting_bliss":
            target_blush = max(target_blush, 0.78)
        elif st.pose in ("happy", "joy_hop", "sing_hum"):
            target_blush = max(target_blush, 0.30)
        if ch is not None and ch.blush > 0.0:
            target_blush = max(target_blush, ch.blush)

        target_dim = 0.0
        if st.pose == "sleepy":
            target_dim = 0.48
        elif st.pose == "break_relax":
            target_dim = 0.30 * clamp(st.rest_nest_depth, 0.2, 1.0)

        spec = get_pet_spec(self.style_key)
        aura_c = spec.aura_rgb[0]
        target_rim_rgb: tuple[float, float, float] = (
            aura_c[0] / 255.0,
            aura_c[1] / 255.0,
            aura_c[2] / 255.0,
        )
        target_rim_glow = 0.0
        if ch is not None and ch.rim_rgb is not None:
            target_rim_rgb = ch.rim_rgb
            target_rim_glow = 0.42
        elif st.pose == "remind_stand":
            target_rim_rgb = (1.0, 0.86, 0.32)
            target_rim_glow = 0.62 * (0.65 + 0.35 * math.sin(st.t * 6.0))
        elif st.pose == "memo_alert":
            target_rim_rgb = (0.35, 0.82, 1.0)
            target_rim_glow = 0.62 * (0.65 + 0.35 * math.sin(st.t * 6.0))
        elif st.is_exercise:
            target_rim_glow = 0.32
        elif st.pose in ("happy", "joy_hop", "petting_bliss"):
            target_rim_glow = 0.26

        body_sign = -1.0 if st.facing_right else 1.0
        use_blend = False
        blend_w = 1.0
        render_prev_key = ""
        render_prev_flip = eff_flip
        render_curr_key = target_key
        render_curr_flip = eff_flip
        active_flow_key: str | None = None
        active_flow_map: np.ndarray | None = None

        if st.snap_immediate:
            dt_step = 0.0
            reset_snap = True
            rig_w = 1.0 if is_rigid_target else 0.0
            air_w = 1.0 if is_air_target else 0.0
            blush_val = target_blush
            dim_val = target_dim
            rim_rgb = target_rim_rgb
            rim_glow = target_rim_glow
            box_height_ndc = target_box_h
            swap_pulse = 0.0
            breath_omega = 1.45 * rig_w + 2.20 * air_w + 2.00 * max(0.0, 1.0 - rig_w - air_w)
            breath_val = math.sin(st.t * breath_omega) * target_breath_amp
            if smooth_pair is not None:
                (k0, fl0), (k1, fl1), w_pair = smooth_pair
                w_pair = clamp(w_pair, 0.0, 1.0)
                ef0 = bool(st.facing_right) ^ bool(fl0)
                ef1 = bool(st.facing_right) ^ bool(fl1)
                pix0 = self._load_frame(k0)
                pix1 = self._load_frame(k1)
                if pix0 is not None and pix1 is not None and (k0 != k1 or ef0 != ef1):
                    fi = FlowMorphCache.get(
                        self.style_key,
                        k0,
                        self._get_tex_version(k0),
                        pix0,
                        k1,
                        self._get_tex_version(k1),
                        pix1,
                        ef0 != ef1,
                    )
                    if fi.flow_safe and fi.flow_map is not None:
                        render_prev_key, render_prev_flip = k0, ef0
                        render_curr_key, render_curr_flip = k1, ef1
                        blend_w = w_pair
                        use_blend = True
                        active_flow_key = FlowMorphCache.make_flow_key(
                            self.style_key,
                            k0,
                            self._get_tex_version(k0),
                            k1,
                            self._get_tex_version(k1),
                            ef0 != ef1,
                        )
                        active_flow_map = fi.flow_map
                    else:
                        render_curr_key, render_curr_flip = (k0, ef0) if w_pair < 0.5 else (k1, ef1)
        else:
            raw_dt = (
                st.dt
                if st.dt > 0.0
                else (
                    max(0.0, st.t - self._last_render_t)
                    if self._last_render_t >= 0.0
                    else 0.0
                )
            )
            dt_step = clamp(raw_dt, 0.0, 0.05)
            reset_snap = (
                (self._last_render_t < 0.0)
                or (st.t < self._last_render_t)
                or ((st.t - self._last_render_t) > 1.5)
                or (not self._curr_key)
            )
            self._last_render_t = st.t

            if reset_snap:
                self._swap_pulse = 0.0
                self._last_smooth_pick = ""
                self._prev_key = ""
                self._s_dim = target_dim
                self._s_blush = target_blush
                self._s_rim_glow = target_rim_glow
                self._s_rim_rgb = target_rim_rgb
                self._s_box_h = target_box_h
                self._s_cry_alpha = target_cry_a
                self._s_rigid_w = 1.0 if is_rigid_target else 0.0
                self._s_air_w = 1.0 if is_air_target else 0.0
                self._s_breath_amp = target_breath_amp
                self._s_grabbed_w = target_grabbed_w
                self._s_exercise_w = target_ex_w
                self._s_rest_bob_w = target_rest_bob_w
                self._s_flip_sign = body_sign
                self._flip_start_sign = body_sign
                self._flip_target_sign = body_sign
                self._flip_elapsed = self._flip_dur
                self._roll_active = abs(st.roll_deg) > 0.5
                self._roll_sign_latch = body_sign
                rig_w = self._s_rigid_w
                air_w = self._s_air_w
                ground_w = max(0.0, 1.0 - rig_w - air_w)
                self._breath_phase = (
                    st.t * (1.45 * rig_w + 2.20 * air_w + 2.00 * ground_w)
                ) % (2.0 * math.pi)
            else:
                self._swap_pulse *= math.exp(-dt_step / 0.085)
                if self._swap_pulse < 0.005:
                    self._swap_pulse = 0.0
                a_mood = _exp_alpha(dt_step, 0.28)
                a_blush = _exp_alpha(dt_step, 0.26)
                a_cry = _exp_alpha(dt_step, 0.20)
                a_rig = _exp_alpha(dt_step, 0.26)
                a_air = _exp_alpha(dt_step, 0.24)
                a_mode = _exp_alpha(dt_step, 0.22)
                self._s_dim = _lerp(self._s_dim, target_dim, a_mood)
                self._s_blush = _lerp(self._s_blush, target_blush, a_blush)
                self._s_rim_glow = _lerp(self._s_rim_glow, target_rim_glow, a_mood)
                self._s_rim_rgb = (
                    _lerp(self._s_rim_rgb[0], target_rim_rgb[0], a_mood),
                    _lerp(self._s_rim_rgb[1], target_rim_rgb[1], a_mood),
                    _lerp(self._s_rim_rgb[2], target_rim_rgb[2], a_mood),
                )
                self._s_box_h = _lerp(self._s_box_h, target_box_h, a_rig)
                self._s_cry_alpha = _lerp(self._s_cry_alpha, target_cry_a, a_cry)
                self._s_rigid_w = _lerp(
                    self._s_rigid_w, 1.0 if is_rigid_target else 0.0, a_rig
                )
                self._s_air_w = _lerp(
                    self._s_air_w, 1.0 if is_air_target else 0.0, a_air
                )
                self._s_breath_amp = _lerp(
                    self._s_breath_amp, target_breath_amp, _exp_alpha(dt_step, 0.18)
                )
                self._s_grabbed_w = _lerp(self._s_grabbed_w, target_grabbed_w, a_mode)
                self._s_exercise_w = _lerp(self._s_exercise_w, target_ex_w, a_mode)
                self._s_rest_bob_w = _lerp(self._s_rest_bob_w, target_rest_bob_w, a_mode)

                if body_sign != self._flip_target_sign:
                    self._flip_start_sign = self._s_flip_sign
                    self._flip_target_sign = body_sign
                    self._flip_elapsed = 0.0
                    self._flip_dur = 0.22
                if self._flip_elapsed < self._flip_dur:
                    self._flip_elapsed += dt_step
                    fu = _smootherstep(self._flip_elapsed / max(0.05, self._flip_dur))
                    self._s_flip_sign = _lerp(
                        self._flip_start_sign, self._flip_target_sign, fu
                    )
                else:
                    self._s_flip_sign = self._flip_target_sign

                if abs(st.roll_deg) > 0.5:
                    if not self._roll_active:
                        self._roll_active = True
                        self._roll_sign_latch = body_sign
                else:
                    self._roll_active = False
                    self._roll_sign_latch = self._s_flip_sign

                rig_w = clamp(self._s_rigid_w, 0.0, 1.0)
                air_w = clamp(self._s_air_w, 0.0, 1.0) * (1.0 - rig_w)
                ground_w = max(0.0, 1.0 - rig_w - air_w)
                breath_omega = 1.45 * rig_w + 2.20 * air_w + 2.00 * ground_w
                self._breath_phase = (self._breath_phase + dt_step * breath_omega) % (
                    2.0 * math.pi
                )

            if smooth_pair is not None:
                (k0, fl0), (k1, fl1), w_pair = smooth_pair
                w_pair = clamp(w_pair, 0.0, 1.0)
                ef0 = bool(st.facing_right) ^ bool(fl0)
                ef1 = bool(st.facing_right) ^ bool(fl1)
                pix0 = self._load_frame(k0)
                pix1 = self._load_frame(k1)
                if pix0 is not None and pix1 is not None and (k0 != k1 or ef0 != ef1):
                    fi = FlowMorphCache.get(
                        self.style_key,
                        k0,
                        self._get_tex_version(k0),
                        pix0,
                        k1,
                        self._get_tex_version(k1),
                        pix1,
                        ef0 != ef1,
                    )
                    if fi.flow_safe and fi.flow_map is not None:
                        render_prev_key, render_prev_flip = k0, ef0
                        render_curr_key, render_curr_flip = k1, ef1
                        blend_w = w_pair
                        use_blend = True
                        active_flow_key = FlowMorphCache.make_flow_key(
                            self.style_key,
                            k0,
                            self._get_tex_version(k0),
                            k1,
                            self._get_tex_version(k1),
                            ef0 != ef1,
                        )
                        active_flow_map = fi.flow_map
                        self._last_smooth_pick = k0 if w_pair < 0.5 else k1
                    else:
                        pk, pf = (k0, ef0) if w_pair < 0.5 else (k1, ef1)
                        if not reset_snap and pk != self._last_smooth_pick:
                            self._last_smooth_pick = pk
                            self._swap_pulse = 1.0
                        render_curr_key, render_curr_flip = pk, pf
                        use_blend = False
                else:
                    render_curr_key, render_curr_flip = k0, ef0
                    use_blend = False
                self._in_smooth_pair = (k0, k1)
                self._prev_key = ""
                self._curr_key = render_curr_key
                self._curr_flip = render_curr_flip
            else:
                self._in_smooth_pair = None
                self._last_smooth_pick = ""
                if reset_snap:
                    self._curr_key = target_key
                    self._curr_flip = eff_flip
                    self._prev_key = ""
                    self._trans_elapsed = self._trans_dur
                elif target_key != self._curr_key or eff_flip != self._curr_flip:
                    prev_pix_cand = self._load_frame(self._curr_key)
                    curr_pix_cand = self._load_frame(target_key)
                    fi = FlowMorphCache.get(
                        self.style_key,
                        self._curr_key,
                        self._get_tex_version(self._curr_key),
                        prev_pix_cand,
                        target_key,
                        self._get_tex_version(target_key),
                        curr_pix_cand,
                        self._curr_flip != eff_flip,
                    )
                    if fi.flow_safe and fi.flow_map is not None:
                        self._prev_key = self._curr_key
                        self._prev_flip = self._curr_flip
                        self._curr_key = target_key
                        self._curr_flip = eff_flip
                        self._trans_elapsed = 0.0
                        self._trans_dur = 0.18
                    else:
                        self._prev_key = ""
                        self._curr_key = target_key
                        self._curr_flip = eff_flip
                        self._trans_elapsed = self._trans_dur
                        self._swap_pulse = 1.0

                if self._prev_key:
                    self._trans_elapsed += dt_step
                    blend_w = _smootherstep(
                        self._trans_elapsed / max(0.03, self._trans_dur)
                    )
                    if blend_w >= 0.999:
                        self._prev_key = ""
                        blend_w = 1.0
                else:
                    blend_w = 1.0

                render_curr_key, render_curr_flip = self._curr_key, self._curr_flip
                render_prev_key, render_prev_flip = self._prev_key, self._prev_flip
                if render_prev_key and blend_w < 0.999:
                    use_blend = True
                    p_pix = self._load_frame(render_prev_key)
                    c_pix = self._load_frame(render_curr_key)
                    fi = FlowMorphCache.get(
                        self.style_key,
                        render_prev_key,
                        self._get_tex_version(render_prev_key),
                        p_pix,
                        render_curr_key,
                        self._get_tex_version(render_curr_key),
                        c_pix,
                        render_prev_flip != render_curr_flip,
                    )
                    if fi.flow_safe and fi.flow_map is not None:
                        active_flow_key = FlowMorphCache.make_flow_key(
                            self.style_key,
                            render_prev_key,
                            self._get_tex_version(render_prev_key),
                            render_curr_key,
                            self._get_tex_version(render_curr_key),
                            render_prev_flip != render_curr_flip,
                        )
                        active_flow_map = fi.flow_map
                else:
                    use_blend = False

            rig_w = clamp(self._s_rigid_w, 0.0, 1.0)
            air_w = clamp(self._s_air_w, 0.0, 1.0) * (1.0 - rig_w)
            blush_val = self._s_blush
            dim_val = self._s_dim
            rim_rgb = self._s_rim_rgb
            rim_glow = self._s_rim_glow
            box_height_ndc = self._s_box_h
            swap_pulse = self._swap_pulse
            breath_val = math.sin(self._breath_phase) * self._s_breath_amp

        curr_pix = self._load_frame(render_curr_key)
        if curr_pix is None or curr_pix.isNull():
            return
        prev_pix = (
            self._load_frame(render_prev_key)
            if (use_blend and render_prev_key)
            else None
        )
        if prev_pix is None or prev_pix.isNull():
            use_blend = False
            blend_w = 1.0
            active_flow_key = None
            active_flow_map = None

        # Anatomy & articulated bones (resolved in raw unflipped texture UV space!)
        res = self.anatomy.resolve(render_curr_key)
        is_rigid_now = is_rigid_target or (res.prop_lock_rect is not None)
        rig_eff_w = 1.0 if is_rigid_now else rig_w
        rigid_k = 1.0 - 0.82 * rig_eff_w
        is_roll = abs(st.roll_deg) > 0.5

        bone = self._compute_effective_bone_pose(
            st,
            render_curr_key,
            res,
            render_curr_flip,
            is_rigid_now,
            dt_step,
            reset_snap,
        )

        # Plush-calibrated whole-body spring kinematics (ALL poses alive, rigid props steady!)
        p = clamp(st.action_progress, 0.0, 1.0)
        pose = st.pose
        if ex_frozen_now:
            eff_bob_y = 0.0
            eff_dx = 0.0
            eff_tilt = 0.0
            eff_sx = 1.0
            eff_sy = 1.0
            eff_shear = 0.0
        else:
            base_bob = st.bob_y * (0.85 if pose == "joy_hop" else 0.55) * rigid_k
            base_dx = st.body_dx * (0.35 if is_rigid_now else 0.72)
            base_tilt = st.body_tilt * (0.20 if is_rigid_now else 0.52)
            base_sx = 1.0 + (st.sx - 1.0) * 0.42 * rigid_k
            base_sy = 1.0 + (st.sy - 1.0) * 0.42 * rigid_k
            base_shear = st.shear_x * 0.35 * rigid_k

            # Gentle living accents matching each pose's emotional rhythm
            if pose == "joy_hop":
                if 0.11 <= p < 0.34:
                    u = (p - 0.11) / 0.23
                    base_bob -= 18.0 * math.sin(u * math.pi)
                elif 0.52 <= p < 0.75:
                    u = (p - 0.52) / 0.23
                    base_bob -= 18.0 * math.sin(u * math.pi)
            elif pose == "dizzy_spin":
                base_tilt += math.sin(st.t * 5.8) * 7.5
                base_dx += math.cos(st.t * 5.8) * 3.5
            elif pose == "cry_pout":
                base_bob += abs(math.sin(st.t * 10.5)) * 2.4
                base_tilt += math.sin(st.t * 18.0) * 1.6
            elif pose in ("remind_stand", "memo_alert"):
                base_bob -= abs(math.sin(st.t * 5.6)) * 5.5
            elif pose == "sing_hum":
                base_tilt += math.sin(st.t * 4.2) * 4.5
                base_bob -= abs(math.sin(st.t * 4.2)) * 3.2
            elif pose == "idle":
                base_bob -= math.sin(st.t * 2.05) * 1.4 * rigid_k
                base_tilt += math.sin(st.t * 1.15) * 1.4 * rigid_k
            elif pose in ("sleepy", "break_relax"):
                base_bob += math.sin(st.t * 1.45) * 1.2 * rigid_k
                base_tilt += math.sin(st.t * 0.85) * 1.0 * rigid_k

            # Crisp Disney elastic recoil on big silhouette cuts (zero ghosting!)
            recoil = swap_pulse * rigid_k
            eff_bob_y = clamp(base_bob - 2.2 * recoil, -28.0, 12.0)
            eff_dx = clamp(base_dx, -20.0, 20.0)
            eff_tilt = clamp(base_tilt, -12.0, 12.0)
            eff_sx = clamp(base_sx + 0.032 * recoil, 0.90, 1.12)
            eff_sy = clamp(base_sy - 0.032 * recoil, 0.90, 1.12)
            eff_shear = clamp(base_shear, -0.06, 0.06)

        if (
            blush_val > 0.15
            and (ch is None or ch.rim_rgb is None)
            and pose not in ("remind_stand", "memo_alert")
            and not st.is_exercise
        ):
            w_pink = clamp(blush_val * 0.65, 0.0, 0.72)
            rim_rgb = (
                rim_rgb[0] * (1.0 - w_pink) + 1.0 * w_pink,
                rim_rgb[1] * (1.0 - w_pink) + 0.72 * w_pink,
                rim_rgb[2] * (1.0 - w_pink) + 0.80 * w_pink,
            )
            rim_glow = max(rim_glow, clamp(blush_val * 0.38, 0.0, 0.36))

        base_y_ndc = -0.835
        box_h_for_px = box_height_ndc * 0.5 * BASE_H
        target_px_now = max(256, int(round(box_h_for_px * st.render_scale * st.dpr * 1.25)))

        if not st.snap_immediate:
            self._last_blend_w = blend_w
            self._last_render_prev_key = render_prev_key if use_blend else ""
            self._last_render_prev_flip = render_prev_flip
            self._last_render_curr_key = render_curr_key
            self._last_render_curr_flip = render_curr_flip
            self._last_prev_uv = (0.0, 0.0)
            self._last_curr_uv = (0.0, 0.0)
            self._last_target_px = target_px_now

        # Plush-safe articulated bone gain (softened mid-morph; zeroed when exercise paused/frozen)
        if ex_frozen_now:
            bk = 0.0
            eff_top_sway = 0.0
            eff_top_nod = 0.0
            eff_yaw = 0.0
            eff_pitch = 0.0
            eff_poke_amp = 0.0
            eff_breath = 0.0
            eff_sheen = 0.0
        else:
            morph_soft = (1.0 - 0.25 * math.sin(blend_w * math.pi)) if use_blend else 1.0
            bk = 0.58 * (1.0 - 0.30 * rig_eff_w) * morph_soft
            eff_top_sway = clamp(st.custom_sway * 0.45 * rigid_k, -0.06, 0.06)
            eff_top_nod = clamp(st.custom_nod * 0.45 * rigid_k, -0.05, 0.05)
            eff_yaw = 0.0 if (is_rigid_now or is_roll) else clamp(st.custom_yaw * 0.85, -7.5, 7.5)
            eff_pitch = 0.0 if (is_rigid_now or is_roll) else clamp(st.custom_pitch * 0.85, -5.0, 5.0)
            eff_poke_amp = clamp(st.poke_amp * 0.30, 0.0, 0.22) * rigid_k
            eff_breath = breath_val
            eff_sheen = 0.13

        prop_rect = (0.0, 0.0, 0.0, 0.0) if bone.prop_lock_rect is None else bone.prop_lock_rect
        prop_strength = 1.0 if bone.prop_lock_rect is not None else 0.0
        foot_lock_v = 0.0 if bone.foot_lock_v is None else bone.foot_lock_v

        rendered_gpu = False
        if st.use_live_gpu:
            engine = Live25DMeshEngine.instance()
            if engine.available:
                out_w = max(160, min(480, int(round(BASE_W * st.render_scale * st.dpr))))
                out_h = max(160, min(480, int(round(BASE_H * st.render_scale * st.dpr))))
                eff_dx_screen = eff_dx * body_sign
                gpu_tilt = eff_tilt * body_sign
                eff_roll = st.roll_deg * body_sign if is_roll else 0.0

                params = Live25DParams(
                    breath=eff_breath,
                    top_sway=eff_top_sway,
                    top_nod=eff_top_nod,
                    scale_x=eff_sx,
                    scale_y=eff_sy,
                    shear_x=eff_shear,
                    tilt_deg=gpu_tilt,
                    roll_deg=eff_roll,
                    offset_x=eff_dx_screen / (BASE_W * 0.5),
                    offset_y=-eff_bob_y / (BASE_H * 0.5),
                    flip_x=render_curr_flip,
                    yaw_deg=eff_yaw,
                    pitch_deg=eff_pitch,
                    poke_u=st.poke_u,
                    poke_v=st.poke_v,
                    poke_amp=eff_poke_amp,
                    poke_phase=st.poke_phase,
                    sheen_strength=eff_sheen,
                    blush=clamp(blush_val * 0.55, 0.0, 0.55),
                    dim=clamp(dim_val, 0.0, 1.0),
                    rim_rgb=rim_rgb,
                    rim_glow=clamp(rim_glow, 0.0, 1.0),
                    time_sec=st.t,
                    box_height_ndc=box_height_ndc,
                    base_y_ndc=base_y_ndc,
                    foot_lock_v=foot_lock_v,
                    prop_lock_rect=prop_rect,
                    prop_lock_strength=prop_strength,
                    # Calibrated articulated plush bones (real blink sprites keep eye_blink=0.0!)
                    head_pivot_uv=res.head_pivot_uv,
                    head_radius_uv=res.head_radius_uv,
                    head_rot_deg=clamp(bone.head_rot_deg * bk, -11.0, 11.0),
                    head_dx=clamp(bone.head_dx * bk, -0.025, 0.025),
                    head_dy=clamp(bone.head_dy * bk, -0.025, 0.025),
                    head_yaw_deg=clamp(bone.head_yaw_deg * bk, -9.0, 9.0),
                    head_pitch_deg=clamp(bone.head_pitch_deg * bk, -8.0, 8.0),
                    ear_l_uv=res.ear_l_uv,
                    ear_r_uv=res.ear_r_uv,
                    ear_l_pivot_uv=res.ear_l_pivot_uv,
                    ear_r_pivot_uv=res.ear_r_pivot_uv,
                    ear_radius_uv=res.ear_radius_uv,
                    ear_l_rot_deg=clamp(bone.ear_l_rot_deg * bk, -16.0, 16.0),
                    ear_r_rot_deg=clamp(bone.ear_r_rot_deg * bk, -16.0, 16.0),
                    ear_l_dy=clamp(bone.ear_l_dy * bk, -0.020, 0.020),
                    ear_r_dy=clamp(bone.ear_r_dy * bk, -0.020, 0.020),
                    ear_strength=bone.ear_strength,
                    tail_uv=res.tail_uv,
                    tail_pivot_uv=res.tail_pivot_uv,
                    tail_radius_uv=res.tail_radius_uv,
                    tail_rot_deg=clamp(bone.tail_rot_deg * bk, -20.0, 20.0),
                    tail_sway_x=clamp(bone.tail_sway_x * bk, -0.036, 0.036),
                    tail_sway_y=clamp(bone.tail_sway_y * bk, -0.024, 0.024),
                    tail_strength=bone.tail_strength,
                    paw_l_uv=res.paw_l_uv,
                    paw_r_uv=res.paw_r_uv,
                    paw_l_pivot_uv=res.paw_l_pivot_uv,
                    paw_r_pivot_uv=res.paw_r_pivot_uv,
                    paw_radius_uv=res.paw_radius_uv,
                    paw_l_rot_deg=clamp(bone.paw_l_rot_deg * bk, -16.0, 16.0),
                    paw_r_rot_deg=clamp(bone.paw_r_rot_deg * bk, -16.0, 16.0),
                    paw_l_dx=clamp(bone.paw_l_dx * bk, -0.024, 0.024),
                    paw_l_dy=clamp(bone.paw_l_dy * bk, -0.026, 0.026),
                    paw_r_dx=clamp(bone.paw_r_dx * bk, -0.024, 0.024),
                    paw_r_dy=clamp(bone.paw_r_dy * bk, -0.026, 0.026),
                    paw_strength=bone.paw_strength,
                    muzzle_uv=res.muzzle_uv,
                    muzzle_radius_uv=res.muzzle_radius_uv,
                    muzzle_chew=clamp(bone.muzzle_chew * bk, -0.50, 0.50),
                    muzzle_squish_x=clamp(bone.muzzle_squish_x * bk, -0.10, 0.14),
                    muzzle_squish_y=clamp(bone.muzzle_squish_y * bk, -0.10, 0.16),
                    muzzle_sniff_y=clamp(bone.muzzle_sniff_y * bk, -0.015, 0.015),
                    eye_l_uv=res.eye_l_uv,
                    eye_r_uv=res.eye_r_uv,
                    eye_radius_uv=res.eye_radius_uv,
                    eye_blink=0.0,
                    eye_squint=0.0 if ex_frozen_now else clamp(bone.eye_squint * 0.35, 0.0, 0.35),
                    spine_wave_amp=clamp(bone.spine_wave_amp * bk, 0.0, 0.016),
                    spine_wave_freq=bone.spine_wave_freq,
                    spine_wave_phase=bone.spine_wave_phase,
                    chest_pant=clamp(bone.chest_pant * bk, -0.55, 0.55),
                )
                curr_tex_key = f"pet_{self.style_key}_{render_curr_key}"
                curr_ver = self._get_tex_version(render_curr_key)
                prev_tex_key = (
                    f"pet_{self.style_key}_{render_prev_key}"
                    if (use_blend and render_prev_key)
                    else None
                )
                prev_ver = (
                    self._get_tex_version(render_prev_key)
                    if (use_blend and render_prev_key)
                    else 1
                )
                qimg = engine.render_to_qimage(
                    curr_tex_key,
                    curr_ver,
                    curr_pix,
                    out_w,
                    out_h,
                    params,
                    prev_tex_key=prev_tex_key,
                    prev_version=prev_ver,
                    prev_image=prev_pix if use_blend else None,
                    blend=blend_w,
                    prev_flip_x=render_prev_flip if use_blend else None,
                    flow_key=active_flow_key,
                    flow_map=active_flow_map,
                )
                if qimg is not None and not qimg.isNull():
                    painter.drawImage(QRectF(0.0, 0.0, BASE_W, BASE_H), qimg)
                    rendered_gpu = True

        if not rendered_gpu:
            # High-res mipmapped CPU fallback aligned pixel-for-pixel with GPU NDC framing
            painter.save()
            base_y_px = (1.0 - base_y_ndc) * 0.5 * BASE_H
            box_h = box_height_ndc * 0.5 * BASE_H
            pivot_y = base_y_px - 6.0

            painter.translate(BASE_CX + eff_dx * body_sign, pivot_y + eff_bob_y)
            if is_roll:
                cy_rel = -box_h * 0.47
                painter.translate(0.0, cy_rel)
                painter.rotate(st.roll_deg * body_sign)
                painter.translate(0.0, -cy_rel)
            if abs(eff_tilt) > 0.05:
                painter.rotate(eff_tilt * body_sign)
            if abs(eff_shear) > 1e-4:
                painter.setTransform(QTransform().shear(-eff_shear * body_sign, 0.0), True)
            painter.scale(eff_sx, eff_sy)
            if render_curr_flip:
                painter.scale(-1.0, 1.0)
            painter.translate(-BASE_CX, -pivot_y)

            if use_blend and prev_pix is not None and blend_w < 0.999:
                comp = self._compose_cpu_blend(
                    render_prev_key,
                    prev_pix,
                    render_curr_key,
                    curr_pix,
                    blend_w,
                    render_prev_flip != render_curr_flip,
                    (0.0, 0.0),
                    (0.0, 0.0),
                    target_px_now,
                )
                aspect = comp.width() / max(1.0, float(comp.height()))
                dw = box_h if aspect >= 1.0 else box_h * aspect
                dh = box_h / aspect if aspect >= 1.0 else box_h
                dx = BASE_CX - dw * 0.5
                dy = base_y_px - dh
                painter.drawImage(QRectF(dx, dy, dw, dh), comp)
            else:
                crisp = self._get_crisp(render_curr_key, curr_pix, target_px_now)
                aspect = crisp.width() / max(1.0, float(crisp.height()))
                dw = box_h if aspect >= 1.0 else box_h * aspect
                dh = box_h / aspect if aspect >= 1.0 else box_h
                dx = BASE_CX - dw * 0.5
                dy = base_y_px - dh
                painter.drawPixmap(QRectF(dx, dy, dw, dh), crisp, QRectF(crisp.rect()))
            painter.restore()

    # ------------------------------------------------------------------
    # Foreground Expressive Overlays (Tears, Exhale Mist, Optional Hook)
    # ------------------------------------------------------------------
    def draw_front_props(self, painter: QPainter, st: AnimalRenderState) -> None:
        cry_alpha = (
            (1.0 if st.pose == "cry_pout" else 0.0)
            if st.snap_immediate
            else clamp(self._s_cry_alpha, 0.0, 1.0)
        )
        flip_sign = (-1.0 if st.facing_right else 1.0) if st.snap_immediate else self._s_flip_sign
        if cry_alpha > 0.02:
            self._draw_falling_tears(painter, st, cry_alpha, flip_sign)

        if (
            st.is_exercise
            and st.ex_breath_puff > 0.02
            and not st.exercise_paused
            and not st.exercise_frozen
        ):
            spec = get_pet_spec(self.style_key)
            mx, my = self.exhale_mouth_xy
            mx = BASE_CX + (mx - BASE_CX) * flip_sign
            mx += st.body_dx * flip_sign * 0.6
            my += st.bob_y * 0.8
            draw_exhale_mist(
                painter,
                mx,
                my,
                st.ex_breath_puff,
                st.ex_breath_phase,
                st.t,
                spec.exhale_rgb[0],
                spec.exhale_rgb[1],
            )

        self.draw_extra_overlay(painter, st)

    def draw_extra_overlay(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Optional hook for subtle foreground effects (e.g., onsen steam, comic lines)."""

    def _draw_falling_tears(
        self,
        painter: QPainter,
        st: AnimalRenderState,
        fade: float = 1.0,
        flip_sign: float | None = None,
    ) -> None:
        tx, ty = self.tear_xy
        fs = (-1.0 if st.facing_right else 1.0) if flip_sign is None else flip_sign
        tx = BASE_CX + (tx - BASE_CX) * fs
        tx += st.body_dx * fs * 0.55
        ty += st.bob_y * 0.85

        painter.save()
        for side, phase_off in ((-1.0, 0.0), (1.0, 0.45)):
            for idx in range(2):
                p = (st.t * 1.45 + phase_off + idx * 0.5) % 1.0
                arc_x = tx + side * (30.0 + p * 24.0)
                arc_y = ty - math.sin(p * math.pi) * 12.0 + p * p * 32.0
                al = int(math.sin(p * math.pi) * 235 * clamp(fade, 0.0, 1.0))
                if al <= 4:
                    continue
                r = 4.4 * (1.0 - 0.24 * p)
                drop = QPainterPath()
                drop.moveTo(arc_x, arc_y - r * 1.35)
                drop.cubicTo(
                    arc_x + r * 1.05,
                    arc_y + r * 0.15,
                    arc_x + r * 0.90,
                    arc_y + r * 1.25,
                    arc_x,
                    arc_y + r * 1.25,
                )
                drop.cubicTo(
                    arc_x - r * 0.90,
                    arc_y + r * 1.25,
                    arc_x - r * 1.05,
                    arc_y + r * 0.15,
                    arc_x,
                    arc_y - r * 1.35,
                )
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(135, 224, 255, al)))
                painter.drawPath(drop)
                painter.setBrush(QBrush(QColor(255, 255, 255, int(al * 0.82))))
                painter.drawEllipse(
                    QPointF(arc_x - r * 0.25, arc_y - r * 0.18), r * 0.28, r * 0.22
                )
        painter.restore()
