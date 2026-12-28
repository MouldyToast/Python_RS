import math
import logging
import random
from time import monotonic
from dataclasses import dataclass, field

from engine.game.npc_activity import active_indices, has_pending_work, mark_pending, mark_update
from engine.game.npc_display import clear_combat_display
from engine.game.player_queue import process_delayed_actions
from engine.game.step_factory import validated_step
from engine.game.step_validator import MoveRestrict, can_travel
from engine.routefinder.collision_flags import BLOCK_NPCS, BLOCK_PLAYERS
from engine.routefinder.collision_map import collision_for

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

NPC_REGEN_RATE = 100
MAX_NPC_INDEX = 0xfffe


@dataclass
class Npc:
    index: int                  # world slot (1..65534)
    type_id: int                # dump.npc id
    defn: object                # EntityDef from entity_defs (may be None)
    spawn_x: int
    spawn_z: int
    level: int
    walk_through_entities: bool = field(default=False, kw_only=True)
    private_area: object = field(default=None, kw_only=True, repr=False)
    wander_radius: int = 5
    movement_locked: bool = False   # stationary boss - no chase, no step-away
    no_face_target: bool = False    # True = combat never face-locks this NPC
                                    # onto a player (stationary bosses like
                                    # Zebak that must face a fixed direction)

    crawling: bool = field(default=False, init=False)
    last_step_tick: int = field(default=-2, init=False)
    cur_x: int = 0
    cur_z: int = 0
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
    dead: bool = False
    death_ticks: int = 0
    killer_ref: object = None
    spawn_generation: int = 0
    respawn_tick: int | None = field(default=None, init=False)
    _identity: object = field(default_factory=object, init=False, repr=False, compare=False)
    _world: "NpcWorld | None" = field(default=None, init=False, repr=False, compare=False)
    _regen_turn: int = field(default=0, init=False, repr=False, compare=False)
    drops_loot: bool = True
    hitsplats: list = field(default_factory=list)
        # one-shot [(hitmark_type, value, delay), ...] - encoded by the
        # npc_info HITMARKS block, cleared by clear_tick_state
    headbar: tuple[int, int] | None = None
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
    regen_clock: int = 0
    under_player: bool = False  # True on the tick the NPC first detects
                                # overlap; step away on the NEXT tick.
    last_combat: int = 0
    aggressive_player: int = -1
    attacking_player: int = -1
    attacking_combat: object = None
    targeting: object = field(default=None, init=False)
    attack_effect: object = field(default=None, init=False)
    target_combat: object = None
    aggressive_combat: object = None
    last_attack: int = 0
    retaliate_queue: list = field(default_factory=list)
    levels: dict[str, int] | None = None
    defence_bonus_overrides: dict = field(default_factory=dict)
    soul_rend_base_magic_defence: int | None = None
    soul_rend_damage: int = 0
    dark_lure_until: int = 0
    route_destination: tuple[int, int] | None = None
    frozen_until: int = 0
    freeze_immune_until: int = 0
    last_direction: int = DEFAULT_ADD_DIRECTION
                                    # 3-bit NPC dir opcode of the last walk
                                    # step (6 = south, the client default -
                                    # rsprot NpcAvatar direction table).
                                    # PERSISTS across ticks (not touched by
                                    # clear_tick_state) so the NPC_INFO
                                    # first-add shows the true facing.

    def __post_init__(self):
        self.cur_x = self.spawn_x
        self.cur_z = self.spawn_z

    @property
    def life_id(self):
        return self._identity, self.spawn_generation

    @property
    def name(self):
        return self.defn.name if self.defn is not None else f"npc_{self.type_id}"

    @property
    def size(self):
        return self.defn.size if self.defn is not None else 1

    def route_to_player(self, player):
        mark_pending(self)
        x, z = player.cur_x, player.cur_z
        dx, dz = self.cur_x - x, self.cur_z - z
        size = self.size
        diagonal, anti_diagonal = dx + dz, dx - dz
        edge = 1 - size
        if anti_diagonal < 0 and diagonal < edge:
            offset = min(0, -size - anti_diagonal) if diagonal < -size else 0
            self.route_destination = x - size, z + offset
        elif anti_diagonal <= 0 and diagonal >= edge:
            offset = max(edge, min(0, diagonal - 1)) if anti_diagonal < -1 else 0
            self.route_destination = x + offset, z + 1
        elif anti_diagonal > 0 and diagonal > edge:
            offset = max(edge, min(0, diagonal - 1)) if anti_diagonal > 1 else 0
            self.route_destination = x + 1, z + offset
        else:
            offset = max(edge, min(0, anti_diagonal - size)) if diagonal <= -size else 0
            self.route_destination = x + offset, z - size

    def face_tile(self, x, z):
        """Turn once towards an absolute world tile."""
        if not (0 <= x <= 16383 and 0 <= z <= 16383):
            raise ValueError("NPC face-tile coordinates must be in 0..16383")
        mark_update(self)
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

    def respawn(self):
        self.cur_x = self.spawn_x
        self.cur_z = self.spawn_z
        self.dead = False
        self.spawn_generation += 1
        if self.max_hp > 0:
            self.hp = self.max_hp
        self.levels = None
        self.defence_bonus_overrides.clear()
        self.soul_rend_base_magic_defence = None
        self.soul_rend_damage = 0
        self.dark_lure_until = 0
        self.route_destination = None
        self.frozen_until = 0
        self.freeze_immune_until = 0
        self.target_index = None
        _clear_encounter(self)
        self.target_combat = self.aggressive_combat = self.attacking_combat = None
        self.attacking_player = self.aggressive_player = -1
        self.last_attack = self.last_combat = self.action_delay = 0
        self.retaliate_queue.clear()
        self.killer_ref = None
        self.death_ticks = 0
        self.last_targeted_tick = -1000
        self.under_player = False
        self.regen_clock = 0
        self.escaping = False
        self.escape_target_index = None
        self.blocked_ticks = 0
        self.clear_tick_state()
        self.render_sequence = None
        self.last_direction = DEFAULT_ADD_DIRECTION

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
        clear_combat_display(self)
        self.face_index = None
        self.pending_face_tile = None
        self.teleport_jump = None
        self.pending_exact_move = None


