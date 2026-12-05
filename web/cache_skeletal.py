"""Read rev243 cached skeletal tracks and apply the TSPS model-space transform order."""

from bisect import bisect_right
from dataclasses import dataclass
import math
import struct

from web.cache_mesh import DeltaReader

_FLOAT_MAX = 3.4028234663852886e38
_CURVE_CHANNELS = (-1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 0, 1, 2, 3, 4, 5, 0)


def _cubic(a, b, c, d, t):
    inverse = 1 - t
    return a * inverse**3 + 3 * b * inverse**2 * t + 3 * c * inverse * t**2 + d * t**3


def _sample_curve(keys, ticks, parametric, tick):
    # TSPS's baked curve returns zero beyond its cached key range.
    if tick < ticks[0] or tick > ticks[-1]:
        return 0.0
    index = bisect_right(ticks, tick) - 1
    x, y, _, _, out_x, out_y = keys[index]
    if tick == x or index == len(keys) - 1 or (out_x == 0 and out_y == 0):
        return y
    end, end_y, in_x, in_y, _, _ = keys[index + 1]
    if out_x == _FLOAT_MAX and out_y == _FLOAT_MAX:
        return end_y
    span = end - x
    progress = (tick - x) / span
    if not parametric:
        start_tangent = (out_y / out_x if out_x else 0) * span
        end_tangent = (in_y / in_x if in_x else 0) * span
        return _cubic(y, y + start_tangent / 3, end_y - end_tangent / 3, end_y, progress)

    start_control = out_x / (3 * span)
    end_control = 1 - in_x / (3 * span)
    start_y = y + out_y / 3
    finish_y = end_y - in_y / 3
    first, second = max(0, start_control), min(1, end_control)
    if first > 1 or second < -1:
        epsilon = 2**-23
        reverse = max(0, 1 - second)
        if 1 + first * (first - 2 + reverse) + (reverse - 2) * reverse + epsilon > 0:
            if first < 4 / 3 - epsilon:
                root = math.sqrt((first - 2)**2 - 4 * (first - 1)**2)
                reverse = min((2 - first + root) / 2 - epsilon, max((2 - first - root) / 2 + epsilon, reverse))
            else:
                first, reverse = 4 / 3 - epsilon, 1 / 3 - epsilon
        second = 1 - reverse
    if first != start_control and start_control:
        start_y = y + (start_y - y) * first / start_control
    if second != end_control and end_control != 1:
        finish_y = end_y - (end_y - finish_y) * (1 - second) / (1 - end_control)

    low, high = 0.0, 1.0
    for _ in range(24):
        middle = (low + high) / 2
        if _cubic(0, first, second, 1, middle) < progress:
            low = middle
        else:
            high = middle
    return _cubic(y, start_y, finish_y, end_y, (low + high) / 2)


def read_curve_keys(data):
    pose_id = data[7]
    count = struct.unpack_from(">H", data, 8)[0]
    reader = DeltaReader(data)
    reader.offset = 10
    bones = {}
    alpha = {}
    for _ in range(count):
        kind = data[reader.offset]
        reader.offset += 1
        index = reader.read()
        channel, point_count, _, _, _, parametric = struct.unpack_from(">BH4B", data, reader.offset)
        reader.offset += 7
        keys = tuple(struct.iter_unpack(">h5f", data[reader.offset:reader.offset + point_count * 22]))
        reader.offset += point_count * 22
        if not keys or len(keys) != point_count:
            raise ValueError("Invalid skeletal curve")
        if kind not in (1, 4) or not 0 < channel < len(_CURVE_CHANNELS):
            continue
        curve = bool(parametric), keys
        slot = _CURVE_CHANNELS[channel]
        if kind == 1:
            bones.setdefault(index, {})[slot] = curve
        elif slot == 0:
            alpha[index] = curve
    if reader.offset != len(data):
        raise ValueError("Unexpected data after skeletal curves")
    return pose_id, bones, alpha


def read_curves(data, duration):
    pose_id, bones, alpha = read_curve_keys(data)

    def sample(curve):
        parametric, keys = curve
        ticks = tuple(key[0] for key in keys)
        return [_sample_curve(keys, ticks, parametric, tick) for tick in range(duration)]

    return (pose_id, {bone: {slot: sample(curve) for slot, curve in channels.items()}
                      for bone, channels in bones.items()},
            {group: sample(curve) for group, curve in alpha.items()})


def _multiply(left, right):
    return tuple(
        left[row] * right[column] + left[3 + row] * right[column + 1] +
        left[6 + row] * right[column + 2] + (left[9 + row] if column == 9 else 0)
        for column in (0, 3, 6, 9) for row in range(3)
    )


def _inverse(m):
    a, b, c, d, e, f, g, h, i, x, y, z = m
    columns = (e*i - f*h, c*h - b*i, b*f - c*e,
               f*g - d*i, a*i - c*g, c*d - a*f,
               d*h - e*g, b*g - a*h, a*e - b*d)
    determinant = a * columns[0] + d * columns[1] + g * columns[2]
    if not determinant:
        raise ValueError("Singular skeletal bind matrix")
    inverse = tuple(value / determinant for value in columns)
    return (*inverse, *(-inverse[row] * x - inverse[row + 3] * y - inverse[row + 6] * z for row in range(3)))


