"""Decode the revision-243 location properties used by the scene renderer."""

import logging
import struct

logger = logging.getLogger(__name__)

# Byte counts for fields the renderer does not consume.
SKIP_BYTES = {
    17: 0, 18: 0, 19: 1, 23: 0, 27: 0,
    61: 2, 68: 2, 69: 1, 73: 0,
    74: 0, 75: 1, 78: 4, 82: 2, 90: 0, 93: 6, 95: 1, 96: 1, 200: 2,
}


def decode_location_model(data):
    models = {}
    resize = [128, 128, 128]
    offset_xyz = [0, 0, 0]
    recolor = {}
    retexture = {}
    name = None
    actions = [None] * 5
    width = length = 1
    mirror = False
    casts_shadow = True
    merge_normals = False
    seq_id = None
    seq_random_start = True
    multiloc = None
    decor_displacement = 16
    contour_ground = False
    contour_type = 0
    contour_limit = 0
    ambient = contrast = 0
    pos = 0
    while pos < len(data):
        opcode = data[pos]
        pos += 1
        if opcode == 0:
            break
        if opcode in (1, 5, 6, 7):
            count = data[pos]
            pos += 1
            id_size = 4 if opcode in (6, 7) else 2
            typed = opcode in (1, 6)
            stride = id_size + typed
            end = pos + count * stride
            if not models:
                for offset in range(pos, end, stride):
                    model_id = int.from_bytes(data[offset:offset + id_size], "big")
                    shape = data[offset + id_size] if typed else 10
                    models.setdefault(shape, []).append(model_id)
            pos = end
        elif opcode in (2, 3) or 30 <= opcode < 35:
            end = data.index(0, pos)
            if opcode == 2:
                name = data[pos:end].decode("cp1252", errors="replace")
            elif 30 <= opcode < 35:
                actions[opcode - 30] = data[pos:end].decode("cp1252", errors="replace")
            pos = end + 1
        elif opcode == 14:
            width = data[pos]
            pos += 1
        elif opcode == 15:
            length = data[pos]
            pos += 1
        elif opcode == 21:
            contour_type = 1
            contour_ground = True
            contour_limit = 0
        elif opcode == 22:
            merge_normals = True
        elif opcode == 24:
            sequence = struct.unpack_from(">H", data, pos)[0]
            seq_id = None if sequence == 0xffff else sequence
            pos += 2
        elif opcode == 28:
            decor_displacement = data[pos]
            pos += 1
        elif opcode == 29:
            ambient = int.from_bytes(data[pos:pos + 1], "big", signed=True)
            pos += 1
        elif opcode == 39:
            contrast = int.from_bytes(data[pos:pos + 1], "big", signed=True) * 25
            pos += 1
        elif opcode in (40, 41):
            substitutions = recolor if opcode == 40 else retexture
            end = pos + 1 + data[pos] * 4
            substitutions.update(struct.iter_unpack(">HH", data[pos + 1:end]))
            pos = end
        elif opcode == 62:
            mirror = True
        elif opcode == 64:
            casts_shadow = False
        elif 65 <= opcode <= 67:
            resize[opcode - 65] = struct.unpack_from(">H", data, pos)[0]
            pos += 2
        elif 70 <= opcode <= 72:
            offset_xyz[opcode - 70] = struct.unpack_from(">h", data, pos)[0]
            pos += 2
        elif opcode in (77, 92, 97, 98):
            varbit, varp = struct.unpack_from(">HH", data, pos)
            pos += 4
            # Revision 242+ added signed 24-bit IDs alongside the legacy layout.
            wide = opcode in (97, 98)
            size = 3 if wide else 2
            fallback = None
            if opcode in (92, 98):
                fallback = int.from_bytes(data[pos:pos + size], "big", signed=wide)
                pos += size
            count = data[pos] + 1
            pos += 1
            end = pos + count * size
            missing = -1 if wide else 0xffff
            variants = [
                int.from_bytes(data[offset:offset + size], "big", signed=wide)
                for offset in range(pos, end, size)
            ]
            multiloc = {
                "varbit": None if varbit == 0xffff else varbit,
                "varp": None if varp == 0xffff else varp,
                "variants": [None if variant == missing else variant for variant in variants],
                "fallback": None if fallback == missing else fallback,
            }
            pos = end
        elif opcode == 79:
            pos += 6
            pos += 1 + data[pos] * 2
        elif opcode == 81:
            contour_type = 2
            contour_ground = False
            contour_limit = int.from_bytes(data[pos:pos + 1], "big", signed=True) * 256
            pos += 1
        elif opcode == 94:
            contour_type = 4
        elif opcode == 89:
            seq_random_start = False
        elif opcode in (100, 101, 102):
            pos += {100: 2, 101: 13, 102: 14}[opcode]
            pos = data.index(0, pos) + 1
        elif opcode == 249:
            count = data[pos]
            pos += 1
            for _ in range(count):
                is_string = data[pos]
                pos += 4
                pos = data.index(0, pos) + 1 if is_string else pos + 4
        elif opcode in SKIP_BYTES:
            pos += SKIP_BYTES[opcode]
        else:
            logger.debug("Unknown location model opcode %d at byte %d", opcode, pos - 1)
            break
    return {
        "name": name, "actions": actions, "width": width, "length": length, "models": models, "resize": resize,
        "offset": offset_xyz, "recolor": recolor, "retexture": retexture,
        "mirror": mirror, "decorDisplacement": decor_displacement,
        "contourGroundType": contour_type, "contourGround": contour_ground, "contourLimit": contour_limit,
        "ambient": ambient, "contrast": contrast,
        "castsShadow": casts_shadow, "mergeNormals": merge_normals,
        "dynamicModel": seq_id is not None or multiloc is not None, "multiloc": multiloc,
        "seqId": seq_id, "seqRandomStart": seq_random_start,
    }
