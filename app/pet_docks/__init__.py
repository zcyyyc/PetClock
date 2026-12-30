"""Lazy registry for PetClock's 8 bespoke per-pet navigation dock renderers."""

from __future__ import annotations

from collections.abc import Sequence

from ..pets.catalog import VALID_PET_STYLES
from .base import (
    DEFAULT_ACTION_IDS,
    DEFAULT_ACTION_SPECS,
    MAX_RECOMMENDED_CANVAS_H,
    MAX_RECOMMENDED_CANVAS_W,
    BasePetDockRenderer,
    DockActionSpec,
    DockMetrics,
    DockState,
    build_custom_theme_palette,
    centered_button_rects,
    contrast_ink,
    darken,
    dock_font,
    draw_clock_mode_layout,
    draw_cloud_puff,
    draw_dock_icon,
    draw_four_point_sparkle,
    draw_progress_ring,
    draw_ribbon_tail,
    draw_scalloped_bar_path,
    draw_simple_leaf,
    draw_soft_shadow,
    draw_wood_grain_lines,
    extract_palette_from_image,
    lighten,
    mix_color,
    qc,
    relative_luminance,
    resolve_dock_actions,
    rounded_pill_path,
)

# Canonical export mapping for all 8 valid pet styles.
DOCK_CLASS_NAMES: dict[str, str] = {
    "juhuali_yise": "JuhualiYiseDockRenderer",
    "juhuali_normal": "JuhualiNormalDockRenderer",
    "shiba": "ShibaDockRenderer",
    "capybara": "CapybaraDockRenderer",
    "mink": "MinkDockRenderer",
    "red_panda": "RedPandaDockRenderer",
    "lop_bunny": "LopBunnyDockRenderer",
    "custom": "CustomDockRenderer",
}

_DOCK_CACHE: dict[str, BasePetDockRenderer] = {}


def _load_dock_class(style_key: str) -> type[BasePetDockRenderer] | None:
    """Explicit static-friendly lazy imports (PyInstaller-safe) for each pet dock."""
    try:
        if style_key == "juhuali_yise":
            from .juhuali_yise import JuhualiYiseDockRenderer

            return JuhualiYiseDockRenderer
        if style_key == "juhuali_normal":
            from .juhuali_normal import JuhualiNormalDockRenderer

            return JuhualiNormalDockRenderer
        if style_key == "shiba":
            from .shiba import ShibaDockRenderer

            return ShibaDockRenderer
        if style_key == "capybara":
            from .capybara import CapybaraDockRenderer

            return CapybaraDockRenderer
        if style_key == "mink":
            from .mink import MinkDockRenderer

            return MinkDockRenderer
        if style_key == "red_panda":
            from .red_panda import RedPandaDockRenderer

            return RedPandaDockRenderer
        if style_key == "lop_bunny":
            from .lop_bunny import LopBunnyDockRenderer

            return LopBunnyDockRenderer
        if style_key == "custom":
            from .custom import CustomDockRenderer

            return CustomDockRenderer
    except ImportError:
        return None
    return None


def _normalize_style_key(style_key: str) -> str:
    key = (style_key or "").strip()
    if key in VALID_PET_STYLES:
        return key
    return "juhuali_yise"


def get_pet_dock_renderer(
    style_key: str,
    *,
    custom_avatar_path: str = "",
    custom_palette: Sequence[str] = (),
    cached: bool = True,
) -> BasePetDockRenderer:
    """Return the bespoke `BasePetDockRenderer` for `style_key`.

    Falls back safely to `juhuali_yise` or `custom` if `style_key` is unknown
    or its module is unavailable.
    """
    norm = _normalize_style_key(style_key)
    if cached and norm in _DOCK_CACHE:
        renderer = _DOCK_CACHE[norm]
        if norm == "custom":
            renderer.update_custom_accent(custom_avatar_path, custom_palette)
        return renderer

    cls = _load_dock_class(norm)
    if cls is None:
        # Fallback cascade so the UI never crashes if a module is missing.
        for fallback in ("juhuali_yise", "custom", *VALID_PET_STYLES):
            if fallback == norm:
                continue
            fb_cls = _load_dock_class(fallback)
            if fb_cls is not None:
                inst = fb_cls()
                if fallback == "custom":
                    inst.update_custom_accent(custom_avatar_path, custom_palette)
                return inst
        raise RuntimeError(f"No dock renderer module could be loaded for '{style_key}'.")

    inst = cls()
    if norm == "custom":
        inst.update_custom_accent(custom_avatar_path, custom_palette)
    if cached:
        _DOCK_CACHE[norm] = inst
    return inst


def clear_dock_cache() -> None:
    """Clear cached renderer instances (useful for tests/hot-reload)."""
    _DOCK_CACHE.clear()


__all__ = [
    "DOCK_CLASS_NAMES",
    "VALID_PET_STYLES",
    "get_pet_dock_renderer",
    "clear_dock_cache",
    "MAX_RECOMMENDED_CANVAS_W",
    "MAX_RECOMMENDED_CANVAS_H",
    "DEFAULT_ACTION_IDS",
    "DockActionSpec",
    "DEFAULT_ACTION_SPECS",
    "resolve_dock_actions",
    "DockMetrics",
    "DockState",
    "BasePetDockRenderer",
    "qc",
    "mix_color",
    "lighten",
    "darken",
    "relative_luminance",
    "contrast_ink",
    "extract_palette_from_image",
    "build_custom_theme_palette",
    "centered_button_rects",
    "rounded_pill_path",
    "draw_soft_shadow",
    "draw_four_point_sparkle",
    "draw_simple_leaf",
    "draw_cloud_puff",
    "draw_scalloped_bar_path",
    "draw_wood_grain_lines",
    "draw_ribbon_tail",
    "dock_font",
    "draw_dock_icon",
    "draw_progress_ring",
    "draw_clock_mode_layout",
]