def _channels(m):
    inverse = _inverse(m)
    rx = -math.asin(max(-1, min(1, inverse[5])))
    if abs(math.cos(rx)) > 0.005:
        ry = math.atan2(inverse[2], inverse[8])
        rz = math.atan2(inverse[3], inverse[4])
    else:
        ry = math.atan2(inverse[1], inverse[0]) * (1 if inverse[5] < 0 else -1)
        rz = 0
    return (rx, ry, rz, *m[9:], *(math.hypot(*m[i:i+3]) for i in (0, 3, 6)))


def _compose(channels):
    rx, ry, rz, x, y, z, sx, sy, sz = channels
    cx, cy, cz = (math.cos(angle) for angle in (rx, ry, rz))
    ax, ay, az = (math.sin(angle) for angle in (rx, ry, rz))
    # TSPS applies Z, X, Y rotations, then scales the rows before translation.
    return (
        (cy*cz + ay*ax*az)*sx, cx*az*sy, (cy*ax*az - ay*cz)*sz,
        (ay*ax*cz - cy*az)*sx, cx*cz*sy, (cy*ax*cz + ay*az)*sz,
        ay*cx*sx, -ax*sy, cy*cx*sz, x, y, z,
    )


def _world_matrices(parents, local):
    world = [None] * len(local)
    visiting = set()

    def visit(index):
        if world[index] is None:
            if index in visiting:
                raise ValueError("Cyclic skeletal hierarchy")
            visiting.add(index)
            parent = parents[index]
            world[index] = _multiply(visit(parent), local[index]) if parent >= 0 else local[index]
            visiting.remove(index)
        return world[index]

    return [visit(index) for index in range(len(local))]


def read_bind_pose(data, offset, pose):
    count, poses = struct.unpack_from(">HB", data, offset)
    if not count or pose >= poses:
        raise ValueError("Missing skeletal bind pose")
    offset += 3
    parents, local = [], []
    for _ in range(count):
        parents.append(struct.unpack_from(">h", data, offset)[0])
        matrix = struct.unpack_from(">16f", data, offset + 2 + pose * 76)
        local.append(tuple(matrix[i] for i in (0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13, 14)))
        offset += 2 + poses * 76
    return (tuple(parents), tuple(map(_channels, local)),
            tuple(map(_inverse, _world_matrices(parents, local))))


@dataclass(frozen=True)
class SkeletalPose:
    parents: tuple
    defaults: tuple
    inverse_bind: tuple
    bone_curves: dict
    alpha_curves: dict

    @classmethod
    def read(cls, frame_data, base_data, base_offset, duration):
        pose, curves, alpha = read_curves(frame_data, duration)
        parents, defaults, inverse_bind = read_bind_pose(base_data, base_offset, pose)
        return cls(parents, defaults, inverse_bind, curves, alpha)

    def matrices(self, tick):
        local = []
        for index, defaults in enumerate(self.defaults):
            curves = self.bone_curves.get(index, {})
            local.append(_compose([curves[i][tick] if i in curves else value for i, value in enumerate(defaults)]))
        return [_multiply(matrix, inverse) for matrix, inverse in
                zip(_world_matrices(self.parents, local), self.inverse_bind)]


def scenery_bind_mesh(mesh, loc, model_shape, orientation):
    """Build the placed model, then undo cardinal yaw before sampling its bones."""
    yaw = orientation & 3
    mirror = loc["mirror"] or (model_shape == 2 and orientation >= 4)
    diagonal = model_shape == 4 and orientation >= 4
    scale_x, scale_y, scale_z = loc["resize"]
    offset_x, offset_y, offset_z = loc["offset"]
    vertices = []
    points = mesh["vertices"]
    for index in range(0, len(points), 3):
        x, y, z = points[index:index + 3]
        if mirror:
            z = -z
        if diagonal:
            x, z = ((x + z) * 46340 >> 16) + 45, ((z - x) * 46340 >> 16) - 45
        x, z = ((x, z), (z, -x), (-x, -z), (-z, x))[yaw]
        x = math.trunc(x * scale_x / 128) + offset_x
        y = math.trunc(y * scale_y / 128) + offset_y
        z = math.trunc(z * scale_z / 128) + offset_z
        x, z = ((x, z), (-z, x), (-x, -z), (z, -x))[yaw]
        vertices.extend((x, y, z))
    return {**mesh, "vertices": vertices}


def skin_mesh(mesh, matrices, *, snap=False):
    vertices = mesh["vertices"]
    result = vertices.copy()
    for index, influences in enumerate(mesh.get("boneWeights", ())):
        if not influences:
            continue
        offset = index * 3
        x, y, z = vertices[offset:offset + 3]
        y, z = -y, -z
        px = py = pz = 0.0
        for bone, weight in influences:
            if bone >= len(matrices):
                continue
            m = matrices[bone]
            factor = weight / 255
            px += (m[0] * x + m[3] * y + m[6] * z + m[9]) * factor
            py += (m[1] * x + m[4] * y + m[7] * z + m[10]) * factor
            pz += (m[2] * x + m[5] * y + m[8] * z + m[11]) * factor
        if snap:
            px, py, pz = (math.floor(value + 0.5) for value in (px, py, pz))
        result[offset:offset + 3] = [px, -py, -pz]
    return result
