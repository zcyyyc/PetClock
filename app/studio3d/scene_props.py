"""Procedural 3D studio props and dynamic 3D motion ribbon mesh builders.

Coordinate system:
- Right-handed Y-up, units in meters, floor at Y = 0.0.
- Athlete faces +Z, +X is athlete LEFT.
- Every mesh has unit-length outward-facing normals and CCW triangle winding.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING, Sequence

import numpy as np

if TYPE_CHECKING:
    from .pose_types import RibbonSpec


@dataclass
class MeshData:
    """Indexed triangle mesh with outward-facing CCW winding and unit normals."""

    positions: np.ndarray  # (N, 3) float32
    normals: np.ndarray  # (N, 3) float32
    indices: np.ndarray  # (M,) uint32
    material_tag: str


# ---------------------------------------------------------------------------
# Internal geometry helpers
# ---------------------------------------------------------------------------


def _normalize_rows(vecs: np.ndarray, fallback: tuple[float, float, float] = (0.0, 1.0, 0.0)) -> np.ndarray:
    norms = np.linalg.norm(vecs, axis=-1, keepdims=True)
    safe = np.where(norms > 1e-8, norms, 1.0)
    out = vecs / safe
    zero_mask = (norms[..., 0] <= 1e-8)
    if np.any(zero_mask):
        out[zero_mask] = np.asarray(fallback, dtype=vecs.dtype)
    return out


def _compute_smooth_normals(positions: np.ndarray, indices: np.ndarray) -> np.ndarray:
    """Compute area-weighted smooth vertex normals from CCW triangles."""
    pos64 = positions.astype(np.float64, copy=False)
    tris = indices.reshape(-1, 3)
    v0 = pos64[tris[:, 0]]
    v1 = pos64[tris[:, 1]]
    v2 = pos64[tris[:, 2]]
    face_n = np.cross(v1 - v0, v2 - v0)  # magnitude = 2 * area

    acc = np.zeros_like(pos64)
    np.add.at(acc, tris[:, 0], face_n)
    np.add.at(acc, tris[:, 1], face_n)
    np.add.at(acc, tris[:, 2], face_n)
    return _normalize_rows(acc).astype(np.float32)


def _merge_parts(parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]], material_tag: str) -> MeshData:
    """Merge multiple (positions, normals, indices) tuples into one MeshData."""
    pos_list: list[np.ndarray] = []
    nrm_list: list[np.ndarray] = []
    idx_list: list[np.ndarray] = []
    offset = 0
    for pos, nrm, idx in parts:
        if len(pos) == 0 or len(idx) == 0:
            continue
        pos_f = np.asarray(pos, dtype=np.float32)
        nrm_f = np.asarray(nrm, dtype=np.float32)
        idx_u = np.asarray(idx, dtype=np.uint32) + np.uint32(offset)
        pos_list.append(pos_f)
        nrm_list.append(nrm_f)
        idx_list.append(idx_u)
        offset += len(pos_f)
    if not pos_list:
        return MeshData(
            positions=np.zeros((0, 3), dtype=np.float32),
            normals=np.zeros((0, 3), dtype=np.float32),
            indices=np.zeros((0,), dtype=np.uint32),
            material_tag=material_tag,
        )
    return MeshData(
        positions=np.concatenate(pos_list, axis=0),
        normals=np.concatenate(nrm_list, axis=0),
        indices=np.concatenate(idx_list, axis=0),
        material_tag=material_tag,
    )


def _signed_pow(arr: np.ndarray, exp: float) -> np.ndarray:
    return np.sign(arr) * (np.abs(arr) ** exp)


def _closed_grid_to_mesh(
    ring_positions: np.ndarray,
    start_pole: np.ndarray,
    end_pole: np.ndarray,
    start_normal: np.ndarray | None = None,
    end_normal: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a watertight closed manifold mesh from interior rings + 2 poles.

    ring_positions: shape (R, S, 3), where R >= 1 is ring count from start_pole
    toward end_pole, and S >= 3 is angular sector count.
    Winding assumes (dP/dring x dP/dsector) points outward.
    """
    R, S, _ = ring_positions.shape
    verts = np.vstack([
        start_pole.reshape(1, 3),
        ring_positions.reshape(R * S, 3),
        end_pole.reshape(1, 3),
    ]).astype(np.float32)

    idx_start = 0
    idx_end = 1 + R * S

    tris: list[tuple[int, int, int]] = []
    # Cap at start pole: (pole, ring0[j], ring0[j+1])
    for j in range(S):
        jn = (j + 1) % S
        tris.append((idx_start, 1 + j, 1 + jn))

    # Interior quads: (v00, v10, v11) and (v00, v11, v01)
    for i in range(R - 1):
        row0 = 1 + i * S
        row1 = 1 + (i + 1) * S
        for j in range(S):
            jn = (j + 1) % S
            v00 = row0 + j
            v01 = row0 + jn
            v10 = row1 + j
            v11 = row1 + jn
            tris.append((v00, v10, v11))
            tris.append((v00, v11, v01))

    # Cap at end pole: (ring_last[j], pole, ring_last[j+1])
    last_row = 1 + (R - 1) * S
    for j in range(S):
        jn = (j + 1) % S
        tris.append((last_row + j, idx_end, last_row + jn))

    indices = np.asarray(tris, dtype=np.uint32).reshape(-1)
    normals = _compute_smooth_normals(verts, indices)
    if start_normal is not None:
        n = np.asarray(start_normal, dtype=np.float32)
        normals[idx_start] = n / max(float(np.linalg.norm(n)), 1e-8)
    if end_normal is not None:
        n = np.asarray(end_normal, dtype=np.float32)
        normals[idx_end] = n / max(float(np.linalg.norm(n)), 1e-8)
    return verts, normals, indices


