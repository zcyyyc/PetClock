"""Offscreen 4x MSAA ModernGL 2.5D Soft-Body & Articulated Bone Mesh Engine.

Transforms any single PNG / GIF / WebP avatar or plush pet sprite into a tactile,
breathing 60 FPS living character via a 36x36 subdivided mesh shader:
- Localized anatomical bone deformation channels (rigid foot/prop lock masks,
  head/neck pivot with 2.5D yaw/pitch, independent left/right ears, tail,
  independent left/right paws, muzzle chew/squish/sniff, eye blink/squint pinch,
  spine traveling wave & chest pant)
- Grounded organic breathing (bottom anchored, chest/upper body gently expands)
- Secondary top follow-through bend (smooth vinyl/plush lag on movement & hops)
- Localized radial jelly ripple at exact poke/pet UV coordinates
- Full spring body kinematics (squash/stretch, shear, tilt, 360° cartwheel roll, hop offset)
- 2.5D perspective parallax tilt driven by mouse gaze + dynamic specular gloss sweep
- Emotional mood lighting (petting rosy glow, sleepy twilight dim, alert rim light)
- Dual-texture crossfade on shared deformed vertices (zero tearing or holes)
- Premultiplied alpha pipeline (zero dark fringe halos!) with graceful CPU fallback

Coordinate & unit convention for all bone channels:
- Shader UV: `u` in [0, 1] left->right, `v` in [0, 1] bottom->top.
- All bone rotations (`*_rot_deg`): counter-clockwise-positive (CCW) in degrees
  around the viewer-facing +Z axis (matches standard GLSL/math and RigAnatomy
  `BonePose`; positive rotates top edge toward -X/left). Existing global
  `tilt_deg` and `roll_deg` remain CW-positive for 100% backwards compatibility.
- All bone translations (`*_dx`, `*_dy`, `tail_sway_x/y`, `muzzle_sniff_y`,
  `spine_wave_amp`): normalized sprite UV fractions (`+dx` right, `+dy` up).
- Bone transforms run in canonical unflipped facing space BEFORE `flip_x`, squash,
  tilt, roll, and global perspective parallax, so mirroring automatically mirrors
  every articulated motion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import moderngl
import numpy as np
from PyQt6.QtGui import QImage, QPixmap

_LIVE25D_VS = """
#version 330 core
layout(location = 0) in vec2 in_uv;   // u: 0..1 (left->right), v: 0..1 (bottom->top)

uniform vec2 u_quad_half;      // half-width, half-height of sprite in viewport-aspect space
uniform float u_base_y;        // bottom anchor Y in NDC (-0.82)
uniform float u_view_aspect;   // out_w / out_h

// Rigid lock masks (prevent props/feet from warping during local bone/soft-body motion)
uniform float u_foot_lock_v;        // 0.0 disabled; locks v <= foot_lock_v
uniform vec4 u_prop_lock_rect;      // (u0, v0, u1, v1) in UV (v=0 bottom); empty = disabled
uniform float u_prop_lock_strength; // 0..1 lock strength inside rect
uniform float u_prop_lock_feather;  // UV feather border width

// Articulated anatomical bone channels (canonical unflipped space)
// Head / neck pivot
uniform vec2 u_head_pivot_uv;
uniform vec2 u_head_radius_uv;
uniform float u_head_rot_rad;   // CCW radians
uniform vec2 u_head_d;          // (dx, dy) in UV fractions
uniform float u_head_yaw_rad;   // Y-axis turn
uniform float u_head_pitch_rad; // X-axis nod
uniform float u_head_strength;

// Left & right ears
uniform vec2 u_ear_l_uv;
uniform vec2 u_ear_r_uv;
uniform vec2 u_ear_l_pivot_uv;
uniform vec2 u_ear_r_pivot_uv;
uniform vec2 u_ear_radius_uv;
uniform float u_ear_l_rot_rad;  // CCW radians
uniform float u_ear_r_rot_rad;  // CCW radians
uniform float u_ear_l_dy;       // UV height fraction
uniform float u_ear_r_dy;       // UV height fraction
uniform float u_ear_strength;

// Tail
uniform vec2 u_tail_uv;
uniform vec2 u_tail_pivot_uv;
uniform vec2 u_tail_radius_uv;
uniform float u_tail_rot_rad;   // CCW radians
uniform vec2 u_tail_sway;       // (sway_x, sway_y) UV fractions
uniform float u_tail_strength;

// Left & right paws / arms
uniform vec2 u_paw_l_uv;
uniform vec2 u_paw_r_uv;
uniform vec2 u_paw_l_pivot_uv;
uniform vec2 u_paw_r_pivot_uv;
uniform vec2 u_paw_radius_uv;
uniform float u_paw_l_rot_rad;  // CCW radians
uniform float u_paw_r_rot_rad;  // CCW radians
uniform vec2 u_paw_l_d;         // (dx, dy) UV fractions
uniform vec2 u_paw_r_d;         // (dx, dy) UV fractions
uniform float u_paw_strength;

// Muzzle / jaw / cheeks
uniform vec2 u_muzzle_uv;
uniform vec2 u_muzzle_radius_uv;
uniform float u_muzzle_chew;     // -1..1 jaw open/close & cheek pulse
uniform vec2 u_muzzle_squish;    // (squish_x, squish_y) local scale deltas
uniform float u_muzzle_sniff_y;  // UV height fraction

// Eye blink / happy squint pinch
uniform vec2 u_eye_l_uv;
uniform vec2 u_eye_r_uv;
uniform vec2 u_eye_radius_uv;
uniform float u_eye_blink;       // 0..1 vertical eyelid pinch
uniform float u_eye_squint;      // 0..1 happy upward crescent pinch

// Spine / torso traveling wave & chest pant
uniform float u_spine_wave_amp;   // UV width fraction
uniform float u_spine_wave_freq;  // cycles along v in [0, 1]
uniform float u_spine_wave_phase; // radians
uniform float u_chest_pant;       // -1..1 quick chest lift/expand

// Organic 2.5D soft-body deformation
uniform float u_breath;        // -1..1 smooth breathing cycle
uniform float u_top_sway;      // horizontal follow-through bend at top
uniform float u_top_nod;       // vertical follow-through compression/lift at top
uniform vec2 u_poke_uv;        // localized poke/pet UV (u: 0..1, v: 0..1 bottom->top)
uniform float u_poke_amp;      // decaying ripple amplitude
uniform float u_poke_phase;    // oscillation phase (radians)

