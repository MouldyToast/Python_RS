# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/entity/Npc.kt (movement restrictions)
"""
npc_world.py - world NPC registry: spawn loading, wander movement,
per-tick state used by npc_info.py and interaction_dispatcher.py.

Spawn source: cache maps archive (5), mapsquare group (mx<<8)|mz, FILE 2.
Binary format (verified against rsmod MapNpcListDecoder.kt +
MapNpcDefinition.kt):

    g2(count)                - number of spawns in the square
    count × g4(packed)       - big-endian packed int32 per spawn

    packed bits  0-15 : npc type id      (dump.npc id)
                16-21 : local Z (0-63)
                22-27 : local X (0-63)
                28-29 : level (0-3)

World slot indices: every live NPC occupies a slot 1..65534. NPC_INFO and
the OPNPC packets reference this slot index, NOT the type id. 0xFFFF is
the protocol terminator so it's never assigned.

Movement (rsmod NpcMovementProcessor / wander mode, simplified): each
tick, an idle NPC has a small chance to take one walk step to a random
adjacent tile, constrained to its spawn wander radius and validated
against the shared CollisionFlagMap via StepValidator.can_travel - the
same collision the player pathfinder uses. The step is recorded as
(moved_dir, WALK) for npc_info to encode that tick.

Direction encoding (verified against rsprot NpcCellOpcodes.kt):
    NW=0  N=1  NE=2  W=3  E=4  SW=5  S=6  SE=7
"""

import math
import logging
import random
import struct
from time import monotonic
from dataclasses import dataclass, field

from engine.game.entity.npc.npc_uid import NpcUid
from engine.game.entity.npc_avatar import NpcAvatar
from engine.game.entity.pathing_entity import AvatarCoordinate, PathingEntity, advance_active_coroutine
from engine.map.coord_grid import CoordGrid
from engine.routefinder.step_validator import StepValidator
from engine.game.movement.move_restrict import collision_strategy
from or_cache.types.move_restrict import MoveRestrict
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey

logger = logging.getLogger("rsprox.npcworld")

# (dx, dz) → 3-bit direction opcode, from rsprot NpcCellOpcodes.kt
DIR_OPCODE = {
    (-1,  1): 0, (0,  1): 1, (1,  1): 2,
    (-1,  0): 3,             (1,  0): 4,
    (-1, -1): 5, (0, -1): 6, (1, -1): 7,
}
# low-res "angle" 3-bit index → client angle table (same indices; index 6
# = angle 0 = facing south). Used as the initial facing on add.
DEFAULT_ADD_DIRECTION = 6   # south, angle 0

# Client angle (0-2047, from npc_spawns.json face_direction) → 3-bit dir opcode.
# angle 0 = south, increases counter-clockwise in 256 steps.
_ANGLE_TO_DIR = {
    0: 6, 256: 5, 512: 3, 768: 0,
    1024: 1, 1280: 2, 1536: 4, 1792: 7,
}

MOVE_NONE = 0
MOVE_WALK = 1

# rsmod NpcTypeBuilder.DEFAULT_REGEN_RATE = 100 ticks (line 246) - every
# NPC uses the default; no npcs.toml overrides exist for regen_rate.
NPC_REGEN_RATE = 100


def decode_npc_spawn_file(data, mx, mz):
    """Decode mapsquare FILE 2 → [(npc_type_id, world_x, world_z, level)].

    Format per rsmod MapNpcListDecoder: g2 count + count × g4 packed.
    """
    if not data or len(data) < 2:
        return []
    (count,) = struct.unpack_from(">H", data, 0)
    spawns = []
    off = 2
    for _ in range(count):
        if off + 4 > len(data):
            logger.warning(
                f"npc spawn file truncated in square ({mx},{mz})")
            break
        (packed,) = struct.unpack_from(">i", data, off)
        off += 4
        npc_id = packed & 0xFFFF
        local_z = (packed >> 16) & 0x3F
        local_x = (packed >> 22) & 0x3F
        level = (packed >> 28) & 0x3
        spawns.append((npc_id, mx * 64 + local_x, mz * 64 + local_z, level))
    return spawns


class _NpcDefinition:
    """Keep type replacements and the active avatar footprint together."""

    def __get__(self, npc, owner):
        if npc is None:
            raise AttributeError("Npc requires a definition argument")
        return npc._definition

    def __set__(self, npc, definition):
        npc._definition = definition
        npc.avatar.size = getattr(definition, "size", 1)