def _compute_bishop_frames(points: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute parallel-transport (Bishop) frames (T, N, B) along a 3D polyline.

    Guarantees right-handed orthonormal frames with N x B = T and zero sudden twist.
    """
    pts = np.asarray(points, dtype=np.float64)
    n_pts = len(pts)
    tangents = np.zeros((n_pts, 3), dtype=np.float64)
    if n_pts == 2:
        d = pts[1] - pts[0]
        tangents[:] = d
    else:
        tangents[0] = pts[1] - pts[0]
        tangents[-1] = pts[-1] - pts[-2]
        tangents[1:-1] = pts[2:] - pts[:-2]
    tangents = _normalize_rows(tangents, fallback=(0.0, 1.0, 0.0))

    normals = np.zeros((n_pts, 3), dtype=np.float64)
    binormals = np.zeros((n_pts, 3), dtype=np.float64)

    t0 = tangents[0]
    ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(t0, ref))) > 0.9:
        ref = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    n0 = np.cross(ref, t0)
    n0 /= max(float(np.linalg.norm(n0)), 1e-12)
    b0 = np.cross(t0, n0)
    b0 /= max(float(np.linalg.norm(b0)), 1e-12)
    normals[0] = n0
    binormals[0] = b0

    # Precompute all step rotation axes/angles in one vectorized pass
    t_prev_arr = tangents[:-1]
    t_curr_arr = tangents[1:]
    v_arr = np.cross(t_prev_arr, t_curr_arr)
    sin_arr = np.linalg.norm(v_arr, axis=1)
    cos_arr = np.clip(np.einsum("ij,ij->i", t_prev_arr, t_curr_arr), -1.0, 1.0)

    # Scalar 3-float propagation avoids per-step NumPy dispatch overhead (~30x faster)
    nx, ny, nz = float(n0[0]), float(n0[1]), float(n0[2])
    t_list = tangents.tolist()
    v_list = v_arr.tolist()
    sin_list = sin_arr.tolist()
    cos_list = cos_arr.tolist()
    n_out = [(nx, ny, nz)]

    for i in range(n_pts - 1):
        sa = sin_list[i]
        ca = cos_list[i]
        tx, ty, tz = t_list[i + 1]
        if sa > 1e-8:
            inv_sa = 1.0 / sa
            vx, vy, vz = v_list[i]
            ax, ay, az = vx * inv_sa, vy * inv_sa, vz * inv_sa
            # Rodrigues rotation with exact cos_a and sin_a (since ||axis||=1, angle in [0, pi])
            one_m_ca = 1.0 - ca
            adn = ax * nx + ay * ny + az * nz
            cx = ay * nz - az * ny
            cy = az * nx - ax * nz
            cz = ax * ny - ay * nx
            nx = nx * ca + cx * sa + ax * (adn * one_m_ca)
            ny = ny * ca + cy * sa + ay * (adn * one_m_ca)
            nz = nz * ca + cz * sa + az * (adn * one_m_ca)
        # Re-orthogonalize against T[i+1]
        d = nx * tx + ny * ty + nz * tz
        nx -= d * tx
        ny -= d * ty
        nz -= d * tz
        inv_l = math.sqrt(nx * nx + ny * ny + nz * nz)
        if inv_l < 1e-8:
            if abs(ty) < 0.9:
                nx, ny, nz = tz, 0.0, -tx
            else:
                nx, ny, nz = 0.0, -tz, ty
            inv_l = math.sqrt(nx * nx + ny * ny + nz * nz)
        inv_l = 1.0 / max(inv_l, 1e-12)
        nx *= inv_l
        ny *= inv_l
        nz *= inv_l
        n_out.append((nx, ny, nz))

    normals = np.asarray(n_out, dtype=np.float64)
    binormals = _normalize_rows(np.cross(tangents, normals), fallback=(0.0, 0.0, 1.0))
    return tangents, normals, binormals


def _build_swept_profile(
    spine: np.ndarray,
    profile_xy: np.ndarray,
    scales_xy: np.ndarray,
    frames: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
    dome_start: bool = False,
    dome_end: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sweep a 2D CCW closed profile (S, 2) along a 3D spine (K, 3).

    scales_xy: shape (K, 2) giving (scale_N, scale_B) per spine station.
    If dome_start/dome_end is True, adds smooth hemispherical tip rings instead of flat caps.
    """
    pts = np.asarray(spine, dtype=np.float64)
    prof = np.asarray(profile_xy, dtype=np.float64)
    scales = np.asarray(scales_xy, dtype=np.float64)
    if frames is None:
        T, N, B = _compute_bishop_frames(pts)
    else:
        T, N, B = frames

    K = len(pts)
    S = len(prof)

    # Vectorized ring construction for main spine
    main_rings = (
        pts[:, None, :]
        + (prof[None, :, 0] * scales[:, 0:1])[:, :, None] * N[:, None, :]
        + (prof[None, :, 1] * scales[:, 1:2])[:, :, None] * B[:, None, :]
    )  # (K, S, 3)

    ring_blocks: list[np.ndarray] = []
    if dome_start:
        r_avg = 0.5 * (scales[0, 0] + scales[0, 1])
        angs = np.array([0.18, 0.52, 0.82], dtype=np.float64) * (0.5 * math.pi)
        ca = np.cos(angs)
        sa = np.sin(angs)
        centers = pts[0:1] - ca[:, None] * r_avg * T[0:1]
        d_rings = (
            centers[:, None, :]
            + (sa[:, None] * prof[None, :, 0] * scales[0, 0])[:, :, None] * N[0:1, None, :]
            + (sa[:, None] * prof[None, :, 1] * scales[0, 1])[:, :, None] * B[0:1, None, :]
        )
        ring_blocks.append(d_rings)

    ring_blocks.append(main_rings)

    if dome_end:
        r_avg = 0.5 * (scales[-1, 0] + scales[-1, 1])
        angs = np.array([0.82, 0.52, 0.18], dtype=np.float64) * (0.5 * math.pi)
        ca = np.cos(angs)
        sa = np.sin(angs)
        centers = pts[-1:] + ca[:, None] * r_avg * T[-1:]
        d_rings = (
            centers[:, None, :]
            + (sa[:, None] * prof[None, :, 0] * scales[-1, 0])[:, :, None] * N[-1:, None, :]
            + (sa[:, None] * prof[None, :, 1] * scales[-1, 1])[:, :, None] * B[-1:, None, :]
        )
        ring_blocks.append(d_rings)

    rings = np.concatenate(ring_blocks, axis=0)  # (R, S, 3)
    R = rings.shape[0]

    # Vectorized side wall indices: (v00, v01, v11) and (v00, v11, v10)
    side_verts = rings.reshape(R * S, 3).astype(np.float32)
    i_idx = np.arange(R - 1, dtype=np.uint32)[:, None]
    j_idx = np.arange(S, dtype=np.uint32)[None, :]
    jn_idx = (j_idx + np.uint32(1)) % np.uint32(S)
    r0 = i_idx * np.uint32(S)
    r1 = (i_idx + np.uint32(1)) * np.uint32(S)
    v00 = r0 + j_idx
    v01 = r0 + jn_idx
    v10 = r1 + j_idx
    v11 = r1 + jn_idx
    side_tris_arr = np.empty((R - 1, S, 2, 3), dtype=np.uint32)
    side_tris_arr[:, :, 0, 0] = v00
    side_tris_arr[:, :, 0, 1] = v01
    side_tris_arr[:, :, 0, 2] = v11
    side_tris_arr[:, :, 1, 0] = v00
    side_tris_arr[:, :, 1, 1] = v11
    side_tris_arr[:, :, 1, 2] = v10
    side_idx = side_tris_arr.reshape(-1)

    j_vec = np.arange(S, dtype=np.uint32)
    jn_vec = (j_vec + np.uint32(1)) % np.uint32(S)

    parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    if dome_start and dome_end:
        r_start = 0.5 * (scales[0, 0] + scales[0, 1])
        r_end = 0.5 * (scales[-1, 0] + scales[-1, 1])
        p_start = (pts[0] - T[0] * r_start).astype(np.float32)
        p_end = (pts[-1] + T[-1] * r_end).astype(np.float32)
        verts = np.vstack([p_start.reshape(1, 3), side_verts, p_end.reshape(1, 3)])
        idx_s = np.uint32(0)
        idx_e = np.uint32(1 + R * S)
        start_cap = np.stack([np.full(S, idx_s, np.uint32), np.uint32(1) + jn_vec, np.uint32(1) + j_vec], axis=-1).reshape(-1)
        last_r = np.uint32(1 + (R - 1) * S)
        end_cap = np.stack([np.full(S, idx_e, np.uint32), last_r + j_vec, last_r + jn_vec], axis=-1).reshape(-1)
        idx_arr = np.concatenate([start_cap, side_idx + np.uint32(1), end_cap])
        nrm_arr = _compute_smooth_normals(verts, idx_arr)
        nrm_arr[0] = (-T[0]).astype(np.float32)
        nrm_arr[int(idx_e)] = T[-1].astype(np.float32)
        return verts, nrm_arr, idx_arr

    side_nrm = _compute_smooth_normals(side_verts, side_idx)
    parts.append((side_verts, side_nrm, side_idx))

    if dome_start:
        r_start = 0.5 * (scales[0, 0] + scales[0, 1])
        p_start = (pts[0] - T[0] * r_start).astype(np.float32)
        cap_v = np.vstack([p_start.reshape(1, 3), rings[0].astype(np.float32)])
        cap_i = np.stack([np.zeros(S, np.uint32), np.uint32(1) + jn_vec, np.uint32(1) + j_vec], axis=-1).reshape(-1)
        cap_n = _compute_smooth_normals(cap_v, cap_i)
        cap_n[0] = (-T[0]).astype(np.float32)
        parts.append((cap_v, cap_n, cap_i))
    elif cap_start:
        cap_v = np.vstack([pts[0].reshape(1, 3), rings[0]]).astype(np.float32)
        cap_n = np.repeat((-T[0]).astype(np.float32).reshape(1, 3), S + 1, axis=0)
        cap_i = np.stack([np.zeros(S, np.uint32), np.uint32(1) + jn_vec, np.uint32(1) + j_vec], axis=-1).reshape(-1)
        parts.append((cap_v, cap_n, cap_i))

    if dome_end:
        r_end = 0.5 * (scales[-1, 0] + scales[-1, 1])
        p_end = (pts[-1] + T[-1] * r_end).astype(np.float32)
        cap_v = np.vstack([p_end.reshape(1, 3), rings[-1].astype(np.float32)])
        cap_i = np.stack([np.zeros(S, np.uint32), np.uint32(1) + j_vec, np.uint32(1) + jn_vec], axis=-1).reshape(-1)
        cap_n = _compute_smooth_normals(cap_v, cap_i)
        cap_n[0] = T[-1].astype(np.float32)
        parts.append((cap_v, cap_n, cap_i))
    elif cap_end:
        cap_v = np.vstack([pts[-1].reshape(1, 3), rings[-1]]).astype(np.float32)
        cap_n = np.repeat(T[-1].astype(np.float32).reshape(1, 3), S + 1, axis=0)
        cap_i = np.stack([np.zeros(S, np.uint32), np.uint32(1) + j_vec, np.uint32(1) + jn_vec], axis=-1).reshape(-1)
        parts.append((cap_v, cap_n, cap_i))

    merged = _merge_parts(parts, "")
    return merged.positions, merged.normals, merged.indices


def _circle_profile(sectors: int) -> np.ndarray:
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    return np.stack([np.cos(angles), np.sin(angles)], axis=-1)


def _squircle_profile(sectors: int, power: float = 3.2) -> np.ndarray:
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    c = np.cos(angles)
    s = np.sin(angles)
    exp = 2.0 / power
    return np.stack([_signed_pow(c, exp), _signed_pow(s, exp)], axis=-1)


def _build_beveled_cylinder(
    center_xz: tuple[float, float],
    y_bot: float,
    y_top: float,
    r_bot: float,
    r_top: float | None = None,
    bevel: float = 0.002,
    sectors: int = 28,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vertical cylinder along +Y with softly beveled top and bottom rims."""
    if r_top is None:
        r_top = r_bot
    cx, cz = center_xz
    h = y_top - y_bot
    b = min(bevel, h * 0.25, min(r_bot, r_top) * 0.35)

    # Profile points (radius, y) from top pole toward bottom pole
    prof_ry = [
        (r_top - b, y_top),
        (r_top - b * 0.29, y_top - b * 0.29),
        (r_top, y_top - b),
        (r_bot, y_bot + b),
        (r_bot - b * 0.29, y_bot + b * 0.29),
        (r_bot - b, y_bot),
    ]
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    # Use (cos(a), -sin(a)) in XZ so +a is CCW viewed from +Y
    ca = np.cos(angles)
    sa = -np.sin(angles)

    rings = np.zeros((len(prof_ry), sectors, 3), dtype=np.float64)
    for idx, (rad, yy) in enumerate(prof_ry):
        rings[idx, :, 0] = cx + rad * ca
        rings[idx, :, 1] = yy
        rings[idx, :, 2] = cz + rad * sa

    top_pole = np.array([cx, y_top, cz], dtype=np.float64)
    bot_pole = np.array([cx, y_bot, cz], dtype=np.float64)
    return _closed_grid_to_mesh(
        rings,
        top_pole,
        bot_pole,
        start_normal=np.array([0.0, 1.0, 0.0], dtype=np.float32),
        end_normal=np.array([0.0, -1.0, 0.0], dtype=np.float32),
    )


def _build_oriented_wheel(
    center: np.ndarray,
    axle_dir: np.ndarray,
    radius: float,
    width: float,
    sectors: int = 24,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a beveled disc wheel centered at `center` with rotation axis `axle_dir`."""
    axis = np.asarray(axle_dir, dtype=np.float64)
    axis /= max(float(np.linalg.norm(axis)), 1e-12)
    ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(axis, ref))) > 0.9:
        ref = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    u_vec = np.cross(ref, axis)
    u_vec /= max(float(np.linalg.norm(u_vec)), 1e-12)
    v_vec = np.cross(axis, u_vec)
    # Check: u_vec x v_vec = axis

    hw = 0.5 * width
    bev = min(0.0022, hw * 0.45, radius * 0.15)
    # Profile (radial, axial) from +axis pole to -axis pole
    prof_ra = [
        (radius * 0.45, hw),
        (radius - bev, hw),
        (radius - bev * 0.25, hw - bev * 0.25),
        (radius, hw - bev),
        (radius, -(hw - bev)),
        (radius - bev * 0.25, -(hw - bev * 0.25)),
        (radius - bev, -hw),
        (radius * 0.45, -hw),
    ]
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    # At +axis pole, (dP/dring) points radially outward and (dP/dsector) points CCW
    # around +axis so (dP/dring x dP/dsector) = +axis -> use cos(a)*u + sin(a)*v.
    ca = np.cos(angles)
    sa = np.sin(angles)

    rings = np.zeros((len(prof_ra), sectors, 3), dtype=np.float64)
    for idx, (rad, ax) in enumerate(prof_ra):
        rings[idx] = (
            center[None, :]
            + ax * axis[None, :]
            + (rad * ca)[:, None] * u_vec[None, :]
            + (rad * sa)[:, None] * v_vec[None, :]
        )

    start_pole = center + hw * axis
    end_pole = center - hw * axis
    return _closed_grid_to_mesh(
        rings,
        start_pole,
        end_pole,
        start_normal=axis.astype(np.float32),
        end_normal=(-axis).astype(np.float32),
    )


