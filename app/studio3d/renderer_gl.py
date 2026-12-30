"""Offscreen 4x MSAA ModernGL 3D Studio Renderer (Apple Fitness+ / Keep aesthetic).

Features:
- 1024x1024 directional depth shadow map with 3x3 PCF soft shadows + normal-offset bias.
- 3-point studio PBR lighting (warm key softbox, cool sky fill, category-colored Fresnel rim,
  hemisphere ambient) + ACES filmic tone mapping + sRGB gamma.
- Real-time GPU linear-blend skinning (53 joints) with animated emissive muscle highlights.
- Dynamic FBO pool with 4x MSAA -> RGBA resolve -> QImage (with mirror_x support).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import moderngl
import numpy as np
from PyQt6.QtGui import QImage

from ..models import get_app_root
from .glb_loader import AthleteModel, SpringPoseState, load_athlete_glb
from .pose_types import CameraSpec, ExercisePoseFrame, RibbonSpec

# ---------------------------------------------------------------------------
# Shaders (OpenGL 3.3 Core)
# ---------------------------------------------------------------------------
_SKIN_SHADOW_VS = """
#version 330 core
layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_norm;
layout(location = 2) in uvec4 in_joints;
layout(location = 3) in vec4 in_weights;

uniform mat4 u_light_vp;
uniform mat4 u_bones[53];

void main() {
    mat4 skin = u_bones[in_joints.x] * in_weights.x
              + u_bones[in_joints.y] * in_weights.y
              + u_bones[in_joints.z] * in_weights.z
              + u_bones[in_joints.w] * in_weights.w;
    vec4 world_pos = skin * vec4(in_pos, 1.0);
    gl_Position = u_light_vp * world_pos;
}
"""

_STATIC_SHADOW_VS = """
#version 330 core
layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_norm;

uniform mat4 u_light_vp;
uniform mat4 u_model;

void main() {
    gl_Position = u_light_vp * (u_model * vec4(in_pos, 1.0));
}
"""

_SHADOW_FS = """
#version 330 core
void main() {
    // Depth written automatically
}
"""

_SKIN_MAIN_VS = """
#version 330 core
layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_norm;
layout(location = 2) in uvec4 in_joints;
layout(location = 3) in vec4 in_weights;

uniform mat4 u_view_proj;
uniform mat4 u_light_vp;
uniform mat4 u_bones[53];

out vec3 v_world_pos;
out vec3 v_world_norm;
out vec4 v_light_pos;

void main() {
    mat4 skin = u_bones[in_joints.x] * in_weights.x
              + u_bones[in_joints.y] * in_weights.y
              + u_bones[in_joints.z] * in_weights.z
              + u_bones[in_joints.w] * in_weights.w;
    vec4 wp = skin * vec4(in_pos, 1.0);
    mat3 norm_mat = mat3(skin);
    vec3 wn = normalize(norm_mat * in_norm);
    v_world_pos = wp.xyz;
    v_world_norm = wn;
    v_light_pos = u_light_vp * vec4(wp.xyz + wn * 0.0085, 1.0);
    gl_Position = u_view_proj * wp;
}
"""

_STATIC_MAIN_VS = """
#version 330 core
layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_norm;

uniform mat4 u_view_proj;
uniform mat4 u_light_vp;
uniform mat4 u_model;

out vec3 v_world_pos;
out vec3 v_world_norm;
out vec4 v_light_pos;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    vec3 wn = normalize(mat3(u_model) * in_norm);
    v_world_pos = wp.xyz;
    v_world_norm = wn;
    v_light_pos = u_light_vp * vec4(wp.xyz + wn * 0.007, 1.0);
    gl_Position = u_view_proj * wp;
}
"""

_STUDIO_MAIN_FS = """
#version 330 core
in vec3 v_world_pos;
in vec3 v_world_norm;
in vec4 v_light_pos;

uniform sampler2D u_shadow_map;
uniform vec3 u_eye_pos;
uniform vec3 u_key_dir;
uniform vec3 u_key_color;
uniform vec3 u_fill_dir;
uniform vec3 u_fill_color;
uniform vec3 u_rim_dir;
uniform vec3 u_accent_color;
uniform vec3 u_hemi_sky;
uniform vec3 u_hemi_ground;

uniform vec3 u_albedo;
uniform vec3 u_albedo_edge;
uniform float u_roughness;
uniform float u_metallic;
uniform float u_rim_strength;
uniform float u_glow_amount;
uniform float u_shadow_recv;
uniform float u_alpha;
uniform int u_is_cyclorama;
uniform float u_scene_dim;

out vec4 frag_color;

float compute_shadow(vec4 light_pos, vec3 N, vec3 L) {
    if (u_shadow_recv <= 0.001) return 0.0;
    vec3 proj = light_pos.xyz / max(light_pos.w, 1e-5);
    proj = proj * 0.5 + 0.5;
    if (proj.x < 0.01 || proj.x > 0.99 || proj.y < 0.01 || proj.y > 0.99 || proj.z > 0.999) {
        return 0.0;
    }
    float ndotl = max(dot(N, L), 0.0);
    float bias = max(0.0010, 0.0032 * (1.0 - ndotl));
    vec2 texel = 1.0 / vec2(textureSize(u_shadow_map, 0));
    float shadow = 0.0;
    // 3x3 PCF soft studio shadow
    for (int x = -1; x <= 1; ++x) {
        for (int y = -1; y <= 1; ++y) {
            float pcf_d = texture(u_shadow_map, proj.xy + vec2(x, y) * texel * 1.45).r;
            shadow += (proj.z - bias > pcf_d) ? 1.0 : 0.0;
        }
    }
    return (shadow / 9.0) * u_shadow_recv;
}

