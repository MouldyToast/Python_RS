"""
content/bosses/jad_instance.py — TzHaar Fight Caves wave controller.

FLAT module (sibling of the jad.py boss spec) — never create a
content/bosses/jad/ directory; it would shadow jad.py exactly like the
kbd collision (see fix_kbd_module_collision_v1.md).

Division of labour (design decision #1):
  - jad.py (boss spec)   = how TzTok-Jad fights (blocked on Sitting 7)
  - generated npc stubs  = how each wave monster fights
  - THIS file            = which NPCs exist when, and where

Mechanics, all from authoritative sources:

WAVE COMPOSITION (OSRS wiki wave breakdown — closed form):
  Monster "values": Tz-Kih=1, Tz-Kek=3, Tok-Xil=7, Yt-MejKot=15,
  Ket-Zek=31, TzTok-Jad=63 (each = 2x lower + 1).  Wave n's monsters
  are the greedy decomposition of n into those values (at most two of
  each — automatic, since n < v[k+1] implies n <= 2*v[k]).
  Verified against the FULL wiki wave table (Template:TzHaar Fight
  Cave Waves, fetched raw): greedy matches all 62 waves exactly
  (e.g. w61=360,180,180 | w62=360,360); wave 63 spawns Jad alone —
  the healers listed beside him in the table are event-spawned.

SPAWN LOCATIONS (wiki + RuneLite spawn-predictor plugin,
damencs/spawn-predictor SpawnLocations.java — region-local tiles):
  NW=(10,50)  C=(30,30)  SE=(50,25)  S=(35,15)  SW=(10,15)
  Cycle (15 spots): SE SW C NW SW SE S NW C SE SW S NW C S
  On entry the game picks a start index ("rotation", 15 possible);
  monster i of wave w spawns at cycle[(start + (w-1) + i) % 15],
  placed in DESCENDING combat-level order.  Jad (wave 63):
  (start+62)%15 == (start+2)%15 — same spot as wave 3's monster,
  matching the wiki's stated rule exactly.

NPC IDS (rev-239 npc.sym, tzhaar_fightcave_swarm_*):
  Tz-Kih 3116/3117 (a/b), Tz-Kek 3118/3119, Tz-Kek split halves 3120,
  Tok-Xil 3121/3122, Yt-MejKot 3123/3124, Ket-Zek 3125/3126,
  TzTok-Jad 3127, Yt-HurKot healer 3128 (x4 at half HP).
  a/b variants distinguish doubles (the "off-coloured" one).

SPECIAL BEHAVIOURS handled here:
  - Tz-Kek (45) splits into two 3120 halves on death; the wave isn't
    complete until the halves die too.
  - Jad's 4 healers spawn when hp < 125 (server: getMaxHitpoints()>>1
    = 250>>1 = 125, NOT 150).  Polled per tick.  If they heal him back
    to FULL, the trigger re-arms and a fresh set spawns (server:
    spawned=false when hp >= maxHp).
  - Wave-complete → next wave after a short delay; Jad's own death
    routes grace through the normal boss_npcs path.

Rejoin after leaving/dying restarts at wave 1 (instance_started fires
on the join reset).  True logout-pauses-wave persistence waits for the
player-save arc.
"""
import logging
import random

from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings

logger = logging.getLogger("rsprox.content.bosses.jad")

# --- NPC ids (rev-239) -------------------------------------------------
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

# --- Spawn geometry (FightCaveSpawn.java) --------------------------------
# Absolute template coordinates — the server stores these directly and
# translates to the dynamic instance via getLocation().
FIGHTCAVES_REGION = 9551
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
LOC_CAVE_ENTRANCE = 11833           # entrance object (verify vs loc.sym)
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
    """Absolute (x, z) template tile for the current rotation counter.
    The instance system translates these to the dynamic region."""
    spot = CYCLE[rotation % CYCLE_MOD]
    return SPAWN_SPOTS[spot]


register_settings(InstanceSettings(
    key="jad",
    region_ids=[FIGHTCAVES_REGION],
    enter_coord=ENTER_COORD,
    exit_coord=EXIT_COORD,
    fee=0,                          # Fight Caves is free
    max_players=1,                  # solo minigame
    boss_npcs=[TZTOK_JAD],          # grace fires on Jad's death only
    boss_name="TzTok-Jad",
    recommended_combat=(70, 126),
    team_size=1,
    description="63 waves of TzHaar. Survive.",
    npc_spawns=[],                  # controller-driven, never static
    enter_objects=(LOC_CAVE_ENTRANCE,),
    exit_objects=(LOC_CAVE_EXIT,),
))