def _eval_cubic_bezier(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray, n: int) -> np.ndarray:
    t = np.linspace(0.0, 1.0, n)[:, None]
    mt = 1.0 - t
    return (mt ** 3) * p0 + 3.0 * (mt ** 2) * t * p1 + 3.0 * mt * (t ** 2) * p2 + (t ** 3) * p3


# ---------------------------------------------------------------------------
# Deliverable 1: Modern Minimalist Office Chair
# ---------------------------------------------------------------------------


def _build_seat_cushion() -> MeshData:
    """Curved, softly beveled upholstered seat cushion with waterfall front edge.

    Exact dimensions:
    - Top surface at Y = 0.475m, bottom at Y = 0.417m (thickness 0.058m)
    - Width 0.46m (X in [-0.23, +0.23]), depth 0.44m (Z in [-0.14, +0.30])
    """
    sectors = 64
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    # (cos a, -sin a) runs CCW viewed from +Y
    cu = np.cos(angles)
    su = -np.sin(angles)
    # Superellipse planform (soft rounded rectangle)
    p_plan = 4.4
    sx = _signed_pow(cu, 2.0 / p_plan)
    sz = _signed_pow(su, 2.0 / p_plan)

    # Vertical cross-section profile (r_frac, y_norm in [-1, 1]) from top pole to bottom pole
    # Smoothly flat top support zone, softly rounded pillow edge, sleek tapered underside pan.
    prof_ry: list[tuple[float, float]] = [
        (0.28, 1.000),
        (0.56, 1.000),
        (0.76, 0.996),
        (0.84, 0.978),
        (0.90, 0.930),
        (0.95, 0.820),
        (0.985, 0.620),
        (1.000, 0.340),
        (0.995, 0.040),
        (0.965, -0.260),
        (0.915, -0.560),
        (0.845, -0.820),
        (0.770, -0.955),
        (0.680, -0.995),
        (0.460, -1.000),
        (0.220, -1.000),
    ]

    half_x = 0.230
    center_z = 0.080
    half_z = 0.220  # Z in [-0.14, +0.30]
    y_bot_base = 0.417
    y_top_base = 0.475

    # Subtle ergonomic rear taper (rear edge slightly sleeker, front/mid full 0.46m)
    rear_taper = 1.0 - 0.045 * np.maximum(0.0, -sz)

    rings = np.zeros((len(prof_ry), sectors, 3), dtype=np.float64)
    for idx, (r_frac, y_norm) in enumerate(prof_ry):
        x = r_frac * sx * half_x * rear_taper
        z = center_z + r_frac * sz * half_z

        # Gentle waterfall front edge curve for Z in [0.17, 0.30]
        t_wf = np.clip((z - 0.17) / (0.30 - 0.17), 0.0, 1.0)
        waterfall_droop = 0.022 * (t_wf ** 2.15)
        y_top_local = y_top_base - waterfall_droop
        y_bot_local = y_bot_base

        y_mid = 0.5 * (y_top_local + y_bot_local)
        y_half = 0.5 * (y_top_local - y_bot_local)
        y = y_mid + y_norm * y_half

        rings[idx, :, 0] = x
        rings[idx, :, 1] = y
        rings[idx, :, 2] = z

    top_pole = np.array([0.0, y_top_base, center_z], dtype=np.float64)
    bot_pole = np.array([0.0, y_bot_base, center_z], dtype=np.float64)
    pos, nrm, idx = _closed_grid_to_mesh(
        rings,
        top_pole,
        bot_pole,
        start_normal=np.array([0.0, 1.0, 0.0], dtype=np.float32),
        end_normal=np.array([0.0, -1.0, 0.0], dtype=np.float32),
    )
    return MeshData(positions=pos, normals=nrm, indices=idx, material_tag="chair_fabric")