vec3 aces_tonemap(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

void main() {
    vec3 N = normalize(v_world_norm);
    vec3 V = normalize(u_eye_pos - v_world_pos);
    vec3 L_key = normalize(u_key_dir);
    vec3 L_fill = normalize(u_fill_dir);
    vec3 L_rim = normalize(u_rim_dir);

    float dim_k = 1.0 - 0.62 * clamp(u_scene_dim, 0.0, 1.0);

    vec3 base_col = u_albedo;
    if (u_is_cyclorama == 1) {
        // Soft studio cyclorama radial/vertical gradient
        float rad = length(v_world_pos.xz - vec2(0.0, 0.25));
        float vig = smoothstep(0.45, 2.85, rad);
        float wall_grad = smoothstep(0.05, 2.35, v_world_pos.y);
        float mix_k = clamp(vig * 0.68 + wall_grad * 0.42, 0.0, 1.0);
        base_col = mix(u_albedo, u_albedo_edge, mix_k);
    }

    // Active muscle highlight: rich PBR albedo tint + tighter satin sheen (preserves 3D shading!)
    float glow = clamp(u_glow_amount, 0.0, 1.5);
    float glow01 = clamp(glow, 0.0, 1.0);
    vec3 eff_albedo = mix(base_col, u_accent_color * 0.92, clamp(glow * 0.84, 0.0, 0.88));

    // Shadow attenuation on key light
    float sh = compute_shadow(v_light_pos, N, L_key);

    // Key softbox light (sculptural directional modeling)
    float wrap = (u_is_cyclorama == 1) ? 0.06 : 0.12;
    float ndl_key = clamp((dot(N, L_key) + wrap) / (1.0 + wrap), 0.0, 1.0);
    float ndl_fill = max(dot(N, L_fill), 0.0);

    // Blinn-Phong / GGX-approximated specular (active muscles gain subtle satin studio sheen)
    vec3 H_key = normalize(L_key + V);
    float rough = clamp(mix(u_roughness, 0.28, glow01 * 0.55), 0.08, 0.98);
    float shininess = mix(112.0, 6.0, rough * rough);
    float spec_norm = (shininess + 8.0) / 26.0;
    float spec_key = pow(max(dot(N, H_key), 0.0), shininess) * spec_norm * (1.0 - rough) * 0.36;
    vec3 spec_tint = mix(vec3(1.0), eff_albedo, u_metallic);

    // Hemisphere ambient with sculptural underside depth
    float hemi_t = N.y * 0.5 + 0.5;
    vec3 ambient = mix(u_hemi_ground, u_hemi_sky, hemi_t) * eff_albedo;

    vec3 diffuse_key = eff_albedo * u_key_color * ndl_key * (1.0 - sh);
    vec3 diffuse_fill = eff_albedo * u_fill_color * ndl_fill;
    vec3 specular = spec_tint * u_key_color * spec_key * (1.0 - sh * 0.85);

    // Category-tinted Fresnel rim light (studio silhouette separation)
    float ndv = max(dot(N, V), 0.0);
    float fresnel = pow(1.0 - ndv, 2.8);
    float rim_dir_k = clamp(dot(N, L_rim) * 0.55 + 0.55, 0.18, 1.0);
    vec3 rim_col = mix(vec3(0.88, 0.93, 1.0), u_accent_color, 0.65) * fresnel * rim_dir_k * u_rim_strength;

    vec3 color = (ambient + diffuse_key + diffuse_fill + specular + rim_col) * dim_k;

    // Sculptural muscle luminance: lit crest + subtle SSS wrap + Fresnel rim (NO flat sticker wash!)
    if (glow > 0.001) {
        float edge_rim = pow(1.0 - ndv, 2.2);
        float lit_crest = ndl_key * (1.0 - sh * 0.65);
        float soft_sss = pow(clamp(dot(N, L_key) * 0.5 + 0.5, 0.0, 1.0), 1.8);
        color += u_accent_color * glow * (0.035 + 0.14 * lit_crest + 0.09 * soft_sss + 0.34 * edge_rim);
    }

    // Subtle twilight indigo tint when scene_dim is active (eye_track close phase)
    if (u_scene_dim > 0.01) {
        vec3 twilight = vec3(0.055, 0.085, 0.165);
        color = mix(color, twilight, u_scene_dim * (u_is_cyclorama == 1 ? 0.55 : 0.25));
    }

    color = aces_tonemap(color);
    color = pow(color, vec3(1.0 / 2.2));
    frag_color = vec4(color, u_alpha);
}
"""

_RIBBON_VS = """
#version 330 core
layout(location = 0) in vec3 in_pos;
layout(location = 1) in vec3 in_norm;

uniform mat4 u_view_proj;
uniform mat4 u_model;

out vec3 v_world_pos;
out vec3 v_world_norm;

void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_world_pos = wp.xyz;
    v_world_norm = normalize(mat3(u_model) * in_norm);
    gl_Position = u_view_proj * wp;
}
"""

_RIBBON_FS = """
#version 330 core
in vec3 v_world_pos;
in vec3 v_world_norm;

