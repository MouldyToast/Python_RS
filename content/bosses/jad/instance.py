"""Solo Fight Caves on the original terrain. Only the wave checkpoint survives logout."""
from dataclasses import dataclass, field
import random

from api.account.character.persistence_registry import PersistenceSegment
from api.combat.combat_commons import PLAYER_DEATH_FINISH_DELAY
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from api.inv_plugin.inventory_api import inv_add_or_drop
from api.stats.stats import send_stat


TZ_KIH = (3116, 3117)
TZ_KEK = (3118, 3119)
TZ_KEK_SPAWN = 3120         # split halves
TOK_XIL = (3121, 3122)
YT_MEJKOT = (3123, 3124)
KET_ZEK = (3125, 3126)
TZTOK_JAD = 3127
YT_HURKOT = 3128            # healer

# Healer trigger: getMaxHitpoints() >> 1 = 250 >> 1 = 125.
# NOT 150 — the server uses a bitshift, not a wiki approximation.
JAD_HEALER_TRIGGER_HP = 125

# Alt variant IDs — second NPC of a double.  These do NOT advance
# the spawn rotation counter (FightCaves.java:184).
ALT_IDS = frozenset({3117, 3119, 3122, 3124, 3126})

# value → (variant_a, variant_b); descending combat level = descending value
TIERS = [
    (63, (TZTOK_JAD, TZTOK_JAD)),
    (31, KET_ZEK),
    (15, YT_MEJKOT),
    (7, TOK_XIL),
    (3, TZ_KEK),
    (1, TZ_KIH),
]

FINAL_WAVE = 63
WAVE_START_DELAY_TICKS = 5          # server: cycle = 5 (FightCaves.java:150)

# Preserve the Python wave rotation and absolute spawn tiles.
SPAWN_SPOTS = {
    "SE": (2415, 5082),
    "SW": (2379, 5070),
    "C":  (2401, 5085),
    "NW": (2385, 5104),
    "S":  (2400, 5075),
}
# 15-entry cycle array, but the server wraps at % 14 (index 14 is
# unreachable).  Kept as 15 entries to match the source literal.
CYCLE = ["SE", "SW", "C", "NW", "SW", "SE", "S",
         "NW", "C", "SE", "SW", "S", "NW", "C", "S"]
CYCLE_MOD = 14              # FightCaveSpawn.java: rotation % 14
ENTER_COORD = (2412, 5114)          # initial spawn inside cave
EXIT_COORD = (2438, 5168, 0)        # Mor Ul Rek, outside the cave wall
LOC_CAVE_ENTRANCE = 11833
LOC_CAVE_EXIT = 11834


def wave_monsters(n):
    """Wave n (1..63) → list of npc type_ids, DESCENDING combat level,
    a/b variants alternating for doubles."""
    out = []
    remaining = n
    for value, variants in TIERS:
        count = 0
        while remaining >= value and count < 2:
            out.append(variants[count])
            remaining -= value
            count += 1
    assert remaining == 0, f"wave {n} decomposition failed"
    return out


def spawn_tile(rotation):
    """Original map tile for the current rotation counter."""
    spot = CYCLE[rotation % CYCLE_MOD]
    return SPAWN_SPOTS[spot]


TOKKUL = 6529
FIRE_CAPE = 6570
LOGOUT_VARBIT = 1548
VICTORIES = ("falling", "won")
RESUME_COORD = (2400, 5088, 0)


def inside_cave(x, z, level):
    return level == 0 and 2368 <= x < 2432 and 5056 <= z < 5120


register_settings(InstanceSettings(
    key="jad",
    region_ids=[],
    boundary=inside_cave,
    destroy_when_empty=True,
    leave_on_teleport=True,
    enter_coord=ENTER_COORD,
    exit_coord=EXIT_COORD,
    fee=0,                          # Fight Caves is free
    max_players=1,                  # solo minigame
    boss_npcs=[TZTOK_JAD],
    boss_name="TzTok-Jad",
    recommended_combat=(70, 126),
    team_size=1,
    description="63 waves of TzHaar. Survive.",
    npc_spawns=[],                  # controller-driven, never static
    enter_objects=(LOC_CAVE_ENTRANCE,),
    exit_objects=(LOC_CAVE_EXIT,),
))


@dataclass
class FightCaveRun:
    # The start of the current wave, or of the next one between waves.
    wave: int
    rotation: int
    result: str | None = None
    next_rotation: int = 0
    alive: set[int] = field(default_factory=set)
    pending_splits: int = 0
    healers_spawned: bool = False
    jad: object = None
    logout_requested: bool = False
    previous_range: int | None = None

    def outcome(self):
        # A save can race the delay between the lethal hit and npc_death.
        if self.jad is not None and self.jad.life_id in self.alive and self.jad.dead:
            return "falling"
        return self.result