@dataclass
class Npc(PathingEntity):
    slot_id: int = field()      # Require the inherited slot as the first spawn argument.
    avatar: NpcAvatar = field(default_factory=lambda: NpcAvatar(1), init=False, repr=False)
    type_id: int                # dump.npc id
    defn: object = _NpcDefinition()  # EntityDef from entity_defs (may be None)
    spawn_x: int
    spawn_z: int
    level: int = field()  # Required spawn argument, stored through PathingEntity.level.
    wander_radius: int = 5
    move_restrict: MoveRestrict = field(default=MoveRestrict.Normal, kw_only=True)
    movement_locked: bool = False   # stationary boss - no chase, no step-away
    no_face_target: bool = False    # True = combat never face-locks this NPC
                                    # onto a player (stationary bosses like
                                    # Zebak that must face a fixed direction)

    cur_x: int = AvatarCoordinate("x", 0)
    cur_z: int = AvatarCoordinate("z", 0)
    # per-tick outputs consumed by npc_info
    moved: int = MOVE_NONE      # MOVE_NONE | MOVE_WALK this tick
    move_dir: int = 0           # 3-bit dir opcode when moved
    # extended-info requests (one-shot, cleared after encode)
    say_text: str = None
    visible_ops: int = None     # one-shot VisibleOps bitmask (0b11111 = all)
                                # sent via NPC_INFO EXT_OPS block; None = skip
    anim_id: int = None         # sequence to play (0xFFFF = reset)
    render_sequence: tuple | None = None
    anim_delay: int = 0
    anim_priority: int = 0      # priority for this tick's pending sequence
    # interaction bookkeeping
    face_index: int = None
        # one-shot FACE_PATHINGENTITY request (npc_info FACING block):
        # None = no block this tick, -1 = reset the face-lock,
        # >= 0 = PLAYER index to face-lock onto (cleared each tick;
        # the lock itself persists client-side until reset)
    teleport_jump: bool | None = None
    pending_exact_move: tuple[int, int, int, int, int] | None = None
    pending_face_tile: tuple[int, int] | None = None
    face_angle: tuple[int, bool] | None = None  # held until released by content
    # combat (combat.py) - hp lazily initialized on first engagement
    hp: int = 0                 # current hitpoints (0 = uninitialized)
    max_hp: int = 0             # NpcCombatDef.hitpoints once engaged
    dead: bool = False          # playing death anim / awaiting respawn
    spawn_generation: int = 0   # distinguishes lives of a reused NPC object
    drops_loot: bool = True
    hitsplats: list = field(default_factory=list)
        # one-shot [(hitmark_type, value, delay), ...] - encoded by the
        # npc_info HITMARKS block, cleared by clear_tick_state
    headbar: object = None      # one-shot (headbar_type, fill 0..30)
    last_targeted_tick: int = -1000
        # world tick when a player last targeted this NPC - freezes
        # wander while in combat (combat.py re-marks it every tick)
    # NvP retaliation (Session B) - all owned by combat.py:
    target_index: int = None    # player index this NPC is attacking
    action_delay: int = 0       # absolute tick of the next allowed swing
                                # (rsmod Npc.actionDelay vs mapClock)
    escaping: bool = False      # PlayerEscape mode: retreating from the
                                # player toward its spawn leash boundary
    escape_target_index: int | None = None
    blocked_ticks: int = 0      # consecutive escape ticks without a
                                # step (rsmod cyclesWithoutMovement)
    regen_clock: int = 0        # rsmod Npc.regenClock - counts DOWN to 0;
                                # starts at 0 so the first regen fires on
                                # the first process (NpcRegenProcessor.kt)
    under_player: bool = False  # True on the tick the NPC first detects
                                # overlap; step away on the NEXT tick.
    # R3 - combat tracking vars (OpenRune NpcProperties.kt varn delegates)
    last_combat: int = 0            # varn.lastcombat - tick when player last
                                    # hit this NPC (queueCombatRetaliate)
    aggressive_player: int = -1     # varn.aggressive_player - player index
                                    # who last hit this NPC
    attacking_player: int = -1      # varn.attacking_player - player index
                                    # this NPC is currently swinging at
    last_attack: int = 0            # varn.lastattack - tick when this NPC
                                    # last swung at a player
    # R4 - retaliate queue (moved from CombatState to NPC entity)
    # Each entry: (slot_id, fire_tick). OpenRune: Npc.queue("queue.com_retaliate_player", delay)
    retaliate_queue: list = field(default_factory=list)
    # Per-instance mutable stat levels - lazily initialized on first
    # drain from the immutable NpcCombatDefs base values. None means
    # "use base stats". Reset to None on respawn.
    # Keys: "attack", "strength", "defence", "magic", "ranged"
    levels: dict = None
    defence_bonus_overrides: dict = field(default_factory=dict)
    soul_rend_base_magic_defence: int | None = None
    soul_rend_damage: int = 0
    # NPC freeze state (Ancient Magicks ice spells, bind/snare/
    # entangle, ZGS Ice Cleave). Absolute tick values; 0 = clear.
    # Post-freeze immunity is IMPLICIT (frozen_until +
    # NPC_FREEZE_IMMUNITY_TICKS); freeze_immune_until is the explicit
    # channel for early unfreeze and scripted boss immunity.
    frozen_until: int = 0
    freeze_immune_until: int = 0
    last_direction: int = DEFAULT_ADD_DIRECTION
                                    # 3-bit NPC dir opcode of the last walk
                                    # step (6 = south, the client default -
                                    # rsprot NpcAvatar direction table).
                                    # PERSISTS across ticks (not touched by
                                    # clear_tick_state) so the NPC_INFO
                                    # first-add shows the true facing.

    _uid: NpcUid = field(default=NpcUid.NULL, init=False, repr=False, compare=False)

    @property
    def uid(self) -> NpcUid:
        return self._uid

    def assign_uid(self) -> None:
        if not self.is_slot_assigned:
            raise RuntimeError("NPC slot must be assigned before uid")
        self._uid = NpcUid.from_slot(self.slot_id, self.type_id)

    def clear_uid(self) -> None:
        self._uid = NpcUid.NULL

    @property
    def can_process(self) -> bool:
        return self.is_not_delayed and self.is_visible

    @property
    def collision_strategy(self):
        return collision_strategy(self.move_restrict)

    def __post_init__(self):
        self.coords = CoordGrid.from_coords(self.spawn_x, self.spawn_z, self.level)

    @property
    def name(self):
        return self.defn.name if self.defn is not None else f"npc_{self.type_id}"

    def face_tile(self, x, z):
        """Turn once towards an absolute world tile."""
        if not (0 <= x <= 16383 and 0 <= z <= 16383):
            raise ValueError("NPC face-tile coordinates must be in 0..16383")
        self.pending_face_tile = (x, z)

    def set_face_angle(self, angle, instant=True):
        self.face_angle = None if angle is None else (angle & 2047, instant)

    @property
    def combat_face_target(self):
        return None if self.no_face_target else self.target_index

    def has_extended_info(self):
        return (self.say_text is not None or self.anim_id is not None
                or bool(self.hitsplats) or self.headbar is not None
                or self.face_index is not None or self.face_angle is not None
                or self.pending_face_tile is not None or self.pending_exact_move is not None
                or self.visible_ops is not None)

    def clear_tick_state(self):
        self.moved = MOVE_NONE
        self.move_dir = 0
        self.say_text = None
        self.visible_ops = None
        if self.anim_id is not None:
            self.render_sequence = (monotonic(), self.anim_id, self.anim_delay)
        self.anim_id = None
        self.anim_delay = 0
        self.anim_priority = 0
        self.hitsplats = []
        self.headbar = None
        self.face_index = None
        self.pending_face_tile = None
        self.teleport_jump = None
        self.pending_exact_move = None