_STAT_FIELDS = ("attack", "strength", "defence", "magic", "ranged")


def _clear_encounter(npc):
    npc.targeting = None
    npc.attack_effect = None
    npc.crawling = False
    npc.last_step_tick = -2


def npc_effective_level(npc, defs, stat):
    if npc.levels is not None and stat in npc.levels:
        return npc.levels[stat]
    return getattr(defs, stat)


def drain_npc_level(npc, defs, stat, amount):
    if stat not in _STAT_FIELDS or amount <= 0:
        return 0
    current = npc_effective_level(npc, defs, stat)
    actual = min(current, amount)
    if npc.levels is None:
        npc.levels = {}
    mark_pending(npc)
    npc.levels[stat] = current - actual
    return actual


NPC_FREEZE_IMMUNITY_TICKS = 5


def is_npc_frozen(npc, tick):
    return npc.frozen_until > tick


def is_npc_freeze_immune(npc, tick):
    if npc.freeze_immune_until > tick:
        return True
    return npc.frozen_until > 0 and tick < npc.frozen_until + NPC_FREEZE_IMMUNITY_TICKS


def freeze_npc(npc, ticks, tick):
    if is_npc_freeze_immune(npc, tick):
        return False
    mark_pending(npc)
    npc.frozen_until = tick + ticks
    npc.route_destination = None
    return True


def unfreeze_npc(npc, tick):
    npc.frozen_until = 0
    npc.freeze_immune_until = tick + NPC_FREEZE_IMMUNITY_TICKS


