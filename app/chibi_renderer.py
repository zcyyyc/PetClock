"""60 FPS Spring-Damper Live2D Animator & Particle Engine for Roco Kingdom 异色菊花梨.

Features:
- 9 independently articulated official transparent layers (body, crown_base, twin golden
  stamen antennae, left/right arms, left/right feet, official eyes & mouth)
- Second-order damped spring physics (SpringValue) for buttery-smooth organic state
  transitions, juicy landing squashes, and whip-like secondary motion on the antennae
- 15+ rich living poses & facial expressions (including official lore bumblebee visit,
  sneeze petal burst, yawn stretch, cartwheel pear roll, musical humming, petting bliss,
  dizzy spiral eyes, burrow peek, grabbed flail, and iconic teary cry!)
- Lightweight 2D particle emitter (blossom petals, hearts, musical notes, stars, dust puffs)
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QMovie,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTransform,
)

from .chibi_exercise_choreo import (
    ChibiExerciseTarget,
    FaceMode,
    LimbPose,
    compute_chibi_exercise_pose,
    eye_track_screen_normalized,
)
from .live25d_engine import Live25DMeshEngine, Live25DParams
from .models import get_app_root
from .pets import (
    AnimalRenderState,
    VALID_PET_STYLES,
    VECTOR_ANIMAL_STYLES,
    get_animal_rig,
    get_pet_spec,
)

PetPose = Literal[
    "idle",
    "walk",
    "joy_hop",
    "roll_tumble",
    "sneeze",
    "yawn_stretch",
    "flower_shake",
    "sing_hum",
    "bee_visit",
    "burrow_peek",
    "petting_bliss",
    "dizzy_spin",
    "grabbed",
    "happy",
    "urgent_wait",
    "remind_stand",
    "cry_pout",
    "break_relax",
    "memo_alert",
    "sleepy",
    "exercise",
    # Shiba signature actions
    "shiba_tail_chase",
    "shiba_dig_bone",
    "shiba_airplane_ears",
    "shiba_cheek_squish",
    # Capybara signature actions
    "capy_onsen_soak",
    "capy_orange_stack",
    "capy_munch_leaf",
    "capy_bird_perch",
    # Mink signature actions
    "mink_noodle_stretch",
    "mink_war_dance",
    "mink_scarf_peek",
    "mink_gem_hoard",
    # Red panda signature actions
    "panda_scare_pose",
    "panda_tail_hug",
    "panda_apple_munch",
    "panda_leaf_roll",
    # Lop bunny signature actions
    "bunny_carrot_munch",
    "bunny_binky_jump",
    "bunny_ear_groom",
    "bunny_loaf_melt",
]
PetStyle = Literal[
    "juhuali_yise",
    "juhuali_normal",
    "shiba",
    "capybara",
    "mink",
    "red_panda",
    "lop_bunny",
    "custom",
]
ParticleKind = Literal["petal", "heart", "note", "star", "dust", "pollen"]

BASE_W = 260.0
BASE_H = 264.0
RIG_SRC_SIZE = 993.0

# Exact joint pivots in 993x993 official artwork coordinate space
PIVOT_BODY = (496.0, 940.0)
PIVOT_CENTER = (496.0, 640.0)
PIVOT_CROWN = (505.0, 385.0)
PIVOT_STAMEN = (590.0, 252.0)
PIVOT_L_ARM = (264.0, 608.0)
PIVOT_R_ARM = (604.0, 676.0)
PIVOT_L_FOOT = (204.0, 818.0)
PIVOT_R_FOOT = (484.0, 862.0)
PIVOT_MOUTH = (434.0, 582.0)


class SpringValue:
    """Second-order damped harmonic oscillator for organic Disney/Live2D motion."""

    __slots__ = ("value", "velocity", "stiffness", "damping")

    def __init__(self, initial: float = 0.0, stiffness: float = 160.0, damping: float = 16.0) -> None:
        self.value = initial
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def step(self, target: float, dt: float) -> float:
        # Clamp dt for numerical stability even on momentary OS hiccups
        dt = min(0.04, max(0.001, dt))
        accel = self.stiffness * (target - self.value) - self.damping * self.velocity
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return self.value

    def step_tuned(
        self, target: float, dt: float, stiffness: float, damping: float
    ) -> float:
        """Step oscillator with temporary stiffness/damping (e.g. silky exercise glide)."""
        dt = min(0.04, max(0.001, dt))
        accel = stiffness * (target - self.value) - damping * self.velocity
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return self.value

    def kick(self, impulse: float) -> None:
        self.velocity += impulse


@dataclass
class Particle:
    kind: ParticleKind
    x: float
    y: float
    vx: float
    vy: float
    age: float
    lifetime: float
    size: float
    rot: float
    vrot: float
    color: QColor
    gravity: float = 42.0


@dataclass
class RigBundle:
    body: QPixmap
    crown: QPixmap
    stamen: QPixmap
    left_arm: QPixmap
    right_arm: QPixmap
    left_foot: QPixmap
    right_foot: QPixmap
    eyes_happy: QPixmap
    mouth_happy: QPixmap


def _wrap_angle_diff(target: float, current: float) -> float:
    """Return shortest signed angular delta from `current` to `target` in [-180, 180)."""
    return ((target - current + 180.0) % 360.0) - 180.0


def _pen(color: QColor, width: float = 2.0) -> QPen:
    return QPen(
        color,
        width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


class ChibiRenderer:
    """60 FPS Spring-Physics Live2D animator + particle engine for 异色菊花梨."""

    def __init__(self) -> None:
        self._style: PetStyle = "juhuali_yise"
        self._custom_path: str = ""
        self._custom_mtime_ns: int = -1
        self._custom_version: int = 0
        self._custom_pixmap: QPixmap | None = None
        self._custom_movie: QMovie | None = None
        self._custom_config: dict[str, Any] = {
            "avatar_style": "sticker",
            "jelly_strength": 1.0,
            "enable_3d_tilt": True,
            "auto_palette": True,
            "palette": [],
        }
        self._custom_palette: list[QColor] = []
        self._rig_cache: dict[str, RigBundle] = {}
        self._mipmap_cache: dict[tuple[int, int], QPixmap] = {}

        # Real-time damped spring bones (smoothly blend EVERY pose change!)
        self.s_bob_y = SpringValue(0.0, stiffness=210.0, damping=18.0)
        self.s_body_dx = SpringValue(0.0, stiffness=210.0, damping=19.0)
        self.s_tilt = SpringValue(0.0, stiffness=150.0, damping=15.0)
        self.s_shear_x = SpringValue(0.0, stiffness=205.0, damping=19.0)
        self.s_sx = SpringValue(1.0, stiffness=240.0, damping=17.0)
        self.s_sy = SpringValue(1.0, stiffness=240.0, damping=17.0)
        self.s_arm_l = SpringValue(0.0, stiffness=190.0, damping=15.0)
        self.s_arm_r = SpringValue(0.0, stiffness=190.0, damping=15.0)
        self.s_foot_l = SpringValue(0.0, stiffness=210.0, damping=16.0)
        self.s_foot_r = SpringValue(0.0, stiffness=210.0, damping=16.0)
        # Per-limb 2.5D translation & scale channels (neutral 0.0 / 1.0 outside exercise)
        self.s_arm_l_dx = SpringValue(0.0, stiffness=215.0, damping=19.2)
        self.s_arm_l_dy = SpringValue(0.0, stiffness=215.0, damping=19.2)
        self.s_arm_l_sx = SpringValue(1.0, stiffness=215.0, damping=19.2)
        self.s_arm_l_sy = SpringValue(1.0, stiffness=215.0, damping=19.2)
        self.s_arm_r_dx = SpringValue(0.0, stiffness=215.0, damping=19.2)
        self.s_arm_r_dy = SpringValue(0.0, stiffness=215.0, damping=19.2)
        self.s_arm_r_sx = SpringValue(1.0, stiffness=215.0, damping=19.2)
        self.s_arm_r_sy = SpringValue(1.0, stiffness=215.0, damping=19.2)
        self.s_foot_l_dx = SpringValue(0.0, stiffness=220.0, damping=19.5)
        self.s_foot_l_dy = SpringValue(0.0, stiffness=220.0, damping=19.5)
        self.s_foot_l_sx = SpringValue(1.0, stiffness=220.0, damping=19.5)
        self.s_foot_l_sy = SpringValue(1.0, stiffness=220.0, damping=19.5)
        self.s_foot_r_dx = SpringValue(0.0, stiffness=220.0, damping=19.5)
        self.s_foot_r_dy = SpringValue(0.0, stiffness=220.0, damping=19.5)
        self.s_foot_r_sx = SpringValue(1.0, stiffness=220.0, damping=19.5)
        self.s_foot_r_sy = SpringValue(1.0, stiffness=220.0, damping=19.5)
        # Crown & golden antennae have looser, springier damping for delicious follow-through!
        self.s_crown_deg = SpringValue(0.0, stiffness=110.0, damping=10.5)
        self.s_crown_dx = SpringValue(0.0, stiffness=140.0, damping=12.0)
        self.s_crown_dy = SpringValue(0.0, stiffness=140.0, damping=12.0)
        self.s_crown_sc = SpringValue(1.0, stiffness=130.0, damping=12.0)
        self.s_stamen_deg = SpringValue(0.0, stiffness=88.0, damping=7.2)
        self.s_stamen_sc = SpringValue(1.0, stiffness=110.0, damping=9.0)
        self.s_face_dx = SpringValue(0.0, stiffness=220.0, damping=19.8)
        self.s_face_dy = SpringValue(0.0, stiffness=220.0, damping=19.8)
        self.s_mouth_y = SpringValue(1.0, stiffness=240.0, damping=18.0)
        # Smooth organic gaze & rosy blush springs for expressive exercise choreography
        self.s_gaze_x = SpringValue(0.0, stiffness=115.0, damping=17.5)
        self.s_gaze_y = SpringValue(0.0, stiffness=115.0, damping=17.5)
        self.s_blush = SpringValue(0.0, stiffness=72.0, damping=14.0)
        # Dedicated 2.5D Live Mesh springs for custom photo avatars (follow-through, gaze tilt & jelly poke!)
        self.s_custom_sway = SpringValue(0.0, stiffness=96.0, damping=8.2)
        self.s_custom_nod = SpringValue(0.0, stiffness=125.0, damping=10.8)
        self.s_custom_yaw = SpringValue(0.0, stiffness=110.0, damping=14.5)
        self.s_custom_pitch = SpringValue(0.0, stiffness=110.0, damping=14.5)
        self.s_poke_amp = SpringValue(0.0, stiffness=170.0, damping=7.2)
        self._poke_uv: tuple[float, float] = (0.5, 0.55)
        self._poke_t: float = 0.0

        self._particles: list[Particle] = []
        self._emit_accum: float = 0.0
        self._last_t: float = -1.0
        self._sneeze_burst_done: bool = False
        # Continuity memory for multi-step exercise transitions (e.g. left -> center -> right)
        self._ex_last_anim: str = ""
        self._ex_last_phase: str = ""
        self._ex_last_dir: float = 0.0
        self._ex_target_blush: float = 0.0
        self._ex_breath_puff: float = 0.0
        self._ex_breath_phase: float = 0.0
        # Secondary wave follow-through delay line (Crown +55ms, Stamen +95ms!)
        self._ex_wave_hist: deque[tuple[float, float, float, float, float, float, float]] = deque()
        # Smooth oval <-> infinity morph & flight-history comet trail for ex_eye_track
        self._ex_eye_morph: float = 0.0
        self._ex_orb_trail: deque[tuple[float, float]] = deque(maxlen=15)
        self._ex_last_orb_t: float = -1.0
        # Smooth transition state for shared / non-exercise poses (sprite pets & Juhuali)
        self._last_non_ex_pose: str = ""
        self._pose_blend_elapsed: float = 0.44
        self._pose_blend_dur: float = 0.44
        self._s_roll_deg: float = 0.0
        self._s_aura_alpha: float = 0.0
        self._last_aura_pose: str = "happy"
        self._s_z_alpha: float = 0.0
        self._s_z_color: tuple[float, float, float] = (56.0, 189.0, 248.0)
        # Juhuali eyelid-blink transition state (non-exercise only)
        self._face_shown_mode: FaceMode = "happy"
        self._face_pending_mode: FaceMode | None = None
        self._face_blink_t: float = -1.0
        self._face_blink_dur: float = 0.16
        self._face_blink_val: float = 0.0

    def set_style(
        self,
        style: str,
        custom_path: str = "",
        custom_config: dict[str, Any] | None = None,
    ) -> None:
        if style in VALID_PET_STYLES:
            self._style = style  # type: ignore[assignment]
        else:
            self._style = "juhuali_yise"

        if custom_config is not None:
            self.set_custom_config(custom_config)

        if self._style == "custom":
            if not self.set_custom_skin(custom_path):
                self._style = "juhuali_yise"
                self._load_rig(self._style)
        elif self._style in ("juhuali_yise", "juhuali_normal"):
            self._load_rig(self._style)

    def set_custom_config(self, config: dict[str, Any]) -> None:
        """Update live 2.5D style, jelly strength, 3D tilt, and color-matched particle palette."""
        merged = dict(self._custom_config)
        merged.update(config)
        self._custom_config = merged
        cols: list[QColor] = []
        raw_pal = merged.get("palette") or []
        if isinstance(raw_pal, list):
            for hx in raw_pal:
                if isinstance(hx, str):
                    c = QColor(hx)
                    if c.isValid():
                        cols.append(c)
        self._custom_palette = cols[:3]

    def set_custom_qimage(
        self,
        img: QImage | QPixmap,
        custom_config: dict[str, Any] | None = None,
    ) -> None:
        """Load an in-memory draft QImage/QPixmap directly (used by Custom Avatar Studio live preview)."""
        if custom_config is not None:
            self.set_custom_config(custom_config)
        if self._custom_movie is not None:
            self._custom_movie.stop()
            self._custom_movie = None
        self._custom_path = "__in_memory__"
        self._custom_mtime_ns = -1
        self._custom_version += 1
        self._custom_pixmap = img if isinstance(img, QPixmap) else QPixmap.fromImage(img)
        self._style = "custom"

    def _load_rig(self, style_key: str) -> RigBundle | None:
        folder_name = "rig_normal" if style_key == "juhuali_normal" else "rig_yise"
        if folder_name in self._rig_cache:
            return self._rig_cache[folder_name]
        rig_dir = get_app_root() / "assets" / "juhuali" / folder_name
        if not (rig_dir / "body_clean.png").exists():
            return None
        crown_path = (
            rig_dir / "crown_base.png"
            if (rig_dir / "crown_base.png").exists()
            else rig_dir / "crown.png"
        )
        stamen_path = rig_dir / "stamen.png"
        stamen_pix = QPixmap(str(stamen_path)) if stamen_path.exists() else QPixmap()
        bundle = RigBundle(
            body=QPixmap(str(rig_dir / "body_clean.png")),
            crown=QPixmap(str(crown_path)),
            stamen=stamen_pix,
            left_arm=QPixmap(str(rig_dir / "left_arm.png")),
            right_arm=QPixmap(str(rig_dir / "right_arm.png")),
            left_foot=QPixmap(str(rig_dir / "left_foot.png")),
            right_foot=QPixmap(str(rig_dir / "right_foot.png")),
            eyes_happy=QPixmap(str(rig_dir / "eyes_happy.png")),
            mouth_happy=QPixmap(str(rig_dir / "mouth_happy.png")),
        )
        self._rig_cache[folder_name] = bundle
        return bundle

    def set_custom_skin(self, path: str, force_reload: bool = False) -> bool:
        path = (path or "").strip()
        p = Path(path) if path else None
        if not p or not p.exists():
            self._custom_path = ""
            self._custom_mtime_ns = -1
            if self._custom_movie is not None:
                self._custom_movie.stop()
                self._custom_movie = None
            self._custom_pixmap = None
            return False

        try:
            mtime_ns = p.stat().st_mtime_ns
        except OSError:
            mtime_ns = 0

        if (
            not force_reload
            and path == self._custom_path
            and mtime_ns == self._custom_mtime_ns
            and (self._custom_pixmap is not None or self._custom_movie is not None)
        ):
            return True

        self._custom_path = path
        self._custom_mtime_ns = mtime_ns
        self._custom_version += 1
        if self._custom_movie is not None:
            self._custom_movie.stop()
            self._custom_movie = None
        self._custom_pixmap = None

        ext = p.suffix.lower()
        if ext in (".gif", ".webp"):
            movie = QMovie(path)
            if movie.isValid() and (ext == ".gif" or movie.frameCount() > 1):
                movie.start()
                self._custom_movie = movie
                return True

        pix = QPixmap(path)
        if not pix.isNull():
            self._custom_pixmap = pix
            return True
        return False

    def _get_crisp(self, pix: QPixmap, target_px: int) -> QPixmap:
        bucket = max(128, ((target_px + 31) // 32) * 32)
        key = (pix.cacheKey(), bucket)
        cached = self._mipmap_cache.get(key)
        if cached is not None:
            return cached
        cur = pix
        while cur.width() > bucket * 2:
            cur = cur.scaled(
                cur.width() // 2,
                cur.height() // 2,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        cur = cur.scaled(
            bucket,
            bucket,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        if len(self._mipmap_cache) > 56:
            self._mipmap_cache.clear()
        self._mipmap_cache[key] = cur
        return cur

    # ------------------------------------------------------------------
    # External Physics Impulses & Particle Bursts (called by Pet AI!)
    # ------------------------------------------------------------------
    def trigger_landing_squash(self, strength: float = 1.0) -> None:
        if self._style in VECTOR_ANIMAL_STYLES:
            self.s_sx.kick(0.19 * strength)
            self.s_sy.kick(-0.22 * strength)
            self.s_custom_nod.kick(-0.18 * strength)
            self.s_custom_sway.kick(random.choice([-1.0, 1.0]) * 0.11 * strength)
            self.emit_burst("dust", 130.0, 240.0, count=4)
            return
        self.s_sx.kick(1.45 * strength)
        self.s_sy.kick(-1.7 * strength)
        self.s_crown_dy.kick(130.0 * strength)
        self.s_stamen_deg.kick(random.choice([-1, 1]) * 150.0 * strength)
        self.s_custom_nod.kick(-1.1 * strength)
        self.s_custom_sway.kick(random.choice([-1.0, 1.0]) * 0.70 * strength)
        self.emit_burst("dust", 130.0, 240.0, count=4)

    def trigger_pat_impulse(self) -> None:
        if self._style in VECTOR_ANIMAL_STYLES:
            self.s_bob_y.kick(-135.0)
            self.s_sx.kick(-0.18)
            self.s_sy.kick(0.22)
            self.s_custom_nod.kick(0.18)
            self.s_custom_sway.kick(random.choice([-1.0, 1.0]) * 0.16)
            self.emit_burst("petal", 132.0, 96.0, count=5)
            self.emit_burst("heart", 130.0, 74.0, count=2)
            return
        self.s_bob_y.kick(-195.0)
        self.s_sx.kick(-1.2)
        self.s_sy.kick(1.5)
        self.s_arm_l.kick(-210.0)
        self.s_arm_r.kick(210.0)
        self.s_crown_deg.kick(random.choice([-1, 1]) * 115.0)
        self.s_stamen_deg.kick(random.choice([-1, 1]) * 215.0)
        self.s_custom_nod.kick(1.2)
        self.s_custom_sway.kick(random.choice([-1.0, 1.0]) * 1.1)
        self.emit_burst("petal", 132.0, 96.0, count=5)
        self.emit_burst("heart", 130.0, 74.0, count=2)

    def trigger_poke_jiggle(
        self, u: float, v: float, strength: float = 1.0
    ) -> None:
        """Trigger a localized radial jelly ripple at normalized (u, v) on 2.5D avatars & pets."""
        u_c = max(0.08, min(0.92, float(u)))
        v_c = max(0.08, min(0.92, float(v)))
        jelly = (
            0.24
            if self._style in VECTOR_ANIMAL_STYLES
            else max(0.0, min(1.5, float(self._custom_config.get("jelly_strength", 1.0))))
        )
        if jelly <= 0.01:
            return
        self._poke_uv = (u_c, v_c)
        self._poke_t = 0.0
        amp = max(0.2, min(1.6, strength)) * jelly
        self.s_poke_amp.value = min(1.35, self.s_poke_amp.value + 0.52 * amp)
        self.s_poke_amp.kick(2.6 * amp)
        # Directional secondary bend away from poked side
        side = -1.0 if u_c > 0.5 else 1.0
        self.s_custom_sway.kick(side * 1.15 * amp)
        self.s_custom_nod.kick(-0.75 * amp)

    def trigger_exercise_beat_kick(
        self, anim_id: str, step_phase: str, strong: bool = False
    ) -> None:
        """Crisp tactile velocity impulse on exercise step transitions for beat sync."""
        if anim_id == "ex_eye_track" and step_phase == "close":
            scale = 0.35
        elif anim_id == "ex_belly_breath":
            scale = 0.50 if strong else 0.36
        else:
            scale = 1.45 if strong else 0.90

        is_plush = self._style in VECTOR_ANIMAL_STYLES
        plush_s = 0.22 if is_plush else 1.0
        tilt_s = 0.45 if is_plush else 1.0

        phase = (step_phase or "").strip().lower()
        if phase in ("up", "open", "inhale", "hold"):
            self.s_bob_y.kick(-30.0 * scale)
            self.s_sy.kick(0.26 * scale * plush_s)
            self.s_sx.kick(-0.20 * scale * plush_s)
            self.s_crown_dy.kick(-26.0 * scale)
            self.s_crown_sc.kick(0.16 * scale)
            self.s_stamen_deg.kick(random.choice([-1.0, 1.0]) * 58.0 * scale)
            self.s_custom_nod.kick(0.45 * scale * plush_s)
        elif phase in ("down", "close", "exhale", "release", "relax"):
            self.s_bob_y.kick(26.0 * scale)
            self.s_sy.kick(-0.24 * scale * plush_s)
            self.s_sx.kick(0.20 * scale * plush_s)
            self.s_crown_dy.kick(28.0 * scale)
            self.s_stamen_deg.kick(random.choice([-1.0, 1.0]) * 52.0 * scale)
            self.s_custom_nod.kick(-0.45 * scale * plush_s)
        elif phase in ("left", "right"):
            sgn = -1.0 if phase == "left" else 1.0
            self.s_bob_y.kick(-24.0 * scale)
            self.s_sy.kick(0.20 * scale * plush_s)
            self.s_sx.kick(-0.15 * scale * plush_s)
            self.s_tilt.kick(sgn * 16.0 * scale * tilt_s)
            self.s_crown_deg.kick(sgn * 18.0 * scale)
            self.s_crown_dy.kick(-22.0 * scale)
            self.s_stamen_deg.kick(sgn * 65.0 * scale)
            self.s_custom_sway.kick(sgn * 0.55 * scale * plush_s)
        else:
            sgn = (
                1.0
                if phase == "circle_cw"
                else (-1.0 if phase == "circle_ccw" else random.choice([-1.0, 1.0]))
            )
            self.s_bob_y.kick(-26.0 * scale)
            self.s_sy.kick(0.22 * scale * plush_s)
            self.s_sx.kick(-0.16 * scale * plush_s)
            self.s_crown_dy.kick(-22.0 * scale)
            self.s_crown_deg.kick(sgn * 16.0 * scale)
            self.s_stamen_deg.kick(sgn * 60.0 * scale)
            self.s_custom_sway.kick(sgn * 0.45 * scale * plush_s)

    def emit_burst(self, kind: ParticleKind, cx: float, cy: float, count: int = 5) -> None:
        is_normal = self._style == "juhuali_normal"
        use_custom_pal = (
            self._style == "custom"
            and bool(self._custom_config.get("auto_palette", True))
            and len(self._custom_palette) >= 2
        )
        if use_custom_pal:
            petal_cols = list(self._custom_palette)
            star_cols = [QColor("#FACC15"), QColor("#38BDF8"), QColor("#A3E635")]
        elif self._style in VECTOR_ANIMAL_STYLES:
            petal_cols = [QColor(hx) for hx in get_pet_spec(self._style).particle_palette]
            star_cols = list(petal_cols)
        else:
            petal_cols = (
                [QColor("#FFC978"), QColor("#FFE89A"), QColor("#F09362")]
                if is_normal
                else [QColor("#F8FCFF"), QColor("#A6E4F4"), QColor("#FCE36E")]
            )
            star_cols = [QColor("#FACC15"), QColor("#38BDF8"), QColor("#A3E635")]
        for _ in range(count):
            if len(self._particles) >= 48:
                self._particles.pop(0)
            if kind == "petal":
                ang = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
                spd = random.uniform(35.0, 95.0)
                self._particles.append(
                    Particle(
                        kind="petal",
                        x=cx + random.uniform(-22, 22),
                        y=cy + random.uniform(-12, 12),
                        vx=math.cos(ang) * spd,
                        vy=math.sin(ang) * spd - 15.0,
                        age=0.0,
                        lifetime=random.uniform(1.1, 1.9),
                        size=random.uniform(5.2, 7.6),
                        rot=random.uniform(0, 360),
                        vrot=random.uniform(-220, 220),
                        color=random.choice(petal_cols),
                        gravity=55.0,
                    )
                )
            elif kind == "heart":
                self._particles.append(
                    Particle(
                        kind="heart",
                        x=cx + random.uniform(-26, 26),
                        y=cy + random.uniform(-8, 12),
                        vx=random.uniform(-14.0, 14.0),
                        vy=random.uniform(-48.0, -28.0),
                        age=0.0,
                        lifetime=random.uniform(1.0, 1.5),
                        size=random.uniform(6.0, 8.5),
                        rot=random.uniform(-18, 18),
                        vrot=random.uniform(-25, 25),
                        color=random.choice([QColor("#FB7185"), QColor("#F472B6"), QColor("#FDA4AF")]),
                        gravity=-8.0,
                    )
                )
            elif kind == "note":
                self._particles.append(
                    Particle(
                        kind="note",
                        x=cx + random.uniform(-18, 28),
                        y=cy + random.uniform(-10, 8),
                        vx=random.uniform(8.0, 24.0),
                        vy=random.uniform(-44.0, -28.0),
                        age=0.0,
                        lifetime=random.uniform(1.2, 1.7),
                        size=random.uniform(7.5, 9.5),
                        rot=random.uniform(-12, 12),
                        vrot=random.uniform(-18, 18),
                        color=random.choice([QColor("#38BDF8"), QColor("#34D399"), QColor("#F59E0B")]),
                        gravity=-4.0,
                    )
                )
            elif kind == "star":
                ang = random.uniform(0, math.pi * 2)
                spd = random.uniform(25.0, 75.0)
                self._particles.append(
                    Particle(
                        kind="star",
                        x=cx + random.uniform(-18, 18),
                        y=cy + random.uniform(-18, 18),
                        vx=math.cos(ang) * spd,
                        vy=math.sin(ang) * spd - 20.0,
                        age=0.0,
                        lifetime=random.uniform(0.7, 1.2),
                        size=random.uniform(5.5, 8.5),
                        rot=0.0,
                        vrot=random.uniform(-120, 120),
                        color=random.choice(star_cols),
                        gravity=18.0,
                    )
                )
            elif kind == "pollen":
                ang = random.uniform(0, math.pi * 2)
                spd = random.uniform(22.0, 62.0)
                self._particles.append(
                    Particle(
                        kind="pollen",
                        x=cx + random.uniform(-24, 24),
                        y=cy + random.uniform(-14, 14),
                        vx=math.cos(ang) * spd,
                        vy=math.sin(ang) * spd - 10.0,
                        age=0.0,
                        lifetime=random.uniform(0.8, 1.4),
                        size=random.uniform(2.5, 4.4),
                        rot=0.0,
                        vrot=0.0,
                        color=random.choice([QColor("#FDE047"), QColor("#BAE6FD"), QColor("#FFFFFF")]),
                        gravity=24.0,
                    )
                )
            elif kind == "dust":
                side = random.choice([-1.0, 1.0])
                self._particles.append(
                    Particle(
                        kind="dust",
                        x=cx + side * random.uniform(12, 28),
                        y=cy + random.uniform(-4, 4),
                        vx=side * random.uniform(18.0, 42.0),
                        vy=random.uniform(-22.0, -8.0),
                        age=0.0,
                        lifetime=random.uniform(0.35, 0.6),
                        size=random.uniform(4.5, 7.5),
                        rot=0.0,
                        vrot=0.0,
                        color=QColor(210, 224, 200, 180),
                        gravity=12.0,
                    )
                )

    def _step_particles(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self._particles:
            p.age += dt
            if p.age >= p.lifetime:
                continue
            p.vy += p.gravity * dt
            # Gentle horizontal flutter for petals & hearts
            if p.kind in ("petal", "heart"):
                p.vx += math.sin(p.age * 5.0 + p.rot) * 18.0 * dt
            p.vx *= max(0.0, 1.0 - 1.2 * dt)
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rot += p.vrot * dt
            alive.append(p)
        self._particles = alive

    def snap_springs_for_snapshot(self) -> None:
        """Reset spring history so static single-frame snapshots render cleanly at target pose."""
        self._last_t = -1.0
        self._ex_last_anim = ""
        self._ex_last_phase = ""
        self._ex_last_dir = 0.0
        self._ex_breath_puff = 0.0
        self._ex_breath_phase = 0.0
        self._ex_wave_hist.clear()
        self._ex_orb_trail.clear()
        self._ex_last_orb_t = -1.0
        self._last_non_ex_pose = ""
        self._pose_blend_elapsed = self._pose_blend_dur
        self._s_roll_deg = 0.0
        self._s_aura_alpha = 0.0
        self._s_z_alpha = 0.0
        self._face_pending_mode = None
        self._face_blink_t = -1.0
        self._face_blink_val = 0.0
        for sp in (
            self.s_custom_sway,
            self.s_custom_nod,
            self.s_custom_yaw,
            self.s_custom_pitch,
            self.s_poke_amp,
        ):
            sp.value = 0.0
            sp.velocity = 0.0

    # ------------------------------------------------------------------
    # Main Render Frame (60 FPS)
    # ------------------------------------------------------------------
    def render(
        self,
        painter: QPainter,
        rect: QRectF,
        pose: PetPose = "idle",
        t: float = 0.0,
        blink: float = 0.0,
        pat_bounce: float = 0.0,
        progress: float = 0.0,
        facing_right: bool = False,
        gaze_x: float = 0.0,
        gaze_y: float = 0.0,
        drag_swing: float = 0.0,
        burrow_depth: float = 0.0,
        curious_eyes: bool = False,
        action_progress: float = 0.0,  # 0..1 normalized progress for scripted actions (sneeze/roll/yawn/bee)
        hop_arc: float = 0.0,  # 0..1 ballistic hop arc height during walk
        hop_phase: float = 0.0,  # 0..1 cycle inside a single hop (crouch -> air -> land)
        rest_nest_depth: float = 1.0,  # 0..1 snuggle depth into earth nest & leaf blanket during break_relax
        exercise_anim_id: str = "",  # Active seated exercise choreography ID
        exercise_step_phase: str = "",  # Current rhythm phase (up/down/left/right/inhale/...)
        exercise_step_progress: float = 0.0,  # 0..1 normalized progress inside current exercise step
        exercise_paused: bool = False,
        exercise_suppress_orb: bool = False,
        exercise_suppress_ring: bool = False,
        exercise_frozen: bool = False,
        use_live_gpu: bool = True,
    ) -> None:
        # Compute dt and step springs + particles
        if self._last_t < 0.0:
            dt = 0.016
            snap_immediate = True
        else:
            dt = max(0.001, min(0.05, t - self._last_t))
            snap_immediate = False
        self._last_t = t

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        scale = min(rect.width() / BASE_W, rect.height() / BASE_H)
        ox = rect.x() + (rect.width() - BASE_W * scale) * 0.5
        oy = rect.y() + (rect.height() - BASE_H * scale) * 0.5
        painter.translate(ox, oy)
        painter.scale(scale, scale)

        is_custom_active = self._style == "custom" and (
            self._custom_pixmap is not None or self._custom_movie is not None
        )
        animal = (
            get_animal_rig(self._style)
            if (not is_custom_active and self._style in VECTOR_ANIMAL_STYLES)
            else None
        )
        rig = (
            None
            if (is_custom_active or animal is not None)
            else self._load_rig(self._style)
        )
        if not is_custom_active and animal is None and rig is None:
            painter.restore()
            return

        dpr = max(1.0, painter.device().devicePixelRatioF() if painter.device() else 1.0)
        part_px = max(256, int(round(224.0 * scale * dpr * 1.25)))

        is_exercise = pose == "exercise" or exercise_anim_id.startswith("ex_")

        # --------------------------------------------------------------
        # 1. Target Bone Pose Calculation (Rich Organic Kinematics!)
        # --------------------------------------------------------------
        t_bob = 0.0
        t_body_dx = 0.0
        t_tilt = 0.0
        t_shear_x = 0.0
        roll_deg = 0.0
        t_sx, t_sy = 1.0, 1.0
        t_arm_l, t_arm_r = 0.0, 0.0
        t_arm_l_dx = t_arm_l_dy = 0.0
        t_arm_l_sx = t_arm_l_sy = 1.0
        t_arm_r_dx = t_arm_r_dy = 0.0
        t_arm_r_sx = t_arm_r_sy = 1.0
        t_foot_l, t_foot_r = 0.0, 0.0
        t_foot_l_dx = t_foot_l_dy = 0.0
        t_foot_l_sx = t_foot_l_sy = 1.0
        t_foot_r_dx = t_foot_r_dy = 0.0
        t_foot_r_sx = t_foot_r_sy = 1.0
        t_crown_deg, t_crown_dx, t_crown_dy, t_crown_sc = 0.0, 0.0, 0.0, 1.0
        t_stamen_deg, t_stamen_sc = 0.0, 1.0
        t_face_dx, t_face_dy = 0.0, 0.0
        t_mouth_y = 1.0
        face_mode: FaceMode = "happy"
        emotion_badge: Literal["none", "excl", "quest", "sweat"] = "none"
        bee_pos: tuple[float, float, float] | None = None

        if pose != "sneeze":
            self._sneeze_burst_done = False
        if not is_exercise:
            self._ex_breath_puff = 0.0
            self._ex_breath_phase = 0.0
            t_blush = 0.0
        else:
            t_blush = 0.15

        override = (
            animal.compute_pose_targets(
                pose,
                max(0.0, min(1.0, action_progress)),
                t,
                dt,
                gaze_x,
                gaze_y,
                snap_immediate,
                self.emit_burst,
            )
            if animal is not None
            else None
        )

        if override is not None:
            t_bob = override.bob_y
            t_body_dx = override.body_dx
            t_tilt = override.tilt
            t_shear_x = override.shear_x
            roll_deg = override.roll_deg
            t_sx = override.sx
            t_sy = override.sy
            t_arm_l = override.arm_l
            t_arm_r = override.arm_r
            t_foot_l = override.foot_l
            t_foot_r = override.foot_r
            t_crown_deg = override.crown_deg
            t_crown_dx = override.crown_dx
            t_crown_dy = override.crown_dy
            t_crown_sc = override.crown_sc
            t_stamen_deg = override.stamen_deg
            t_stamen_sc = override.stamen_sc
            t_face_dx = override.face_dx
            t_face_dy = override.face_dy
            t_mouth_y = override.mouth_y
            face_mode = override.face_mode  # type: ignore[assignment]
            t_blush = override.blush
            emotion_badge = override.emotion_badge
            if override.gaze_override is not None:
                gaze_x, gaze_y = override.gaze_override
        elif pose == "walk":
            # Pixar-style anticipation crouch -> ballistic parabolic leap -> squishy landing!
            hp = max(0.0, min(1.0, hop_phase))
            if hp < 0.20:
                # Anticipation crouch that rises smoothly and eases back to neutral at takeoff
                cp = hp / 0.20
                c = self._smoother(cp / 0.72) * (1.0 - self._smoother((cp - 0.72) / 0.28))
                t_bob = c * 5.0
                t_sx = 1.0 + c * 0.09
                t_sy = 1.0 - c * 0.10
                t_tilt = -6.0 * c
                t_shear_x = -0.025 * c
                t_arm_l = 16.0 * c
                t_arm_r = -14.0 * c
                t_arm_l_dy = 4.0 * c
                t_arm_r_dy = 4.0 * c
                t_foot_l_dy = 2.0 * c
                t_foot_r_dy = 2.0 * c
                t_crown_dy = 7.0 * c
                t_crown_sc = 1.0 + 0.03 * c
                t_face_dy = 4.0 * c
                t_stamen_deg = -12.0 * c
            elif hp < 0.82:
                # Airborne ballistic arc with zero-value boundaries for C1 continuity
                air = (hp - 0.20) / 0.62
                arc = math.sin(air * math.pi)
                stride = math.sin(air * math.pi * 2.0)
                t_bob = -arc * 26.0
                t_sx = 1.0 - arc * 0.075
                t_sy = 1.0 + arc * 0.095
                t_tilt = arc * (0.5 - air) * 18.0
                t_shear_x = arc * (0.5 - air) * 0.055
                t_arm_l = -26.0 * arc + stride * 14.0 * arc
                t_arm_r = 24.0 * arc - stride * 14.0 * arc
                t_arm_l_dy = -8.0 * arc - stride * 4.5 * arc
                t_arm_r_dy = -8.0 * arc + stride * 4.5 * arc
                t_arm_l_dx = -stride * 4.0 * arc
                t_arm_r_dx = stride * 4.0 * arc
                t_foot_l = stride * 30.0 * arc
                t_foot_r = -stride * 28.0 * arc
                t_foot_l_dx = stride * 7.5 * arc
                t_foot_r_dx = -stride * 7.5 * arc
                t_foot_l_dy = -max(0.0, stride) * 10.0 * arc
                t_foot_r_dy = -max(0.0, -stride) * 10.0 * arc
                t_crown_deg = arc * (air - 0.4) * 18.0
                t_crown_dx = -arc * (0.5 - air) * 6.0
                t_crown_dy = -arc * 6.0
                t_crown_sc = 1.0 + 0.04 * arc
                t_face_dy = -4.5 * arc
                t_stamen_deg = arc * (air - 0.3) * 30.0
            else:
                # Juicy landing squish with smooth zero-slope entry & exit
                land = (hp - 0.82) / 0.18
                sq0 = math.sin(land * math.pi)
                sq = sq0 * sq0
                t_bob = sq * 4.5
                t_sx = 1.0 + sq * 0.10
                t_sy = 1.0 - sq * 0.11
                t_arm_l = 12.0 * sq
                t_arm_r = -12.0 * sq
                t_arm_l_dy = 5.0 * sq
                t_arm_r_dy = 5.0 * sq
                t_crown_dy = sq * 8.0
                t_crown_sc = 1.0 + 0.04 * sq
                t_face_dy = 3.5 * sq
                t_stamen_deg = sq * 16.0
            face_mode = "open" if curious_eyes else "happy"
            t_mouth_y = 0.85 + 0.25 * hop_arc

        elif pose == "roll_tumble":
            # Full joyful 360-degree pear cartwheel tumble with C1/C2 segment blends!
            p = max(0.0, min(1.0, action_progress))
            if p < 0.14:
                # Crouch anticipation easing seamlessly into takeoff
                cp = p / 0.14
                c = self._smoother(cp / 0.70) * (1.0 - self._smoother((cp - 0.70) / 0.30))
                t_sx, t_sy = 1.0 + 0.12 * c, 1.0 - 0.13 * c
                t_bob = 6.0 * c
                t_tilt = 10.0 * c
                t_arm_l = 18.0 * c
                t_arm_r = -18.0 * c
                t_arm_l_dx = 5.0 * c
                t_arm_r_dx = -5.0 * c
                t_arm_l_dy = 4.0 * c
                t_arm_r_dy = 4.0 * c
                t_crown_dy = 6.0 * c
            elif p < 0.84:
                rp = (p - 0.14) / 0.70
                # Smooth quintic ease-in-out full 360 spin!
                eased = self._smoother(rp)
                roll_deg = -eased * 360.0
                arc = math.sin(rp * math.pi)
                tuck = self._smoother(rp / 0.16) * (1.0 - self._smoother((rp - 0.84) / 0.16))
                t_bob = -arc * 22.0
                t_sx, t_sy = 1.0 - 0.04 * tuck, 1.0 + 0.04 * tuck
                t_arm_l = -30.0 * tuck
                t_arm_r = 30.0 * tuck
                t_arm_l_dx = 7.0 * tuck
                t_arm_r_dx = -7.0 * tuck
                t_arm_l_dy = -6.0 * tuck
                t_arm_r_dy = -6.0 * tuck
                t_foot_l = 22.0 * tuck
                t_foot_r = -22.0 * tuck
                t_foot_l_dy = -8.0 * tuck
                t_foot_r_dy = -8.0 * tuck
                t_crown_dy = 4.0 * tuck
                t_crown_sc = 1.0 - 0.04 * tuck
                t_stamen_deg = -22.0 * tuck
            else:
                lp = (p - 0.84) / 0.16
                sq0 = math.sin(lp * math.pi)
                sq = sq0 * sq0
                t_sx, t_sy = 1.0 + 0.12 * sq, 1.0 - 0.12 * sq
                t_arm_l, t_arm_r = -22.0 * sq, 22.0 * sq
                t_arm_l_dx, t_arm_r_dx = -6.0 * sq, 6.0 * sq
                t_arm_l_dy, t_arm_r_dy = -4.0 * sq, -4.0 * sq
                t_crown_dy = 6.0 * sq
                t_crown_sc = 1.0 + 0.05 * sq
                t_stamen_deg = 18.0 * sq
                t_blush = 0.45 * sq
            face_mode = "happy"

        elif pose == "sneeze":
            # Super adorable 3-beat sneeze: inhale -> AH-CHOO petal burst -> shy blush!
            p = max(0.0, min(1.0, action_progress))
            if p < 0.48:
                # Inhale... nose scrunches, eyes squeeze tight, arms curl toward face!
                inh_rise = self._smoother(p / 0.42)
                inh_hand = 1.0 - self._smoother((p - 0.42) / 0.06)
                inh = inh_rise * inh_hand
                wob = math.sin(t * 28.0) * inh * 2.8
                t_bob = -inh * 7.0
                t_tilt = 14.0 * inh + wob
                t_shear_x = 0.045 * inh
                t_sx = 1.0 + inh * 0.07
                t_sy = 1.0 + inh * 0.09
                t_arm_l = -26.0 * inh
                t_arm_r = 28.0 * inh
                t_arm_l_dx = 7.0 * inh
                t_arm_r_dx = -7.0 * inh
                t_arm_l_dy = -10.0 * inh
                t_arm_r_dy = -10.0 * inh
                t_crown_deg = 12.0 * inh + wob
                t_crown_dx = 4.5 * inh
                t_crown_dy = -5.5 * inh
                t_crown_sc = 1.0 - 0.04 * inh
                t_stamen_deg = 24.0 * inh
                t_face_dx = 4.0 * inh
                t_face_dy = -8.0 * inh
                t_mouth_y = 1.0 - 0.58 * inh
                t_blush = 0.38 * inh
                face_mode = "effort" if p > 0.22 else "open"
            elif p < 0.68:
                # AH-CHOO!! Explosive head-whip forward, flaring arms, petal burst!
                if not self._sneeze_burst_done and not snap_immediate:
                    self._sneeze_burst_done = True
                    self.emit_burst("petal", 125.0, 90.0, count=10)
                    self.emit_burst("pollen", 130.0, 95.0, count=8)
                    self.s_stamen_deg.kick(-320.0)
                    self.s_crown_deg.kick(-180.0)
                sp = (p - 0.48) / 0.20
                boom = math.sin(sp * math.pi)
                t_bob = -boom * 18.0
                t_tilt = -20.0 * boom
                t_shear_x = -0.075 * boom
                t_sx = 1.0 + 0.14 * boom
                t_sy = 1.0 - 0.14 * boom
                t_arm_l = 36.0 * boom
                t_arm_r = -34.0 * boom
                t_arm_l_dx = -9.0 * boom
                t_arm_r_dx = 9.0 * boom
                t_arm_l_dy = 5.0 * boom
                t_arm_r_dy = 5.0 * boom
                t_foot_l = 26.0 * boom
                t_foot_r = -24.0 * boom
                t_foot_l_dx = 6.0 * boom
                t_foot_r_dx = -6.0 * boom
                t_foot_l_dy = -9.0 * boom
                t_foot_r_dy = -9.0 * boom
                t_crown_deg = -20.0 * boom
                t_crown_dx = -8.5 * boom
                t_crown_dy = 6.5 * boom
                t_crown_sc = 1.0 + 0.11 * boom
                t_stamen_deg = -34.0 * boom
                t_face_dx = -7.5 * boom
                t_face_dy = 6.5 * boom
                t_mouth_y = 1.0 + 0.30 * boom
                t_blush = 0.72 * boom
                face_mode = "effort" if sp < 0.62 else "happy"
            else:
                # Shy giggly recovery with rosy cheeks & tiny bashful arm tuck!
                rec_env = self._smoother((p - 0.68) / 0.10) * (1.0 - self._smoother((p - 0.88) / 0.12))
                wiggle = math.sin(t * 7.2)
                t_tilt = wiggle * 4.5 * rec_env
                t_arm_l = -14.0 * rec_env
                t_arm_r = 14.0 * rec_env
                t_arm_l_dx = 5.0 * rec_env
                t_arm_r_dx = -5.0 * rec_env
                t_arm_l_dy = -4.0 * rec_env
                t_arm_r_dy = -4.0 * rec_env
                t_crown_deg = math.sin(t * 7.2 - 0.5) * 6.0 * rec_env
                t_stamen_deg = math.sin(t * 9.5) * 14.0 * rec_env
                t_face_dx = wiggle * 2.5 * rec_env
                t_blush = 0.88 * rec_env
                face_mode = "bliss"

        elif pose == "yawn_stretch":
            # Cozy big pear stretch & sleepy yawn with zero-slope C1 envelope!
            p = max(0.0, min(1.0, action_progress))
            s0 = math.sin(p * math.pi)
            st = s0 * s0
            t_bob = -st * 5.0
            t_sx = 1.0 - st * 0.08
            t_sy = 1.0 + st * 0.14
            t_tilt = -st * 7.0
            t_shear_x = -0.03 * st
            t_arm_l = -38.0 * st
            t_arm_r = 38.0 * st
            t_arm_l_dx = -4.0 * st
            t_arm_r_dx = 4.0 * st
            t_arm_l_dy = -13.0 * st
            t_arm_r_dy = -13.0 * st
            t_arm_l_sy = 1.0 + 0.09 * st
            t_arm_r_sy = 1.0 + 0.09 * st
            t_foot_l = 12.0 * st
            t_foot_r = -10.0 * st
            t_foot_l_dx = -3.0 * st
            t_foot_r_dx = 3.0 * st
            t_crown_deg = -10.0 * st
            t_crown_dy = -7.5 * st
            t_crown_sc = 1.0 + 0.05 * st
            t_face_dy = -6.5 * st
            t_mouth_y = 1.0 + 0.25 * st
            t_stamen_deg = -18.0 * st
            t_blush = 0.32 * st
            face_mode = "yawn" if (0.16 < p < 0.82) else "sleepy"

        elif pose == "flower_shake":
            # Puppy-like brisk blossom shake showering sparkling pollen!
            sh = math.sin(t * 28.0)
            sh_lag = math.sin(t * 28.0 - 0.7)
            e0 = math.sin(max(0.0, min(1.0, action_progress)) * math.pi)
            env = e0 * e0
            t_tilt = sh * 10.0 * env
            t_shear_x = sh * 0.05 * env
            t_sx = 1.0 + abs(sh) * 0.06 * env
            t_sy = 1.0 - abs(sh) * 0.05 * env
            t_arm_l = sh * 22.0 * env
            t_arm_r = -sh * 22.0 * env
            t_arm_l_dx = sh * 5.0 * env
            t_arm_r_dx = sh * 5.0 * env
            t_arm_l_dy = -abs(sh) * 6.0 * env
            t_arm_r_dy = -abs(sh) * 6.0 * env
            t_foot_l_dy = -max(0.0, sh) * 5.0 * env
            t_foot_r_dy = -max(0.0, -sh) * 5.0 * env
            t_crown_deg = sh * 22.0 * env
            t_crown_dx = sh_lag * 8.0 * env
            t_crown_dy = -abs(sh) * 4.0 * env
            t_crown_sc = 1.0 + 0.08 * env
            t_stamen_deg = sh_lag * 34.0 * env
            t_face_dx = sh * 3.5 * env
            t_blush = 0.30 * env
            face_mode = "effort" if env > 0.55 else "happy"
            if not snap_immediate and env > 0.28:
                self._emit_accum += dt
                if self._emit_accum > 0.09:
                    self._emit_accum = 0.0
                    self.emit_burst("pollen", 132.0, 82.0, count=2)
                    self.emit_burst("petal", 132.0, 82.0, count=1)

        elif pose == "sing_hum":
            # Joyful rhythmic musical humming with swinging arms, tapping feet & floating notes!
            beat = t * 4.8
            bop = abs(math.sin(beat))
            sw = math.sin(beat * 0.5)
            sw_lag = math.sin(beat * 0.5 - 0.55)
            t_bob = -bop * 7.5
            t_tilt = sw * 9.5
            t_shear_x = sw * 0.036
            t_sx = 1.0 - bop * 0.04 + (1.0 - bop) * 0.04
            t_sy = 1.0 + bop * 0.05 - (1.0 - bop) * 0.03
            t_arm_l = -16.0 + math.sin(beat) * 22.0
            t_arm_r = 16.0 - math.sin(beat) * 22.0
            t_arm_l_dy = -6.0 - math.sin(beat) * 6.5
            t_arm_r_dy = -6.0 + math.sin(beat) * 6.5
            t_arm_l_dx = -math.cos(beat) * 3.5
            t_arm_r_dx = math.cos(beat) * 3.5
            t_foot_l = math.sin(beat) * 18.0
            t_foot_r = -math.sin(beat) * 18.0
            t_foot_l_dy = -max(0.0, math.sin(beat)) * 7.5
            t_foot_r_dy = -max(0.0, -math.sin(beat)) * 7.5
            t_crown_deg = sw_lag * 13.0
            t_crown_dx = sw_lag * 5.5
            t_crown_dy = -bop * 3.5
            t_crown_sc = 1.0 + 0.035 * bop
            t_stamen_deg = math.sin(beat - 0.6) * 24.0
            t_face_dx = sw * 4.0
            t_face_dy = -bop * 3.0
            t_mouth_y = 0.52 + 0.62 * bop
            t_blush = 0.45
            face_mode = "bliss"
            if not snap_immediate:
                self._emit_accum += dt
                if self._emit_accum > 0.55:
                    self._emit_accum = 0.0
                    self.emit_burst("note", 148.0, 95.0, count=1)

        elif pose == "bee_visit":
            # OFFICIAL LORE EASTER EGG: Tiny golden bumblebee buzzes near her blossom crown!!
            p = max(0.0, min(1.0, action_progress))
            if p < 0.22:
                # Bee flies in from top-right
                k = p / 0.22
                bx = 265.0 - k * 90.0
                by = 30.0 + k * 42.0 + math.sin(t * 14.0) * 6.0
                bee_pos = (bx, by, -1.0)
                face_mode = "open"
                emotion_badge = "quest"
                gaze_x, gaze_y = 0.7, -0.8
            elif p < 0.78:
                # Bee hovers & darts around her top flower -> 异色菊花梨 panics waving arms shooing it!
                k = (p - 0.22) / 0.56
                bx = 165.0 + math.sin(k * math.pi * 4.0) * 44.0
                by = 54.0 + math.cos(k * math.pi * 3.0) * 18.0
                bee_dir = 1.0 if math.cos(k * math.pi * 4.0) > 0 else -1.0
                bee_pos = (bx, by, bee_dir)
                # Panicked adorable shooing motion eased smoothly in & out!
                panic_env = self._smoother((p - 0.22) / 0.10) * (1.0 - self._smoother((p - 0.68) / 0.10))
                wave = math.sin(t * 17.0)
                t_bob = -abs(math.sin(t * 8.0)) * 7.0 * panic_env
                t_tilt = ((bx - 130.0) * 0.16 + wave * 4.0) * panic_env
                t_shear_x = ((bx - 130.0) * 0.0008 + wave * 0.02) * panic_env
                t_arm_l = (-28.0 + wave * 28.0) * panic_env
                t_arm_r = (28.0 - wave * 28.0) * panic_env
                t_arm_l_dy = (-11.0 + wave * 4.5) * panic_env
                t_arm_r_dy = (-11.0 - wave * 4.5) * panic_env
                t_foot_l = wave * 16.0 * panic_env
                t_foot_r = -wave * 16.0 * panic_env
                t_foot_l_dy = -max(0.0, wave) * 6.0 * panic_env
                t_foot_r_dy = -max(0.0, -wave) * 6.0 * panic_env
                t_crown_deg = -wave * 14.0 * panic_env
                t_crown_dx = -(bx - 130.0) * 0.08 * panic_env
                t_stamen_deg = -wave * 26.0 * panic_env
                t_face_dx = max(-6.0, min(6.0, (bx - 130.0) * 0.08)) * panic_env
                t_face_dy = -4.0 * panic_env
                t_blush = 0.55 * panic_env
                face_mode = "flustered"
                emotion_badge = "sweat"
                gaze_x = max(-1.0, min(1.0, (bx - 130.0) / 55.0))
                gaze_y = -0.85
            else:
                # Bee zooms away! Relieved giggle!
                k = (p - 0.78) / 0.22
                bx = 175.0 + k * 100.0
                by = 48.0 - k * 45.0
                bee_pos = (bx, by, 1.0)
                t_bob = -math.sin(k * math.pi) * 8.0
                face_mode = "happy"

        elif pose == "petting_bliss":
            # User is gently stroking her head -> leaning softly into hand, floating hearts!
            purr = math.sin(t * 5.2)
            t_bob = 3.0 + purr * 1.5
            t_tilt = gaze_x * 9.0 + math.sin(t * 3.0) * 3.0
            t_sx = 1.05 + purr * 0.03
            t_sy = 0.94 - purr * 0.03
            t_arm_l = -12.0 + purr * 14.0
            t_arm_r = 12.0 - purr * 14.0
            t_arm_l_dy = -3.0 + purr * 3.0
            t_arm_r_dy = -3.0 - purr * 3.0
            t_foot_l = math.sin(t * 5.2) * 10.0
            t_foot_r = -math.sin(t * 5.2) * 10.0
            t_foot_l_dy = -max(0.0, purr) * 4.0
            t_foot_r_dy = -max(0.0, -purr) * 4.0
            t_crown_deg = gaze_x * 10.0 + purr * 5.5
            t_crown_dx = gaze_x * 4.5
            t_crown_dy = 4.0
            t_stamen_deg = purr * 18.0
            t_face_dx = gaze_x * 3.5
            t_blush = 0.78
            face_mode = "bliss"
            if not snap_immediate:
                self._emit_accum += dt
                if self._emit_accum > 0.34:
                    self._emit_accum = 0.0
                    self.emit_burst("heart", 130.0, 68.0, count=1)

        elif pose == "dizzy_spin":
            # Poked too many times -> swaying tipsily with spiral @_@ eyes & circling stars!
            sway = math.sin(t * 4.5)
            t_tilt = sway * 16.0
            t_shear_x = sway * 0.045
            t_bob = abs(sway) * 3.0
            t_sx = 1.0 + math.sin(t * 9.0) * 0.04
            t_sy = 1.0 - math.sin(t * 9.0) * 0.04
            t_arm_l = sway * 26.0
            t_arm_r = sway * 26.0
            t_arm_l_dx = sway * 4.5
            t_arm_r_dx = sway * 4.5
            t_crown_deg = math.sin(t * 4.5 - 0.7) * 18.0
            t_crown_dx = math.sin(t * 4.5 - 0.9) * 6.0
            t_stamen_deg = math.sin(t * 4.5 - 1.1) * 30.0
            t_face_dx = sway * 4.0
            t_blush = 0.42
            face_mode = "dizzy"

        elif pose == "grabbed":
            flail = t * 20.0
            t_bob = -10.0 + math.sin(t * 6.0) * 2.5
            t_tilt = max(-26.0, min(26.0, drag_swing)) + math.sin(t * 7.5) * 4.0
            t_sx, t_sy = 0.93, 1.08
            t_arm_l = -32.0 + math.sin(flail) * 28.0
            t_arm_r = 30.0 - math.sin(flail + 0.8) * 28.0
            t_arm_l_dy = -10.0 + math.cos(flail) * 3.5
            t_arm_r_dy = -10.0 - math.cos(flail + 0.8) * 3.5
            t_foot_l = math.sin(flail + 0.3) * 32.0
            t_foot_r = -math.sin(flail) * 30.0
            t_foot_l_dx = math.sin(flail + 0.3) * 6.0
            t_foot_r_dx = -math.sin(flail) * 6.0
            t_foot_l_dy = -max(0.0, math.sin(flail)) * 9.0
            t_foot_r_dy = -max(0.0, -math.sin(flail)) * 9.0
            t_crown_deg = -t_tilt * 0.35 + math.sin(flail * 0.5) * 8.0
            t_crown_dx = max(-8.0, min(8.0, -t_tilt * 0.25))
            t_stamen_deg = -t_tilt * 0.7 + math.sin(flail * 0.6) * 20.0
            t_face_dy = -3.0
            face_mode = "shocked"

        elif pose == "remind_stand":
            c = t * 9.5
            hop = abs(math.sin(c))
            t_bob = -hop * 19.0
            t_tilt = math.sin(c * 0.5) * 7.5
            t_sx = 1.0 - hop * 0.065 + (1.0 - hop) * 0.055
            t_sy = 1.0 + hop * 0.08 - (1.0 - hop) * 0.05
            t_arm_l = -26.0 + math.sin(c * 1.4) * 24.0
            t_arm_r = 24.0 - math.sin(c * 1.4) * 24.0
            t_foot_l = hop * 22.0
            t_foot_r = -hop * 20.0
            t_crown_deg = math.sin(c * 0.5 - 0.5) * 11.0
            t_crown_sc = 1.0 + 0.04 * hop
            t_stamen_deg = math.sin(c * 0.5 - 0.8) * 24.0
            t_mouth_y = 0.62 + 0.58 * abs(math.sin(t * 7.5))
            face_mode = "happy"
            emotion_badge = "excl"
            if not snap_immediate:
                self._emit_accum += dt
                if self._emit_accum > 0.38:
                    self._emit_accum = 0.0
                    self.emit_burst("petal", 130.0, 76.0, count=1)
                    self.emit_burst("star", 130.0, 72.0, count=1)

        elif pose == "urgent_wait":
            # Sedentary countdown < 2 min -> eagerly shifting weight & glancing at you!
            shift = math.sin(t * 4.2)
            t_bob = -abs(shift) * 3.5
            t_tilt = shift * 5.5 + gaze_x * 4.0
            t_arm_l = -10.0 + shift * 14.0
            t_arm_r = 10.0 - shift * 14.0
            t_foot_l = max(0.0, shift) * 18.0
            t_foot_r = max(0.0, -shift) * 18.0
            t_crown_deg = shift * 6.5
            t_stamen_deg = math.sin(t * 4.2 - 0.5) * 16.0
            face_mode = "open"

        elif pose in ("joy_hop", "happy"):
            c = t * 7.8
            hop = abs(math.sin(c))
            sw = math.sin(c * 0.5)
            t_bob = -hop * 16.0
            t_tilt = sw * 6.5
            t_shear_x = sw * 0.03
            t_sx = 1.0 - hop * 0.055 + (1.0 - hop) * 0.05
            t_sy = 1.0 + hop * 0.075 - (1.0 - hop) * 0.045
            t_arm_l = -26.0 + math.sin(c) * 24.0
            t_arm_r = 24.0 - math.sin(c) * 24.0
            t_arm_l_dy = -8.5 * hop
            t_arm_r_dy = -8.5 * hop
            t_arm_l_dx = -3.5 * hop
            t_arm_r_dx = 3.5 * hop
            t_foot_l = math.sin(c) * 22.0
            t_foot_r = -math.sin(c) * 20.0
            t_foot_l_dy = -max(0.0, math.sin(c)) * 8.0
            t_foot_r_dy = -max(0.0, -math.sin(c)) * 8.0
            t_crown_deg = math.sin(c * 0.5 - 0.5) * 11.0
            t_crown_dx = math.sin(c * 0.5 - 0.6) * 4.5
            t_crown_dy = -hop * 4.0
            t_crown_sc = 1.0 + 0.045 * hop
            t_stamen_deg = math.sin(c * 0.5 - 0.8) * 24.0
            t_face_dy = -hop * 3.0
            t_mouth_y = 0.80 + 0.35 * hop
            t_blush = 0.36
            face_mode = "happy"
            if not snap_immediate:
                self._emit_accum += dt
                if self._emit_accum > 0.36:
                    self._emit_accum = 0.0
                    self.emit_burst("petal", 130.0, 82.0, count=1)

        elif pose == "burrow_peek":
            d = max(0.0, min(1.0, burrow_depth))
            w = math.sin(t * 6.5)
            t_bob = d * 108.0
            t_sx = 1.0 + d * 0.08
            t_sy = 1.0 - d * 0.14
            t_arm_l = d * 20.0
            t_arm_r = -d * 20.0
            t_arm_l_dy = d * 4.0
            t_arm_r_dy = d * 4.0
            t_crown_deg = w * (4.0 + d * 11.0)
            t_crown_dx = w * d * 4.5
            t_crown_dy = -d * 28.0
            t_crown_sc = 1.0 + d * 0.06
            t_stamen_deg = math.sin(t * 6.5 - 0.6) * (10.0 + d * 18.0)
            t_face_dy = -5.0 * d
            face_mode = "open"

        elif pose == "cry_pout":
            shiver = math.sin(t * 26.0)
            sob = abs(math.sin(t * 4.5))
            t_bob = -sob * 4.0
            t_tilt = shiver * 2.2 - 3.5
            t_sx = 1.0 + sob * 0.045
            t_sy = 1.0 - sob * 0.045
            t_arm_l = -32.0 + shiver * 6.0
            t_arm_r = 30.0 - shiver * 6.0
            t_arm_l_dx = 8.0 + shiver * 1.5
            t_arm_r_dx = -8.0 - shiver * 1.5
            t_arm_l_dy = -10.5 - sob * 2.5
            t_arm_r_dy = -10.5 - sob * 2.5
            t_foot_l = math.sin(t * 9.0) * 12.0
            t_foot_r = -math.sin(t * 9.0) * 12.0
            t_foot_l_dy = -max(0.0, math.sin(t * 9.0)) * 4.5
            t_foot_r_dy = -max(0.0, -math.sin(t * 9.0)) * 4.5
            t_crown_deg = -7.0 + shiver * 3.8
            t_crown_dy = 4.5 + sob * 1.5
            t_stamen_deg = -15.0 + shiver * 7.0
            t_face_dx = shiver * 2.0
            t_face_dy = 4.5 + sob * 1.5
            t_blush = 0.62
            face_mode = "cry"

        elif pose == "memo_alert":
            c = t * 7.5
            hop = abs(math.sin(c))
            t_bob = -hop * 12.5
            t_tilt = math.sin(c * 0.5) * 5.5
            t_sx = 1.0 - hop * 0.04 + (1.0 - hop) * 0.035
            t_sy = 1.0 + hop * 0.055 - (1.0 - hop) * 0.035
            t_arm_l = -18.0 + math.sin(c) * 18.0
            t_arm_r = 24.0 - math.sin(c) * 20.0
            t_foot_l = hop * 15.0
            t_foot_r = -hop * 13.0
            t_crown_deg = math.sin(c * 0.5 - 0.45) * 8.0
            t_stamen_deg = math.sin(c * 0.5 - 0.8) * 18.0
            t_mouth_y = 0.72 + 0.42 * abs(math.sin(t * 6.5))
            face_mode = "open"
            emotion_badge = "excl"

        elif pose == "break_relax":
            d = max(0.0, min(1.0, rest_nest_depth))
            br = math.sin(t * 1.15)
            t_bob = 22.0 * d + br * 2.0
            t_tilt = -6.5 * d + math.sin(t * 0.85) * 1.6
            t_sx = 1.0 + 0.05 * d + br * 0.032
            t_sy = 1.0 - 0.07 * d - br * 0.028
            t_arm_l = 18.0 * d + br * 3.2
            t_arm_r = -18.0 * d - br * 3.2
            t_foot_l = -18.0 * d
            t_foot_r = 10.0 * d
            t_crown_deg = -5.5 * d + math.sin(t * 1.15 - 0.6) * 3.2
            t_crown_dy = 4.0 * d
            t_stamen_deg = -14.0 * d + math.sin(t * 1.15 - 0.95) * 6.5
            face_mode = "sleepy"

        elif is_exercise:
            ex_p = max(0.0, min(1.0, exercise_step_progress))
            ex_tgt = self._compute_exercise_pose(
                exercise_anim_id,
                exercise_step_phase,
                ex_p,
                t,
                dt,
                exercise_paused,
                exercise_frozen,
                snap_immediate,
            )
            t_bob = ex_tgt.bob_y
            t_body_dx = ex_tgt.body_dx
            t_tilt = ex_tgt.tilt
            t_shear_x = ex_tgt.shear_x
            t_sx = ex_tgt.sx
            t_sy = ex_tgt.sy
            t_arm_l = ex_tgt.arm_l.deg
            t_arm_l_dx = ex_tgt.arm_l.dx
            t_arm_l_dy = ex_tgt.arm_l.dy
            t_arm_l_sx = ex_tgt.arm_l.sx
            t_arm_l_sy = ex_tgt.arm_l.sy
            t_arm_r = ex_tgt.arm_r.deg
            t_arm_r_dx = ex_tgt.arm_r.dx
            t_arm_r_dy = ex_tgt.arm_r.dy
            t_arm_r_sx = ex_tgt.arm_r.sx
            t_arm_r_sy = ex_tgt.arm_r.sy
            t_foot_l = ex_tgt.foot_l.deg
            t_foot_l_dx = ex_tgt.foot_l.dx
            t_foot_l_dy = ex_tgt.foot_l.dy
            t_foot_l_sx = ex_tgt.foot_l.sx
            t_foot_l_sy = ex_tgt.foot_l.sy
            t_foot_r = ex_tgt.foot_r.deg
            t_foot_r_dx = ex_tgt.foot_r.dx
            t_foot_r_dy = ex_tgt.foot_r.dy
            t_foot_r_sx = ex_tgt.foot_r.sx
            t_foot_r_sy = ex_tgt.foot_r.sy
            t_crown_deg = ex_tgt.crown_deg
            t_crown_dx = ex_tgt.crown_dx
            t_crown_dy = ex_tgt.crown_dy
            t_crown_sc = ex_tgt.crown_sc
            t_stamen_deg = ex_tgt.stamen_deg
            t_stamen_sc = ex_tgt.stamen_sc
            t_face_dx = ex_tgt.face_dx
            t_face_dy = ex_tgt.face_dy
            t_mouth_y = ex_tgt.mouth_y if ex_tgt.mouth_y > 0.01 else 0.92
            face_mode = ex_tgt.face_mode
            gaze_x, gaze_y = ex_tgt.gaze
            t_blush = ex_tgt.blush

        elif pose == "sleepy":
            br = math.sin(t * 1.35)
            t_bob = br * 1.8
            t_tilt = -5.5 + math.sin(t * 1.1) * 1.8
            t_sx = 1.04 + br * 0.032
            t_sy = 0.95 - br * 0.030
            t_arm_l = 16.0 + br * 4.0
            t_arm_r = -16.0 - br * 4.0
            t_foot_l = -4.0
            t_foot_r = 4.0
            t_crown_deg = -4.5 + math.sin(t * 1.35 - 0.6) * 3.5
            t_stamen_deg = -10.0 + math.sin(t * 1.35 - 0.9) * 6.0
            face_mode = "sleepy"

        else:  # idle — rich layered organic living breathing!
            br = math.sin(t * 2.5)
            sway = math.sin(t * 1.35)
            t_bob = -abs(math.sin(t * 1.25)) * 2.4
            t_tilt = sway * 3.2 + gaze_x * 4.2
            t_shear_x = sway * 0.015
            t_sx = 1.0 + br * 0.028
            t_sy = 1.0 - br * 0.025
            t_arm_l = math.sin(t * 2.5) * 12.0 - 4.0 + gaze_y * -4.0
            t_arm_r = -math.sin(t * 2.5 + 0.55) * 12.0 + 4.0
            t_arm_l_dy = -br * 2.2
            t_arm_r_dy = -math.sin(t * 2.5 + 0.55) * 2.2
            t_foot_l = math.sin(t * 2.1) * 7.0
            t_foot_r = -math.sin(t * 2.1) * 7.0
            t_crown_deg = math.sin(t * 1.35 - 0.55) * 6.0 + gaze_x * 6.0
            t_crown_dx = math.sin(t * 1.35 - 0.7) * 2.5 + gaze_x * 3.0
            t_crown_dy = -br * 1.8
            t_crown_sc = 1.0 + br * 0.016
            t_stamen_deg = math.sin(t * 2.5 - 0.85) * 12.5 + gaze_x * 9.5
            t_face_dx = gaze_x * 4.0
            t_face_dy = gaze_y * 2.5
            t_mouth_y = 0.90 + 0.14 * math.sin(t * 2.5)
            face_mode = "open" if curious_eyes else "happy"

        # Step or snap all springs!
        snap_now = snap_immediate or (is_exercise and exercise_frozen)
        if not is_exercise:
            if snap_now or not self._last_non_ex_pose:
                self._last_non_ex_pose = pose
                self._pose_blend_elapsed = self._pose_blend_dur
            elif pose != self._last_non_ex_pose:
                self._last_non_ex_pose = pose
                self._pose_blend_elapsed = 0.0
            else:
                self._pose_blend_elapsed = min(
                    self._pose_blend_dur, self._pose_blend_elapsed + dt
                )
            blend_u = self._smoother(
                self._pose_blend_elapsed / max(0.05, self._pose_blend_dur)
            )
            k_mul = 0.44 + 0.56 * blend_u
            d_mul = 0.80 + 0.20 * blend_u
        else:
            self._last_non_ex_pose = "exercise"
            self._pose_blend_elapsed = self._pose_blend_dur
            blend_u = 1.0
            k_mul = 1.0
            d_mul = 1.0

        # Smooth roll_deg with shortest-angle wrap (no mid-roll snap, no 360° unwind!)
        if snap_now or is_exercise:
            self._s_roll_deg = roll_deg
        else:
            diff_r = _wrap_angle_diff(roll_deg, self._s_roll_deg)
            tau_r = 0.045 if abs(roll_deg) > 0.01 else 0.14
            if abs(roll_deg) <= 0.01 and abs(diff_r) < 0.12:
                self._s_roll_deg = 0.0
            else:
                self._s_roll_deg += diff_r * (1.0 - math.exp(-dt / tau_r))
        eff_roll_deg = self._s_roll_deg

        if snap_now:
            if is_exercise and exercise_frozen:
                self._ex_wave_hist.clear()
            for sp, tv in [
                (self.s_bob_y, t_bob), (self.s_body_dx, t_body_dx),
                (self.s_tilt, t_tilt), (self.s_shear_x, t_shear_x),
                (self.s_sx, t_sx), (self.s_sy, t_sy),
                (self.s_arm_l, t_arm_l), (self.s_arm_l_dx, t_arm_l_dx),
                (self.s_arm_l_dy, t_arm_l_dy), (self.s_arm_l_sx, t_arm_l_sx),
                (self.s_arm_l_sy, t_arm_l_sy),
                (self.s_arm_r, t_arm_r), (self.s_arm_r_dx, t_arm_r_dx),
                (self.s_arm_r_dy, t_arm_r_dy), (self.s_arm_r_sx, t_arm_r_sx),
                (self.s_arm_r_sy, t_arm_r_sy),
                (self.s_foot_l, t_foot_l), (self.s_foot_l_dx, t_foot_l_dx),
                (self.s_foot_l_dy, t_foot_l_dy), (self.s_foot_l_sx, t_foot_l_sx),
                (self.s_foot_l_sy, t_foot_l_sy),
                (self.s_foot_r, t_foot_r), (self.s_foot_r_dx, t_foot_r_dx),
                (self.s_foot_r_dy, t_foot_r_dy), (self.s_foot_r_sx, t_foot_r_sx),
                (self.s_foot_r_sy, t_foot_r_sy),
                (self.s_crown_deg, t_crown_deg), (self.s_crown_dx, t_crown_dx),
                (self.s_crown_dy, t_crown_dy), (self.s_crown_sc, t_crown_sc),
                (self.s_stamen_deg, t_stamen_deg), (self.s_stamen_sc, t_stamen_sc),
                (self.s_face_dx, t_face_dx), (self.s_face_dy, t_face_dy),
                (self.s_mouth_y, t_mouth_y),
                (self.s_gaze_x, gaze_x), (self.s_gaze_y, gaze_y),
                (self.s_blush, t_blush),
            ]:
                sp.value = tv
                sp.velocity = 0.0
        elif is_exercise:
            # 0ms lockstep springs on core body, all 4 limbs, and face (1:1 temporal sync with 3D human!)
            self.s_bob_y.step_tuned(t_bob, dt, 215.0, 19.5)
            self.s_body_dx.step_tuned(t_body_dx, dt, 215.0, 19.5)
            self.s_tilt.step_tuned(t_tilt, dt, 205.0, 19.0)
            self.s_shear_x.step_tuned(t_shear_x, dt, 205.0, 19.0)
            self.s_sx.step_tuned(t_sx, dt, 225.0, 20.0)
            self.s_sy.step_tuned(t_sy, dt, 225.0, 20.0)

            self.s_arm_l.step_tuned(t_arm_l, dt, 215.0, 19.2)
            self.s_arm_l_dx.step_tuned(t_arm_l_dx, dt, 215.0, 19.2)
            self.s_arm_l_dy.step_tuned(t_arm_l_dy, dt, 215.0, 19.2)
            self.s_arm_l_sx.step_tuned(t_arm_l_sx, dt, 215.0, 19.2)
            self.s_arm_l_sy.step_tuned(t_arm_l_sy, dt, 215.0, 19.2)

            self.s_arm_r.step_tuned(t_arm_r, dt, 215.0, 19.2)
            self.s_arm_r_dx.step_tuned(t_arm_r_dx, dt, 215.0, 19.2)
            self.s_arm_r_dy.step_tuned(t_arm_r_dy, dt, 215.0, 19.2)
            self.s_arm_r_sx.step_tuned(t_arm_r_sx, dt, 215.0, 19.2)
            self.s_arm_r_sy.step_tuned(t_arm_r_sy, dt, 215.0, 19.2)

            self.s_foot_l.step_tuned(t_foot_l, dt, 220.0, 19.5)
            self.s_foot_l_dx.step_tuned(t_foot_l_dx, dt, 220.0, 19.5)
            self.s_foot_l_dy.step_tuned(t_foot_l_dy, dt, 220.0, 19.5)
            self.s_foot_l_sx.step_tuned(t_foot_l_sx, dt, 220.0, 19.5)
            self.s_foot_l_sy.step_tuned(t_foot_l_sy, dt, 220.0, 19.5)

            self.s_foot_r.step_tuned(t_foot_r, dt, 220.0, 19.5)
            self.s_foot_r_dx.step_tuned(t_foot_r_dx, dt, 220.0, 19.5)
            self.s_foot_r_dy.step_tuned(t_foot_r_dy, dt, 220.0, 19.5)
            self.s_foot_r_sx.step_tuned(t_foot_r_sx, dt, 220.0, 19.5)
            self.s_foot_r_sy.step_tuned(t_foot_r_sy, dt, 220.0, 19.5)

            self.s_face_dx.step_tuned(t_face_dx, dt, 220.0, 19.8)
            self.s_face_dy.step_tuned(t_face_dy, dt, 220.0, 19.8)
            self.s_mouth_y.step_tuned(t_mouth_y, dt, 220.0, 19.8)
            self.s_gaze_x.step_tuned(gaze_x, dt, 225.0, 20.2)
            self.s_gaze_y.step_tuned(gaze_y, dt, 225.0, 20.2)
            self.s_blush.step_tuned(t_blush, dt, 90.0, 16.0)

            # Secondary wave follow-through ONLY on crown (+55ms) and antennae/stamen (+95ms)
            if exercise_paused:
                self._ex_wave_hist.clear()
                self.s_crown_deg.step_tuned(t_crown_deg, dt, 165.0, 17.5)
                self.s_crown_dx.step_tuned(t_crown_dx, dt, 165.0, 17.5)
                self.s_crown_dy.step_tuned(t_crown_dy, dt, 165.0, 17.5)
                self.s_crown_sc.step_tuned(t_crown_sc, dt, 165.0, 17.5)
                self.s_stamen_deg.step_tuned(t_stamen_deg, dt, 145.0, 16.0)
                self.s_stamen_sc.step_tuned(t_stamen_sc, dt, 150.0, 16.5)
            else:
                if self._ex_wave_hist and t < self._ex_wave_hist[-1][0]:
                    self._ex_wave_hist.clear()
                self._ex_wave_hist.append(
                    (
                        t,
                        t_crown_deg,
                        t_crown_dx,
                        t_crown_dy,
                        t_crown_sc,
                        t_stamen_deg,
                        t_stamen_sc,
                    )
                )
                while len(self._ex_wave_hist) > 2 and (t - self._ex_wave_hist[0][0]) > 0.24:
                    self._ex_wave_hist.popleft()

                c_deg_lag = self._sample_wave_hist(t - 0.055, 1, t_crown_deg)
                c_dx_lag = self._sample_wave_hist(t - 0.055, 2, t_crown_dx)
                c_dy_lag = self._sample_wave_hist(t - 0.055, 3, t_crown_dy)
                c_sc_lag = self._sample_wave_hist(t - 0.055, 4, t_crown_sc)
                inert_c_dy = max(-3.5, min(3.5, -self.s_bob_y.velocity * 0.04))
                inert_c_deg = max(-3.5, min(3.5, -self.s_tilt.velocity * 0.04))
                self.s_crown_deg.step_tuned(c_deg_lag + inert_c_deg, dt, 155.0, 16.5)
                self.s_crown_dx.step_tuned(c_dx_lag, dt, 165.0, 17.5)
                self.s_crown_dy.step_tuned(c_dy_lag + inert_c_dy, dt, 165.0, 17.5)
                self.s_crown_sc.step_tuned(c_sc_lag, dt, 165.0, 17.5)

                s_deg_lag = self._sample_wave_hist(t - 0.095, 5, t_stamen_deg)
                s_sc_lag = self._sample_wave_hist(t - 0.095, 6, t_stamen_sc)
                inert_s_deg = max(
                    -10.0,
                    min(
                        10.0,
                        -self.s_tilt.velocity * 0.07 - self.s_crown_deg.velocity * 0.07,
                    ),
                )
                self.s_stamen_deg.step_tuned(s_deg_lag + inert_s_deg, dt, 96.0, 10.5)
                self.s_stamen_sc.step_tuned(s_sc_lag, dt, 120.0, 12.5)
            self._step_particles(dt)
        else:
            def _step_soft(sp: SpringValue, target: float) -> None:
                sp.step_tuned(target, dt, sp.stiffness * k_mul, sp.damping * d_mul)

            _step_soft(self.s_bob_y, t_bob)
            _step_soft(self.s_body_dx, t_body_dx)
            _step_soft(self.s_tilt, t_tilt)
            _step_soft(self.s_shear_x, t_shear_x)
            _step_soft(self.s_sx, t_sx)
            _step_soft(self.s_sy, t_sy)
            _step_soft(self.s_arm_l, t_arm_l)
            _step_soft(self.s_arm_l_dx, t_arm_l_dx)
            _step_soft(self.s_arm_l_dy, t_arm_l_dy)
            _step_soft(self.s_arm_l_sx, t_arm_l_sx)
            _step_soft(self.s_arm_l_sy, t_arm_l_sy)
            _step_soft(self.s_arm_r, t_arm_r)
            _step_soft(self.s_arm_r_dx, t_arm_r_dx)
            _step_soft(self.s_arm_r_dy, t_arm_r_dy)
            _step_soft(self.s_arm_r_sx, t_arm_r_sx)
            _step_soft(self.s_arm_r_sy, t_arm_r_sy)
            _step_soft(self.s_foot_l, t_foot_l)
            _step_soft(self.s_foot_l_dx, t_foot_l_dx)
            _step_soft(self.s_foot_l_dy, t_foot_l_dy)
            _step_soft(self.s_foot_l_sx, t_foot_l_sx)
            _step_soft(self.s_foot_l_sy, t_foot_l_sy)
            _step_soft(self.s_foot_r, t_foot_r)
            _step_soft(self.s_foot_r_dx, t_foot_r_dx)
            _step_soft(self.s_foot_r_dy, t_foot_r_dy)
            _step_soft(self.s_foot_r_sx, t_foot_r_sx)
            _step_soft(self.s_foot_r_sy, t_foot_r_sy)
            _step_soft(self.s_crown_deg, t_crown_deg)
            _step_soft(self.s_crown_dx, t_crown_dx)
            _step_soft(self.s_crown_dy, t_crown_dy)
            _step_soft(self.s_crown_sc, t_crown_sc)
            _step_soft(self.s_stamen_deg, t_stamen_deg)
            _step_soft(self.s_stamen_sc, t_stamen_sc)
            _step_soft(self.s_face_dx, t_face_dx)
            _step_soft(self.s_face_dy, t_face_dy)
            _step_soft(self.s_mouth_y, t_mouth_y)
            self.s_gaze_x.step_tuned(
                gaze_x,
                dt,
                self.s_gaze_x.stiffness * (0.65 + 0.35 * blend_u),
                self.s_gaze_x.damping * (0.90 + 0.10 * blend_u),
            )
            self.s_gaze_y.step_tuned(
                gaze_y,
                dt,
                self.s_gaze_y.stiffness * (0.65 + 0.35 * blend_u),
                self.s_gaze_y.damping * (0.90 + 0.10 * blend_u),
            )
            _step_soft(self.s_blush, t_blush)
            self._step_particles(dt)

        # Step dedicated 2.5D Live Mesh springs (secondary top follow-through, gaze 3D tilt, jelly poke)
        if is_custom_active or animal is not None:
            if is_custom_active:
                jelly_k = max(0.0, min(1.5, float(self._custom_config.get("jelly_strength", 1.0))))
                tilt_3d_on = bool(self._custom_config.get("enable_3d_tilt", True))
            else:
                jelly_k = 0.20
                tilt_3d_on = True
            t_c_sway = (
                -t_tilt * 0.0085
                + t_crown_deg * 0.0075
                + (math.sin(t * 1.45 - 0.6) * 0.032 if pose == "idle" else 0.0)
            ) * jelly_k
            t_c_nod = (-t_bob * 0.0028 + t_crown_dy * 0.0042) * jelly_k
            if tilt_3d_on and not (is_exercise and exercise_frozen):
                yaw_idle = math.sin(t * 1.05) * 2.4 if pose == "idle" else 0.0
                pitch_idle = math.sin(t * 0.85 + 0.5) * 1.6 if pose == "idle" else 0.0
                if animal is not None:
                    t_c_yaw = max(-8.0, min(8.0, gaze_x * 7.2 + yaw_idle * 0.65))
                    t_c_pitch = max(-5.0, min(5.0, -gaze_y * 4.6 + pitch_idle * 0.6))
                else:
                    t_c_yaw = max(-14.5, min(14.5, gaze_x * 13.0 + yaw_idle))
                    t_c_pitch = max(-9.5, min(9.5, -gaze_y * 8.5 + pitch_idle))
            else:
                t_c_yaw = 0.0
                t_c_pitch = 0.0

            if snap_now:
                self.s_custom_sway.value = t_c_sway
                self.s_custom_sway.velocity = 0.0
                self.s_custom_nod.value = t_c_nod
                self.s_custom_nod.velocity = 0.0
                self.s_custom_yaw.value = t_c_yaw
                self.s_custom_yaw.velocity = 0.0
                self.s_custom_pitch.value = t_c_pitch
                self.s_custom_pitch.velocity = 0.0
                self.s_poke_amp.value = 0.0
                self.s_poke_amp.velocity = 0.0
            else:
                self.s_custom_sway.step(t_c_sway, dt)
                self.s_custom_nod.step(t_c_nod, dt)
                self.s_custom_yaw.step(t_c_yaw, dt)
                self.s_custom_pitch.step(t_c_pitch, dt)
                self.s_poke_amp.step(0.0, dt)
                if abs(self.s_poke_amp.value) > 0.004 or abs(self.s_poke_amp.velocity) > 0.01:
                    self._poke_t += dt * 16.5
                else:
                    self.s_poke_amp.value = 0.0
                    self.s_poke_amp.velocity = 0.0

        if is_exercise:
            bob_y = max(-24.0, min(16.0, self.s_bob_y.value))
            body_dx = max(-18.0, min(18.0, self.s_body_dx.value))
            body_tilt = max(-18.5, min(18.5, self.s_tilt.value))
            shear_x = max(-0.085, min(0.085, self.s_shear_x.value))
            sx = max(0.89, min(1.13, self.s_sx.value))
            sy = max(0.89, min(1.13, self.s_sy.value))
            # Coupled aspect-ratio safety guard (prevents transient spring/pat squash-stretch distortion)
            max_ar = 1.18
            if sx / sy > max_ar:
                mid = math.sqrt(sx * sy)
                sx = min(1.13, mid * math.sqrt(max_ar))
                sy = max(0.89, mid / math.sqrt(max_ar))
            elif sy / sx > max_ar:
                mid = math.sqrt(sx * sy)
                sy = min(1.13, mid * math.sqrt(max_ar))
                sx = max(0.89, mid / math.sqrt(max_ar))

            arm_l = max(-42.0, min(26.0, self.s_arm_l.value))
            arm_l_dx = max(-8.5, min(15.0, self.s_arm_l_dx.value))
            arm_l_dy = max(-15.0, min(13.0, self.s_arm_l_dy.value))
            arm_l_sx = max(0.91, min(1.13, self.s_arm_l_sx.value))
            arm_l_sy = max(0.91, min(1.13, self.s_arm_l_sy.value))

            arm_r = max(-26.0, min(42.0, self.s_arm_r.value))
            arm_r_dx = max(-15.0, min(13.0, self.s_arm_r_dx.value))
            arm_r_dy = max(-15.0, min(13.0, self.s_arm_r_dy.value))
            arm_r_sx = max(0.91, min(1.13, self.s_arm_r_sx.value))
            arm_r_sy = max(0.91, min(1.13, self.s_arm_r_sy.value))

            foot_l = max(-30.0, min(42.0, self.s_foot_l.value))
            fl_dx_lo = -3.5 if foot_l < -10.0 else -9.0
            foot_l_dx = max(fl_dx_lo, min(11.0, self.s_foot_l_dx.value))
            foot_l_dy = max(-15.0, min(9.0, self.s_foot_l_dy.value))
            foot_l_sx = max(0.91, min(1.13, self.s_foot_l_sx.value))
            foot_l_sy = max(0.91, min(1.13, self.s_foot_l_sy.value))

            foot_r = max(-30.0, min(42.0, self.s_foot_r.value))
            foot_r_dx = max(-13.0, min(11.0, self.s_foot_r_dx.value))
            foot_r_dy = max(-15.0, min(9.0, self.s_foot_r_dy.value))
            foot_r_sx = max(0.91, min(1.13, self.s_foot_r_sx.value))
            foot_r_sy = max(0.91, min(1.13, self.s_foot_r_sy.value))

            crown_deg = max(-11.0, min(11.0, self.s_crown_deg.value))
            crown_dx = max(-6.5, min(6.5, self.s_crown_dx.value))
            crown_dy = max(-7.5, min(7.5, self.s_crown_dy.value))
            crown_sc = max(0.94, min(1.09, self.s_crown_sc.value))
            stamen_deg = max(-30.0, min(30.0, self.s_stamen_deg.value))
            stamen_sc = max(0.93, min(1.14, self.s_stamen_sc.value))
            face_dx = max(-15.0, min(19.0, self.s_face_dx.value))
            face_dy = max(-13.0, min(9.0, self.s_face_dy.value))
            mouth_y = max(0.62, min(1.25, self.s_mouth_y.value))
        else:
            bob_y = self.s_bob_y.value
            body_dx = self.s_body_dx.value
            body_tilt = self.s_tilt.value
            shear_x = self.s_shear_x.value
            sx = max(0.78, min(1.24, self.s_sx.value))
            sy = max(0.78, min(1.24, self.s_sy.value))

            arm_l = self.s_arm_l.value
            arm_l_dx = max(-12.0, min(16.0, self.s_arm_l_dx.value))
            arm_l_dy = max(-16.0, min(14.0, self.s_arm_l_dy.value))
            arm_l_sx = max(0.90, min(1.14, self.s_arm_l_sx.value))
            arm_l_sy = max(0.90, min(1.14, self.s_arm_l_sy.value))

            arm_r = self.s_arm_r.value
            arm_r_dx = max(-16.0, min(14.0, self.s_arm_r_dx.value))
            arm_r_dy = max(-16.0, min(14.0, self.s_arm_r_dy.value))
            arm_r_sx = max(0.90, min(1.14, self.s_arm_r_sx.value))
            arm_r_sy = max(0.90, min(1.14, self.s_arm_r_sy.value))

            foot_l = self.s_foot_l.value
            foot_l_dx = max(-10.0, min(12.0, self.s_foot_l_dx.value))
            foot_l_dy = max(-16.0, min(10.0, self.s_foot_l_dy.value))
            foot_l_sx = max(0.90, min(1.14, self.s_foot_l_sx.value))
            foot_l_sy = max(0.90, min(1.14, self.s_foot_l_sy.value))

            foot_r = self.s_foot_r.value
            foot_r_dx = max(-14.0, min(12.0, self.s_foot_r_dx.value))
            foot_r_dy = max(-16.0, min(10.0, self.s_foot_r_dy.value))
            foot_r_sx = max(0.90, min(1.14, self.s_foot_r_sx.value))
            foot_r_sy = max(0.90, min(1.14, self.s_foot_r_sy.value))

            crown_deg = self.s_crown_deg.value
            crown_dx = max(-12.0, min(12.0, self.s_crown_dx.value))
            if pose == "burrow_peek":
                crown_dy = self.s_crown_dy.value
            elif animal is not None:
                crown_dy = max(-24.0, min(24.0, self.s_crown_dy.value))
            else:
                crown_dy = max(-12.0, min(14.0, self.s_crown_dy.value))
            crown_sc = max(0.9, min(1.14, self.s_crown_sc.value))
            stamen_deg = max(-36.0, min(36.0, self.s_stamen_deg.value))
            stamen_sc = max(0.9, min(1.14, self.s_stamen_sc.value))
            face_dx = max(-16.0, min(20.0, self.s_face_dx.value))
            face_dy = max(-14.0, min(10.0, self.s_face_dy.value))
            mouth_y = max(0.35, min(1.35, self.s_mouth_y.value))

        # --------------------------------------------------------------
        # 2. Enlarged Exercise Framing & Clip-Free Safety Cushions
        # --------------------------------------------------------------
        if is_exercise:
            box_x, box_y, box_sz = 26.0, 34.0, 200.0
        else:
            box_x, box_y, box_sz = 22.0, 20.0, 214.0
        rig_to_base = box_sz / RIG_SRC_SIZE

        px_b = box_x + PIVOT_BODY[0] * rig_to_base
        py_b = box_y + PIVOT_BODY[1] * rig_to_base
        eff_bob_y = bob_y
        eff_body_dx = body_dx
        eff_sx, eff_sy = sx, sy
        if is_exercise and not is_custom_active and animal is None:
            min_x, max_x, min_y, max_y = self._estimate_rig_bounds(
                box_x,
                box_y,
                rig_to_base,
                px_b,
                py_b,
                eff_body_dx,
                eff_bob_y,
                body_tilt,
                shear_x,
                eff_sx,
                eff_sy,
                crown_deg,
                crown_dx,
                crown_dy,
                crown_sc,
                stamen_deg,
                stamen_sc,
                arm_l,
                arm_l_dx,
                arm_l_dy,
                arm_l_sx,
                arm_l_sy,
                arm_r,
                arm_r_dx,
                arm_r_dy,
                arm_r_sx,
                arm_r_sy,
                foot_l,
                foot_l_dx,
                foot_l_dy,
                foot_l_sx,
                foot_l_sy,
                foot_r,
                foot_r_dx,
                foot_r_dy,
                foot_r_sx,
                foot_r_sy,
            )
            # If extreme stretch/tilt span exceeds safe viewport height/width, gently shrink proportionally
            span_h = max_y - min_y
            span_w = max_x - min_x
            fit_k = 1.0
            if span_h > 242.0:
                fit_k = min(fit_k, 242.0 / span_h)
            if span_w > 240.0:
                fit_k = min(fit_k, 240.0 / span_w)
            if fit_k < 0.999:
                eff_sx *= fit_k
                eff_sy *= fit_k
                min_x, max_x, min_y, max_y = self._estimate_rig_bounds(
                    box_x,
                    box_y,
                    rig_to_base,
                    px_b,
                    py_b,
                    eff_body_dx,
                    eff_bob_y,
                    body_tilt,
                    shear_x,
                    eff_sx,
                    eff_sy,
                    crown_deg,
                    crown_dx,
                    crown_dy,
                    crown_sc,
                    stamen_deg,
                    stamen_sc,
                    arm_l,
                    arm_l_dx,
                    arm_l_dy,
                    arm_l_sx,
                    arm_l_sy,
                    arm_r,
                    arm_r_dx,
                    arm_r_dy,
                    arm_r_sx,
                    arm_r_sy,
                    foot_l,
                    foot_l_dx,
                    foot_l_dy,
                    foot_l_sx,
                    foot_l_sy,
                    foot_r,
                    foot_r_dx,
                    foot_r_dy,
                    foot_r_sx,
                    foot_r_sy,
                )

            # C1-smooth soft top cushion (starts gently at y < 14.0, asymptote 8.0 -> zero top clipping!)
            top_shift = 0.0
            if min_y < 14.0:
                over = 14.0 - min_y
                cushioned = 14.0 - 6.0 * (1.0 - math.exp(-over / 6.0))
                top_shift = cushioned - min_y
                eff_bob_y += top_shift
            # Soft bottom safety cushion (never pulls top back below 8.0; leaves crisp margin above 264.0)
            max_y_adj = max_y + top_shift
            min_y_adj = min_y + top_shift
            if max_y_adj > 246.0:
                over = max_y_adj - 246.0
                cushioned = 246.0 + 6.0 * (1.0 - math.exp(-over / 6.0))
                pull_up = min(max_y_adj - cushioned, max(0.0, min_y_adj - 8.0))
                eff_bob_y -= pull_up
            # Gentle horizontal safety bounds so big tilts/shears/reaches never clip 0..260
            if min_x < 12.0 and max_x <= 248.0:
                over = 12.0 - min_x
                cushioned = 12.0 - 6.0 * (1.0 - math.exp(-over / 6.0))
                eff_body_dx += cushioned - min_x
            elif max_x > 248.0 and min_x >= 12.0:
                over = max_x - 248.0
                cushioned = 248.0 + 6.0 * (1.0 - math.exp(-over / 6.0))
                eff_body_dx -= max_x - cushioned
            elif min_x < 12.0 and max_x > 248.0:
                eff_body_dx += (130.0 - 0.5 * (min_x + max_x)) * 0.5
        elif is_exercise and animal is not None:
            eff_bob_y = max(-22.0, min(14.0, eff_bob_y))
            eff_body_dx = max(-18.0, min(18.0, eff_body_dx))

        # --------------------------------------------------------------
        # 3. Ground Shadow & Aura
        # --------------------------------------------------------------
        shadow_cx = 130.0 + (-eff_body_dx if facing_right else eff_body_dx) * 0.65
        if pose != "grabbed":
            sh_scale = max(0.62, 1.0 + min(0.0, eff_bob_y) * 0.014)
            self._draw_ground_shadow(painter, sh_scale, cx=shadow_cx)
        else:
            self._draw_ground_shadow(painter, 0.50, alpha_mult=0.42, cx=shadow_cx)

        aura_target_pose = (
            "exercise"
            if is_exercise
            else (
                pose
                if pose
                in (
                    "remind_stand",
                    "memo_alert",
                    "happy",
                    "joy_hop",
                    "break_relax",
                    "petting_bliss",
                )
                else ""
            )
        )
        if aura_target_pose:
            self._last_aura_pose = aura_target_pose
        if snap_now or is_exercise:
            self._s_aura_alpha = 1.0 if aura_target_pose else 0.0
        else:
            target_aa = 1.0 if aura_target_pose else 0.0
            tau_a = 0.22 if target_aa > self._s_aura_alpha else 0.28
            self._s_aura_alpha += (target_aa - self._s_aura_alpha) * (
                1.0 - math.exp(-dt / tau_a)
            )
            if abs(target_aa - self._s_aura_alpha) < 0.008:
                self._s_aura_alpha = target_aa
        if self._s_aura_alpha > 0.01:
            painter.save()
            if self._s_aura_alpha < 0.999:
                painter.setOpacity(painter.opacity() * self._s_aura_alpha)
            self._draw_soft_aura(
                painter,
                (
                    "exercise"
                    if is_exercise
                    else (aura_target_pose or self._last_aura_pose)
                ),  # type: ignore[arg-type]
                t,
                exercise_anim_id=exercise_anim_id if is_exercise else "",
                exercise_step_progress=max(0.0, min(1.0, exercise_step_progress))
                if is_exercise
                else 0.0,
            )
            painter.restore()

        # Back-layer exercise coaching halo (e.g., breathing ring behind 菊花梨)
        if is_exercise and exercise_anim_id == "ex_belly_breath":
            self._draw_breath_halo(
                painter,
                exercise_step_phase,
                max(0.0, min(1.0, exercise_step_progress)),
                t,
                exercise_paused,
                render_scale=scale,
                frozen=exercise_frozen,
            )

        # --------------------------------------------------------------
        # 4. Render Active Character (Live 2.5D Custom OR 9-Layer Rig!)
        # --------------------------------------------------------------
        if is_custom_active:
            self._render_custom_sprite(
                painter,
                pose=pose,
                t=t,
                facing_right=facing_right,
                bob_y=eff_bob_y,
                body_dx=eff_body_dx,
                body_tilt=body_tilt,
                shear_x=shear_x,
                roll_deg=eff_roll_deg,
                sx=eff_sx,
                sy=eff_sy,
                burrow_depth=burrow_depth,
                rest_nest_depth=rest_nest_depth,
                is_exercise=is_exercise,
                exercise_anim_id=exercise_anim_id,
                exercise_paused=exercise_paused,
                exercise_frozen=exercise_frozen,
                render_scale=scale,
                dpr=dpr,
                use_live_gpu=use_live_gpu and not snap_immediate,
            )
        elif animal is not None:
            live_gx = self.s_gaze_x.value
            live_gy = self.s_gaze_y.value
            eff_gx = -live_gx if facing_right else live_gx
            eff_blink = (
                max(
                    blink,
                    self._exercise_auto_blink(
                        t,
                        exercise_anim_id,
                        exercise_step_phase,
                        exercise_paused or exercise_frozen,
                        snap_immediate,
                    ),
                )
                if is_exercise
                else blink
            )
            eff_blush = max(0.0, min(1.0, self.s_blush.value))
            st = AnimalRenderState(
                pose=pose,
                t=t,
                dt=dt,
                action_progress=max(0.0, min(1.0, action_progress)),
                blink=eff_blink,
                gaze_x=eff_gx,
                gaze_y=live_gy,
                facing_right=facing_right,
                bob_y=eff_bob_y,
                body_dx=eff_body_dx,
                body_tilt=body_tilt,
                shear_x=shear_x,
                roll_deg=eff_roll_deg,
                sx=eff_sx,
                sy=eff_sy,
                arm_l=arm_l,
                arm_l_dx=arm_l_dx * rig_to_base,
                arm_l_dy=arm_l_dy * rig_to_base,
                arm_l_sx=arm_l_sx,
                arm_l_sy=arm_l_sy,
                arm_r=arm_r,
                arm_r_dx=arm_r_dx * rig_to_base,
                arm_r_dy=arm_r_dy * rig_to_base,
                arm_r_sx=arm_r_sx,
                arm_r_sy=arm_r_sy,
                foot_l=foot_l,
                foot_l_dx=foot_l_dx * rig_to_base,
                foot_l_dy=foot_l_dy * rig_to_base,
                foot_l_sx=foot_l_sx,
                foot_l_sy=foot_l_sy,
                foot_r=foot_r,
                foot_r_dx=foot_r_dx * rig_to_base,
                foot_r_dy=foot_r_dy * rig_to_base,
                foot_r_sx=foot_r_sx,
                foot_r_sy=foot_r_sy,
                crown_deg=crown_deg,
                crown_dx=crown_dx * rig_to_base,
                crown_dy=crown_dy * rig_to_base,
                crown_sc=crown_sc,
                stamen_deg=stamen_deg,
                stamen_sc=stamen_sc,
                face_dx=face_dx * rig_to_base,
                face_dy=face_dy * rig_to_base,
                mouth_y=mouth_y,
                face_mode=face_mode,
                blush=eff_blush,
                burrow_depth=burrow_depth,
                rest_nest_depth=rest_nest_depth,
                hop_arc=hop_arc,
                hop_phase=hop_phase,
                is_exercise=is_exercise,
                exercise_anim_id=exercise_anim_id,
                exercise_step_phase=exercise_step_phase,
                exercise_step_progress=max(0.0, min(1.0, exercise_step_progress)),
                exercise_paused=exercise_paused,
                exercise_frozen=exercise_frozen,
                ex_breath_puff=(
                    self._ex_breath_puff
                    if (is_exercise and not exercise_paused and not exercise_frozen)
                    else 0.0
                ),
                ex_breath_phase=self._ex_breath_phase,
                use_live_gpu=(
                    use_live_gpu
                    if (not snap_immediate or getattr(animal, "style_key", "") in VECTOR_ANIMAL_STYLES)
                    else False
                ),
                render_scale=scale,
                dpr=dpr,
                custom_sway=self.s_custom_sway.value,
                custom_nod=self.s_custom_nod.value,
                custom_yaw=self.s_custom_yaw.value,
                custom_pitch=self.s_custom_pitch.value,
                poke_u=self._poke_uv[0],
                poke_v=self._poke_uv[1],
                poke_amp=max(0.0, min(1.4, abs(self.s_poke_amp.value))),
                poke_phase=self._poke_t,
                snap_immediate=snap_immediate,
            )
            painter.save()
            animal.draw_back_props(painter, st)
            painter.restore()
            painter.save()
            animal.draw_character(painter, st)
            painter.restore()
            painter.save()
            animal.draw_front_props(painter, st)
            painter.restore()
        else:
            assert rig is not None
            painter.save()
            if pose == "burrow_peek" and burrow_depth > 0.02:
                painter.setClipRect(QRectF(0.0, 0.0, BASE_W, 240.0))
            elif pose == "break_relax" and rest_nest_depth > 0.05:
                painter.setClipRect(QRectF(0.0, 0.0, BASE_W, 244.0))

            if facing_right:
                painter.translate(130.0, 0.0)
                painter.scale(-1.0, 1.0)
                painter.translate(-130.0, 0.0)

            painter.translate(px_b + eff_body_dx, py_b + eff_bob_y)

            # Full 360 cartwheel spin around pear center during roll_tumble!
            if abs(eff_roll_deg) > 0.1:
                cy_rel = (PIVOT_CENTER[1] - PIVOT_BODY[1]) * rig_to_base
                painter.translate(0.0, cy_rel)
                painter.rotate(eff_roll_deg)
                painter.translate(0.0, -cy_rel)

            painter.rotate(body_tilt)
            if abs(shear_x) > 1e-4:
                # Qt shear(sh, 0) maps (0, -H) -> (-sh*H, -H); negate so +shear_x leans screen-right matching +tilt
                painter.setTransform(QTransform().shear(-shear_x, 0.0), True)
            painter.scale(eff_sx, eff_sy)
            painter.translate(-px_b, -py_b)

            painter.translate(box_x, box_y)
            painter.scale(rig_to_base, rig_to_base)

            full_rect = QRectF(0.0, 0.0, RIG_SRC_SIZE, RIG_SRC_SIZE)

            def draw_bone(
                pix: QPixmap,
                pivot: tuple[float, float],
                deg: float = 0.0,
                dx: float = 0.0,
                dy: float = 0.0,
                b_sx: float = 1.0,
                b_sy: float = 1.0,
            ) -> None:
                crisp = self._get_crisp(pix, part_px)
                painter.save()
                painter.translate(pivot[0] + dx, pivot[1] + dy)
                if deg:
                    painter.rotate(deg)
                if b_sx != 1.0 or b_sy != 1.0:
                    painter.scale(b_sx, b_sy)
                painter.translate(-pivot[0], -pivot[1])
                painter.drawPixmap(full_rect, crisp, QRectF(crisp.rect()))
                painter.restore()

            # Layer 1 & 2: Back limbs
            draw_bone(
                rig.left_foot,
                PIVOT_L_FOOT,
                deg=foot_l,
                dx=foot_l_dx,
                dy=foot_l_dy,
                b_sx=foot_l_sx,
                b_sy=foot_l_sy,
            )
            draw_bone(
                rig.left_arm,
                PIVOT_L_ARM,
                deg=arm_l,
                dx=arm_l_dx,
                dy=arm_l_dy,
                b_sx=arm_l_sx,
                b_sy=arm_l_sy,
            )

            # Layer 3: Pear torso & clean cream face
            crisp_body = self._get_crisp(rig.body, part_px)
            painter.drawPixmap(full_rect, crisp_body, QRectF(crisp_body.rect()))

            # Layer 4: Live expressive face (subtle eyelid-blink transition outside exercise)
            live_gx = self.s_gaze_x.value
            live_gy = self.s_gaze_y.value
            eff_gx = -live_gx if facing_right else live_gx
            if snap_now or is_exercise:
                self._face_shown_mode = face_mode
                self._face_pending_mode = None
                self._face_blink_t = -1.0
                self._face_blink_val = 0.0
                draw_face_mode = face_mode
                face_tr_blink = 0.0
            else:
                target_fm = self._face_pending_mode or self._face_shown_mode
                if face_mode != target_fm:
                    if self._face_shown_mode == "happy":
                        # happy pixmap ignores blink -> swap & smoothly open eyelids
                        self._face_shown_mode = face_mode
                        self._face_pending_mode = None
                        self._face_blink_t = self._face_blink_dur * 0.5
                    else:
                        self._face_pending_mode = face_mode
                        if self._face_blink_t < 0.0:
                            self._face_blink_t = 0.0
                if self._face_blink_t >= 0.0:
                    self._face_blink_t += dt
                    u_fb = self._face_blink_t / max(0.06, self._face_blink_dur)
                    if self._face_pending_mode is not None and u_fb >= 0.5:
                        self._face_shown_mode = self._face_pending_mode
                        self._face_pending_mode = None
                    if u_fb >= 1.0:
                        self._face_blink_t = -1.0
                        self._face_blink_val = 0.0
                    else:
                        self._face_blink_val = math.sin(u_fb * math.pi)
                else:
                    self._face_blink_val = 0.0
                draw_face_mode = self._face_shown_mode
                face_tr_blink = self._face_blink_val
            eff_blink = (
                max(
                    blink,
                    self._exercise_auto_blink(
                        t,
                        exercise_anim_id,
                        exercise_step_phase,
                        exercise_paused or exercise_frozen,
                        snap_immediate,
                    ),
                )
                if is_exercise
                else max(blink, face_tr_blink)
            )
            eff_blush = max(0.0, min(1.0, self.s_blush.value))
            self._draw_live_face(
                painter,
                rig,
                part_px,
                draw_face_mode,
                eff_blink,
                t,
                eff_gx,
                live_gy,
                mouth_y,
                blush_boost=eff_blush,
                face_dx=face_dx,
                face_dy=face_dy,
                exercise_mode=is_exercise,
            )
            # Delicate translucent exhale breath puff anchored to her mouth!
            if (
                is_exercise
                and self._ex_breath_puff > 0.02
                and not exercise_paused
                and not exercise_frozen
            ):
                self._draw_exhale_puff(
                    painter,
                    self._ex_breath_puff,
                    self._ex_breath_phase,
                    t,
                    face_dx=face_dx,
                    face_dy=face_dy,
                )

            # Layer 5 & 6: Front limbs
            draw_bone(
                rig.right_foot,
                PIVOT_R_FOOT,
                deg=foot_r,
                dx=foot_r_dx,
                dy=foot_r_dy,
                b_sx=foot_r_sx,
                b_sy=foot_r_sy,
            )
            draw_bone(
                rig.right_arm,
                PIVOT_R_ARM,
                deg=arm_r,
                dx=arm_r_dx,
                dy=arm_r_dy,
                b_sx=arm_r_sx,
                b_sy=arm_r_sy,
            )

            # Layer 7 & 8: Flower Crown + Independent Springy Twin Golden Antennae!!
            painter.save()
            painter.translate(PIVOT_CROWN[0] + crown_dx, PIVOT_CROWN[1] + crown_dy)
            painter.rotate(crown_deg)
            if not is_exercise:
                crown_shear = max(
                    -0.085,
                    min(0.085, (crown_deg - stamen_deg * 0.35) * 0.0022),
                )
                if abs(crown_shear) > 1e-4:
                    painter.setTransform(QTransform().shear(-crown_shear, 0.0), True)
            painter.scale(crown_sc, crown_sc)
            painter.translate(-PIVOT_CROWN[0], -PIVOT_CROWN[1])

            crisp_crown = self._get_crisp(rig.crown, part_px)
            painter.drawPixmap(full_rect, crisp_crown, QRectF(crisp_crown.rect()))

            if not rig.stamen.isNull():
                draw_bone(
                    rig.stamen,
                    PIVOT_STAMEN,
                    deg=stamen_deg,
                    b_sx=stamen_sc,
                    b_sy=stamen_sc,
                )
            painter.restore()

            painter.restore()

        skip_juhuali_nest = animal is not None and animal.custom_handles_rest_nest()
        # Burrow earth mound overlay
        if pose == "burrow_peek" and burrow_depth > 0.05 and not skip_juhuali_nest:
            self._draw_burrow_mound(painter, burrow_depth)

        # Cozy earth-moss nest & curled pear-leaf blanket during co-rest nap!
        if pose == "break_relax" and rest_nest_depth > 0.05 and not skip_juhuali_nest:
            self._draw_rest_nest_and_blanket(painter, rest_nest_depth, t)

        # Dizzy orbiting stars above flower crown!
        if pose == "dizzy_spin":
            self._draw_dizzy_halo(painter, t)

        # Animated cute golden bumblebee (official lore!)
        if bee_pos is not None:
            self._draw_bumblebee(painter, bee_pos[0], bee_pos[1], bee_pos[2], t)

        # Tiny clean emotion icon pop (! / ? / sweat)
        if emotion_badge != "none":
            self._draw_emotion_badge(painter, emotion_badge, t)

        # Live physics particles (petals, hearts, notes, stars, pollen, dust)
        self._draw_particles(painter)

        # Front-layer coaching overlays for seated exercises (arrows, ripples, rhythm ring, firefly orb)
        if is_exercise:
            self._draw_exercise_overlay(
                painter,
                exercise_anim_id,
                exercise_step_phase,
                max(0.0, min(1.0, exercise_step_progress)),
                t,
                exercise_paused,
                render_scale=scale,
                suppress_orb=exercise_suppress_orb,
                suppress_ring=exercise_suppress_ring,
                frozen=exercise_frozen,
            )

        # Sleepy rising zZ (smoothly faded for paused sleepy and cozy break_relax nap!)
        z_active = pose == "sleepy" or (pose == "break_relax" and rest_nest_depth > 0.35)
        if z_active:
            self._s_z_color = (
                (52.0, 211.0, 153.0) if pose == "break_relax" else (56.0, 189.0, 248.0)
            )
        if snap_now:
            self._s_z_alpha = 1.0 if z_active else 0.0
        else:
            tz = 1.0 if z_active else 0.0
            self._s_z_alpha += (tz - self._s_z_alpha) * (1.0 - math.exp(-dt / 0.28))
            if abs(tz - self._s_z_alpha) < 0.008:
                self._s_z_alpha = tz
        if self._s_z_alpha > 0.01:
            cr, cg, cb = self._s_z_color
            for idx, sz in enumerate([8.5, 11.5, 14.0]):
                prog = (t * 0.36 + idx * 0.33) % 1.0
                zx = 194.0 + idx * 11.0 + math.sin(prog * 4.2 + idx) * 4.5
                zy = 72.0 - prog * 42.0
                al = int(math.sin(prog * math.pi) * 230 * self._s_z_alpha)
                self._draw_vector_z(
                    painter, zx, zy, sz, QColor(int(cr), int(cg), int(cb), al)
                )

        painter.restore()

    # ------------------------------------------------------------------
    # Live Expressive Face Renderer
    # ------------------------------------------------------------------
    def _draw_live_face(
        self,
        painter: QPainter,
        rig: RigBundle,
        part_px: int,
        mode: FaceMode,
        blink: float,
        t: float,
        gaze_x: float,
        gaze_y: float,
        mouth_scale_y: float,
        blush_boost: float = 0.0,
        face_dx: float = 0.0,
        face_dy: float = 0.0,
        exercise_mode: bool = False,
    ) -> None:
        full_rect = QRectF(0.0, 0.0, RIG_SRC_SIZE, RIG_SRC_SIZE)
        ink_brown = QColor("#4C2612")
        blush_col = QColor(246, 150, 134, 190)

        fdx = max(-15.0, min(19.0, face_dx))
        fdy = max(-13.0, min(9.0, face_dy))
        gaze_x_c = max(-1.0, min(1.0, gaze_x))
        gaze_y_c = max(-1.0, min(1.0, gaze_y))
        gx = gaze_x_c * (22.0 if exercise_mode else 13.0)
        gy = gaze_y_c * (15.0 if exercise_mode else 9.0)
        # Keep face sockets safely anchored inside the 3/4-left cream face cutout during exercise
        sock_gx = gx * (0.20 if exercise_mode else 0.40)
        sock_gy = gy * (0.18 if exercise_mode else 0.40)

        painter.save()
        if abs(fdx) > 0.01 or abs(fdy) > 0.01:
            painter.translate(fdx, fdy)

        if mode == "happy":
            if blush_boost > 0.04:
                painter.save()
                painter.translate(sock_gx, sock_gy)
                ba = int(min(1.0, blush_boost) * 118)
                for bx, by in [(364.0, 536.0), (512.0, 574.0)]:
                    bg = QRadialGradient(bx, by, 44.0)
                    bg.setColorAt(0.0, QColor(255, 146, 166, ba))
                    bg.setColorAt(0.6, QColor(255, 166, 178, int(ba * 0.45)))
                    bg.setColorAt(1.0, QColor(255, 146, 166, 0))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(bg))
                    painter.drawEllipse(QPointF(bx, by), 44.0, 26.0)
                painter.restore()

            crisp_eyes = self._get_crisp(rig.eyes_happy, part_px)
            painter.save()
            painter.translate(
                gx * (0.24 if exercise_mode else 0.45),
                gy * (0.22 if exercise_mode else 0.45),
            )
            painter.drawPixmap(full_rect, crisp_eyes, QRectF(crisp_eyes.rect()))
            painter.restore()

            crisp_mouth = self._get_crisp(rig.mouth_happy, part_px)
            painter.save()
            painter.translate(
                PIVOT_MOUTH[0] + gx * (0.18 if exercise_mode else 0.35),
                PIVOT_MOUTH[1] + gy * (0.16 if exercise_mode else 0.35),
            )
            painter.scale(1.0, mouth_scale_y)
            painter.translate(-PIVOT_MOUTH[0], -PIVOT_MOUTH[1])
            painter.drawPixmap(full_rect, crisp_mouth, QRectF(crisp_mouth.rect()))
            painter.restore()
            painter.restore()
            return

        painter.save()
        painter.translate(sock_gx, sock_gy)

        # Warm diagonal blush strokes (extra rosy during bliss/effort/flustered or exercise glow!)
        if mode in ("bliss", "effort", "flustered", "calm_closed") or blush_boost > 0.05:
            if mode in ("bliss", "effort", "flustered"):
                base_a = 155
            elif mode == "calm_closed":
                base_a = 112
            else:
                base_a = 0
            eff_a = min(200, int(base_a + blush_boost * (42 if base_a else 130)))
            for bx, by in [(364.0, 534.0), (512.0, 574.0)]:
                bg = QRadialGradient(bx, by, 44.0)
                bg.setColorAt(0.0, QColor(255, 148, 166, eff_a))
                bg.setColorAt(0.62, QColor(255, 170, 184, int(eff_a * 0.45)))
                bg.setColorAt(1.0, QColor(255, 148, 166, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(bg))
                painter.drawEllipse(QPointF(bx, by), 44.0, 27.0)

        painter.setPen(_pen(blush_col, 7.5))
        for x0, y0, x1, y1 in [
            (372, 540, 418, 502),
            (416, 546, 464, 514),
            (462, 558, 508, 530),
        ]:
            painter.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        if mode == "open":
            open_r = max(0.08, 1.0 - blink)
            gaze_mag = math.hypot(gaze_x_c, gaze_y_c)
            show_ex_sclera = exercise_mode and gaze_mag > 0.08
            for ex, ey, rot in [(358.0, 508.0, 14.0), (528.0, 552.0, 14.0)]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                if open_r <= 0.18:
                    arc = QPainterPath()
                    arc.moveTo(-26.0, 2.0)
                    arc.cubicTo(-8.0, 14.0, 8.0, 14.0, 26.0, 2.0)
                    painter.setPen(_pen(ink_brown, 10.0))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(arc)
                elif show_ex_sclera:
                    # Wide-range exercise eye tracking: crisp ivory sclera + sliding glossy iris!
                    outer_rx, outer_ry = 29.0, 34.0 * open_r
                    eye_clip = QPainterPath()
                    eye_clip.addEllipse(QPointF(0.0, 0.0), outer_rx, outer_ry)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor("#FFFDF9")))
                    painter.drawPath(eye_clip)

                    # Transform world gaze into rotated eye-local axes for exact directional tracking
                    rr = math.radians(-rot)
                    cr, sr = math.cos(rr), math.sin(rr)
                    ox_g = (gx * cr - gy * sr) * 0.70
                    oy_g = (gx * sr + gy * cr) * 0.70
                    iris_rx, iris_ry = 20.5, 25.5 * open_r

                    painter.save()
                    painter.setClipPath(eye_clip)
                    eg = QLinearGradient(ox_g, oy_g - iris_ry, ox_g, oy_g + iris_ry)
                    eg.setColorAt(0.0, QColor("#2C1206"))
                    eg.setColorAt(0.58, QColor("#5D2D14"))
                    eg.setColorAt(1.0, QColor("#AA6633"))
                    painter.setPen(_pen(ink_brown, 4.0))
                    painter.setBrush(QBrush(eg))
                    painter.drawEllipse(QPointF(ox_g, oy_g), iris_rx, iris_ry)

                    if open_r > 0.35:
                        rim_g = QRadialGradient(
                            QPointF(ox_g, oy_g + iris_ry * 0.42), iris_rx * 0.72
                        )
                        rim_g.setColorAt(0.0, QColor(255, 224, 152, int(145 * open_r)))
                        rim_g.setColorAt(0.65, QColor(246, 178, 92, int(70 * open_r)))
                        rim_g.setColorAt(1.0, QColor(246, 178, 92, 0))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(QBrush(rim_g))
                        painter.drawEllipse(
                            QPointF(ox_g, oy_g + iris_ry * 0.36), iris_rx * 0.68, iris_ry * 0.42
                        )

                    hi_a = int(min(1.0, max(0.0, (open_r - 0.18) / 0.42)) * 252)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(255, 255, 255, hi_a)))
                    painter.drawEllipse(
                        QPointF(-6.8 + ox_g, -8.5 * open_r + oy_g), 8.2, 7.2 * open_r
                    )
                    painter.drawEllipse(
                        QPointF(7.6 + ox_g, 8.8 * open_r + oy_g), 4.2, 3.8 * open_r
                    )
                    painter.restore()

                    # Crisp outer eye outline + anchored eyelashes
                    painter.setPen(_pen(ink_brown, 6.2))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(eye_clip)
                    painter.setPen(_pen(ink_brown, 9.0))
                    painter.drawLine(
                        QPointF(-outer_rx - 4, -outer_ry * 0.45),
                        QPointF(-outer_rx + 4, -outer_ry * 0.25),
                    )
                    painter.drawLine(
                        QPointF(outer_rx + 6, -outer_ry * 0.45),
                        QPointF(outer_rx - 2, -outer_ry * 0.25),
                    )
                else:
                    rx, ry = 26.5, 32.5 * open_r
                    ox_g, oy_g = gx * 0.52, gy * 0.52
                    eg = QLinearGradient(0.0, -ry, 0.0, ry)
                    eg.setColorAt(0.0, QColor("#361709"))
                    eg.setColorAt(0.58, QColor("#633217"))
                    eg.setColorAt(1.0, QColor("#AA6633"))
                    painter.setPen(_pen(ink_brown, 5.5))
                    painter.setBrush(QBrush(eg))
                    painter.drawEllipse(QPointF(ox_g, oy_g), rx, ry)

                    # Warm jewel-like lower iris glow crescent (alive glossy Live2D eyes!)
                    if open_r > 0.35:
                        rim_g = QRadialGradient(
                            QPointF(ox_g, oy_g + ry * 0.42), rx * 0.72
                        )
                        rim_g.setColorAt(0.0, QColor(255, 224, 152, int(135 * open_r)))
                        rim_g.setColorAt(0.65, QColor(246, 178, 92, int(65 * open_r)))
                        rim_g.setColorAt(1.0, QColor(246, 178, 92, 0))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(QBrush(rim_g))
                        painter.drawEllipse(
                            QPointF(ox_g, oy_g + ry * 0.36), rx * 0.68, ry * 0.42
                        )

                    painter.setPen(_pen(ink_brown, 9.0))
                    painter.drawLine(QPointF(-rx - 4, -ry * 0.45), QPointF(-rx + 4, -ry * 0.25))
                    painter.drawLine(QPointF(rx + 6, -ry * 0.45), QPointF(rx - 2, -ry * 0.25))

                    # Specular sparkle highlights (soften gently during blink)
                    hi_a = int(min(1.0, max(0.0, (open_r - 0.18) / 0.42)) * 250)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(255, 255, 255, hi_a)))
                    painter.drawEllipse(
                        QPointF(-8.2 + ox_g, -10.5 * open_r + oy_g), 9.8, 8.6 * open_r
                    )
                    painter.drawEllipse(
                        QPointF(9.2 + ox_g, 11.0 * open_r + oy_g), 5.0, 4.6 * open_r
                    )
                    # Tiny secondary pinpoint glint for extra liveliness
                    if open_r > 0.65:
                        painter.drawEllipse(
                            QPointF(7.5 + ox_g, -13.0 * open_r + oy_g), 3.0, 2.8 * open_r
                        )
                painter.restore()

            crisp_mouth = self._get_crisp(rig.mouth_happy, part_px)
            painter.save()
            painter.translate(PIVOT_MOUTH[0], PIVOT_MOUTH[1])
            painter.scale(0.84, max(0.42, mouth_scale_y * 0.78))
            painter.translate(-PIVOT_MOUTH[0], -PIVOT_MOUTH[1])
            painter.drawPixmap(full_rect, crisp_mouth, QRectF(crisp_mouth.rect()))
            painter.restore()

        elif mode == "calm_closed":
            # Peaceful downward-curved closed eyelids (soft U-arcs + delicate outer lashes) + serene smile
            for ex, ey, rot, side in [
                (358.0, 512.0, 14.0, -1.0),
                (528.0, 554.0, 14.0, 1.0),
            ]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                # Subtle soft upper eyelid crease tint
                crease = QPainterPath()
                crease.moveTo(-22.0, -11.0)
                crease.cubicTo(-7.0, 2.0, 7.0, 2.0, 22.0, -11.0)
                painter.setPen(_pen(QColor(186, 134, 96, 72), 4.8))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(crease)
                # Relaxed downward-curved closed eyelid arc
                arc = QPainterPath()
                arc.moveTo(-27.0, -4.0)
                arc.cubicTo(-10.0, 15.0, 10.0, 15.0, 27.0, -4.0)
                painter.setPen(_pen(ink_brown, 9.5))
                painter.drawPath(arc)
                # Delicate outer eyelashes
                ox_l = side * 24.0
                painter.setPen(_pen(ink_brown, 5.8))
                painter.drawLine(QPointF(ox_l, -1.0), QPointF(ox_l + side * 9.0, 5.0))
                painter.drawLine(QPointF(ox_l - side * 4.0, 4.0), QPointF(ox_l + side * 4.5, 10.5))
                painter.restore()

            # Calm serene small smile (no snot bubble, no giggling ^ ^)
            smile = QPainterPath()
            smile.moveTo(412.0, 588.0)
            smile.cubicTo(422.0, 602.0, 446.0, 602.0, 456.0, 588.0)
            painter.setPen(_pen(ink_brown, 8.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(smile)

        elif mode == "bliss":
            # Joyful curved ^ ^ smiling eyes + cute cat-smile ω
            for ex, ey, rot in [(358.0, 510.0, 14.0), (528.0, 552.0, 14.0)]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                arc = QPainterPath()
                arc.moveTo(-26.0, 8.0)
                arc.cubicTo(-10.0, -18.0, 10.0, -18.0, 26.0, 8.0)
                painter.setPen(_pen(ink_brown, 10.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(arc)
                painter.restore()
            # Cute cat smile ω (or humming open mouth!)
            if mouth_scale_y > 0.95:
                crisp_mouth = self._get_crisp(rig.mouth_happy, part_px)
                painter.save()
                painter.translate(PIVOT_MOUTH[0], PIVOT_MOUTH[1])
                painter.scale(0.82, mouth_scale_y * 0.85)
                painter.translate(-PIVOT_MOUTH[0], -PIVOT_MOUTH[1])
                painter.drawPixmap(full_rect, crisp_mouth, QRectF(crisp_mouth.rect()))
                painter.restore()
            else:
                m = QPainterPath()
                m.moveTo(400.0, 586.0)
                m.cubicTo(412.0, 608.0, 426.0, 602.0, 434.0, 588.0)
                m.cubicTo(442.0, 602.0, 456.0, 608.0, 468.0, 588.0)
                painter.setPen(_pen(ink_brown, 8.5))
                painter.drawPath(m)

        elif mode == "effort":
            # Adorable determined > < scrunched effort eyes + cute determined ω mouth!
            for ex, ey, rot, side in [
                (358.0, 510.0, 14.0, -1.0),
                (528.0, 552.0, 14.0, 1.0),
            ]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                ch = QPainterPath()
                if side < 0.0:
                    # Left eye: '>' pointing inward right
                    ch.moveTo(-21.0, -15.0)
                    ch.quadTo(12.0, -2.0, 18.0, 0.0)
                    ch.quadTo(12.0, 4.0, -21.0, 15.0)
                else:
                    # Right eye: '<' pointing inward left
                    ch.moveTo(21.0, -15.0)
                    ch.quadTo(-12.0, -2.0, -18.0, 0.0)
                    ch.quadTo(-12.0, 4.0, 21.0, 15.0)
                painter.setPen(_pen(ink_brown, 10.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(ch)
                painter.restore()
            m = QPainterPath()
            m.moveTo(404.0, 588.0)
            m.cubicTo(414.0, 603.0, 426.0, 599.0, 434.0, 588.0)
            m.cubicTo(442.0, 599.0, 454.0, 603.0, 464.0, 588.0)
            painter.setPen(_pen(ink_brown, 8.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(m)

        elif mode == "flustered":
            # Panicked cute >< / O_o shooing the bumblebee!
            for ex, ey in [(356.0, 506.0), (528.0, 550.0)]:
                painter.setPen(_pen(ink_brown, 8.0))
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(QPointF(ex, ey), 28.0, 30.0)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(ink_brown))
                painter.drawEllipse(QPointF(ex + gx * 0.65, ey + gy * 0.65), 11.0, 12.0)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(QPointF(ex + gx * 0.65 - 4, ey + gy * 0.65 - 4), 4.0, 4.0)
            wavy = QPainterPath()
            wavy.moveTo(398.0, 594.0)
            wavy.cubicTo(414.0, 576.0, 426.0, 578.0, 436.0, 592.0)
            wavy.cubicTo(446.0, 578.0, 458.0, 578.0, 472.0, 596.0)
            painter.setPen(_pen(ink_brown, 8.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(wavy)

        elif mode == "shocked":
            for ex, ey in [(356.0, 506.0), (528.0, 550.0)]:
                painter.setPen(_pen(ink_brown, 8.0))
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(QPointF(ex, ey), 30.0, 32.0)
                jit = math.sin(t * 28.0) * 3.5
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(ink_brown))
                painter.drawEllipse(QPointF(ex + jit, ey), 10.0, 11.0)
            painter.setPen(_pen(ink_brown, 7.0))
            painter.setBrush(QBrush(QColor("#F39D65")))
            painter.drawEllipse(QPointF(434.0, 594.0), 22.0, 26.0)

        elif mode == "dizzy":
            # Spinning spiral @_@ eyes!
            for ex, ey in [(358.0, 508.0), (528.0, 550.0)]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(t * 280.0)
                sp = QPainterPath()
                for i in range(40):
                    a = i * 0.36
                    r = i * 0.72
                    px, py = math.cos(a) * r, math.sin(a) * r
                    if i == 0:
                        sp.moveTo(px, py)
                    else:
                        sp.lineTo(px, py)
                painter.setPen(_pen(ink_brown, 6.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(sp)
                painter.restore()
            wavy = QPainterPath()
            wavy.moveTo(400.0, 594.0)
            wavy.cubicTo(418.0, 580.0, 448.0, 608.0, 468.0, 592.0)
            painter.setPen(_pen(ink_brown, 8.0))
            painter.drawPath(wavy)

        elif mode == "yawn":
            # Cute scrunched sleepy eyes with tiny tear glint + big oval yawn mouth!
            for ex, ey, rot in [(358.0, 512.0, 14.0), (528.0, 554.0, 14.0)]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                arc = QPainterPath()
                arc.moveTo(-25.0, -2.0)
                arc.cubicTo(-8.0, 14.0, 8.0, 14.0, 25.0, -2.0)
                painter.setPen(_pen(ink_brown, 9.5))
                painter.drawPath(arc)
                # Tiny sleepy tear drop at outer corner
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(150, 224, 255, 220)))
                painter.drawEllipse(QPointF(24.0, 8.0), 7.5, 6.5)
                painter.restore()
            painter.setPen(_pen(ink_brown, 7.5))
            painter.setBrush(QBrush(QColor("#E87C5C")))
            painter.drawEllipse(QPointF(434.0, 596.0), 28.0, 34.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#FCA58C")))
            painter.drawEllipse(QPointF(434.0, 610.0), 18.0, 14.0)

        elif mode == "cry":
            vib = math.sin(t * 24.0) * 3.0
            for ex, ey, side in [(356.0, 508.0, -1), (528.0, 552.0, 1)]:
                painter.setPen(_pen(ink_brown, 7.5))
                painter.setBrush(QBrush(QColor("#5C2E14")))
                painter.drawEllipse(QPointF(ex, ey + vib * 0.5), 27.0, 29.0)
                tg = QLinearGradient(ex, ey - 10, ex, ey + 28)
                tg.setColorAt(0.0, QColor(186, 240, 255, 80))
                tg.setColorAt(0.55, QColor(156, 232, 255, 230))
                tg.setColorAt(1.0, QColor(235, 252, 255, 250))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(tg))
                painter.drawEllipse(QPointF(ex, ey + 11.0), 22.0, 14.0)
                painter.setBrush(QBrush(QColor("#FFFFFF")))
                painter.drawEllipse(QPointF(ex - 8.0, ey - 9.0), 9.0, 8.5)
                drop_p = (t * 1.4 + (0.0 if side < 0 else 0.5)) % 1.0
                dx = ex + side * (22.0 + drop_p * 18.0)
                dy = ey + 24.0 + drop_p * 65.0
                al = int(math.sin(drop_p * math.pi) * 235)
                td = QPainterPath()
                td.moveTo(dx, dy - 14.0)
                td.cubicTo(dx + 12.0, dy + 2.0, dx + 10.0, dy + 16.0, dx, dy + 16.0)
                td.cubicTo(dx - 10.0, dy + 16.0, dx - 12.0, dy + 2.0, dx, dy - 14.0)
                painter.setBrush(QBrush(QColor(135, 224, 255, al)))
                painter.drawPath(td)

            wavy = QPainterPath()
            wavy.moveTo(394.0, 594.0 + vib)
            wavy.cubicTo(410.0, 578.0, 424.0, 578.0, 434.0, 592.0 - vib)
            wavy.cubicTo(446.0, 578.0, 460.0, 580.0, 474.0, 598.0 + vib)
            painter.setPen(_pen(ink_brown, 8.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(wavy)

        elif mode == "sleepy":
            # Soft rosy sleeping cheeks
            for bx, by in [(364.0, 536.0), (512.0, 576.0)]:
                bg = QRadialGradient(bx, by, 40.0)
                bg.setColorAt(0.0, QColor(255, 152, 170, 115))
                bg.setColorAt(1.0, QColor(255, 152, 170, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(bg))
                painter.drawEllipse(QPointF(bx, by), 40.0, 24.0)

            for ex, ey, rot in [(358.0, 512.0, 14.0), (528.0, 554.0, 14.0)]:
                painter.save()
                painter.translate(ex, ey)
                painter.rotate(rot)
                arc = QPainterPath()
                arc.moveTo(-26.0, -4.0)
                arc.cubicTo(-8.0, 15.0, 8.0, 15.0, 26.0, -4.0)
                painter.setPen(_pen(ink_brown, 9.0))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(arc)
                painter.restore()

            breath = math.sin(t * 1.15)
            r_m = 10.5 + breath * 2.8
            painter.setPen(_pen(ink_brown, 6.5))
            painter.setBrush(QBrush(QColor("#F2A072")))
            painter.drawEllipse(QPointF(434.0, 592.0), r_m, r_m * 1.1)

            # Delicate translucent breathing sleep bubble near right mouth corner
            bub_r = 14.0 + 9.0 * (0.5 + 0.5 * breath)
            bx_c, by_c = 456.0 + bub_r * 0.45, 586.0 - bub_r * 0.22
            bub_g = QRadialGradient(bx_c - bub_r * 0.25, by_c - bub_r * 0.25, bub_r * 1.15)
            bub_g.setColorAt(0.0, QColor(255, 255, 255, 210))
            bub_g.setColorAt(0.55, QColor(186, 238, 255, 125))
            bub_g.setColorAt(1.0, QColor(125, 211, 252, 165))
            painter.setPen(_pen(QColor(125, 211, 252, 195), 4.0))
            painter.setBrush(QBrush(bub_g))
            painter.drawEllipse(QPointF(bx_c, by_c), bub_r, bub_r * 0.94)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 225)))
            painter.drawEllipse(
                QPointF(bx_c - bub_r * 0.30, by_c - bub_r * 0.30),
                bub_r * 0.24,
                bub_r * 0.18,
            )

        painter.restore()
        painter.restore()

    def _draw_exhale_puff(
        self,
        painter: QPainter,
        strength: float,
        puff_phase: float,
        t: float,
        face_dx: float = 0.0,
        face_dy: float = 0.0,
    ) -> None:
        """Draw soft, poetic exhale breath wisps emerging cleanly outside 菊花梨's cheek (rig space)."""
        s = max(0.0, min(1.0, strength))
        if s <= 0.02:
            return
        painter.save()
        # Start near her left mouth corner (404, 594) and drift smoothly forward-left past her cheek!
        mx, my = 398.0 + max(-15.0, min(19.0, face_dx)), 594.0 + max(-13.0, min(9.0, face_dy))
        is_normal = self._style == "juhuali_normal"
        mist_rgb = (255, 224, 178) if is_normal else (142, 236, 232)
        curl_rgb = (240, 178, 96) if is_normal else (56, 198, 196)

        # 3 staggered soft billowing mist puffs drifting into open air beside her cheek
        for idx in range(3):
            q = max(0.0, min(1.0, puff_phase * 1.32 - idx * 0.14))
            if q <= 0.02 or q >= 0.99:
                continue
            al = math.sin(q * math.pi) * s
            px = mx - 44.0 - q * (155.0 + idx * 34.0)
            py = my + 12.0 + q * 18.0 - math.sin(q * math.pi * 1.25 + idx) * 20.0
            rx = (28.0 + q * 46.0) * (1.0 - idx * 0.08)
            ry = rx * 0.72
            g = QRadialGradient(QPointF(px, py), rx)
            g.setColorAt(0.0, QColor(255, 255, 255, int(210 * al)))
            g.setColorAt(0.48, QColor(mist_rgb[0], mist_rgb[1], mist_rgb[2], int(165 * al)))
            g.setColorAt(1.0, QColor(mist_rgb[0], mist_rgb[1], mist_rgb[2], 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(g))
            painter.drawEllipse(QPointF(px, py), rx, ry)

        # Delicate layered swirling airflow curl (readable on both Light & Dark themes!)
        wq = max(0.0, min(1.0, puff_phase))
        wa = math.sin(wq * math.pi) * s
        if wa > 0.05:
            reach = 66.0 + wq * 145.0
            wob = math.sin(t * 4.5) * 9.0
            curl = QPainterPath()
            curl.moveTo(mx - 24.0, my + 8.0)
            curl.cubicTo(
                mx - reach * 0.45,
                my + 26.0 + wob,
                mx - reach * 0.78,
                my - 14.0 - wob * 0.6,
                mx - reach,
                my + 6.0,
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(_pen(QColor(255, 255, 255, int(190 * wa)), 13.0))
            painter.drawPath(curl)
            painter.setPen(
                _pen(QColor(curl_rgb[0], curl_rgb[1], curl_rgb[2], int(175 * wa)), 6.2)
            )
            painter.drawPath(curl)

        painter.restore()

    # ------------------------------------------------------------------
    # Props, Creatures, Emotion Badges & Particles
    # ------------------------------------------------------------------
    def _draw_bumblebee(
        self, painter: QPainter, x: float, y: float, facing: float, t: float
    ) -> None:
        """Adorable tiny animated golden bumblebee buzzing near her flower (official lore!)."""
        painter.save()
        painter.translate(x, y)
        if facing < 0:
            painter.scale(-1.0, 1.0)
        flap = math.sin(t * 48.0) * 26.0

        # Fluttering translucent white-blue wings
        for wx, wy, ang in [(-2.0, -7.0, -24.0 + flap), (2.0, -7.0, 18.0 - flap)]:
            painter.save()
            painter.translate(wx, wy)
            painter.rotate(ang)
            painter.setPen(_pen(QColor(130, 180, 215, 190), 1.1))
            painter.setBrush(QBrush(QColor(232, 248, 255, 200)))
            painter.drawEllipse(QPointF(0.0, -5.0), 4.5, 7.0)
            painter.restore()

        # Plump round yellow bee body + dark brown stripes
        body = QRectF(-10.0, -6.5, 20.0, 13.0)
        painter.setPen(_pen(QColor("#4C2612"), 1.6))
        painter.setBrush(QBrush(QColor("#FDE047")))
        painter.drawEllipse(body)

        # Stripes clipped to bee body
        clip = QPainterPath()
        clip.addEllipse(body)
        painter.save()
        painter.setClipPath(clip)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#4C2612")))
        painter.drawRect(QRectF(-5.0, -8.0, 3.4, 16.0))
        painter.drawRect(QRectF(1.0, -8.0, 3.4, 16.0))
        painter.restore()

        painter.setPen(_pen(QColor("#4C2612"), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(body)

        # Cute dot eye + rosy cheek
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#2D180A")))
        painter.drawEllipse(QPointF(6.5, -1.5), 1.5, 1.5)
        painter.setBrush(QBrush(QColor(251, 113, 133, 180)))
        painter.drawEllipse(QPointF(6.2, 1.8), 1.8, 1.2)
        painter.restore()

    def _draw_dizzy_halo(self, painter: QPainter, t: float) -> None:
        """Orbiting golden stars circling above her blossom when dizzy."""
        cx, cy = 130.0, 42.0
        for i in range(3):
            ang = t * 4.2 + i * (math.pi * 2.0 / 3.0)
            sx = cx + math.cos(ang) * 46.0
            sy = cy + math.sin(ang) * 11.0
            r = 6.5 + math.sin(ang) * 1.8
            star = QPainterPath()
            star.moveTo(sx, sy - r)
            star.quadTo(sx, sy, sx + r, sy)
            star.quadTo(sx, sy, sx, sy + r)
            star.quadTo(sx, sy, sx - r, sy)
            star.quadTo(sx, sy, sx, sy - r)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#FACC15") if i % 2 == 0 else QColor("#38BDF8")))
            painter.drawPath(star)

    def _draw_emotion_badge(
        self, painter: QPainter, badge: Literal["excl", "quest", "sweat"], t: float
    ) -> None:
        pop = 1.0 + 0.1 * math.sin(t * 10.0)
        painter.save()
        if badge == "sweat":
            # Cute anime sweat drop sliding down beside her head
            dy = (t * 14.0) % 10.0
            sx, sy = 44.0, 108.0 + dy
            drop = QPainterPath()
            drop.moveTo(sx, sy - 9.0)
            drop.cubicTo(sx + 7.0, sy + 1.0, sx + 6.0, sy + 9.0, sx, sy + 9.0)
            drop.cubicTo(sx - 6.0, sy + 9.0, sx - 7.0, sy + 1.0, sx, sy - 9.0)
            painter.setPen(_pen(QColor("#0284C7"), 1.3))
            painter.setBrush(QBrush(QColor("#BAE6FD")))
            painter.drawPath(drop)
        elif badge == "excl":
            painter.translate(42.0, 62.0)
            painter.scale(pop, pop)
            painter.setPen(_pen(QColor("#FFFFFF"), 4.6))
            painter.drawLine(QPointF(0.0, -10.0), QPointF(0.0, 2.0))
            painter.drawEllipse(QPointF(0.0, 8.5), 2.4, 2.4)
            painter.setPen(_pen(QColor("#F43F5E"), 2.8))
            painter.drawLine(QPointF(0.0, -10.0), QPointF(0.0, 2.0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#F43F5E")))
            painter.drawEllipse(QPointF(0.0, 8.5), 2.2, 2.2)
        elif badge == "quest":
            painter.translate(44.0, 64.0)
            painter.scale(pop, pop)
            q = QPainterPath()
            q.moveTo(-4.0, -7.0)
            q.cubicTo(-4.0, -13.0, 5.0, -13.0, 5.0, -6.5)
            q.cubicTo(5.0, -2.5, 0.0, -1.5, 0.0, 2.5)
            painter.setPen(_pen(QColor("#FFFFFF"), 4.5))
            painter.drawPath(q)
            painter.setPen(_pen(QColor("#0EA5E9"), 2.5))
            painter.drawPath(q)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#0EA5E9")))
            painter.drawEllipse(QPointF(0.0, 8.5), 2.0, 2.0)
        painter.restore()

    def _draw_particles(self, painter: QPainter) -> None:
        for p in self._particles:
            prog = p.age / max(0.01, p.lifetime)
            alpha = int(max(0.0, min(1.0, math.sin(prog * math.pi))) * 235)
            # Softly dissolve particles before entering the top headroom margin (zero edge clipping!)
            if p.y < 26.0:
                alpha = int(alpha * max(0.0, min(1.0, (p.y - 16.0) / 10.0)))
            if alpha <= 2:
                continue
            col = QColor(p.color)
            col.setAlpha(alpha)
            painter.save()
            painter.translate(p.x, p.y)
            painter.rotate(p.rot)
            r = p.size
            if p.kind == "petal":
                pt = QPainterPath()
                pt.moveTo(0.0, -r)
                pt.cubicTo(r * 0.82, -r * 0.32, r * 0.62, r * 0.88, 0.0, r)
                pt.cubicTo(-r * 0.62, r * 0.88, -r * 0.82, -r * 0.32, 0.0, -r)
                pg = QLinearGradient(0.0, -r, 0.0, r)
                hi = QColor(255, 255, 255, min(245, int(alpha * 0.95)))
                pg.setColorAt(0.0, hi)
                pg.setColorAt(0.45, col)
                pg.setColorAt(1.0, col.darker(108))
                painter.setPen(_pen(QColor(82, 112, 102, int(alpha * 0.35)), 0.7))
                painter.setBrush(QBrush(pg))
                painter.drawPath(pt)
            elif p.kind == "heart":
                h = QPainterPath()
                h.moveTo(0.0, r * 0.75)
                h.cubicTo(-r * 1.1, r * 0.1, -r * 1.1, -r * 0.8, 0.0, -r * 0.25)
                h.cubicTo(r * 1.1, -r * 0.8, r * 1.1, r * 0.1, 0.0, r * 0.75)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(col))
                painter.drawPath(h)
            elif p.kind == "note":
                # Crisp vector eighth note ♪ with subtle luminous halo
                glow_c = QColor(col.red(), col.green(), col.blue(), int(alpha * 0.28))
                painter.setPen(_pen(glow_c, 4.0))
                painter.drawLine(QPointF(2.5, 4.0), QPointF(2.5, -r))
                painter.drawLine(QPointF(2.5, -r), QPointF(r * 0.85, -r * 0.55))
                painter.setPen(_pen(col, 1.9))
                painter.drawLine(QPointF(2.5, 4.0), QPointF(2.5, -r))
                painter.drawLine(QPointF(2.5, -r), QPointF(r * 0.85, -r * 0.55))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(col))
                painter.drawEllipse(QPointF(-0.5, 4.5), 3.4, 2.5)
            elif p.kind == "star":
                # Soft luminous sparkle aura + crisp 4-point diamond star
                sg = QRadialGradient(QPointF(0.0, 0.0), r * 1.55)
                sg.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), int(alpha * 0.48)))
                sg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(sg))
                painter.drawEllipse(QPointF(0.0, 0.0), r * 1.55, r * 1.55)
                st = QPainterPath()
                st.moveTo(0.0, -r)
                st.quadTo(0.0, 0.0, r, 0.0)
                st.quadTo(0.0, 0.0, 0.0, r)
                st.quadTo(0.0, 0.0, -r, 0.0)
                st.quadTo(0.0, 0.0, 0.0, -r)
                painter.setBrush(QBrush(col))
                painter.drawPath(st)
                painter.setBrush(QBrush(QColor(255, 255, 255, int(alpha * 0.85))))
                painter.drawEllipse(QPointF(0.0, 0.0), r * 0.24, r * 0.24)
            elif p.kind == "pollen":
                # Dreamy glowing fairy-pollen mote with soft radial bloom
                mg = QRadialGradient(QPointF(0.0, 0.0), r * 2.1)
                mg.setColorAt(0.0, QColor(255, 255, 255, int(alpha * 0.92)))
                mg.setColorAt(0.42, QColor(col.red(), col.green(), col.blue(), int(alpha * 0.78)))
                mg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(mg))
                painter.drawEllipse(QPointF(0.0, 0.0), r * 2.1, r * 2.1)
            else:  # dust
                dg = QRadialGradient(QPointF(0.0, 0.0), r * 1.2)
                dg.setColorAt(0.0, col)
                dg.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(dg))
                painter.drawEllipse(QPointF(0.0, 0.0), r * 1.2, r * 1.2)
            painter.restore()

    def _draw_burrow_mound(self, painter: QPainter, depth: float) -> None:
        al = int(min(1.0, depth * 1.4) * 230)
        painter.save()
        mound = QPainterPath()
        mound.moveTo(64.0, 244.0)
        mound.cubicTo(78.0, 218.0, 182.0, 218.0, 196.0, 244.0)
        mound.cubicTo(170.0, 252.0, 90.0, 252.0, 64.0, 244.0)
        mound.closeSubpath()
        mg = QLinearGradient(130.0, 218.0, 130.0, 252.0)
        mg.setColorAt(0.0, QColor(148, 198, 108, al))
        mg.setColorAt(0.45, QColor(156, 128, 92, al))
        mg.setColorAt(1.0, QColor(122, 96, 68, al))
        painter.setPen(_pen(QColor(72, 96, 60, int(al * 0.7)), 1.6))
        painter.setBrush(QBrush(mg))
        painter.drawPath(mound)
        painter.setPen(_pen(QColor(112, 168, 76, al), 2.2))
        for gx, dir_x in [(76.0, -1.0), (184.0, 1.0)]:
            tuft = QPainterPath()
            tuft.moveTo(gx, 236.0)
            tuft.quadTo(gx + dir_x * 4.0, 224.0, gx + dir_x * 10.0, 220.0)
            tuft.moveTo(gx + dir_x * 4.0, 238.0)
            tuft.quadTo(gx + dir_x * 10.0, 229.0, gx + dir_x * 16.0, 228.0)
            painter.drawPath(tuft)
        painter.restore()

    def _draw_rest_nest_and_blanket(
        self, painter: QPainter, depth: float, t: float
    ) -> None:
        """Draw cozy earth-moss nest mound and breathing curled pear-leaf blanket."""
        d = max(0.0, min(1.0, depth))
        al = int(min(1.0, d * 1.35) * 242)
        br_dy = math.sin(t * 1.15) * 1.8 * d
        slide_y = (1.0 - d) * 18.0
        is_normal = self._style == "juhuali_normal"

        painter.save()
        painter.translate(0.0, slide_y)

        # 1. Soft earth-moss nest cushion at the base (y = 218..252)
        mound = QPainterPath()
        mound.moveTo(46.0, 245.0)
        mound.cubicTo(64.0, 217.0, 188.0, 217.0, 204.0, 245.0)
        mound.cubicTo(174.0, 254.0, 76.0, 254.0, 46.0, 245.0)
        mound.closeSubpath()
        mg = QLinearGradient(130.0, 218.0, 130.0, 254.0)
        mg.setColorAt(0.0, QColor(148, 202, 114, al))
        mg.setColorAt(0.45, QColor(156, 128, 92, al))
        mg.setColorAt(1.0, QColor(118, 92, 64, al))
        painter.setPen(_pen(QColor(70, 94, 58, int(al * 0.72)), 1.6))
        painter.setBrush(QBrush(mg))
        painter.drawPath(mound)

        # Side grass tufts
        painter.setPen(_pen(QColor(108, 168, 78, al), 2.1))
        for gx, dir_x in [(58.0, -1.0), (192.0, 1.0)]:
            tuft = QPainterPath()
            tuft.moveTo(gx, 237.0)
            tuft.quadTo(gx + dir_x * 4.0, 224.0, gx + dir_x * 10.0, 220.0)
            tuft.moveTo(gx + dir_x * 4.0, 239.0)
            tuft.quadTo(gx + dir_x * 10.0, 230.0, gx + dir_x * 16.0, 229.0)
            painter.drawPath(tuft)

        # 2. Cozy curled pear-leaf blanket tucked over lower belly (y = 194..242)
        top_y = 195.0 + br_dy
        leaf = QPainterPath()
        leaf.moveTo(60.0, 231.0 + br_dy * 0.4)
        leaf.cubicTo(
            64.0, top_y - 3.0,
            106.0, top_y - 7.0,
            136.0, top_y - 4.0,
        )
        leaf.cubicTo(
            168.0, top_y - 1.0,
            193.0, 209.0 + br_dy * 0.6,
            193.0, 230.0 + br_dy * 0.3,
        )
        leaf.cubicTo(
            164.0, 245.0,
            90.0, 245.0,
            60.0, 231.0 + br_dy * 0.4,
        )
        leaf.closeSubpath()

        lg = QLinearGradient(130.0, top_y - 6.0, 130.0, 244.0)
        if is_normal:
            lg.setColorAt(0.0, QColor(217, 249, 157, al))
            lg.setColorAt(0.55, QColor(132, 204, 22, al))
            lg.setColorAt(1.0, QColor(77, 124, 15, al))
            outline_col = QColor(63, 98, 18, int(al * 0.85))
            vein_col = QColor(247, 254, 231, int(al * 0.72))
        else:
            lg.setColorAt(0.0, QColor(167, 243, 208, al))
            lg.setColorAt(0.55, QColor(52, 211, 153, al))
            lg.setColorAt(1.0, QColor(5, 150, 105, al))
            outline_col = QColor(6, 95, 70, int(al * 0.85))
            vein_col = QColor(236, 253, 245, int(al * 0.75))

        # Soft blanket drop shadow on nest
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(30, 52, 38, int(al * 0.16))))
        painter.save()
        painter.translate(0.0, 3.0)
        painter.drawPath(leaf)
        painter.restore()

        painter.setPen(_pen(outline_col, 1.7))
        painter.setBrush(QBrush(lg))
        painter.drawPath(leaf)

        # Delicate leaf midrib & side veins
        vein = QPainterPath()
        vein.moveTo(81.0, 226.0 + br_dy * 0.4)
        vein.cubicTo(
            110.0, top_y + 12.0,
            148.0, top_y + 12.0,
            182.0, 225.0 + br_dy * 0.35,
        )
        painter.setPen(_pen(vein_col, 1.6))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(vein)

        # Secondary delicate ribs
        painter.setPen(_pen(vein_col, 1.15))
        for vx, vy, ex, ey in [
            (108.0, top_y + 14.0, 99.0, top_y + 4.0),
            (132.0, top_y + 12.0, 126.0, top_y + 2.0),
            (156.0, top_y + 14.0, 162.0, top_y + 5.0),
        ]:
            painter.drawLine(QPointF(vx, vy), QPointF(ex, ey))

        # Cute tiny leaf stem curl on right edge
        stem = QPainterPath()
        stem.moveTo(190.0, 228.0 + br_dy * 0.3)
        stem.quadTo(198.0, 225.0 + br_dy * 0.3, 200.0, 219.0 + br_dy * 0.3)
        painter.setPen(_pen(outline_col, 2.0))
        painter.drawPath(stem)

        painter.restore()

    # ------------------------------------------------------------------
    # Seated Blood-Circulation Exercise Choreography (18 Bespoke Poses!)
    # ------------------------------------------------------------------
    def _sample_wave_hist(self, target_t: float, col: int, fallback: float) -> float:
        """Linearly interpolate a delayed target bone signal from the live wave ring buffer."""
        hist = self._ex_wave_hist
        if not hist:
            return fallback
        if target_t <= hist[0][0]:
            return hist[0][col]
        if target_t >= hist[-1][0]:
            return hist[-1][col]
        # Walk backwards (delays are small, 55-175ms, so usually within last 4-12 entries)
        for i in range(len(hist) - 2, -1, -1):
            t0 = hist[i][0]
            t1 = hist[i + 1][0]
            if t0 <= target_t <= t1:
                span = t1 - t0
                if span <= 1e-6:
                    return hist[i + 1][col]
                u = (target_t - t0) / span
                return hist[i][col] + (hist[i + 1][col] - hist[i][col]) * u
        return hist[0][col]

    @staticmethod
    def _smoother(p: float) -> float:
        """C2 quintic smootherstep (zero acceleration jump at phase boundaries)."""
        p = max(0.0, min(1.0, p))
        return p * p * p * (p * (p * 6.0 - 15.0) + 10.0)

    @staticmethod
    def _exercise_auto_blink(
        t: float,
        anim_id: str,
        step_phase: str,
        paused: bool,
        snap_immediate: bool,
    ) -> float:
        """Subtle natural blinking during exercise when callers do not pass `blink`."""
        if snap_immediate or paused:
            return 0.0
        if anim_id == "ex_eye_track" and step_phase == "close":
            return 0.0
        # Periodic organic blink (~3.9s cycle; phase-shifted so t=0,1,2 stay cleanly open)
        period = 3.9
        phase = t % period
        if 3.12 <= phase <= 3.30:
            return math.sin(((phase - 3.12) / 0.18) * math.pi)
        # Occasional gentle double-blink every 3rd cycle
        if int(t // period) % 3 == 2 and 3.40 <= phase <= 3.56:
            return math.sin(((phase - 3.40) / 0.16) * math.pi) * 0.92
        return 0.0

    @staticmethod
    def _eye_track_normalized_morphed(
        step_phase: str, p: float, morph: float
    ) -> tuple[float, float]:
        """Normalized orb coordinates (nx, ny) delegated 1:1 to `eye_track_screen_normalized`."""
        return eye_track_screen_normalized(step_phase, p, morph)

    @classmethod
    def _eye_track_normalized(cls, step_phase: str, p: float) -> tuple[float, float]:
        """Normalized orb coordinates (nx, ny) in [-1, 1], synchronized with VisionFieldRig."""
        m = 1.0 if step_phase == "right" else 0.0
        return eye_track_screen_normalized(step_phase, p, m)

    @classmethod
    def _eye_track_orb_pos_morphed(
        cls, step_phase: str, p: float, morph: float
    ) -> tuple[float, float]:
        """Compute glowing firefly orb (x, y) in 260x264 space synchronized with 3D vision field."""
        if step_phase == "close":
            return (130.0, 28.0 + math.sin(p * math.pi) * 4.5)
        m = max(0.0, min(1.0, morph))
        nx, ny = eye_track_screen_normalized(step_phase, p, m)
        amp_x = 102.0 + (98.0 - 102.0) * m
        cy = 66.0 + (74.0 - 66.0) * m
        amp_y = 34.0 + (38.0 - 34.0) * m
        return (130.0 + nx * amp_x, cy + ny * amp_y)

    @classmethod
    def _eye_track_orb_pos(cls, step_phase: str, p: float) -> tuple[float, float]:
        """Compute glowing firefly orb (x, y) in 260x264 space, framing cleanly above face."""
        m = 1.0 if step_phase == "right" else 0.0
        return cls._eye_track_orb_pos_morphed(step_phase, p, m)

    def _compute_exercise_pose(
        self,
        anim_id: str,
        step_phase: str,
        p: float,
        t: float,
        dt: float,
        paused: bool,
        frozen: bool,
        snap_immediate: bool,
    ) -> ChibiExerciseTarget:
        """Delegate 2.5D exercise choreography to `.chibi_exercise_choreo` while managing continuity, orb trail & particles."""
        if anim_id != self._ex_last_anim:
            self._ex_last_anim = anim_id
            self._ex_last_phase = ""
            self._ex_last_dir = 0.0
            self._ex_wave_hist.clear()
            self._ex_orb_trail.clear()
            self._ex_last_orb_t = -1.0
            self._ex_eye_morph = 1.0 if step_phase == "right" else 0.0

        if not snap_immediate and not frozen:
            if step_phase == "left":
                self._ex_last_dir = -1.0
            elif step_phase == "right":
                self._ex_last_dir = 1.0
            self._ex_last_phase = step_phase

        # Maintain smooth eye-track morph & flight-history comet trail
        if anim_id == "ex_eye_track":
            target_morph = 1.0 if step_phase == "right" else 0.0
            if snap_immediate or frozen:
                self._ex_eye_morph = target_morph
                self._ex_orb_trail.clear()
                self._ex_last_orb_t = -1.0
            elif not paused:
                alpha_m = 1.0 - math.exp(-dt * 5.2)
                self._ex_eye_morph += (target_morph - self._ex_eye_morph) * alpha_m
                if step_phase == "close":
                    self._ex_orb_trail.clear()
                    self._ex_last_orb_t = -1.0
                elif t != self._ex_last_orb_t:
                    ox_t, oy_t = self._eye_track_orb_pos_morphed(
                        step_phase, p, self._ex_eye_morph
                    )
                    self._ex_orb_trail.append((ox_t, oy_t))
                    self._ex_last_orb_t = t

        target = compute_chibi_exercise_pose(
            anim_id,
            step_phase,
            p,
            t,
            paused=paused,
            frozen=frozen,
            prev_dir=0.0 if frozen else self._ex_last_dir,
            eye_morph=self._ex_eye_morph,
        )

        self._ex_target_blush = target.blush

        # Map breath puff & phase safely (supports both numeric 0..1 and semantic phase strings)
        self._ex_breath_puff = 0.0
        self._ex_breath_phase = 0.0
        if target.breath_puff > 0.02:
            bp_raw = target.breath_phase
            if isinstance(bp_raw, (int, float)):
                self._ex_breath_puff = float(target.breath_puff)
                self._ex_breath_phase = max(0.0, min(1.0, float(bp_raw)))
            else:
                bp_str = str(bp_raw or "").strip().lower()
                if bp_str == "exhale" or (
                    bp_str == "" and step_phase not in ("inhale", "hold")
                ):
                    self._ex_breath_puff = float(target.breath_puff)
                    self._ex_breath_phase = max(0.0, min(1.0, p))

        # Handle optional rhythmic particle emission (suppressed on paused/frozen/snapshot frames)
        if (
            target.emit_spec is not None
            and not snap_immediate
            and not paused
            and not frozen
        ):
            kind_raw, cx, cy, count, interval = target.emit_spec
            kind_str = str(kind_raw).strip().lower()
            if kind_str == "sparkle":
                kind_str = "star"
            if kind_str not in ("petal", "heart", "note", "star", "dust", "pollen"):
                kind_str = "pollen"
            self._emit_accum += dt
            if self._emit_accum >= max(0.08, float(interval)):
                self._emit_accum = 0.0
                self.emit_burst(
                    kind_str,  # type: ignore[arg-type]
                    float(cx),
                    float(cy),
                    count=max(1, int(count)),
                )

        return target

    @staticmethod
    def _exercise_category_palette(
        anim_id: str,
    ) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
        """Return (primary_rgb, soft_highlight_rgb, secondary_glow_rgb) for each category."""
        if anim_id in (
            "ex_ankle_pump",
            "ex_heel_raise",
            "ex_ankle_circle",
            "ex_leg_extend",
            "ex_knee_march",
        ):
            return ((16, 185, 129), (167, 243, 208), (52, 211, 153))
        if anim_id in (
            "ex_neck_tilt",
            "ex_chin_tuck",
            "ex_shoulder_roll",
            "ex_shoulder_shrug",
        ):
            return ((14, 165, 233), (186, 230, 253), (56, 189, 248))
        if anim_id in (
            "ex_glute_squeeze",
            "ex_chest_open",
            "ex_seated_twist",
            "ex_seated_cat_cow",
        ):
            return ((139, 92, 246), (221, 214, 254), (192, 132, 252))
        if anim_id in ("ex_wrist_shake", "ex_finger_spread", "ex_overhead_reach"):
            return ((245, 158, 11), (254, 240, 138), (251, 191, 36))
        return ((6, 182, 212), (165, 243, 252), (45, 212, 191))

    @staticmethod
    def _draw_glow_path(
        painter: QPainter,
        path: QPainterPath,
        rgb: tuple[int, int, int],
        hi_rgb: tuple[int, int, int],
        width: float,
        alpha: float,
    ) -> None:
        """Render a multi-layered soft-glowing luminous stroke instead of a flat single line."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02:
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Outer atmospheric bloom
        painter.setPen(_pen(QColor(rgb[0], rgb[1], rgb[2], int(56 * a)), width * 2.7))
        painter.drawPath(path)
        # Mid saturated ribbon body
        painter.setPen(_pen(QColor(rgb[0], rgb[1], rgb[2], int(215 * a)), width))
        painter.drawPath(path)
        # Inner silk highlight core
        painter.setPen(
            _pen(QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(155 * a)), max(0.9, width * 0.42))
        )
        painter.drawPath(path)

    @staticmethod
    def _draw_glow_orb(
        painter: QPainter,
        x: float,
        y: float,
        radius: float,
        rgb: tuple[int, int, int],
        alpha: float,
    ) -> None:
        """Draw a jewel-like luminous bead with soft radial halo and white specular core."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02:
            return
        halo = radius * 2.5
        rg = QRadialGradient(QPointF(x, y), halo)
        rg.setColorAt(0.0, QColor(255, 255, 255, int(245 * a)))
        rg.setColorAt(0.35, QColor(rgb[0], rgb[1], rgb[2], int(215 * a)))
        rg.setColorAt(0.75, QColor(rgb[0], rgb[1], rgb[2], int(70 * a)))
        rg.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(x, y), halo, halo)
        painter.setBrush(QBrush(QColor(255, 255, 255, int(235 * a))))
        painter.drawEllipse(QPointF(x, y), radius * 0.56, radius * 0.56)

    @staticmethod
    def _draw_sparkle_star(
        painter: QPainter,
        x: float,
        y: float,
        radius: float,
        rgb: tuple[int, int, int],
        alpha: float,
    ) -> None:
        """Draw a crisp 4-point diamond sparkle with soft pastel glow."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02 or radius <= 0.4:
            return
        rg = QRadialGradient(QPointF(x, y), radius * 1.7)
        rg.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], int(125 * a)))
        rg.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(x, y), radius * 1.7, radius * 1.7)

        st = QPainterPath()
        st.moveTo(x, y - radius)
        st.quadTo(x, y, x + radius, y)
        st.quadTo(x, y, x, y + radius)
        st.quadTo(x, y, x - radius, y)
        st.quadTo(x, y, x, y - radius)
        painter.setBrush(QBrush(QColor(rgb[0], rgb[1], rgb[2], int(225 * a))))
        painter.drawPath(st)
        painter.setBrush(QBrush(QColor(255, 255, 255, int(235 * a))))
        painter.drawEllipse(QPointF(x, y), radius * 0.28, radius * 0.28)

    @staticmethod
    def _draw_ribbon_chevron(
        painter: QPainter,
        x: float,
        y: float,
        angle_rad: float,
        size: float,
        rgb: tuple[int, int, int],
        hi_rgb: tuple[int, int, int],
        alpha: float,
    ) -> None:
        """Draw a sculpted tapered aerodynamic chevron arrowhead with soft glow."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02:
            return
        painter.save()
        painter.translate(x, y)
        painter.rotate(math.degrees(angle_rad))

        # Soft halo under chevron tip
        glow = QRadialGradient(QPointF(size * 0.1, 0.0), size * 1.35)
        glow.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], int(105 * a)))
        glow.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(QPointF(size * 0.1, 0.0), size * 1.35, size * 1.35)

        ch = QPainterPath()
        ch.moveTo(size * 0.72, 0.0)
        ch.quadTo(size * 0.06, -size * 0.28, -size * 0.48, -size * 0.62)
        ch.quadTo(-size * 0.14, 0.0, -size * 0.48, size * 0.62)
        ch.quadTo(size * 0.06, size * 0.28, size * 0.72, 0.0)
        ch.closeSubpath()

        cg = QLinearGradient(-size * 0.45, 0.0, size * 0.72, 0.0)
        cg.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], int(185 * a)))
        cg.setColorAt(0.7, QColor(rgb[0], rgb[1], rgb[2], int(240 * a)))
        cg.setColorAt(1.0, QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(245 * a)))
        painter.setPen(_pen(QColor(255, 255, 255, int(130 * a)), 0.75))
        painter.setBrush(QBrush(cg))
        painter.drawPath(ch)
        painter.restore()

    def _draw_tapered_arc_ribbon(
        self,
        painter: QPainter,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        start_deg: float,
        span_deg: float,
        rgb: tuple[int, int, int],
        hi_rgb: tuple[int, int, int],
        width: float,
        alpha: float,
        with_tip_orb: bool = True,
        with_chevron: bool = False,
        segments: int = 14,
    ) -> None:
        """Draw a silky tapered glowing curved ribbon along an ellipse (Qt CCW degree convention)."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02 or abs(span_deg) < 1.0:
            return
        painter.setBrush(Qt.BrushStyle.NoBrush)
        prev_pt: QPointF | None = None
        for i in range(segments + 1):
            u = i / float(segments)
            deg = start_deg + span_deg * u
            rad = math.radians(deg)
            pt = QPointF(cx + math.cos(rad) * rx, cy - math.sin(rad) * ry)
            if prev_pt is not None:
                um = (i - 0.5) / float(segments)
                taper = 0.20 + 0.80 * (um * um * (2.0 - um))
                seg_a = a * (0.14 + 0.86 * um)
                # Outer soft glow segment
                painter.setPen(
                    _pen(
                        QColor(rgb[0], rgb[1], rgb[2], int(58 * seg_a)),
                        width * (1.2 + 1.5 * taper),
                    )
                )
                painter.drawLine(prev_pt, pt)
                # Saturated silk ribbon core
                painter.setPen(
                    _pen(
                        QColor(rgb[0], rgb[1], rgb[2], int(220 * seg_a)),
                        max(0.9, width * taper),
                    )
                )
                painter.drawLine(prev_pt, pt)
                # Delicate bright inner filament on leading half
                if um > 0.35:
                    painter.setPen(
                        _pen(
                            QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(160 * seg_a)),
                            max(0.7, width * taper * 0.42),
                        )
                    )
                    painter.drawLine(prev_pt, pt)
            prev_pt = pt

        # Compute exact tip point & forward tangent vector
        end_rad = math.radians(start_deg + span_deg)
        tip_x = cx + math.cos(end_rad) * rx
        tip_y = cy - math.sin(end_rad) * ry
        sgn = 1.0 if span_deg >= 0.0 else -1.0
        tx = -math.sin(end_rad) * rx * sgn
        ty = -math.cos(end_rad) * ry * sgn
        if with_chevron:
            self._draw_ribbon_chevron(
                painter,
                tip_x,
                tip_y,
                math.atan2(ty, tx),
                max(5.8, width * 2.55),
                rgb,
                hi_rgb,
                a,
            )
        elif with_tip_orb:
            self._draw_glow_orb(painter, tip_x, tip_y, max(2.2, width * 0.95), rgb, a)

    def _draw_flow_ribbon_line(
        self,
        painter: QPainter,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        rgb: tuple[int, int, int],
        hi_rgb: tuple[int, int, int],
        width: float,
        alpha: float,
        chevron_size: float = 6.8,
    ) -> None:
        """Draw a tapered glowing directional motion ribbon + sculpted chevron tip."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02:
            return
        dx, dy = x1 - x0, y1 - y0
        ang = math.atan2(dy, dx)
        # Soft gradient fading smoothly from tail to glowing head
        lg = QLinearGradient(QPointF(x0, y0), QPointF(x1, y1))
        lg.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        lg.setColorAt(0.35, QColor(rgb[0], rgb[1], rgb[2], int(130 * a)))
        lg.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], int(230 * a)))

        bloom_g = QLinearGradient(QPointF(x0, y0), QPointF(x1, y1))
        bloom_g.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        bloom_g.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], int(75 * a)))

        p_bloom = QPen(QBrush(bloom_g), width * 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(p_bloom)
        painter.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        p_core = QPen(QBrush(lg), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(p_core)
        painter.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # Sculpted arrowhead at tip
        self._draw_ribbon_chevron(painter, x1, y1, ang, chevron_size, rgb, hi_rgb, a)

    def _draw_soft_ripple(
        self,
        painter: QPainter,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        rgb: tuple[int, int, int],
        hi_rgb: tuple[int, int, int],
        alpha: float,
        sw: float,
    ) -> None:
        """Draw soft translucent concentric ground wave ripples with gentle radial glow."""
        a = max(0.0, min(1.0, alpha))
        if a <= 0.02:
            return
        rg = QRadialGradient(QPointF(cx, cy), max(rx, ry) * 1.25)
        rg.setColorAt(0.0, QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(70 * a)))
        rg.setColorAt(0.65, QColor(rgb[0], rgb[1], rgb[2], int(34 * a)))
        rg.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(cx, cy), rx * 1.15, ry * 1.25)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(_pen(QColor(rgb[0], rgb[1], rgb[2], int(65 * a)), sw * 2.1))
        painter.drawEllipse(QPointF(cx, cy), rx, ry)
        painter.setPen(_pen(QColor(rgb[0], rgb[1], rgb[2], int(185 * a)), max(1.2, sw * 0.78)))
        painter.drawEllipse(QPointF(cx, cy), rx, ry)
        painter.setPen(_pen(QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(120 * a)), max(0.9, sw * 0.55)))
        painter.drawEllipse(QPointF(cx, cy), rx * 0.62, ry * 0.62)

    def _draw_breath_halo(
        self,
        painter: QPainter,
        step_phase: str,
        p: float,
        t: float,
        paused: bool,
        render_scale: float = 1.0,
        suppress_orb: bool = False,
        frozen: bool = False,
    ) -> None:
        """Draw lush multi-layered luminous breathing sanctuary halo behind 菊花梨."""
        is_still = paused or frozen
        if step_phase == "inhale":
            factor = self._smoother(p)
        elif step_phase == "hold":
            factor = (
                1.0
                if is_still
                else (1.0 + 0.026 * math.sin(t * 2.8) + 0.012 * math.sin(t * 5.6))
            )
        elif step_phase == "exhale":
            exh = 0.55 * (1.0 - math.pow(1.0 - p, 1.75)) + 0.45 * self._smoother(p)
            factor = 1.0 - exh
        else:
            factor = 0.42 if is_still else (1.0 - self._smoother(p))

        sw = min(3.0, max(1.6, 1.35 / max(0.36, render_scale)))
        cx, cy = 130.0, 134.0
        r = min(100.0, 54.0 + factor * 44.0)
        bloom_r = min(123.0, r + 22.0)
        painter.save()

        # 1. Lush multi-stop atmospheric oxygen bloom (strictly inside 260x264 outer border)
        rg = QRadialGradient(QPointF(cx, cy), bloom_r)
        rg.setColorAt(0.0, QColor(165, 243, 252, int(42 + 48 * factor)))
        rg.setColorAt(0.48, QColor(45, 212, 191, int(36 + 44 * factor)))
        rg.setColorAt(0.80, QColor(16, 185, 129, int(20 + 26 * factor)))
        rg.setColorAt(1.0, QColor(16, 185, 129, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(rg))
        painter.drawEllipse(QPointF(cx, cy), bloom_r, bloom_r)

        # 2. Delicate expanding/contracting wave ripple synced to phase (clamped safely inside frame)
        if not is_still:
            wave_p = (t * 0.48) % 1.0
            if step_phase == "inhale":
                wr = min(121.0, r + (1.0 - wave_p) * 20.0)
            else:
                wr = min(121.0, r + wave_p * 20.0)
            wa = math.sin(wave_p * math.pi) * (0.45 + 0.40 * factor)
            painter.setPen(_pen(QColor(165, 243, 252, int(130 * wa)), max(1.2, sw * 0.72)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), wr, wr)

        # 3. Soft glowing outer bloom ring + crisp luminous main silk ring
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(_pen(QColor(45, 212, 191, int(48 + 42 * factor)), sw * 3.0))
        painter.drawEllipse(QPointF(cx, cy), r, r)
        painter.setPen(_pen(QColor(45, 212, 191, int(135 + 85 * factor)), sw))
        painter.drawEllipse(QPointF(cx, cy), r, r)
        painter.setPen(_pen(QColor(224, 252, 248, int(105 + 85 * factor)), max(0.9, sw * 0.45)))
        painter.drawEllipse(QPointF(cx, cy), r, r)

        # 4. Inner breathing lotus aura ring
        painter.setPen(_pen(QColor(167, 243, 208, int(72 + 78 * factor)), max(1.1, sw * 0.62)))
        painter.drawEllipse(QPointF(cx, cy), r * 0.79, r * 0.79)

        # 5. Soft orbiting oxygen motes + subtle lotus shimmer dots along halo
        if not is_still:
            for i in range(6):
                ang = t * (0.55 if step_phase != "exhale" else -0.35) + i * (math.pi / 3.0)
                mr = min(115.0, r + math.sin(t * 2.4 + i) * 5.0)
                mx = cx + math.cos(ang) * mr
                my = cy + math.sin(ang) * mr
                ma = 0.45 + 0.45 * (0.5 + 0.5 * math.sin(t * 3.2 + i * 1.4))
                self._draw_glow_orb(
                    painter,
                    mx,
                    my,
                    1.6 + 0.9 * factor,
                    (165, 243, 252) if i % 2 == 0 else (45, 212, 191),
                    ma * (0.55 + 0.45 * factor),
                )

        painter.restore()

    @staticmethod
    def _estimate_rig_bounds(
        box_x: float,
        box_y: float,
        rig_to_base: float,
        px_b: float,
        py_b: float,
        body_dx: float,
        bob_y: float,
        body_tilt: float,
        shear_x: float,
        sx: float,
        sy: float,
        crown_deg: float,
        crown_dx: float,
        crown_dy: float,
        crown_sc: float,
        stamen_deg: float,
        stamen_sc: float,
        arm_l: float = 0.0,
        arm_l_dx: float = 0.0,
        arm_l_dy: float = 0.0,
        arm_l_sx: float = 1.0,
        arm_l_sy: float = 1.0,
        arm_r: float = 0.0,
        arm_r_dx: float = 0.0,
        arm_r_dy: float = 0.0,
        arm_r_sx: float = 1.0,
        arm_r_sy: float = 1.0,
        foot_l: float = 0.0,
        foot_l_dx: float = 0.0,
        foot_l_dy: float = 0.0,
        foot_l_sx: float = 1.0,
        foot_l_sy: float = 1.0,
        foot_r: float = 0.0,
        foot_r_dx: float = 0.0,
        foot_r_dy: float = 0.0,
        foot_r_sx: float = 1.0,
        foot_r_sy: float = 1.0,
    ) -> tuple[float, float, float, float]:
        """Compute transformed (min_x, max_x, min_y, max_y) of full 2.5D rig in 260x264 base space."""
        sr = math.radians(stamen_deg)
        cs, ss = math.cos(sr), math.sin(sr)
        cr = math.radians(crown_deg)
        cc, sc = math.cos(cr), math.sin(cr)
        br = math.radians(body_tilt)
        cb, sb = math.cos(br), math.sin(br)

        def to_base(rx: float, ry: float) -> tuple[float, float]:
            bx = box_x + rx * rig_to_base
            by = box_y + ry * rig_to_base
            lx = (bx - px_b) * sx
            ly = (by - py_b) * sy
            # Matches QTransform().shear(-shear_x, 0.0) followed by rotate(body_tilt)
            sh_x = lx - shear_x * ly
            sh_y = ly
            rot_x = sh_x * cb - sh_y * sb
            rot_y = sh_x * sb + sh_y * cb
            return (px_b + body_dx + rot_x, py_b + bob_y + rot_y)

        min_x, max_x = 999.0, -999.0
        min_y, max_y = 999.0, -999.0

        def include(rx: float, ry: float) -> None:
            nonlocal min_x, max_x, min_y, max_y
            x_v, y_v = to_base(rx, ry)
            if x_v < min_x:
                min_x = x_v
            if x_v > max_x:
                max_x = x_v
            if y_v < min_y:
                min_y = y_v
            if y_v > max_y:
                max_y = y_v

        # 1. Stamen tip convex hull transformed through stamen -> crown -> body
        for sx0, sy0 in (
            (680.0, 36.0),
            (725.0, 58.0),
            (620.0, 62.0),
            (790.0, 140.0),
            (828.0, 228.0),
        ):
            lx = (sx0 - PIVOT_STAMEN[0]) * stamen_sc
            ly = (sy0 - PIVOT_STAMEN[1]) * stamen_sc
            rx = PIVOT_STAMEN[0] + lx * cs - ly * ss
            ry = PIVOT_STAMEN[1] + lx * ss + ly * cs
            cx = (rx - PIVOT_CROWN[0]) * crown_sc
            cy = (ry - PIVOT_CROWN[1]) * crown_sc
            rx2 = PIVOT_CROWN[0] + crown_dx + cx * cc - cy * sc
            ry2 = PIVOT_CROWN[1] + crown_dy + cx * sc + cy * cc
            include(rx2, ry2)

        # 2. Crown petal hull transformed through crown -> body
        for cx0, cy0 in (
            (532.0, 100.0),
            (287.0, 170.0),
            (228.0, 220.0),
            (735.0, 177.0),
            (868.0, 344.0),
        ):
            cx = (cx0 - PIVOT_CROWN[0]) * crown_sc
            cy = (cy0 - PIVOT_CROWN[1]) * crown_sc
            rx2 = PIVOT_CROWN[0] + crown_dx + cx * cc - cy * sc
            ry2 = PIVOT_CROWN[1] + crown_dy + cx * sc + cy * cc
            include(rx2, ry2)

        # 3. Torso perimeter hull (matching actual body_clean.png bbox 170..744, 355..963)
        for bx0, by0 in (
            (172.0, 680.0),
            (744.0, 680.0),
            (250.0, 920.0),
            (660.0, 920.0),
            (496.0, 965.0),
        ):
            include(bx0, by0)

        # 4. Outer tips of all 4 limbs (accurate 993x993 artwork hull coordinates)
        for tip, piv, deg, dx, dy, bsx, bsy in (
            ((212.0, 520.0), PIVOT_L_ARM, arm_l, arm_l_dx, arm_l_dy, arm_l_sx, arm_l_sy),
            ((212.0, 620.0), PIVOT_L_ARM, arm_l, arm_l_dx, arm_l_dy, arm_l_sx, arm_l_sy),
            ((665.0, 550.0), PIVOT_R_ARM, arm_r, arm_r_dx, arm_r_dy, arm_r_sx, arm_r_sy),
            ((665.0, 690.0), PIVOT_R_ARM, arm_r, arm_r_dx, arm_r_dy, arm_r_sx, arm_r_sy),
            ((122.0, 835.0), PIVOT_L_FOOT, foot_l, foot_l_dx, foot_l_dy, foot_l_sx, foot_l_sy),
            ((170.0, 875.0), PIVOT_L_FOOT, foot_l, foot_l_dx, foot_l_dy, foot_l_sx, foot_l_sy),
            ((401.0, 855.0), PIVOT_R_FOOT, foot_r, foot_r_dx, foot_r_dy, foot_r_sx, foot_r_sy),
            ((485.0, 923.0), PIVOT_R_FOOT, foot_r, foot_r_dx, foot_r_dy, foot_r_sx, foot_r_sy),
        ):
            lr = math.radians(deg)
            cl, sl = math.cos(lr), math.sin(lr)
            lx = (tip[0] - piv[0]) * bsx
            ly = (tip[1] - piv[1]) * bsy
            rx = piv[0] + dx + lx * cl - ly * sl
            ry = piv[1] + dy + lx * sl + ly * cl
            include(rx, ry)

        return (min_x, max_x, min_y, max_y)

    @classmethod
    def _estimate_rig_top_y(
        cls,
        box_x: float,
        box_y: float,
        rig_to_base: float,
        px_b: float,
        py_b: float,
        bob_y: float,
        body_tilt: float,
        sx: float,
        sy: float,
        crown_deg: float,
        crown_dy: float,
        crown_sc: float,
        stamen_deg: float,
        stamen_sc: float,
    ) -> float:
        """Compute topmost transformed Y of crown + golden antennae in 260x264 base space."""
        _, _, min_y, _ = cls._estimate_rig_bounds(
            box_x,
            box_y,
            rig_to_base,
            px_b,
            py_b,
            0.0,
            bob_y,
            body_tilt,
            0.0,
            sx,
            sy,
            crown_deg,
            0.0,
            crown_dy,
            crown_sc,
            stamen_deg,
            stamen_sc,
        )
        return min_y

    def _draw_exercise_overlay(
        self,
        painter: QPainter,
        anim_id: str,
        step_phase: str,
        p: float,
        t: float,
        paused: bool,
        render_scale: float = 1.0,
        suppress_orb: bool = False,
        suppress_ring: bool = False,
        frozen: bool = False,
    ) -> None:
        """Draw refined luminous motion ribbons, ripples, sparkles & outer rhythm ring."""
        painter.save()
        # Scale-aware sleek stroke width: crisp at pet_scale=0.76, refined at coach/dock scales
        sw = min(3.1, max(1.75, 1.38 / max(0.36, render_scale)))
        rgb, hi_rgb, sec_rgb = self._exercise_category_palette(anim_id)

        # --------------------------------------------------------------
        # 1. Refined Luminous Outer Rhythm Progress Ring + Glowing Comet Bead
        # --------------------------------------------------------------
        if anim_id != "ex_belly_breath" and not suppress_ring:
            ring_r = QRectF(12.0, 14.0, 236.0, 236.0)
            cx_r, cy_r = ring_r.center().x(), ring_r.center().y()
            rad_r = ring_r.width() * 0.5
            # Keep corner eye_track dock whisper-delicate so her tracking eyes shine
            dock_whisper = suppress_orb and anim_id == "ex_eye_track"
            track_a = 20 if dock_whisper else (26 if (paused and not frozen) else 36)
            ring_sw = max(1.3, sw * (0.68 if dock_whisper else 0.85))
            painter.setPen(_pen(QColor(rgb[0], rgb[1], rgb[2], track_a), ring_sw))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(ring_r)
            if (not paused or frozen) and p > 0.01:
                span_16 = -int(round(p * 360.0 * 16.0))
                # Soft bloom under-arc
                painter.setPen(
                    _pen(
                        QColor(rgb[0], rgb[1], rgb[2], 32 if dock_whisper else 52),
                        ring_sw * 2.4,
                    )
                )
                painter.drawArc(ring_r, 90 * 16, span_16)
                # Crisp luminous progress arc
                painter.setPen(
                    _pen(
                        QColor(rgb[0], rgb[1], rgb[2], 125 if dock_whisper else 175),
                        ring_sw * 1.15,
                    )
                )
                painter.drawArc(ring_r, 90 * 16, span_16)
                # Traveling glowing bead at leading edge of progress ring
                tip_rad = math.radians(90.0 - p * 360.0)
                bx = cx_r + math.cos(tip_rad) * rad_r
                by = cy_r - math.sin(tip_rad) * rad_r
                self._draw_glow_orb(
                    painter,
                    bx,
                    by,
                    1.8 if dock_whisper else max(2.2, ring_sw * 0.95),
                    rgb,
                    0.75 if dock_whisper else 0.95,
                )

        if paused and not frozen:
            painter.restore()
            return

        # --------------------------------------------------------------
        # 2. Bespoke Studio-Craft Visual Guides for All 18 Exercises
        # --------------------------------------------------------------
        env = 0.55 + 0.45 * math.sin(p * math.pi)

        if anim_id == "ex_ankle_pump":
            # Flowing glowing dorsiflex/plantarflex ribbons nested cleanly inside rhythm ring!
            dy_dir = -1.0 if step_phase == "up" else 1.0
            shift = math.sin(p * math.pi) * 3.6 * dy_dir
            for sx in (54.0, 206.0):
                y0 = 198.0 - dy_dir * 11.0 + shift * 0.4
                y1 = 198.0 + dy_dir * 13.0 + shift
                self._draw_flow_ribbon_line(
                    painter, sx, y0, sx, y1, rgb, hi_rgb, sw * 0.92, env, chevron_size=6.6
                )
            # Ascending emerald circulation pearls along both inner flanks
            for idx in range(3):
                prog = (t * 0.78 + idx * 0.333) % 1.0
                da = math.sin(prog * math.pi) * 0.85
                sway_x = math.sin(prog * math.pi * 2.0 + idx) * 2.8
                for base_x in (44.0, 216.0):
                    self._draw_glow_orb(
                        painter, base_x + sway_x, 204.0 - prog * 54.0, 2.0, sec_rgb, da
                    )

        elif anim_id == "ex_heel_raise":
            # Soft glowing gradient horizon ground bar + layered buoyant lift/lower ribbons inside ring
            gbar = QLinearGradient(QPointF(72.0, 234.0), QPointF(188.0, 234.0))
            gbar.setColorAt(0.0, QColor(rgb[0], rgb[1], rgb[2], 0))
            gbar.setColorAt(0.25, QColor(rgb[0], rgb[1], rgb[2], 145))
            gbar.setColorAt(0.5, QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], 200))
            gbar.setColorAt(0.75, QColor(rgb[0], rgb[1], rgb[2], 145))
            gbar.setColorAt(1.0, QColor(rgb[0], rgb[1], rgb[2], 0))
            painter.setPen(QPen(QBrush(gbar), sw * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(72.0, 234.0), QPointF(188.0, 234.0))

            dy_dir = -1.0 if step_phase == "up" else 1.0
            bob_s = math.sin(p * math.pi) * 4.5 * dy_dir
            for sx in (52.0, 208.0):
                y0 = 196.0 - dy_dir * 12.0 + bob_s * 0.35
                y1 = 196.0 + dy_dir * 14.0 + bob_s
                self._draw_flow_ribbon_line(
                    painter, sx, y0, sx, y1, rgb, hi_rgb, sw * 0.92, env, chevron_size=6.8
                )
            if step_phase == "up":
                for idx, sx in enumerate((44.0, 216.0)):
                    sp = (t * 0.9 + idx * 0.45) % 1.0
                    self._draw_sparkle_star(
                        painter, sx, 204.0 - sp * 42.0, 3.8, hi_rgb, math.sin(sp * math.pi) * 0.85
                    )

        elif anim_id == "ex_ankle_circle":
            # Twin silky tapered orbital ribbons cleanly inside ring around left & right ankles!
            dir_s = 1.0 if step_phase == "circle_cw" else -1.0
            rot = dir_s * (t * 200.0)
            span = -230.0 if dir_s > 0 else 230.0
            for cx_f in (58.0, 202.0):
                self._draw_tapered_arc_ribbon(
                    painter,
                    cx_f,
                    202.0,
                    12.5,
                    12.5,
                    rot,
                    span,
                    rgb,
                    hi_rgb,
                    sw * 0.88,
                    0.92,
                    with_tip_orb=False,
                    with_chevron=True,
                )

        elif anim_id == "ex_leg_extend":
            # Luminous tapered extension sweep + sparkling vitality trail cleanly inside ring!
            is_left = step_phase == "left"
            cx_l = 60.0 if is_left else 200.0
            start_a = 205.0 if is_left else -25.0
            span_a = -105.0 if is_left else 105.0
            self._draw_tapered_arc_ribbon(
                painter,
                cx_l,
                198.0,
                17.0,
                19.0,
                start_a,
                span_a,
                rgb,
                hi_rgb,
                sw * 0.96,
                env,
                with_tip_orb=False,
                with_chevron=True,
            )
            sp_x = 42.0 if is_left else 218.0
            self._draw_sparkle_star(
                painter,
                sp_x,
                182.0 - math.sin(p * math.pi) * 6.0,
                4.8,
                hi_rgb,
                env * 0.92,
            )

        elif anim_id == "ex_knee_march":
            # Soft glowing concentric ground ripples + rising cheerful sparkle cleanly inside ring!
            is_left = step_phase == "left"
            sx = 86.0 if is_left else 172.0
            lift = math.sin(p * math.pi)
            self._draw_soft_ripple(
                painter,
                sx,
                224.0,
                14.5 + lift * 8.5,
                5.0 + lift * 3.0,
                rgb,
                hi_rgb,
                0.45 + 0.55 * lift,
                sw,
            )
            self._draw_sparkle_star(
                painter,
                sx + (-14.0 if is_left else 14.0),
                204.0 - lift * 16.0,
                4.2,
                sec_rgb,
                lift * 0.9,
            )

        elif anim_id == "ex_neck_tilt":
            # Graceful sky-blue breeze ribbon curving smoothly beside her blossom crown!
            if step_phase in ("left", "right"):
                is_left = step_phase == "left"
                if is_left:
                    self._draw_tapered_arc_ribbon(
                        painter,
                        126.0,
                        126.0,
                        88.0,
                        84.0,
                        110.0,
                        46.0,
                        rgb,
                        hi_rgb,
                        sw * 1.0,
                        env,
                        with_tip_orb=False,
                        with_chevron=True,
                    )
                    self._draw_sparkle_star(painter, 50.0, 82.0, 4.4, hi_rgb, env * 0.85)
                else:
                    self._draw_tapered_arc_ribbon(
                        painter,
                        134.0,
                        126.0,
                        88.0,
                        84.0,
                        70.0,
                        -46.0,
                        rgb,
                        hi_rgb,
                        sw * 1.0,
                        env,
                        with_tip_orb=False,
                        with_chevron=True,
                    )
                    self._draw_sparkle_star(painter, 210.0, 82.0, 4.4, hi_rgb, env * 0.85)

        elif anim_id == "ex_chin_tuck":
            # Sleek glowing horizontal retraction ribbons outside silhouette + poised top crown crest
            if step_phase == "hold":
                in_shift = math.sin(p * math.pi) * 3.5
                for sx, sgn in [(30.0, 1.0), (230.0, -1.0)]:
                    x0 = sx
                    x1 = sx + sgn * (20.0 + in_shift)
                    self._draw_flow_ribbon_line(
                        painter, x0, 146.0, x1, 146.0, rgb, hi_rgb, sw * 0.95, env, chevron_size=6.8
                    )
                # Delicate upward axial elongation sparkle crest at top (clearing antennae!)
                self._draw_tapered_arc_ribbon(
                    painter,
                    128.0,
                    58.0,
                    48.0,
                    38.0,
                    118.0,
                    -56.0,
                    rgb,
                    hi_rgb,
                    sw * 0.85,
                    env * 0.85,
                    with_tip_orb=True,
                )
                self._draw_sparkle_star(painter, 128.0, 22.0 - in_shift * 0.6, 4.8, hi_rgb, env)

        elif anim_id == "ex_shoulder_roll":
            # Twin silky tapered circular ribbons framing both shoulders with luminous orbiting beads
            dir_s = 1.0 if step_phase == "circle_cw" else -1.0
            rot = dir_s * (t * 210.0)
            span = -235.0 if dir_s > 0 else 235.0
            for sx, sy in [(34.0, 148.0), (226.0, 148.0)]:
                self._draw_tapered_arc_ribbon(
                    painter,
                    sx,
                    sy,
                    14.5,
                    14.5,
                    rot,
                    span,
                    rgb,
                    hi_rgb,
                    sw * 0.92,
                    0.92,
                    with_tip_orb=False,
                    with_chevron=True,
                )

        elif anim_id == "ex_shoulder_shrug":
            # Sky-blue upward tension ribbons on `up`; lush emerald-mint cascading melt waves on `down`!
            is_up = step_phase == "up"
            c_rgb = rgb if is_up else (16, 185, 129)
            c_hi = hi_rgb if is_up else (167, 243, 208)
            dy_dir = -1.0 if is_up else 1.0
            slide = math.sin(p * math.pi) * 5.0 * dy_dir
            for sx in (34.0, 226.0):
                y0 = 152.0 - dy_dir * 14.0 + slide * 0.35
                y1 = 152.0 + dy_dir * 18.0 + slide
                self._draw_flow_ribbon_line(
                    painter, sx, y0, sx, y1, c_rgb, c_hi, sw * 1.0, env, chevron_size=7.2
                )
            if not is_up:
                # Soft falling relief shimmer sparkles alongside melted shoulders
                for idx, sx in enumerate((46.0, 214.0)):
                    sp = (p * 1.3 + idx * 0.25) % 1.0
                    self._draw_sparkle_star(
                        painter, sx, 134.0 + sp * 46.0, 4.2, c_hi, math.sin(sp * math.pi) * 0.85
                    )

        elif anim_id == "ex_glute_squeeze":
            # Clean silhouette-framing lower-hip vitality brackets + ground cushion cleanly inside ring!
            if step_phase == "hold":
                pl = 0.55 + 0.45 * math.sin(t * 5.5)
                in_k = self._smoother(min(1.0, p / 0.30))
                self._draw_tapered_arc_ribbon(
                    painter,
                    82.0,
                    188.0,
                    34.0,
                    26.0,
                    146.0,
                    68.0,
                    rgb,
                    hi_rgb,
                    sw * 0.95,
                    in_k * (0.65 + 0.35 * pl),
                    with_tip_orb=True,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    178.0,
                    188.0,
                    34.0,
                    26.0,
                    34.0,
                    -68.0,
                    rgb,
                    hi_rgb,
                    sw * 0.95,
                    in_k * (0.65 + 0.35 * pl),
                    with_tip_orb=True,
                )
                self._draw_soft_ripple(
                    painter, 126.0, 232.0, 36.0 + pl * 5.0, 6.8 + pl * 1.8, rgb, hi_rgb, 0.55 * in_k, sw * 0.82
                )
            else:
                rel_a = math.sin(p * math.pi)
                for idx, sx in enumerate((50.0, 210.0)):
                    self._draw_sparkle_star(
                        painter, sx, 198.0 - p * 32.0 + idx * 4.0, 4.4, hi_rgb, rel_a * 0.85
                    )

        elif anim_id == "ex_chest_open":
            # Lush blooming double-wing tapered expansion arcs flanking her wide-open arms!
            if step_phase == "open":
                k = self._smoother(min(1.0, p / 0.36))
                self._draw_tapered_arc_ribbon(
                    painter,
                    66.0,
                    148.0,
                    38.0,
                    46.0,
                    138.0,
                    84.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    k * 0.95,
                    with_tip_orb=True,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    194.0,
                    148.0,
                    38.0,
                    46.0,
                    42.0,
                    -84.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    k * 0.95,
                    with_tip_orb=True,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    72.0,
                    148.0,
                    26.0,
                    32.0,
                    145.0,
                    70.0,
                    sec_rgb,
                    hi_rgb,
                    sw * 0.65,
                    k * 0.55,
                    with_tip_orb=False,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    188.0,
                    148.0,
                    26.0,
                    32.0,
                    35.0,
                    -70.0,
                    sec_rgb,
                    hi_rgb,
                    sw * 0.65,
                    k * 0.55,
                    with_tip_orb=False,
                )
                self._draw_sparkle_star(painter, 36.0, 118.0, 4.6, hi_rgb, k * 0.9)
                self._draw_sparkle_star(painter, 224.0, 118.0, 4.6, hi_rgb, k * 0.9)

        elif anim_id == "ex_seated_twist":
            # Graceful translucent tapered 3D wrap ribbon cleanly inside ring BELOW her lower torso!
            if step_phase in ("left", "right"):
                is_left = step_phase == "left"
                if is_left:
                    self._draw_tapered_arc_ribbon(
                        painter,
                        126.0,
                        204.0,
                        72.0,
                        21.0,
                        -20.0,
                        -140.0,
                        rgb,
                        hi_rgb,
                        sw * 1.0,
                        env,
                        with_tip_orb=False,
                        with_chevron=True,
                        segments=18,
                    )
                else:
                    self._draw_tapered_arc_ribbon(
                        painter,
                        126.0,
                        204.0,
                        72.0,
                        21.0,
                        200.0,
                        140.0,
                        rgb,
                        hi_rgb,
                        sw * 1.0,
                        env,
                        with_tip_orb=False,
                        with_chevron=True,
                        segments=18,
                    )

        elif anim_id == "ex_seated_cat_cow":
            # Framing silhouette cleanly inside ring! Cow = radiant sunrise arcs; Cat = cozy cradle!
            if step_phase == "open":
                self._draw_tapered_arc_ribbon(
                    painter,
                    126.0,
                    132.0,
                    92.0,
                    84.0,
                    152.0,
                    -36.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    env,
                    with_tip_orb=True,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    134.0,
                    132.0,
                    92.0,
                    84.0,
                    28.0,
                    36.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    env,
                    with_tip_orb=True,
                )
                self._draw_sparkle_star(painter, 48.0, 78.0, 4.5, hi_rgb, env * 0.9)
                self._draw_sparkle_star(painter, 212.0, 78.0, 4.5, hi_rgb, env * 0.9)
            else:
                self._draw_tapered_arc_ribbon(
                    painter,
                    126.0,
                    200.0,
                    74.0,
                    26.0,
                    204.0,
                    132.0,
                    sec_rgb,
                    hi_rgb,
                    sw * 0.98,
                    env,
                    with_tip_orb=True,
                    segments=16,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    126.0,
                    200.0,
                    74.0,
                    26.0,
                    336.0,
                    -132.0,
                    rgb,
                    hi_rgb,
                    sw * 0.70,
                    env * 0.55,
                    with_tip_orb=False,
                    segments=16,
                )

        elif anim_id == "ex_overhead_reach":
            # Radiant golden sunbeam halo crest dynamically leaning inside ring!
            if step_phase in ("up", "left", "right"):
                lean_deg = (
                    0.0
                    if step_phase == "up"
                    else (-16.0 if step_phase == "left" else 16.0)
                )
                al = 0.65 + 0.35 * math.sin(t * 3.8)
                self._draw_tapered_arc_ribbon(
                    painter,
                    128.0,
                    134.0,
                    92.0,
                    92.0,
                    158.0 - lean_deg,
                    -36.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    al,
                    with_tip_orb=True,
                )
                self._draw_tapered_arc_ribbon(
                    painter,
                    128.0,
                    134.0,
                    92.0,
                    92.0,
                    22.0 - lean_deg,
                    36.0,
                    rgb,
                    hi_rgb,
                    sw * 1.0,
                    al,
                    with_tip_orb=True,
                )
                for idx, base_deg in enumerate((134.0, 46.0)):
                    rad = math.radians(base_deg - lean_deg)
                    pulse_r = 90.0 + math.sin(t * 4.2 + idx * 1.8) * 4.5
                    sx = 128.0 + math.cos(rad) * pulse_r
                    sy = 134.0 - math.sin(rad) * pulse_r
                    self._draw_sparkle_star(painter, sx, sy, 4.8, hi_rgb, al * 0.95)

        elif anim_id == "ex_belly_breath":
            # Front-layer dreamy translucent airflow motes swirling softly with inhale/exhale
            if step_phase in ("inhale", "exhale"):
                inward = step_phase == "inhale"
                for idx in range(4):
                    q = (t * 0.55 + idx * 0.25) % 1.0
                    side = -1.0 if idx % 2 == 0 else 1.0
                    dist = (1.0 - q) if inward else q
                    mx = 128.0 + side * (58.0 + dist * 46.0)
                    my = 148.0 + (idx - 1.5) * 20.0 - math.sin(q * math.pi) * 10.0
                    ma = math.sin(q * math.pi) * 0.85
                    self._draw_glow_orb(painter, mx, my, 2.0, hi_rgb, ma)

        elif anim_id == "ex_eye_track":
            if suppress_orb:
                painter.restore()
                return
            morph = self._ex_eye_morph
            # 1. Soft translucent dashed orbital guide track smoothly morphing oval <-> infinity!
            if step_phase != "close":
                track = QPainterPath()
                steps_n = 48
                for i in range(steps_n + 1):
                    tx, ty = self._eye_track_orb_pos_morphed(
                        step_phase, i / float(steps_n), morph
                    )
                    if i == 0:
                        track.moveTo(tx, ty)
                    else:
                        track.lineTo(tx, ty)
                pen_tr = QPen(
                    QColor(rgb[0], rgb[1], rgb[2], 78),
                    max(1.2, sw * 0.65),
                    Qt.PenStyle.DashLine,
                    Qt.PenCapStyle.RoundCap,
                )
                painter.setPen(pen_tr)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(track)

                # 2. Silky multi-segment luminous comet ribbon trail from live flight history (zero wrap snap!)
                if len(self._ex_orb_trail) >= 2:
                    pts = list(self._ex_orb_trail)
                else:
                    pts = [
                        self._eye_track_orb_pos_morphed(
                            step_phase,
                            (p - k_i * 0.015) % 1.0
                            if step_phase == "right"
                            else max(0.0, p - k_i * 0.015),
                            morph,
                        )
                        for k_i in range(12, -1, -1)
                    ]
                n_seg = max(1, len(pts) - 1)
                for idx_t in range(n_seg):
                    p0 = QPointF(pts[idx_t][0], pts[idx_t][1])
                    p1 = QPointF(pts[idx_t + 1][0], pts[idx_t + 1][1])
                    u = (idx_t + 1) / float(n_seg)
                    seg_w = max(1.2, (1.0 + u * 5.2))
                    painter.setPen(
                        _pen(QColor(250, 204, 21, int(42 + 168 * u * u)), seg_w * 1.7)
                    )
                    painter.drawLine(p0, p1)
                    painter.setPen(
                        _pen(QColor(255, 250, 220, int(190 * u * u)), max(0.8, seg_w * 0.55))
                    )
                    painter.drawLine(p0, p1)

            # 3. Radiant pulsing golden-cyan firefly orb + tiny trailing twinkle star!
            ox, oy = self._eye_track_orb_pos_morphed(step_phase, p, morph)
            dim = 0.48 if step_phase == "close" else 1.0
            glow_r = 21.0 + math.sin(t * 6.0) * 2.5
            og = QRadialGradient(QPointF(ox, oy), glow_r)
            og.setColorAt(0.0, QColor(255, 255, 255, int(250 * dim)))
            og.setColorAt(0.32, QColor(250, 204, 21, int(225 * dim)))
            og.setColorAt(0.66, QColor(56, 189, 248, int(115 * dim)))
            og.setColorAt(1.0, QColor(56, 189, 248, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(og))
            painter.drawEllipse(QPointF(ox, oy), glow_r, glow_r)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(252 * dim))))
            painter.drawEllipse(QPointF(ox, oy), 5.4, 5.4)
            if step_phase != "close":
                self._draw_sparkle_star(
                    painter,
                    ox + math.cos(t * 7.0) * 11.0,
                    oy + math.sin(t * 7.0) * 11.0,
                    3.8,
                    (254, 240, 138),
                    0.85,
                )

        elif anim_id == "ex_wrist_shake":
            if step_phase == "circle_cw":
                rot = t * 230.0
                for sx, sy in [(34.0, 152.0), (226.0, 152.0)]:
                    self._draw_tapered_arc_ribbon(
                        painter,
                        sx,
                        sy,
                        13.5,
                        13.5,
                        rot,
                        -235.0,
                        rgb,
                        hi_rgb,
                        sw * 0.92,
                        0.92,
                        with_tip_orb=False,
                        with_chevron=True,
                    )
            else:
                # Lively double-layered water-flick flutter ribbons + shimmering golden droplets!
                fl_a = 0.55 + 0.45 * abs(math.sin(t * 9.5))
                wob = math.sin(t * 16.0) * 4.5
                for side_sgn, cx_w in [(-1.0, 56.0), (1.0, 204.0)]:
                    s_deg = (135.0 if side_sgn < 0 else 45.0) + wob * side_sgn
                    sp_deg = 90.0 if side_sgn < 0 else -90.0
                    self._draw_tapered_arc_ribbon(
                        painter,
                        cx_w,
                        152.0,
                        22.0,
                        26.0,
                        s_deg,
                        sp_deg,
                        rgb,
                        hi_rgb,
                        sw * 0.95,
                        fl_a,
                        with_tip_orb=True,
                    )
                    self._draw_tapered_arc_ribbon(
                        painter,
                        cx_w,
                        152.0,
                        31.0,
                        34.0,
                        s_deg + (6.0 if side_sgn < 0 else -6.0),
                        sp_deg * 0.85,
                        sec_rgb,
                        hi_rgb,
                        sw * 0.65,
                        fl_a * 0.58,
                        with_tip_orb=False,
                    )
                    # Outward flicking golden dewdrop sparkle
                    dp = (t * 1.4 + (0.0 if side_sgn < 0 else 0.5)) % 1.0
                    self._draw_glow_orb(
                        painter,
                        cx_w + side_sgn * (24.0 + dp * 16.0),
                        148.0 - math.sin(dp * math.pi) * 12.0,
                        2.1,
                        hi_rgb,
                        math.sin(dp * math.pi) * 0.9,
                    )

        elif anim_id == "ex_finger_spread":
            if step_phase == "close":
                # Sleek glowing inward gather-squeeze ribbons beside both hands
                shift = math.sin(p * math.pi) * 4.0
                for sx, sgn in [(26.0, 1.0), (234.0, -1.0)]:
                    self._draw_flow_ribbon_line(
                        painter,
                        sx,
                        152.0,
                        sx + sgn * (20.0 + shift),
                        152.0,
                        rgb,
                        hi_rgb,
                        sw * 0.95,
                        env,
                        chevron_size=7.0,
                    )
            else:
                # Joyful blooming 5-petal golden starburst sparkles radiating from both hands!
                bloom = self._smoother(min(1.0, p / 0.32))
                for sx, base_ang in [(46.0, 180.0), (214.0, 0.0)]:
                    for idx, delta in enumerate((-52.0, -26.0, 0.0, 26.0, 52.0)):
                        rad = math.radians(base_ang + delta)
                        r0 = 6.0
                        r1 = 14.0 + bloom * 11.0
                        x0 = sx + math.cos(rad) * r0
                        y0 = 150.0 + math.sin(rad) * r0
                        x1 = sx + math.cos(rad) * r1
                        y1 = 150.0 + math.sin(rad) * r1
                        ray = QPainterPath()
                        ray.moveTo(x0, y0)
                        ray.lineTo(x1, y1)
                        self._draw_glow_path(
                            painter, ray, rgb, hi_rgb, max(1.4, sw * 0.72), env * bloom
                        )
                        if idx % 2 == 0:
                            self._draw_glow_orb(painter, x1, y1, 1.8, hi_rgb, env * bloom)
                    self._draw_sparkle_star(
                        painter,
                        sx + (-18.0 if base_ang > 90 else 18.0),
                        126.0,
                        4.8,
                        hi_rgb,
                        env * bloom,
                    )

        painter.restore()

    def _render_custom_sprite(
        self,
        painter: QPainter,
        *,
        pose: PetPose,
        t: float,
        facing_right: bool,
        bob_y: float,
        body_dx: float,
        body_tilt: float,
        shear_x: float,
        roll_deg: float,
        sx: float,
        sy: float,
        burrow_depth: float,
        rest_nest_depth: float,
        is_exercise: bool,
        exercise_anim_id: str,
        exercise_paused: bool,
        exercise_frozen: bool,
        render_scale: float,
        dpr: float,
        use_live_gpu: bool = True,
    ) -> None:
        pix = (
            self._custom_movie.currentPixmap()
            if self._custom_movie is not None
            else self._custom_pixmap
        )
        if pix is None or pix.isNull():
            return

        painter.save()
        if pose == "burrow_peek" and burrow_depth > 0.02:
            painter.setClipRect(QRectF(0.0, 0.0, BASE_W, 240.0))
        elif pose == "break_relax" and rest_nest_depth > 0.05:
            painter.setClipRect(QRectF(0.0, 0.0, BASE_W, 244.0))

        style_kind = str(self._custom_config.get("avatar_style", "sticker"))
        jelly_k = max(0.0, min(1.5, float(self._custom_config.get("jelly_strength", 1.0))))
        tilt_3d_on = bool(self._custom_config.get("enable_3d_tilt", True))

        sheen_map = {
            "acrylic": 0.54,
            "crystal_orb": 0.46,
            "polaroid": 0.26,
            "sticker": 0.18,
            "cutout": 0.13,
        }
        sheen_strength = sheen_map.get(style_kind, 0.20) if tilt_3d_on else 0.0

        # Organic breathing cycle (softened when frozen or deeply resting)
        if is_exercise and (exercise_paused or exercise_frozen):
            breath_val = 0.0
        elif pose in ("break_relax", "sleepy"):
            breath_val = math.sin(t * 1.35) * 0.72 * jelly_k
        else:
            breath_val = math.sin(t * 2.45) * 0.85 * jelly_k

        # Emotional lighting params
        blush_val = 0.0
        if pose == "petting_bliss":
            blush_val = 0.82
        elif pose in ("happy", "joy_hop", "sing_hum"):
            blush_val = 0.35
        elif is_exercise:
            blush_val = max(0.0, min(1.0, self.s_blush.value)) * 0.65

        dim_val = 0.0
        if pose == "sleepy":
            dim_val = 0.55
        elif pose == "break_relax":
            dim_val = 0.38 * max(0.2, min(1.0, rest_nest_depth))

        rim_rgb = (1.0, 1.0, 1.0)
        rim_glow = 0.0
        if is_exercise:
            rgb, _, _ = self._exercise_category_palette(exercise_anim_id)
            rim_rgb = (rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
            rim_glow = 0.65
        elif pose == "remind_stand":
            rim_rgb = (1.0, 0.85, 0.35)
            rim_glow = 0.72 * (0.65 + 0.35 * math.sin(t * 6.5))
        elif pose == "memo_alert":
            rim_rgb = (0.35, 0.82, 1.0)
            rim_glow = 0.70 * (0.65 + 0.35 * math.sin(t * 6.0))
        elif self._custom_palette and pose in ("happy", "joy_hop", "petting_bliss"):
            c0 = self._custom_palette[0]
            rim_rgb = (c0.redF(), c0.greenF(), c0.blueF())
            rim_glow = 0.38

        rendered_gpu = False
        if use_live_gpu:
            engine = Live25DMeshEngine.instance()
            if engine.available:
                out_w = max(160, min(480, int(round(BASE_W * render_scale * dpr))))
                out_h = max(160, min(480, int(round(BASE_H * render_scale * dpr))))
                eff_dx_screen = -body_dx if facing_right else body_dx
                eff_tilt = -body_tilt if facing_right else body_tilt
                eff_shear = -shear_x if facing_right else shear_x
                eff_roll = -roll_deg if facing_right else roll_deg
                eff_sway = -self.s_custom_sway.value if facing_right else self.s_custom_sway.value
                eff_poke_u = (1.0 - self._poke_uv[0]) if facing_right else self._poke_uv[0]

                tex_ver = self._custom_version
                if self._custom_movie is not None:
                    tex_ver = self._custom_version * 100000 + max(
                        0, self._custom_movie.currentFrameNumber()
                    )

                params = Live25DParams(
                    breath=breath_val,
                    top_sway=max(-0.34, min(0.34, eff_sway)),
                    top_nod=max(-0.24, min(0.24, self.s_custom_nod.value)),
                    scale_x=max(0.80, min(1.22, sx)),
                    scale_y=max(0.80, min(1.22, sy)),
                    shear_x=max(-0.18, min(0.18, eff_shear)),
                    tilt_deg=max(-32.0, min(32.0, eff_tilt)),
                    roll_deg=eff_roll,
                    offset_x=eff_dx_screen / (BASE_W * 0.5),
                    offset_y=-bob_y / (BASE_H * 0.5),
                    flip_x=facing_right,
                    yaw_deg=self.s_custom_yaw.value if tilt_3d_on else 0.0,
                    pitch_deg=self.s_custom_pitch.value if tilt_3d_on else 0.0,
                    poke_u=eff_poke_u,
                    poke_v=self._poke_uv[1],
                    poke_amp=max(0.0, min(1.4, abs(self.s_poke_amp.value))),
                    poke_phase=self._poke_t,
                    sheen_strength=sheen_strength,
                    blush=blush_val,
                    dim=dim_val,
                    rim_rgb=rim_rgb,
                    rim_glow=rim_glow,
                    time_sec=t,
                    box_height_ndc=1.46 if is_exercise else 1.54,
                    base_y_ndc=-0.815 if is_exercise else -0.820,
                )
                qimg = engine.render_to_qimage(
                    self._custom_path or "__custom__",
                    tex_ver,
                    pix,
                    out_w,
                    out_h,
                    params,
                )
                if qimg is not None and not qimg.isNull():
                    painter.drawImage(QRectF(0.0, 0.0, BASE_W, BASE_H), qimg)
                    rendered_gpu = True

        if not rendered_gpu:
            # Silky CPU fallback (also used for instant static icon/thumbnail snapshots!)
            painter.save()
            if facing_right:
                painter.translate(130.0, 0.0)
                painter.scale(-1.0, 1.0)
                painter.translate(-130.0, 0.0)
            pivot_y = 236.0
            painter.translate(130.0 + body_dx, pivot_y + bob_y)
            if abs(roll_deg) > 0.1:
                painter.translate(0.0, -96.0)
                painter.rotate(roll_deg)
                painter.translate(0.0, 96.0)
            if abs(body_tilt) > 0.05:
                painter.rotate(body_tilt)
            if abs(shear_x) > 1e-4:
                painter.setTransform(QTransform().shear(-shear_x, 0.0), True)
            painter.scale(sx, sy)
            painter.translate(-130.0, -pivot_y)

            box_h = 194.0 if is_exercise else 206.0
            target = QRectF(
                130.0 - box_h * 0.5,
                238.0 - box_h,
                box_h,
                box_h,
            )
            crisp = self._get_crisp(pix, max(256, int(round(box_h * render_scale * dpr * 1.25))))
            aspect = crisp.width() / max(1, crisp.height())
            dw = target.width() if aspect >= 1.0 else target.height() * aspect
            dh = target.width() / aspect if aspect >= 1.0 else target.height()
            dx = target.x() + (target.width() - dw) * 0.5
            dy = target.bottom() - dh
            painter.drawPixmap(QRectF(dx, dy, dw, dh), crisp, QRectF(crisp.rect()))
            painter.restore()

        # Expressive animated teardrops for custom avatars during cry_pout!
        if pose == "cry_pout":
            self._draw_custom_tears(painter, t, bob_y)

        painter.restore()

    def _draw_custom_tears(self, painter: QPainter, t: float, bob_y: float) -> None:
        """Draw cute translucent anime tear droplets flanking a custom avatar when crying."""
        painter.save()
        for side, phase_off in [(-1.0, 0.0), (1.0, 0.45)]:
            for idx in range(2):
                p = (t * 1.45 + phase_off + idx * 0.5) % 1.0
                arc_x = 130.0 + side * (46.0 + p * 26.0)
                arc_y = 112.0 + bob_y - math.sin(p * math.pi) * 14.0 + p * p * 34.0
                al = int(math.sin(p * math.pi) * 235)
                if al <= 4:
                    continue
                r = 4.6 * (1.0 - 0.25 * p)
                drop = QPainterPath()
                drop.moveTo(arc_x, arc_y - r * 1.35)
                drop.cubicTo(
                    arc_x + r * 1.05,
                    arc_y + r * 0.15,
                    arc_x + r * 0.9,
                    arc_y + r * 1.25,
                    arc_x,
                    arc_y + r * 1.25,
                )
                drop.cubicTo(
                    arc_x - r * 0.9,
                    arc_y + r * 1.25,
                    arc_x - r * 1.05,
                    arc_y + r * 0.15,
                    arc_x,
                    arc_y - r * 1.35,
                )
                painter.setPen(_pen(QColor(2, 132, 199, int(al * 0.85)), 1.2))
                painter.setBrush(QBrush(QColor(186, 230, 253, al)))
                painter.drawPath(drop)
        painter.restore()

    def _draw_ground_shadow(
        self, painter: QPainter, scale: float, alpha_mult: float = 1.0, cx: float = 130.0
    ) -> None:
        grad = QRadialGradient(cx, 246.0, 54.0 * scale)
        grad.setColorAt(0.0, QColor(32, 52, 40, int(56 * alpha_mult)))
        grad.setColorAt(0.65, QColor(32, 52, 40, int(18 * alpha_mult)))
        grad.setColorAt(1.0, QColor(32, 52, 40, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QPointF(cx, 246.0), 52.0 * scale, 10.0 * scale)

    def _draw_soft_aura(
        self,
        painter: QPainter,
        pose: PetPose,
        t: float,
        exercise_anim_id: str = "",
        exercise_step_progress: float = 0.0,
    ) -> None:
        pulse = 0.90 + 0.10 * (0.7 * math.sin(t * 2.8) + 0.3 * math.sin(t * 5.6 + 0.7))
        grad = QRadialGradient(128.0, 136.0, 116.0 * pulse)
        use_custom_pal = (
            self._style == "custom"
            and bool(self._custom_config.get("auto_palette", True))
            and len(self._custom_palette) >= 2
        )
        if pose == "remind_stand":
            grad.setColorAt(0.0, QColor(250, 224, 96, 68))
            grad.setColorAt(0.55, QColor(140, 225, 115, 36))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif pose == "memo_alert":
            grad.setColorAt(0.0, QColor(96, 208, 255, 72))
            grad.setColorAt(0.6, QColor(180, 240, 255, 30))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif pose == "petting_bliss":
            grad.setColorAt(0.0, QColor(255, 182, 206, 54))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif pose == "break_relax":
            grad.setColorAt(0.0, QColor(120, 228, 168, 52))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif pose == "exercise":
            rgb, hi_rgb, sec_rgb = self._exercise_category_palette(exercise_anim_id)
            wave = 0.85 + 0.15 * math.sin(exercise_step_progress * math.pi)
            grad.setColorAt(0.0, QColor(hi_rgb[0], hi_rgb[1], hi_rgb[2], int(62 * wave)))
            grad.setColorAt(0.50, QColor(sec_rgb[0], sec_rgb[1], sec_rgb[2], int(34 * wave)))
            grad.setColorAt(0.82, QColor(rgb[0], rgb[1], rgb[2], int(14 * wave)))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif use_custom_pal:
            c0 = self._custom_palette[0]
            c1 = self._custom_palette[1]
            grad.setColorAt(0.0, QColor(c0.red(), c0.green(), c0.blue(), 62))
            grad.setColorAt(0.6, QColor(c1.red(), c1.green(), c1.blue(), 30))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        elif self._style in VECTOR_ANIMAL_STYLES:
            a0, a1 = get_pet_spec(self._style).aura_rgb
            grad.setColorAt(0.0, QColor(a0[0], a0[1], a0[2], 62))
            grad.setColorAt(0.6, QColor(a1[0], a1[1], a1[2], 30))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        else:
            grad.setColorAt(0.0, QColor(186, 242, 132, 58))
            grad.setColorAt(0.6, QColor(168, 232, 255, 28))
            grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawEllipse(QPointF(128.0, 136.0), 114.0 * pulse, 114.0 * pulse)

    def _draw_vector_z(
        self, painter: QPainter, x: float, y: float, size: float, color: QColor
    ) -> None:
        z = QPainterPath()
        z.moveTo(x - size * 0.48, y - size * 0.48)
        z.lineTo(x + size * 0.48, y - size * 0.48)
        z.lineTo(x - size * 0.48, y + size * 0.48)
        z.lineTo(x + size * 0.48, y + size * 0.48)
        painter.setPen(_pen(QColor(255, 255, 255, color.alpha()), 4.2))
        painter.drawPath(z)
        painter.setPen(_pen(color, 2.2))
        painter.drawPath(z)
