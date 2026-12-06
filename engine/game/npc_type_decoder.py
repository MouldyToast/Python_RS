"""
npc_type_decoder.py — Binary NPC type decoder for OSRS rev-243 cache.
"""
from __future__ import annotations

import logging
import struct
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("rsprox.npc_type_decoder")

# JS5 archive / group constants (rsmod Js5Archives / Js5Configs)
JS5_CONFIG_ARCHIVE = 2
JS5_NPC_GROUP = 9


# ---------------------------------------------------------------------------
# Decoded NPC type
# ---------------------------------------------------------------------------

@dataclass
class NpcTypeData:
    """Every field from one NPC type's binary cache entry."""
    id: int
    name: str = "null"
    desc: str = ""
    size: int = 1
    # models
    models: list = field(default_factory=list)       # [int, ...] model IDs
    head_models: list = field(default_factory=list)  # [int, ...] chathead models
    # animations
    ready_anim: int = -1         # seq id, -1 = none
    walk_anim: int = -1
    turn_left_anim: int = -1
    turn_right_anim: int = -1
    walk_back_anim: int = -1
    walk_left_anim: int = -1
    walk_right_anim: int = -1
    run_anim: int = -1
    run_turn_back_anim: int = -1
    run_turn_left_anim: int = -1
    run_turn_right_anim: int = -1
    crawl_anim: int = -1
    crawl_turn_back_anim: int = -1
    crawl_turn_left_anim: int = -1
    crawl_turn_right_anim: int = -1
    # classification
    category: int = -1
    ops: dict = field(default_factory=dict)   # {1: "Talk-to", ...}
    vislevel: int = -1
    minimap: bool = True
    active: bool = True
    # visual
    resize_h: int = 128          # horizontal scale (128 = 1×)
    resize_v: int = 128          # vertical scale
    always_on_top: bool = False
    ambient: int = 0             # lighting
    contrast: int = 0
    head_icon_graphic: list = field(default_factory=list)  # [(graphic, index), ...]
    turn_speed: int = 32
    overlay_height: int = -1
    footprint_size: int = -1
    # recolour / retexture
    recol_s: list = field(default_factory=list)   # [(src, dst), ...]
    recol_d: list = field(default_factory=list)
    retex_s: list = field(default_factory=list)
    retex_d: list = field(default_factory=list)
    # multi-NPC transforms
    multi_varbit: int = -1
    multi_varp: int = -1
    multi_npc_default: Optional[int] = None       # only in opcode 118
    multi_npc: Optional[list] = None               # [int or None, ...]
    # flags
    is_clipped: bool = True
    follower: bool = False
    low_priority_ops: bool = False
    # combat stats
    attack: int = 1
    defence: int = 1
    strength: int = 1
    hitpoints: int = 10
    ranged: int = 1
    magic: int = 1
    # params
    params: dict = field(default_factory=dict)    # {int_key: int_or_str, ...}
    sub_ops: dict[tuple[int, int], str] = field(default_factory=dict)
    conditional_ops: dict[int, list[tuple[int, int, int, int, str]]] = field(default_factory=dict)
    conditional_sub_ops: dict[tuple[int, int], list[tuple[int, int, int, int, str]]] = field(default_factory=dict)
    # server-side (NOT in client cache, but stored if a modded cache has them)
    move_restrict: int = -1      # 0=Normal..5=NoMove..6=PassThru, -1=absent
    default_mode: int = -1       # 0=None,1=Wander,2=Patrol, -1=absent
    block_walk: int = -1         # 0=None,1=Npc,2=All, -1=absent
    respawn_rate: int = -1       # ticks, -1=absent (default 100)
    max_range: int = -1          # leash distance, -1=absent (default 7)
    wander_range: int = -1       # -1=absent (default 5)
    attack_range: int = -1       # -1=absent (default 1)
    hunt_range: int = -1         # aggro distance, -1=absent (default 5)
    hunt_mode: Optional[int] = None
    give_chase: bool = True
    timer: int = -1
    respawn_dir: int = -1        # 0=NW..6=S..7=SE, -1=absent
    content_group: int = -1
    hero_count: int = -1
    regen_rate: int = -1
    patrol: Optional[list] = None  # [(packed_coord, pause_delay), ...]

    draw_priority: int = 1

    @property
    def stationary(self) -> bool:
        """Heuristic: NPC has no distinct walk animation → should not
        wander.  Three cases:
          1. walkAnim missing (-1) — NPC was never given a walk
             animation (Martina Scorsby, Mime, scenery, null entries)
          2. readyAnim == walkAnim — both set to the same seq, meaning
             the NPC just plays its idle pose while "walking" (fishing
             spots, banker stalls)
        """
        if self.walk_anim < 0:
            return True            # no walk anim → can't walk
        return self.ready_anim == self.walk_anim


