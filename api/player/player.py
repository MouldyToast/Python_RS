"""api/player/player.py — Player entity state (Phase 6 extraction).

OpenRune/rsmod equivalent: Player.kt + PathingEntity.kt.

Pure entity state moved verbatim out of PlayerSession (game_server.py):
the fields classified entity_persistent / entity_transient in
tools/field_manifest.json. PlayerSession keeps the network
role (reader/writer/ciphers/packet plumbing/protocol states) and
delegates every entity attribute here via __getattr__/__setattr__, so
all existing call sites (session.cur_x etc.) work unchanged.

Deliberately NOT here (tagged for later moves — see HANDOFF):
  - PlayerInfoState.active_face_angle, Npc.last_direction — entity
    state living inside protocol objects; they move at the rsp_cycle
    split, not before.
  - ui / current_toplevel / _gameframe — InterfaceState / UI, stays
    session-side. (debug_inv moved HERE in the persistence arc — it is
    the inv-93 backpack, player-owned item state like worn; the ui
    classification dated from its cheat-command display origin.)

── Persistence contract (Group P) ─────────────────────────────────────
Target (recorded 2026-07-17, built in the api/account arc, NOT here):
rsmod/OpenRune persist to SQLite — characters(x, z, level, varps,
run_energy, timestamps), stats rows (stat_id, vis_level, base_level,
fine_xp), inventory_objs rows (slot, obj, count, vars); the varps
column is a JSON TEXT map of persistent-lifetime varps.

to_save_dict() mirrors the CharacterDataStage segment data classes
(reference/CharacterDataStage.kt, CharacterStatData.kt), not any file
format. Loading is the applier's job, not this entity's:
CharacterApplier + character_data.parse_save_dict own the dict→session
direction, so there is exactly one restore path. The backend —
per-player JSON file offline vs
sqlite3 exact mirror — is a persistence-arc decision; this
segment-shaped, plain-JSON-serializable dict serves either. Notes:

  - stats rows carry vis_level, base_level, fine_xp as DISTINCT values
    (CharacterStatData.Stat(type, vis, base, fineXp)). Today our stat
    model is {stat_id: [level, centi_xp]} with no boost split, so
    vis == base on save and the loader restores vis. When boosts land,
    stats[id][0] becomes the vis/current level and max_hp is already
    the persisted base-hitpoints slot.
  - fine_xp UNIT: carries our centi-xp (xp × 100). rsmod's fineXp is
    xp × 10 — if the sqlite mirror is ever shared with rsmod tooling,
    the applier owns the conversion.
  - every "perm"-scoped container in `invs` saves as one entry in the
    "invs" list: {"type": inv_id, "objs": [{slot, obj, count}]}.
    [rsmod CharacterInventoryData]  Adding a container adds no code
    here. Pre-migration saves carrying top-level "worn"/"debug_inv"
    keys still load — see character_data.parse_invs.
  - varps saves the FULL PlayerVarps value map for now. Filtering to
    persistent-lifetime varps needs a lifetime notion on PlayerVarps —
    deferred to the persistence arc (manifest note). The saved value is
    a raw {varp_id: int} map; CharacterApplier._apply_varps pushes it
    into the live PlayerVarps via set_varp (per
    CharacterDataStage.Applier) — this entity never constructs
    protocol objects.
  - saved_autocast values are (autocast_id, defensive) tuples in
    memory; saved as 2-lists (JSON), restored to tuples.
  - JSON backends stringify int dict keys (stats/varps rows sidestep
    this; saved_autocast keys are the saver arc's coercion problem).
"""

from dataclasses import dataclass, field

from engine.game.entity.pathing_entity import PathingEntity
from engine.game.entity.player.player_uid import PlayerUid
from engine.game.queue.engine_queue_list import EngineQueueList
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.game.stat.stat_advance import StatAdvance
from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_key import MapSquareKey
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision_flags import BLOCK_NPCS

# Container sizes live with the container (engine/game/inv.py
# INV_SIZES), not as constants here.