def _build_backrest_shell(
    y_min: float,
    y_max: float,
    w_bot: float,
    w_top: float,
    z_offset: float,
    half_thick: float,
    material_tag: str,
) -> MeshData:
    """Build a contoured ergonomic backrest pillow shell (fabric pad or rear frame).

    Spans Y in [y_min, y_max], width tapering smoothly from w_bot to w_top,
    with subtle forward lumbar curve around Y = 0.66m and gentle lateral cradle.
    """
    sectors = 56
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    # CCW in XY plane when viewed from +Z: (cos a, sin a)
    cu = np.cos(angles)
    su = np.sin(angles)
    p_plan = 4.0
    sa = _signed_pow(cu, 2.0 / p_plan)  # [-1, 1] left-right
    sb = _signed_pow(su, 2.0 / p_plan)  # [-1, 1] bottom-top

    # Profile (r_frac, w_norm in [-1, 1]) from front pole (+Z) to rear pole (-Z)
    prof_rw: list[tuple[float, float]] = [
        (0.28, 1.000),
        (0.58, 0.995),
        (0.78, 0.960),
        (0.89, 0.850),
        (0.96, 0.620),
        (0.995, 0.250),
        (1.000, 0.000),
        (0.995, -0.250),
        (0.96, -0.620),
        (0.89, -0.850),
        (0.78, -0.960),
        (0.58, -0.995),
        (0.28, -1.000),
    ]

    def eval_surface(a_vals: np.ndarray, b01: np.ndarray, w_vals: np.ndarray) -> np.ndarray:
        y = y_min + (y_max - y_min) * b01
        # Smooth Hermite taper from w_bot at bottom to w_top at top
        t_s = b01 * b01 * (3.0 - 2.0 * b01)
        half_w = 0.5 * (w_bot + (w_top - w_bot) * t_s)
        x = a_vals * half_w

        # Ergonomic S-curve: subtle forward lumbar swell around Y = 0.66m (b ≈ 0.292)
        b_lumbar = (0.66 - y_min) / max(y_max - y_min, 1e-6)
        lumbar_bump = 0.0115 * np.exp(-(((b01 - b_lumbar) / 0.27) ** 2))
        z_spine = -0.1565 - 0.0095 * b01 + lumbar_bump

        # Gentle lateral cradle facing +Z, flatter near upper shoulders
        dz_cradle = 0.0075 * (a_vals ** 2) * (1.0 - 0.45 * b01)
        z = z_spine + dz_cradle + z_offset + w_vals * half_thick
        return np.stack([x, y, z], axis=-1)

    rings = np.zeros((len(prof_rw), sectors, 3), dtype=np.float64)
    for idx, (r_frac, w_norm) in enumerate(prof_rw):
        a_v = r_frac * sa
        b01 = 0.5 + 0.5 * (r_frac * sb)
        w_v = np.full(sectors, w_norm, dtype=np.float64)
        rings[idx] = eval_surface(a_v, b01, w_v)

    front_pole = eval_surface(
        np.array([0.0]), np.array([0.5]), np.array([1.0])
    )[0]
    rear_pole = eval_surface(
        np.array([0.0]), np.array([0.5]), np.array([-1.0])
    )[0]

    pos, nrm, idx = _closed_grid_to_mesh(rings, front_pole, rear_pole)
    return MeshData(positions=pos, normals=nrm, indices=idx, material_tag=material_tag)


def _build_tilt_hub() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sculpted aluminum under-seat tilt mechanism hub beneath Y = 0.417..0.365 at Z = 0.04."""
    sectors = 36
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    cu = np.cos(angles)
    su = -np.sin(angles)
    sx = _signed_pow(cu, 2.0 / 3.8)
    sz = _signed_pow(su, 2.0 / 3.8)

    # Tapered sculptural housing from seat pan underside down to column collar
    # (rx, rz, y)
    levels = [
        (0.068, 0.088, 0.417),
        (0.082, 0.102, 0.413),
        (0.084, 0.104, 0.398),
        (0.072, 0.088, 0.376),
        (0.056, 0.068, 0.367),
        (0.044, 0.052, 0.365),
    ]
    cz = 0.040
    rings = np.zeros((len(levels), sectors, 3), dtype=np.float64)
    for i, (rx, rz, yy) in enumerate(levels):
        rings[i, :, 0] = rx * sx
        rings[i, :, 1] = yy
        rings[i, :, 2] = cz + rz * sz

    top_pole = np.array([0.0, 0.417, cz], dtype=np.float64)
    bot_pole = np.array([0.0, 0.365, cz], dtype=np.float64)
    hub_body = _closed_grid_to_mesh(
        rings,
        top_pole,
        bot_pole,
        start_normal=np.array([0.0, 1.0, 0.0], dtype=np.float32),
        end_normal=np.array([0.0, -1.0, 0.0], dtype=np.float32),
    )

    # Cylindrical transition collar into pneumatic column
    collar = _build_beveled_cylinder(
        center_xz=(0.0, cz),
        y_bot=0.352,
        y_top=0.372,
        r_bot=0.029,
        r_top=0.036,
        bevel=0.0025,
        sectors=28,
    )
    merged = _merge_parts([hub_body, collar], "")
    return merged.positions, merged.normals, merged.indices


def _build_backrest_spine_bar() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sculpted ergonomic aluminum backrest spine sweeping from hub to rear backrest frame."""
    # Two-segment smooth cubic Bezier curve in the YZ plane (X = 0)
    # Segment 1: Under-seat hub (Z=0.03, Y=0.388) -> rear elbow (Z=-0.190, Y=0.500)
    seg1 = _eval_cubic_bezier(
        np.array([0.0, 0.388, 0.030]),
        np.array([0.0, 0.382, -0.100]),
        np.array([0.0, 0.390, -0.192]),
        np.array([0.0, 0.500, -0.190]),
        n=16,
    )
    # Segment 2: Rear elbow (Z=-0.190, Y=0.500) -> flush lumbar rear frame mount (Z=-0.168, Y=0.800)
    seg2 = _eval_cubic_bezier(
        np.array([0.0, 0.500, -0.190]),
        np.array([0.0, 0.590, -0.184]),
        np.array([0.0, 0.680, -0.165]),
        np.array([0.0, 0.800, -0.171]),
        n=16,
    )
    spine = np.vstack([seg1, seg2[1:]])  # 31 stations

    # Explicit stable frames: N along +X (width), B = T x N (thickness in YZ plane)
    # Check: we want N x B = T. With N = (+1, 0, 0), B = cross(T, N) gives N x B = T!
    K = len(spine)
    T = np.zeros((K, 3), dtype=np.float64)
    T[0] = spine[1] - spine[0]
    T[-1] = spine[-1] - spine[-2]
    T[1:-1] = spine[2:] - spine[:-2]
    T = _normalize_rows(T)
    N = np.tile(np.array([[1.0, 0.0, 0.0]], dtype=np.float64), (K, 1))
    B = _normalize_rows(np.cross(T, N))

    # Taper width smoothly from 0.062m at hub to 0.036m at upper lumbar,
    # and thickness from 0.022m down to 0.011m so it blends cleanly into the rear shell
    u = np.linspace(0.0, 1.0, K)
    half_w = 0.031 * (1.0 - 0.42 * (u ** 1.15))
    half_t = 0.011 * (1.0 - 0.48 * (u ** 1.25))
    scales = np.stack([half_w, half_t], axis=-1)
    prof = _squircle_profile(sectors=20, power=3.6)

    return _build_swept_profile(
        spine,
        prof,
        scales,
        frames=(T, N, B),
        cap_start=True,
        cap_end=False,
        dome_start=False,
        dome_end=True,
    )