# ── Per-NPC mutable stat helpers ───────────────────────────────────────
# OpenRune NPCs carry mutable stat fields that shadow the type-level
# base stats. These helpers provide the same pattern: lazy-init on
# first drain, read effective (drained or base), reset on death.

_STAT_FIELDS = ("attack", "strength", "defence", "magic", "ranged")


def npc_effective_level(npc, defs, stat):
    """Return the NPC's current effective level for `stat`.
    If the NPC has been drained, returns the drained value;
    otherwise returns the immutable base from NpcCombatDefs."""
    if npc.levels is not None and stat in npc.levels:
        return npc.levels[stat]
    return getattr(defs, stat)


def drain_npc_level(npc, defs, stat, amount):
    """Drain `amount` from the NPC's `stat`, flooring at 0.
    Lazily initializes the mutable levels dict on first drain.
    Returns the amount actually drained (may be less if near 0).

    A stat outside _STAT_FIELDS is a no-op returning 0. NPCs carry no
    prayer level here (dump.npc exposes attack/strength/defence/
    hitpoints/magic/ranged only), so the BGS drain order can list
    "prayer" in its real OSRS position - correctly contributing
    nothing against an NPC, and already literally right when the PvP
    path lands. Without this guard the "prayer" step would raise
    AttributeError on getattr(defs, "prayer")."""
    if stat not in _STAT_FIELDS:
        return 0
    if npc.levels is None:
        npc.levels = {s: getattr(defs, s) for s in _STAT_FIELDS}
    current = npc.levels.get(stat, getattr(defs, stat))
    actual = min(current, amount)
    npc.levels[stat] = current - actual
    return actual


