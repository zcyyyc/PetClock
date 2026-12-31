"""Lazy registry for PetClock's 18 bespoke animated exercise alert cards."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QPainter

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
    ExerciseCardSpec,
    ExerciseCardState,
    draw_bokeh_dots,
    draw_pulse_rings,
    draw_sparkle,
    draw_stage_backdrop,
    ping_pong,
    stage_space,
)

_CARD_CACHE: dict[str, BaseExerciseCardRenderer] = {}


class _FallbackExerciseCardRenderer(BaseExerciseCardRenderer):
    """Graceful fallback card if an exercise ID or module is unavailable."""

    spec = ExerciseCardSpec(
        exercise_id="fallback",
        category="下肢循环",
        accent_hex="#10B981",
        accent2_hex="#06B6D4",
        bg_light_hex="#ECFDF5",
        bg_dark_hex="#0F2420",
        ink_light_hex="#0F3D34",
        ink_dark_hex="#D1FAE5",
        title_short="活血放松",
        duration_sec=40,
        stealth=True,
    )

    def paint_stage(
        self,
        painter: QPainter,
        rect: QRectF,
        state: ExerciseCardState,
    ) -> None:
        draw_stage_backdrop(painter, rect, self.spec, state, show_grid=True)
        draw_bokeh_dots(painter, rect, self.spec.accent2(), state.t, alpha=0.20)
        with stage_space(painter, rect):
            cx, cy = 104.0, 58.0
            bob = ping_pong(state.t, 2.8)
            draw_pulse_rings(
                painter,
                QPointF(cx, cy),
                12.0,
                42.0,
                3,
                self.spec.accent(),
                state.t,
                period=2.4,
            )
            draw_sparkle(
                painter,
                QPointF(cx, cy - bob * 3.0),
                14.0 + bob * 3.0,
                self.spec.accent(),
            )
            draw_sparkle(
                painter,
                QPointF(cx + 26.0, cy - 18.0),
                6.5,
                self.spec.accent2(),
                alpha=0.85,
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
    """Return the bespoke `BaseExerciseCardRenderer` for `exercise_id`.

    Falls back gracefully to a calm animated pulse card if `exercise_id` is
    unknown or its category module cannot be imported.
    """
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
    """Load and return all available bespoke renderers keyed by `exercise_id`."""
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
    """Clear cached card renderer instances (useful for tests/hot-reload)."""
    _CARD_CACHE.clear()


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
    "get_exercise_card_renderer",
    "all_exercise_card_renderers",
    "clear_card_cache",
]
