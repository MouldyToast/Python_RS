from dataclasses import dataclass, field


@dataclass
class Player:
    username: str = ""            # account identity; also the save-file key
    player_index: int = -1        # slot; rsmod Player.slotId (-1 = unallocated;
                                  # assigned by allocate_player_index at login)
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
    running: bool = False
    run_energy: float = 100.0
    ctrl_run: object = None   # one-shot ctrl-click override (True/False/None)
    build_center_x: int = 3222  # last REBUILD center (rsmod Player.buildArea)
    build_center_z: int = 3218
    # Zone visibility tracking (PlayerZoneUpdateProcessor, Phase 2).
    # Cleared on any mid-session rebuild.
    visible_zone_keys: set = field(default_factory=set)
    last_processed_zone: object = None  # (zx, zz, level) or None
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
    _autocast_defensive: object = None  # varbit-backed autocast mode (combat_tab)
    _path: object = None             # movement route (BFS output)
    _route: object = None            # deque of waypoints (movement.py)
    alchemy_pending: object = None   # alchemy.py cast-in-progress
    pending_count_input: object = None  # dialog resume callback
    regen_clock: int | None = None
    interaction: object = None       # InteractionState or None — unified
                                     # interaction intent (engine/interact/
                                     # interaction_processor.py); per-tick
                                     # runtime, never saved
    obj_charges: object = None       # {varobj name: charges} — persists
    debug_inv: object = None         # inv 93 backpack: [(obj_id, count)|None]*28
                                     # (lazily created by inv._get_inv; name is
                                     # legacy — persistence arc contract change)
    saved_autocast: object = None    # {StaffVarBits.key: (autocast_id, defensive)}

    def to_save_dict(self):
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
            "obj_charges": None if self.obj_charges is None
                           else dict(self.obj_charges),
            "saved_autocast": autocast,
            "_autocast_defensive": self._autocast_defensive,
        }
