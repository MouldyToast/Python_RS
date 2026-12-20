"""
obj_type_decoder.py — Binary OBJ type decoder for OSRS rev-243 cache.
"""
from __future__ import annotations

import logging
import struct
from dataclasses import dataclass, field

logger = logging.getLogger("rsprox.obj_type_decoder")

# JS5 archive / group constants (rsmod Js5Archives / Js5Configs)
JS5_CONFIG_ARCHIVE = 2
JS5_OBJ_GROUP = 10


# ---------------------------------------------------------------------------
# Decoded OBJ type
# ---------------------------------------------------------------------------

@dataclass
class ObjTypeData:
    """Every field from one OBJ type's binary cache entry."""
    id: int
    name: str = "null"
    desc: str = ""
    # equipment
    wearpos1: int = -1          # primary slot (-1 = not equippable)
    wearpos2: int = -1          # secondary slot (e.g. 2h clears shield)
    wearpos3: int = -1          # tertiary slot
    category: int = -1
    weapon_category: int = -1   # opcode 212
    stackable: bool = False
    members: bool = False
    cost: int = 1
    weight: int = 0             # grams (s16)
    tradeable: bool = True      # opcode 15/206 sets False
    stockmarket: bool = False
    # Worn model components and transforms.
    manwear: list = field(default_factory=list)
    womanwear: list = field(default_factory=list)
    manwear_offset: tuple = (0, 0, 0)
    womanwear_offset: tuple = (0, 0, 0)
    resize: list = field(default_factory=lambda: [128, 128, 128])
    recolor: dict = field(default_factory=dict)
    retexture: dict = field(default_factory=dict)
    # links
    certlink: int = -1
    certtemplate: int = -1
    placeholderlink: int = -1
    placeholdertemplate: int = -1
    boughtlink: int = -1
    boughttemplate: int = -1
    # interactions
    op: dict = field(default_factory=dict)    # {0: "Take", ...}
    iop: dict = field(default_factory=dict)   # {0: "Wear", 1: "Drop", ...}
    # params — the key field for equipment identification
    params: dict = field(default_factory=dict)  # {int_key: int_or_str}
    bronzeman: bool = False
    holding_whitelist: tuple[int, ...] = ()


# ---------------------------------------------------------------------------
# Opcode stream decoder
# ---------------------------------------------------------------------------

def _read_string(data: bytes, pos: int) -> tuple[str, int]:
    """Read a null-terminated CP-1252 string."""
    end = data.index(0, pos)
    return data[pos:end].decode("cp1252", errors="replace"), end + 1


def _read_u16(data: bytes, pos: int) -> tuple[int, int]:
    return (data[pos] << 8) | data[pos + 1], pos + 2


