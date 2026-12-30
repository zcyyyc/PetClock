"""PetClock built-in pet species catalog, vector rig primitives, and lazy rig registry."""

from __future__ import annotations

import importlib

from .base import (
    BASE_CX,
    BASE_H,
    BASE_W,
    AnimalPoseTargets,
    AnimalRenderState,
    BaseAnimalRig,
    apply_body_transform,
    clamp,
    draw_action_lines,
    draw_chibi_eyes,
    draw_cute_mouth,
    draw_exhale_mist,
    draw_rosy_cheeks,
    draw_sparkle_star,
    ink_pen,
    smoothstep,
)
from .catalog import (
    ALL_SIGNATURE_ACTION_KEYS,
    BUILTIN_PET_STYLES,
    DEFAULT_PET_NAMES,
    PET_SPECIES,
    VALID_PET_STYLES,
    VECTOR_ANIMAL_STYLES,
    PetActionDef,
    PetSpeciesDef,
    RendererKind,
    get_action_def,
    get_auto_behavior_pool,
    get_menu_actions,
    get_pet_spec,
    is_action_valid_for_style,
)
from .sprite_rig import ActionChoreo, SpriteAnimalRig

_RIG_REGISTRY: dict[str, tuple[str, str]] = {
    "shiba": (".shiba", "ShibaRig"),
    "capybara": (".capybara", "CapybaraRig"),
    "mink": (".mink", "MinkRig"),
    "red_panda": (".red_panda", "RedPandaRig"),
    "lop_bunny": (".lop_bunny", "LopBunnyRig"),
}

_RIG_CACHE: dict[str, BaseAnimalRig] = {}


def get_animal_rig(style_key: str) -> BaseAnimalRig | None:
    """Lazily import, instantiate, and cache the `BaseAnimalRig` for `style_key`.

    Returns `None` for non-vector styles or if the rig module is not yet present.
    """
    if style_key in _RIG_CACHE:
        return _RIG_CACHE[style_key]
    entry = _RIG_REGISTRY.get(style_key)
    if entry is None:
        return None
    mod_name, cls_name = entry
    try:
        mod = importlib.import_module(mod_name, __name__)
    except ImportError:
        return None
    rig_cls = getattr(mod, cls_name, None)
    if rig_cls is None:
        return None
    rig = rig_cls()
    _RIG_CACHE[style_key] = rig
    return rig


__all__ = [
    # base
    "BASE_W",
    "BASE_H",
    "BASE_CX",
    "AnimalRenderState",
    "AnimalPoseTargets",
    "BaseAnimalRig",
    "ink_pen",
    "clamp",
    "smoothstep",
    "apply_body_transform",
    "draw_chibi_eyes",
    "draw_rosy_cheeks",
    "draw_cute_mouth",
    "draw_exhale_mist",
    "draw_sparkle_star",
    "draw_action_lines",
    # catalog
    "RendererKind",
    "PetActionDef",
    "PetSpeciesDef",
    "BUILTIN_PET_STYLES",
    "VECTOR_ANIMAL_STYLES",
    "VALID_PET_STYLES",
    "PET_SPECIES",
    "DEFAULT_PET_NAMES",
    "ALL_SIGNATURE_ACTION_KEYS",
    "get_pet_spec",
    "get_menu_actions",
    "get_action_def",
    "is_action_valid_for_style",
    "get_auto_behavior_pool",
    # sprite rig
    "ActionChoreo",
    "SpriteAnimalRig",
    # registry
    "get_animal_rig",
]
