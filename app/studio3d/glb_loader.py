"""Pure Python + NumPy glTF 2.0 (.glb) loader, FK/2-Bone IK solver, and pose damper.

Loads `assets/models/athlete.glb` (33,312 verts, 59,104 tris, 53 joints `SK_AthleteRig`,
25 named material primitives) and computes GPU-ready 4x4 skinning matrices at 60+ FPS.
"""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .pose_types import CameraSpec, ExercisePoseFrame, IKTarget

# glTF 2.0 component types -> NumPy dtype
_COMP_DTYPE: dict[int, np.dtype[Any]] = {
    5120: np.dtype("<i1"),
    5121: np.dtype("<u1"),
    5122: np.dtype("<i2"),
    5123: np.dtype("<u2"),
    5125: np.dtype("<u4"),
    5126: np.dtype("<f4"),
}

_TYPE_COUNT: dict[str, int] = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}

# Analytical 2-bone IK chain definitions: (root_bone, mid_bone, end_bone, rest_pole_world)
_IK_CHAINS: dict[str, tuple[str, str, str, tuple[float, float, float]]] = {
    "left_foot": ("thigh_l", "calf_l", "foot_l", (0.0, 0.0, 1.0)),
    "right_foot": ("thigh_r", "calf_r", "foot_r", (0.0, 0.0, 1.0)),
    "left_hand": ("upperarm_l", "lowerarm_l", "hand_l", (0.0, 0.0, -1.0)),
    "right_hand": ("upperarm_r", "lowerarm_r", "hand_r", (0.0, 0.0, -1.0)),
}


# ---------------------------------------------------------------------------
# Fast Quaternion & Matrix Math (xyzw convention matching glTF 2.0)
# ---------------------------------------------------------------------------
def _quat_norm(q: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(q))
    if n < 1e-12:
        return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    return q / n


def _quat_conj(q: np.ndarray) -> np.ndarray:
    return np.array([-q[0], -q[1], -q[2], q[3]], dtype=np.float64)


def _quat_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ax, ay, az, aw = float(a[0]), float(a[1]), float(a[2]), float(a[3])
    bx, by, bz, bw = float(b[0]), float(b[1]), float(b[2]), float(b[3])
    return np.array(
        [
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz,
        ],
        dtype=np.float64,
    )


