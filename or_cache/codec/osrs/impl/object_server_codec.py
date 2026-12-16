# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/codec/osrs/impl/ObjectServerCodec.kt
"""Build server types directly from revision 243 group 2/6 without repacking the cache."""
from collections.abc import Mapping
import struct

from or_cache.types.object_server_type import ObjectServerType


class ObjectServerCodec:
    def __init__(self, custom: Mapping[int, ObjectServerType] | None = None):
        self.custom = custom if custom is not None else {}

    def decode(self, loc_id: int, data: bytes) -> ObjectServerType:
        loc = ObjectServerType(loc_id)
        pos = 0
        while pos < len(data):
            code = data[pos]
            pos += 1
            if code == 0:
                break
            elif code in (1, 5, 6, 7):
                count = data[pos]
                pos += 1
                wide = code in (6, 7)
                model_id_size = 4 if wide else 2
                typed = code in (1, 6)
                stride = model_id_size + typed
                end = pos + count * stride
                # TSPS LocType keeps the first short model list. Wide opcodes
                # replace it. Preserve the model grouping for catalog matching.
                if count and (wide or loc.models is None):
                    ids = tuple(int.from_bytes(data[i:i + model_id_size], "big", signed=wide)
                                for i in range(pos, end, stride))
                    loc.models = tuple((model_id,) for model_id in ids) if typed else (ids,)
                pos = end
            elif code == 2:
                end = data.index(0, pos)
                loc.name = data[pos:end].decode("cp1252", errors="replace")
                pos = end + 1
            elif code == 3:
                # desc: null-terminated string
                while pos < len(data) and data[pos] != 0:
                    pos += 1
                pos += 1
            elif code == 14:
                loc.width = data[pos]
                pos += 1
            elif code == 15:
                loc.length = data[pos]
                pos += 1
            elif code == 17:
                loc.block_walk = 0
                loc.block_range = False
            elif code == 18:
                loc.block_range = False
            elif code == 19:
                pos += 1  # active
            elif code in (21, 22, 23):
                pass  # hillSkew, shareLight, occlude — no data
            elif code == 24:
                pos += 2  # anim (unsigned short or null)
            elif code == 27:
                loc.block_walk = 1
            elif code == 28:
                pos += 1  # wallWidth
            elif code == 29:
                pos += 1  # ambient (signed byte)
            elif 30 <= code < 35:
                end = data.index(0, pos)
                op = data[pos:end].decode("cp1252", errors="replace")
                if op and op.casefold() != "hidden":
                    loc.actions[code - 29] = op
                pos = end + 1
            elif code == 39:
                pos += 1  # contrast
            elif code in (40, 41):
                count = data[pos]
                pos += 1
                pos += count * 4  # src (u2) + dest (u2) each
            elif code == 61:
                loc.category = struct.unpack_from(">H", data, pos)[0]
                pos += 2
            elif code == 62:
                pass  # mirror
            elif code == 64:
                pass  # shadow
            elif code in (65, 66, 67):
                pos += 2  # resizeX/Y/Z
            elif code == 68:
                pos += 2  # mapscene
            elif code == 69:
                loc.force_approach_flags = data[pos]
                pos += 1
            elif code in (70, 71, 72):
                pos += 2  # offsetX/Y/Z (signed short)
            elif code == 73:
                pass  # forceDecor
            elif code == 74:
                loc.break_route_finding = True
            elif code == 75:
                pos += 1  # raiseObject
            elif code in (77, 92, 97, 98):
                # TSPS LocType (543549ac2efd): 97/98 use signed 24-bit
                # loc IDs; 92/98 have an explicit out-of-range fallback.
                varbit, varp = struct.unpack_from(">HH", data, pos)
                pos += 4
                loc.multi_var_bit = -1 if varbit == 65535 else varbit
                loc.multi_varp = -1 if varp == 65535 else varp
                loc_id_size = 3 if code in (97, 98) else 2

                def transform_id():
                    nonlocal pos
                    value = int.from_bytes(data[pos:pos + loc_id_size], "big",
                                           signed=loc_id_size == 3)
                    pos += loc_id_size
                    return -1 if loc_id_size == 2 and value == 65535 else value

                loc.multi_default = transform_id() if code in (92, 98) else -1
                count = data[pos]
                pos += 1
                loc.transforms = tuple(transform_id() for _ in range(count + 1))
            elif code == 78:
                pos += 2 + 1 + 1  # bgsoundSound + range + size
            elif code == 79:
                pos += 2 + 2 + 1 + 1  # delays + range + size
                count = data[pos]
                pos += 1
                pos += count * 2  # randomSounds
            elif code == 81:
                pos += 1  # treeSkew
            elif code == 82:
                pos += 2  # mapIcon
            elif code in (89, 90):
                pass  # randomAnimFrame, fixLocAnimAfterLocChange
            elif code == 93:
                pos += 6  # sound fade-in and fade-out curve and duration
            elif code in (95, 96):
                pos += 1  # cross-world sound or thickness
            elif code in (100, 101, 102):
                pos += {100: 2, 101: 13, 102: 14}[code]
                pos = data.index(0, pos) + 1  # entity operation name
            elif code == 200:
                pos += 2  # Server content groups come only from the custom definition.
            elif code == 249:
                count = data[pos]
                pos += 1
                loc.params_raw = {}
                for _ in range(count):
                    is_string = data[pos]
                    key = int.from_bytes(data[pos + 1:pos + 4], "big")
                    pos += 4
                    if is_string:
                        end = data.index(0, pos)
                        loc.params_raw[key] = data[pos:end].decode("cp1252", errors="replace")
                        pos = end + 1
                    else:
                        loc.params_raw[key] = struct.unpack_from(">i", data, pos)[0]
                        pos += 4
            else:
                raise ValueError(f"Unknown loc {loc_id} opcode {code} at {pos - 1}")

        custom = self.custom.get(loc_id)
        if custom is not None:
            loc.content_group = custom.content_group
            loc.desc = custom.desc
        return loc