uniform vec3 u_eye_pos;
uniform vec3 u_color;
uniform float u_alpha;
uniform float u_emissive;

out vec4 frag_color;

void main() {
    vec3 N = normalize(v_world_norm);
    vec3 V = normalize(u_eye_pos - v_world_pos);
    float ndv = abs(dot(N, V));
    float fres = pow(1.0 - ndv, 1.8);
    // Rich saturated body with crisp soft highlight so ribbons pop on both light and dark themes
    vec3 body = u_color * (0.76 + 0.30 * ndv + 0.22 * u_emissive);
    vec3 sheen = mix(u_color, vec3(1.0), 0.45) * fres * (0.28 + 0.35 * u_emissive);
    vec3 col = clamp(body + sheen, 0.0, 1.0);
    frag_color = vec4(col, clamp(u_alpha * (0.86 + 0.18 * fres), 0.0, 1.0));
}
"""


# ---------------------------------------------------------------------------
# Camera & Color Helpers
# ---------------------------------------------------------------------------
def _hex_to_linear_rgb(hex_str: str) -> tuple[float, float, float]:
    s = hex_str.strip().lstrip("#")
    if len(s) != 6:
        return (0.15, 0.55, 0.85)
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (r ** 2.2, g ** 2.2, b ** 2.2)


def _hex_to_srgb(hex_str: str) -> tuple[float, float, float]:
    s = hex_str.strip().lstrip("#")
    if len(s) != 6:
        return (0.2, 0.7, 0.9)
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    """Row-major OpenGL lookAt matrix."""
    f = target - eye
    fn = float(np.linalg.norm(f))
    if fn < 1e-6:
        f = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    else:
        f = f / fn
    s = np.cross(f, up)
    sn = float(np.linalg.norm(s))
    if sn < 1e-6:
        s = np.cross(f, np.array([1.0, 0.0, 0.0], dtype=np.float64))
        sn = float(np.linalg.norm(s))
    s = s / max(sn, 1e-6)
    u = np.cross(s, f)
    M = np.eye(4, dtype=np.float64)
    M[0, :3] = s
    M[1, :3] = u
    M[2, :3] = -f
    M[0, 3] = -float(np.dot(s, eye))
    M[1, 3] = -float(np.dot(u, eye))
    M[2, 3] = float(np.dot(f, eye))
    return M


def _perspective(fov_deg: float, aspect: float, near: float, far: float) -> np.ndarray:
    """Row-major OpenGL perspective projection matrix."""
    f = 1.0 / math.tan(math.radians(max(12.0, min(85.0, fov_deg))) * 0.5)
    M = np.zeros((4, 4), dtype=np.float64)
    M[0, 0] = f / max(aspect, 1e-4)
    M[1, 1] = f
    M[2, 2] = (far + near) / (near - far)
    M[2, 3] = (2.0 * far * near) / (near - far)
    M[3, 2] = -1.0
    return M


def _ortho(left: float, right: float, bottom: float, top: float, near: float, far: float) -> np.ndarray:
    """Row-major OpenGL orthographic projection matrix."""
    M = np.eye(4, dtype=np.float64)
    M[0, 0] = 2.0 / (right - left)
    M[1, 1] = 2.0 / (top - bottom)
    M[2, 2] = -2.0 / (far - near)
    M[0, 3] = -(right + left) / (right - left)
    M[1, 3] = -(top + bottom) / (top - bottom)
    M[2, 3] = -(far + near) / (far - near)
    return M


def _translation_scale_mat(pos: tuple[float, float, float], scale: float = 1.0) -> np.ndarray:
    M = np.eye(4, dtype=np.float32)
    M[0, 0] = scale
    M[1, 1] = scale
    M[2, 2] = scale
    M[0, 3] = pos[0]
    M[1, 3] = pos[1]
    M[2, 3] = pos[2]
    return M


def _gl_mat4(mat: np.ndarray) -> bytes:
    """Transpose row-major NumPy 4x4 into OpenGL column-major float32 bytes."""
    return np.ascontiguousarray(mat.T, dtype=np.float32).tobytes()


# ---------------------------------------------------------------------------
# GPU Mesh Wrappers & FBO Pool
# ---------------------------------------------------------------------------
class _SkinnedMeshGPU:
    def __init__(
        self,
        ctx: moderngl.Context,
        main_prog: moderngl.Program,
        shadow_prog: moderngl.Program,
        material_name: str,
        positions: np.ndarray,
        normals: np.ndarray,
        joints: np.ndarray,
        weights: np.ndarray,
        indices: np.ndarray,
    ) -> None:
        self.material_name = material_name
        self.vbo_pos = ctx.buffer(positions.astype(np.float32, copy=False).tobytes())
        self.vbo_norm = ctx.buffer(normals.astype(np.float32, copy=False).tobytes())
        self.vbo_joints = ctx.buffer(joints.astype(np.uint32, copy=False).tobytes())
        self.vbo_weights = ctx.buffer(weights.astype(np.float32, copy=False).tobytes())
        self.ibo = ctx.buffer(indices.astype(np.uint32, copy=False).tobytes())

        bufs_main = [
            (self.vbo_pos, "3f", "in_pos"),
            (self.vbo_norm, "3f", "in_norm"),
            (self.vbo_joints, "4u", "in_joints"),
            (self.vbo_weights, "4f", "in_weights"),
        ]
        bufs_shadow = [
            (self.vbo_pos, "3f", "in_pos"),
            (self.vbo_joints, "4u", "in_joints"),
            (self.vbo_weights, "4f", "in_weights"),
        ]
        self.vao_main = ctx.vertex_array(main_prog, bufs_main, index_buffer=self.ibo)
        self.vao_shadow = ctx.vertex_array(shadow_prog, bufs_shadow, index_buffer=self.ibo)

    def release(self) -> None:
        self.vao_main.release()
        self.vao_shadow.release()
        self.vbo_pos.release()
        self.vbo_norm.release()
        self.vbo_joints.release()
        self.vbo_weights.release()
        self.ibo.release()


class _StaticMeshGPU:
    def __init__(
        self,
        ctx: moderngl.Context,
        main_prog: moderngl.Program,
        shadow_prog: moderngl.Program | None,
        ribbon_prog: moderngl.Program | None,
        material_tag: str,
        positions: np.ndarray,
        normals: np.ndarray,
        indices: np.ndarray,
    ) -> None:
        self.material_tag = material_tag
        self.vbo_pos = ctx.buffer(positions.astype(np.float32, copy=False).tobytes())
        self.vbo_norm = ctx.buffer(normals.astype(np.float32, copy=False).tobytes())
        self.ibo = ctx.buffer(indices.astype(np.uint32, copy=False).tobytes())
        bufs_main = [
            (self.vbo_pos, "3f", "in_pos"),
            (self.vbo_norm, "3f", "in_norm"),
        ]
        bufs_shadow = [
            (self.vbo_pos, "3f", "in_pos"),
        ]
        self.vao_main = ctx.vertex_array(main_prog, bufs_main, index_buffer=self.ibo)
        self.vao_shadow = (
            ctx.vertex_array(shadow_prog, bufs_shadow, index_buffer=self.ibo)
            if shadow_prog is not None
            else None
        )
        self.vao_ribbon = (
            ctx.vertex_array(ribbon_prog, bufs_main, index_buffer=self.ibo)
            if ribbon_prog is not None
            else None
        )

    def release(self) -> None:
        self.vao_main.release()
        if self.vao_shadow is not None:
            self.vao_shadow.release()
        if self.vao_ribbon is not None:
            self.vao_ribbon.release()
        self.vbo_pos.release()
        self.vbo_norm.release()
        self.ibo.release()


class _RenderTarget:
    def __init__(self, ctx: moderngl.Context, width: int, height: int, samples: int = 4) -> None:
        self.width = width
        self.height = height
        self.samples = samples
        self.resolve_color = ctx.texture((width, height), 4)
        self.resolve_depth = ctx.depth_renderbuffer((width, height))
        self.resolve_fbo = ctx.framebuffer(
            color_attachments=[self.resolve_color],
            depth_attachment=self.resolve_depth,
        )
        self.msaa_color: moderngl.Renderbuffer | None = None
        self.msaa_depth: moderngl.Renderbuffer | None = None
        self.msaa_fbo: moderngl.Framebuffer | None = None
        if samples > 1:
            try:
                self.msaa_color = ctx.renderbuffer((width, height), components=4, samples=samples)
                self.msaa_depth = ctx.depth_renderbuffer((width, height), samples=samples)
                self.msaa_fbo = ctx.framebuffer(
                    color_attachments=[self.msaa_color],
                    depth_attachment=self.msaa_depth,
                )
            except Exception:
                self.samples = 1
                self.msaa_fbo = None

    @property
    def draw_fbo(self) -> moderngl.Framebuffer:
        return self.msaa_fbo if self.msaa_fbo is not None else self.resolve_fbo

    def release(self) -> None:
        if self.msaa_fbo is not None:
            self.msaa_fbo.release()
        if self.msaa_color is not None:
            self.msaa_color.release()
        if self.msaa_depth is not None:
            self.msaa_depth.release()
        self.resolve_fbo.release()
        self.resolve_color.release()
        self.resolve_depth.release()


# ---------------------------------------------------------------------------
# Singleton Offscreen Studio 3D Renderer
# ---------------------------------------------------------------------------
class Studio3DRenderer:
    """Singleton ModernGL 3D studio renderer with 4x MSAA, soft shadows, and PBR shading."""

    _INSTANCE: Studio3DRenderer | None = None
    _MAX_W = 960
    _MAX_H = 640
    _SHADOW_RES = 1024

    def __init__(self) -> None:
        self._ctx: moderngl.Context | None = None
        self._model: AthleteModel | None = None
        self._athlete_meshes: list[_SkinnedMeshGPU] = []
        self._chair_meshes: list[_StaticMeshGPU] = []
        self._cyclorama_meshes: list[_StaticMeshGPU] = []
        self._orb_mesh: _StaticMeshGPU | None = None

        self._prog_skin_main: moderngl.Program | None = None
        self._prog_static_main: moderngl.Program | None = None
        self._prog_skin_shadow: moderngl.Program | None = None
        self._prog_static_shadow: moderngl.Program | None = None
        self._prog_ribbon: moderngl.Program | None = None

        self._shadow_tex: moderngl.Texture | None = None
        self._shadow_fbo: moderngl.Framebuffer | None = None
        self._fbo_pool: dict[tuple[int, int], _RenderTarget] = {}
        self._fbo_lru: list[tuple[int, int]] = []
        self._initialized = False

        # Precompute directional key light view-projection matrix for studio shadows
        self._key_dir = np.array([0.55, 1.15, 0.78], dtype=np.float64)
        self._key_dir /= float(np.linalg.norm(self._key_dir))
        self._fill_dir = np.array([-0.85, 0.45, 0.55], dtype=np.float64)
        self._fill_dir /= float(np.linalg.norm(self._fill_dir))
        self._rim_dir = np.array([-0.35, 0.72, -0.88], dtype=np.float64)
        self._rim_dir /= float(np.linalg.norm(self._rim_dir))

        shadow_target = np.array([0.0, 0.68, 0.22], dtype=np.float64)
        shadow_eye = shadow_target + self._key_dir * 3.1
        light_view = _look_at(shadow_eye, shadow_target, np.array([0.0, 1.0, 0.0]))
        light_proj = _ortho(-1.35, 1.35, -1.15, 1.45, 0.4, 6.4)
        self._light_vp = light_proj @ light_view
        self._light_vp_bytes = _gl_mat4(self._light_vp)
        self._eye4_bytes = _gl_mat4(np.eye(4, dtype=np.float32))

    @classmethod
    def instance(cls) -> Studio3DRenderer:
        if cls._INSTANCE is None:
            cls._INSTANCE = cls()
        return cls._INSTANCE

    def _ensure_init(self) -> None:
        if self._initialized:
            return
        ctx = moderngl.create_standalone_context(require=330)
        self._ctx = ctx
        with ctx:
            self._init_resources(ctx)
        self._initialized = True

    def _init_resources(self, ctx: moderngl.Context) -> None:
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.enable(moderngl.CULL_FACE)
        ctx.front_face = "ccw"

        self._prog_skin_main = ctx.program(vertex_shader=_SKIN_MAIN_VS, fragment_shader=_STUDIO_MAIN_FS)
        self._prog_static_main = ctx.program(vertex_shader=_STATIC_MAIN_VS, fragment_shader=_STUDIO_MAIN_FS)
        self._prog_skin_shadow = ctx.program(vertex_shader=_SKIN_SHADOW_VS, fragment_shader=_SHADOW_FS)
        self._prog_static_shadow = ctx.program(vertex_shader=_STATIC_SHADOW_VS, fragment_shader=_SHADOW_FS)
        self._prog_ribbon = ctx.program(vertex_shader=_RIBBON_VS, fragment_shader=_RIBBON_FS)

        # Shadow map FBO
        self._shadow_tex = ctx.depth_texture((self._SHADOW_RES, self._SHADOW_RES))
        self._shadow_tex.repeat_x = False
        self._shadow_tex.repeat_y = False
        self._shadow_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._shadow_tex.compare_func = ""
        self._shadow_fbo = ctx.framebuffer(depth_attachment=self._shadow_tex)

        # Load athlete.glb
        glb_path = get_app_root() / "assets" / "models" / "athlete.glb"
        model = load_athlete_glb(glb_path)
        self._model = model
        for prim in model.primitives:
            self._athlete_meshes.append(
                _SkinnedMeshGPU(
                    ctx,
                    self._prog_skin_main,
                    self._prog_skin_shadow,
                    prim.material_name,
                    prim.positions,
                    prim.normals,
                    prim.joints,
                    prim.weights,
                    prim.indices,
                )
            )

        # Load procedural studio props (office chair, curved cyclorama, firefly orb)
        from .scene_props import (
            build_cyclorama_mesh,
            build_office_chair_meshes,
            build_orb_mesh,
        )

        for md in build_office_chair_meshes():
            self._chair_meshes.append(
                _StaticMeshGPU(
                    ctx,
                    self._prog_static_main,
                    self._prog_static_shadow,
                    None,
                    md.material_tag,
                    md.positions,
                    md.normals,
                    md.indices,
                )
            )
        for md in build_cyclorama_mesh():
            self._cyclorama_meshes.append(
                _StaticMeshGPU(
                    ctx,
                    self._prog_static_main,
                    None,
                    None,
                    md.material_tag,
                    md.positions,
                    md.normals,
                    md.indices,
                )
            )
        orb_md = build_orb_mesh()
        self._orb_mesh = _StaticMeshGPU(
            ctx,
            self._prog_static_main,
            None,
            self._prog_ribbon,
            orb_md.material_tag,
            orb_md.positions,
            orb_md.normals,
            orb_md.indices,
        )

    def _get_target(self, width: int, height: int) -> _RenderTarget:
        assert self._ctx is not None
        key = (width, height)
        rt = self._fbo_pool.get(key)
        if rt is not None:
            if key in self._fbo_lru:
                self._fbo_lru.remove(key)
            self._fbo_lru.append(key)
            return rt

        # Evict oldest if pool grows beyond 8 unique sizes
        while len(self._fbo_lru) >= 8:
            old_key = self._fbo_lru.pop(0)
            old_rt = self._fbo_pool.pop(old_key, None)
            if old_rt is not None:
                old_rt.release()

        rt = _RenderTarget(self._ctx, width, height, samples=4)
        self._fbo_pool[key] = rt
        self._fbo_lru.append(key)
        return rt

    @staticmethod
    def _set_common_lighting(
        prog: moderngl.Program,
        eye: tuple[float, float, float],
        key_dir: np.ndarray,
        fill_dir: np.ndarray,
        rim_dir: np.ndarray,
        accent_lin: tuple[float, float, float],
        is_dark: bool,
        scene_dim: float,
    ) -> None:
        prog["u_shadow_map"].value = 0
        prog["u_eye_pos"].value = eye
        prog["u_key_dir"].value = (float(key_dir[0]), float(key_dir[1]), float(key_dir[2]))
        prog["u_fill_dir"].value = (float(fill_dir[0]), float(fill_dir[1]), float(fill_dir[2]))
        prog["u_rim_dir"].value = (float(rim_dir[0]), float(rim_dir[1]), float(rim_dir[2]))
        prog["u_accent_color"].value = accent_lin
        prog["u_scene_dim"].value = float(scene_dim)
        if is_dark:
            prog["u_key_color"].value = (1.52, 1.47, 1.40)
            prog["u_fill_color"].value = (0.26, 0.38, 0.56)
            prog["u_hemi_sky"].value = (0.18, 0.25, 0.38)
            prog["u_hemi_ground"].value = (0.055, 0.075, 0.120)
        else:
            prog["u_key_color"].value = (1.08, 1.04, 0.98)
            prog["u_fill_color"].value = (0.26, 0.33, 0.42)
            prog["u_hemi_sky"].value = (0.42, 0.47, 0.54)
            prog["u_hemi_ground"].value = (0.18, 0.22, 0.28)

    def _material_params(
        self,
        tag: str,
        is_dark: bool,
    ) -> tuple[tuple[float, float, float], tuple[float, float, float], float, float, float, float]:
        """Return (albedo_lin, edge_lin, roughness, metallic, rim_strength, shadow_recv)."""
        if tag == "studio_floor":
            if is_dark:
                return (_hex_to_linear_rgb("#1B2538"), _hex_to_linear_rgb("#0E1522"), 0.92, 0.0, 0.0, 0.58)
            return (_hex_to_linear_rgb("#F2F6FB"), _hex_to_linear_rgb("#D4E0EE"), 0.92, 0.0, 0.0, 0.46)
        if tag == "studio_pad":
            if is_dark:
                return (_hex_to_linear_rgb("#24334B"), _hex_to_linear_rgb("#1B2538"), 0.86, 0.0, 0.04, 0.58)
            return (_hex_to_linear_rgb("#DDE7F2"), _hex_to_linear_rgb("#D4E0EE"), 0.86, 0.0, 0.04, 0.48)
        if tag == "chair_fabric":
            if is_dark:
                return (_hex_to_linear_rgb("#2C3B54"), _hex_to_linear_rgb("#2C3B54"), 0.84, 0.0, 0.22, 0.48)
            return (_hex_to_linear_rgb("#AEBBD0"), _hex_to_linear_rgb("#AEBBD0"), 0.84, 0.0, 0.18, 0.42)
        if tag == "chair_frame":
            if is_dark:
                return (_hex_to_linear_rgb("#3F526F"), _hex_to_linear_rgb("#3F526F"), 0.52, 0.18, 0.24, 0.38)
            return (_hex_to_linear_rgb("#7B8BA3"), _hex_to_linear_rgb("#7B8BA3"), 0.52, 0.18, 0.22, 0.34)
        if tag == "chair_metal":
            if is_dark:
                return (_hex_to_linear_rgb("#6E8099"), _hex_to_linear_rgb("#6E8099"), 0.28, 0.72, 0.38, 0.30)
            return (_hex_to_linear_rgb("#9AA9BC"), _hex_to_linear_rgb("#9AA9BC"), 0.28, 0.68, 0.32, 0.28)
        if tag == "chair_caster":
            if is_dark:
                return (_hex_to_linear_rgb("#0F172A"), _hex_to_linear_rgb("#0F172A"), 0.72, 0.05, 0.10, 0.35)
            return (_hex_to_linear_rgb("#334155"), _hex_to_linear_rgb("#334155"), 0.70, 0.05, 0.12, 0.32)
        if tag.startswith("M_Shorts"):
            if is_dark:
                return (_hex_to_linear_rgb("#1E293B"), _hex_to_linear_rgb("#1E293B"), 0.76, 0.0, 0.36, 0.34)
            return (_hex_to_linear_rgb("#2A374B"), _hex_to_linear_rgb("#2A374B"), 0.76, 0.0, 0.28, 0.30)
        # Default: Athlete sculptural satin alabaster-stone (light) / rich brushed titanium (dark)
        if is_dark:
            return (_hex_to_linear_rgb("#8293AB"), _hex_to_linear_rgb("#8293AB"), 0.32, 0.18, 0.78, 0.34)
        return (_hex_to_linear_rgb("#B8C4D4"), _hex_to_linear_rgb("#B8C4D4"), 0.38, 0.06, 0.46, 0.30)

    def render_frame(
        self,
        pose: ExercisePoseFrame,
        width: int,
        height: int,
        theme: str = "light",
        accent_hex: str = "#0EA5E9",
        detail_level: str = "full",
    ) -> QImage:
        """Render a complete 3D studio frame to a crisp RGBA `QImage`."""
        self._ensure_init()
        assert self._ctx is not None
        with self._ctx:
            return self._render_frame_in_ctx(
                pose, width, height, theme, accent_hex, detail_level
            )

    def _render_frame_in_ctx(
        self,
        pose: ExercisePoseFrame,
        width: int,
        height: int,
        theme: str = "light",
        accent_hex: str = "#0EA5E9",
        detail_level: str = "full",
    ) -> QImage:
        assert self._ctx is not None
        assert self._model is not None
        assert self._prog_skin_main is not None
        assert self._prog_static_main is not None
        assert self._prog_skin_shadow is not None
        assert self._prog_static_shadow is not None
        assert self._prog_ribbon is not None
        assert self._shadow_fbo is not None
        assert self._shadow_tex is not None

        # Clamp HiDPI dimensions cleanly while preserving exact aspect ratio
        req_w = max(32, int(width))
        req_h = max(32, int(height))
        scale = min(1.0, self._MAX_W / float(req_w), self._MAX_H / float(req_h))
        w = max(32, int(round(req_w * scale)))
        h = max(32, int(round(req_h * scale)))

        is_dark = theme == "dark"
        accent_lin = _hex_to_linear_rgb(accent_hex)
        accent_srgb = _hex_to_srgb(accent_hex)

        # 1. Solve FK + 2-Bone IK -> (53, 4, 4) float32 skinning matrices
        skin_mats, _ = self._model.compute_skin_matrices(pose)
        # Transpose each 4x4 matrix from row-major NumPy to column-major OpenGL
        bones_bytes = np.ascontiguousarray(skin_mats.transpose(0, 2, 1), dtype=np.float32).tobytes()

        # 2. Shadow map pass (athlete + chair -> 1024x1024 depth texture)
        ctx = self._ctx
        self._shadow_fbo.use()
        ctx.viewport = (0, 0, self._SHADOW_RES, self._SHADOW_RES)
        ctx.disable(moderngl.BLEND)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_mask = True
        ctx.enable(moderngl.CULL_FACE)
        ctx.cull_face = "back"
        self._shadow_fbo.clear(depth=1.0)

        self._prog_skin_shadow["u_light_vp"].write(self._light_vp_bytes)
        self._prog_skin_shadow["u_bones"].write(bones_bytes)
        for sm in self._athlete_meshes:
            sm.vao_shadow.render(moderngl.TRIANGLES)

        if pose.show_chair and pose.chair_alpha > 0.05:
            self._prog_static_shadow["u_light_vp"].write(self._light_vp_bytes)
            self._prog_static_shadow["u_model"].write(self._eye4_bytes)
            for cm in self._chair_meshes:
                if cm.vao_shadow is not None:
                    cm.vao_shadow.render(moderngl.TRIANGLES)

        # 3. Main studio render pass (4x MSAA)
        rt = self._get_target(w, h)
        rt.draw_fbo.use()
        ctx.viewport = (0, 0, w, h)
        if is_dark:
            bg_c = (0.071, 0.102, 0.157, 1.0)
        else:
            bg_c = (0.855, 0.894, 0.941, 1.0)
        rt.draw_fbo.clear(*bg_c, depth=1.0)

        cam: CameraSpec = pose.camera
        eye_arr = np.array(cam.eye, dtype=np.float64)
        tgt_arr = np.array(cam.target, dtype=np.float64)
        view = _look_at(eye_arr, tgt_arr, np.array([0.0, 1.0, 0.0]))
        proj = _perspective(cam.fov_deg, w / float(h), 0.06, 25.0)
        vp_bytes = _gl_mat4(proj @ view)

        self._shadow_tex.use(location=0)

        # 3a. Cyclorama studio floor + backdrop + architectural ground pad
        p_st = self._prog_static_main
        p_st["u_view_proj"].write(vp_bytes)
        p_st["u_light_vp"].write(self._light_vp_bytes)
        p_st["u_model"].write(self._eye4_bytes)
        self._set_common_lighting(
            p_st, cam.eye, self._key_dir, self._fill_dir, self._rim_dir, accent_lin, is_dark, pose.scene_dim
        )
        p_st["u_glow_amount"].value = 0.0
        p_st["u_alpha"].value = 1.0

        for cyc in self._cyclorama_meshes:
            alb, edge, rough, met, rim_s, sh_r = self._material_params(cyc.material_tag, is_dark)
            p_st["u_albedo"].value = alb
            p_st["u_albedo_edge"].value = edge
            p_st["u_roughness"].value = rough
            p_st["u_metallic"].value = met
            p_st["u_rim_strength"].value = rim_s
            p_st["u_shadow_recv"].value = sh_r
            p_st["u_is_cyclorama"].value = 1 if cyc.material_tag == "studio_floor" else 0
            cyc.vao_main.render(moderngl.TRIANGLES)

        # 3b. Office chair
        if pose.show_chair and pose.chair_alpha > 0.02:
            p_st["u_is_cyclorama"].value = 0
            chair_a = max(0.0, min(1.0, float(pose.chair_alpha)))
            if chair_a < 0.99:
                ctx.enable(moderngl.BLEND)
                ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            p_st["u_alpha"].value = chair_a
            for cm in self._chair_meshes:
                alb, edge, rough, met, rim_s, sh_r = self._material_params(cm.material_tag, is_dark)
                p_st["u_albedo"].value = alb
                p_st["u_albedo_edge"].value = edge
                p_st["u_roughness"].value = rough
                p_st["u_metallic"].value = met
                p_st["u_rim_strength"].value = rim_s
                p_st["u_shadow_recv"].value = sh_r
                cm.vao_main.render(moderngl.TRIANGLES)
            if chair_a < 0.99:
                ctx.disable(moderngl.BLEND)

        # 3c. Skinned 3D Athlete (25 named material primitives with real-time muscle glow!)
        p_sk = self._prog_skin_main
        p_sk["u_view_proj"].write(vp_bytes)
        p_sk["u_light_vp"].write(self._light_vp_bytes)
        p_sk["u_bones"].write(bones_bytes)
        self._set_common_lighting(
            p_sk, cam.eye, self._key_dir, self._fill_dir, self._rim_dir, accent_lin, is_dark, pose.scene_dim
        )
        p_sk["u_is_cyclorama"].value = 0
        p_sk["u_alpha"].value = 1.0

        glute_fallback = float(pose.muscle_glow.get("M_Muscle_glutes", 0.0)) * 0.85
        for sm in self._athlete_meshes:
            mname = sm.material_name
            alb, edge, rough, met, rim_s, sh_r = self._material_params(mname, is_dark)
            glow = float(pose.muscle_glow.get(mname, 0.0))
            if mname == "M_Shorts_glutes" and glow <= 1e-4 and glute_fallback > 1e-4:
                glow = glute_fallback
            p_sk["u_albedo"].value = alb
            p_sk["u_albedo_edge"].value = edge
            p_sk["u_roughness"].value = rough
            p_sk["u_metallic"].value = met
            p_sk["u_rim_strength"].value = rim_s
            p_sk["u_shadow_recv"].value = sh_r
            p_sk["u_glow_amount"].value = glow * (1.22 if is_dark else 1.0)
            sm.vao_main.render(moderngl.TRIANGLES)

        # 3d. Translucent 3D Motion Ribbons & Golden Firefly Orb (depth-tested, alpha-blended)
        has_ribbons = bool(pose.ribbons)
        has_orb = pose.orb_pos is not None and pose.orb_glow > 0.01
        if has_ribbons or has_orb:
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            ctx.depth_mask = False
            ctx.enable(moderngl.CULL_FACE)
            ctx.cull_face = "back"

            p_rb = self._prog_ribbon
            p_rb["u_view_proj"].write(vp_bytes)
            p_rb["u_eye_pos"].value = cam.eye

            if has_ribbons:
                from .scene_props import build_ribbon_mesh

                p_rb["u_model"].write(self._eye4_bytes)
                for rspec in pose.ribbons:
                    # Keep thumbnails ultra-crisp by skipping small motion arrows (keep orb_trail)
                    if detail_level == "thumb" and rspec.kind != "orb_trail":
                        continue
                    rmd = build_ribbon_mesh(rspec)
                    if rmd is None or len(rmd.indices) == 0:
                        continue
                    r_col = _hex_to_srgb(rspec.color_hex) if rspec.color_hex else accent_srgb
                    p_rb["u_color"].value = r_col
                    p_rb["u_alpha"].value = float(rspec.alpha)
                    p_rb["u_emissive"].value = 0.85 if rspec.kind == "orb_trail" else 0.45

                    vbo_p = ctx.buffer(rmd.positions.astype(np.float32, copy=False).tobytes())
                    vbo_n = ctx.buffer(rmd.normals.astype(np.float32, copy=False).tobytes())
                    ibo = ctx.buffer(rmd.indices.astype(np.uint32, copy=False).tobytes())
                    vao = ctx.vertex_array(
                        p_rb,
                        [(vbo_p, "3f", "in_pos"), (vbo_n, "3f", "in_norm")],
                        index_buffer=ibo,
                    )
                    vao.render(moderngl.TRIANGLES)
                    vao.release()
                    vbo_p.release()
                    vbo_n.release()
                    ibo.release()

            if has_orb and self._orb_mesh is not None and self._orb_mesh.vao_ribbon is not None:
                ctx.enable(moderngl.CULL_FACE)
                ctx.cull_face = "back"
                og = max(0.0, min(1.5, float(pose.orb_glow)))
                # Inner warm-gold radiant core first
                core_m = _translation_scale_mat(pose.orb_pos, 0.96)
                p_rb["u_model"].write(_gl_mat4(core_m))
                p_rb["u_color"].value = (0.99, 0.78, 0.18) if not is_dark else (1.0, 0.95, 0.72)
                p_rb["u_alpha"].value = min(0.98, 0.96 * og)
                p_rb["u_emissive"].value = 0.85 if not is_dark else 1.25
                self._orb_mesh.vao_ribbon.render(moderngl.TRIANGLES)

                # Outer luminous amber-gold halo (single-sided front faces -> silky smooth!)
                halo_m = _translation_scale_mat(pose.orb_pos, 1.92)
                p_rb["u_model"].write(_gl_mat4(halo_m))
                p_rb["u_color"].value = (0.96, 0.62, 0.08) if not is_dark else (1.0, 0.78, 0.22)
                p_rb["u_alpha"].value = min(0.42, 0.36 * og)
                p_rb["u_emissive"].value = 0.65 if not is_dark else 1.05
                self._orb_mesh.vao_ribbon.render(moderngl.TRIANGLES)

            ctx.depth_mask = True
            ctx.enable(moderngl.CULL_FACE)
            ctx.disable(moderngl.BLEND)

        # 4. Resolve MSAA -> single-sample RGBA8 -> QImage
        if rt.msaa_fbo is not None:
            ctx.copy_framebuffer(rt.resolve_fbo, rt.msaa_fbo)
        raw = rt.resolve_fbo.read(components=4, alignment=1)
        arr = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 4)[::-1]
        if pose.mirror_x:
            arr = arr[:, ::-1, :]
        arr = np.ascontiguousarray(arr)
        return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def create_spring_state() -> SpringPoseState:
    return SpringPoseState()
