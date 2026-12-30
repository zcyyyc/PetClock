"""3D Studio Exercise Demonstration Engine (ModernGL + glTF 2.0 + 2-Bone IK)."""

from .pose_types import (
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

__all__ = [
    "CameraSpec",
    "ExercisePoseFrame",
    "IKTarget",
    "RibbonSpec",
    "apply_hand_curl",
    "clamp",
    "ease_in_out_sine",
    "gravity_drop_rebound",
    "lag_p",
    "lerp",
    "make_seated_base_frame",
    "pump_drive",
    "smootherstep",
    "smoothstep",
    "stretch_melt",
    "weighted_orbit",
]
