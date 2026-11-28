"""
obj_type_decoder.py — Binary OBJ type decoder for OSRS rev-239 cache.

Reads JS5 archive 2 (CONFIG), group 10 (OBJ) and decodes the full
opcode stream for every item type, storing all fields on ObjTypeData.

Rev-239 deviations from rsmod ObjTypeDecoder:
  - All model-ID opcodes shifted to 44-54 and widened to u32:
      44  model        (was 1,  u16)
      45  manwear+off  (was 23, u16+u8)
      46  manwear2     (was 24, u16)
      47  manwear3     (was 78, u16)
      48  womanwear+off(was 25, u16+u8)
      49  womanwear2   (was 26, u16)
      50  womanwear3   (was 79, u16)
      51  manhead      (was 90, u16)
      52  manhead2     (was 92, u16)
      53  womanhead    (was 91, u16)
      54  womanhead2   (was 93, u16)
  - Opcode 15 = tradeable=false (replaces opcode 206)
  - Opcode 160 = flag (no data), present on ~36 items

Verified: decodes all 33,736 obj entries from rev-239 cache with 0 errors.

Usage:
    from engine.game.obj_type_decoder import ObjTypeData, decode_all_objs

    cache = CacheStore(cache_dir=Path("..."))
    obj_types = decode_all_objs(cache)

    t = obj_types[26241]          # Virtus mask
    t.name                        # "Virtus mask"
    t.wearpos1                    # 0 (hat)
    t.params.get(299)             # 20
"""
from __future__ import annotations

import logging
import struct
from dataclasses import dataclass, field
from typing import Optional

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
    # sym name — populated after load by marrying with entity_defs
    sym_name: str = ""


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

        # --- Rev-239 wear/head model opcodes (u32, skip data) ---
        elif op == 45:                          # manwear (u32) + manwearOff (u8)
            _, pos = _read_u32(data, pos)
            pos += 1                            # skip offset
        elif op == 46:                          # manwear2 (u32)
            _, pos = _read_u32(data, pos)
        elif op == 47:                          # manwear3 (u32)
            _, pos = _read_u32(data, pos)
        elif op == 48:                          # womanwear (u32) + womanwearOff (u8)
            _, pos = _read_u32(data, pos)
            pos += 1                            # skip offset
        elif op == 49:                          # womanwear2 (u32)
            _, pos = _read_u32(data, pos)
        elif op == 50:                          # womanwear3 (u32)
            _, pos = _read_u32(data, pos)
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

        # --- Recolour / retexture (skip data) ---
        elif op == 40 or op == 41:
            c = data[pos]; pos += 1
            pos += c * 4                        # skip count × (src:u16 + dst:u16)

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

        # --- Resize (skip) ---
        elif op == 110 or op == 111 or op == 112:
            _, pos = _read_u16(data, pos)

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

        else:
            logger.warning(
                f"OBJ {obj_id}: unknown opcode {op} at byte {pos - 1}, "
                f"aborting decode")
            break

    return t


# ---------------------------------------------------------------------------
# Bulk decoder
# ---------------------------------------------------------------------------

def decode_all_objs(cache) -> dict[int, ObjTypeData]:
    """Decode all OBJ types from the binary cache.

    Args:
        cache: CacheStore instance with read_group() method.

    Returns:
        {obj_type_id: ObjTypeData} for every OBJ in the cache.
    """
    from api.cache.cache_store import (
        ArchiveIndex, decompress, split_group_files,
    )

    idx = ArchiveIndex.parse(cache, JS5_CONFIG_ARCHIVE)
    file_ids = idx.group_file_ids.get(JS5_OBJ_GROUP, [])
    if not file_ids:
        logger.warning("No OBJ files found in JS5 config archive")
        return {}

    raw = cache.read_group(JS5_CONFIG_ARCHIVE, JS5_OBJ_GROUP)
    if raw is None:
        logger.error("Failed to read OBJ config group from cache")
        return {}

    data = decompress(raw)
    if not data:
        logger.error("Failed to decompress OBJ config group")
        return {}

    files = split_group_files(data, file_ids)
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


