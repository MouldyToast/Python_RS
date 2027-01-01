from dataclasses import dataclass, field

from api.config.refs import NON_PERSISTENT_VARPS


@dataclass(eq=False, kw_only=True)
class Player:
    username: str = ""
    player_index: int = -1
    spawn_x: int = 3222
    spawn_z: int = 3218
    spawn_level: int = 0
    private_area: object = None
    cur_level: int = 0
    cur_x: int = 3222
    cur_z: int = 3218
    prev_x: int = -1
    prev_z: int = -1
    last_move_cycle: int | None = None
    last_step_from: tuple[int, int] | None = None
    stepped: bool = False
    follow_snapshot: tuple[int, int, tuple[int, int] | None, bool] | None = None
    target_x: int = -1
    target_z: int = -1
    running: bool = False
    run_energy_units: int = 10000
    ran_this_tick: bool = False
    run_weight: int = 0
    _run_load: tuple | None = None
    ctrl_run: bool | None = None
    teleport_serial: int = 0
    follow_target: "Player | None" = None
    followed_teleport_serial: int | None = None
    build_center_x: int = 3222
    build_center_z: int = 3218
    visible_zone_keys: set = field(default_factory=set)
    last_processed_zone: object = None
    last_processed_area_coord: tuple[int, int, int] | None = None
    kourend_active: bool = False
    multiway_active: bool | None = None
    varps: object = None
    music_mode: int = 2
    music_track: object = None
    music_ticks: int = 0
    music_region: int = -1
    invs: dict = field(default_factory=dict)
    worn: object = None
    stats: object = None
    hp: int = 10
    max_hp: int = 10
    combat: object = None
    # Transient map-clock deadlines shared across attacks and skills.
    action_delay: int = -1
    skill_anim_delay: int = -1
    _production_attr: str | None = None
    _autocast_defensive: object = None
    _path: object = None
    _route: object = None
    pending_input: object = None
    regen_clock: int | None = None
    interaction: object = None
    obj_charges: object = None
    debug_inv: object = None
    saved_autocast: object = None

    @property
    def run_energy(self):
        return self.run_energy_units / 100

    @run_energy.setter
    def run_energy(self, percent):
        from api.stats.stats import energy_units
        self.run_energy_units = energy_units(percent)

    def to_save_dict(self):
        from engine.game.item import save_item

        stats_rows = None
        if self.stats is not None:
            stats_rows = [
                {"stat": sid, "vis_level": lvl, "base_level": lvl,
                 "fine_xp": centi}
                for sid, (lvl, centi) in sorted(self.stats.items())
            ]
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
            varp_map = self.varps.varps.copy()
            for key in NON_PERSISTENT_VARPS:
                varp_map.pop(key, None)
        autocast = None
        if self.saved_autocast is not None:
            autocast = {k: list(v) for k, v in self.saved_autocast.items()}
        # A live private area cannot survive a restart. Public visitors can
        # share the same coordinates, so recovery must follow membership.
        position = self.cur_x, self.cur_z, self.cur_level
        if self.private_area is not None and self.private_area.spec.boundary(*position):
            position = self.private_area.spec.exit_coord
        return {
            "username": self.username,
            "spawn_x": self.spawn_x,
            "spawn_z": self.spawn_z,
            "spawn_level": self.spawn_level,
            "cur_x": position[0],
            "cur_z": position[1],
            "cur_level": position[2],
            "running": self.running,
            "run_energy": self.run_energy,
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
