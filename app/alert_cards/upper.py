"""Studio-lit 3D matte clay card specs for the 5 手腕上肢 / 呼吸护眼 (`upper`) exercises."""

from __future__ import annotations

from .base import ClayImageCardRenderer, ExerciseCardSpec


class WristShakeCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="wrist_shake",
        category="手腕上肢",
        accent_hex="#C99044",
        accent2_hex="#E8C48E",
        bg_light_hex="#FAF4EA",
        bg_dark_hex="#241F18",
        ink_light_hex="#47331B",
        ink_dark_hex="#F1E5D3",
        title_short="绕腕抖手",
        duration_sec=40,
        stealth=False,
    )


class FingerSpreadCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="finger_spread",
        category="手腕上肢",
        accent_hex="#CA6175",
        accent2_hex="#E6A6B2",
        bg_light_hex="#FAF0F2",
        bg_dark_hex="#251B1E",
        ink_light_hex="#4B252E",
        ink_dark_hex="#F3DEE2",
        title_short="握拳弹指",
        duration_sec=36,
        stealth=True,
    )


class OverheadReachCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="overhead_reach",
        category="手腕上肢",
        accent_hex="#459C7A",
        accent2_hex="#93CCB5",
        bg_light_hex="#EDF6F1",
        bg_dark_hex="#18231F",
        ink_light_hex="#1F3E32",
        ink_dark_hex="#D6ECE3",
        title_short="举臂伸懒腰",
        duration_sec=42,
        stealth=False,
    )


class BellyBreathCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="belly_breath",
        category="呼吸护眼",
        accent_hex="#3B9BAD",
        accent2_hex="#8AC8D4",
        bg_light_hex="#ECF5F7",
        bg_dark_hex="#182226",
        ink_light_hex="#1E3C42",
        ink_dark_hex="#D5EBEF",
        title_short="4-2-6 呼吸",
        duration_sec=48,
        stealth=True,
    )


class EyeTrackCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="eye_track",
        category="呼吸护眼",
        accent_hex="#636BB5",
        accent2_hex="#A7ADD9",
        bg_light_hex="#F0F1F9",
        bg_dark_hex="#1C1E29",
        ink_light_hex="#292D4E",
        ink_dark_hex="#DFE1F4",
        title_short="追光护眼",
        duration_sec=48,
        stealth=True,
    )


RENDERERS: dict[str, type[ClayImageCardRenderer]] = {
    "wrist_shake": WristShakeCardRenderer,
    "finger_spread": FingerSpreadCardRenderer,
    "overhead_reach": OverheadReachCardRenderer,
    "belly_breath": BellyBreathCardRenderer,
    "eye_track": EyeTrackCardRenderer,
}