// Global spring kinematics
uniform vec2 u_scale_xy;       // squash & stretch
uniform float u_shear_x;       // horizontal shear
uniform float u_tilt_rad;      // rotation around bottom pivot (radians)
uniform float u_roll_rad;      // 360-degree cartwheel roll around center (radians)
uniform vec2 u_offset_ndc;     // (dx, dy) in NDC space
uniform float u_flip_x;        // +1.0 normal, -1.0 horizontally mirrored

// 2.5D perspective parallax tilt
uniform float u_yaw_rad;       // Y-axis rotation (mouse gaze horizontal)
uniform float u_pitch_rad;     // X-axis rotation (mouse gaze vertical)

out vec2 v_uv;
out vec2 v_tex_uv;
out float v_tilt_light;

vec2 uv_to_local(vec2 uv, vec2 size_full) {
    return vec2((uv.x - 0.5) * size_full.x, uv.y * size_full.y);
}

vec2 rot2d(vec2 d, float ang) {
    float c = cos(ang);
    float s = sin(ang);
    return vec2(d.x * c - d.y * s, d.x * s + d.y * c);
}

// Smooth compact elliptical weight: 1.0 at center, cleanly hits 0.0 around ~2.0*radius
float bone_gauss(vec2 uv, vec2 center, vec2 radius) {
    vec2 r = max(radius, vec2(0.025));
    vec2 q = (uv - center) / r;
    float d2 = dot(q, q);
    if (d2 >= 4.0) {
        return 0.0;
    }
    float g = exp(-d2 * 1.15);
    float taper = 1.0 - smoothstep(1.35, 2.0, sqrt(d2));
    return g * taper;
}

float soft_rect_mask(vec2 uv, vec4 rect, float feather) {
    if (rect.z <= rect.x + 1e-4 || rect.w <= rect.y + 1e-4) {
        return 0.0;
    }
    float f = max(0.005, feather);
    float wx = smoothstep(rect.x - f, rect.x + f, uv.x)
             * (1.0 - smoothstep(rect.z - f, rect.z + f, uv.x));
    float wy = smoothstep(rect.y - f, rect.y + f, uv.y)
             * (1.0 - smoothstep(rect.w - f, rect.w + f, uv.y));
    return wx * wy;
}

void apply_limb_bone(
    inout vec2 p,
    vec2 rest_uv,
    vec2 center_uv,
    vec2 pivot_uv,
    vec2 radius_uv,
    float rot_rad,
    vec2 delta_uv,
    float strength,
    float w_free,
    vec2 size_full
) {
    if (abs(rot_rad) < 1e-5 && dot(abs(delta_uv), vec2(1.0)) < 1e-5) {
        return;
    }
    float w = bone_gauss(rest_uv, center_uv, radius_uv) * clamp(strength, 0.0, 1.0) * w_free;
    if (w <= 1e-4) {
        return;
    }
    if (abs(rot_rad) >= 1e-5) {
        vec2 piv = uv_to_local(pivot_uv, size_full);
        p = piv + rot2d(p - piv, rot_rad * w);
    }
    p += delta_uv * size_full * w;
}

void apply_eye_pinch(
    inout vec2 p,
    vec2 rest_uv,
    vec2 eye_uv,
    vec2 radius_uv,
    float blink,
    float squint,
    float w_free,
    vec2 size_full
) {
    vec2 r = max(radius_uv, vec2(0.02));
    vec2 q = (rest_uv - eye_uv) / r;
    float d2 = dot(q, q);
    if (d2 >= 4.0) {
        return;
    }
    float g = exp(-d2 * 1.15) * (1.0 - smoothstep(1.35, 2.0, sqrt(d2))) * w_free;
    if (g <= 1e-4) {
        return;
    }
    vec2 eye_l = uv_to_local(eye_uv, size_full);
    float ry_l = r.y * size_full.y;

    // Monotonic non-inverting pinch toward eyelid line (max ~0.85 prevents triangle fold)
    float b = clamp(blink, 0.0, 1.0);
    float s = clamp(squint, 0.0, 1.0);
    float pinch = clamp(max(b * 0.85, s * 0.72), 0.0, 0.85);

    // Happy squint curves target line slightly upward into a cute ^ crescent
    float arch = clamp(1.0 - q.x * q.x * 0.65, -0.35, 1.0);
    float target_y = eye_l.y + s * (1.0 - b * 0.65) * ry_l * 0.24 * arch;
    p.y += (target_y - p.y) * (pinch * g);

    // Very subtle horizontal widen on happy squint for plush smile feel
    if (s > 1e-4) {
        p.x += (p.x - eye_l.x) * (0.09 * s * g);
    }
}

