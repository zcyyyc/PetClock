"""Lazy registry for PetClock's 18 studio-lit 3D clay exercise alert cards."""

from __future__ import annotations

from .base import (
    ALL_CARD_IDS,
    BACK_CARD_IDS,
    CARD_MODULE_MAP,
    LOWER_CARD_IDS,
    NECK_CARD_IDS,
    STAGE_HEIGHT,
    STAGE_RADIUS,
    STAGE_WIDTH,
    UPPER_CARD_IDS,
    BaseExerciseCardRenderer,
    ClayImageCardRenderer,
    ExerciseCardSpec,
    ExerciseCardState,
    alert_card_image_path,
    clear_pixmap_cache,
    load_alert_card_pixmap,
    rounded_top_rect_path,
)

_CARD_CACHE: dict[str, BaseExerciseCardRenderer] = {}


class _FallbackExerciseCardRenderer(ClayImageCardRenderer):
    """Graceful calm-matte fallback card if an exercise ID is unknown."""

    spec = ExerciseCardSpec(
        exercise_id="fallback",
        category="下肢循环",
        accent_hex="#2B9E8F",
        accent2_hex="#7EC8BE",
        bg_light_hex="#EEF5F3",
        bg_dark_hex="#182221",
        ink_light_hex="#233834",
        ink_dark_hex="#D9ECE8",
        title_short="活血放松",
        duration_sec=40,
        stealth=True,
    )


_FALLBACK_RENDERER = _FallbackExerciseCardRenderer()


def _load_module_renderers(
    module_name: str,
) -> dict[str, type[BaseExerciseCardRenderer]]:
    """Explicit PyInstaller-safe lazy imports for each category module."""
    try:
        if module_name == "lower":
            from .lower import RENDERERS

            return dict(RENDERERS)
        if module_name == "neck":
            from .neck import RENDERERS

            return dict(RENDERERS)
        if module_name == "back":
            from .back import RENDERERS

            return dict(RENDERERS)
        if module_name == "upper":
            from .upper import RENDERERS

            return dict(RENDERERS)
    except ImportError:
        return {}
    return {}


def _owner_module(exercise_id: str) -> str:
    for mod, ids in CARD_MODULE_MAP.items():
        if exercise_id in ids:
            return mod
    return ""


def get_exercise_card_renderer(
    exercise_id: str,
    *,
    cached: bool = True,
) -> BaseExerciseCardRenderer:
    """Return the `BaseExerciseCardRenderer` for `exercise_id` (graceful fallback if unknown)."""
    eid = (exercise_id or "").strip()
    if cached and eid in _CARD_CACHE:
        return _CARD_CACHE[eid]

    mod_name = _owner_module(eid)
    if mod_name:
        mapping = _load_module_renderers(mod_name)
        cls_or_inst = mapping.get(eid)
        if cls_or_inst is not None:
            inst = (
                cls_or_inst
                if isinstance(cls_or_inst, BaseExerciseCardRenderer)
                else cls_or_inst()
            )
            if cached:
                _CARD_CACHE[eid] = inst
            return inst

    return _FALLBACK_RENDERER


def all_exercise_card_renderers(
    *,
    cached: bool = True,
) -> dict[str, BaseExerciseCardRenderer]:
    """Load and return all 18 card renderers keyed by `exercise_id`."""
    out: dict[str, BaseExerciseCardRenderer] = {}
    for mod_name in CARD_MODULE_MAP:
        mapping = _load_module_renderers(mod_name)
        for eid, cls_or_inst in mapping.items():
            if cached and eid in _CARD_CACHE:
                out[eid] = _CARD_CACHE[eid]
            else:
                inst = (
                    cls_or_inst
                    if isinstance(cls_or_inst, BaseExerciseCardRenderer)
                    else cls_or_inst()
                )
                if cached:
                    _CARD_CACHE[eid] = inst
                out[eid] = inst
    return out


def clear_card_cache() -> None:
    """Clear cached card renderer instances and loaded pixmaps."""
    _CARD_CACHE.clear()
    clear_pixmap_cache()


__all__ = [
    "STAGE_WIDTH",
    "STAGE_HEIGHT",
    "STAGE_RADIUS",
    "LOWER_CARD_IDS",
    "NECK_CARD_IDS",
    "BACK_CARD_IDS",
    "UPPER_CARD_IDS",
    "ALL_CARD_IDS",
    "CARD_MODULE_MAP",
    "ExerciseCardSpec",
    "ExerciseCardState",
    "BaseExerciseCardRenderer",
    "ClayImageCardRenderer",
    "alert_card_image_path",
    "load_alert_card_pixmap",
    "clear_pixmap_cache",
    "rounded_top_rect_path",
    "get_exercise_card_renderer",
    "all_exercise_card_renderers",
    "clear_card_cache",
]
