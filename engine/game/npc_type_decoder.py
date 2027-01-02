"""
npc_type_decoder.py — Binary NPC type decoder for OSRS rev-243 cache.
"""
from __future__ import annotations

import logging
import struct
from dataclasses import dataclass, field
from typing import Optional

from api.cache.cache_store import (
    ArchiveIndex, I32, decompress, read_short_smart, read_smart2or4, split_group_files,
)
from api.cache.definition_reader import (
    CONDITION, SUB_ACTION, SUB_CONDITION, read_nullable_u16, read_params, read_u16,
)

logger = logging.getLogger("rsprox.npc_type_decoder")

# JS5 archive / group constants (rsmod Js5Archives / Js5Configs)
JS5_CONFIG_ARCHIVE = 2
JS5_NPC_GROUP = 9


# ---------------------------------------------------------------------------
# Decoded NPC type
# ---------------------------------------------------------------------------

@dataclass
class NpcTypeData:
    """Server fields from one NPC type."""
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
    def has_model(self) -> bool:
        return bool(self.models) and all(model_id >= 0 for model_id in self.models)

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


def decode_npc(npc_id: int, data: bytes) -> NpcTypeData:
    """Decode one NPC type's binary opcode stream."""
    t = NpcTypeData(id=npc_id)
    pos = 0
    while True:
        op = data[pos]; pos += 1
        if op == 0:
            break

        # --- Models ---
        if op in (1, 60, 61, 62):
            count = data[pos]
            pos += 1
            wide = op in (61, 62)
            model_ids = list(struct.unpack_from(f">{count}{'i' if wide else 'H'}", data, pos))
            pos += count * (4 if wide else 2)
            if op in (1, 61):
                t.models = model_ids
            else:
                t.head_models = model_ids

        # --- Name / desc ---
        elif op == 2:
            t.name, pos = _read_string(data, pos)
        elif op == 3:
            t.desc, pos = _read_string(data, pos)

        # --- Core fields ---
        elif op == 12:
            t.size = data[pos]; pos += 1
        elif op == 13:
            t.ready_anim, pos = read_u16(data, pos)
        elif op == 14:
            t.walk_anim, pos = read_u16(data, pos)
        elif op == 15:
            t.turn_left_anim, pos = read_u16(data, pos)
        elif op == 16:
            t.turn_right_anim, pos = read_u16(data, pos)
        elif op == 17:                          # directional walk anims
            t.walk_anim, pos = read_u16(data, pos)
            t.walk_back_anim, pos = read_u16(data, pos)
            t.walk_left_anim, pos = read_u16(data, pos)
            t.walk_right_anim, pos = read_u16(data, pos)
        elif op == 18:
            t.category, pos = read_u16(data, pos)

        # --- Ops (right-click options) ---
        elif 30 <= op <= 34:
            s, pos = _read_string(data, pos)
            t.ops[op - 29] = s

        # --- Recolour / retexture ---
        elif op in (40, 41):
            count = data[pos]
            pos += 1
            sources, targets = (t.recol_s, t.recol_d) if op == 40 else (t.retex_s, t.retex_d)
            sources.clear()
            targets.clear()
            for _ in range(count):
                src, pos = read_u16(data, pos)
                dst, pos = read_u16(data, pos)
                sources.append(src)
                targets.append(dst)

        # --- Combat stats ---
        elif op == 74:
            t.attack, pos = read_u16(data, pos)
        elif op == 75:
            t.defence, pos = read_u16(data, pos)
        elif op == 76:
            t.strength, pos = read_u16(data, pos)
        elif op == 77:
            t.hitpoints, pos = read_u16(data, pos)
        elif op == 78:
            t.ranged, pos = read_u16(data, pos)
        elif op == 79:
            t.magic, pos = read_u16(data, pos)

        # --- Visual flags ---
        elif op == 93:
            t.minimap = False
        elif op == 95:
            t.vislevel, pos = read_u16(data, pos)
        elif op == 97:
            t.resize_h, pos = read_u16(data, pos)
        elif op == 98:
            t.resize_v, pos = read_u16(data, pos)
        elif op == 99:
            t.always_on_top = True
            t.draw_priority = 0
        elif op in (100, 101):
            value = data[pos]
            pos += 1
            if value >= 128:
                value -= 256
            if op == 100:
                t.ambient = value
            else:
                t.contrast = value * 5

        # --- Head icon graphic (complex variable-width) ---
        elif op == 102:
            flags = data[pos]; pos += 1
            # Each occurrence replaces both arrays, including gaps before the top bit.
            icons = t.head_icon_graphic
            icons.clear()
            while flags:
                present = flags & 1
                flags >>= 1
                if not present:
                    icons.append((-1, -1))
                    continue
                # Preserve IndexError on short fields and struct.error on wide graphics.
                try:
                    graphic, pos = read_smart2or4(data, pos, nullable=True)
                except struct.error as error:
                    if data[pos] >= 128:
                        raise
                    raise IndexError("truncated NPC icon graphic") from error
                try:
                    index, pos = read_short_smart(data, pos)
                except struct.error as error:
                    raise IndexError("truncated NPC icon index") from error
                icons.append((graphic, index - 1))

        elif op == 103:
            t.turn_speed, pos = read_u16(data, pos)

        # --- Multi NPC transforms ---
        elif op in (106, 118):
            t.multi_varbit, pos = read_nullable_u16(data, pos)
            t.multi_varp, pos = read_nullable_u16(data, pos)
            t.multi_npc_default = None
            if op == 118:
                t.multi_npc_default, pos = read_nullable_u16(data, pos)
            c = data[pos]; pos += 1
            t.multi_npc = []
            for _ in range(c + 1):
                v, pos = read_nullable_u16(data, pos)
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
            t.run_anim, pos = read_u16(data, pos)
        elif op == 115:                         # run + 3 turn anims
            t.run_anim, pos = read_u16(data, pos)
            t.run_turn_back_anim, pos = read_u16(data, pos)
            t.run_turn_left_anim, pos = read_u16(data, pos)
            t.run_turn_right_anim, pos = read_u16(data, pos)

        # --- Crawl anims ---
        elif op == 116:
            t.crawl_anim, pos = read_u16(data, pos)
        elif op == 117:                         # crawl + 3 turn anims
            t.crawl_anim, pos = read_u16(data, pos)
            t.crawl_turn_back_anim, pos = read_u16(data, pos)
            t.crawl_turn_left_anim, pos = read_u16(data, pos)
            t.crawl_turn_right_anim, pos = read_u16(data, pos)

        elif op == 122:
            t.follower = True
        elif op == 123:
            t.low_priority_ops = True
        elif op == 124:
            t.overlay_height, pos = read_u16(data, pos)
        elif op == 126:
            t.footprint_size, pos = read_u16(data, pos)

        elif op in (42, 146):
            pos += 2  # uniform face colour or additional short
        elif op == 148:
            pos += 4  # sound ID and two distances
        elif op in (149, 151):
            pos += 1
        elif op == 150:
            pos += 6  # two fade curves and durations
        elif op == 152:
            pos += 6  # delays and distances
            pos += 1 + 2 * data[pos]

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
                coord = I32.unpack_from(data, pos)[0]; pos += 4
                pause = data[pos]; pos += 1
                t.patrol.append((coord, pause))
        elif op == 204:
            t.respawn_rate, pos = read_u16(data, pos)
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
            t.timer, pos = read_u16(data, pos)
        elif op == 212:
            t.respawn_dir = data[pos]; pos += 1
        elif op == 213:
            t.content_group, pos = read_u16(data, pos)
        elif op == 214:
            t.hero_count, pos = read_u16(data, pos)
        elif op == 215:
            t.regen_rate, pos = read_u16(data, pos)
        elif op == 216:                         # huntMode v2 (u16 or null)
            v, pos = read_nullable_u16(data, pos)
            if v is not None:
                t.hunt_mode = v

        elif op == 249:
            pos = read_params(data, pos, t.params)

        elif op == 251:
            index, sub_id = SUB_ACTION.unpack_from(data, pos)
            text, pos = _read_string(data, pos + SUB_ACTION.size)
            t.sub_ops[index, sub_id] = text

        elif op in (252, 253):
            if op == 253:
                index, sub_id, varp, varbit, minimum, maximum = SUB_CONDITION.unpack_from(data, pos)
                pos += SUB_CONDITION.size
                rules = t.conditional_sub_ops.setdefault((index, sub_id), [])
            else:
                index, varp, varbit, minimum, maximum = CONDITION.unpack_from(data, pos)
                pos += CONDITION.size
                rules = t.conditional_ops.setdefault(index, [])
            text, pos = _read_string(data, pos)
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