def _read_u32(data: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from(">I", data, pos)[0], pos + 4


def _read_s8(data: bytes, pos: int) -> tuple[int, int]:
    v = data[pos]
    return (v - 256 if v >= 128 else v), pos + 1


def _read_s16(data: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from(">h", data, pos)[0], pos + 2


def _read_s32(data: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from(">i", data, pos)[0], pos + 4


def decode_obj(obj_id: int, data: bytes) -> ObjTypeData:
    """Decode one OBJ type's binary opcode stream."""
    t = ObjTypeData(id=obj_id)
    pos = 0
    length = len(data)

    while pos < length:
        op = data[pos]; pos += 1
        if op == 0:
            break

        # --- Rev-239 model opcodes (u32, replacing u16 originals) ---
        if op == 44:                            # model (was op 1)
            _, pos = _read_u32(data, pos)       # skip — not stored

        # --- Name / desc ---
        elif op == 2:
            t.name, pos = _read_string(data, pos)
        elif op == 3:
            t.desc, pos = _read_string(data, pos)

        # --- 2D rendering (skip all — not needed) ---
        elif op == 4:                           # zoom2d
            _, pos = _read_u16(data, pos)
        elif op == 5:                           # xan2d
            _, pos = _read_u16(data, pos)
        elif op == 6:                           # yan2d
            _, pos = _read_u16(data, pos)
        elif op == 7:                           # xof2d
            _, pos = _read_s16(data, pos)
        elif op == 8:                           # yof2d
            _, pos = _read_s16(data, pos)

        # --- Core fields ---
        elif op == 11:
            t.stackable = True
        elif op == 12:
            t.cost, pos = _read_s32(data, pos)
        elif op == 13:
            t.wearpos1, pos = _read_s8(data, pos)
        elif op == 14:
            t.wearpos2, pos = _read_s8(data, pos)
        elif op == 15:                          # rev-239: tradeable=false (was op 206)
            t.tradeable = False
        elif op == 16:
            t.members = True

        # Worn model IDs are wide in this revision. TSPS uses the
        # separate signed XYZ offsets (125/126) when composing a player.
        elif 45 <= op <= 50:
            models = t.manwear if op <= 47 else t.womanwear
            model, pos = _read_u32(data, pos)
            slot = (op - 45) % 3
            models.extend([-1] * max(0, slot + 1 - len(models)))
            models[slot] = model if model != 0xFFFFFFFF else -1
            if slot == 0:
                pos += 1
        elif op == 51:                          # manhead (u32)
            _, pos = _read_u32(data, pos)
        elif op == 52:                          # manhead2 (u32)
            _, pos = _read_u32(data, pos)
        elif op == 53:                          # womanhead (u32)
            _, pos = _read_u32(data, pos)
        elif op == 54:                          # womanhead2 (u32)
            _, pos = _read_u32(data, pos)

        elif op == 27:
            t.wearpos3, pos = _read_s8(data, pos)

        # --- Ground ops (right-click on ground) ---
        elif 30 <= op <= 34:
            s, pos = _read_string(data, pos)
            t.op[op - 30] = s

        # --- Inventory ops (right-click in inventory) ---
        elif 35 <= op <= 39:
            s, pos = _read_string(data, pos)
            t.iop[op - 35] = s

        elif op in (40, 41):
            count = data[pos]
            pos += 1
            pairs = struct.iter_unpack(">HH", data[pos:pos + count * 4])
            (t.recolor if op == 40 else t.retexture).update(pairs)
            pos += count * 4

        elif op == 42:                          # shiftclickiop
            _, pos = _read_s8(data, pos)

        elif op == 43:                          # isubop (complex)
            pos += 1                            # op index
            while True:
                sub = data[pos]; pos += 1
                if sub == 0:
                    break
                _, pos = _read_string(data, pos)

        elif op == 65:
            t.stockmarket = True
        elif op == 75:
            t.weight, pos = _read_s16(data, pos)

        elif op == 94:
            t.category, pos = _read_u16(data, pos)
        elif op == 95:                          # zan2d (skip)
            _, pos = _read_u16(data, pos)

        elif op == 97:
            t.certlink, pos = _read_u16(data, pos)
        elif op == 98:
            t.certtemplate, pos = _read_u16(data, pos)

        # --- Count obj/count (stacked appearance, skip) ---
        elif 100 <= op <= 109:
            pos += 4                            # u16 + u16

        elif 110 <= op <= 112:
            t.resize[op - 110], pos = _read_u16(data, pos)

        elif op in (125, 126):
            offset = struct.unpack_from(">bbb", data, pos)
            if op == 125:
                t.manwear_offset = offset
            else:
                t.womanwear_offset = offset
            pos += 3

        # --- Ambient / contrast / team (skip) ---
        elif op == 113 or op == 114 or op == 115:
            _, pos = _read_s8(data, pos)

        elif op == 139:
            t.boughtlink, pos = _read_u16(data, pos)
        elif op == 140:
            t.boughttemplate, pos = _read_u16(data, pos)

        elif op == 148:
            t.placeholderlink, pos = _read_u16(data, pos)
        elif op == 149:
            t.placeholdertemplate, pos = _read_u16(data, pos)

        # --- Rev-239 flag opcode (no data) ---
        elif op == 160:
            pass                                # unknown flag, ~36 items

        elif op == 161:                         # holdingWhitelist
            count, pos = _read_u16(data, pos)
            if count:
                t.holding_whitelist = struct.unpack_from(f">{count}H", data, pos)
                pos += count * 2
            else:
                t.holding_whitelist = ()

        # --- Server-side / extended opcodes ---
        elif op == 200:                         # objvar
            c = data[pos]; pos += 1
            pos += c * 2                        # skip count × u16
        elif op == 201 or op == 202 or op == 203:  # playerCost variants
            _, pos = _read_s32(data, pos)
        elif op == 204 or op == 205:            # stockMarketBuyLimit / RecalcUsers
            _, pos = _read_u16(data, pos)
        elif op == 206:                         # tradeable=false (original, kept for compat)
            t.tradeable = False
        elif op == 207:                         # respawnRate
            _, pos = _read_u16(data, pos)
        elif op == 208:                         # dummyitem
            _, pos = _read_s8(data, pos)
        elif op == 209:                         # contentGroup
            _, pos = _read_u16(data, pos)
        elif op == 210:                         # transformlink
            _, pos = _read_u16(data, pos)
        elif op == 211:                         # transformtemplate
            _, pos = _read_u16(data, pos)
        elif op == 212:
            t.weapon_category = data[pos]; pos += 1

        # --- Params ---
        elif op == 249:
            c = data[pos]; pos += 1
            for _ in range(c):
                is_str = data[pos]; pos += 1
                key = (data[pos] << 16) | (data[pos + 1] << 8) | data[pos + 2]
                pos += 3
                if is_str:
                    val, pos = _read_string(data, pos)
                else:
                    val = struct.unpack_from(">i", data, pos)[0]; pos += 4
                t.params[key] = val

        elif op == 251:                         # bronzeman flag (no payload)
            t.bronzeman = True

        else:
            logger.warning(
                f"OBJ {obj_id}: unknown opcode {op} at byte {pos - 1}, "
                f"aborting decode")
            break

    return t


def decode_all_objs(cache) -> dict[int, ObjTypeData]:
    from api.cache.cache_store import ArchiveIndex, read_group_files

    index = ArchiveIndex.parse(cache, JS5_CONFIG_ARCHIVE)
    try:
        files = read_group_files(cache, JS5_CONFIG_ARCHIVE, index, JS5_OBJ_GROUP)
    except ValueError as error:
        logger.error("Cannot load OBJ types: %s", error)
        return {}

    result = {}
    errors = 0
    equippable = 0

    for obj_id, obj_data in files.items():
        try:
            t = decode_obj(obj_id, obj_data)
            result[obj_id] = t
            if t.wearpos1 >= 0:
                equippable += 1
        except Exception as e:
            errors += 1
            if errors <= 5:
                logger.warning(f"OBJ {obj_id} decode error: {e}")

    logger.info(
        f"ObjTypeDecoder: decoded {len(result)} OBJ types "
        f"({equippable} equippable, {errors} errors)"
    )
    return result
