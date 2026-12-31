"""Studio-lit 3D matte clay card specs for the 5 下肢循环 (`lower`) exercises."""

from __future__ import annotations

from .base import ClayImageCardRenderer, ExerciseCardSpec


class AnklePumpCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="ankle_pump",
        category="下肢循环",
        accent_hex="#2B9E8F",
        accent2_hex="#7EC8BE",
        bg_light_hex="#EAF5F3",
        bg_dark_hex="#182321",
        ink_light_hex="#1F3B37",
        ink_dark_hex="#D5ECE8",
        title_short="踝泵促循环",
        duration_sec=48,
        stealth=True,
    )


class HeelRaiseCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="heel_raise",
        category="下肢循环",
        accent_hex="#3B9B7B",
        accent2_hex="#8ECBB4",
        bg_light_hex="#ECF6F1",
        bg_dark_hex="#18241F",
        ink_light_hex="#203D32",
        ink_dark_hex="#D6ECE3",
        title_short="坐姿提踵",
        duration_sec=45,
        stealth=True,
    )


class AnkleCircleCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="ankle_circle",
        category="下肢循环",
        accent_hex="#3B8BB8",
        accent2_hex="#88C2DF",
        bg_light_hex="#EBF4F9",
        bg_dark_hex="#182229",
        ink_light_hex="#1F3847",
        ink_dark_hex="#D4E8F4",
        title_short="脚踝画圈",
        duration_sec=48,
        stealth=True,
    )


class LegExtendCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="leg_extend",
        category="下肢循环",
        accent_hex="#358394",
        accent2_hex="#83BAC6",
        bg_light_hex="#EAF3F5",
        bg_dark_hex="#182225",
        ink_light_hex="#1E363C",
        ink_dark_hex="#D2E7EC",
        title_short="直腿勾脚",
        duration_sec=48,
        stealth=True,
    )


class KneeMarchCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="knee_march",
        category="下肢循环",
        accent_hex="#4C75C4",
        accent2_hex="#97B1E3",
        bg_light_hex="#EEF2FA",
        bg_dark_hex="#1A202B",
        ink_light_hex="#253554",
        ink_dark_hex="#D9E2F5",
        title_short="坐姿踏步",
        duration_sec=40,
        stealth=False,
    )


RENDERERS: dict[str, type[ClayImageCardRenderer]] = {
    "ankle_pump": AnklePumpCardRenderer,
    "heel_raise": HeelRaiseCardRenderer,
    "ankle_circle": AnkleCircleCardRenderer,
    "leg_extend": LegExtendCardRenderer,
    "knee_march": KneeMarchCardRenderer,
}