# ── Per-NPC freeze helpers ─────────────────────────────────────────────
# Mirrors the player-side pattern in combat_effects.py (frozen_until /
# freeze_immune_until / FREEZE_IMMUNITY_TICKS) for NPC targets of
# Ancient Magicks ice spells, bind/snare/entangle, and the ZGS
# "Ice Cleave" special.

NPC_FREEZE_IMMUNITY_TICKS = 5   # == combat_effects.FREEZE_IMMUNITY_TICKS
                                # (OSRS: 5 ticks / 3s after a hold ends)


def is_npc_frozen(npc, tick):
    """True while a freeze is active."""
    return npc.frozen_until > tick


def is_npc_freeze_immune(npc, tick):
    """True during the implicit post-freeze window (frozen_until +
    NPC_FREEZE_IMMUNITY_TICKS) or under explicit scripted immunity
    (freeze_immune_until - set by unfreeze_npc or boss scripts;
    e.g. an instance script can pin it high to make a boss
    unfreezable)."""
    if npc.frozen_until > 0 and \
            tick < npc.frozen_until + NPC_FREEZE_IMMUNITY_TICKS:
        return True
    return npc.freeze_immune_until > tick


def freeze_npc(npc, ticks, tick):
    """Freeze the NPC for `ticks`. Returns False (no-op) if already
    frozen or immune - the OSRS re-hold rule: a held target can't be
    held again until the current hold expires AND the immunity window
    passes. Movement is blocked by the guards in _process_wander and
    combat_nvp (_npc_chase_step / _npc_escape_step / _npc_step_away);
    scripted movement via step_npc is deliberately NOT blocked, so
    instance scripts (ToA croc push, wave lines) keep working."""
    if is_npc_frozen(npc, tick) or is_npc_freeze_immune(npc, tick):
        return False
    npc.frozen_until = tick + ticks
    return True


def unfreeze_npc(npc, tick):
    """Release a freeze early and start the immunity window."""
    npc.frozen_until = 0
    npc.freeze_immune_until = tick + NPC_FREEZE_IMMUNITY_TICKS


