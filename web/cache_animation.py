"""Bake rev243 movement sequences from cache model and animation groups.

Frame and skeleton layouts follow BSD-licensed xrsps. See
LICENSE-cache-model-reader for copyright and license.
"""

from collections import defaultdict
from functools import lru_cache
import logging
import math
import struct

from api.cache.cache_store import ArchiveIndex
from net.player_info import PlayerInfoState
from web.cache_mesh import DeltaReader
from web.export_scene import default_avatar, read_group

logger = logging.getLogger(__name__)


def frame_tracks(sequence):
    pos = 0
    frames = None
    loop_frames = 0
    max_loops = None
    fields = {4: 0, 5: 1, 6: 2, 7: 2, 9: 1, 10: 1, 11: 1, 13: 4, 15: 4, 16: 1, 19: 0}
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
            pos += 1 + sequence[pos]
        elif opcode in (12, 100):
            pos += 1 + 4 * sequence[pos]
        elif opcode == 14:
            count = struct.unpack_from(">H", sequence, pos)[0]
            pos += 2 + 8 * count
        elif opcode == 18:
            pos = sequence.index(0, pos) + 1
        elif opcode in fields:
            pos += fields[opcode]
        else:
            raise ValueError(f"Unsupported revision-243 sequence opcode {opcode}")
    if frames is None:
        raise ValueError("Movement sequence has no supported legacy frame track")
    lengths, files, groups = frames
    looping = 0 < loop_frames <= len(lengths)
    loop_start = len(lengths) - loop_frames if looping else 0
    return zip(lengths, groups, files), loop_start, max_loops, looping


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


def transforms(frame, types, labels):
    count = frame[2]
    values = DeltaReader(frame[3 + count:])
    last = -1
    for index, flags in enumerate(frame[3:3 + count]):
        if not flags:
            continue
        kind = types[index]
        if kind:
            for origin in range(index - 1, last, -1):
                if types[origin] == 0:
                    yield 0, labels[origin], (0, 0, 0)
                    break
        default = 128 if kind == 3 else 0
        yield kind, labels[index], tuple(values.read() if flags & bit else default for bit in (1, 2, 4))
        last = index
    if values.offset != len(values.data):
        raise ValueError("Unexpected data in movement frame")


def pose(vertices, groups, frame, types, labels):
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
        elif kind in (2, 3):
            coords = [angle * math.tau / 256 for angle in delta]
            (sx, sy, sz), (cx, cy, cz) = map(math.sin, coords), map(math.cos, coords)
            for i in selected:
                x, y, z = (value - start for value, start in zip(points[i], origin))
                if kind == 2:
                    x, y = cz * x + sz * y, cz * y - sz * x
                    y, z = cx * y - sx * z, sx * y + cx * z
                    x, z = cy * x + sy * z, cy * z - sy * x
                else:
                    x, y, z = (value * scale / 128 for value, scale in zip((x, y, z), delta))
                points[i] = [round(value + start) for value, start in zip((x, y, z), origin)]
    return points


def bake_animations(cache, meshes, sequence_ids, *, optional=False):
    config_index = ArchiveIndex.parse(cache, 2)
    sequences = read_group(cache, 2, config_index, 12)
    frame_index = ArchiveIndex.parse(cache, 0)
    base_index = ArchiveIndex.parse(cache, 1)
    vertices = []
    unique = {}
    groups = defaultdict(list)
    mesh_indices = []
    for mesh in meshes:
        indices = []
        for offset in range(0, len(mesh["vertices"]), 3):
            xyz = tuple(mesh["vertices"][offset:offset + 3])
            skin = mesh["skins"][offset // 3] if mesh["skins"] else None
            key = (xyz, skin) if optional else xyz
            if key not in unique:
                unique[key] = len(vertices)
                if skin is not None:
                    groups[skin].append(len(vertices))
                vertices.append(xyz)
            indices.append(unique[key])
        mesh_indices.append(indices)

    @lru_cache(maxsize=None)
    def frames(group):
        return read_group(cache, 0, frame_index, group)

    @lru_cache(maxsize=None)
    def base(base_id):
        return skeleton(read_group(cache, 1, base_index, base_id)[0])

    animations = {}
    baked = {}
    for name, sequence_id in sequence_ids:
        if sequence_id not in sequences:
            continue
        if sequence_id not in baked:
            try:
                durations, poses = [], []
                track, loop_start, max_loops, looping = frame_tracks(sequences[sequence_id])
                for ticks, group, file in track:
                    frame = frames(group)[file]
                    points = pose(vertices, groups, frame, *base(int.from_bytes(frame[:2], "big")))
                    durations.append(max(1, ticks) * 20)
                    poses.append([[value for index in mesh for value in points[index]] for mesh in mesh_indices])
                if poses:
                    baked[sequence_id] = {
                        "durations": durations, "poses": poses, "loopStart": loop_start, "maxLoops": max_loops,
                        "looping": looping, "sequenceId": sequence_id,
                    }
            except (ValueError, IndexError, KeyError, struct.error):
                if not optional:
                    raise
                logger.debug("Unsupported legacy animation sequence %s", sequence_id, exc_info=True)
        if sequence_id in baked:
            animations[name] = baked[sequence_id]
    return animations


def bake_player_animations(cache):
    config_index = ArchiveIndex.parse(cache, 2)
    meshes = default_avatar(cache, config_index, include_skins=True)
    idle, _, walk, *_, run = PlayerInfoState.DEFAULT_ANIMS
    return bake_animations(cache, meshes, (("idle", idle), ("walk", walk), ("run", run)))
