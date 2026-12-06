"""Bake rev243 movement sequences from cache model and animation groups.

Frame and skeleton layouts follow BSD-licensed xrsps. See
LICENSE-cache-model-reader for copyright and license.
"""

import base64
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
import logging
import math
import struct
from types import MappingProxyType

from api.cache.cache_store import ArchiveIndex
from web.cache_mesh import DeltaReader, face_transparency_to_alpha
from web.cache_skeletal import SkeletalPose, skin_mesh
from web.export_scene import read_group

logger = logging.getLogger(__name__)

ANGLE_SCALE = (360 / 2048) * (math.pi / 180)
SINE = tuple(int(65536 * math.sin(i * 8 * ANGLE_SCALE)) for i in range(256))
COSINE = tuple(int(65536 * math.cos(i * 8 * ANGLE_SCALE)) for i in range(256))


def decode_sequence(sequence, playback=None):
    pos = 0
    frames = None
    loop_frames = 0
    max_loops = None
    skeletal_id = -1
    skeletal_duration = 0
    fields = {4: 0, 5: 1, 9: 1, 10: 1, 11: 1, 16: 1, 19: 0}
    while pos < len(sequence):
        opcode = sequence[pos]
        pos += 1
        if opcode == 0:
            break
        if opcode == 1:
            count = struct.unpack_from(">H", sequence, pos)[0]
            frames = tuple(struct.unpack_from(f">{count}H", sequence, pos + 2 + block * count * 2)
                           for block in range(3))
            pos += 2 + 6 * count
        elif opcode == 2:
            loop_frames = struct.unpack_from(">H", sequence, pos)[0]
            pos += 2
        elif opcode == 8:
            max_loops = sequence[pos]
            pos += 1
        elif opcode in (3, 17):
            end = pos + 1 + sequence[pos]
            if playback is not None and opcode == 3:
                playback["masks"] = list(sequence[pos + 1:end])
            if playback is not None and opcode == 17:
                playback["skeletalMasks"] = list(sequence[pos + 1:end])
            pos = end
        elif opcode in (12, 100):
            pos += 1 + 4 * sequence[pos]
        elif opcode == 13:
            skeletal_id = struct.unpack_from(">i", sequence, pos)[0]
            pos += 4
        elif opcode == 14:
            count = struct.unpack_from(">H", sequence, pos)[0]
            pos += 2 + 8 * count
        elif opcode == 15:
            start, end = struct.unpack_from(">HH", sequence, pos)
            skeletal_duration = end - start
            pos += 4
        elif opcode == 18:
            pos = sequence.index(0, pos) + 1
        elif opcode in (6, 7):
            if playback is not None:
                key = "leftHandItem" if opcode == 6 else "rightHandItem"
                playback[key] = struct.unpack_from(">H", sequence, pos)[0]
            pos += 2
        elif playback is not None and opcode in (5, 9, 10, 11):
            key = {5: "forcedPriority", 9: "precedenceAnimating", 10: "priority", 11: "replyMode"}[opcode]
            playback[key] = sequence[pos]
            pos += 1
        elif opcode in fields:
            pos += fields[opcode]
        else:
            raise ValueError(f"Unsupported revision-243 sequence opcode {opcode}")
    return frames, loop_frames, max_loops, skeletal_id, skeletal_duration


def skeleton(data):
    count = data[0]
    types = data[1:1 + count]
    sizes = data[1 + count:1 + count * 2]
    offset = 1 + 2 * count
    labels = []
    for size in sizes:
        labels.append(tuple(data[offset:offset + size]))
        offset += size
    return types, labels


def frame_transforms(frame, types):
    count = frame[2]
    values = DeltaReader(frame[3 + count:])
    origin = last_origin = -1
    for index, flags in enumerate(frame[3:3 + count]):
        kind = types[index]
        if kind == 0:
            origin = index
        if not flags:
            continue
        if kind == 0:
            last_origin = index
        elif kind in (1, 2, 3) and origin > last_origin:
            yield origin, (0, 0, 0)
            last_origin = origin
        default = 128 if kind in (3, 10) else 0
        yield index, tuple(values.read() if flags & bit else default for bit in (1, 2, 4))
    if count and values.offset != len(values.data):
        raise ValueError("Unexpected data in movement frame")


def transforms(frame, types, labels):
    for group, delta in frame_transforms(frame, types):
        yield types[group], labels[group], delta