def _zones_in_range(x, z, level, distance):
    for zx in range((x - distance) >> 3, ((x + distance) >> 3) + 1):
        for zz in range((z - distance) >> 3, ((z + distance) >> 3) + 1):
            yield zx, zz, level


def npcs_in_range(npcs, zone_index, x, z, level, distance, area=None):
    out = []
    for key in _zones_in_range(x, z, level, distance):
        for idx in zone_index.get(key, ()):
            npc = npcs.get(idx)
            if npc is not None and npc.private_area is area and abs(npc.cur_x - x) <= distance and abs(npc.cur_z - z) <= distance:
                out.append(npc)
    out.sort(key=lambda n: n.index)
    return out


class NpcWorld:
    """Live slots, simulation regions and independent observer/query zones."""

    # Wander tuning (rsmod defaults are similar: infrequent single steps)
    WANDER_CHANCE = 0.08        # per NPC per tick

    def __init__(self, collision=None, entity_defs=None, npc_types=None):
        # npc_types: dict[int, NpcTypeData] from npc_type_decoder.decode_all_npcs()
        self.npc_types = npc_types or {}
        self.npc_combat = None
        self.entity_defs = entity_defs      # EntityDefs or None
        self._collision = collision          # CollisionFlagMap (shared)
        self.npcs = {}                      # {index: Npc}
        self._next_index = 1
        self._zone_index = {}               # {(zx, zz, level): set(index)}
        self._region_index = {}             # 64-tile simulation buckets
        self._active_npcs = {}              # slot -> life_id, in mechanics order
        self._pending_npcs = {}             # work initiated outside the collection
        self._changed_npcs = {}             # offscreen updates and late additions
        self._turn = 0                      # NPC turns, independent of map clock
        self.tick = 0                       # map clock for the current cycle
        self._respawn_queue: dict[int, tuple[Npc, int]] = {}

    @property
    def collision(self):
        return self._collision

    @collision.setter
    def collision(self, collision):
        for npc in self.npcs.values():
            self._occupy(npc, (npc.cur_x, npc.cur_z, npc.level), -1)
        self._collision = collision
        for npc in self.npcs.values():
            self._occupy(npc, (npc.cur_x, npc.cur_z, npc.level), 1)

    def collision_for(self, npc):
        return collision_for(npc, self.collision)

    def _occupy(self, npc, position, delta):
        if self.collision is None:
            return
        block = getattr(self.npc_types.get(npc.type_id), "block_walk", -1)
        if block != 0:
            # Server-only fields are absent from the client cache.
            flags = BLOCK_NPCS | BLOCK_PLAYERS if block == 2 else BLOCK_NPCS
            self.collision_for(npc).change_occupancy(*position, npc.size, flags, delta)

    def _free_slot(self):
        if len(self.npcs) + len(self._respawn_queue) >= MAX_NPC_INDEX:
            return None
        for _ in range(MAX_NPC_INDEX):
            index = self._next_index
            self._next_index = index % MAX_NPC_INDEX + 1
            if index not in self.npcs and index not in self._respawn_queue:
                return index
        return None

    def spawn(self, npc_id, x, z, level, *,
              stationary=None, face_direction=None, private_area=None) -> Npc | None:
        index = self._free_slot()
        if index is None:
            logger.warning("NPC index space exhausted")
            return None
        defn = self.entity_defs.npcs.get(npc_id) if self.entity_defs else None
        npc = Npc(index=index, type_id=npc_id, defn=defn,
                  spawn_x=x, spawn_z=z, level=level, private_area=private_area)
        npc_type = self.npc_types.get(npc_id)
        if stationary is True or (npc_type is not None and npc_type.stationary):
            npc.wander_radius = 0
        if face_direction is not None:
            npc.last_direction = _ANGLE_TO_DIR.get(face_direction,
                                                   DEFAULT_ADD_DIRECTION)
            if npc_type is not None and npc_type.turn_speed == 0 and npc.wander_radius == 0:
                npc.set_face_angle(face_direction)
        self._register(npc)
        return npc

    def _register(self, npc):
        if npc._world is not None or npc.index in self.npcs or npc.index in self._respawn_queue:
            raise ValueError("NPC or slot is already registered")
        npc._world = self
        npc._regen_turn = self._turn
        self.npcs[npc.index] = npc
        self._change_position(npc, None, (npc.cur_x, npc.cur_z, npc.level))
        # A new actor can be configured immediately after spawn. The live
        # zone already includes late additions for this cycle's snapshot.
        mark_pending(npc)
        mark_update(npc)

    def _change_position(self, npc, previous, current):
        """Registration and removal are moves from or to no position."""
        index = npc.index
        if previous:
            self._occupy(npc, previous, -1)
        if current:
            self._occupy(npc, current, 1)
        for buckets, shift in ((self._zone_index, 3), (self._region_index, 6)):
            old = (previous[0] >> shift, previous[1] >> shift, previous[2]) if previous else None
            new = (current[0] >> shift, current[1] >> shift, current[2]) if current else None
            if old == new:
                continue
            if shift == 6 and getattr(npc, "private_area", None) is not None:
                if old:
                    old = (*old, npc.private_area)
                if new:
                    new = (*new, npc.private_area)
            if old in buckets:
                buckets[old].discard(index)
                if not buckets[old]:
                    del buckets[old]
            if new is not None:
                buckets.setdefault(new, set()).add(index)

    def npcs_in_range(self, x, z, level, distance=15, *, area=None):
        """All NPCs within `distance` tiles (chebyshev) of (x, z, level)."""
        return npcs_in_range(self.npcs, self._zone_index, x, z, level, distance, area)

    def prepare_updates(self, views):
        """Capture one protocol view shared by all NPC observers this cycle."""
        from engine.game.npc_updates import NpcUpdateSnapshot

        # Freeze each occupied zone once, before post-tick cleanup.
        # Each observer still applies its own exact distance and tracking rules.
        keys = {key for view in views for key in _zones_in_range(*view)}
        zones = {key: indices for key in keys if (indices := self._zone_index.get(key))}
        npcs = {idx: self.npcs[idx] for indices in zones.values() for idx in indices
                if idx in self.npcs}
        # An observer can enter a new area after NPC main.
        for idx, npc in npcs.items():
            if idx not in self._active_npcs:
                mark_update(npc)
        return NpcUpdateSnapshot(npcs, zones)

    def get(self, index):
        return self.npcs.get(index)

    def transfer_area(self, npc, area):
        """A follower changes audience and occupancy without changing slot or life."""
        if npc.private_area is area or self.get(npc.index) is not npc:
            return
        position = npc.cur_x, npc.cur_z, npc.level
        self._change_position(npc, position, None)
        npc.private_area = area
        self._change_position(npc, None, position)

    def change_type(self, npc, type_id):
        if self.get(npc.index) is not npc:
            return False
        defn = self.entity_defs.npcs.get(type_id) if self.entity_defs else None
        position = npc.cur_x, npc.cur_z, npc.level
        self._occupy(npc, position, -1)
        npc.type_id = type_id
        npc.defn = defn
        self._occupy(npc, position, 1)
        return True

    def _unregister(self, npc, respawn_ticks=None):
        from engine.world import current_world

        if self.get(npc.index) is not npc:
            return
        self._change_position(npc, (npc.cur_x, npc.cur_z, npc.level), None)
        self._active_npcs.pop(npc.index, None)
        self._pending_npcs.pop(npc.index, None)
        self._changed_npcs.pop(npc.index, None)
        npc._world = None
        _clear_encounter(npc)
        del self.npcs[npc.index]
        # Close handlers can cancel a return or reuse a released slot.
        if respawn_ticks is not None:
            self._respawn_queue[npc.index] = npc, self.tick + respawn_ticks
        current_world().encounters.end(npc)

    def despawn(self, npc, respawn_ticks):
        self._unregister(npc, respawn_ticks)

    def delete(self, npc):
        pending = self._respawn_queue.get(npc.index)
        if pending and pending[0] is npc:
            del self._respawn_queue[npc.index]
        self._unregister(npc)

    def _process_respawns(self):
        due = [npc for npc, tick in self._respawn_queue.values() if tick <= self.tick]
        for npc in due:
            del self._respawn_queue[npc.index]
            npc.respawn()
            npc.respawn_tick = self.tick
            self._register(npc)

    def exact_move(self, npc, x, z, *, start_cycles=0, end_cycles=30, angle=None):
        """Relocate the NPC and send its glide relative to the new tile."""
        if self.get(npc.index) is not npc:
            return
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

    def telejump(self, npc, x, z, *, level=None):
        self._relocate(npc, x, z, jump=True, level=level)

    def teleport_in_view(self, npc, x, z):
        self._relocate(npc, x, z, jump=False)

    def _relocate(self, npc, x, z, *, jump, level=None):
        if self.get(npc.index) is not npc:
            return
        previous = npc.cur_x, npc.cur_z, npc.level
        if level is not None:
            npc.level = level
        npc.route_destination = None
        npc.teleport_jump = jump
        npc.pending_exact_move = None
        npc.cur_x, npc.cur_z = x, z
        npc.moved = MOVE_NONE
        self._change_position(npc, previous, (npc.cur_x, npc.cur_z, npc.level))
        mark_update(npc)

    def _step_rules(self, npc):
        restrict = getattr(self.npc_types.get(npc.type_id), "move_restrict", -1)
        if restrict < 0:
            restrict = MoveRestrict.NORMAL
        ignore = npc.walk_through_entities or restrict in (MoveRestrict.BLOCKED, MoveRestrict.PASS_THRU, MoveRestrict.NO_CLIP)
        return restrict, 0 if ignore else BLOCK_NPCS

    def can_step(self, npc, dx, dz):
        """Check one exact direction without sliding along an obstacle."""
        restrict, flags = self._step_rules(npc)
        if self.collision is None:
            return restrict != MoveRestrict.NO_MOVE
        return can_travel(self.collision_for(npc), npc.level, npc.cur_x, npc.cur_z, dx, dz,
                          size=npc.size, extra_flag=flags, restrict=restrict)

    def step_toward(self, npc, x, z, *, avoid=None):
        """Return whether a route step was available, even on a crawl delay."""
        if self.collision is None or self.get(npc.index) is not npc:
            return False
        restrict, flags = self._step_rules(npc)
        step = validated_step(self.collision_for(npc), npc.level, npc.cur_x, npc.cur_z, x, z,
                              size=npc.size, extra_flag=flags, restrict=restrict, avoid=avoid)
        if step is None:
            return False
        self.step_npc(npc, step[0] - npc.cur_x, step[1] - npc.cur_z)
        return True

    def step_npc(self, npc, dx, dz):
        """Commit a previously validated or explicitly forced step."""
        if self.get(npc.index) is not npc or npc.teleport_jump is not None:
            return
        if npc.crawling and self.tick <= npc.last_step_tick + 1:
            return
        direction = DIR_OPCODE[(dx, dz)]
        previous = npc.cur_x, npc.cur_z, npc.level
        npc.last_step_tick = self.tick
        npc.cur_x += dx
        npc.cur_z += dz
        npc.moved = MOVE_WALK
        npc.move_dir = direction
        npc.last_direction = npc.move_dir
        self._change_position(npc, previous, (npc.cur_x, npc.cur_z, npc.level))
        mark_update(npc)

    def process_world_main(self, tick):
        """Publish the current clock before world callbacks can request NPC routes."""
        self.tick = tick
        process_delayed_actions(self)

    def _collect_active_npcs(self, players, combat_work):
        indices = active_indices(self, players)
        for npc, generation in combat_work:
            if self.get(npc.index) is npc and npc.spawn_generation == generation:
                indices.add(npc.index)
        for candidates in (self._active_npcs, self._pending_npcs):
            for idx, life in candidates.items():
                if idx in indices:
                    continue
                npc = self.get(idx)
                if npc is not None and npc.life_id == life and has_pending_work(npc, self.tick):
                    indices.add(idx)
        self._pending_npcs.clear()
        self._active_npcs = {idx: self.npcs[idx].life_id for idx in sorted(indices)}

    def process_tick(self, players=(), combat_work=()):
        """Publish the turn before mechanics. Combat can run again without a sync."""
        self._process_respawns()
        self._collect_active_npcs(players, combat_work)
        finished_deaths = []
        for idx, life in self._active_npcs.items():
            npc = self.get(idx)
            if npc is None or npc.life_id != life:
                continue
            if npc.dead:
                npc.death_ticks -= 1
                if npc.death_ticks == 0:
                    finished_deaths.append(npc)
                continue
            # Only healthy, undrained lives can sleep. Zero resets to 100
            # on its own turn, so the cycle has 101 states. Never replay AI.
            missed = self._turn - npc._regen_turn
            if missed:
                npc.regen_clock = (npc.regen_clock - missed) % (NPC_REGEN_RATE + 1)
            npc._regen_turn = self._turn + 1
            self._process_regen(npc)
            if npc.teleport_jump is None:
                if npc.route_destination is not None:
                    self._process_route(npc)
                else:
                    self._process_wander(npc)
        self._turn += 1
        return finished_deaths

    def post_tick(self):
        """NpcPostTickProcess - clear per-tick encode state (moved,
        move_dir, say/anim/hitsplats/headbar/face) after preparing
        the shared NPC update snapshot."""
        self._changed_npcs.update(self._active_npcs)
        for idx, life in self._changed_npcs.items():
            npc = self.get(idx)
            if npc is not None and npc.life_id == life:
                npc.clear_tick_state()
        self._changed_npcs.clear()

    def _process_regen(self, npc):
        if npc.regen_clock:
            npc.regen_clock -= 1
            return
        npc.regen_clock = NPC_REGEN_RATE
        if 0 < npc.hp < npc.max_hp:
            npc.hp += 1
        if not npc.levels or self.npc_combat is None:
            return
        defs = self.npc_combat.get(npc.type_id)
        for stat, current in tuple(npc.levels.items()):
            base = getattr(defs, stat)
            if abs(base - current) <= 1:
                del npc.levels[stat]
            else:
                npc.levels[stat] += 1 if current < base else -1
        if not npc.levels:
            npc.levels = None

    def _process_route(self, npc):
        if (npc.movement_locked or is_npc_frozen(npc, self.tick) or self.collision is None
                or npc.target_index is not None or npc.escaping
                or (npc.cur_x, npc.cur_z) == npc.route_destination):
            npc.route_destination = None
            return
        if not self.step_toward(npc, *npc.route_destination):
            self._process_wander(npc)
            return
        if (npc.cur_x, npc.cur_z) == npc.route_destination:
            npc.route_destination = None

    def _process_wander(self, npc):
        npc_type = self.npc_types.get(npc.type_id)
        if npc_type is not None and npc_type.follower:
            return
        if npc.movement_locked or is_npc_frozen(npc, self.tick) or self.tick - npc.last_targeted_tick <= 2:
            return
        if npc.wander_radius <= 0 or random.random() >= self.WANDER_CHANCE:
            return
        dx, dz = random.choice(list(DIR_OPCODE))
        if (abs(npc.cur_x + dx - npc.spawn_x) > npc.wander_radius
                or abs(npc.cur_z + dz - npc.spawn_z) > npc.wander_radius):
            return
        if self.can_step(npc, dx, dz):
            npc.route_destination = None
            self.step_npc(npc, dx, dz)
