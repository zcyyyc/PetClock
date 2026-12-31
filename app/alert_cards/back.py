"""Studio-lit 3D matte clay card specs for the 4 腰背舒展 (`back`) exercises."""

from __future__ import annotations

from .base import ClayImageCardRenderer, ExerciseCardSpec


class GluteSqueezeCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="glute_squeeze",
        category="腰背舒展",
        accent_hex="#C49245",
        accent2_hex="#E4C58D",
        bg_light_hex="#FAF4E9",
        bg_dark_hex="#242019",
        ink_light_hex="#46341C",
        ink_dark_hex="#F1E6D2",
        title_short="臀肌激活",
        duration_sec=42,
        stealth=True,
    )


class ChestOpenCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="chest_open",
        category="腰背舒展",
        accent_hex="#CF7663",
        accent2_hex="#EBB0A3",
        bg_light_hex="#FBF1EE",
        bg_dark_hex="#261D1B",
        ink_light_hex="#4A2B24",
        ink_dark_hex="#F4E1DD",
        title_short="W字扩胸",
        duration_sec=48,
        stealth=False,
    )


class SeatedTwistCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="seated_twist",
        category="腰背舒展",
        accent_hex="#7D6BC2",
        accent2_hex="#B8ADE3",
        bg_light_hex="#F2F0FA",
        bg_dark_hex="#1E1C28",
        ink_light_hex="#31294E",
        ink_dark_hex="#E3DFF4",
        title_short="脊柱扭转",
        duration_sec=48,
        stealth=False,
    )


class SeatedCatCowCardRenderer(ClayImageCardRenderer):
    spec = ExerciseCardSpec(
        exercise_id="seated_cat_cow",
        category="腰背舒展",
        accent_hex="#4A947B",
        accent2_hex="#96C7B5",
        bg_light_hex="#EEF6F2",
        bg_dark_hex="#192320",
        ink_light_hex="#213D34",
        ink_dark_hex="#D8ECE5",
        title_short="猫牛波浪背",
        duration_sec=48,
        stealth=False,
    )


RENDERERS: dict[str, type[ClayImageCardRenderer]] = {
    "glute_squeeze": GluteSqueezeCardRenderer,
    "chest_open": ChestOpenCardRenderer,
    "seated_twist": SeatedTwistCardRenderer,
    "seated_cat_cow": SeatedCatCowCardRenderer,
}
