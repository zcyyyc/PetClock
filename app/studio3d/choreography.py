"""Central 3D exercise choreography dispatcher and thumbnail signature table.

Merges the 9 lower-body / lumbar / core choreographies from `choreography_lower`
and the 9 neck / shoulder / hand / breath / vision choreographies from `choreography_upper`
into one unified 18-exercise registry (`ALL_CHOREO`) and `evaluate_exercise_pose` entry point.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from .choreography_lower import LOWER_CHOREO
from .choreography_upper import UPPER_CHOREO
from .pose_types import ExercisePoseFrame, clamp, make_seated_base_frame

if TYPE_CHECKING:
    from app.exercises import SeatedExercise

ChoreoFn = Callable[[str, float, float, bool, str], ExercisePoseFrame]

ALL_CHOREO: dict[str, ChoreoFn] = {
    **LOWER_CHOREO,
    **UPPER_CHOREO,
}

# Iconic freeze (anim_phase, step_progress) for static 40x40 card thumbnails & previews
THUMB_SIGNATURE: dict[str, tuple[str, float]] = {
    # 1. 下肢循环
    "ex_ankle_pump": ("up", 0.74),
    "ex_heel_raise": ("up", 0.76),
    "ex_ankle_circle": ("circle_cw", 0.25),
    "ex_leg_extend": ("left", 0.76),
    "ex_knee_march": ("left", 0.50),
    # 2. 肩颈放松
    "ex_neck_tilt": ("left", 0.74),
    "ex_chin_tuck": ("hold", 0.74),
    "ex_shoulder_roll": ("circle_cw", 0.42),
    "ex_shoulder_shrug": ("up", 0.74),
    # 3. 腰背舒展
    "ex_glute_squeeze": ("hold", 0.72),
    "ex_chest_open": ("open", 0.76),
    "ex_seated_twist": ("left", 0.74),
    "ex_seated_cat_cow": ("close", 0.75),
    # 4. 手腕上肢
    "ex_wrist_shake": ("shake", 0.42),
    "ex_finger_spread": ("open", 0.78),
    "ex_overhead_reach": ("left", 0.74),
    # 5. 呼吸护眼
    "ex_belly_breath": ("inhale", 0.78),
    "ex_eye_track": ("right", 0.20),
}


def evaluate_exercise_pose(
    exercise: SeatedExercise | str,
    step_phase: str,
    step_progress: float,
    t: float,
    is_live: bool,
    prev_phase: str = "",
) -> ExercisePoseFrame:
    """Evaluate the parametric 3D pose frame for any of the 18 seated exercises.

    Parameters
    ----------
    exercise : SeatedExercise | str
        A `SeatedExercise` instance (preferred) or its `anim_id` string.
    step_phase : str
        Active step's `anim_phase` (e.g. `"up"`, `"left"`, `"hold"`, `"inhale"`).
    step_progress : float
        Normalized progress within the current step in `[0.0, 1.0]`.
    t : float
        Continuous monotonic animation clock in seconds.
    is_live : bool
        True during real-time playback; False for static/frozen previews & thumbnails.
    prev_phase : str
        Optional previous step's `anim_phase` for seamless multi-phase transitions.
    """
    if isinstance(exercise, str):
        anim_id = exercise
        has_mirror_attr = False
        mirror_flag = False
    else:
        anim_id = getattr(exercise, "anim_id", "")
        has_mirror_attr = hasattr(exercise, "mirror_mode")
        mirror_flag = bool(getattr(exercise, "mirror_mode", False))

    p = clamp(float(step_progress))
    t_val = float(t)
    fn = ALL_CHOREO.get(anim_id)
    if fn is None:
        return make_seated_base_frame(t_val, bool(is_live), mirror_x=mirror_flag)

    frame = fn(str(step_phase), p, t_val, bool(is_live), str(prev_phase or ""))
    if has_mirror_attr:
        frame.mirror_x = mirror_flag
    return frame


__all__ = [
    "ALL_CHOREO",
    "LOWER_CHOREO",
    "THUMB_SIGNATURE",
    "UPPER_CHOREO",
    "ChoreoFn",
    "evaluate_exercise_pose",
]