def _build_column_and_five_star_base() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pneumatic center column + 5-star gracefully arched tapered aluminum base."""
    cz = 0.040
    parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []

    # Upper pneumatic piston (chrome/brushed aluminum)
    parts.append(
        _build_beveled_cylinder(
            center_xz=(0.0, cz),
            y_bot=0.240,
            y_top=0.380,
            r_bot=0.0185,
            r_top=0.0185,
            bevel=0.002,
            sectors=28,
        )
    )
    # Main pneumatic outer column (Y = 0.11..0.26, radius 0.024m)
    parts.append(
        _build_beveled_cylinder(
            center_xz=(0.0, cz),
            y_bot=0.106,
            y_top=0.258,
            r_bot=0.024,
            r_top=0.024,
            bevel=0.0025,
            sectors=32,
        )
    )
    # Central 5-star hub collar
    parts.append(
        _build_beveled_cylinder(
            center_xz=(0.0, cz),
            y_bot=0.095,
            y_top=0.140,
            r_bot=0.035,
            r_top=0.031,
            bevel=0.004,
            sectors=32,
        )
    )

    # 5 gracefully arched tapered legs radiating to R = 0.29m at Y = 0.055m.
    # Angles relative to +Z: 180° (straight back), ±108°, ±36° (front legs wide of heels)
    leg_angles_deg = (180.0, 108.0, 36.0, -36.0, -108.0)
    leg_prof = _squircle_profile(sectors=18, power=3.2)

    for deg in leg_angles_deg:
        rad = math.radians(deg)
        dx = math.sin(rad)
        dz = math.cos(rad)
        r_dir = np.array([dx, 0.0, dz], dtype=np.float64)
        # Tangent perpendicular to leg in XZ plane
        side_dir = np.array([dz, 0.0, -dx], dtype=np.float64)

        origin = np.array([0.0, 0.0, cz], dtype=np.float64)
        p0 = origin + r_dir * 0.022 + np.array([0.0, 0.118, 0.0])
        p1 = origin + r_dir * 0.105 + np.array([0.0, 0.110, 0.0])
        p2 = origin + r_dir * 0.215 + np.array([0.0, 0.072, 0.0])
        p3 = origin + r_dir * 0.290 + np.array([0.0, 0.055, 0.0])
        spine = _eval_cubic_bezier(p0, p1, p2, p3, n=16)

        K = len(spine)
        T = np.zeros((K, 3), dtype=np.float64)
        T[0] = spine[1] - spine[0]
        T[-1] = spine[-1] - spine[-2]
        T[1:-1] = spine[2:] - spine[:-2]
        T = _normalize_rows(T)
        # N along horizontal side_dir, B = T x N (points generally upward/perpendicular)
        N = np.tile(side_dir.reshape(1, 3), (K, 1))
        B = _normalize_rows(np.cross(T, N))

        u = np.linspace(0.0, 1.0, K)
        half_w = 0.0175 * (1.0 - 0.36 * u)
        half_h = 0.0145 * (1.0 - 0.38 * u)
        scales = np.stack([half_w, half_h], axis=-1)

        parts.append(
            _build_swept_profile(
                spine,
                leg_prof,
                scales,
                frames=(T, N, B),
                cap_start=True,
                cap_end=False,
                dome_start=False,
                dome_end=True,
            )
        )

        # Sleek vertical caster socket collar at leg tip
        tip_x = dx * 0.290
        tip_z = cz + dz * 0.290
        parts.append(
            _build_beveled_cylinder(
                center_xz=(tip_x, tip_z),
                y_bot=0.046,
                y_top=0.066,
                r_bot=0.0125,
                r_top=0.0135,
                bevel=0.002,
                sectors=20,
            )
        )

    merged = _merge_parts(parts, "")
    return merged.positions, merged.normals, merged.indices


def _build_five_dual_casters() -> MeshData:
    """5 sleek dual-wheel dark casters resting squarely on Y = 0.0."""
    cz = 0.040
    leg_angles_deg = (180.0, 108.0, 36.0, -36.0, -108.0)
    wheel_r = 0.0235  # wheel center at Y = 0.0235 -> bottom at exact Y = 0.0000
    wheel_w = 0.0095
    wheel_offset = 0.0115

    parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    for deg in leg_angles_deg:
        rad = math.radians(deg)
        dx = math.sin(rad)
        dz = math.cos(rad)
        tip_x = dx * 0.290
        tip_z = cz + dz * 0.290

        # Vertical swivel stem from leg socket down to caster housing
        parts.append(
            _build_beveled_cylinder(
                center_xz=(tip_x, tip_z),
                y_bot=0.036,
                y_top=0.050,
                r_bot=0.0065,
                r_top=0.0065,
                bevel=0.001,
                sectors=14,
            )
        )

        # Slight trailing offset for realistic office caster geometry
        trail = 0.008
        cx = tip_x + dx * trail
        cz_w = tip_z + dz * trail
        axle_dir = np.array([dz, 0.0, -dx], dtype=np.float64)
        wheel_center = np.array([cx, wheel_r, cz_w], dtype=np.float64)

        # Dual wheels
        for side in (-1.0, 1.0):
            parts.append(
                _build_oriented_wheel(
                    center=wheel_center + side * wheel_offset * axle_dir,
                    axle_dir=axle_dir,
                    radius=wheel_r,
                    width=wheel_w,
                    sectors=24,
                )
            )

        # Center axle hub connecting the two wheels
        parts.append(
            _build_oriented_wheel(
                center=wheel_center,
                axle_dir=axle_dir,
                radius=0.009,
                width=wheel_offset * 2.0,
                sectors=16,
            )
        )

        # Sleek caster top hood / fender cap
        parts.append(
            _build_beveled_cylinder(
                center_xz=(0.5 * (tip_x + cx), 0.5 * (tip_z + cz_w)),
                y_bot=0.032,
                y_top=0.044,
                r_bot=0.017,
                r_top=0.014,
                bevel=0.003,
                sectors=20,
            )
        )

    return _merge_parts(parts, "chair_caster")


def build_office_chair_meshes() -> list[MeshData]:
    """Build a sleek, modern minimalist armless ergonomic office chair.

    Returns MeshData list with material tags:
    - "chair_fabric": upholstered seat cushion (top at Y=0.475m) + lumbar backrest pad
    - "chair_frame": thin contoured rear backrest structural shell
    - "chair_metal": tilt hub, backrest spine bar, pneumatic column, 5-star base
    - "chair_caster": 5 dual-wheel casters resting squarely on Y = 0.0
    """
    seat = _build_seat_cushion()

    # Contoured ergonomic lumbar backrest: Y in [0.52, 1.00], width 0.42 -> 0.33m,
    # front pad safely behind Z = -0.135m to prevent torso clipping.
    back_pad = _build_backrest_shell(
        y_min=0.520,
        y_max=1.000,
        w_bot=0.420,
        w_top=0.330,
        z_offset=0.000,
        half_thick=0.0075,
        material_tag="chair_fabric",
    )
    back_frame = _build_backrest_shell(
        y_min=0.514,
        y_max=1.006,
        w_bot=0.432,
        w_top=0.342,
        z_offset=-0.0085,
        half_thick=0.0055,
        material_tag="chair_frame",
    )

    metal = _merge_parts(
        [
            _build_tilt_hub(),
            _build_backrest_spine_bar(),
            _build_column_and_five_star_base(),
        ],
        material_tag="chair_metal",
    )
    casters = _build_five_dual_casters()

    return [seat, back_pad, back_frame, metal, casters]


# ---------------------------------------------------------------------------
# Deliverable 2: Curved Studio Cyclorama & Subtle Ground Pad
# ---------------------------------------------------------------------------


def _build_cyclorama_backdrop() -> MeshData:
    """Smooth curved studio cyclorama: flat floor -> quarter-cylinder cove -> vertical wall."""
    x_min, x_max = -4.5, 4.5
    nx = 24
    xs = np.linspace(x_min, x_max, nx + 1, dtype=np.float64)

    # Profile (y, z, ny, nz) from front of floor -> cove -> top of wall
    z_front = 2.8
    z_cove_start = -1.1
    cove_r = 1.2
    y_wall_top = 3.2

    prof_pts: list[tuple[float, float, float, float]] = []

    # 1. Flat floor: Z from +2.8 to -1.1 at Y = 0.0, normal (0, +1, 0)
    n_floor = 12
    for z in np.linspace(z_front, z_cove_start, n_floor, endpoint=False):
        prof_pts.append((0.0, float(z), 0.0, 1.0))  # store (y, z, ny, nz) -> wait: ny=1, nz=0!

    # Fix order: let's store (y, z, ny, nz) explicitly and clearly
    prof_pts.clear()
    for z in np.linspace(z_front, z_cove_start, n_floor, endpoint=False):
        prof_pts.append((0.0, float(z), 1.0, 0.0))

    # 2. Quarter-cylinder cove: theta in [0, pi/2]
    # Z(theta) = z_cove_start - R * sin(theta), Y(theta) = R * (1 - cos(theta))
    # Analytical normal: (0, cos(theta), sin(theta))
    n_cove = 32
    for th in np.linspace(0.0, 0.5 * math.pi, n_cove, endpoint=False):
        y = cove_r * (1.0 - math.cos(th))
        z = z_cove_start - cove_r * math.sin(th)
        ny = math.cos(th)
        nz = math.sin(th)
        prof_pts.append((y, z, ny, nz))

    # 3. Vertical backdrop wall: Y from cove_r (1.2) to 3.2 at Z = -2.3, normal (0, 0, +1)
    n_wall = 12
    z_wall = z_cove_start - cove_r
    for y in np.linspace(cove_r, y_wall_top, n_wall + 1):
        prof_pts.append((float(y), z_wall, 0.0, 1.0))

    np_prof = len(prof_pts)
    n_cols = len(xs)

    positions = np.zeros((np_prof, n_cols, 3), dtype=np.float32)
    normals = np.zeros((np_prof, n_cols, 3), dtype=np.float32)
    for j, (py, pz, ny, nz) in enumerate(prof_pts):
        positions[j, :, 0] = xs
        positions[j, :, 1] = py
        positions[j, :, 2] = pz
        normals[j, :, 0] = 0.0
        normals[j, :, 1] = ny
        normals[j, :, 2] = nz

    # Winding check:
    # dP/dx = (+1, 0, 0), dP/dj = (0, +sin th, -cos th)
    # dP/dx x dP/dj = (0, +cos th, +sin th) = +N!
    # So (p(j, i), p(j, i+1), p(j+1, i+1)) and (p(j, i), p(j+1, i+1), p(j+1, i)) are CCW outward.
    tris: list[tuple[int, int, int]] = []
    for j in range(np_prof - 1):
        r0 = j * n_cols
        r1 = (j + 1) * n_cols
        for i in range(n_cols - 1):
            v00 = r0 + i
            v10 = r0 + i + 1
            v01 = r1 + i
            v11 = r1 + i + 1
            tris.append((v00, v10, v11))
            tris.append((v00, v11, v01))

    return MeshData(
        positions=positions.reshape(-1, 3),
        normals=normals.reshape(-1, 3),
        indices=np.asarray(tris, dtype=np.uint32).reshape(-1),
        material_tag="studio_floor",
    )


def _build_studio_pad() -> MeshData:
    """Subtle circular studio floor mat / ground disc at Y = 0.0015m, radius 0.72m."""
    cx, cz = 0.0, 0.14
    y_top = 0.0015
    y_bot = 0.0002  # sits cleanly above floor Y=0.0 to prevent z-fighting
    r_outer = 0.720
    r_inner = 0.710
    sectors = 72

    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    ca = np.cos(angles)
    sa = -np.sin(angles)  # CCW viewed from +Y

    # Concentric rings from center outward + softly chamfered outer rim down to floor
    prof_ry = [
        (0.35 * r_inner, y_top),
        (0.75 * r_inner, y_top),
        (r_inner, y_top),
        (r_inner + 0.004, y_top - 0.0002),
        (r_outer - 0.002, y_top - 0.0007),
        (r_outer, y_bot),
    ]
    rings = np.zeros((len(prof_ry), sectors, 3), dtype=np.float64)
    for idx, (rad, yy) in enumerate(prof_ry):
        rings[idx, :, 0] = cx + rad * ca
        rings[idx, :, 1] = yy
        rings[idx, :, 2] = cz + rad * sa

    # Open-bottom thin pad (no underside needed since it rests on opaque floor)
    verts = np.vstack([
        np.array([[cx, y_top, cz]], dtype=np.float64),
        rings.reshape(-1, 3),
    ]).astype(np.float32)

    tris: list[tuple[int, int, int]] = []
    # Center fan: (0, ring0[j], ring0[j+1]) -> outward normal +Y
    for j in range(sectors):
        jn = (j + 1) % sectors
        tris.append((0, 1 + j, 1 + jn))
    for i in range(len(prof_ry) - 1):
        r0 = 1 + i * sectors
        r1 = 1 + (i + 1) * sectors
        for j in range(sectors):
            jn = (j + 1) % sectors
            v00 = r0 + j
            v01 = r0 + jn
            v10 = r1 + j
            v11 = r1 + jn
            tris.append((v00, v10, v11))
            tris.append((v00, v11, v01))

    indices = np.asarray(tris, dtype=np.uint32).reshape(-1)
    normals = _compute_smooth_normals(verts, indices)
    # Keep flat top rings crisp +Y
    normals[0] = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    normals[1 : 1 + 2 * sectors] = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    return MeshData(positions=verts, normals=normals, indices=indices, material_tag="studio_pad")


def build_cyclorama_mesh() -> list[MeshData]:
    """Build the curved studio cyclorama backdrop and subtle circular ground pad."""
    return [_build_cyclorama_backdrop(), _build_studio_pad()]


# ---------------------------------------------------------------------------
# Deliverable 3: Dynamic 3D Motion Ribbon Builder (Bishop Frames + Arrowhead)
# ---------------------------------------------------------------------------


def _dedupe_points(points: Sequence[tuple[float, float, float]], eps: float = 1e-6) -> np.ndarray:
    arr = np.asarray(points, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 3 or len(arr) == 0:
        return np.zeros((0, 3), dtype=np.float64)
    finite_mask = np.all(np.isfinite(arr), axis=1)
    arr = arr[finite_mask]
    if len(arr) == 0:
        return arr
    kept = [arr[0]]
    for pt in arr[1:]:
        if float(np.linalg.norm(pt - kept[-1])) > eps:
            kept.append(pt)
    return np.asarray(kept, dtype=np.float64)


def _catmull_rom_resample(pts: np.ndarray, target_count: int) -> np.ndarray:
    """Smoothly resample a 3D polyline using centripetal Catmull-Rom interpolation."""
    n = len(pts)
    if n < 2:
        return pts
    if n == 2:
        t = np.linspace(0.0, 1.0, max(target_count, 8))[:, None]
        return pts[0:1] * (1.0 - t) + pts[1:2] * t

    # Pad ghost endpoints by linear reflection so start/end tangents stay clean
    p_ext = np.vstack([
        2.0 * pts[0] - pts[1],
        pts,
        2.0 * pts[-1] - pts[-2],
    ])

    # Vectorized evaluation across all spans using centripetal parameterization (alpha = 0.5)
    segs_per_span = max(4, int(math.ceil(target_count / max(n - 1, 1))))
    p0 = p_ext[:-3]  # (M, 3)
    p1 = p_ext[1:-2]
    p2 = p_ext[2:-1]
    p3 = p_ext[3:]
    d01 = np.maximum(np.linalg.norm(p1 - p0, axis=1), 1e-6) ** 0.5
    d12 = np.maximum(np.linalg.norm(p2 - p1, axis=1), 1e-6) ** 0.5
    d23 = np.maximum(np.linalg.norm(p3 - p2, axis=1), 1e-6) ** 0.5
    t0 = np.zeros_like(d01)
    t1 = d01
    t2 = t1 + d12
    t3 = t2 + d23

    s_frac = np.linspace(0.0, 1.0, segs_per_span, endpoint=False)[None, :]  # (1, S)
    u = t1[:, None] + s_frac * d12[:, None]  # (M, S)

    def _blend(ta: np.ndarray, tb: np.ndarray, pa: np.ndarray, pb: np.ndarray) -> np.ndarray:
        denom = (tb - ta)[:, None, None]
        w_a = (tb[:, None] - u)[:, :, None] / denom
        w_b = (u - ta[:, None])[:, :, None] / denom
        return w_a * pa + w_b * pb

    A1 = _blend(t0, t1, p0[:, None, :], p1[:, None, :])
    A2 = _blend(t1, t2, p1[:, None, :], p2[:, None, :])
    A3 = _blend(t2, t3, p2[:, None, :], p3[:, None, :])
    B1 = _blend(t0, t2, A1, A2)
    B2 = _blend(t1, t3, A2, A3)
    C = _blend(t1, t2, B1, B2)  # (M, S, 3)

    dense = np.vstack([C.reshape(-1, 3), pts[-1:]])
    seg_lens = np.linalg.norm(np.diff(dense, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total = float(cum[-1])
    if total < 1e-6:
        return pts
    sample_s = np.linspace(0.0, total, max(target_count, 16))
    out = np.empty((len(sample_s), 3), dtype=np.float64)
    out[:, 0] = np.interp(sample_s, cum, dense[:, 0])
    out[:, 1] = np.interp(sample_s, cum, dense[:, 1])
    out[:, 2] = np.interp(sample_s, cum, dense[:, 2])
    out[0] = pts[0]
    out[-1] = pts[-1]
    return out


def _truncate_polyline_from_end(pts: np.ndarray, trim_len: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Shorten a polyline by `trim_len` from its end, returning (trimmed_pts, end_tip, end_dir)."""
    seg_lens = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total = float(cum[-1])
    end_tip = pts[-1].copy()
    # Final tangent averaged over a tiny window near the end for clean arrowhead alignment
    lookback = min(total * 0.15, max(trim_len, 1e-4))
    s_back = max(0.0, total - lookback)
    p_back = np.array([np.interp(s_back, cum, pts[:, a]) for a in range(3)], dtype=np.float64)
    end_dir = end_tip - p_back
    ed_norm = float(np.linalg.norm(end_dir))
    if ed_norm < 1e-8:
        end_dir = pts[-1] - pts[-2]
        ed_norm = max(float(np.linalg.norm(end_dir)), 1e-8)
    end_dir /= ed_norm

    target_end = max(total * 0.15, total - trim_len)
    keep_mask = cum < target_end
    kept = pts[keep_mask]
    end_pt = np.array([np.interp(target_end, cum, pts[:, a]) for a in range(3)], dtype=np.float64)
    if len(kept) == 0:
        trimmed = np.vstack([pts[0], end_pt])
    elif float(np.linalg.norm(end_pt - kept[-1])) > 1e-6:
        trimmed = np.vstack([kept, end_pt])
    else:
        trimmed = kept
    if len(trimmed) < 2:
        trimmed = np.vstack([pts[0], end_pt])
    return trimmed, end_tip, end_dir