# ---------------------------------------------------------------------------
# Opcode stream decoder
# ---------------------------------------------------------------------------

def _read_string(data: bytes, pos: int) -> tuple[str, int]:
    """Read a null-terminated CP-1252 string."""
    end = data.index(0, pos)
    return data[pos:end].decode("cp1252", errors="replace"), end + 1


def _read_u16(data: bytes, pos: int) -> tuple[int, int]:
    return (data[pos] << 8) | data[pos + 1], pos + 2


def _read_u16_or_null(data: bytes, pos: int) -> tuple[Optional[int], int]:
    """Read u16; 0xFFFF = null/absent."""
    v = (data[pos] << 8) | data[pos + 1]
    return (None if v == 0xFFFF else v), pos + 2


def _read_s8(data: bytes, pos: int) -> tuple[int, int]:
    v = data[pos]
    return (v - 256 if v >= 128 else v), pos + 1


def decode_npc(npc_id: int, data: bytes) -> NpcTypeData:
    """Decode one NPC type's binary opcode stream."""
    t = NpcTypeData(id=npc_id)
    pos = 0
    length = len(data)

    while pos < length:
        op = data[pos]; pos += 1
        if op == 0:
            break

        # --- Models ---
        if op == 1:                             # models: u8 count + count×u16
            c = data[pos]; pos += 1
            for _ in range(c):
                v, pos = _read_u16(data, pos)
                t.models.append(v)
        elif op == 61:                          # rev-239: models as u32
            c = data[pos]; pos += 1
            for _ in range(c):
                v = struct.unpack_from(">I", data, pos)[0]; pos += 4
                t.models.append(v)

        # --- Name / desc ---
        elif op == 2:
            t.name, pos = _read_string(data, pos)
        elif op == 3:
            t.desc, pos = _read_string(data, pos)

        # --- Core fields ---
        elif op == 12:
            t.size = data[pos]; pos += 1
        elif op == 13:
            t.ready_anim, pos = _read_u16(data, pos)
        elif op == 14:
            t.walk_anim, pos = _read_u16(data, pos)
        elif op == 15:
            t.turn_left_anim, pos = _read_u16(data, pos)
        elif op == 16:
            t.turn_right_anim, pos = _read_u16(data, pos)
        elif op == 17:                          # directional walk anims
            t.walk_anim, pos = _read_u16(data, pos)
            t.walk_back_anim, pos = _read_u16(data, pos)
            t.walk_left_anim, pos = _read_u16(data, pos)
            t.walk_right_anim, pos = _read_u16(data, pos)
        elif op == 18:
            t.category, pos = _read_u16(data, pos)

        # --- Ops (right-click options) ---
        elif 30 <= op <= 34:
            s, pos = _read_string(data, pos)
            t.ops[op - 29] = s

        # --- Recolour / retexture ---
        elif op == 40:
            c = data[pos]; pos += 1
            for _ in range(c):
                src, pos = _read_u16(data, pos)
                dst, pos = _read_u16(data, pos)
                t.recol_s.append(src)
                t.recol_d.append(dst)
        elif op == 41:
            c = data[pos]; pos += 1
            for _ in range(c):
                src, pos = _read_u16(data, pos)
                dst, pos = _read_u16(data, pos)
                t.retex_s.append(src)
                t.retex_d.append(dst)

        # --- Head models ---
        elif op == 60:                          # head: u8 count + count×u16
            c = data[pos]; pos += 1
            for _ in range(c):
                v, pos = _read_u16(data, pos)
                t.head_models.append(v)
        elif op == 62:                          # rev-239: head as u32
            c = data[pos]; pos += 1
            for _ in range(c):
                v = struct.unpack_from(">I", data, pos)[0]; pos += 4
                t.head_models.append(v)

        # --- Combat stats ---
        elif op == 74:
            t.attack, pos = _read_u16(data, pos)
        elif op == 75:
            t.defence, pos = _read_u16(data, pos)
        elif op == 76:
            t.strength, pos = _read_u16(data, pos)
        elif op == 77:
            t.hitpoints, pos = _read_u16(data, pos)
        elif op == 78:
            t.ranged, pos = _read_u16(data, pos)
        elif op == 79:
            t.magic, pos = _read_u16(data, pos)

        # --- Visual flags ---
        elif op == 93:
            t.minimap = False
        elif op == 95:
            t.vislevel, pos = _read_u16(data, pos)
        elif op == 97:
            t.resize_h, pos = _read_u16(data, pos)
        elif op == 98:
            t.resize_v, pos = _read_u16(data, pos)
        elif op == 99:
            t.always_on_top = True
            t.draw_priority = 0
        elif op == 100:
            t.ambient, pos = _read_s8(data, pos)
        elif op == 101:
            v, pos = _read_s8(data, pos)
            t.contrast = v * 5

        # --- Head icon graphic (complex variable-width) ---
        elif op == 102:
            flags = data[pos]; pos += 1
            count = 0; bits = flags
            while bits:
                bits >>= 1; count += 1
            for i in range(count):
                if flags & (1 << i):
                    # readNullableLargeSmart → graphic
                    if data[pos] < 128:
                        graphic, pos = _read_u16(data, pos)
                    else:
                        graphic = struct.unpack_from(">I", data, pos)[0] & 0x7FFFFFFF
                        pos += 4
                    # readUnsignedSmallSmartPlusOne → index
                    if data[pos] < 128:
                        icon_idx = data[pos] - 1; pos += 1
                    else:
                        icon_idx = ((data[pos] << 8) | data[pos + 1]) - 32769
                        pos += 2
                    t.head_icon_graphic.append((graphic, icon_idx))

        elif op == 103:
            t.turn_speed, pos = _read_u16(data, pos)

        # --- Multi NPC transforms ---
        elif op in (106, 118):
            t.multi_varbit, pos = _read_u16_or_null(data, pos)
            t.multi_varp, pos = _read_u16_or_null(data, pos)
            if op == 118:
                t.multi_npc_default, pos = _read_u16_or_null(data, pos)
            c = data[pos]; pos += 1
            t.multi_npc = []
            for _ in range(c + 1):
                v, pos = _read_u16_or_null(data, pos)
                t.multi_npc.append(v)

        elif op == 107:
            t.active = False
        elif op == 109:
            t.is_clipped = False

        elif op == 111:
            t.draw_priority = 2
        elif op in (130, 145, 147):
            pass

        # --- Run anims ---
        elif op == 114:
            t.run_anim, pos = _read_u16(data, pos)
        elif op == 115:                         # run + 3 turn anims
            t.run_anim, pos = _read_u16(data, pos)
            t.run_turn_back_anim, pos = _read_u16(data, pos)
            t.run_turn_left_anim, pos = _read_u16(data, pos)
            t.run_turn_right_anim, pos = _read_u16(data, pos)

        # --- Crawl anims ---
        elif op == 116:
            t.crawl_anim, pos = _read_u16(data, pos)
        elif op == 117:                         # crawl + 3 turn anims
            t.crawl_anim, pos = _read_u16(data, pos)
            t.crawl_turn_back_anim, pos = _read_u16(data, pos)
            t.crawl_turn_left_anim, pos = _read_u16(data, pos)
            t.crawl_turn_right_anim, pos = _read_u16(data, pos)

        elif op == 122:
            t.follower = True
        elif op == 123:
            t.low_priority_ops = True
        elif op == 124:
            t.overlay_height, pos = _read_u16(data, pos)
        elif op == 126:
            t.footprint_size, pos = _read_u16(data, pos)

        # --- Server-side opcodes 200-216 ---
        elif op == 200:
            t.move_restrict = data[pos]; pos += 1
        elif op == 201:
            t.default_mode = data[pos]; pos += 1
        elif op == 202:
            t.block_walk = data[pos]; pos += 1
        elif op == 203:                         # patrol waypoints
            c = data[pos]; pos += 1
            t.patrol = []
            for _ in range(c + 1):
                coord = struct.unpack_from(">i", data, pos)[0]; pos += 4
                pause = data[pos]; pos += 1
                t.patrol.append((coord, pause))
        elif op == 204:
            t.respawn_rate, pos = _read_u16(data, pos)
        elif op == 205:
            t.max_range = data[pos]; pos += 1
        elif op == 206:
            t.wander_range = data[pos]; pos += 1
        elif op == 207:
            t.attack_range = data[pos]; pos += 1
        elif op == 208:
            t.hunt_range = data[pos]; pos += 1
        elif op == 209:                         # huntMode (deprecated u8)
            t.hunt_mode = data[pos]; pos += 1
        elif op == 210:
            t.give_chase = False
        elif op == 211:
            t.timer, pos = _read_u16(data, pos)
        elif op == 212:
            t.respawn_dir = data[pos]; pos += 1
        elif op == 213:
            t.content_group, pos = _read_u16(data, pos)
        elif op == 214:
            t.hero_count, pos = _read_u16(data, pos)
        elif op == 215:
            t.regen_rate, pos = _read_u16(data, pos)
        elif op == 216:                         # huntMode v2 (u16 or null)
            v, pos = _read_u16_or_null(data, pos)
            if v is not None:
                t.hunt_mode = v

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

        # NPC entity ops use their own layouts (RuneLite NpcLoader / EntityOpsLoader).
        elif op == 251:
            index, sub_id = struct.unpack_from(">BB", data, pos)
            text, pos = _read_string(data, pos + 2)
            t.sub_ops[index, sub_id] = text

        elif op == 252 or op == 253:
            index = data[pos]
            pos += 1
            if op == 253:
                sub_id, pos = _read_u16(data, pos)
                rules = t.conditional_sub_ops.setdefault((index, sub_id), [])
            else:
                rules = t.conditional_ops.setdefault(index, [])
            varp, varbit, minimum, maximum = struct.unpack_from(">HHii", data, pos)
            text, pos = _read_string(data, pos + 12)
            rules.append((varp, varbit, minimum, maximum, text))

        else:
            logger.warning(
                f"NPC {npc_id}: unknown opcode {op} at byte {pos - 1}, "
                f"aborting decode")
            break

    return t