def _npcs_in_range(npcs, zone_index, x, z, level, distance):
    out = []
    min_x = max(0, (x - distance) // ZoneGrid.LENGTH)
    max_x = min(ZoneKey.X_BIT_MASK, (x + distance) // ZoneGrid.LENGTH)
    min_z = max(0, (z - distance) // ZoneGrid.LENGTH)
    max_z = min(ZoneKey.Z_BIT_MASK, (z + distance) // ZoneGrid.LENGTH)
    for zx in range(min_x, max_x + 1):
        for zz in range(min_z, max_z + 1):
            zone = ZoneKey.from_zone(zx, zz, level)
            for idx in zone_index.get(zone.packed, ()):
                npc = npcs.get(idx)
                if npc is None:
                    continue
                if (abs(npc.cur_x - x) <= distance
                        and abs(npc.cur_z - z) <= distance):
                    out.append(idx)
    return [npcs[idx] for idx in sorted(out)]


@dataclass(frozen=True, slots=True)
class NpcUpdate:
    index: int
    type_id: int
    cur_x: int
    cur_z: int
    last_direction: int
    moved: int
    move_dir: int
    visible_ops: int | None
    say_text: str | None
    face_index: int | None
    combat_face_target: int | None
    face_angle: tuple[int, bool] | None
    pending_face_tile: tuple[int, int] | None
    teleport_jump: bool | None
    pending_exact_move: tuple[int, int, int, int, int] | None
    anim_id: int | None
    anim_delay: int
    hitsplats: tuple
    headbar: tuple | None
    extended: bool

    def has_extended_info(self):
        return self.extended


class NpcUpdateSnapshot:
    """NPC positions, membership, and one-shot updates for observer encoding."""

    def __init__(self, npcs, zone_index):
        self._npcs = {
            idx: NpcUpdate(
                index=npc.slot_id, type_id=npc.type_id, cur_x=npc.cur_x, cur_z=npc.cur_z,
                last_direction=npc.last_direction, moved=npc.moved, move_dir=npc.move_dir,
                visible_ops=npc.visible_ops, say_text=npc.say_text, face_index=npc.face_index,
                combat_face_target=npc.combat_face_target,
                face_angle=npc.face_angle, pending_face_tile=npc.pending_face_tile,
                pending_exact_move=npc.pending_exact_move, teleport_jump=npc.teleport_jump,
                anim_id=npc.anim_id, anim_delay=npc.anim_delay, hitsplats=tuple(npc.hitsplats),
                headbar=tuple(npc.headbar) if npc.headbar is not None else None,
                extended=npc.has_extended_info(),
            )
            for idx, npc in npcs.items()
        }
        self._zone_index = {key: frozenset(indices) for key, indices in zone_index.items()
                            if indices}

    def get(self, index):
        return self._npcs.get(index)

    def npcs_in_range(self, x, z, level, distance):
        return _npcs_in_range(self._npcs, self._zone_index, x, z, level, distance)


class NpcWorld:
    """All live NPCs, indexed by world slot and by zone for range queries."""

    # Wander tuning (rsmod defaults are similar: infrequent single steps)
    WANDER_CHANCE = 0.08        # per NPC per tick

    def __init__(self, collision=None, entity_defs=None, npc_types=None):
        # npc_types: dict[int, NpcTypeData] from npc_type_decoder.decode_all_npcs()
        self.on_delete = None
        self.npc_types = npc_types or {}
        self.entity_defs = entity_defs      # EntityDefs or None
        self.collision = collision          # CollisionFlagMap (shared)
        self.npcs = {}                      # {index: Npc}
        self._next_index = 1
        self._spawned_squares = set()       # dedupe map squares
        self._zone_index: dict[int, set[int]] = {}
        self.tick = 0                       # map clock for the current cycle
        self._respawn_queue = []            # [(npc, due_tick), ...]

    # ------------------------------------------------------------------
    # Spawning
    # ------------------------------------------------------------------
    def sync_spawns(self, map_loader):
        """Consume newly decoded spawns from map_loader.npc_spawns.

        map_loader (patched) appends [(square_key, npc_id, x, z, level)]
        as squares load; this is idempotent per square.
        """
        pending = getattr(map_loader, "npc_spawns", None)
        if not pending:
            return 0
        added = 0
        for square_key, npc_id, x, z, level in pending:
            if square_key in self._spawned_squares:
                continue
            added += self._spawn(npc_id, x, z, level)
        for square_key, *_ in pending:
            self._spawned_squares.add(square_key)
        pending.clear()
        if added:
            logger.info(f"NpcWorld: spawned {added} NPCs "
                        f"({len(self.npcs)} total)")
        return added

    def _spawn(self, npc_id, x, z, level, *,
               stationary=None, face_direction=None):
        if self._next_index >= 0xFFFF:
            logger.warning("NPC index space exhausted")
            return 0
        defn = self.entity_defs.npcs.get(npc_id) if self.entity_defs else None
        npc = Npc(slot_id=self._next_index, type_id=npc_id, defn=defn,
                  spawn_x=x, spawn_z=z, level=level)
        # Apply binary-cache-derived movement data
        npc_type = self.npc_types.get(npc_id)
        restriction = getattr(npc_type, "move_restrict", -1)
        if restriction != -1:
            npc.move_restrict = MoveRestrict(restriction)
        if npc_type is not None and npc_type.stationary:
            npc.wander_radius = 0
        # JSON-captured overrides (from npc_spawns plugin)
        if stationary is True:
            npc.wander_radius = 0
        if face_direction is not None:
            npc.last_direction = _ANGLE_TO_DIR.get(face_direction,
                                                   DEFAULT_ADD_DIRECTION)
            if npc_type is not None and npc_type.turn_speed == 0 and npc.wander_radius == 0:
                npc.set_face_angle(face_direction)
        zone = ZoneKey.from_absolute(x, z, level)
        self._next_index += 1
        self.npcs[npc.slot_id] = npc
        self._zone_add(npc, zone)
        return 1

    def load_spawn_json(self, path):
        """Load spawns from extract_rsmod_spawns.py output.

        Format: [{"npc_id": int, "x": int, "z": int, "level": int,
                  "name": str (optional, informational)}, ...]
        """
        import json
        from pathlib import Path as _Path
        p = _Path(path)
        if not p.exists():
            logger.warning(f"spawn file not found: {p}")
            return 0
        entries = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        added = 0
        for e in entries:
            added += self._spawn(e["npc_id"], e["x"], e["z"],
                                 e.get("level", 0),
                                 stationary=e.get("stationary"),
                                 face_direction=e.get("face_direction"))
        logger.info(f"NpcWorld: loaded {added} spawns from {p.name} "
                    f"({len(self.npcs)} total)")
        return added

    # ------------------------------------------------------------------
    # Zone index for range queries
    # ------------------------------------------------------------------
    def _zone_add(self, npc, zone: ZoneKey):
        self._zone_index.setdefault(zone.packed, set()).add(npc.slot_id)
        npc.last_processed_zone = zone

    def _zone_del(self, npc):
        zone = npc.last_processed_zone
        indices = self._zone_index.get(zone.packed)
        if indices is not None:
            indices.discard(npc.slot_id)
            if not indices:
                del self._zone_index[zone.packed]

    def _zone_move(self, npc):
        if self.get(npc.slot_id) is not npc:
            return
        zone = ZoneKey.from_absolute(npc.cur_x, npc.cur_z, npc.level)
        if zone != npc.last_processed_zone:
            self._zone_del(npc)
            self._zone_add(npc, zone)

    def npcs_in_range(self, x, z, level, distance=15):
        """All NPCs within `distance` tiles (chebyshev) of (x, z, level)."""
        return _npcs_in_range(self.npcs, self._zone_index, x, z, level, distance)

    def prepare_updates(self):
        """Capture one protocol view shared by all NPC observers this cycle."""
        return NpcUpdateSnapshot(self.npcs, self._zone_index)

    def get(self, index):
        return self.npcs.get(index)

    # ------------------------------------------------------------------
    # Death / respawn (combat.py) - the Npc object and its world index
    # persist across the cycle. While absent from self.npcs, NPC_INFO
    # naturally encodes a removal for observers; on respawn the NPC
    # re-enters as a fresh low-res add at its spawn tile.
    # ------------------------------------------------------------------
    def despawn(self, npc, respawn_ticks):
        # A kill hook may already have released the room and this slot.
        if self.get(npc.slot_id) is not npc:
            return
        self._zone_del(npc)
        self.npcs.pop(npc.slot_id, None)
        npc.hidden = True
        self._respawn_queue.append((npc, self.tick + respawn_ticks))

    def delete(self, npc):
        """Permanently remove an NPC - no respawn.  Also purges any
        pending respawn-queue entry (an instance NPC that died is
        sitting in the queue; deleting the instance must not let it
        respawn into freed coordinate space).  Used by instance
        teardown (Wave 3+)."""
        live = self.get(npc.slot_id)
        if live is not npc and not any(queued is npc for queued, _ in self._respawn_queue):
            return
        self._respawn_queue = [e for e in self._respawn_queue if e[0] is not npc]
        if live is not None and live is not npc:
            return
        if self.on_delete is not None:
            self.on_delete(npc.slot_id)
        self._zone_del(npc)
        self.npcs.pop(npc.slot_id, None)

    def _process_respawns(self):
        if not self._respawn_queue:
            return
        due = [e for e in self._respawn_queue if e[1] <= self.tick]
        if not due:
            return
        self._respawn_queue = [e for e in self._respawn_queue
                               if e[1] > self.tick]
        for npc, _ in due:
            if self.get(npc.slot_id) is not None:
                continue
            npc.cur_x = npc.spawn_x
            npc.cur_z = npc.spawn_z
            npc.hidden = False
            npc.dead = False
            npc.spawn_generation += 1
            if npc.max_hp > 0:
                npc.hp = npc.max_hp
            npc.levels = None           # reset drained stats to base
            npc.defence_bonus_overrides.clear()
            npc.soul_rend_base_magic_defence = None
            npc.soul_rend_damage = 0
            npc.frozen_until = 0        # clear freeze + immunity
            npc.freeze_immune_until = 0
            npc.target_index = None     # respawn with a clean combat slate
            npc.escaping = False
            npc.escape_target_index = None
            npc.blocked_ticks = 0
            npc.clear_tick_state()
            npc.render_sequence = None
            npc.last_direction = DEFAULT_ADD_DIRECTION
                                        # respawn facing south (no per-type
                                        # respawnDir from the cache yet)
            zone = ZoneKey.from_absolute(npc.cur_x, npc.cur_z, npc.level)
            self.npcs[npc.slot_id] = npc
            self._zone_add(npc, zone)

    def exact_move(self, npc, x, z, *, start_cycles=0, end_cycles=30, angle=None):
        """Relocate the NPC and send its glide relative to the new tile."""
        old_x, old_z = npc.cur_x, npc.cur_z
        dx, dz = old_x - x, old_z - z
        if not (-128 <= dx <= 127 and -128 <= dz <= 127):
            raise ValueError("Exact move offsets must fit signed bytes")
        if not (0 <= start_cycles <= end_cycles <= 65535):
            raise ValueError("Invalid exact move cycle bounds")
        if angle is None:
            angle = math.floor(math.atan2(dx, dz) * 1024 / math.pi + 0.5)
        self.telejump(npc, x, z)
        npc.pending_exact_move = (dx, dz, start_cycles, end_cycles, angle & 2047)

    def telejump(self, npc, x, z):
        self._relocate(npc, x, z, jump=True)

    def teleport_in_view(self, npc, x, z):
        self._relocate(npc, x, z, jump=False)

    def _relocate(self, npc, x, z, *, jump):
        npc.teleport_jump = jump
        npc.pending_exact_move = None
        npc.coords = npc.coords.copy(x=x, z=z)
        npc.moved = MOVE_NONE
        self._zone_move(npc)

    def step_npc(self, npc, dx, dz):
        """Take one already-VALIDATED walk step (combat.py chase/escape).
        Same bookkeeping as the wander step: position, moved/move_dir for
        the NPC_INFO encode, and the zone index. dx/dz each in {-1,0,1}."""
        if npc.teleport_jump is not None:
            return
        npc.coords = npc.coords.translate(dx, dz)
        npc.moved = MOVE_WALK
        npc.move_dir = DIR_OPCODE[(dx, dz)]
        npc.last_direction = npc.move_dir
        self._zone_move(npc)

    # ------------------------------------------------------------------
    # Tick processing - call ONCE per global tick, before any player
    # encodes NPC_INFO.
    #
    # OpenRune separates NPC simulation from one-shot state cleanup.
    # Python prepares the shared observer snapshot before cleanup.
    # ------------------------------------------------------------------
    def pre_tick(self, tick):
        """Refresh the NPC clock before input handlers can schedule work."""
        self.tick = tick
        for npc in self.npcs.values():
            npc.current_map_clock = tick
        for npc, _ in self._respawn_queue:
            npc.current_map_clock = tick

    def process_tick(self):
        """Advance NPC world state while retaining pending updates for post-tick."""
        for npc, _ in self._respawn_queue:
            npc.processed_map_clock = self.tick
        self._process_respawns()
        # A resumed script can remove itself or a later NPC.
        for npc in tuple(self.npcs.values()):
            if self.get(npc.slot_id) is not npc:
                continue
            npc.processed_map_clock = self.tick
            npc.previous_coords = npc.coords
            if npc.can_process and npc.active_coroutine is not None:
                try:
                    advance_active_coroutine(npc)
                except Exception:
                    if self.get(npc.slot_id) is npc:
                        self.delete(npc)
                    logger.exception("Error resuming NPC %s", npc.slot_id)
                    continue
                if self.get(npc.slot_id) is not npc:
                    continue
            if not npc.can_process:
                continue
            self._process_regen(npc)
            if npc.teleport_jump is None:
                self._process_wander(npc)

    def post_tick(self):
        """NpcPostTickProcess - clear per-tick encode state (moved,
        move_dir, say/anim/hitsplats/headbar/face) after preparing
        the shared NPC update snapshot."""
        for npc in self.npcs.values():
            npc.clear_tick_state()

    @staticmethod
    def _process_regen(npc):
        """Exact port of rsmod NpcRegenProcessor.processStatsRegen():
        when the per-NPC clock hits 0 it resets to the regen rate and
        every combat stat steps 1 toward base (stepToward = +/- sign);
        otherwise the clock decrements. The clock starts at 0, so the
        first regen fires on the FIRST process - and because the fire
        tick resets-then-returns (no decrement), the effective period
        between regens is regenRate + 1 = 101 ticks, replicated exactly.
        Only hp is tracked here (attack/strength/defence/ranged/magic
        have no boost or drain sources in this server yet); hp below 0
        never occurs (death caps damage at remaining hp)."""
        if npc.dead:
            return
        if npc.regen_clock == 0:
            npc.regen_clock = NPC_REGEN_RATE
            if 0 < npc.hp < npc.max_hp:     # stepToward(base) for hp
                npc.hp += 1
            return
        npc.regen_clock -= 1

    def _process_wander(self, npc):
        if npc.dead:
            return
        # Follower NPCs (pets) don't wander - they follow their owner
        # via the pet tick processor instead. The follower flag is
        # decoded from cache opcode 122 (npc_type_decoder.py:343-344).
        npc_type = self.npc_types.get(npc.type_id)
        if npc_type is not None and npc_type.follower:
            return
        if is_npc_frozen(npc, self.tick):
            return              # held by magic - no wander steps
        # Wander freeze while a player is fighting this NPC. combat.py
        # re-marks last_targeted_tick every tick the NPC stays targeted,
        # so the freeze self-heals 2 ticks after combat ends.
        if self.tick - npc.last_targeted_tick <= 2:
            return
        if random.random() >= self.WANDER_CHANCE:
            return
        if npc.wander_radius <= 0:
            return
        dx, dz = random.choice(list(DIR_OPCODE.keys()))
        nx, nz = npc.cur_x + dx, npc.cur_z + dz
        if (abs(nx - npc.spawn_x) > npc.wander_radius
                or abs(nz - npc.spawn_z) > npc.wander_radius):
            return
        strategy = npc.collision_strategy
        if strategy is None or npc.movement_locked:
            return
        if self.collision is not None and not StepValidator(self.collision).can_travel(
            npc.level, npc.cur_x, npc.cur_z, dx, dz, size=npc.size, collision=strategy,
        ):
            return
        npc.cur_x, npc.cur_z = nx, nz
        npc.moved = MOVE_WALK
        npc.move_dir = DIR_OPCODE[(dx, dz)]
        npc.last_direction = npc.move_dir
        self._zone_move(npc)


if __name__ == "__main__":
    # Spawn-decode round trip using rsmod's exact packing
    def pack(npc_id, lx, lz, level):
        return ((npc_id & 0xFFFF)
                | ((lz & 0x3F) << 16)
                | ((lx & 0x3F) << 22)
                | ((level & 0x3) << 28))

    payload = struct.pack(">H", 3)
    payload += struct.pack(">i", pack(3105, 20, 30, 0))    # Hans
    payload += struct.pack(">i", pack(0, 63, 63, 3))
    payload += struct.pack(">i", pack(16291, 0, 0, 1))
    spawns = decode_npc_spawn_file(payload, mx=50, mz=50)
    assert spawns == [(3105, 3220, 3230, 0), (0, 3263, 3263, 3),
                      (16291, 3200, 3200, 1)], spawns
    print("spawn decode round-trip OK:", spawns)

    # Wander stays in radius + directions encode correctly
    w = NpcWorld()
    w._spawn(3105, 3222, 3218, 0)
    npc = w.get(1)
    for _ in range(2000):
        w.process_tick()
    assert abs(npc.cur_x - 3222) <= 5 and abs(npc.cur_z - 3218) <= 5
    print(f"wander OK: ended at ({npc.cur_x},{npc.cur_z}), "
          f"dir sample={npc.move_dir}")
    assert DIR_OPCODE[(0, 1)] == 1 and DIR_OPCODE[(1, -1)] == 7
    print("all npc_world self-tests passed")