def fixed_rotation(value):
    """Apply the signed 32-bit intermediate used before shifting by 16 bits."""
    return (((value + 0x80000000) & 0xffffffff) - 0x80000000) >> 16


def pose(vertices, groups, frame, types, labels, *, face_alphas=None, face_labels=None):
    points = [list(vertex) for vertex in vertices]
    origin = [0, 0, 0]
    for kind, group, delta in transforms(frame, types, labels):
        selected = [i for label in group for i in groups.get(label, ())]
        if kind == 0:
            origin = [delta[axis] + (int(sum(points[i][axis] for i in selected) / len(selected)) if selected else 0)
                      for axis in range(3)]
        elif kind == 1:
            for i in selected:
                points[i] = [value + move for value, move in zip(points[i], delta)]
        elif kind == 2:
            ax, ay, az = (angle & 255 for angle in delta)
            sx, sy, sz = SINE[ax], SINE[ay], SINE[az]
            cx, cy, cz = COSINE[ax], COSINE[ay], COSINE[az]
            for i in selected:
                x, y, z = (value - start for value, start in zip(points[i], origin))
                if az:
                    x, y = fixed_rotation(cz * x + sz * y), fixed_rotation(cz * y - sz * x)
                if ax:
                    y, z = fixed_rotation(cx * y - sx * z), fixed_rotation(sx * y + cx * z)
                if ay:
                    x, z = fixed_rotation(cy * x + sy * z), fixed_rotation(cy * z - sy * x)
                points[i] = [x + origin[0], y + origin[1], z + origin[2]]
        elif kind == 3:
            for i in selected:
                points[i] = [start + math.trunc((value - start) * scale / 128)
                             for value, start, scale in zip(points[i], origin, delta)]
        elif kind == 5 and face_alphas is not None:
            for label in group:
                for mesh, face in face_labels.get(label, ()):
                    alpha = face_alphas[mesh][face]
                    face_alphas[mesh][face] = max(0, min(255, alpha + delta[0] * 8))
    return points


@dataclass(frozen=True)
class AnimationArchives:
    """Read-only archive metadata shared by animation jobs for one cache."""

    config_index: ArchiveIndex
    frame_index: ArchiveIndex
    base_index: ArchiveIndex
    sequences: Mapping[int, bytes]
    skeletal_index: ArchiveIndex

    @classmethod
    def load(cls, cache):
        config_index = ArchiveIndex.parse(cache, 2)
        return cls(
            config_index,
            ArchiveIndex.parse(cache, 0),
            ArchiveIndex.parse(cache, 1),
            MappingProxyType(read_group(cache, 2, config_index, 12)),
            ArchiveIndex.parse(cache, 22),
        )