void main() {
    float u = in_uv.x;
    float v = in_uv.y;
    v_uv = in_uv;
    // QImage row 0 is top -> ModernGL tex v=0 is top, so flip v for sampling
    v_tex_uv = vec2(u, 1.0 - v);

    vec2 size_full = u_quad_half * 2.0;
    // Local coordinates relative to bottom-center anchor (0, 0)
    float lx = (u - 0.5) * size_full.x;
    float ly = v * size_full.y;
    float lz = 0.0;

    // 0. Rigid lock masks (bottom feet lock + prop rectangle lock e.g. wooden onsen tub / dirt mound)
    float w_foot = (u_foot_lock_v <= 0.001)
        ? 1.0
        : smoothstep(u_foot_lock_v - 0.015, u_foot_lock_v + 0.075, v);
    float prop_m = soft_rect_mask(in_uv, u_prop_lock_rect, u_prop_lock_feather)
                 * clamp(u_prop_lock_strength, 0.0, 1.0);
    float w_free = w_foot * (1.0 - prop_m);

    // === HIERARCHICAL ARTICULATED PART BONES (child features first, then head parent!) ===
    vec2 bp = vec2(lx, ly);

    // A. Eye blink & happy squint pinch (localized vertical vertex pinch)
    if (u_eye_blink > 1e-4 || u_eye_squint > 1e-4) {
        apply_eye_pinch(bp, in_uv, u_eye_l_uv, u_eye_radius_uv, u_eye_blink, u_eye_squint, w_free, size_full);
        apply_eye_pinch(bp, in_uv, u_eye_r_uv, u_eye_radius_uv, u_eye_blink, u_eye_squint, w_free, size_full);
    }

    // B. Muzzle / jaw / cheeks (chewing, sniffing, yawning vertical stretch, cheek puff/squish)
    if (
        abs(u_muzzle_chew) > 1e-4 ||
        abs(u_muzzle_squish.x) > 1e-4 ||
        abs(u_muzzle_squish.y) > 1e-4 ||
        abs(u_muzzle_sniff_y) > 1e-4
    ) {
        float w_m = bone_gauss(in_uv, u_muzzle_uv, u_muzzle_radius_uv) * w_free;
        if (w_m > 1e-4) {
            vec2 mz_l = uv_to_local(u_muzzle_uv, size_full);
            float dy_norm = (in_uv.y - u_muzzle_uv.y) / max(0.025, u_muzzle_radius_uv.y);
            // Sniff twitch lifts snout cleanly
            bp.y += u_muzzle_sniff_y * size_full.y * w_m;
            // Chew opens lower jaw & gently puffs cheeks; negative purses/squishes
            float jaw_w = smoothstep(0.18, -0.45, dy_norm);
            bp.y -= u_muzzle_chew * 0.28 * u_muzzle_radius_uv.y * size_full.y * jaw_w * w_m;
            bp.x += (bp.x - mz_l.x) * (u_muzzle_chew * 0.14 * w_m);
            // Direct squish / yawn stretch around muzzle center (clamped to prevent inversion)
            float sx = clamp(u_muzzle_squish.x, -0.50, 0.55);
            float sy = clamp(u_muzzle_squish.y, -0.50, 0.60);
            bp.x += (bp.x - mz_l.x) * sx * w_m;
            bp.y += (bp.y - mz_l.y) * sy * w_m;
        }
    }

    // C. Left & right ears (independent droop, perk, airplane flap, flutter, wiggle)
    apply_limb_bone(
        bp, in_uv, u_ear_l_uv, u_ear_l_pivot_uv, u_ear_radius_uv,
        u_ear_l_rot_rad, vec2(0.0, u_ear_l_dy), u_ear_strength, w_free, size_full
    );
    apply_limb_bone(
        bp, in_uv, u_ear_r_uv, u_ear_r_pivot_uv, u_ear_radius_uv,
        u_ear_r_rot_rad, vec2(0.0, u_ear_r_dy), u_ear_strength, w_free, size_full
    );

    lx = bp.x;
    ly = bp.y;

    // D. Head / neck articulated pivot (carries blinked eyes, chewing muzzle, flapping ears!)
    if (
        abs(u_head_rot_rad) > 1e-5 ||
        abs(u_head_yaw_rad) > 1e-5 ||
        abs(u_head_pitch_rad) > 1e-5 ||
        dot(abs(u_head_d), vec2(1.0)) > 1e-5
    ) {
        float neck_lo = u_head_pivot_uv.y - u_head_radius_uv.y * 0.32;
        float neck_hi = u_head_pivot_uv.y + u_head_radius_uv.y * 0.28;
        float w_vert = smoothstep(neck_lo, neck_hi, in_uv.y);
        float hx = abs(in_uv.x - u_head_pivot_uv.x) / max(0.05, u_head_radius_uv.x);
        float w_horiz = 1.0 - smoothstep(0.90, 1.65, hx);
        float w_head = w_vert * w_horiz * clamp(u_head_strength, 0.0, 1.0) * w_free;

        if (w_head > 1e-4) {
            vec2 hp = uv_to_local(u_head_pivot_uv, size_full);
            vec3 rel = vec3(lx - hp.x, ly - hp.y, lz);

            if (abs(u_head_rot_rad) > 1e-5) {
                vec2 r2 = rot2d(rel.xy, u_head_rot_rad * w_head);
                rel.xy = r2;
            }
            if (abs(u_head_yaw_rad) > 1e-5) {
                float chy = cos(u_head_yaw_rad * w_head);
                float shy = sin(u_head_yaw_rad * w_head);
                rel = vec3(rel.x * chy + rel.z * shy, rel.y, -rel.x * shy + rel.z * chy);
            }
            if (abs(u_head_pitch_rad) > 1e-5) {
                float chp = cos(u_head_pitch_rad * w_head);
                float shp = sin(u_head_pitch_rad * w_head);
                rel = vec3(rel.x, rel.y * chp - rel.z * shp, rel.y * shp + rel.z * chp);
            }

            lx = hp.x + rel.x + u_head_d.x * size_full.x * w_head;
            ly = hp.y + rel.y + u_head_d.y * size_full.y * w_head;
            lz = rel.z;
        }
    }

    bp = vec2(lx, ly);

    // E. Tail (independent propeller wag, happy swish, twitch)
    apply_limb_bone(
        bp, in_uv, u_tail_uv, u_tail_pivot_uv, u_tail_radius_uv,
        u_tail_rot_rad, u_tail_sway, u_tail_strength, w_free, size_full
    );

    // F. Left & right paws / arms (walk stepping, digging, waving, cheering, face-rubbing)
    apply_limb_bone(
        bp, in_uv, u_paw_l_uv, u_paw_l_pivot_uv, u_paw_radius_uv,
        u_paw_l_rot_rad, u_paw_l_d, u_paw_strength, w_free, size_full
    );
    apply_limb_bone(
        bp, in_uv, u_paw_r_uv, u_paw_r_pivot_uv, u_paw_radius_uv,
        u_paw_r_rot_rad, u_paw_r_d, u_paw_strength, w_free, size_full
    );

    lx = bp.x;
    ly = bp.y;

    // G. Spine / torso traveling wave & quick chest pant
    if (abs(u_spine_wave_amp) > 1e-5) {
        float spine_w = smoothstep(0.05, 0.28, v) * w_free;
        float wave = sin(v * u_spine_wave_freq * 6.2831853 - u_spine_wave_phase);
        lx += wave * u_spine_wave_amp * size_full.x * spine_w;
    }
    if (abs(u_chest_pant) > 1e-5) {
        float pant_bell = exp(-pow((v - 0.36) / 0.22, 2.0)) * smoothstep(0.06, 0.24, v) * w_free;
        lx += (u - 0.5) * u_chest_pant * 0.11 * size_full.x * pant_bell;
        ly += u_chest_pant * 0.042 * size_full.y * pant_bell;
        lz += u_chest_pant * 0.030 * pant_bell;
    }

    // 1. Anchored organic breathing (feet/base stay grounded, torso expands softly)
    float pi = 3.14159265;
    float chest_bell = pow(sin(v * pi), 1.18) * smoothstep(0.04, 0.30, v) * w_free;
    lx += (u - 0.5) * u_breath * 0.095 * u_quad_half.x * chest_bell;
    ly += u_breath * 0.036 * u_quad_half.y * pow(v, 0.85) * w_free;
    lz += u_breath * 0.025 * chest_bell;

    // 2. Secondary top follow-through bend (vinyl/plush inertia lag)
    float bend_w = pow(v, 1.72) * w_free;
    lx += u_top_sway * bend_w * u_quad_half.x;
    ly += u_top_nod * bend_w * u_quad_half.y;

    // 3. Localized radial jelly poke ripple around touched (u, v)
    vec2 diff = in_uv - u_poke_uv;
    float d2 = dot(diff, diff);
    float gauss = exp(-d2 * 13.5);
    float wave = gauss * u_poke_amp * cos(u_poke_phase - sqrt(d2) * 10.0) * w_free;
    vec2 dir = (d2 > 1e-5) ? normalize(diff) : vec2(0.0, 1.0);
    // Gentle pinch/bulge radial displacement + subtle Z pop
    lx += dir.x * wave * 0.14 * u_quad_half.x;
    ly += dir.y * wave * 0.14 * u_quad_half.y;
    lz += wave * 0.08;

    // 4. Horizontal flip (preserve facing direction cleanly)
    lx *= u_flip_x;

    // 5. Squash & stretch + horizontal shear around bottom anchor
    lx *= u_scale_xy.x;
    ly *= u_scale_xy.y;
    lx += ly * u_shear_x;

    // 6. Body tilt rotation around bottom anchor (0, 0)
    float ct = cos(u_tilt_rad);
    float st = sin(u_tilt_rad);
    float rx = lx * ct - ly * st;
    float ry = lx * st + ly * ct;
    lx = rx;
    ly = ry;

    // 7. 360-degree cartwheel roll around sprite mid-center
    if (abs(u_roll_rad) > 1e-4) {
        float mid_y = u_quad_half.y;
        float cy_off = ly - mid_y;
        float cr = cos(u_roll_rad);
        float sr = sin(u_roll_rad);
        float rrx = lx * cr - cy_off * sr;
        float rry = lx * sr + cy_off * cr;
        lx = rrx;
        ly = rry + mid_y;
    }

    // 8. 2.5D Perspective parallax tilt (yaw + pitch around sprite center)
    float mid_y = u_quad_half.y;
    vec3 p = vec3(lx, ly - mid_y, lz);

    float cy = cos(u_yaw_rad);
    float sy = sin(u_yaw_rad);
    p = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);

    float cp = cos(u_pitch_rad);
    float sp = sin(u_pitch_rad);
    p = vec3(p.x, p.y * cp - p.z * sp, p.y * sp + p.z * cp);

    // Subtle directional tilt lighting factor for specular sheen modulation
    v_tilt_light = clamp(0.5 + (p.z * 0.45), 0.25, 1.0);

    // Perspective projection calibrated so z=0 preserves exact 1:1 scale
    float z_cam = 3.55;
    float persp = z_cam / max(1.2, z_cam - p.z);
    float ndc_x = (p.x * persp) / max(0.2, u_view_aspect) + u_offset_ndc.x;
    float ndc_y = (p.y * persp) + (u_base_y + mid_y) + u_offset_ndc.y;

    gl_Position = vec4(ndc_x, ndc_y, 0.0, 1.0);
}
"""

_LIVE25D_FS = """
#version 330 core
in vec2 v_uv;
in vec2 v_tex_uv;
in float v_tilt_light;