class FightCaveSave(PersistenceSegment):
    key = "fight_cave"

    def save(self, session):
        run = getattr(session, self.key, None)
        if run is not None:
            return dict(wave=run.wave, rotation=run.rotation, result=run.outcome())

    @staticmethod
    def _read(data):
        if not isinstance(data, dict):
            return
        wave, rotation, result = data.get("wave"), data.get("rotation"), data.get("result")
        if (type(wave) is not int or not 1 <= wave <= FINAL_WAVE
                or type(rotation) is not int or not 0 <= rotation < CYCLE_MOD
                or result not in (None, "lost", *VICTORIES)
                or (result in VICTORIES and wave != FINAL_WAVE)):
            return
        return FightCaveRun(wave, rotation, result)

    def login_position(self, data):
        run = self._read(data)
        if run is not None:
            return EXIT_COORD if run.result else RESUME_COORD

    def load(self, session, data):
        session.fight_cave = self._read(data)


class JadInstanceScript(InstanceScript):
    key = "jad"

    def configure(self, bus, server):
        server.persistence_registry.register(FightCaveSave())
        bus.subscribe_unbound("session_engine_login", self._login)
        bus.subscribe_unbound("instance_player_join", self._join)
        bus.subscribe_unbound("instance_player_leave", self._leave)
        bus.subscribe_unbound("npc_death", self._on_npc_death)

    def _login(self, session, **_):
        if getattr(session, "fight_cave", None) is not None:
            self.on_enter_object(session)

    def on_enter_object(self, player):
        if self.manager.session_for_player(player) is not None:
            self.manager._mes(player, "You are already inside an instance.")
            return
        saved = getattr(player, "fight_cave", None)
        if saved and saved.result:
            if (player.cur_x, player.cur_z, player.cur_level) != EXIT_COORD:
                self.manager._telejump(player, *EXIT_COORD)
            if player.hp <= 0:
                self._restore_health(player)
            self._pay(player, saved)
            return
        result = self.manager.create(player, self.key, self._tick())
        if saved:
            if result[0] == "created":
                if (player.cur_x, player.cur_z, player.cur_level) == RESUME_COORD:
                    return  # The login build already placed the player here.
                result = ("created", result[1], RESUME_COORD)
            elif inside_cave(player.cur_x, player.cur_z, player.cur_level):
                self.manager._telejump(player, *EXIT_COORD)
        self.complete_instance_entry(player, result)

    def _join(self, player, key, **_):
        if key != self.key:
            return
        area = player.private_area
        run = getattr(player, "fight_cave", None)
        resume = run is not None
        if not resume:
            run = player.fight_cave = FightCaveRun(1, random.randint(0, 14) % CYCLE_MOD)
        run.previous_range = player.npc_info_state.render_distance
        player.npc_info_state.render_distance = 64
        player.varps.set_varbit(LOGOUT_VARBIT, 0)
        area.allow_logout = self._allow_logout
        area.death_override = self._death
        self._schedule_wave(area, run, 11 if resume else WAVE_START_DELAY_TICKS)

    def _leave(self, player, key, instance, logout=False, **_):
        if key != self.key:
            return
        run = player.fight_cave
        player.npc_info_state.render_distance = run.previous_range
        player.varps.set_varbit(LOGOUT_VARBIT, 0)
        run.result = run.outcome()
        self.server.ground_objs.rescue_private(instance, player, EXIT_COORD, self._tick())
        if logout or not player.logged_in:
            # Reconciliation may see a closed socket before the logout save.
            player.cur_x, player.cur_z, player.cur_level = EXIT_COORD
        elif run.result in VICTORIES and not inside_cave(player.cur_x, player.cur_z, player.cur_level):
            # A teleport can beat the scheduled exit after Jad falls.
            self._pay(player, run)
        elif run.result is None:
            player.fight_cave = None  # Abandonment by teleport or external removal.

    def _allow_logout(self, player):
        run = player.fight_cave
        if run.logout_requested or run.outcome() or not (run.alive or run.pending_splits):
            return True
        run.logout_requested = True
        player.varps.set_varbit(LOGOUT_VARBIT, 1)
        self.manager._mes(player, "The cave will pause after this wave. Log out again to leave now.")
        return False

    def on_exit_object(self, player):
        area = player.private_area
        if area is not None and area.key == self.key:
            self._finish(area, player)

    def _death(self, area, player):
        player.fight_cave.result = player.fight_cave.outcome() or "lost"

        def respawn():
            self._restore_health(player)
            if player.private_area is area:
                self._finish(area, player)

        return PLAYER_DEATH_FINISH_DELAY, respawn

    @staticmethod
    def _restore_health(player):
        player.hp = player.max_hp
        for stat in player.stats:
            send_stat(player, stat)

    def _finish(self, area, player):
        if player.private_area is not area or not player.logged_in:
            return
        run = player.fight_cave
        run.result = run.outcome() or "lost"
        self.default_leave_flow(player)
        self._pay(player, run)

    def _pay(self, player, run):
        if getattr(player, "fight_cave", None) is not run:
            return
        won = run.result in VICTORIES
        tokens = run.wave * (run.wave + 1) if run.wave > 1 else 0
        # Consume the claim before inventory updates can re-enter a logout save.
        player.fight_cave = None
        if tokens:
            rewards = [(TOKKUL, tokens + 4000), (FIRE_CAPE, 1)] if won else [(TOKKUL, tokens)]
            inv_add_or_drop(player, self.server, rewards)
        if run.result == "falling":
            # Teardown preceded the ordinary NPC death hook. Use the registered
            # Python pet table once, without recreating a dead actor on login.
            from content.pets.pet import award_pet_item

            for item, _ in self.server.drop_table_registry.roll(TZTOK_JAD) or ():
                award_pet_item(player, self.server, item)

    def _schedule_wave(self, area, run, delay):
        self.manager.schedule(delay, lambda: self._next_wave(area, run), session=area)

    @staticmethod
    def _owner(area, run):
        player = area.players.get(area.owner)
        if (player is not None and player.logged_in and player.private_area is area
                and player.fight_cave is run and not run.result):
            return player

    def _next_wave(self, area, run):
        player = self._owner(area, run)
        if not player:
            return
        rotation = run.rotation
        spawns = []
        for type_id in wave_monsters(run.wave):
            spawns.append((type_id, *spawn_tile(rotation)))
            if type_id not in ALT_IDS:
                rotation += 1
        actors = self.manager.npcs.spawn_group(area, spawns)
        if actors is None:
            self._schedule_wave(area, run, 2)
            return
        run.next_rotation = rotation % CYCLE_MOD
        run.alive = {npc.life_id for npc in actors}
        self.manager._mes(player, f"<col=ef1020>Wave: {run.wave}</col>")
        if run.wave == FINAL_WAVE:
            self.manager._mes(player, "<col=ef1020>Final Challenge!</col>")
            run.jad, = actors
            self.manager.schedule(1, lambda: self._poll_jad(area, run), session=area)
        for npc in actors:
            self.server.combat_system.engage_npc(npc, player)

    def _on_npc_death(self, npc=None, killer_session=None, **_):
        area = getattr(npc, "private_area", None)
        if getattr(area, "key", None) != self.key or self.manager.npcs.instance_id(npc) != area.id:
            return
        player = area.players.get(area.owner)
        if player is None:
            return
        run = player.fight_cave
        if npc.life_id not in run.alive:
            return
        run.alive.remove(npc.life_id)
        if npc is run.jad:
            # process_deaths skips kill hooks for an already disconnected hero.
            run.result = "falling" if killer_session is None and not player.logged_in else "won"
            self.manager.schedule(3, lambda: self._finish(area, player), session=area)
        elif npc.type_id in TZ_KEK:
            run.pending_splits += 1
            self._split(area, run, npc.cur_x, npc.cur_z)
        elif not run.alive and not run.pending_splits and run.result is None:
            run.rotation = run.next_rotation
            run.wave += 1
            if run.logout_requested:
                self.manager._mes(player, "The Fight Cave is paused. You may now log out.")
            else:
                self._schedule_wave(area, run, WAVE_START_DELAY_TICKS)

    def _split(self, area, run, x, z):
        player = self._owner(area, run)
        if player is None:
            return
        halves = self.manager.npcs.spawn_group(area, [(TZ_KEK_SPAWN, x + dx, z) for dx in (0, 1)])
        if halves is None:
            self.manager.schedule(2, lambda: self._split(area, run, x, z), session=area)
            return
        run.pending_splits -= 1
        for npc in halves:
            run.alive.add(npc.life_id)
            self.server.combat_system.engage_npc(npc, player)

    def _poll_jad(self, area, run):
        player = self._owner(area, run)
        jad = run.jad
        if (player is None or not self.manager.npcs.is_live(area, jad)
                or jad.life_id not in run.alive or (jad.max_hp and jad.hp <= 0)):
            return
        if jad.max_hp and jad.hp >= jad.max_hp:
            run.healers_spawned = False
        if jad.max_hp and jad.hp < JAD_HEALER_TRIGGER_HP and not run.healers_spawned:
            tiles = [(YT_HURKOT, jad.cur_x + dx, jad.cur_z + dz)
                     for dx, dz in ((-2, 0), (2, 0), (0, -2), (0, 2))]
            if self.manager.npcs.spawn_group(area, tiles) is not None:
                run.healers_spawned = True
                self.manager._mes(player, "TzTok-Jad calls for his healers!")
        self.manager.schedule(1, lambda: self._poll_jad(area, run), session=area)