def bake_animations(cache, meshes, sequence_ids, *, optional=False, compact=False, archives=None, animate_faces=False, location=False):
    if archives is None:
        archives = AnimationArchives.load(cache)
    sequences = archives.sequences
    vertices = []
    unique = {}
    groups = defaultdict(list)
    mesh_indices = []
    for mesh_index, mesh in enumerate(meshes):
        indices = []
        for offset in range(0, len(mesh["vertices"]), 3):
            xyz = tuple(mesh["vertices"][offset:offset + 3])
            skin = mesh["skins"][offset // 3] if mesh["skins"] else None
            if location:
                # TSPS keeps the original vertex indices for single-part locs.
                key = (mesh_index, offset) if len(meshes) == 1 else xyz
            else:
                key = (xyz, skin) if optional else xyz
            if key not in unique:
                unique[key] = len(vertices)
                if skin is not None:
                    groups[skin].append(len(vertices))
                vertices.append(xyz)
            indices.append(unique[key])
        mesh_indices.append(indices)

    face_labels = defaultdict(list)
    base_alphas = []
    if animate_faces:
        for mesh_index, mesh in enumerate(meshes):
            alphas = mesh.get("faceAlphas") or [0] * (len(mesh["faces"]) // 4)
            base_alphas.append(alphas)
            for face, label in enumerate(mesh.get("faceSkins", ())):
                if alphas[face] < 254 and not mesh.get("hiddenFaces", {}).get(face):
                    face_labels[label].append((mesh_index, face))

    @lru_cache(maxsize=None)
    def frames(group):
        return read_group(cache, 0, archives.frame_index, group)

    @lru_cache(maxsize=None)
    def base_record(base_id):
        return read_group(cache, 1, archives.base_index, base_id)[0]

    @lru_cache(maxsize=None)
    def base(base_id):
        return skeleton(base_record(base_id))

    @lru_cache(maxsize=None)
    def skeletal_records(group):
        return read_group(cache, 22, archives.skeletal_index, group)

    def face_overrides(alphas):
        return [
            {face: face_transparency_to_alpha(alpha)
             for face, alpha in enumerate(values) if alpha != original[face]}
            for values, original in zip(alphas, base_alphas)
        ]

    def bake_skeletal(skeletal_id, duration):
        if duration <= 0:
            raise ValueError("Invalid skeletal frame range")
        record = skeletal_records(skeletal_id >> 16)[skeletal_id & 0xffff]
        base_id = int.from_bytes(record[1:3], "big")
        types, labels = base(base_id)
        base_offset = 1 + len(types) * 2 + sum(map(len, labels))
        skeletal = SkeletalPose.read(record, base_record(base_id), base_offset, duration)

        alpha_curves = [
            (values, [(mesh, face) for label in labels[index] for mesh, face in face_labels.get(label, ())])
            for index, values in skeletal.alpha_curves.items() if types[index] == 5
        ] if face_labels else []
        poses, face_opacities = [], []
        for tick in range(duration):
            matrices = skeletal.matrices(tick)
            pose = [skin_mesh(mesh, matrices, snap=location) for mesh in meshes]
            poses.append([base64.b64encode(struct.pack(f"<{len(model)}f", *model)).decode("ascii")
                          for model in pose])
            if alpha_curves:
                alphas = [original.copy() for original in base_alphas]
                for values, faces in alpha_curves:
                    change = values[tick] * 255
                    for mesh, face in faces:
                        alphas[mesh][face] = int(max(0, min(255, alphas[mesh][face] + change)))
                face_opacities.append(face_overrides(alphas))
        return poses, face_opacities

    animations = {}
    baked = {}
    for name, sequence_id in sequence_ids:
        if sequence_id not in sequences:
            continue
        if sequence_id not in baked:
            try:
                durations, poses, pose_indices = [], [], []
                source_frames = {}
                face_opacities = []
                frames_data, loop_frames, max_loops, skeletal_id, duration = decode_sequence(sequences[sequence_id])
                if skeletal_id >= 0:
                    poses, face_opacities = bake_skeletal(skeletal_id, duration)
                    durations = [20] * duration
                    if compact:
                        pose_indices = list(range(duration))
                elif frames_data is not None:
                    lengths, files, group_ids = frames_data
                    for ticks, group, file in zip(lengths, group_ids, files):
                        durations.append(max(1, ticks) * 20)
                        source = (group, file)
                        if not compact or source not in source_frames:
                            source_frames[source] = len(poses)
                            frame = frames(group)[file]
                            types, labels = base(int.from_bytes(frame[:2], "big"))
                            changes_alpha = face_labels and any(
                                kind == 5 and flags for kind, flags in zip(types, frame[3:3 + frame[2]])
                            )
                            alphas = [values.copy() for values in base_alphas] if changes_alpha else None
                            points = pose(vertices, groups, frame, types, labels,
                                          face_alphas=alphas, face_labels=face_labels)
                            if animate_faces:
                                face_opacities.append(face_overrides(alphas) if alphas is not None else [])
                            poses.append([[value for index in mesh for value in points[index]] for mesh in mesh_indices])
                        if compact:
                            pose_indices.append(source_frames[source])
                looping = 0 < loop_frames <= len(durations)
                loop_start = len(durations) - loop_frames if looping else 0
                if poses:
                    baked[sequence_id] = {
                        "durations": durations, "poses": poses, "loopStart": loop_start, "maxLoops": max_loops,
                        "looping": looping, "sequenceId": sequence_id,
                    }
                    if skeletal_id >= 0:
                        baked[sequence_id]["poseEncoding"] = "f32le"
                    if any(any(meshes) for meshes in face_opacities):
                        baked[sequence_id]["faceOpacities"] = face_opacities
                    if compact:
                        baked[sequence_id]["poseIndices"] = pose_indices
            except (ValueError, IndexError, KeyError, struct.error):
                if not optional:
                    raise
                logger.debug("Unsupported animation sequence %s", sequence_id, exc_info=True)
        if sequence_id in baked:
            animations[name] = baked[sequence_id]
    return animations