class JadInstanceScript(InstanceScript):
    key = "jad"

    def configure(self, bus, server):
        bus.subscribe_unbound("npc_death", self._on_npc_death)
        bus.subscribe_unbound("instance_started", self._on_started)
        bus.subscribe_unbound("instance_ended", self._on_ended)
        self._state = {}            # inst_id -> dict

    # Fight Caves is per-player: op1 on the entrance creates/rejoins a
    # private run, no menu (live has a confirm dialog; add later).
    def on_enter_object(self, player):
        mgr = self.manager
        if mgr.session_for_player(player) is not None:
            mgr._mes(player, "You are already inside an instance.")
            return
        owned = mgr.session_owned_by(self.key, mgr._pid(player))
        if owned is not None:
            result = mgr.join(player, owned, self._tick(), force_access=True)
        else:
            result = mgr.create(player, self.key, self._tick())
        self.complete_instance_entry(player, result)

    # ------------------------------------------------------------------
    # Wave lifecycle
    # ------------------------------------------------------------------
    def _on_started(self, instance_id=None, key=None, **_):
        if key != self.key:
            return
        session = self.manager.session_for_id(instance_id)
        if session is None:
            return
        self._state[instance_id] = {
            "wave": 0,
            "rotation": random.randint(0, 14),
            "healers_spawned": False,
            # Explicit alive roster (npc indexes). NEVER infer wave
            # completion from hp — Npc.hp is 0 until first engagement
            # (lazy init), so unattacked monsters read as dead.
            "alive": set(),
            "advancing": False,
        }
        logger.info(f"jad: session {instance_id} rotation="
                    f"{self._state[instance_id]['rotation']}")
        self.manager.schedule(WAVE_START_DELAY_TICKS,
                              lambda: self._next_wave(session))

    def _on_ended(self, instance_id=None, key=None, **_):
        if key == self.key:
            self._state.pop(instance_id, None)

    def _next_wave(self, session):
        state = self._state.get(session.id)
        if state is None or session.id not in self.manager.sessions:
            return
        if session.state != "active" or not session.occupants:
            return                  # reclaim/grace/empty — don't spawn
        state["advancing"] = False
        state["wave"] += 1
        wave = state["wave"]
        self.manager._message_occupants(
            session, f"<col=ef1020>Wave: {wave}</col>")

        if wave == FINAL_WAVE:
            self.manager._message_occupants(
                session, "<col=ef1020>Final Challenge!</col>")

        for type_id in wave_monsters(wave):
            x, z = spawn_tile(state["rotation"])
            npc = self.manager.spawn_in_instance(session, type_id, x, z)
            if npc is None:
                logger.warning(f"jad: spawn failed type={type_id} wave={wave}")
            else:
                state["alive"].add(npc.index)
                self._aggro(session, npc)
            # Advance rotation for non-alt NPCs (FightCaves.java:183-186)
            if type_id not in ALT_IDS:
                state["rotation"] += 1
        if wave == FINAL_WAVE:
            state["healers_spawned"] = False
            self.manager.schedule(1, lambda: self._poll_jad(session))

    def _on_npc_death(self, npc=None, **_):
        if npc is None:
            return
        inst_id = self.manager.instance_for_npc(npc)
        state = self._state.get(inst_id)
        if state is None:
            return
        session = self.manager.session_for_id(inst_id)
        if session is None:
            return

        state["alive"].discard(npc.index)

        # Tz-Kek splits into two level-22 halves where it died
        # (death tile is already in instance coords — raw spawn path)
        if npc.type_id in TZ_KEK:
            for dx in (0, 1):
                half = self._spawn_at_instance_tile(
                    session, TZ_KEK_SPAWN, npc.cur_x + dx, npc.cur_z)
                if half is not None:
                    state["alive"].add(half.index)
                    self._aggro(session, half)
            return                  # halves keep the wave alive

        if npc.type_id == TZTOK_JAD:
            return                  # grace handled via boss_npcs path

        if not state["alive"] and not state["advancing"]:
            if state["wave"] < FINAL_WAVE:
                state["advancing"] = True
                self.manager.schedule(WAVE_START_DELAY_TICKS,
                                      lambda: self._next_wave(session))

    def _aggro(self, session, npc):
        """Engage a spawn on the (solo) occupant — real Fight Caves
        monsters path to the player immediately.  Healers are
        deliberately NOT aggro'd (they run to Jad, not the player)."""
        if self.manager.npc_force_aggro is None:
            return
        players = self.manager._players_in(session)
        if players:
            self.manager.npc_force_aggro(players[0], npc)

    def _spawn_at_instance_tile(self, session, type_id, ix, iz):
        """Spawn at coords ALREADY in instance space (death tiles)."""
        npc = self.manager.spawn_npc_raw(session, type_id, ix, iz)
        return npc

    def _poll_jad(self, session):
        """Per-tick while Jad lives: spawn 4 healers at <= 150 HP.
        Trigger re-arms if they heal him back to full (wiki), so
        polling continues until he dies."""
        state = self._state.get(session.id)
        if state is None or session.id not in self.manager.sessions:
            return
        jad = next((n for n in self.manager.npcs_for_instance(session.id)
                    if n.type_id == TZTOK_JAD), None)
        if jad is None:
            return
        engaged = jad.max_hp > 0        # hp is lazy: 0 until first hit
        if engaged and jad.hp <= 0:
            return                      # actually dead — stop polling
        if engaged and state["healers_spawned"] and jad.hp >= jad.max_hp:
            state["healers_spawned"] = False        # healed to full: re-arm
        if (engaged and not state["healers_spawned"]
                and jad.hp < JAD_HEALER_TRIGGER_HP):
            state["healers_spawned"] = True
            for dx, dz in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                self._spawn_at_instance_tile(
                    session, YT_HURKOT, jad.cur_x + dx, jad.cur_z + dz)
            self.manager._message_occupants(
                session, "TzTok-Jad calls for his healers!")
        self.manager.schedule(1, lambda: self._poll_jad(session))

    @staticmethod
    def _jad_max_hp(jad):
        return getattr(jad, "max_hp", None) or 250   # Jad HP (osrs)