@dataclass
class _PlayerIdentity:
    # Dataclasses collect fields in reverse MRO. Keep the positional name
    # before the inherited slot without declaring a second slot on Player.
    username: str = ""
    account_id: int | None = field(default=None, init=False, compare=False)
    character_id: int | None = field(default=None, init=False, compare=False)
    user_id: int | None = field(default=None, init=False, compare=False)
    account_hash: int | None = field(default=None, init=False, compare=False)
    user_hash: int | None = field(default=None, init=False, compare=False)
    uuid: int | None = field(default=None, init=False, compare=False)
    observer_uuid: int | None = field(default=None, init=False, compare=False)


@dataclass
class Player(PathingEntity, _PlayerIdentity):
    """Pure entity state — everything that IS the player rather than
    the connection carrying them. Field declarations, defaults, and
    comments moved verbatim from PlayerSession (Phase 6)."""

    block_walk_collision_flag = BLOCK_NPCS
    size = 1

    spawn_x: int = 3222
    spawn_z: int = 3218
    spawn_level: int = 0
    cur_level: int = 0        # current floor plane (updated on telejump)
    cur_x: int = 3222         # current position (updated on walk)
    cur_z: int = 3218
    prev_x: int = -1          # previousCoords (OpenRune PathingEntity) —
    prev_z: int = -1          # snapshot of cur_x/cur_z taken at the start
                              # of each tick BEFORE game logic moves the
                              # player. -1 until the first tick runs.
    target_x: int = -1        # click destination (-1 = none)
    target_z: int = -1
    running: bool = False     # persistent run mode (orb toggle)
    ctrl_run: object = None   # one-shot ctrl-click override (True/False/None)
    build_center_x: int = 3222  # last REBUILD center (rsmod Player.buildArea)
    build_center_z: int = 3218
    # Zone visibility tracking (PlayerZoneUpdateProcessor, Phase 2).
    # Cleared on any mid-session rebuild.
    visible_zone_keys: list[int] = field(default_factory=list)
    varps: object = None        # PlayerVarps — set in add_player
    music_mode: int = 2          # 0=Area, 1=Shuffle, 2=Single
    music_track: object = None   # current MusicTrack or None
    music_ticks: int = 0         # ticks since current track started
    music_region: int = -1       # current region ID for area music
    # Every inventory this player owns, keyed by inv id.
    # [rsmod Player.invMap]  worn and debug_inv below are cached
    # references into this map, not separate storage
    # [rsmod Player.inv / Player.worn + InvMapInit.cacheCommons].
    invs: dict = field(default_factory=dict)   # {inv_id: Inv}
    # Combat (combat.py) — all set by CombatSystem.init_session()
    worn: object = None          # inv 94 Inv — cached ref into invs
    stats: object = None         # {stat_id: [level, centi_xp]}
    hp: int = 10                 # current hitpoints (≠ the stat level)
    max_hp: int = 10             # base hitpoints level (kept as a field —
                                 # manifest max_hp note, decided P6)
    combat: object = None        # combat.CombatState
    # ── formerly dynamic session fields (set by content at runtime;
    # all read via getattr(session, X, None), so None defaults preserve
    # exact behavior) ──
    _autocast_defensive: object = None  # varbit-backed autocast mode (combat_tab)
    _path: object = None             # movement route (BFS output)
    _route: object = None            # deque of waypoints (movement.py)
    alchemy_pending: object = None   # alchemy.py cast-in-progress
    pending_count_input: object = None  # dialog resume callback
    _uid: PlayerUid = field(default=PlayerUid.NULL, init=False, repr=False, compare=False)
    engine_queue_list: EngineQueueList = field(
        default_factory=EngineQueueList, init=False, repr=False, compare=False
    )
    pending_shutdown: bool = field(default=False, init=False, compare=False)
    regen_clock: object = None       # combat_nvp health-regen countdown
    interaction: object = None       # InteractionState or None — unified
                                     # interaction intent (engine/interact/
                                     # interaction_processor.py); per-tick
                                     # runtime, never saved
    obj_charges: object = None       # {varobj name: charges} — persists
    debug_inv: object = None         # inv 93 backpack: [(obj_id, count)|None]*28
                                     # (lazily created by inv._get_inv; name is
                                     # legacy — persistence arc contract change)
    saved_autocast: object = None    # {StaffVarBits.key: (autocast_id, defensive)}

    @property
    def coords(self) -> CoordGrid:
        return CoordGrid.from_coords(self.cur_x, self.cur_z, self.cur_level)

    @property
    def uid(self) -> PlayerUid:
        return self._uid

    def assign_uid(self) -> None:
        if not self.is_slot_assigned:
            raise RuntimeError("Player slot must be assigned before uid")
        if self.uuid is None:
            raise RuntimeError("Player uuid must be set before uid")
        self._uid = PlayerUid.from_slot(self.slot_id, self.uuid)

    def clear_uid(self) -> None:
        self._uid = PlayerUid.NULL

    @property
    def is_delayed(self) -> bool:
        return super().is_delayed and not self.pending_shutdown

    def engine_queue_change_stat(self, stat: int) -> None:
        self.engine_queue_list.add(EngineQueueType.ChangeStat, stat, stat)

    def engine_queue_advance_stat(self, stat: int, previous_level: int) -> None:
        self.engine_queue_list.add(EngineQueueType.AdvanceStat, StatAdvance(stat, previous_level), stat)

    def engine_queue_advance_combat(self, level: int) -> None:
        self.engine_queue_list.add(EngineQueueType.AdvanceCombat, level, level)

    def engine_queue_mapzone(self, square: MapSquareKey) -> None:
        self.engine_queue_list.add(EngineQueueType.Mapzone, square, square.id)

    def engine_queue_mapzone_exit(self, square: MapSquareKey) -> None:
        self.engine_queue_list.add(EngineQueueType.MapzoneExit, square, square.id)

    def engine_queue_zone(self, zone: ZoneKey) -> None:
        self.engine_queue_list.add(EngineQueueType.Zone, zone, zone.packed)

    def engine_queue_zone_exit(self, zone: ZoneKey) -> None:
        self.engine_queue_list.add(EngineQueueType.ZoneExit, zone, zone.packed)

    def engine_queue_area(self, area: int) -> None:
        self.engine_queue_list.add(EngineQueueType.Area, None, area)

    def engine_queue_area_exit(self, area: int) -> None:
        self.engine_queue_list.add(EngineQueueType.AreaExit, None, area)

    def to_save_dict(self):
        """Segment-shaped, plain-JSON-serializable snapshot of exactly
        the entity_persistent set. Keys are the manifest field names;
        values mirror the CharacterDataStage segments."""
        from engine.game.item import save_item

        stats_rows = None
        if self.stats is not None:
            stats_rows = [
                {"stat": sid, "vis_level": lvl, "base_level": lvl,
                 "fine_xp": centi}
                for sid, (lvl, centi) in sorted(self.stats.items())
            ]
        # [rsmod CharacterInventoryPipeline:90] — every container in the
        # map whose scope is "perm". Sorted by inv id so save files diff
        # cleanly. A new container needs no change here.
        inv_rows = None
        if self.invs:
            inv_rows = [
                {"type": inv_id,
                 "objs": [save_item(i, entry)
                          for i, entry in enumerate(inv)
                          if entry is not None]}
                for inv_id, inv in sorted(self.invs.items())
                if inv.scope == "perm"
            ]
        varp_map = None
        if self.varps is not None:
            # Live PlayerVarps → its raw value map (PlayerVarps.varps,
            # varbits.py:163). The getattr default is now unreachable —
            # from_save_dict was the only thing that ever assigned a
            # raw map — but is left as a guard rather than removed in a
            # deletion patch.
            varp_map = dict(getattr(self.varps, "varps", self.varps))
        autocast = None
        if self.saved_autocast is not None:
            autocast = {k: list(v) for k, v in self.saved_autocast.items()}
        return {
            "username": self.username,
            **({"character_id": self.character_id} if self.character_id is not None else {}),
            "spawn_x": self.spawn_x,
            "spawn_z": self.spawn_z,
            "spawn_level": self.spawn_level,
            "cur_x": self.cur_x,
            "cur_z": self.cur_z,
            "cur_level": self.cur_level,
            "running": self.running,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "music_mode": self.music_mode,
            "stats": stats_rows,
            "invs": inv_rows,
            "varps": varp_map,
            **({"server_only_varps": sorted(self.varps.server_only)}
               if getattr(self.varps, "server_only", None) else {}),
            "obj_charges": None if self.obj_charges is None
                           else dict(self.obj_charges),
            "saved_autocast": autocast,
            "_autocast_defensive": self._autocast_defensive,
        }