# ---------------------------------------------------------------------------
# Bulk decoder
# ---------------------------------------------------------------------------

def decode_all_npcs(cache) -> dict[int, NpcTypeData]:
    """Decode all NPC types from the binary cache.

    Args:
        cache: CacheStore instance with read_group() method.

    Returns:
        {npc_type_id: NpcTypeData} for every NPC in the cache.
    """
    from api.cache.cache_store import (
        ArchiveIndex, decompress, split_group_files,
    )

    idx = ArchiveIndex.parse(cache, JS5_CONFIG_ARCHIVE)
    file_ids = idx.group_file_ids.get(JS5_NPC_GROUP, [])
    if not file_ids:
        logger.warning("No NPC files found in JS5 config archive")
        return {}

    raw = cache.read_group(JS5_CONFIG_ARCHIVE, JS5_NPC_GROUP)
    if raw is None:
        logger.error("Failed to read NPC config group from cache")
        return {}

    data = decompress(raw)
    if not data:
        logger.error("Failed to decompress NPC config group")
        return {}

    files = split_group_files(data, file_ids)
    result = {}
    errors = 0
    stationary_count = 0

    for npc_id, npc_data in files.items():
        try:
            t = decode_npc(npc_id, npc_data)
            result[npc_id] = t
            if t.stationary:
                stationary_count += 1
        except Exception as e:
            errors += 1
            if errors <= 5:
                logger.warning(f"NPC {npc_id} decode error: {e}")

    logger.info(
        f"NpcTypeDecoder: decoded {len(result)} NPC types "
        f"({stationary_count} stationary, {errors} errors)"
    )
    return result