uniform sampler2D u_tex;       // Premultiplied RGBA texture
uniform sampler2D u_tex_prev;  // Optional previous premultiplied RGBA texture
uniform sampler2D u_tex_flow;  // Optional RGBA32F (flow_ab_u, flow_ab_v, flow_ba_u, flow_ba_v)
uniform float u_use_blend;     // 0.0 single-texture, 1.0 dual-texture crossfade
uniform float u_use_flow;      // 1.0 enables midpoint-refined bidirectional flow warp
uniform float u_blend;         // 0..1 weight of current u_tex
uniform float u_prev_flip_match; // +1.0 when prev_flip_x == flip_x, -1.0 when mirrored
uniform vec2 u_prev_uv_shift;
uniform vec2 u_curr_uv_shift;
uniform float u_sheen_strength;
uniform float u_yaw_rad;
uniform float u_pitch_rad;
uniform float u_time;
uniform float u_blush;         // 0..1 warm rosy glow (petting/happy/exercise)
uniform float u_dim;           // 0..1 calm twilight tint (sleepy/rest)
uniform vec3 u_rim_rgb;        // mood accent rim color
uniform float u_rim_glow;      // 0..1 subtle ambient rim glow

out vec4 frag_color;

vec4 sample_clamped(sampler2D s, vec2 uv) {
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        return vec4(0.0);
    }
    return texture(s, uv);
}

