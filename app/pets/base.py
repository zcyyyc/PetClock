"""Shared vector-animal rig contract, render state, and cel-shaded drawing primitives.

Coordinate convention:
- All vector rigs draw in 260.0 x 264.0 base logical pixels.
- Horizontal center `cx = 130.0`, ground shadow at `(130.0, 246.0)`,
  feet resting around `y = 236..240`, idle safe box `x in [34, 226]`, `y in [38, 242]`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Literal

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTransform,
)

BASE_W = 260.0
BASE_H = 264.0
BASE_CX = 130.0


@dataclass
class AnimalRenderState:
    """Snapshot of smoothed spring channels and animation metadata passed to animal rigs."""

    pose: str = "idle"
    t: float = 0.0
    dt: float = 0.016
    action_progress: float = 0.0
    blink: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    facing_right: bool = False
    bob_y: float = 0.0
    body_dx: float = 0.0
    body_tilt: float = 0.0
    shear_x: float = 0.0
    roll_deg: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    arm_l: float = 0.0
    arm_l_dx: float = 0.0
    arm_l_dy: float = 0.0
    arm_l_sx: float = 1.0
    arm_l_sy: float = 1.0
    arm_r: float = 0.0
    arm_r_dx: float = 0.0
    arm_r_dy: float = 0.0
    arm_r_sx: float = 1.0
    arm_r_sy: float = 1.0
    foot_l: float = 0.0
    foot_l_dx: float = 0.0
    foot_l_dy: float = 0.0
    foot_l_sx: float = 1.0
    foot_l_sy: float = 1.0
    foot_r: float = 0.0
    foot_r_dx: float = 0.0
    foot_r_dy: float = 0.0
    foot_r_sx: float = 1.0
    foot_r_sy: float = 1.0
    crown_deg: float = 0.0
    crown_dx: float = 0.0
    crown_dy: float = 0.0
    crown_sc: float = 1.0
    stamen_deg: float = 0.0
    stamen_sc: float = 1.0
    face_dx: float = 0.0
    face_dy: float = 0.0
    mouth_y: float = 1.0
    face_mode: str = "happy"
    blush: float = 0.0
    burrow_depth: float = 0.0
    rest_nest_depth: float = 0.0
    hop_arc: float = 0.0
    hop_phase: float = 0.0
    is_exercise: bool = False
    exercise_anim_id: str = ""
    exercise_step_phase: str = ""
    exercise_step_progress: float = 0.0
    exercise_paused: bool = False
    exercise_frozen: bool = False
    ex_breath_puff: float = 0.0
    ex_breath_phase: float = 0.0
    use_live_gpu: bool = True
    render_scale: float = 1.0
    dpr: float = 1.0
    custom_sway: float = 0.0
    custom_nod: float = 0.0
    custom_yaw: float = 0.0
    custom_pitch: float = 0.0
    poke_u: float = 0.5
    poke_v: float = 0.55
    poke_amp: float = 0.0
    poke_phase: float = 0.0
    snap_immediate: bool = False


@dataclass
class AnimalPoseTargets:
    """Target spring bone values returned by a rig for its signature poses."""

    bob_y: float = 0.0
    body_dx: float = 0.0
    tilt: float = 0.0
    shear_x: float = 0.0
    roll_deg: float = 0.0
    sx: float = 1.0
    sy: float = 1.0
    arm_l: float = 0.0
    arm_r: float = 0.0
    foot_l: float = 0.0
    foot_r: float = 0.0
    crown_deg: float = 0.0
    crown_dx: float = 0.0
    crown_dy: float = 0.0
    crown_sc: float = 1.0
    stamen_deg: float = 0.0
    stamen_sc: float = 1.0
    face_dx: float = 0.0
    face_dy: float = 0.0
    mouth_y: float = 1.0
    face_mode: str = "happy"
    blush: float = 0.0
    emotion_badge: Literal["none", "excl", "quest", "sweat"] = "none"
    gaze_override: tuple[float, float] | None = None


# ---------------------------------------------------------------------------
# Math & Pen Primitives
# ---------------------------------------------------------------------------
def _to_qcolor(color: QColor | str) -> QColor:
    return QColor(color) if isinstance(color, str) else QColor(color)


def ink_pen(color: QColor | str, width: float = 2.4) -> QPen:
    """Create a crisp cel-shaded outline pen with rounded caps and joins."""
    return QPen(
        _to_qcolor(color),
        width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


def clamp(v: float, lo: float, hi: float) -> float:
    """Clamp `v` into `[lo, hi]`."""
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(x: float) -> float:
    """Cubic Hermite smoothstep on `[0.0, 1.0]`."""
    c = clamp(x, 0.0, 1.0)
    return c * c * (3.0 - 2.0 * c)


# ---------------------------------------------------------------------------
# Shared Body Transform & Expressive Facial Rendering Helpers
# ---------------------------------------------------------------------------
def apply_body_transform(
    painter: QPainter,
    st: AnimalRenderState,
    pivot_x: float = 130.0,
    pivot_y: float = 234.0,
    center_y: float = 152.0,
) -> None:
    """Apply facing flip, bounce, cartwheel roll, tilt, shear, and squash/stretch.

    Caller should wrap this in `painter.save()` / `painter.restore()`.
    """
    if st.facing_right:
        painter.translate(BASE_CX, 0.0)
        painter.scale(-1.0, 1.0)
        painter.translate(-BASE_CX, 0.0)

    painter.translate(pivot_x + st.body_dx, pivot_y + st.bob_y)

    if abs(st.roll_deg) > 0.1:
        cy_rel = center_y - pivot_y
        painter.translate(0.0, cy_rel)
        painter.rotate(st.roll_deg)
        painter.translate(0.0, -cy_rel)

    if abs(st.body_tilt) > 1e-4:
        painter.rotate(st.body_tilt)

    if abs(st.shear_x) > 1e-4:
        painter.setTransform(QTransform().shear(-st.shear_x, 0.0), True)

    if abs(st.sx - 1.0) > 1e-4 or abs(st.sy - 1.0) > 1e-4:
        painter.scale(st.sx, st.sy)

    painter.translate(-pivot_x, -pivot_y)


def draw_chibi_eyes(
    painter: QPainter,
    *,
    left_pos: tuple[float, float],
    right_pos: tuple[float, float],
    mode: str,
    blink: float,
    t: float,
    gaze_x: float,
    gaze_y: float,
    ink_color: QColor | str,
    iris_top: str = "#361709",
    iris_mid: str = "#633217",
    iris_bot: str = "#AA6633",
    eye_rx: float = 6.8,
    eye_ry: float = 7.6,
    rot_deg: float = 0.0,
    half_lidded: bool = False,
    exercise_mode: bool = False,
) -> None:
    """Render all 11 chibi `FaceMode` eye expressions in 260x264 logical pixel space."""
    ink = _to_qcolor(ink_color)
    gx_c = clamp(gaze_x, -1.0, 1.0)
    gy_c = clamp(gaze_y, -1.0, 1.0)
    open_r = max(0.08, 1.0 - clamp(blink, 0.0, 1.0))

    s_ref = max(4.2, (eye_rx + eye_ry) * 0.5)
    w_line = clamp(s_ref * 0.30, 1.65, 2.75)
    w_thin = clamp(s_ref * 0.18, 1.15, 1.9)

    eff_mode = mode if mode in {
        "happy",
        "open",
        "calm_closed",
        "bliss",
        "effort",
        "flustered",
        "shocked",
        "dizzy",
        "yawn",
        "cry",
        "sleepy",
    } else "happy"

    eyes = ((left_pos[0], left_pos[1], -1.0), (right_pos[0], right_pos[1], 1.0))

    if eff_mode in ("happy", "open"):
        gaze_mag = math.hypot(gx_c, gy_c)
        show_ex_sclera = exercise_mode and gaze_mag > 0.08
        for ex, ey, side in eyes:
            painter.save()
            painter.translate(ex, ey)
            if abs(rot_deg) > 1e-4:
                painter.rotate(rot_deg)

            if open_r <= 0.18:
                arc = QPainterPath()
                arc.moveTo(-eye_rx * 0.95, eye_ry * 0.08)
                arc.cubicTo(
                    -eye_rx * 0.32,
                    eye_ry * 0.48,
                    eye_rx * 0.32,
                    eye_ry * 0.48,
                    eye_rx * 0.95,
                    eye_ry * 0.08,
                )
                painter.setPen(ink_pen(ink, w_line))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(arc)
            elif show_ex_sclera:
                outer_rx = eye_rx * 1.10
                outer_ry = eye_ry * 1.06 * open_r
                eye_clip = QPainterPath()
                eye_clip.addEllipse(QPointF(0.0, 0.0), outer_rx, outer_ry)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor("#FFFDF9")))
                painter.drawPath(eye_clip)

                rr = math.radians(-rot_deg)
                cr, sr = math.cos(rr), math.sin(rr)
                gx_px = gx_c * outer_rx * 0.46
                gy_px = gy_c * outer_ry * 0.42
                ox_g = gx_px * cr - gy_px * sr
                oy_g = gx_px * sr + gy_px * cr
                iris_rx = eye_rx * 0.78
                iris_ry = eye_ry * 0.80 * open_r

                painter.save()
                painter.setClipPath(eye_clip)
                eg = QLinearGradient(ox_g, oy_g - iris_ry, ox_g, oy_g + iris_ry)
                eg.setColorAt(0.0, QColor(iris_top))
                eg.setColorAt(0.58, QColor(iris_mid))
                eg.setColorAt(1.0, QColor(iris_bot))
                painter.setPen(ink_pen(ink, w_thin * 0.85))
                painter.setBrush(QBrush(eg))
                painter.drawEllipse(QPointF(ox_g, oy_g), iris_rx, iris_ry)

                if open_r > 0.35:
                    rim_g = QRadialGradient(
                        QPointF(ox_g, oy_g + iris_ry * 0.40), iris_rx * 0.76
                    )
                    rim_g.setColorAt(0.0, QColor(255, 226, 158, int(150 * open_r)))
                    rim_g.setColorAt(0.65, QColor(246, 178, 92, int(72 * open_r)))
                    rim_g.setColorAt(1.0, QColor(246, 178, 92, 0))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(rim_g))
                    painter.drawEllipse(
                        QPointF(ox_g, oy_g + iris_ry * 0.35),
                        iris_rx * 0.68,
                        iris_ry * 0.42,
                    )

                hi_a = int(clamp((open_r - 0.18) / 0.42, 0.0, 1.0) * 252)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(255, 255, 255, hi_a)))
                painter.drawEllipse(
                    QPointF(ox_g - iris_rx * 0.32, oy_g - iris_ry * 0.32),
                    iris_rx * 0.36,
                    iris_ry * 0.28,
                )
                painter.drawEllipse(
                    QPointF(ox_g + iris_rx * 0.34, oy_g + iris_ry * 0.34),
                    iris_rx * 0.18,
                    iris_ry * 0.16,
                )
                painter.restore()

                painter.setPen(ink_pen(ink, w_thin * 1.05))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(eye_clip)

                if half_lidded:
                    lid_y = -outer_ry * 0.24
                    painter.setPen(ink_pen(ink, w_line * 0.95))
                    painter.drawLine(
                        QPointF(-outer_rx * 1.08, lid_y),
                        QPointF(outer_rx * 1.08, lid_y),
                    )
            else:
                rx = eye_rx
                ry = eye_ry * (0.74 if half_lidded else 1.0) * open_r
                ox_g = gx_c * rx * 0.26
                oy_g = gy_c * ry * 0.22

                if half_lidded:
                    # Zen half-lidded glossy iris with calm horizontal upper eyelid bar
                    clip_p = QPainterPath()
                    clip_p.addRect(
                        -rx * 1.45,
                        -ry * 0.26,
                        rx * 2.9,
                        ry * 1.85,
                    )
                    painter.save()
                    painter.setClipPath(clip_p)
                    eg = QLinearGradient(0.0, -ry, 0.0, ry)
                    eg.setColorAt(0.0, QColor(iris_top))
                    eg.setColorAt(0.58, QColor(iris_mid))
                    eg.setColorAt(1.0, QColor(iris_bot))
                    painter.setPen(ink_pen(ink, w_thin))
                    painter.setBrush(QBrush(eg))
                    painter.drawEllipse(QPointF(ox_g, oy_g + ry * 0.06), rx, ry * 1.04)

                    if open_r > 0.35:
                        rim_g = QRadialGradient(
                            QPointF(ox_g, oy_g + ry * 0.48), rx * 0.72
                        )
                        rim_g.setColorAt(0.0, QColor(255, 224, 152, int(135 * open_r)))
                        rim_g.setColorAt(0.65, QColor(246, 178, 92, int(65 * open_r)))
                        rim_g.setColorAt(1.0, QColor(246, 178, 92, 0))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(QBrush(rim_g))
                        painter.drawEllipse(
                            QPointF(ox_g, oy_g + ry * 0.42), rx * 0.65, ry * 0.40
                        )

                    hi_a = int(clamp((open_r - 0.18) / 0.42, 0.0, 1.0) * 245)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(255, 255, 255, hi_a)))
                    painter.drawEllipse(
                        QPointF(ox_g - rx * 0.28, oy_g + ry * 0.04),
                        rx * 0.28,
                        ry * 0.26,
                    )
                    painter.drawEllipse(
                        QPointF(ox_g + rx * 0.32, oy_g + ry * 0.46),
                        rx * 0.14,
                        ry * 0.14,
                    )
                    painter.restore()

                    # Calm straight/softly drooping zen upper eyelid
                    lid = QPainterPath()
                    lid.moveTo(-rx * 1.18, -ry * 0.28)
                    lid.quadTo(0.0, -ry * 0.16, rx * 1.18, -ry * 0.28)
                    painter.setPen(ink_pen(ink, w_line))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(lid)
                else:
                    eg = QLinearGradient(0.0, -ry, 0.0, ry)
                    eg.setColorAt(0.0, QColor(iris_top))
                    eg.setColorAt(0.58, QColor(iris_mid))
                    eg.setColorAt(1.0, QColor(iris_bot))
                    painter.setPen(ink_pen(ink, w_thin))
                    painter.setBrush(QBrush(eg))
                    painter.drawEllipse(QPointF(ox_g, oy_g), rx, ry)

                    # Warm lower iris glow crescent
                    if open_r > 0.35:
                        rim_g = QRadialGradient(
                            QPointF(ox_g, oy_g + ry * 0.42), rx * 0.72
                        )
                        rim_g.setColorAt(0.0, QColor(255, 226, 156, int(148 * open_r)))
                        rim_g.setColorAt(0.65, QColor(246, 178, 92, int(70 * open_r)))
                        rim_g.setColorAt(1.0, QColor(246, 178, 92, 0))
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(QBrush(rim_g))
                        painter.drawEllipse(
                            QPointF(ox_g, oy_g + ry * 0.36), rx * 0.68, ry * 0.42
                        )

                    # Tiny lively outer eyelash flick
                    painter.setPen(ink_pen(ink, w_line * 0.85))
                    lx = side * rx
                    painter.drawLine(
                        QPointF(lx * 0.90, -ry * 0.36),
                        QPointF(lx * 1.16, -ry * 0.56),
                    )

                    # Specular sparkle highlights
                    hi_a = int(clamp((open_r - 0.18) / 0.42, 0.0, 1.0) * 252)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(255, 255, 255, hi_a)))
                    painter.drawEllipse(
                        QPointF(ox_g - rx * 0.30, oy_g - ry * 0.32),
                        rx * 0.35,
                        ry * 0.27,
                    )
                    painter.drawEllipse(
                        QPointF(ox_g + rx * 0.33, oy_g + ry * 0.34),
                        rx * 0.18,
                        ry * 0.15,
                    )
                    if open_r > 0.65:
                        painter.drawEllipse(
                            QPointF(ox_g + rx * 0.28, oy_g - ry * 0.40),
                            rx * 0.11,
                            ry * 0.10,
                        )
            painter.restore()
        return

    if eff_mode == "calm_closed":
        for ex, ey, side in eyes:
            painter.save()
            painter.translate(ex, ey)
            if abs(rot_deg) > 1e-4:
                painter.rotate(rot_deg)
            crease = QPainterPath()
            crease.moveTo(-eye_rx * 0.82, -eye_ry * 0.32)
            crease.cubicTo(
                -eye_rx * 0.25,
                eye_ry * 0.06,
                eye_rx * 0.25,
                eye_ry * 0.06,
                eye_rx * 0.82,
                -eye_ry * 0.32,
            )
            painter.setPen(ink_pen(QColor(186, 134, 96, 86), w_thin * 0.72))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(crease)

            arc = QPainterPath()
            arc.moveTo(-eye_rx * 1.02, -eye_ry * 0.12)
            arc.cubicTo(
                -eye_rx * 0.36,
                eye_ry * 0.46,
                eye_rx * 0.36,
                eye_ry * 0.46,
                eye_rx * 1.02,
                -eye_ry * 0.12,
            )
            painter.setPen(ink_pen(ink, w_line))
            painter.drawPath(arc)

            ox_l = side * eye_rx * 0.88
            painter.setPen(ink_pen(ink, w_thin * 0.85))
            painter.drawLine(
                QPointF(ox_l, -eye_ry * 0.04),
                QPointF(ox_l + side * eye_rx * 0.30, eye_ry * 0.16),
            )
            painter.restore()
        return

    if eff_mode == "bliss":
        for ex, ey, _side in eyes:
            painter.save()
            painter.translate(ex, ey)
            if abs(rot_deg) > 1e-4:
                painter.rotate(rot_deg)
            arc = QPainterPath()
            arc.moveTo(-eye_rx * 1.0, eye_ry * 0.26)
            arc.cubicTo(
                -eye_rx * 0.38,
                -eye_ry * 0.56,
                eye_rx * 0.38,
                -eye_ry * 0.56,
                eye_rx * 1.0,
                eye_ry * 0.26,
            )
            painter.setPen(ink_pen(ink, w_line * 1.08))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(arc)
            painter.restore()
        return

    if eff_mode == "effort":
        for ex, ey, side in eyes:
            painter.save()
            painter.translate(ex, ey)
            if abs(rot_deg) > 1e-4:
                painter.rotate(rot_deg)
            ch = QPainterPath()
            if side < 0.0:
                ch.moveTo(-eye_rx * 0.82, -eye_ry * 0.48)
                ch.quadTo(eye_rx * 0.45, -eye_ry * 0.06, eye_rx * 0.72, 0.0)
                ch.quadTo(eye_rx * 0.45, eye_ry * 0.12, -eye_rx * 0.82, eye_ry * 0.48)
            else:
                ch.moveTo(eye_rx * 0.82, -eye_ry * 0.48)
                ch.quadTo(-eye_rx * 0.45, -eye_ry * 0.06, -eye_rx * 0.72, 0.0)
                ch.quadTo(-eye_rx * 0.45, eye_ry * 0.12, eye_rx * 0.82, eye_ry * 0.48)
            painter.setPen(ink_pen(ink, w_line * 1.05))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(ch)
            painter.restore()
        return

    if eff_mode == "flustered":
        for ex, ey, _side in eyes:
            painter.save()
            painter.translate(ex, ey)
            painter.setPen(ink_pen(ink, w_line * 0.92))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(0.0, 0.0), eye_rx * 1.06, eye_ry * 1.02)
            px = gx_c * eye_rx * 0.34
            py = gy_c * eye_ry * 0.30
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(ink))
            painter.drawEllipse(QPointF(px, py), eye_rx * 0.42, eye_ry * 0.40)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(
                QPointF(px - eye_rx * 0.15, py - eye_ry * 0.14),
                eye_rx * 0.15,
                eye_ry * 0.14,
            )
            painter.restore()
        return

    if eff_mode == "shocked":
        jit = math.sin(t * 28.0) * eye_rx * 0.14
        for ex, ey, _side in eyes:
            painter.save()
            painter.translate(ex, ey)
            painter.setPen(ink_pen(ink, w_line * 0.95))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(QPointF(0.0, 0.0), eye_rx * 1.12, eye_ry * 1.08)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(ink))
            painter.drawEllipse(QPointF(jit, 0.0), eye_rx * 0.36, eye_ry * 0.34)
            painter.restore()
        return

    if eff_mode == "dizzy":
        max_r = min(eye_rx, eye_ry) * 1.04
        for ex, ey, _side in eyes:
            painter.save()
            painter.translate(ex, ey)
            painter.rotate(t * 280.0)
            sp = QPainterPath()
            steps = 36
            for i in range(steps):
                a = i * 0.38
                r = (i / (steps - 1)) * max_r
                px, py = math.cos(a) * r, math.sin(a) * r
                if i == 0:
                    sp.moveTo(px, py)
                else:
                    sp.lineTo(px, py)
            painter.setPen(ink_pen(ink, w_thin * 1.05))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(sp)
            painter.restore()
        return

    if eff_mode == "yawn":
        for ex, ey, side in eyes:
            painter.save()
            painter.translate(ex, ey)
            if abs(rot_deg) > 1e-4:
                painter.rotate(rot_deg)
            arc = QPainterPath()
            arc.moveTo(-eye_rx * 0.95, -eye_ry * 0.08)
            arc.cubicTo(
                -eye_rx * 0.32,
                eye_ry * 0.46,
                eye_rx * 0.32,
                eye_ry * 0.46,
                eye_rx * 0.95,
                -eye_ry * 0.08,
            )
            painter.setPen(ink_pen(ink, w_line))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(arc)
            # Tiny sleepy tear glint at outer corner
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(150, 224, 255, 225)))
            painter.drawEllipse(
                QPointF(side * eye_rx * 0.92, eye_ry * 0.28),
                eye_rx * 0.30,
                eye_ry * 0.24,
            )
            painter.restore()
        return

    if eff_mode == "cry":
        vib = math.sin(t * 24.0) * 0.65
        for ex, ey, side in eyes:
            painter.save()
            painter.translate(ex, ey + vib * 0.5)
            painter.setPen(ink_pen(ink, w_line * 0.92))
            painter.setBrush(QBrush(QColor(iris_mid)))
            painter.drawEllipse(QPointF(0.0, 0.0), eye_rx * 1.02, eye_ry * 0.98)

            tg = QLinearGradient(0.0, -eye_ry * 0.3, 0.0, eye_ry)
            tg.setColorAt(0.0, QColor(186, 240, 255, 85))
            tg.setColorAt(0.55, QColor(156, 232, 255, 232))
            tg.setColorAt(1.0, QColor(235, 252, 255, 252))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(tg))
            painter.drawEllipse(
                QPointF(0.0, eye_ry * 0.36), eye_rx * 0.82, eye_ry * 0.48
            )

            painter.setBrush(QBrush(QColor("#FFFFFF")))
            painter.drawEllipse(
                QPointF(-eye_rx * 0.30, -eye_ry * 0.30),
                eye_rx * 0.34,
                eye_ry * 0.29,
            )
            painter.restore()

            # Animated falling teardrop
            drop_p = (t * 1.4 + (0.0 if side < 0.0 else 0.5)) % 1.0
            dx = ex + side * (eye_rx * 0.85 + drop_p * 5.2)
            dy = ey + eye_ry * 0.85 + drop_p * 16.0
            al = int(math.sin(drop_p * math.pi) * 238)
            tr = clamp(s_ref * 0.42, 2.2, 4.0)
            td = QPainterPath()
            td.moveTo(dx, dy - tr * 1.35)
            td.cubicTo(dx + tr * 1.1, dy + tr * 0.2, dx + tr * 0.9, dy + tr * 1.45, dx, dy + tr * 1.45)
            td.cubicTo(dx - tr * 0.9, dy + tr * 1.45, dx - tr * 1.1, dy + tr * 0.2, dx, dy - tr * 1.35)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(135, 224, 255, al)))
            painter.drawPath(td)
        return

    # "sleepy"
    for ex, ey, _side in eyes:
        painter.save()
        painter.translate(ex, ey)
        if abs(rot_deg) > 1e-4:
            painter.rotate(rot_deg)
        arc = QPainterPath()
        arc.moveTo(-eye_rx * 0.98, -eye_ry * 0.10)
        arc.cubicTo(
            -eye_rx * 0.32,
            eye_ry * 0.48,
            eye_rx * 0.32,
            eye_ry * 0.48,
            eye_rx * 0.98,
            -eye_ry * 0.10,
        )
        painter.setPen(ink_pen(ink, w_line * 0.95))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(arc)
        painter.restore()


def draw_rosy_cheeks(
    painter: QPainter,
    left_pos: tuple[float, float],
    right_pos: tuple[float, float],
    strength: float,
    rx: float = 10.5,
    ry: float = 6.2,
    hatch: bool = True,
    color: tuple[int, int, int] = (255, 145, 162),
) -> None:
    """Draw soft radial blush ovals with optional delicate anime blush hatches."""
    s = clamp(strength, 0.0, 1.0)
    if s <= 0.01:
        return
    r, g, b = color
    center_a = int(175 * s)
    mid_a = int(78 * s)
    hatch_a = int(142 * s)

    painter.save()
    for bx, by in (left_pos, right_pos):
        bg = QRadialGradient(QPointF(bx, by), max(rx, ry))
        bg.setColorAt(0.0, QColor(r, g, b, center_a))
        bg.setColorAt(0.62, QColor(r, min(255, g + 16), min(255, b + 14), mid_a))
        bg.setColorAt(1.0, QColor(r, g, b, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg))
        painter.drawEllipse(QPointF(bx, by), rx, ry)

        if hatch and s > 0.25:
            painter.setPen(ink_pen(QColor(r, max(0, g - 24), max(0, b - 18), hatch_a), 1.35))
            for off in (-rx * 0.30, 0.0, rx * 0.30):
                painter.drawLine(
                    QPointF(bx + off - 1.6, by + ry * 0.30),
                    QPointF(bx + off + 1.6, by - ry * 0.30),
                )
    painter.restore()


def draw_cute_mouth(
    painter: QPainter,
    cx: float,
    cy: float,
    mode: str,
    mouth_y: float,
    t: float,
    ink_color: QColor | str,
    *,
    kind: str = "cat_w",
    tongue_color: str = "#F88BA0",
    mouth_scale: float = 1.0,
) -> None:
    """Render expressive chibi mouth for all 11 FaceModes in 260x264 space."""
    ink = _to_qcolor(ink_color)
    sc = max(0.5, mouth_scale)
    my_s = clamp(mouth_y, 0.35, 1.45)
    w_pen = clamp(2.1 * sc, 1.5, 2.8)

    eff_mode = mode if mode in {
        "happy",
        "open",
        "calm_closed",
        "bliss",
        "effort",
        "flustered",
        "shocked",
        "dizzy",
        "yawn",
        "cry",
        "sleepy",
    } else "happy"

    painter.save()
    painter.translate(cx, cy)

    if eff_mode in ("happy", "open"):
        if my_s > 1.06 or kind == "d_smile":
            # Joyful open D-mouth with soft pink tongue
            mw = 6.2 * sc
            mh = 5.4 * sc * clamp(my_s, 0.78, 1.32)
            p = QPainterPath()
            p.moveTo(-mw, -mh * 0.25)
            p.quadTo(0.0, -mh * 0.05, mw, -mh * 0.25)
            p.cubicTo(mw * 0.92, mh * 1.10, -mw * 0.92, mh * 1.10, -mw, -mh * 0.25)
            p.closeSubpath()
            painter.setPen(ink_pen(ink, w_pen * 0.92))
            painter.setBrush(QBrush(QColor("#C85A53")))
            painter.drawPath(p)

            painter.save()
            painter.setClipPath(p)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(tongue_color)))
            painter.drawEllipse(QPointF(0.0, mh * 0.62), mw * 0.66, mh * 0.48)
            painter.restore()
            painter.setPen(ink_pen(ink, w_pen * 0.92))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(p)
        elif kind in ("flat_zen", "capy"):
            p = QPainterPath()
            p.moveTo(-5.8 * sc, 0.0)
            p.cubicTo(-2.2 * sc, 1.8 * sc, 2.2 * sc, 1.8 * sc, 5.8 * sc, 0.0)
            painter.setPen(ink_pen(ink, w_pen))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(p)
        elif kind == "bunny_y":
            p = QPainterPath()
            p.moveTo(0.0, -3.0 * sc)
            p.lineTo(0.0, 0.4 * sc)
            p.cubicTo(-1.2 * sc, 3.6 * sc, -4.6 * sc, 3.8 * sc, -6.2 * sc, 1.2 * sc)
            p.moveTo(0.0, 0.4 * sc)
            p.cubicTo(1.2 * sc, 3.6 * sc, 4.6 * sc, 3.8 * sc, 6.2 * sc, 1.2 * sc)
            painter.setPen(ink_pen(ink, w_pen))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(p)
        else:
            # Classic cute cat ω smile
            p = QPainterPath()
            p.moveTo(-7.0 * sc, -0.4 * sc)
            p.cubicTo(-4.6 * sc, 4.2 * sc, -1.6 * sc, 3.2 * sc, 0.0, 0.2 * sc)
            p.cubicTo(1.6 * sc, 3.2 * sc, 4.6 * sc, 4.2 * sc, 7.0 * sc, -0.4 * sc)
            painter.setPen(ink_pen(ink, w_pen))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(p)

    elif eff_mode == "calm_closed":
        p = QPainterPath()
        p.moveTo(-5.0 * sc, -0.3 * sc)
        p.cubicTo(-2.4 * sc, 2.8 * sc, 2.4 * sc, 2.8 * sc, 5.0 * sc, -0.3 * sc)
        painter.setPen(ink_pen(ink, w_pen * 0.95))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(p)

    elif eff_mode == "bliss":
        if my_s > 1.05:
            mw = 6.0 * sc
            mh = 5.0 * sc * clamp(my_s, 0.85, 1.25)
            p = QPainterPath()
            p.moveTo(-mw, -mh * 0.2)
            p.quadTo(0.0, 0.0, mw, -mh * 0.2)
            p.cubicTo(mw * 0.85, mh * 1.08, -mw * 0.85, mh * 1.08, -mw, -mh * 0.2)
            p.closeSubpath()
            painter.setPen(ink_pen(ink, w_pen * 0.92))
            painter.setBrush(QBrush(QColor(tongue_color)))
            painter.drawPath(p)
        else:
            p = QPainterPath()
            p.moveTo(-7.2 * sc, -0.5 * sc)
            p.cubicTo(-4.8 * sc, 4.4 * sc, -1.6 * sc, 3.3 * sc, 0.0, 0.2 * sc)
            p.cubicTo(1.6 * sc, 3.3 * sc, 4.8 * sc, 4.4 * sc, 7.2 * sc, -0.5 * sc)
            painter.setPen(ink_pen(ink, w_pen))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(p)

    elif eff_mode == "effort":
        p = QPainterPath()
        p.moveTo(-6.2 * sc, 0.2 * sc)
        p.cubicTo(-3.8 * sc, 3.4 * sc, -1.4 * sc, 2.6 * sc, 0.0, 0.4 * sc)
        p.cubicTo(1.4 * sc, 2.6 * sc, 3.8 * sc, 3.4 * sc, 6.2 * sc, 0.2 * sc)
        painter.setPen(ink_pen(ink, w_pen))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(p)

    elif eff_mode == "flustered":
        wavy = QPainterPath()
        wavy.moveTo(-7.2 * sc, 1.4 * sc)
        wavy.cubicTo(-4.2 * sc, -2.4 * sc, -1.6 * sc, -2.0 * sc, 0.0, 1.0 * sc)
        wavy.cubicTo(1.8 * sc, -2.0 * sc, 4.4 * sc, -2.2 * sc, 7.2 * sc, 1.6 * sc)
        painter.setPen(ink_pen(ink, w_pen))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(wavy)

    elif eff_mode == "shocked":
        painter.setPen(ink_pen(ink, w_pen * 0.92))
        painter.setBrush(QBrush(QColor("#F39D65")))
        painter.drawEllipse(QPointF(0.0, 1.4 * sc), 4.6 * sc, 5.4 * sc)

    elif eff_mode == "dizzy":
        wavy = QPainterPath()
        wavy.moveTo(-6.8 * sc, 1.2 * sc)
        wavy.cubicTo(-3.0 * sc, -2.2 * sc, 3.0 * sc, 4.2 * sc, 6.8 * sc, 0.8 * sc)
        painter.setPen(ink_pen(ink, w_pen))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(wavy)

    elif eff_mode == "yawn":
        ry = 6.8 * sc * clamp(my_s, 0.78, 1.22)
        rx = 5.6 * sc
        painter.setPen(ink_pen(ink, w_pen * 0.95))
        painter.setBrush(QBrush(QColor("#D96B52")))
        painter.drawEllipse(QPointF(0.0, 1.8 * sc), rx, ry)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(tongue_color)))
        painter.drawEllipse(QPointF(0.0, 1.8 * sc + ry * 0.42), rx * 0.66, ry * 0.44)

    elif eff_mode == "cry":
        vib = math.sin(t * 24.0) * 0.75 * sc
        wavy = QPainterPath()
        wavy.moveTo(-7.6 * sc, 1.4 * sc + vib)
        wavy.cubicTo(-4.4 * sc, -2.2 * sc, -1.8 * sc, -2.0 * sc, 0.0, 1.0 * sc - vib)
        wavy.cubicTo(1.8 * sc, -2.0 * sc, 4.6 * sc, -1.8 * sc, 7.6 * sc, 1.8 * sc + vib)
        painter.setPen(ink_pen(ink, w_pen))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(wavy)

    elif eff_mode == "sleepy":
        breath = math.sin(t * 1.15)
        r_m = (2.3 + breath * 0.55) * sc
        painter.setPen(ink_pen(ink, w_pen * 0.82))
        painter.setBrush(QBrush(QColor("#F2A072")))
        painter.drawEllipse(QPointF(0.0, 1.0 * sc), r_m, r_m * 1.1)

        # Translucent breathing sleep bubble near right mouth corner
        bub_r = (3.4 + 2.1 * (0.5 + 0.5 * breath)) * sc
        bx_c = 5.2 * sc + bub_r * 0.48
        by_c = -0.5 * sc - bub_r * 0.22
        bub_g = QRadialGradient(
            bx_c - bub_r * 0.25, by_c - bub_r * 0.25, bub_r * 1.15
        )
        bub_g.setColorAt(0.0, QColor(255, 255, 255, 215))
        bub_g.setColorAt(0.55, QColor(186, 238, 255, 130))
        bub_g.setColorAt(1.0, QColor(125, 211, 252, 170))
        painter.setPen(ink_pen(QColor(125, 211, 252, 200), max(1.0, 1.15 * sc)))
        painter.setBrush(QBrush(bub_g))
        painter.drawEllipse(QPointF(bx_c, by_c), bub_r, bub_r * 0.94)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 230)))
        painter.drawEllipse(
            QPointF(bx_c - bub_r * 0.30, by_c - bub_r * 0.30),
            bub_r * 0.24,
            bub_r * 0.18,
        )

    painter.restore()


def draw_exhale_mist(
    painter: QPainter,
    mx: float,
    my: float,
    strength: float,
    puff_phase: float,
    t: float,
    mist_rgb: tuple[int, int, int],
    curl_rgb: tuple[int, int, int],
) -> None:
    """Draw soft billowing exhale breath wisps drifting forward from `(mx, my)`."""
    s = clamp(strength, 0.0, 1.0)
    if s <= 0.02:
        return

    painter.save()
    for idx in range(3):
        q = clamp(puff_phase * 1.32 - idx * 0.14, 0.0, 1.0)
        if q <= 0.02 or q >= 0.99:
            continue
        al = math.sin(q * math.pi) * s
        px = mx - 10.0 - q * (34.0 + idx * 7.5)
        py = my + 2.6 + q * 4.0 - math.sin(q * math.pi * 1.25 + idx) * 4.4
        rx = (6.2 + q * 10.2) * (1.0 - idx * 0.08)
        ry = rx * 0.72
        g = QRadialGradient(QPointF(px, py), rx)
        g.setColorAt(0.0, QColor(255, 255, 255, int(212 * al)))
        g.setColorAt(0.48, QColor(mist_rgb[0], mist_rgb[1], mist_rgb[2], int(168 * al)))
        g.setColorAt(1.0, QColor(mist_rgb[0], mist_rgb[1], mist_rgb[2], 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(g))
        painter.drawEllipse(QPointF(px, py), rx, ry)

    wq = clamp(puff_phase, 0.0, 1.0)
    wa = math.sin(wq * math.pi) * s
    if wa > 0.05:
        reach = 15.0 + wq * 32.0
        wob = math.sin(t * 4.5) * 2.1
        curl = QPainterPath()
        curl.moveTo(mx - 5.2, my + 1.8)
        curl.cubicTo(
            mx - reach * 0.45,
            my + 5.8 + wob,
            mx - reach * 0.78,
            my - 3.2 - wob * 0.6,
            mx - reach,
            my + 1.4,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(ink_pen(QColor(255, 255, 255, int(192 * wa)), 3.0))
        painter.drawPath(curl)
        painter.setPen(
            ink_pen(QColor(curl_rgb[0], curl_rgb[1], curl_rgb[2], int(178 * wa)), 1.5)
        )
        painter.drawPath(curl)
    painter.restore()


def draw_sparkle_star(
    painter: QPainter,
    x: float,
    y: float,
    r: float,
    color: QColor | str,
) -> None:
    """Draw a luminous 4-point chibi sparkle star with soft radial glow."""
    if r <= 0.2:
        return
    col = _to_qcolor(color)
    al = col.alpha()
    painter.save()
    painter.translate(x, y)

    sg = QRadialGradient(QPointF(0.0, 0.0), r * 1.55)
    sg.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), int(al * 0.48)))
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

    painter.setBrush(QBrush(QColor(255, 255, 255, int(al * 0.88))))
    painter.drawEllipse(QPointF(0.0, 0.0), r * 0.24, r * 0.24)
    painter.restore()


def draw_action_lines(
    painter: QPainter,
    cx: float,
    cy: float,
    radius_in: float,
    radius_out: float,
    count: int,
    color: QColor | str,
    t: float,
) -> None:
    """Draw animated radial manga emphasis lines around `(cx, cy)`."""
    if count <= 0 or radius_out <= radius_in:
        return
    base = _to_qcolor(color)
    painter.save()
    painter.translate(cx, cy)
    for i in range(count):
        ang = (2.0 * math.pi * i) / count + math.sin(t * 2.4 + i) * 0.03
        pulse = 0.72 + 0.28 * math.sin(t * 14.0 + i * 1.7)
        r0 = radius_in + (1.0 - pulse) * (radius_out - radius_in) * 0.22
        r1 = radius_in + (radius_out - radius_in) * (0.76 + 0.24 * pulse)
        c = QColor(base.red(), base.green(), base.blue(), int(base.alpha() * pulse))
        painter.setPen(ink_pen(c, 1.5 + 0.9 * pulse))
        painter.drawLine(
            QPointF(math.cos(ang) * r0, math.sin(ang) * r0),
            QPointF(math.cos(ang) * r1, math.sin(ang) * r1),
        )
    painter.restore()


# ---------------------------------------------------------------------------
# Vector Animal Rig Base Class
# ---------------------------------------------------------------------------
class BaseAnimalRig:
    """Base contract implemented by each built-in procedural vector animal."""

    style_key: str = ""

    def compute_pose_targets(
        self,
        pose: str,
        p: float,
        t: float,
        dt: float,
        gaze_x: float,
        gaze_y: float,
        snap_immediate: bool,
        emit_fn: Callable[[str, float, float, int], None],
    ) -> AnimalPoseTargets | None:
        """Return custom `AnimalPoseTargets` for species-signature poses, else `None`."""
        return None

    def draw_back_props(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Draw props behind the animal body (e.g. onsen tub back rim, scarf back)."""

    def draw_character(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Draw the articulated vector animal in 260x264 logical pixel space."""
        raise NotImplementedError

    def draw_front_props(self, painter: QPainter, st: AnimalRenderState) -> None:
        """Draw foreground props (e.g. resting blanket, bone, oranges, falling maple leaves)."""

    def custom_handles_rest_nest(self) -> bool:
        """Whether this rig draws its own species-themed `break_relax` nest/blanket."""
        return True