def _quat_rotate_vec(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    qv = q[:3]
    qw = float(q[3])
    t = 2.0 * np.cross(qv, v)
    return v + qw * t + np.cross(qv, t)


def _quat_from_axis_angle(axis: np.ndarray, rad: float) -> np.ndarray:
    n = float(np.linalg.norm(axis))
    if n < 1e-12 or abs(rad) < 1e-12:
        return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    half = 0.5 * rad
    s = math.sin(half) / n
    return np.array([axis[0] * s, axis[1] * s, axis[2] * s, math.cos(half)], dtype=np.float64)


def _quat_from_euler_xyz_deg(pitch_x: float, yaw_y: float, roll_z: float) -> np.ndarray:
    """Extrinsic X -> Y -> Z rotation quaternion: Q_z(roll) * Q_y(yaw) * Q_x(pitch)."""
    hx = math.radians(pitch_x) * 0.5
    hy = math.radians(yaw_y) * 0.5
    hz = math.radians(roll_z) * 0.5
    sx, cx = math.sin(hx), math.cos(hx)
    sy, cy = math.sin(hy), math.cos(hy)
    sz, cz = math.sin(hz), math.cos(hz)
    # Q_y * Q_x
    yx_x = cy * sx
    yx_y = sy * cx
    yx_z = -sy * sx
    yx_w = cy * cx
    # Q_z * (Q_y * Q_x)
    return np.array(
        [
            cz * yx_x - sz * yx_y,
            cz * yx_y + sz * yx_x,
            cz * yx_z + sz * yx_w,
            cz * yx_w - sz * yx_z,
        ],
        dtype=np.float64,
    )


def _quat_from_two_vectors(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Shortest-arc unit quaternion rotating unit vector u onto unit vector v."""
    un = float(np.linalg.norm(u))
    vn = float(np.linalg.norm(v))
    if un < 1e-10 or vn < 1e-10:
        return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    u = u / un
    v = v / vn
    dot = float(np.dot(u, v))
    if dot > 0.999999:
        return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float64)
    if dot < -0.999999:
        ortho = np.cross(np.array([1.0, 0.0, 0.0]), u)
        if float(np.linalg.norm(ortho)) < 1e-4:
            ortho = np.cross(np.array([0.0, 1.0, 0.0]), u)
        return _quat_from_axis_angle(ortho, math.pi)
    c = np.cross(u, v)
    q = np.array([c[0], c[1], c[2], 1.0 + dot], dtype=np.float64)
    return _quat_norm(q)


def _quat_to_mat3(q: np.ndarray) -> np.ndarray:
    x, y, z, w = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return np.array(
        [
            [1.0 - 2.0 * (yy + zz), 2.0 * (xy - wz), 2.0 * (xz + wy)],
            [2.0 * (xy + wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz - wx)],
            [2.0 * (xz - wy), 2.0 * (yz + wx), 1.0 - 2.0 * (xx + yy)],
        ],
        dtype=np.float64,
    )


def _trs_to_mat4(t: np.ndarray, q: np.ndarray, s: np.ndarray) -> np.ndarray:
    R = _quat_to_mat3(q)
    M = np.eye(4, dtype=np.float64)
    M[:3, 0] = R[:, 0] * s[0]
    M[:3, 1] = R[:, 1] * s[1]
    M[:3, 2] = R[:, 2] * s[2]
    M[:3, 3] = t
    return M


def _mat3_to_quat(R: np.ndarray) -> np.ndarray:
    """Robust Shepperd's method converting a 3x3 rotation matrix to (x, y, z, w)."""
    tr = float(R[0, 0] + R[1, 1] + R[2, 2])
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (R[2, 1] - R[1, 2]) / s
        y = (R[0, 2] - R[2, 0]) / s
        z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2.0
        w = (R[2, 1] - R[1, 2]) / s
        x = 0.25 * s
        y = (R[0, 1] + R[1, 0]) / s
        z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2.0
        w = (R[0, 2] - R[2, 0]) / s
        x = (R[0, 1] + R[1, 0]) / s
        y = 0.25 * s
        z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2.0
        w = (R[1, 0] - R[0, 1]) / s
        x = (R[0, 2] + R[2, 0]) / s
        y = (R[1, 2] + R[2, 1]) / s
        z = 0.25 * s
    return _quat_norm(np.array([x, y, z, w], dtype=np.float64))


# ---------------------------------------------------------------------------
# Parsed GLB Data Structures
# ---------------------------------------------------------------------------
@dataclass
class SkinnedPrimitive:
    """One GPU-ready skinned mesh primitive with a named material group."""

    material_name: str
    positions: np.ndarray  # (N, 3) float32
    normals: np.ndarray  # (N, 3) float32
    joints: np.ndarray  # (N, 4) uint8/uint16 -> float32 or uint32
    weights: np.ndarray  # (N, 4) float32
    indices: np.ndarray  # (M,) uint32


@dataclass
class AthleteModel:
    """Loaded `athlete.glb` skeleton, rest transforms, IBMs, and skinned primitives."""

    primitives: list[SkinnedPrimitive]
    node_names: list[str]
    name_to_node: dict[str, int]
    node_parents: list[int]  # -1 for root
    node_children: list[list[int]]
    topo_order: list[int]
    rest_t: np.ndarray  # (num_nodes, 3) float64
    rest_q: np.ndarray  # (num_nodes, 4) float64 xyzw
    rest_s: np.ndarray  # (num_nodes, 3) float64
    rest_world: np.ndarray  # (num_nodes, 4, 4) float64
    rest_world_q: np.ndarray  # (num_nodes, 4) float64
    joint_nodes: np.ndarray  # (53,) int32
    inverse_bind_matrices: np.ndarray  # (53, 4, 4) float64 row-major
    # Precomputed rest-pose local hinge hint vectors for IK root bones
    ik_hint_local: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def num_joints(self) -> int:
        return int(len(self.joint_nodes))

    @property
    def num_nodes(self) -> int:
        return int(len(self.node_names))

    def _compute_fk(
        self,
        local_t: np.ndarray,
        local_q: np.ndarray,
        local_s: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Forward kinematics in topological order returning (world_mats, world_quats)."""
        n = self.num_nodes
        world = np.empty((n, 4, 4), dtype=np.float64)
        world_q = np.empty((n, 4), dtype=np.float64)
        for i in self.topo_order:
            M = _trs_to_mat4(local_t[i], local_q[i], local_s[i])
            p = self.node_parents[i]
            if p < 0:
                world[i] = M
                world_q[i] = local_q[i]
            else:
                world[i] = world[p] @ M
                world_q[i] = _quat_mul(world_q[p], local_q[i])
        return world, world_q

    def _update_subtree(
        self,
        start_node: int,
        local_t: np.ndarray,
        local_q: np.ndarray,
        local_s: np.ndarray,
        world: np.ndarray,
        world_q: np.ndarray,
    ) -> None:
        """Re-propagate FK only for `start_node` and its descendants."""
        stack = [start_node]
        while stack:
            i = stack.pop()
            M = _trs_to_mat4(local_t[i], local_q[i], local_s[i])
            p = self.node_parents[i]
            if p < 0:
                world[i] = M
                world_q[i] = local_q[i]
            else:
                world[i] = world[p] @ M
                world_q[i] = _quat_mul(world_q[p], local_q[i])
            for c in self.node_children[i]:
                stack.append(c)

    def solve_two_bone_ik(
        self,
        chain_key: str,
        target: IKTarget,
        bone_deltas: dict[str, tuple[float, float, float]],
        local_t: np.ndarray,
        local_q: np.ndarray,
        local_s: np.ndarray,
        world: np.ndarray,
        world_q: np.ndarray,
    ) -> None:
        """Analytical 2-bone IK solver with bend-plane twist stabilization and optional end leveling."""
        if target.weight <= 1e-4 or chain_key not in _IK_CHAINS:
            return
        root_name, mid_name, end_name, _ = _IK_CHAINS[chain_key]
        r_idx = self.name_to_node.get(root_name)
        m_idx = self.name_to_node.get(mid_name)
        e_idx = self.name_to_node.get(end_name)
        if r_idx is None or m_idx is None or e_idx is None:
            return

        A = world[r_idx, :3, 3].copy()
        B = world[m_idx, :3, 3].copy()
        C = world[e_idx, :3, 3].copy()

        v1 = B - A
        v2 = C - B
        L1 = float(np.linalg.norm(v1))
        L2 = float(np.linalg.norm(v2))
        if L1 < 1e-5 or L2 < 1e-5:
            return

        w = max(0.0, min(1.0, float(target.weight)))
        T_goal = np.array(target.pos, dtype=np.float64)
        T = C + (T_goal - C) * w

        D_vec = T - A
        d_raw = float(np.linalg.norm(D_vec))
        if d_raw < 1e-6:
            return
        dir_AT = D_vec / d_raw

        min_d = abs(L1 - L2) + 0.002
        max_d = (L1 + L2) * 0.9992
        d = max(min_d, min(max_d, d_raw))

        # Project pole direction perpendicular to A->T chord
        pole_dir = np.array(target.pole, dtype=np.float64)
        pole_proj = pole_dir - float(np.dot(pole_dir, dir_AT)) * dir_AT
        pn = float(np.linalg.norm(pole_proj))
        if pn < 1e-5:
            # Fallback to current bend plane
            pole_proj = v1 - float(np.dot(v1, dir_AT)) * dir_AT
            pn = float(np.linalg.norm(pole_proj))
        if pn < 1e-5:
            ortho = np.cross(np.array([0.0, 1.0, 0.0]), dir_AT)
            if float(np.linalg.norm(ortho)) < 1e-4:
                ortho = np.cross(np.array([1.0, 0.0, 0.0]), dir_AT)
            pole_proj = ortho
            pn = float(np.linalg.norm(pole_proj))
        pole_perp = pole_proj / pn

        # Law of cosines for exact mid joint B_new
        cos_a = (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)
        cos_a = max(-1.0, min(1.0, cos_a))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

        B_new = A + dir_AT * (L1 * cos_a) + pole_perp * (L1 * sin_a)
        C_new = A + dir_AT * d

        # 1. Orient root bone (thigh / upperarm): swing + twist alignment to pole_perp
        u1_cur = v1 / L1
        u1_new = (B_new - A) / L1
        q_swing1 = _quat_from_two_vectors(u1_cur, u1_new)
        q_root_swung = _quat_mul(q_swing1, world_q[r_idx])

        # Align anatomical bend-hint axis with pole_perp around u1_new (prevents knee/elbow twist!)
        hint_local = self.ik_hint_local.get(chain_key)
        q_root_new = q_root_swung
        if hint_local is not None:
            hint_world = _quat_rotate_vec(q_root_swung, hint_local)
            h_proj = hint_world - float(np.dot(hint_world, u1_new)) * u1_new
            p_proj = pole_perp - float(np.dot(pole_perp, u1_new)) * u1_new
            hn = float(np.linalg.norm(h_proj))
            ppn = float(np.linalg.norm(p_proj))
            if hn > 1e-5 and ppn > 1e-5:
                h_u = h_proj / hn
                p_u = p_proj / ppn
                cos_t = max(-1.0, min(1.0, float(np.dot(h_u, p_u))))
                sin_t = float(np.dot(np.cross(h_u, p_u), u1_new))
                twist_ang = math.atan2(sin_t, cos_t)
                q_twist1 = _quat_from_axis_angle(u1_new, twist_ang)
                q_root_new = _quat_mul(q_twist1, q_root_swung)

        r_parent = self.node_parents[r_idx]
        q_parent_r = world_q[r_parent] if r_parent >= 0 else np.array([0.0, 0.0, 0.0, 1.0])
        local_q[r_idx] = _quat_norm(_quat_mul(_quat_conj(q_parent_r), q_root_new))
        self._update_subtree(r_idx, local_t, local_q, local_s, world, world_q)

        # 2. Orient mid bone (calf / lowerarm) purely onto C_new
        B_now = world[m_idx, :3, 3]
        C_now = world[e_idx, :3, 3]
        u2_cur = C_now - B_now
        u2_new = C_new - B_now
        q_swing2 = _quat_from_two_vectors(u2_cur, u2_new)
        q_mid_new = _quat_norm(_quat_mul(q_swing2, world_q[m_idx]))
        local_q[m_idx] = _quat_norm(_quat_mul(_quat_conj(world_q[r_idx]), q_mid_new))
        self._update_subtree(m_idx, local_t, local_q, local_s, world, world_q)

        # 3. Optional end-effector floor leveling (for planted / articulated feet)
        if target.keep_end_level:
            # Start from horizontal rest-world foot orientation, inheriting pelvis yaw if any
            q_base_end = self.rest_world_q[e_idx].copy()
            pelvis_idx = self.name_to_node.get("pelvis")
            if pelvis_idx is not None:
                # Extract pelvis world yaw delta around +Y
                q_p_delta = _quat_mul(world_q[pelvis_idx], _quat_conj(self.rest_world_q[pelvis_idx]))
                fwd = _quat_rotate_vec(q_p_delta, np.array([0.0, 0.0, 1.0]))
                yaw = math.atan2(float(fwd[0]), float(fwd[2]))
                if abs(yaw) > 1e-4:
                    q_base_end = _quat_mul(
                        _quat_from_axis_angle(np.array([0.0, 1.0, 0.0]), yaw),
                        q_base_end,
                    )
            # Apply explicit foot delta on top (for ankle_pump, heel_raise, ankle_circle!)
            delta_deg = bone_deltas.get(end_name)
            if delta_deg is not None:
                q_delta_char = _quat_from_euler_xyz_deg(delta_deg[0], delta_deg[1], delta_deg[2])
                q_end_world = _quat_mul(q_delta_char, q_base_end)
            else:
                q_end_world = q_base_end
            local_q[e_idx] = _quat_norm(_quat_mul(_quat_conj(world_q[m_idx]), q_end_world))
            self._update_subtree(e_idx, local_t, local_q, local_s, world, world_q)

    def compute_skin_matrices(
        self,
        pose: ExercisePoseFrame | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Evaluate FK + 2-Bone IK and return `(skin_matrices_f32, world_mats_f64)`.

        `skin_matrices_f32` has shape `(53, 4, 4)` row-major float32 ready for GL upload.
        """
        local_t = self.rest_t.copy()
        local_q = self.rest_q.copy()
        local_s = self.rest_s.copy()

        if pose is not None:
            # 1. Pelvis world-space translation offset -> transform into Root's local space
            pelvis_idx = self.name_to_node.get("pelvis")
            if pelvis_idx is not None and any(abs(v) > 1e-7 for v in pose.pelvis_offset):
                p_parent = self.node_parents[pelvis_idx]
                offset_w = np.array(pose.pelvis_offset, dtype=np.float64)
                if p_parent >= 0:
                    R_parent = self.rest_world[p_parent, :3, :3]
                    local_t[pelvis_idx] = self.rest_t[pelvis_idx] + R_parent.T @ offset_w
                else:
                    local_t[pelvis_idx] = self.rest_t[pelvis_idx] + offset_w

            # 2. Apply character-space bone delta rotations:
            #    d_local = inv(R_rest_world[j]) * Q_delta_char * R_rest_world[j]
            #    q_local = q_rest[j] * d_local
            for bname, deg_xyz in pose.bone_deltas.items():
                idx = self.name_to_node.get(bname)
                if idx is None:
                    continue
                px, py, pz = float(deg_xyz[0]), float(deg_xyz[1]), float(deg_xyz[2])
                if abs(px) < 1e-6 and abs(py) < 1e-6 and abs(pz) < 1e-6:
                    continue
                q_delta_char = _quat_from_euler_xyz_deg(px, py, pz)
                r_rest = self.rest_world_q[idx]
                d_local = _quat_mul(_quat_conj(r_rest), _quat_mul(q_delta_char, r_rest))
                local_q[idx] = _quat_norm(_quat_mul(self.rest_q[idx], d_local))

            # 3. Note: diaphragmatic breath_expand is applied post-FK to spine_01/spine_02
            #    skinning matrices directly (step 6 below) so non-uniform torso expansion
            #    never shears or distorts child shoulder/arm/head bone lengths or 2-bone IK!

        # 4. Full FK pass
        world, world_q = self._compute_fk(local_t, local_q, local_s)

        # 5. Analytical 2-Bone IK pass (after pelvis/spine/clavicle FK!)
        if pose is not None and pose.ik_targets:
            for key in ("left_foot", "right_foot", "left_hand", "right_hand"):
                ik_t = pose.ik_targets.get(key)
                if ik_t is not None:
                    self.solve_two_bone_ik(
                        key, ik_t, pose.bone_deltas, local_t, local_q, local_s, world, world_q
                    )

        # 6. Compute final skinning matrices: world[joint] @ ibm[joint]
        joint_world = world[self.joint_nodes].copy()  # (53, 4, 4)
        if pose is not None:
            b_exp = max(0.0, min(1.5, float(pose.breath_expand)))
            if b_exp > 1e-4:
                # Apply localized non-uniform ribcage/belly expansion directly on spine_01/spine_02
                # skinning columns (local X = width, local Z = front-back) without affecting limbs.
                for sname, sx_k, sz_k in (("spine_01", 0.032, 0.052), ("spine_02", 0.024, 0.034)):
                    n_idx = self.name_to_node.get(sname)
                    if n_idx is not None:
                        j_pos = np.where(self.joint_nodes == n_idx)[0]
                        if len(j_pos) > 0:
                            ji = int(j_pos[0])
                            joint_world[ji, :3, 0] *= 1.0 + sx_k * b_exp
                            joint_world[ji, :3, 2] *= 1.0 + sz_k * b_exp
        skin_mats = np.matmul(joint_world, self.inverse_bind_matrices).astype(np.float32)
        return skin_mats, world


# ---------------------------------------------------------------------------
# GLB Binary Parser
# ---------------------------------------------------------------------------
def _read_accessor(gltf: dict[str, Any], bin_data: bytes, acc_index: int) -> np.ndarray:
    acc = gltf["accessors"][acc_index]
    bv = gltf["bufferViews"][acc["bufferView"]]
    comp_type = acc["componentType"]
    dtype = _COMP_DTYPE[comp_type]
    num_comps = _TYPE_COUNT[acc["type"]]
    count = int(acc["count"])
    offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride", 0))
    elem_size = dtype.itemsize * num_comps

    if stride == 0 or stride == elem_size:
        arr = np.frombuffer(bin_data, dtype=dtype, count=count * num_comps, offset=offset)
        if num_comps > 1:
            arr = arr.reshape(count, num_comps)
        return arr.copy()

    # Interleaved strided bufferView fallback
    out = np.empty((count, num_comps), dtype=dtype)
    for i in range(count):
        base = offset + i * stride
        out[i] = np.frombuffer(bin_data, dtype=dtype, count=num_comps, offset=base)
    return out.reshape(count) if num_comps == 1 else out


def load_athlete_glb(path: str | Path) -> AthleteModel:
    """Parse `athlete.glb` into an `AthleteModel` and run the mandatory identity self-test."""
    raw = Path(path).read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Unsupported GLB header: magic={magic!r}, version={version}")

    pos = 12
    gltf: dict[str, Any] | None = None
    bin_data: bytes = b""
    while pos + 8 <= len(raw):
        chunk_len, chunk_type = struct.unpack_from("<I4s", raw, pos)
        pos += 8
        chunk_bytes = raw[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type == b"JSON":
            gltf = json.loads(chunk_bytes.decode("utf-8"))
        elif chunk_type == b"BIN\x00":
            bin_data = chunk_bytes

    if gltf is None:
        raise ValueError("GLB missing JSON chunk")

    nodes = gltf["nodes"]
    num_nodes = len(nodes)
    node_names: list[str] = [n.get("name", f"node_{i}") for i, n in enumerate(nodes)]
    name_to_node = {name: i for i, name in enumerate(node_names)}

    node_parents = [-1] * num_nodes
    node_children: list[list[int]] = [[] for _ in range(num_nodes)]
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            node_parents[c] = i
            node_children[i].append(c)

    # Topological sort (roots first)
    topo_order: list[int] = []
    roots = [i for i in range(num_nodes) if node_parents[i] < 0]
    queue = list(roots)
    while queue:
        cur = queue.pop(0)
        topo_order.append(cur)
        for c in node_children[cur]:
            queue.append(c)

    rest_t = np.zeros((num_nodes, 3), dtype=np.float64)
    rest_q = np.zeros((num_nodes, 4), dtype=np.float64)
    rest_q[:, 3] = 1.0
    rest_s = np.ones((num_nodes, 3), dtype=np.float64)

    for i, n in enumerate(nodes):
        if "matrix" in n:
            M = np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
            rest_t[i] = M[:3, 3]
            sx = float(np.linalg.norm(M[:3, 0]))
            sy = float(np.linalg.norm(M[:3, 1]))
            sz = float(np.linalg.norm(M[:3, 2]))
            rest_s[i] = [sx, sy, sz]
            R = np.column_stack(
                [M[:3, 0] / max(sx, 1e-9), M[:3, 1] / max(sy, 1e-9), M[:3, 2] / max(sz, 1e-9)]
            )
            rest_q[i] = _mat3_to_quat(R)
        else:
            if "translation" in n:
                rest_t[i] = np.array(n["translation"], dtype=np.float64)
            if "rotation" in n:
                rest_q[i] = _quat_norm(np.array(n["rotation"], dtype=np.float64))
            if "scale" in n:
                rest_s[i] = np.array(n["scale"], dtype=np.float64)

    # Precompute rest world transforms & world rotations
    rest_world = np.empty((num_nodes, 4, 4), dtype=np.float64)
    rest_world_q = np.empty((num_nodes, 4), dtype=np.float64)
    for i in topo_order:
        M = _trs_to_mat4(rest_t[i], rest_q[i], rest_s[i])
        p = node_parents[i]
        if p < 0:
            rest_world[i] = M
            rest_world_q[i] = rest_q[i]
        else:
            rest_world[i] = rest_world[p] @ M
            rest_world_q[i] = _quat_norm(_quat_mul(rest_world_q[p], rest_q[i]))

    # Skin & inverseBindMatrices (column-major in glTF -> transpose to row-major!)
    skin = gltf["skins"][0]
    joint_nodes = np.array(skin["joints"], dtype=np.int32)
    ibm_raw = _read_accessor(gltf, bin_data, skin["inverseBindMatrices"]).astype(np.float64)
    inverse_bind_matrices = ibm_raw.reshape(-1, 4, 4).transpose(0, 2, 1).copy()

    # Precompute local anatomical pole hints for IK chains
    ik_hint_local: dict[str, np.ndarray] = {}
    for key, (root_name, _, _, pole_w) in _IK_CHAINS.items():
        r_idx = name_to_node.get(root_name)
        if r_idx is not None:
            ik_hint_local[key] = _quat_rotate_vec(
                _quat_conj(rest_world_q[r_idx]),
                np.array(pole_w, dtype=np.float64),
            )

    # Load all skinned primitives across all meshes
    materials = gltf.get("materials", [])
    primitives: list[SkinnedPrimitive] = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim["attributes"]
            mat_idx = prim.get("material", -1)
            mat_name = (
                materials[mat_idx].get("name", f"mat_{mat_idx}")
                if 0 <= mat_idx < len(materials)
                else "M_Skin"
            )
            positions = _read_accessor(gltf, bin_data, attrs["POSITION"]).astype(np.float32)
            if "NORMAL" in attrs:
                normals = _read_accessor(gltf, bin_data, attrs["NORMAL"]).astype(np.float32)
            else:
                normals = np.zeros_like(positions)
                normals[:, 1] = 1.0
            joints = _read_accessor(gltf, bin_data, attrs["JOINTS_0"]).astype(np.uint32)
            weights = _read_accessor(gltf, bin_data, attrs["WEIGHTS_0"]).astype(np.float32)
            # Normalize skinning weights defensively
            wsum = np.sum(weights, axis=1, keepdims=True)
            weights = np.where(wsum > 1e-6, weights / np.maximum(wsum, 1e-6), weights)
            indices = _read_accessor(gltf, bin_data, prim["indices"]).astype(np.uint32).ravel()
            primitives.append(
                SkinnedPrimitive(
                    material_name=mat_name,
                    positions=np.ascontiguousarray(positions),
                    normals=np.ascontiguousarray(normals),
                    joints=np.ascontiguousarray(joints),
                    weights=np.ascontiguousarray(weights),
                    indices=np.ascontiguousarray(indices),
                )
            )

    model = AthleteModel(
        primitives=primitives,
        node_names=node_names,
        name_to_node=name_to_node,
        node_parents=node_parents,
        node_children=node_children,
        topo_order=topo_order,
        rest_t=rest_t,
        rest_q=rest_q,
        rest_s=rest_s,
        rest_world=rest_world,
        rest_world_q=rest_world_q,
        joint_nodes=joint_nodes,
        inverse_bind_matrices=inverse_bind_matrices,
        ik_hint_local=ik_hint_local,
    )

    # Mandatory bind-pose identity self-test
    rest_skin, _ = model.compute_skin_matrices(None)
    eye = np.broadcast_to(np.eye(4, dtype=np.float32), rest_skin.shape)
    if not np.allclose(rest_skin, eye, atol=1e-3):
        max_err = float(np.max(np.abs(rest_skin - eye)))
        raise RuntimeError(f"GLB bind-pose skinning self-test failed (max_err={max_err:.5f})")

    return model


# ---------------------------------------------------------------------------
# Stateful Smooth Pose Damper (SpringPoseState)
# ---------------------------------------------------------------------------
def _lerp3(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    k: float,
) -> tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * k,
        a[1] + (b[1] - a[1]) * k,
        a[2] + (b[2] - a[2]) * k,
    )


def _lerp_dir3(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    k: float,
) -> tuple[float, float, float]:
    """Smoothly blend two 3D direction vectors (e.g. IK poles) without passing through zero."""
    na = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    nb = math.sqrt(b[0] * b[0] + b[1] * b[1] + b[2] * b[2])
    if na < 1e-6:
        return b
    if nb < 1e-6:
        return a
    ax, ay, az = a[0] / na, a[1] / na, a[2] / na
    bx, by, bz = b[0] / nb, b[1] / nb, b[2] / nb
    dot = ax * bx + ay * by + az * bz
    if dot < -0.94:
        # Antiparallel poles: detour slightly upward/outward so norm never collapses
        px, py, pz = ax + (bx - ax) * k, ay + (by - ay) * k + 0.18 * math.sin(math.pi * k), az + (bz - az) * k
    else:
        px, py, pz = ax + (bx - ax) * k, ay + (by - ay) * k, az + (bz - az) * k
    np_len = math.sqrt(px * px + py * py + pz * pz)
    if np_len < 1e-5:
        return (bx, by, bz)
    return (px / np_len, py / np_len, pz / np_len)


class SpringPoseState:
    """Critically-damped exponential smoother for live 60 FPS pose continuity."""

    def __init__(self) -> None:
        self._last_ex_id: str | None = None
        self._last_t: float | None = None
        self._pelvis_offset: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._bone_deltas: dict[str, tuple[float, float, float]] = {}
        self._ik_targets: dict[str, IKTarget] = {}
        self._muscle_glow: dict[str, float] = {}
        self._camera: CameraSpec = CameraSpec()
        self._orb_pos: tuple[float, float, float] | None = None
        self._orb_glow: float = 0.0
        self._breath_expand: float = 0.0
        self._scene_dim: float = 0.0

    def reset(self) -> None:
        self._last_ex_id = None
        self._last_t = None

    def update(
        self,
        exercise_id: str,
        target: ExercisePoseFrame,
        t: float,
        is_live: bool,
        frozen: bool = False,
        detail_level: str = "full",
    ) -> ExercisePoseFrame:
        """Return smoothly damped pose frame (or instant snap on reset/frozen/thumb)."""
        snap = (
            not is_live
            or frozen
            or detail_level == "thumb"
            or self._last_ex_id != exercise_id
            or self._last_t is None
        )
        dt = 0.0 if self._last_t is None else (t - self._last_t)
        if not snap and (dt <= 0.0 or dt > 0.35):
            # Paused / same timestamp: hold smoothed state if dt==0, snap on big seek jump
            if abs(dt) < 1e-6:
                return self._build_frame(target)
            snap = True

        self._last_ex_id = exercise_id
        self._last_t = t

        if snap:
            self._pelvis_offset = target.pelvis_offset
            self._bone_deltas = dict(target.bone_deltas)
            self._ik_targets = {
                k: IKTarget(v.pos, v.pole, v.weight, v.keep_end_level)
                for k, v in target.ik_targets.items()
            }
            self._muscle_glow = dict(target.muscle_glow)
            self._camera = CameraSpec(target.camera.eye, target.camera.target, target.camera.fov_deg)
            self._orb_pos = target.orb_pos
            self._orb_glow = target.orb_glow
            self._breath_expand = target.breath_expand
            self._scene_dim = target.scene_dim
            return self._build_frame(target)

        k_pose = 1.0 - math.exp(-dt * 15.0)
        k_glow = 1.0 - math.exp(-dt * 9.0)
        k_cam = 1.0 - math.exp(-dt * 10.5)

        self._pelvis_offset = _lerp3(self._pelvis_offset, target.pelvis_offset, k_pose)

        # Bone deltas: damp active keys + decay removed keys smoothly to zero
        all_bones = set(self._bone_deltas.keys()) | set(target.bone_deltas.keys())
        next_bones: dict[str, tuple[float, float, float]] = {}
        for b in all_bones:
            cur = self._bone_deltas.get(b, (0.0, 0.0, 0.0))
            dst = target.bone_deltas.get(b, (0.0, 0.0, 0.0))
            val = _lerp3(cur, dst, k_pose)
            if abs(val[0]) > 1e-3 or abs(val[1]) > 1e-3 or abs(val[2]) > 1e-3 or b in target.bone_deltas:
                next_bones[b] = val
        self._bone_deltas = next_bones

        # IK targets
        next_ik: dict[str, IKTarget] = {}
        for key, dst in target.ik_targets.items():
            cur = self._ik_targets.get(key)
            if cur is None:
                next_ik[key] = IKTarget(dst.pos, dst.pole, dst.weight, dst.keep_end_level)
            else:
                next_ik[key] = IKTarget(
                    pos=_lerp3(cur.pos, dst.pos, k_pose),
                    pole=_lerp_dir3(cur.pole, dst.pole, k_pose),
                    weight=cur.weight + (dst.weight - cur.weight) * k_pose,
                    keep_end_level=dst.keep_end_level,
                )
        self._ik_targets = next_ik

        # Muscle glow
        all_muscles = set(self._muscle_glow.keys()) | set(target.muscle_glow.keys())
        next_glow: dict[str, float] = {}
        for m in all_muscles:
            cur = self._muscle_glow.get(m, 0.0)
            dst = target.muscle_glow.get(m, 0.0)
            v = cur + (dst - cur) * k_glow
            if v > 1e-3 or m in target.muscle_glow:
                next_glow[m] = v
        self._muscle_glow = next_glow

        # Camera
        self._camera = CameraSpec(
            eye=_lerp3(self._camera.eye, target.camera.eye, k_cam),
            target=_lerp3(self._camera.target, target.camera.target, k_cam),
            fov_deg=self._camera.fov_deg + (target.camera.fov_deg - self._camera.fov_deg) * k_cam,
        )

        # Orb & atmosphere
        if target.orb_pos is None:
            self._orb_pos = None
        elif self._orb_pos is None:
            self._orb_pos = target.orb_pos
        else:
            self._orb_pos = _lerp3(self._orb_pos, target.orb_pos, k_pose)

        self._orb_glow += (target.orb_glow - self._orb_glow) * k_pose
        self._breath_expand += (target.breath_expand - self._breath_expand) * k_pose
        self._scene_dim += (target.scene_dim - self._scene_dim) * k_glow

        return self._build_frame(target)

    def _build_frame(self, target: ExercisePoseFrame) -> ExercisePoseFrame:
        return ExercisePoseFrame(
            pelvis_offset=self._pelvis_offset,
            bone_deltas=dict(self._bone_deltas),
            ik_targets=dict(self._ik_targets),
            muscle_glow=dict(self._muscle_glow),
            camera=CameraSpec(self._camera.eye, self._camera.target, self._camera.fov_deg),
            show_chair=target.show_chair,
            chair_alpha=target.chair_alpha,
            ribbons=target.ribbons,
            orb_pos=self._orb_pos,
            orb_glow=self._orb_glow,
            breath_expand=self._breath_expand,
            scene_dim=self._scene_dim,
            mirror_x=target.mirror_x,
        )
