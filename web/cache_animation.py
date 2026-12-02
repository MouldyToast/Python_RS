"""Bake rev243 default movement sequences from cache model and animation groups.

Frame and skeleton layouts follow BSD-licensed xrsps. See
LICENSE-cache-model-reader for copyright and license.
"""

from collections import defaultdict
from functools import lru_cache
import math
import struct

from api.cache.cache_store import ArchiveIndex
from net.player_info import PlayerInfoState
from web.cache_mesh import DeltaReader
from web.export_scene import default_avatar, read_group


def frame_tracks(sequence):
    # These movement records begin with opcode 16, a signed vertical offset.
    pos = 2 if sequence[0] == 16 else 0
    if sequence[pos] != 1:
        raise ValueError("Movement sequence has no supported legacy frame track")
    count = struct.unpack_from(">H", sequence, pos + 1)[0]
    lengths, files, groups = (struct.unpack_from(f">{count}H", sequence, pos + 3 + block * count * 2)
                              for block in range(3))
    return zip(lengths, groups, files)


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


def bake_player_animations(cache):
    config_index = ArchiveIndex.parse(cache, 2)
    sequences = read_group(cache, 2, config_index, 12)
    frame_index = ArchiveIndex.parse(cache, 0)
    base_index = ArchiveIndex.parse(cache, 1)
    meshes = default_avatar(cache, config_index, include_skins=True)
    vertices = []
    unique = {}
    groups = defaultdict(list)
    mesh_indices = []
    for mesh in meshes:
        indices = []
        for offset in range(0, len(mesh["vertices"]), 3):
            xyz = tuple(mesh["vertices"][offset:offset + 3])
            if xyz not in unique:
                unique[xyz] = len(vertices)
                if mesh["skins"]:
                    groups[mesh["skins"][offset // 3]].append(len(vertices))
                vertices.append(xyz)
            indices.append(unique[xyz])
        mesh_indices.append(indices)

    @lru_cache(maxsize=None)
    def frames(group):
        return read_group(cache, 0, frame_index, group)

    @lru_cache(maxsize=None)
    def base(base_id):
        return skeleton(read_group(cache, 1, base_index, base_id)[0])

    animations = {}
    idle, _, walk, *_, run = PlayerInfoState.DEFAULT_ANIMS
    for name, sequence_id in (("idle", idle), ("walk", walk), ("run", run)):
        durations, poses = [], []
        for ticks, group, file in frame_tracks(sequences[sequence_id]):
            frame = frames(group)[file]
            points = pose(vertices, groups, frame, *base(int.from_bytes(frame[:2], "big")))
            durations.append(max(1, ticks) * 20)
            poses.append([[value for index in mesh for value in points[index]] for mesh in mesh_indices])
        animations[name] = {"durations": durations, "poses": poses}
    return animations