void main() {
    vec4 tex;
    if (u_use_blend > 0.5) {
        float w = clamp(u_blend, 0.0, 1.0);
        if (u_use_flow > 0.5) {
            vec4 f0 = texture(u_tex_flow, v_tex_uv);
            vec2 f_ba = texture(u_tex_flow, clamp(v_tex_uv + (1.0 - w) * f0.xy, 0.0, 1.0)).zw;
            vec2 f_ab = texture(u_tex_flow, clamp(v_tex_uv + w * f0.zw, 0.0, 1.0)).xy;
            vec2 uv_p_aligned = v_tex_uv + w * f_ba;
            vec2 uv_prev = (u_prev_flip_match >= 0.0)
                ? uv_p_aligned
                : vec2(1.0 - uv_p_aligned.x, uv_p_aligned.y);
            vec2 uv_curr = v_tex_uv + (1.0 - w) * f_ab;
            vec4 tex_prev = sample_clamped(u_tex_prev, uv_prev);
            vec4 tex_curr = sample_clamped(u_tex, uv_curr);
            tex = mix(tex_prev, tex_curr, w);
        } else {
            vec2 curr_uv = v_tex_uv + u_curr_uv_shift;
            vec2 base_prev_uv = (u_prev_flip_match >= 0.0) ? v_tex_uv : vec2(1.0 - v_tex_uv.x, v_tex_uv.y);
            vec2 prev_uv = base_prev_uv + u_prev_uv_shift;
            vec4 tex_prev = sample_clamped(u_tex_prev, prev_uv);
            vec4 tex_curr = sample_clamped(u_tex, curr_uv);
            tex = mix(tex_prev, tex_curr, w);
        }
    } else {
        tex = texture(u_tex, v_tex_uv);
    }
    if (tex.a <= 0.002) {
        discard;
    }

    // Un-premultiply safely for clean lighting & sheen math, then re-premultiply at output
    vec3 rgb = tex.rgb / max(0.002, tex.a);

    // Subtle 2.5D tilt shading (very gentle so original photo colors stay true!)
    float tilt_shade = mix(0.95, 1.04, v_tilt_light);
    rgb *= tilt_shade;

    // Dynamic diagonal specular gloss sweep reacting live to 3D mouse tilt!
    if (u_sheen_strength > 0.005) {
        float diag = v_uv.x * 0.72 + v_uv.y * 0.56;
        float sweep_center = 0.62 - u_yaw_rad * 1.45 + u_pitch_rad * 0.95 + sin(u_time * 0.9) * 0.05;
        float band1 = exp(-pow((diag - sweep_center) / 0.13, 2.0));
        float band2 = exp(-pow((diag - (sweep_center - 0.24)) / 0.055, 2.0)) * 0.42;
        float sheen = (band1 + band2) * u_sheen_strength;
        rgb += vec3(1.0, 0.995, 0.985) * sheen * 0.46;
    }

    // Warm rosy bliss tint during petting / happy moments
    if (u_blush > 0.01) {
        float cdist = length((v_uv - vec2(0.5, 0.58)) * vec2(1.1, 1.35));
        float blush_w = exp(-cdist * cdist * 2.8) * u_blush;
        rgb = mix(rgb, rgb * vec3(1.06, 0.96, 0.99) + vec3(0.11, 0.02, 0.05), blush_w * 0.55);
    }

    // Gentle twilight dim during sleep / rest nap
    if (u_dim > 0.01) {
        vec3 twilight = vec3(0.76, 0.84, 0.98);
        rgb = mix(rgb, rgb * twilight, u_dim * 0.45);
    }

    // Soft mood rim accent during alerts / exercises
    if (u_rim_glow > 0.01) {
        float edge_f = smoothstep(0.18, 0.68, length(v_uv - vec2(0.5, 0.5)));
        rgb += u_rim_rgb * (edge_f * u_rim_glow * 0.16);
    }

    rgb = clamp(rgb, 0.0, 1.0);
    // Output premultiplied RGBA -> QImage.Format_RGBA8888_Premultiplied (zero dark halos!)
    frag_color = vec4(rgb * tex.a, tex.a);
}
"""


def _radius_vec2(val: float | tuple[float, float]) -> tuple[float, float]:
    """Normalize a scalar UV radius or (rx, ry) tuple into a positive 2-float tuple."""
    if isinstance(val, (int, float)):
        r = max(0.02, float(val))
        return (r, r)
    return (max(0.02, float(val[0])), max(0.02, float(val[1])))


@dataclass
class Live25DParams:
    """Parameters for the 36x36 ModernGL 2.5D soft-body & articulated bone shader.

    All bone fields default to neutral no-op values so existing callers and custom
    avatars behave identically without modification.
    UV convention: `u` in [0, 1] left->right, `v` in [0, 1] bottom->top.
    Bone rotation convention: `*_rot_deg` is counter-clockwise (CCW) positive in
    degrees (+Z viewer axis). Global `tilt_deg` / `roll_deg` remain CW positive.
    Bone translation convention: normalized sprite UV fractions (+dx right, +dy up).
    """

    # Existing soft-body & global spring kinematics
    breath: float = 0.0
    top_sway: float = 0.0
    top_nod: float = 0.0
    scale_x: float = 1.0
    scale_y: float = 1.0
    shear_x: float = 0.0
    tilt_deg: float = 0.0
    roll_deg: float = 0.0
    offset_x: float = 0.0  # NDC delta X
    offset_y: float = 0.0  # NDC delta Y
    flip_x: bool = False
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0
    poke_u: float = 0.5
    poke_v: float = 0.5
    poke_amp: float = 0.0
    poke_phase: float = 0.0
    sheen_strength: float = 0.22
    blush: float = 0.0
    dim: float = 0.0
    rim_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)
    rim_glow: float = 0.0
    time_sec: float = 0.0
    box_height_ndc: float = 1.54  # ~203 / 264 * 2 in base coords
    base_y_ndc: float = -0.805

    # Rigid lock masks (bottom feet lock & prop rectangle lock in UV v=0 bottom..1 top)
    foot_lock_v: float = 0.0
    prop_lock_rect: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    prop_lock_strength: float = 1.0
    prop_lock_feather: float = 0.035

    # Head / neck articulated pivot (carries blinked eyes, muzzle, flapping ears)
    head_pivot_uv: tuple[float, float] = (0.50, 0.44)
    head_radius_uv: float | tuple[float, float] = (0.34, 0.30)
    head_rot_deg: float = 0.0
    head_dx: float = 0.0
    head_dy: float = 0.0
    head_yaw_deg: float = 0.0
    head_pitch_deg: float = 0.0
    head_strength: float = 1.0

    # Independent left & right ears
    ear_l_uv: tuple[float, float] = (0.30, 0.80)
    ear_r_uv: tuple[float, float] = (0.70, 0.80)
    ear_l_pivot_uv: tuple[float, float] = (0.35, 0.72)
    ear_r_pivot_uv: tuple[float, float] = (0.65, 0.72)
    ear_radius_uv: float | tuple[float, float] = (0.14, 0.16)
    ear_l_rot_deg: float = 0.0
    ear_r_rot_deg: float = 0.0
    ear_l_dy: float = 0.0
    ear_r_dy: float = 0.0
    ear_strength: float = 1.0

    # Tail
    tail_uv: tuple[float, float] = (0.80, 0.28)
    tail_pivot_uv: tuple[float, float] = (0.68, 0.26)
    tail_radius_uv: float | tuple[float, float] = (0.16, 0.18)
    tail_rot_deg: float = 0.0
    tail_sway_x: float = 0.0
    tail_sway_y: float = 0.0
    tail_strength: float = 1.0

    # Independent left & right paws / arms
    paw_l_uv: tuple[float, float] = (0.38, 0.16)
    paw_r_uv: tuple[float, float] = (0.62, 0.16)
    paw_l_pivot_uv: tuple[float, float] = (0.40, 0.28)
    paw_r_pivot_uv: tuple[float, float] = (0.60, 0.28)
    paw_radius_uv: float | tuple[float, float] = (0.13, 0.14)
    paw_l_rot_deg: float = 0.0
    paw_r_rot_deg: float = 0.0
    paw_l_dx: float = 0.0
    paw_l_dy: float = 0.0
    paw_r_dx: float = 0.0
    paw_r_dy: float = 0.0
    paw_strength: float = 1.0

    # Muzzle / jaw / cheeks
    muzzle_uv: tuple[float, float] = (0.50, 0.54)
    muzzle_radius_uv: float | tuple[float, float] = (0.12, 0.11)
    muzzle_chew: float = 0.0
    muzzle_squish_x: float = 0.0
    muzzle_squish_y: float = 0.0
    muzzle_sniff_y: float = 0.0

    # Eye blink / happy squint pinch
    eye_l_uv: tuple[float, float] = (0.40, 0.61)
    eye_r_uv: tuple[float, float] = (0.60, 0.61)
    eye_radius_uv: float | tuple[float, float] = (0.075, 0.060)
    eye_blink: float = 0.0
    eye_squint: float = 0.0

    # Spine / torso traveling wave & chest pant
    spine_wave_amp: float = 0.0
    spine_wave_freq: float = 1.5
    spine_wave_phase: float = 0.0
    chest_pant: float = 0.0


class _LiveRenderTarget:
    def __init__(self, ctx: moderngl.Context, w: int, h: int, samples: int = 4) -> None:
        self.w = w
        self.h = h
        self.resolve_color = ctx.texture((w, h), 4)
        self.resolve_fbo = ctx.framebuffer(color_attachments=[self.resolve_color])
        self.msaa_color: moderngl.Renderbuffer | None = None
        self.msaa_fbo: moderngl.Framebuffer | None = None
        if samples > 1:
            try:
                self.msaa_color = ctx.renderbuffer((w, h), components=4, samples=samples)
                self.msaa_fbo = ctx.framebuffer(color_attachments=[self.msaa_color])
            except Exception:
                self.msaa_color = None
                self.msaa_fbo = None

    @property
    def draw_fbo(self) -> moderngl.Framebuffer:
        return self.msaa_fbo if self.msaa_fbo is not None else self.resolve_fbo

    def release(self) -> None:
        if self.msaa_fbo is not None:
            self.msaa_fbo.release()
        if self.msaa_color is not None:
            self.msaa_color.release()
        self.resolve_fbo.release()
        self.resolve_color.release()


def _build_grid_mesh(nx: int = 36, ny: int = 36) -> tuple[np.ndarray, np.ndarray]:
    xs = np.linspace(0.0, 1.0, nx + 1, dtype=np.float32)
    ys = np.linspace(0.0, 1.0, ny + 1, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    verts = np.stack([gx.ravel(), gy.ravel()], axis=1).astype(np.float32)

    indices: list[int] = []
    stride = nx + 1
    for j in range(ny):
        for i in range(nx):
            i0 = j * stride + i
            i1 = i0 + 1
            i2 = i0 + stride
            i3 = i2 + 1
            indices.extend([i0, i1, i3, i0, i3, i2])
    return verts, np.array(indices, dtype=np.uint32)


class Live25DMeshEngine:
    """Singleton offscreen ModernGL 2.5D soft-body avatar renderer."""

    _INSTANCE: Live25DMeshEngine | None = None

    def __init__(self) -> None:
        self._ctx: moderngl.Context | None = None
        self._prog: moderngl.Program | None = None
        self._vao: moderngl.VertexArray | None = None
        self._vbo: moderngl.Buffer | None = None
        self._ibo: moderngl.Buffer | None = None
        self._fbo_pool: dict[tuple[int, int], _LiveRenderTarget] = {}
        self._fbo_lru: list[tuple[int, int]] = []
        self._tex_cache: dict[tuple[str, int], tuple[moderngl.Texture, int, int]] = {}
        self._tex_lru: list[tuple[str, int]] = []
        self._flow_tex_cache: dict[str, moderngl.Texture] = {}
        self._flow_tex_lru: list[str] = []
        self._init_attempted = False
        self._available = False

    @classmethod
    def instance(cls) -> Live25DMeshEngine:
        if cls._INSTANCE is None:
            cls._INSTANCE = cls()
        return cls._INSTANCE

    @property
    def available(self) -> bool:
        self._ensure_init()
        return self._available

    def _ensure_init(self) -> None:
        if self._init_attempted:
            return
        self._init_attempted = True
        try:
            ctx = moderngl.create_standalone_context(require=330)
            self._ctx = ctx
            with ctx:
                self._prog = ctx.program(
                    vertex_shader=_LIVE25D_VS,
                    fragment_shader=_LIVE25D_FS,
                )
                verts, inds = _build_grid_mesh(36, 36)
                self._vbo = ctx.buffer(verts.tobytes())
                self._ibo = ctx.buffer(inds.tobytes())
                self._vao = ctx.vertex_array(
                    self._prog,
                    [(self._vbo, "2f", "in_uv")],
                    index_buffer=self._ibo,
                )
            self._available = True
        except Exception:
            self._ctx = None
            self._available = False

    def _get_rt(self, w: int, h: int) -> _LiveRenderTarget:
        assert self._ctx is not None
        key = (w, h)
        rt = self._fbo_pool.get(key)
        if rt is not None:
            if key in self._fbo_lru:
                self._fbo_lru.remove(key)
            self._fbo_lru.append(key)
            return rt
        rt = _LiveRenderTarget(self._ctx, w, h, samples=4)
        self._fbo_pool[key] = rt
        self._fbo_lru.append(key)
        while len(self._fbo_lru) > 4:
            old_key = self._fbo_lru.pop(0)
            old_rt = self._fbo_pool.pop(old_key, None)
            if old_rt is not None:
                old_rt.release()
        return rt

    def _get_or_upload_texture(
        self,
        tex_key: str,
        version: int,
        src_image: QImage | QPixmap,
    ) -> tuple[moderngl.Texture, int, int] | None:
        assert self._ctx is not None
        ck = (tex_key, version)
        cached = self._tex_cache.get(ck)
        if cached is not None:
            if ck in self._tex_lru:
                self._tex_lru.remove(ck)
            self._tex_lru.append(ck)
            return cached

        if isinstance(src_image, QPixmap):
            qimg = src_image.toImage()
        else:
            qimg = src_image
        if qimg.isNull():
            return None

        # Convert to premultiplied RGBA8888 so GPU bilinear/mipmap filtering has ZERO dark fringe!
        qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
        tw, th = qimg.width(), qimg.height()
        if tw <= 0 or th <= 0:
            return None

        # Copy row-tight bytes safely (handles padded Qt scanlines)
        ptr = qimg.bits()
        ptr.setsize(qimg.sizeInBytes())
        bpl = qimg.bytesPerLine()
        raw = np.frombuffer(ptr, dtype=np.uint8).reshape(th, bpl)[:, : tw * 4]
        tight = np.ascontiguousarray(raw).tobytes()

        tex = self._ctx.texture((tw, th), 4, tight)
        tex.repeat_x = False
        tex.repeat_y = False
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        try:
            tex.anisotropy = 4.0
        except Exception:
            pass

        # Evict older versions of the same tex_key so animated GIF/WebP never leaks VRAM
        stale_keys = [k for k in self._tex_lru if k[0] == tex_key and k[1] != version]
        for sk in stale_keys:
            self._tex_lru.remove(sk)
            old = self._tex_cache.pop(sk, None)
            if old is not None:
                old[0].release()

        self._tex_cache[ck] = (tex, tw, th)
        self._tex_lru.append(ck)
        while len(self._tex_lru) > 40:
            old_k = self._tex_lru.pop(0)
            old = self._tex_cache.pop(old_k, None)
            if old is not None:
                old[0].release()
        return (tex, tw, th)

    def _get_or_upload_flow_texture(
        self,
        flow_key: str,
        flow_map: np.ndarray,
    ) -> moderngl.Texture | None:
        assert self._ctx is not None
        cached = self._flow_tex_cache.get(flow_key)
        if cached is not None:
            if flow_key in self._flow_tex_lru:
                self._flow_tex_lru.remove(flow_key)
            self._flow_tex_lru.append(flow_key)
            return cached
        if flow_map.ndim != 3 or flow_map.shape[2] != 4:
            return None
        fh, fw, _ = flow_map.shape
        raw = np.ascontiguousarray(flow_map, dtype=np.float32).tobytes()
        tex = self._ctx.texture((fw, fh), 4, raw, dtype="f4")
        tex.repeat_x = False
        tex.repeat_y = False
        tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._flow_tex_cache[flow_key] = tex
        self._flow_tex_lru.append(flow_key)
        while len(self._flow_tex_lru) > 48:
            old_k = self._flow_tex_lru.pop(0)
            old_t = self._flow_tex_cache.pop(old_k, None)
            if old_t is not None:
                old_t.release()
        return tex

    def render_to_qimage(
        self,
        tex_key: str,
        version: int,
        src_image: QImage | QPixmap,
        out_w: int,
        out_h: int,
        params: Live25DParams,
        prev_tex_key: str | None = None,
        prev_version: int = 1,
        prev_image: QImage | QPixmap | None = None,
        blend: float = 1.0,
        prev_flip_x: bool | None = None,
        prev_uv_shift: tuple[float, float] = (0.0, 0.0),
        curr_uv_shift: tuple[float, float] = (0.0, 0.0),
        flow_key: str | None = None,
        flow_map: np.ndarray | None = None,
    ) -> QImage | None:
        """Render deformed 2.5D avatar frame into a crisp premultiplied RGBA QImage."""
        self._ensure_init()
        if not self._available or self._ctx is None or self._prog is None or self._vao is None:
            return None

        # Bucket FBO dimensions to multiples of 32 for fast pool reuse (capped at 512px)
        bw = max(128, min(512, ((int(out_w) + 31) // 32) * 32))
        bh = max(128, min(512, ((int(out_h) + 31) // 32) * 32))

        try:
            with self._ctx:
                tex_info = self._get_or_upload_texture(tex_key, version, src_image)
                if tex_info is None:
                    return None
                tex, tw, th = tex_info
                prev_tex: moderngl.Texture | None = None
                use_blend = (
                    prev_tex_key is not None
                    and prev_image is not None
                    and float(blend) < 0.999
                )
                if use_blend:
                    prev_info = self._get_or_upload_texture(
                        prev_tex_key, prev_version, prev_image
                    )
                    if prev_info is not None:
                        prev_tex = prev_info[0]
                    else:
                        use_blend = False
                rt = self._get_rt(bw, bh)

                ctx = self._ctx
                rt.draw_fbo.use()
                ctx.viewport = (0, 0, bw, bh)
                ctx.disable(moderngl.DEPTH_TEST)
                ctx.disable(moderngl.CULL_FACE)
                ctx.enable(moderngl.BLEND)
                ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA)
                rt.draw_fbo.clear(0.0, 0.0, 0.0, 0.0)

                tex.use(location=0)
                if use_blend and prev_tex is not None:
                    prev_tex.use(location=1)
                else:
                    tex.use(location=1)

                flow_tex: moderngl.Texture | None = None
                use_flow = (
                    use_blend
                    and prev_tex is not None
                    and flow_key is not None
                    and flow_map is not None
                )
                if use_flow and flow_key is not None and flow_map is not None:
                    flow_tex = self._get_or_upload_flow_texture(flow_key, flow_map)
                    if flow_tex is None:
                        use_flow = False
                if use_flow and flow_tex is not None:
                    flow_tex.use(location=2)
                else:
                    tex.use(location=2)
                prog = self._prog

                img_aspect = float(tw) / max(1.0, float(th))
                view_aspect = float(bw) / max(1.0, float(bh))
                max_h = float(params.box_height_ndc)
                max_w = max_h * view_aspect
                if img_aspect >= 1.0:
                    qw = min(max_w, max_h * img_aspect)
                    qh = qw / img_aspect
                else:
                    qh = max_h
                    qw = qh * img_aspect
                if qw > max_w:
                    sc = max_w / qw
                    qw *= sc
                    qh *= sc

                prog["u_tex"].value = 0
                prog["u_tex_prev"].value = 1
                prog["u_tex_flow"].value = 2
                prog["u_use_flow"].value = 1.0 if use_flow else 0.0
                if use_blend and prev_tex is not None:
                    prog["u_use_blend"].value = 1.0
                    prog["u_blend"].value = max(0.0, min(1.0, float(blend)))
                    prog["u_prev_flip_match"].value = (
                        1.0
                        if (prev_flip_x is None or bool(prev_flip_x) == bool(params.flip_x))
                        else -1.0
                    )
                    prog["u_prev_uv_shift"].value = (
                        float(prev_uv_shift[0]),
                        float(prev_uv_shift[1]),
                    )
                    prog["u_curr_uv_shift"].value = (
                        float(curr_uv_shift[0]),
                        float(curr_uv_shift[1]),
                    )
                else:
                    prog["u_use_blend"].value = 0.0
                    prog["u_blend"].value = 1.0
                    prog["u_prev_flip_match"].value = 1.0
                    prog["u_prev_uv_shift"].value = (0.0, 0.0)
                    prog["u_curr_uv_shift"].value = (0.0, 0.0)
                prog["u_quad_half"].value = (qw * 0.5, qh * 0.5)
                prog["u_base_y"].value = float(params.base_y_ndc)
                prog["u_view_aspect"].value = view_aspect

                # Rigid lock masks
                prog["u_foot_lock_v"].value = float(params.foot_lock_v)
                pr = params.prop_lock_rect or (0.0, 0.0, 0.0, 0.0)
                prog["u_prop_lock_rect"].value = (
                    float(pr[0]),
                    float(pr[1]),
                    float(pr[2]),
                    float(pr[3]),
                )
                prog["u_prop_lock_strength"].value = float(params.prop_lock_strength)
                prog["u_prop_lock_feather"].value = float(params.prop_lock_feather)

                # Head / neck articulated bone
                prog["u_head_pivot_uv"].value = (
                    float(params.head_pivot_uv[0]),
                    float(params.head_pivot_uv[1]),
                )
                prog["u_head_radius_uv"].value = _radius_vec2(params.head_radius_uv)
                prog["u_head_rot_rad"].value = math.radians(float(params.head_rot_deg))
                prog["u_head_d"].value = (float(params.head_dx), float(params.head_dy))
                prog["u_head_yaw_rad"].value = math.radians(float(params.head_yaw_deg))
                prog["u_head_pitch_rad"].value = math.radians(float(params.head_pitch_deg))
                prog["u_head_strength"].value = float(params.head_strength)

                # Independent left & right ears
                prog["u_ear_l_uv"].value = (float(params.ear_l_uv[0]), float(params.ear_l_uv[1]))
                prog["u_ear_r_uv"].value = (float(params.ear_r_uv[0]), float(params.ear_r_uv[1]))
                prog["u_ear_l_pivot_uv"].value = (
                    float(params.ear_l_pivot_uv[0]),
                    float(params.ear_l_pivot_uv[1]),
                )
                prog["u_ear_r_pivot_uv"].value = (
                    float(params.ear_r_pivot_uv[0]),
                    float(params.ear_r_pivot_uv[1]),
                )
                prog["u_ear_radius_uv"].value = _radius_vec2(params.ear_radius_uv)
                prog["u_ear_l_rot_rad"].value = math.radians(float(params.ear_l_rot_deg))
                prog["u_ear_r_rot_rad"].value = math.radians(float(params.ear_r_rot_deg))
                prog["u_ear_l_dy"].value = float(params.ear_l_dy)
                prog["u_ear_r_dy"].value = float(params.ear_r_dy)
                prog["u_ear_strength"].value = float(params.ear_strength)

                # Tail
                prog["u_tail_uv"].value = (float(params.tail_uv[0]), float(params.tail_uv[1]))
                prog["u_tail_pivot_uv"].value = (
                    float(params.tail_pivot_uv[0]),
                    float(params.tail_pivot_uv[1]),
                )
                prog["u_tail_radius_uv"].value = _radius_vec2(params.tail_radius_uv)
                prog["u_tail_rot_rad"].value = math.radians(float(params.tail_rot_deg))
                prog["u_tail_sway"].value = (
                    float(params.tail_sway_x),
                    float(params.tail_sway_y),
                )
                prog["u_tail_strength"].value = float(params.tail_strength)

                # Independent left & right paws / arms
                prog["u_paw_l_uv"].value = (float(params.paw_l_uv[0]), float(params.paw_l_uv[1]))
                prog["u_paw_r_uv"].value = (float(params.paw_r_uv[0]), float(params.paw_r_uv[1]))
                prog["u_paw_l_pivot_uv"].value = (
                    float(params.paw_l_pivot_uv[0]),
                    float(params.paw_l_pivot_uv[1]),
                )
                prog["u_paw_r_pivot_uv"].value = (
                    float(params.paw_r_pivot_uv[0]),
                    float(params.paw_r_pivot_uv[1]),
                )
                prog["u_paw_radius_uv"].value = _radius_vec2(params.paw_radius_uv)
                prog["u_paw_l_rot_rad"].value = math.radians(float(params.paw_l_rot_deg))
                prog["u_paw_r_rot_rad"].value = math.radians(float(params.paw_r_rot_deg))
                prog["u_paw_l_d"].value = (float(params.paw_l_dx), float(params.paw_l_dy))
                prog["u_paw_r_d"].value = (float(params.paw_r_dx), float(params.paw_r_dy))
                prog["u_paw_strength"].value = float(params.paw_strength)

                # Muzzle / jaw / cheeks
                prog["u_muzzle_uv"].value = (
                    float(params.muzzle_uv[0]),
                    float(params.muzzle_uv[1]),
                )
                prog["u_muzzle_radius_uv"].value = _radius_vec2(params.muzzle_radius_uv)
                prog["u_muzzle_chew"].value = float(params.muzzle_chew)
                prog["u_muzzle_squish"].value = (
                    float(params.muzzle_squish_x),
                    float(params.muzzle_squish_y),
                )
                prog["u_muzzle_sniff_y"].value = float(params.muzzle_sniff_y)

                # Eye blink / happy squint pinch
                prog["u_eye_l_uv"].value = (float(params.eye_l_uv[0]), float(params.eye_l_uv[1]))
                prog["u_eye_r_uv"].value = (float(params.eye_r_uv[0]), float(params.eye_r_uv[1]))
                prog["u_eye_radius_uv"].value = _radius_vec2(params.eye_radius_uv)
                prog["u_eye_blink"].value = float(params.eye_blink)
                prog["u_eye_squint"].value = float(params.eye_squint)

                # Spine / torso wave & chest pant
                prog["u_spine_wave_amp"].value = float(params.spine_wave_amp)
                prog["u_spine_wave_freq"].value = float(params.spine_wave_freq)
                prog["u_spine_wave_phase"].value = float(params.spine_wave_phase)
                prog["u_chest_pant"].value = float(params.chest_pant)

                prog["u_breath"].value = float(params.breath)
                prog["u_top_sway"].value = float(params.top_sway)
                prog["u_top_nod"].value = float(params.top_nod)
                prog["u_poke_uv"].value = (float(params.poke_u), float(params.poke_v))
                prog["u_poke_amp"].value = float(params.poke_amp)
                prog["u_poke_phase"].value = float(params.poke_phase)

                prog["u_scale_xy"].value = (float(params.scale_x), float(params.scale_y))
                prog["u_shear_x"].value = float(params.shear_x)
                prog["u_tilt_rad"].value = math.radians(-float(params.tilt_deg))
                prog["u_roll_rad"].value = math.radians(-float(params.roll_deg))
                prog["u_offset_ndc"].value = (float(params.offset_x), float(params.offset_y))
                prog["u_flip_x"].value = -1.0 if params.flip_x else 1.0

                prog["u_yaw_rad"].value = math.radians(float(params.yaw_deg))
                prog["u_pitch_rad"].value = math.radians(float(params.pitch_deg))

                prog["u_sheen_strength"].value = float(params.sheen_strength)
                prog["u_time"].value = float(params.time_sec)
                prog["u_blush"].value = float(params.blush)
                prog["u_dim"].value = float(params.dim)
                prog["u_rim_rgb"].value = (
                    float(params.rim_rgb[0]),
                    float(params.rim_rgb[1]),
                    float(params.rim_rgb[2]),
                )
                prog["u_rim_glow"].value = float(params.rim_glow)

                self._vao.render(moderngl.TRIANGLES)

                if rt.msaa_fbo is not None:
                    ctx.copy_framebuffer(rt.resolve_fbo, rt.msaa_fbo)
                raw = rt.resolve_fbo.read(components=4, alignment=1)
                arr = np.frombuffer(raw, dtype=np.uint8).reshape(bh, bw, 4)[::-1]
                arr = np.ascontiguousarray(arr)
                return QImage(
                    arr.data,
                    bw,
                    bh,
                    bw * 4,
                    QImage.Format.Format_RGBA8888_Premultiplied,
                ).copy()
        except Exception:
            return None
