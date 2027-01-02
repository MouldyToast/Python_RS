"""
obj_type_decoder.py — Binary OBJ type decoder for OSRS rev-243 cache.
"""
from __future__ import annotations

import logging
import struct
from dataclasses import dataclass, field

from api.cache.cache_store import ArchiveIndex, I32, read_group_files
from api.cache.definition_reader import I16, read_params, read_u16, skip_entity_op

logger = logging.getLogger("rsprox.obj_type_decoder")

# JS5 archive / group constants (rsmod Js5Archives / Js5Configs)
JS5_CONFIG_ARCHIVE = 2
JS5_OBJ_GROUP = 10


# ---------------------------------------------------------------------------
# Decoded OBJ type
# ---------------------------------------------------------------------------

@dataclass
class ObjTypeData:
    """Server fields from one item, before template resolution."""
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


def decode_obj(obj_id: int, data: bytes) -> ObjTypeData:
    """Decode one OBJ type's binary opcode stream."""
    t = ObjTypeData(id=obj_id)
    pos = 0
    while True:
        op = data[pos]; pos += 1
        if op == 0:
            break

        if op == 44 or 51 <= op <= 54:
            if pos + I32.size > len(data):
                raise struct.error(f"truncated item model at byte {pos}")
            pos += I32.size  # inventory or head model

        # --- Name / desc ---
        elif op == 2:
            t.name, pos = _read_string(data, pos)
        elif op == 3:
            t.desc, pos = _read_string(data, pos)

        elif 4 <= op <= 8 or op in (95, 99):
            pos += 2  # 2D fields or uniform face colour
        elif op == 9:
            pos = data.index(0, pos) + 1

        # --- Core fields ---
        elif op == 11:
            t.stackable = True
        elif op == 12:
            t.cost, = I32.unpack_from(data, pos)
            pos += 4
        elif op == 13:
            t.wearpos1 = data[pos]
            pos += 1
        elif op == 14:
            t.wearpos2 = data[pos]
            pos += 1
        elif op in (15, 206):
            t.tradeable = False
        elif op == 16:
            t.members = True

        # Worn model IDs are wide in this revision. TSPS uses the
        # separate signed XYZ offsets (125/126) when composing a player.
        elif 45 <= op <= 50:
            models = t.manwear if op <= 47 else t.womanwear
            model, = I32.unpack_from(data, pos)
            pos += 4
            slot = (op - 45) % 3
            if slot >= len(models):
                models.extend((-1,) * (slot + 1 - len(models)))
            models[slot] = model
            if slot == 0:
                pos += 1  # unsigned vertical offset, distinct from XYZ below

        elif op == 27:
            t.wearpos3 = data[pos]
            pos += 1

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
            if pos + count * 4 > len(data):
                raise struct.error(f"truncated item colour pairs at byte {pos}")
            pairs = struct.iter_unpack(">HH", data[pos:pos + count * 4])
            colours = t.recolor if op == 40 else t.retexture
            colours.clear()
            colours.update(pairs)
            pos += count * 4

        elif op == 42:                          # shiftclickiop
            pos += 1

        elif op == 43:                          # isubop (complex)
            pos += 1                            # op index
            while True:
                sub = data[pos]; pos += 1
                if sub == 0:
                    break
                pos = data.index(0, pos) + 1

        elif op == 65:
            t.stockmarket = True
        elif op == 75:
            t.weight, = I16.unpack_from(data, pos)
            pos += 2

        elif op == 94:
            t.category, pos = read_u16(data, pos)

        elif op == 97:
            t.certlink, pos = read_u16(data, pos)
        elif op == 98:
            t.certtemplate, pos = read_u16(data, pos)

        # --- Count obj/count (stacked appearance, skip) ---
        elif 100 <= op <= 109:
            pos += 4                            # u16 + u16

        elif 110 <= op <= 112:
            t.resize[op - 110], pos = read_u16(data, pos)

        elif op in (125, 126):
            offset = struct.unpack_from(">bbb", data, pos)
            if op == 125:
                t.manwear_offset = offset
            else:
                t.womanwear_offset = offset
            pos += 3

        # --- Ambient / contrast / team (skip) ---
        elif 113 <= op <= 115:
            pos += 1

        elif op == 139:
            t.boughtlink, pos = read_u16(data, pos)
        elif op == 140:
            t.boughttemplate, pos = read_u16(data, pos)

        elif op == 148:
            t.placeholderlink, pos = read_u16(data, pos)
        elif op == 149:
            t.placeholdertemplate, pos = read_u16(data, pos)

        elif op == 160:
            t.stackable = False  # client mode 2, distinct from mode 1

        elif op == 161:                         # holdingWhitelist
            count, pos = read_u16(data, pos)
            t.holding_whitelist = struct.unpack_from(f">{count}H", data, pos)
            pos += count * 2

        elif op in (200, 201, 202):
            pos = skip_entity_op(data, pos, op - 200)

        # Non-conflicting server extensions.
        elif op == 203:
            pos += 4
        elif op in (204, 205, 207, 209, 210, 211):
            pos += 2
        elif op == 208:
            pos += 1
        elif op == 212:
            t.weapon_category = data[pos]; pos += 1

        elif op == 249:
            pos = read_params(data, pos, t.params)

        elif op == 251:                         # bronzeman flag (no payload)
            t.bronzeman = True

        else:
            logger.warning(
                f"OBJ {obj_id}: unknown opcode {op} at byte {pos - 1}, "
                f"aborting decode")
            break

    if t.stackable:
        t.weight = 0
    return t


def decode_all_objs(cache) -> dict[int, ObjTypeData]:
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