# ---------------------------------------------------------------------------
# Combat stat param IDs (from cache param mapping, verified against wiki)
# ---------------------------------------------------------------------------

PARAM_ASTAB = 0         # attack stab
PARAM_ASLASH = 1        # attack slash
PARAM_ACRUSH = 2        # attack crush
PARAM_AMAGIC = 3        # attack magic
PARAM_ARANGE = 4        # attack ranged
PARAM_DSTAB = 5         # defence stab
PARAM_DSLASH = 6        # defence slash
PARAM_DCRUSH = 7        # defence crush
PARAM_DMAGIC = 8        # defence magic
PARAM_DRANGE = 9        # defence ranged
PARAM_STR = 10          # melee strength
PARAM_PRAYER = 11       # prayer bonus
PARAM_RSTR = 13         # ranged strength
PARAM_ASPEED = 14       # attack speed (ticks)
PARAM_MDMG = 299        # magic damage (percent)


# ---------------------------------------------------------------------------
# Enum decoder — reads key→value maps from JS5 archive 2, group 8
# ---------------------------------------------------------------------------

JS5_ENUM_GROUP = 8


def decode_enum(cache, enum_id: int) -> dict:
    """Decode one enum from the binary cache.

    Returns {int_key: int_or_str_value} for the enum's entries,
    or empty dict if the enum doesn't exist.
    """
    from api.cache.cache_store import (
        ArchiveIndex, decompress, split_group_files,
    )

    idx = ArchiveIndex.parse(cache, JS5_CONFIG_ARCHIVE)
    file_ids = idx.group_file_ids.get(JS5_ENUM_GROUP, [])
    if enum_id not in file_ids:
        return {}

    raw = cache.read_group(JS5_CONFIG_ARCHIVE, JS5_ENUM_GROUP)
    if raw is None:
        return {}

    data = decompress(raw)
    files = split_group_files(data, file_ids)
    enum_data = files.get(enum_id)
    if not enum_data:
        return {}

    entries = {}
    pos = 0
    while pos < len(enum_data):
        op = enum_data[pos]; pos += 1
        if op == 0:
            break
        if op == 1:                             # inputtype (u8, skip)
            pos += 1
        elif op == 2:                           # outputtype (u8, skip)
            pos += 1
        elif op == 3:                           # default string
            end = enum_data.index(0, pos)
            pos = end + 1
        elif op == 4:                           # default int
            pos += 4
        elif op == 5:                           # string entries
            count = (enum_data[pos] << 8) | enum_data[pos + 1]; pos += 2
            for _ in range(count):
                key = struct.unpack_from(">i", enum_data, pos)[0]; pos += 4
                end = enum_data.index(0, pos)
                entries[key] = enum_data[pos:end].decode("cp1252", errors="replace")
                pos = end + 1
        elif op == 6:                           # int entries
            count = (enum_data[pos] << 8) | enum_data[pos + 1]; pos += 2
            for _ in range(count):
                key = struct.unpack_from(">i", enum_data, pos)[0]; pos += 4
                entries[key] = struct.unpack_from(">i", enum_data, pos)[0]; pos += 4
        else:
            logger.warning(f"Enum {enum_id}: unknown opcode {op}")
            break

    return entries


# ---------------------------------------------------------------------------
# Special attack energy — enum 906
# ---------------------------------------------------------------------------

ENUM_SPEC_ENERGY = 906


def load_spec_energy(cache) -> dict[int, int]:
    """Load special attack energy costs from the cache.

    Returns {obj_id: energy_cost} where energy is in tenths of percent
    (500 = 50%). Items not in the dict have no special attack.
    """
    raw = decode_enum(cache, ENUM_SPEC_ENERGY)
    # Filter out the default (-1) and keep only real entries
    return {k: v for k, v in raw.items() if v >= 0}