def _build_arrowhead_cone(
    base_center: np.ndarray,
    tip: np.ndarray,
    axis_dir: np.ndarray,
    base_radius: float,
    sectors: int = 18,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a sculpted 3D cone arrowhead aligned to `axis_dir`, ending cleanly at `tip`."""
    t_vec = axis_dir / max(float(np.linalg.norm(axis_dir)), 1e-12)
    ref = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    if abs(float(np.dot(t_vec, ref))) > 0.9:
        ref = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    n_vec = np.cross(ref, t_vec)
    n_vec /= max(float(np.linalg.norm(n_vec)), 1e-12)
    b_vec = np.cross(t_vec, n_vec)  # n_vec x b_vec = t_vec

    length = max(float(np.linalg.norm(tip - base_center)), 1e-5)
    angles = np.linspace(0.0, 2.0 * math.pi, sectors, endpoint=False)
    ca = np.cos(angles)
    sa = np.sin(angles)

    # Subtle chamfered lip at cone base + smooth conical taper to tiny rounded tip
    # Using a tiny tip ring prevents pinchy degenerate shading at the cone apex.
    tip_r = max(base_radius * 0.04, 0.0004)
    base_bevel = min(length * 0.08, base_radius * 0.25)

    # Side cone rings (base -> tip)
    ring_specs = [
        (0.0, base_radius * 0.90),
        (base_bevel, base_radius),
        (length * 0.55, base_radius * 0.46),
        (length * 0.94, tip_r * 1.8),
        (length, tip_r),
    ]
    R = len(ring_specs)
    rings = np.zeros((R, sectors, 3), dtype=np.float64)
    for i, (dist, rad) in enumerate(ring_specs):
        c_pt = base_center + t_vec * dist
        rings[i] = (
            c_pt[None, :]
            + (rad * ca)[:, None] * n_vec[None, :]
            + (rad * sa)[:, None] * b_vec[None, :]
        )

    # Cone side + apex cap (vectorized)
    cone_verts = np.vstack([rings.reshape(R * sectors, 3), tip.reshape(1, 3)]).astype(np.float32)
    i_idx = np.arange(R - 1, dtype=np.uint32)[:, None]
    j_idx = np.arange(sectors, dtype=np.uint32)[None, :]
    jn_idx = (j_idx + np.uint32(1)) % np.uint32(sectors)
    r0 = i_idx * np.uint32(sectors)
    r1 = (i_idx + np.uint32(1)) * np.uint32(sectors)
    side_t = np.empty((R - 1, sectors, 2, 3), dtype=np.uint32)
    side_t[:, :, 0, 0] = r0 + j_idx
    side_t[:, :, 0, 1] = r0 + jn_idx
    side_t[:, :, 0, 2] = r1 + jn_idx
    side_t[:, :, 1, 0] = r0 + j_idx
    side_t[:, :, 1, 1] = r1 + jn_idx
    side_t[:, :, 1, 2] = r1 + j_idx

    idx_tip = np.uint32(R * sectors)
    last_r = np.uint32((R - 1) * sectors)
    j_vec = np.arange(sectors, dtype=np.uint32)
    jn_vec = (j_vec + np.uint32(1)) % np.uint32(sectors)
    tip_t = np.stack([np.full(sectors, idx_tip, np.uint32), last_r + j_vec, last_r + jn_vec], axis=-1).reshape(-1)
    cone_idx = np.concatenate([side_t.reshape(-1), tip_t])
    cone_nrm = _compute_smooth_normals(cone_verts, cone_idx)
    cone_nrm[int(idx_tip)] = t_vec.astype(np.float32)

    # Flat rear base cap (split vertices for a crisp architectural edge)
    cap_verts = np.vstack([base_center.reshape(1, 3), rings[0]]).astype(np.float32)
    cap_nrm = np.repeat((-t_vec).astype(np.float32).reshape(1, 3), sectors + 1, axis=0)
    cap_idx = np.stack([np.zeros(sectors, np.uint32), np.uint32(1) + jn_vec, np.uint32(1) + j_vec], axis=-1).reshape(-1)

    merged = _merge_parts([(cone_verts, cone_nrm, cone_idx), (cap_verts, cap_nrm, cap_idx)], "")
    return merged.positions, merged.normals, merged.indices


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def build_ribbon_mesh(ribbon: RibbonSpec) -> MeshData | None:
    """Build a smooth tubular 3D motion ribbon using parallel-transport (Bishop) frames.

    Features:
    - Centripetal Catmull-Rom smoothing for coarse paths
    - Parallel-transport Bishop frames (zero Frenet twisting/pinching)
    - Smooth radius tapering at tail (0.25x -> 1.0x) and tip
    - Optional sculpted 3D cone arrowhead aligned to the final tangent
    """
    if ribbon is None or not getattr(ribbon, "points", None):
        return None
    raw_pts = _dedupe_points(ribbon.points)
    if len(raw_pts) < 2:
        return None

    seg_lens = np.linalg.norm(np.diff(raw_pts, axis=0), axis=1)
    total_len = float(np.sum(seg_lens))
    if total_len < 1e-5:
        return None

    base_r = max(float(getattr(ribbon, "radius", 0.010)), 1e-4)
    arrow_head = bool(getattr(ribbon, "arrow_head", True))
    kind = str(getattr(ribbon, "kind", "arc"))

    # Resample smoothly to high segment density
    target_samples = int(np.clip(round(total_len / 0.012), 20, 64))
    if len(raw_pts) >= 40:
        # Already densely sampled; lightly resample uniformly without altering shape
        cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
        s_grid = np.linspace(0.0, total_len, min(max(len(raw_pts), 32), 72))
        sampled = np.stack([np.interp(s_grid, cum, raw_pts[:, a]) for a in range(3)], axis=-1)
    else:
        sampled = _catmull_rom_resample(raw_pts, target_samples)

    sectors = 16
    prof = _circle_profile(sectors)
    parts: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []

    if arrow_head and total_len > base_r * 2.5:
        arrow_len = min(base_r * 4.2, total_len * 0.34)
        arrow_rad = base_r * 2.15
        # Let tube embed slightly into the cone base for a seamless watertight join
        tube_pts, end_tip, end_dir = _truncate_polyline_from_end(sampled, arrow_len * 0.85)
        cone_base = end_tip - end_dir * arrow_len

        K = len(tube_pts)
        u = np.linspace(0.0, 1.0, K)
        # Taper tail 0.25x -> 1.0x, slight taper 1.0x -> 0.88x into arrowhead collar
        tail_taper = 0.25 + 0.75 * _smoothstep(0.0, 0.25, u)
        tip_taper = 1.0 - 0.12 * _smoothstep(0.85, 1.0, u)
        radii = base_r * tail_taper * tip_taper
        scales = np.stack([radii, radii], axis=-1)

        parts.append(
            _build_swept_profile(
                tube_pts,
                prof,
                scales,
                cap_start=False,
                cap_end=True,
                dome_start=True,
                dome_end=False,
            )
        )
        parts.append(_build_arrowhead_cone(cone_base, end_tip, end_dir, arrow_rad, sectors=18))
    else:
        K = len(sampled)
        u = np.linspace(0.0, 1.0, K)
        if kind == "orb_trail":
            # Comet-like trail: slender tail (0.18x) growing smoothly to head (0.95x)
            taper = 0.18 + 0.82 * _smoothstep(0.0, 0.75, u)
            taper *= 1.0 - 0.15 * _smoothstep(0.88, 1.0, u)
        else:
            # Smooth taper at both tail (0.25x -> 1.0x) and tip (1.0x -> 0.25x)
            tail_taper = 0.25 + 0.75 * _smoothstep(0.0, 0.25, u)
            tip_taper = 1.0 - 0.75 * _smoothstep(0.75, 1.0, u)
            taper = tail_taper * tip_taper
        radii = base_r * taper
        scales = np.stack([radii, radii], axis=-1)

        parts.append(
            _build_swept_profile(
                sampled,
                prof,
                scales,
                cap_start=False,
                cap_end=False,
                dome_start=True,
                dome_end=True,
            )
        )

    return _merge_parts(parts, "ribbon")


# ---------------------------------------------------------------------------
# Deliverable 4: Luminous Firefly Orb Sphere
# ---------------------------------------------------------------------------


def build_orb_mesh(radius: float = 0.042, rings: int = 16, sectors: int = 24) -> MeshData:
    """Build a smooth UV sphere mesh for the luminous 3D firefly orb."""
    r = max(float(radius), 1e-4)
    n_rings = max(int(rings), 4)
    n_sectors = max(int(sectors), 6)

    # Interior latitude rings (excluding poles to guarantee zero degenerate triangles)
    phis = np.linspace(0.0, math.pi, n_rings + 1)[1:-1]
    thetas = np.linspace(0.0, 2.0 * math.pi, n_sectors, endpoint=False)

    sin_p = np.sin(phis)[:, None]
    cos_p = np.cos(phis)[:, None]
    cos_t = np.cos(thetas)[None, :]
    sin_t = np.sin(thetas)[None, :]

    # Use -sin(theta) for Z so +theta runs CCW when viewed from +Y
    nx = sin_p * cos_t
    ny = np.broadcast_to(cos_p, (len(phis), n_sectors))
    nz = -sin_p * sin_t

    unit_rings = np.stack([nx, ny, nz], axis=-1)
    ring_pos = unit_rings * r

    top_pole = np.array([0.0, r, 0.0], dtype=np.float64)
    bot_pole = np.array([0.0, -r, 0.0], dtype=np.float64)

    pos, _, indices = _closed_grid_to_mesh(ring_pos, top_pole, bot_pole)
    # Exact analytical unit outward normals for a sphere
    normals = _normalize_rows(pos, fallback=(0.0, 1.0, 0.0)).astype(np.float32)

    return MeshData(
        positions=pos,
        normals=normals,
        indices=indices,
        material_tag="orb",
    )


__all__ = [
    "MeshData",
    "build_office_chair_meshes",
    "build_cyclorama_mesh",
    "build_ribbon_mesh",
    "build_orb_mesh",
]
