"""Studio-lit 3D matte clay card specs for the 4 肩颈放松 (`neck`) exercises."""

from __future__ import annotations

from .base import ClayImageCardRenderer, ExerciseCardSpec


class NeckTiltCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="neck_tilt",
        category="肩颈放松",
        accent_hex="#7E78C9",
        accent2_hex="#B8B3E6",
        bg_light_hex="#F1F0FA",
        bg_dark_hex="#1E1D29",
        ink_light_hex="#312E52",
        ink_dark_hex="#E2E0F5",
        title_short="颈部侧倾",
        duration_sec=48,
        stealth=False,
    )


class ChinTuckCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="chin_tuck",
        category="肩颈放松",
        accent_hex="#C76D84",
        accent2_hex="#E5A9B8",
        bg_light_hex="#FAF0F2",
        bg_dark_hex="#251C20",
        ink_light_hex="#4A2B34",
        ink_dark_hex="#F3DFE4",
        title_short="收下巴",
        duration_sec=42,
        stealth=True,
    )


class ShoulderRollCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="shoulder_roll",
        category="肩颈放松",
        accent_hex="#9F6EB0",
        accent2_hex="#CEACDA",
        bg_light_hex="#F5EFF7",
        bg_dark_hex="#221D26",
        ink_light_hex="#3D2B45",
        ink_dark_hex="#EBDFF0",
        title_short="双肩绕环",
        duration_sec=40,
        stealth=False,
    )


class ShoulderShrugCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="shoulder_shrug",
        category="肩颈放松",
        accent_hex="#CB7B67",
        accent2_hex="#E8B2A3",
        bg_light_hex="#FBF1EE",
        bg_dark_hex="#261E1C",
        ink_light_hex="#4B2E26",
        ink_dark_hex="#F4E1DC",
        title_short="耸肩泄压",
        duration_sec=42,
        stealth=False,
    )


RENDERERS: dict[str, type[ClayImageCardRenderer]] = {
    "neck_tilt": NeckTiltCardRenderer,
    "chin_tuck": ChinTuckCardRenderer,
    "shoulder_roll": ShoulderRollCardRenderer,
    "shoulder_shrug": ShoulderShrugCardRenderer,
}
