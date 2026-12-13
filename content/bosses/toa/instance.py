"""
content/bosses/toa/instance.py — Tombs of Amascut raid controller.

The controller owns room transitions, raid state, interactions, and puzzles.
Each boss spec defines how that boss fights.

Sitting 1: skeleton — lobby entry, Nexus doors, room transitions.
Sitting 2: Crondis puzzle — palm tree spawning, watering interaction,
           puzzle completion gate, continue to Zebak.

Architecture (non-negotiable):
  instance_manager.py, instance_settings.py, instance_session.py are
  NEVER modified for content. This file is self-contained. The controller
  patches session.spec fields directly before/after calling swap_region().
"""
import logging

from api.config import refs
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings, register_settings
from content import toa_party
from content import toa_scaling
from content import toa_mechanics

logger = logging.getLogger("rsprox.content.bosses.toa")


# ======================================================================
# Room definitions (static data, not in the settings registry)
# ======================================================================

class Room:
    __slots__ = ("region", "enter", "bosses", "exit_locs", "continue_locs",
                 "src_levels")
    def __init__(self, region, enter, bosses=None,
                 exit_locs=None, continue_locs=None, src_levels=None):
        self.region = region        # mapsquare region ID
        self.enter = enter          # STATIC (x, z) inside the source block
        self.bosses = bosses or []  # npc type_ids that count as boss kills
        self.exit_locs = exit_locs or []      # loc IDs: Leave → Nexus
        self.continue_locs = continue_locs or []  # loc IDs: puzzle → boss
        self.src_levels = src_levels or [0, 1]  # ToA rooms need both levels

ROOMS = {
    # --- Nexus (hub) ---
    "nexus":    Room(14160, (3552, 5152), src_levels=[0, 1]),

    # --- Crondis path ---
    "crondis":  Room(15698, (3955, 5280),
                     exit_locs=[45453],          # toa_crondis_exit
                     continue_locs=[45397]),     # toa_path_crondis_continue
    "zebak":    Room([15444, 15700], (3960, 5408), bosses=[11730, 11732],
                     exit_locs=[45543]),          # toa_zebak_exit

    # --- Scabaras path ---
    "scabaras": Room(14162, (3522, 5280),
                     continue_locs=[45337]),     # toa_scabaras_continue
    "kephri":   Room(14164, (3534, 5408), bosses=[11719, 11720, 11721]),

    # --- Apmeken path ---
    "apmeken":  Room(15186, (3792, 5280),
                     continue_locs=[45500]),     # toa_path_apmeken_continue
    "baba":     Room(15188, (3808, 5408), bosses=[11778]),

    # --- Het path ---
    "het":      Room(14674, (3698, 5280)),
    "akkha":    Room(14676, (3680, 5408), bosses=[11789, 11790, 11791, 11792]),

    # --- Wardens ---
    "wardens1": Room(15184, (3808, 5152), bosses=[11751, 11752],
                     exit_locs=[45129]),          # toa_door_exit_wardens
    "wardens2": Room(15696, (3936, 5152)),

    # --- Tomb (vault / loot room) ---
    "tomb":     Room(14672, (3680, 5152)),
}

# Puzzle → boss room mapping (puzzle complete → swap to boss)
PUZZLE_TO_BOSS = {
    "crondis": "zebak",
    "scabaras": "kephri",
    "apmeken": "baba",
    "het": "akkha",
}

# Path key → which puzzle room starts it
PATH_ROOMS = {
    "crondis": "crondis",
    "scabaras": "scabaras",
    "apmeken": "apmeken",
    "het": "het",
}


# ======================================================================
# Loc IDs (verified in dump.loc, all have op1=Enter)
# ======================================================================

# Overworld lobby entrance
LOC_LOBBY_ENTRY = 46089             # toa_lobby_raid_entry

# Grouping Obelisk — opens the party finder (46069 is the no-op variant)
LOC_GROUPING_OBELISK = 46068        # toa_grouping_board

# Nexus path doors — each path has 3 variants (open / unselected / closed)
LOC_SCABARAS_DOOR       = 46155     # toa_nexus_scabaras_door
LOC_SCABARAS_UNSELECTED = 46156     # toa_nexus_scabaras_door_unselected
LOC_APMEKEN_DOOR        = 46158     # toa_nexus_apmeken_door
LOC_APMEKEN_UNSELECTED  = 46159     # toa_nexus_apmeken_door_unselected
LOC_CRONDIS_DOOR        = 46161     # toa_nexus_crondis_door
LOC_CRONDIS_UNSELECTED  = 46162     # toa_nexus_crondis_door_unselected
LOC_HET_DOOR            = 46164     # toa_nexus_het_door
LOC_HET_UNSELECTED      = 46165     # toa_nexus_het_door_unselected
LOC_WARDENS_DOOR        = 46167     # toa_nexus_wardens_door
LOC_WARDENS_OPEN        = 46168     # toa_nexus_wardens_door_open

# Door loc → path key
DOOR_TO_PATH = {
    LOC_CRONDIS_DOOR: "crondis",
    LOC_CRONDIS_UNSELECTED: "crondis",
    LOC_SCABARAS_DOOR: "scabaras",
    LOC_SCABARAS_UNSELECTED: "scabaras",
    LOC_APMEKEN_DOOR: "apmeken",
    LOC_APMEKEN_UNSELECTED: "apmeken",
    LOC_HET_DOOR: "het",
    LOC_HET_UNSELECTED: "het",
}

# Generic in-room transition locs (used by rooms without their own)
LOC_ROOM_EXIT     = 45128           # toa_door_exit
LOC_ROOM_CONTINUE = 45131           # toa_door_continue

# Zebak entrance corridor → boss arena transition
LOC_ZEBAK_TELEPORT = 45506          # zebak_teleport ("Teleport crystal", op1=Use)
ZEBAK_ARENA = (3936, 5408)          # boss arena center (crystal destination)

# Boss teleport crystals — one in each boss room's entrance corridor
LOC_KEPHRI_CRYSTAL   = 45505        # kephri_teleport
LOC_BABA_CRYSTAL     = 45754        # baba_teleport
LOC_AKKHA_CRYSTAL    = 45866        # akkha_teleport
LOC_WARDENS_CRYSTAL  = 45579        # wardens_teleport
LOC_CONTINUE_CRYSTAL = 45137        # toa_teleport_crystal_continue (generic)
LOC_WARDENS_CONTINUE = 45138        # toa_teleport_crystal_continue_wardens

# Crystal loc → boss room key mapping
CRYSTAL_TO_ROOM = {
    LOC_ZEBAK_TELEPORT:  "zebak",
    LOC_KEPHRI_CRYSTAL:  "kephri",
    LOC_BABA_CRYSTAL:    "baba",
    LOC_AKKHA_CRYSTAL:   "akkha",
    LOC_WARDENS_CRYSTAL: "wardens1",
    LOC_WARDENS_CONTINUE: "wardens1",
}

# All exit loc IDs across all rooms (generic + per-room)
ALL_EXIT_LOCS = {
    45128,  # toa_door_exit (generic)
    45130,  # toa_door_exit_small
    45453,  # toa_crondis_exit
    45543,  # toa_zebak_exit
    45129,  # toa_door_exit_wardens
}

# All continue loc IDs (generic + per-room)
ALL_CONTINUE_LOCS = {
    45131,  # toa_door_continue (generic)
    45397,  # toa_path_crondis_continue
    45337,  # toa_scabaras_continue
    45500,  # toa_path_apmeken_continue
}

# Barrier — blockwalk=yes 1x1 loc, op1=Pass. Divides rooms into sections.
LOC_BARRIER = 45135                 # toa_path_barrier


# ======================================================================
# Coordinates
# ======================================================================

NEXUS_ENTER = (3552, 5152)          # Nexus center tile
LOBBY_EXIT  = (3359, 9113, 0)       # overworld, near lobby entry loc


# ======================================================================
# Varp IDs for minimum HUD stability
# ======================================================================

# HUD CS2 scripts redraw on vartransmit of varps 3588-3592.
# Sending zeroes prevents client errors. Full wiring is sitting 8.
TOA_TRANSMIT_VARPS = [
    refs.varps.toa_temp_transmit_1,
    refs.varps.toa_temp_transmit_2,
    refs.varps.toa_temp_transmit_3,
    refs.varps.toa_temp_transmit_4,
    refs.varps.toa_temp_transmit_5,
]


# ======================================================================
# Crondis puzzle constants (CrondisPuzzleDetector.java + dump.npc)
# ======================================================================

# Palm tree NPC IDs — 5 visual stages of the same tree.
# 11700-11703 have op1=Water.  11704 has no ops (fully watered).
PALM_STAGES = [11700, 11701, 11702, 11703, 11704]
PALM_WATERED = 11704                # final stage = puzzle complete
PALM_WATERABLE = set(PALM_STAGES[:4])

# Spawn coord: size-5 NPC at region-local (30, 30).
# Region 15698 base = (3904, 5248) → static (3934, 5278).
PALM_SPAWN = (3934, 5278)

# --- Water loop (CrondisPuzzleDetector.java + dump.obj/dump.loc) ---
CRONDIS_CONTAINER = 27295           # toa_crondis_water_container
                                    # (op3=Take, iop1=Check, iop2=Empty)
CRONDIS_WATERFALLS = (45398, 45399) # toa_crondis_water_source (+dry),
                                    # both op1=Fill
CRONDIS_FILL_AMOUNT = 100           # one container holds 100 units
CRONDIS_WATER_BASE = 175            # tree needs 175 + 125/extra player
CRONDIS_WATER_PER_EXTRA = 125
ANIM_WATER_PALM = 827               # player watering animation
HITMARK_WATER_UP = 11               # water absorbed (green splat)
HITMARK_WATER_DOWN = 15             # water lost (croc eating)

# Container ground spawns — live positions (verified in-game):
# one north and one south of the palm.
CRONDIS_CONTAINER_SPAWNS = [
    (3938, 5287), (3934, 5273),
]

# --- Crocodiles (11705: HP=30, size=2, op2=Attack) ---
CRONDIS_CROC = 11705
CROC_SPAWN_TILES = [(3923, 5272), (3048, 5272)]  # corridor mouths;
                                                 # adjust after testing
CROC_SPAWN_INTERVAL = 27            # ticks between spawn attempts
CROC_MAX_ALIVE = 2
CROC_EAT_INTERVAL = 3               # ticks between bites when adjacent
CROC_EAT_AMOUNT = 8                 # water drained per bite

# --- Spear traps (dump.loc + seq.sym) ---
LOC_ROW_TRAP        = 45415         # statue, width=2, blockwalk
LOC_ROW_TRAP_FIRE   = 45416         # spear hit strip, width=3, walkable
LOC_COLUMN_TRAP     = 45414         # column statue, length=2
ANIM_TRAP_ACTIVATE  = 9563          # crondis_spear_trap_activate
ANIM_TRAP_SPEAR     = 9565          # crondis_spear_trap_spear02 —
                                    # 12 frames: fluid glide out +
                                    # rapid 8-frame retract (9564 is
                                    # the 3-frame teleport version)
ANIM_TRAP_IDLE      = 9562          # crondis_spear_trap_idle (mouth
                                    # shut) — used to snap-close the
                                    # statue after the retract
ANIM_COLUMN_TRAP    = 9547          # crondis_column_trap_anim
# ── Trap firing patterns (transcribed from live video) ─────────────
# Per corridor: a repeating timeline anchored to room entry.
#   cycle: pattern length in ticks (1 tick = 0.6s of video)
#   steps: (tick_offset, [statue indices]) — the offset is when the
#          statue BEGINS its fire animation (wind-up start).  Same
#          offset = simultaneous; the spear/damage choreography
#          follows automatically.
# Statue indices come from the "trap map" log lines printed on room
# entry (ordered entrance→waterfall).  Corridors without an entry use
# "default".  All four corridors evaluate concurrently.
# Indices 0-4 = left wall entrance→waterfall,
# 5-9 = right wall entrance→waterfall (side-major ordering).

# NE/NW: pairs ripple entrance→waterfall together.
_RIPPLE = {"cycle": 9, "steps": [
    (0, [0, 5]),        # entrance pair fires together
    (1, [1, 6]),
    (2, [2, 7]),
    (3, [3, 8]),
    (4, [4, 9]),        # waterfall pair; 4 quiet ticks then repeat
]}

# SW: burst pattern — 3 groups, thicker middle band.
_SW_BURST = {"cycle": 9, "steps": [
    (0, [0, 5, 6]),
    (1, [1, 2, 7, 8]),
    (2, [3, 4, 9]),
]}

# SE: converging — left ripples entrance→waterfall,
# right ripples waterfall→entrance, meeting in the middle.
# TODO: confirm from video — adjust if the pairing is off.
_SE_CONVERGE = {"cycle": 9, "steps": [
    (0, [0, 9]),        # L entrance + R waterfall
    (1, [1, 8]),
    (2, [2, 7]),        # middle pair
    (3, [3, 6]),
    (4, [4, 5]),        # L waterfall + R entrance
]}

CRONDIS_TRAP_PATTERNS = {
    "default": _RIPPLE,
    "sw": _SW_BURST,
    "se": _SE_CONVERGE,
    "nw": _RIPPLE,
    "ne": _RIPPLE,
}

# Phase offset per corridor (ticks ahead of the global clock).
# All four run the same _RIPPLE pattern but start at different
# points in the cycle.  Offset 0 = no shift; higher = fires earlier.
# ── Fill these in from video.  NW looks ~2 ticks ahead of NE. ──
CRONDIS_TRAP_PHASES = {
    "ne": 0,            # reference corner
    "nw": 2,            # fires 2 ticks earlier than NE
    "se": 0,            # TODO: measure from video
    "sw": 2,            # TODO: measure from video
}
TRAP_WINDUP_TICKS   = 3             # anim 9563 frames 1-12 = 90 cs of
                                    # wind-up before the strike pose
TRAP_HIT_DELAY      = 1             # spear thrust → damage
SPEAR_VISIBLE_TICKS = 3             # anim 9564 = 90 client-ticks (1.8s)
TRAP_DAMAGE_MIN     = 4             # tune — detector has no numbers
TRAP_DAMAGE_MAX     = 9


# ======================================================================
# Zebak constants (ZebakDetector.java + toa_npc_definitions.txt)
# ======================================================================

# NPC phase IDs
ZEBAK_NORMAL   = 11730              # toa_zebak
ZEBAK_ENRAGED  = 11732              # toa_zebak_enraged
ZEBAK_DEAD     = 11733              # toa_zebak_dead
ZEBAK_BOSS_IDS = {ZEBAK_NORMAL, ZEBAK_ENRAGED}

# Spawn coord: size-9 NPC, region 15700 base = (3904, 5376).
# Region-local (28, 28) → static (3932, 5404).
# Centered in the arena — adjust after in-game testing.
ZEBAK_SPAWN = (3918, 5404)

# In the constants block, after ZEBAK_SPAWN
ZEBAK_TAIL_SPAWN = (3909, 5404)   # ~8 tiles west of body

# Path that Zebak's death clears
ZEBAK_PATH = "crondis"

# --- Tail NPC (co-rendered behind Zebak, anim = main body + 1) ---
ZEBAK_TAIL       = 11731        # toa_zebak_tail (size=9, minimap=no)
ZEBAK_TAIL_DEAD  = 11734        # toa_zebak_tail_dead

# --- Sub-NPCs ---
ZEBAK_JUG          = 11735      # op1=Push, op3=Pull, op4=Hit, HP=5
ZEBAK_JUG_ROLLING  = 11736      # rolling state (walkanim=boulder_rolling)
ZEBAK_BOULDER      = 11737      # roar safespot, HP=150
ZEBAK_WAVE         = 11738      # tidal wave NPC, size=1

# --- Acid pool locs (dynamic LOC_ADD during vomit phase) ---
ZEBAK_VOMIT_LOCS = [45570, 45571, 45572, 45573, 45574, 45575, 45576]
VOMIT_SHAPE = 10                # ground_decor
VOMIT_ANGLE = 0

# --- Anims (toa_seq_symbols.txt) ---
VOMIT_ANIM             = 9632  # npc_zebak01_attack_special (vomit body motion)
VOMIT_TAIL_ANIM        = 9633  # npc_zebak02_attack_special
ZEBAK_ANIM_ROAR        = 9628  # npc_zebak01_attack_roar (shockwave)
ZEBAK_ANIM_TAIL_SLAM   = 9630  # npc_zebak01_attack_tail (tidal wave)
ZEBAK_ANIM_DEATH       = 9634  # npc_zebak01_death
ZEBAK_ANIM_DEAD        = 9636  # npc_zebak01_dead (body stays on ground)
ZEBAK_TAIL_ANIM_DEATH  = 9635  # npc_zebak02_death
ZEBAK_TAIL_ANIM_DEAD   = 9637  # npc_zebak02_dead

# --- Spotanims (toa_spotanim_symbols.txt) ---
SPOT_ROAR_DUST       = 2184    # zebak_roar_wave_dust (earthquake AoE)
SPOT_ROAR_DUST_SHORT = 2953    # zebak_roar_wave_dust_short
SPOT_VOMIT_PROJ      = 2194    # zebak_vomit_projectile0
SPOT_JUG_BREAK       = 2192    # zebak_waterjug_break
SPOT_JUG_SPLASH      = 2193    # zebak_waterjug_splash_travel
SPOT_ROCK_FALL       = 2195    # zebak_rock_fall
SPOT_DUST_FALL       = 2174    # zebak_dustfall01
SPOT_BOULDER_TRAVEL  = 2172    # zebak_safespot_travel (boulder projectile)
SPOT_JUG_TRAVEL      = 2173    # zebak_waterjug_travel (jug projectile)
SPOT_SHIELD_BREAK    = 2191    # zebak_shield_break (boulder shatters)

# --- Special attack HP thresholds (fraction of max HP) ---
ZEBAK_SPECIAL_THRESHOLDS = [0.85, 0.70, 0.55, 0.40]

# Special types (alternate: roar, wave, roar, wave)
SPECIAL_GREAT_ROAR = 0
SPECIAL_TIDAL_WAVE = 1

# --- Vomit + Roar tuning ---
# Flight config: high-arc lob from Zebak's mouth to ground
# (start_h, end_h, delay, angle, length_adj, progress, step_mult)
PROJ_VOMIT = (240, 0, 30, 25, 5, 64, 8)
VOMIT_LAND_TICKS    = 3        # ticks from vomit fire to everything landing
ROAR_REACTION_TICKS = 8        # ticks between landing and roar shockwave
ROAR_ACID_COUNT     = 12       # acid tiles per vomit volley
ROAR_BOULDER_COUNT  = 3        # boulders spawned per volley
ROAR_JUG_COUNT      = 2        # jugs spawned per volley
ROAR_DAMAGE         = 60       # typeless if not behind boulder when roar hits
ROAR_SAFE_DIST      = 3        # tiles from boulder center = safe

# --- Acid pool tuning ---
ACID_DAMAGE        = 6         # per acid tick
ACID_TICK_INTERVAL = 2         # every N zebak ticks

# --- Jug tuning ---
JUG_CLEAR_RADIUS   = 2         # 5×5 = center ± 2

# --- Arena bounds (walkable floor for acid/boulders) ---
# Region 15700, base = (3904, 5376).  Zebak at (3918, 5404).
ARENA_X_MIN, ARENA_X_MAX = 3927, 3942
ARENA_Z_MIN, ARENA_Z_MAX = 5399, 5417

# --- Wave spawn bounds (extends into the water beyond the arena) ---
# Waves originate from the water and wash across the floor.
# X: wider than the walkable area by ~3 tiles each side
# Z: start a few tiles beyond the south/north arena edges
WAVE_X_MIN  = ARENA_X_MIN - 3          # 3924
WAVE_X_MAX  = ARENA_X_MAX + 3          # 3945
WAVE_Z_SOUTH = ARENA_Z_MIN - 3         # 5396 (south water edge)
WAVE_Z_NORTH = ARENA_Z_MAX + 3         # 5420 (north water edge)
WAVE_LINE_WIDTH = WAVE_X_MAX - WAVE_X_MIN + 1   # 22 positions

# --- Tidal wave tuning ---
WAVE_LINE_LENGTH   = WAVE_LINE_WIDTH              # one NPC per tile across wave width (22)
WAVE_GAP_COUNT     = 2         # gaps in the line (safe lanes)
WAVE_DAMAGE_MIN    = 6
WAVE_DAMAGE_MAX    = 10
WAVE_DURATION      = 20        # ticks before wave NPCs despawn

# Boulder spawn positions (static coords, spread around arena)
BOULDER_POSITIONS = [
    (3930, 5403),   # SW
    (3938, 5413),   # NE
    (3934, 5401),   # S center
]

JUG_POSITIONS = [
    (3931, 5409),   # W center
    (3937, 5405),   # E center
]


# ======================================================================
# Settings registration (one row, module load)
# ======================================================================

register_settings(InstanceSettings(
    key="toa",
    region_ids=[14160],             # initial room = Nexus
    enter_coord=NEXUS_ENTER,
    exit_coord=LOBBY_EXIT,
    fee=0,
    max_players=8,
    multiway=True,
    destroy_when_empty=True,
    boss_npcs=[],                   # patched per room by controller
    npc_spawns=[],                  # patched per room by controller
    spawn_on_first_join=False,
    boss_name="Tombs of Amascut",
    description="An ancient tomb beneath the Jaltevas Pyramid.",
    enter_objects=(LOC_LOBBY_ENTRY,),
    exit_objects=(),                 # exit handled by in-room loc wiring
))


# ======================================================================
# Controller
# ======================================================================

class ToaInstanceScript(InstanceScript):
    key = "toa"

    def configure(self, bus, server):
        self._raids = {}            # inst_id -> raid state dict

        # --- Nexus path doors ---
        for loc_id in DOOR_TO_PATH:
            bus.subscribe_if_absent("loc_op1", loc_id,
                                    self._on_nexus_door)

        # Wardens door (after all 4 paths cleared)
        bus.subscribe_if_absent("loc_op1", LOC_WARDENS_DOOR,
                                self._on_wardens_door)
        bus.subscribe_if_absent("loc_op1", LOC_WARDENS_OPEN,
                                self._on_wardens_door)

        # --- In-room transitions (all known exit + continue locs) ---
        for loc_id in ALL_EXIT_LOCS:
            bus.subscribe_if_absent("loc_op1", loc_id,
                                    self._on_room_exit)
        for loc_id in ALL_CONTINUE_LOCS:
            bus.subscribe_if_absent("loc_op1", loc_id,
                                    self._on_room_continue)

        # --- Barrier (Pass) ---
        bus.subscribe_if_absent("loc_op1", LOC_BARRIER,
                                self._on_barrier_pass)

        # --- Per-room transition locs (teleport crystals) ---
        bus.subscribe_if_absent("loc_op1", LOC_ZEBAK_TELEPORT,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_KEPHRI_CRYSTAL,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_BABA_CRYSTAL,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_AKKHA_CRYSTAL,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_WARDENS_CRYSTAL,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_WARDENS_CONTINUE,
                                self._on_boss_crystal)
        bus.subscribe_if_absent("loc_op1", LOC_CONTINUE_CRYSTAL,
                                self._on_boss_crystal)

        # --- Party system (Grouping Obelisk + 772/774 dispatch) ---
        toa_party.init(bus, server)
        bus.subscribe_if_absent("loc_op1", LOC_GROUPING_OBELISK,
                                self._on_obelisk_click)

        # --- NPC interactions ---
        for npc_id in PALM_WATERABLE:
            bus.subscribe_if_absent("npc_op1", npc_id,
                                    self._on_water_palm)

        # --- Zebak jug interactions (op1=Push, op3=Pull, op4=Hit) ---
        bus.subscribe_if_absent("npc_op1", ZEBAK_JUG,
                                self._on_jug_push)
        bus.subscribe_if_absent("npc_op3", ZEBAK_JUG,
                                self._on_jug_pull)
        bus.subscribe_if_absent("npc_op4", ZEBAK_JUG,
                                self._on_jug_hit)
        # op2=Attack isn't in the cache def, but the combat system's
        # generic handler fires for all ops. Register op2 so ranged/
        # magic attacks that path through the attack handler also
        # break the jug.
        bus.subscribe_if_absent("npc_op2", ZEBAK_JUG,
                                self._on_jug_hit)

        # --- Crondis water loop ---
        for loc_id in CRONDIS_WATERFALLS:
            bus.subscribe_if_absent("loc_op1", loc_id,
                                    self._on_fill_container)
        # Inventory item ops (bus-first hook published by
        # handle_inventory_click before its equip/drop defaults):
        # iop1 = Check, iop2 = Empty.
        bus.subscribe_if_absent("held_op1", CRONDIS_CONTAINER,
                                self._on_check_container)
        bus.subscribe_if_absent("held_op2", CRONDIS_CONTAINER,
                                self._on_empty_container)

        # --- Bus events ---
        bus.subscribe_unbound("instance_started", self._on_started)
        bus.subscribe_unbound("instance_ended", self._on_ended)
        bus.subscribe_unbound("instance_player_leave", self._on_player_leave)
        bus.subscribe_unbound("npc_death", self._on_npc_death)
        bus.subscribe_unbound("player_death", self._on_player_death)
        bus.subscribe_unbound("session_logout", self._on_toa_logout)

        # --- Osmumten teleport NPC (click to return to nexus) ---
        bus.subscribe_if_absent("npc_op1", toa_scaling.OSMUMTEN_NPC_ID,
                                self._on_osmumten_click)

        # --- Consumable restrictions ---
        bus.subscribe_unbound("player_eat", self._on_player_eat)
        bus.subscribe_unbound("player_drink", self._on_player_drink)

    # ------------------------------------------------------------------
    # Instance entry (overworld lobby → create Nexus)
    # ------------------------------------------------------------------
    def on_enter_object(self, player):
        mgr = self.manager
        if mgr.session_for_player(player) is not None:
            mgr._mes(player, "You are already inside an instance.")
            return

        party = toa_party.get_party(player.username.lower())
        if party is None:
            # --- Solo: unchanged behavior + solo HUD ---
            owned = mgr.session_owned_by(self.key, mgr._pid(player))
            if owned is not None:
                result = mgr.join(player, owned, self._tick(),
                                  force_access=True)
            else:
                result = mgr.create(player, self.key, self._tick())
            self.complete_instance_entry(player, result)
            if result[0] != "failed":
                toa_party.open_raid_hud(
                    player,
                    elapsed_ticks=result[1].elapsed_ticks(self._tick()))
                raid = self._raids.get(result[1].id)
                if raid is not None:
                    self.manager._mes(player,
                        f"You enter the Tombs of Amascut "
                        f"({raid.mode} Mode)...")
            return

        if player.username.lower() == party.leader:
            # --- Leader: create, then pull in all online members ---
            result = mgr.create(player, self.key, self._tick())
            if result[0] == "failed":
                mgr._mes(player, result[1])
                return
            _, inst_session, _ = result
            self.complete_instance_entry(player, result)
            toa_party.set_party_entered(party)      # Step Inside Now!
            elapsed = inst_session.elapsed_ticks(self._tick())
            toa_party.open_raid_hud(player, party, elapsed_ticks=elapsed)
            raid = self._raids.get(inst_session.id)
            if raid is not None:
                self.manager._mes(player,
                    f"You enter the Tombs of Amascut "
                    f"({raid.mode} Mode)...")
                if raid.time_limit_minutes != -1:
                    self.manager._mes(player,
                        f"Overall time to beat: "
                        f"<col=ef1020>{raid.time_limit_minutes}:00"
                        f"</col>. The timer starts upon choosing "
                        f"your first path.")
            for member_name in party.members:
                if member_name == player.username.lower():
                    continue
                member = toa_party._resolve(member_name)
                if member is None:
                    continue
                join_result = mgr.join(member, inst_session,
                                       self._tick(), force_access=True)
                self.complete_instance_entry(member, join_result)
                if join_result[0] != "failed":
                    toa_party.open_raid_hud(member, party,
                                            elapsed_ticks=elapsed)
        else:
            # --- Member: join the leader's instance if it exists ---
            leader_session = mgr.session_owned_by(self.key, party.leader)
            if leader_session is None:
                mgr._mes(player, "Your party leader has not entered yet.")
                return
            result = mgr.join(player, leader_session, self._tick(),
                              force_access=True)
            self.complete_instance_entry(player, result)
            if result[0] != "failed":
                toa_party.open_raid_hud(
                    player, party,
                    elapsed_ticks=leader_session.elapsed_ticks(
                        self._tick()))

    def _on_obelisk_click(self, session, info, **_):
        """Grouping Obelisk (46068): party details if in a party,
        else the party finder list."""
        toa_party.on_obelisk_click(session)

    # ------------------------------------------------------------------
    # Raid state lifecycle
    # ------------------------------------------------------------------
    def _on_started(self, instance_id=None, key=None, **_):
        if key != self.key:
            return
        # Build invocations + raid level from the party (if any)
        session = self.manager.session_for_id(instance_id)
        invocations = [0, 0, 0]
        raid_level = 0
        player_names = []
        if session is not None:
            party = toa_party.get_party(session.owner)
            if party is not None:
                invocations = list(party.invocations)
                raid_level = party.raid_level
                player_names = list(party.members)
            else:
                player_names = [session.owner]

        raid = toa_mechanics.RaidState(invocations, raid_level,
                                        player_names)
        # game_state holds per-room content state (water levels,
        # acid tiles, etc.) — separate from lifecycle RoomStates.
        raid.game_state = {}
        self._raids[instance_id] = raid

        # Send zeroed HUD varps to prevent client CS2 errors
        if session is not None:
            for player in self.manager._players_in(session):
                self._send_hud_varps(player)
        logger.info(f"toa: raid started, session={instance_id}, "
                     f"rl={raid_level}, mode={raid.mode}")
        self._start_hp_sync(instance_id)

    def _on_ended(self, instance_id=None, key=None, owner_id=None, **_):
        if key != self.key:
            return
        self._raids.pop(instance_id, None)
        # Reset the party's entered flag so members can re-enter
        if owner_id is not None:
            try:
                toa_party.reset_party_entered(owner_id)
            except Exception:
                logger.exception(f"toa: reset_party_entered failed "
                                 f"owner={owner_id}")
        logger.info(f"toa: raid ended, session={instance_id}")

    def _on_player_leave(self, player=None, key=None,
                          instance_id=None, **_):
        """Close the in-raid HUD and clean up raid state when a
        player exits the ToA instance."""
        if key != self.key or player is None:
            return
        try:
            toa_party.close_raid_hud(player)
        except Exception:
            logger.exception(f"toa: close_raid_hud failed for "
                             f"{player.username}")
        # Clean up raid state (remove from original_players etc.)
        if instance_id is not None:
            raid = self._raids.get(instance_id)
            if raid is not None:
                toa_mechanics.process_leave(
                    raid, player.username.lower())

    # ------------------------------------------------------------------
    # HP orb sync (updates HUD orbs with real HP every 2 ticks)
    # ------------------------------------------------------------------
    _HP_SYNC_INTERVAL = 2               # ~1.2 seconds

    def _start_hp_sync(self, instance_id):
        """Self-rescheduling tick: reads each party member's live HP,
        updates the p0-p7 varbits.  Stops when the raid dict is gone
        (instance destroyed or ended)."""
        def _tick():
            if instance_id not in self._raids:
                return                  # raid ended — stop
            session = self.manager.session_for_id(instance_id)
            if session is None:
                return                  # instance gone — stop
            try:
                toa_party.sync_hp_orbs(session, self.manager)
            except Exception:
                logger.exception("toa: hp sync tick failed")
            self.manager.schedule(self._HP_SYNC_INTERVAL, _tick)

        self.manager.schedule(self._HP_SYNC_INTERVAL, _tick)

    # ------------------------------------------------------------------
    # Room navigation
    # ------------------------------------------------------------------
    def _go_to_room(self, session, room_key):
        """Swap the session to a different room. Core primitive."""
        room = ROOMS[room_key]
        session.spec.boss_npcs = list(room.bosses)
        session.spec.npc_spawns = []
        regions = room.region if isinstance(room.region, list) else [room.region]
        self.manager.swap_region(session, regions, room.enter,
                                 src_levels=room.src_levels)
        raid = self._raids.get(session.id)
        if raid is not None:
            raid.current_room = room_key
        logger.info(f"toa: session={session.id} -> {room_key} "
                     f"(region {room.region})")
        # Room-enter hooks
        self._on_room_entered(session, room_key)

    def _on_room_entered(self, session, room_key):
        """Dispatch to per-room setup after swap_region completes.
        Creates a lifecycle RoomState (if missing) so barrier/crystal
        checks have a stage to read."""
        raid = self._raids.get(session.id)
        if raid is not None:
            raid.get_or_create_room(room_key)

        if room_key == "crondis":
            self._enter_crondis(session)
        # Zebak: spawned when player uses the teleport crystal, not on entry.

    def _on_nexus_door(self, session, info, **_):
        """Click a path door in the Nexus → enter the puzzle room.
        Also tracks current_path and starts the raid timer."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        loc_id = info.get("id") if isinstance(info, dict) else \
                 getattr(info, "id", None)
        if loc_id is None:
            return
        path_key = DOOR_TO_PATH.get(loc_id)
        if path_key is None:
            return
        room_key = PATH_ROOMS[path_key]

        # Track which path we're on
        raid = self._raids.get(inst_session.id)
        if raid is not None:
            path_index = toa_scaling.ROOM_TO_PATH.get(room_key)
            raid.current_path = path_index

            # Start the raid timer on first path entry
            # Source: TOAManager.enter() lines 260-265
            if raid.start_tick == 0:
                raid.start_tick = self._tick()
                if raid.time_limit_minutes != -1:
                    for p in self.manager._players_in(inst_session):
                        self.manager._mes(p,
                            f"Overall time to beat: "
                            f"<col=ef1020>"
                            f"{raid.time_limit_minutes}:00</col>. "
                            f"The timer has started!")

        self._go_to_room(inst_session, room_key)

    def _on_wardens_door(self, session, info, **_):
        """Click the Wardens door — requires all 4 paths cleared."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return
        if not raid.all_paths_cleared():
            self.manager._mes(
                session,
                "You must complete all four paths before "
                "entering the Wardens' chamber.")
            return
        self._go_to_room(inst_session, "wardens1")

    def _on_room_exit(self, session, info, **_):
        """Click exit door → back to Nexus, or leave-raid dialog if
        already in the Nexus.  Marks the path as cleared if leaving
        a completed boss room."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return
        if raid.current_room == "nexus":
            self._confirm_leave(session)
            return
        # Mark path cleared if leaving a boss room
        toa_mechanics.mark_path_cleared(raid, raid.current_room)
        self._go_to_room(inst_session, "nexus")

    def _confirm_leave(self, session):
        """Show 'leave raid?' dialog. On confirm, proper leave flow."""
        from api.player_output.dialogs import choice_dialog

        def _on_pick(pick):
            if pick == 1:
                self.default_leave_flow(session)
                logger.info(f"toa: player {session.username} left raid "
                            f"via exit dialog")

        choice_dialog(session,
                      "Are you sure you want to leave the raid?",
                      ["Yes, leave the raid.", "No, stay."],
                      _on_pick)

    def _on_room_continue(self, session, info, **_):
        """Click the continue door (puzzle done → boss room).
        Gated: only works when the puzzle is complete."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return
        current = raid.current_room
        boss_room = PUZZLE_TO_BOSS.get(current)
        if boss_room is None:
            return
        # Gate: puzzle must be complete
        gs = raid.game_state.get(current)
        if gs and not gs.get("complete", False):
            self.manager._mes(session,
                              "You must complete the puzzle first.")
            return
        self._go_to_room(inst_session, boss_room)

    # ------------------------------------------------------------------
    # Barrier (Pass)
    # ------------------------------------------------------------------
    def _walk_barrier(self, session, bx, bz):
        """Walk 2 tiles through a barrier (same as old pass-through).
        Source: TOARaidArea.walkBarrier()."""
        px, pz = session.cur_x, session.cur_z
        dx, dz = px - bx, pz - bz
        if abs(dx) >= abs(dz):
            dest_x = bx - 1 if dx > 0 else bx + 1
            dest_z = bz
        else:
            dest_x = bx
            dest_z = bz - 1 if dz > 0 else bz + 1
        run_dx = dest_x - px
        run_dz = dest_z - pz
        session.player_info_state.set_run(run_dx, run_dz)
        session.cur_x = dest_x
        session.cur_z = dest_z

    def _on_barrier_pass(self, session, info, **_):
        """Barrier interaction with full room lifecycle.
        Source: TOARaidArea.handleBarrier()."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return

        bx = info.get("x") if isinstance(info, dict) else \
             getattr(info, "x", None)
        bz = info.get("z") if isinstance(info, dict) else \
             getattr(info, "z", None)
        if bx is None or bz is None:
            return

        room_key = raid.current_room
        room = raid.get_or_create_room(room_key)
        ps = raid.get_player(session.username.lower())
        is_ghost = ps.is_ghost if ps else False

        # Convert instance coords to source coords for the check
        region = self.manager.regions.get(inst_session.id)
        if region is not None:
            src_x, src_z = region.to_source(session.cur_x, session.cur_z)
        else:
            src_x, src_z = session.cur_x, session.cur_z
        is_inside = toa_scaling.inside_challenge_area(
            room_key, src_x, src_z, session.cur_level)

        action = toa_mechanics.barrier_check(room, is_ghost, is_inside)

        if action == toa_mechanics.BARRIER_BLOCK_GHOST:
            self.manager._mes(session,
                "A mysterious force prevents you from doing that.")
        elif action == toa_mechanics.BARRIER_BLOCK_EXIT:
            self.manager._mes(session,
                "You can't leave until the challenge is over.")
        elif action == toa_mechanics.BARRIER_WALK_THROUGH:
            self._walk_barrier(session, bx, bz)
        elif action == toa_mechanics.BARRIER_ENTER_DIRECT:
            # Already STARTED — just walk through
            self._walk_barrier(session, bx, bz)
        elif action == toa_mechanics.BARRIER_CONFIRM:
            # NOT_STARTED — confirm then start
            from api.player_output.dialogs import choice_dialog
            def _on_confirm(pick):
                if pick != 1:
                    return
                name = toa_mechanics.challenge_name_barrier(room_key)
                toa_mechanics.start_room(room, raid, self._tick(), name)
                for p in self.manager._players_in(inst_session):
                    self.manager._mes(p,
                        f"Challenge started: {name}")
                self._walk_barrier(session, bx, bz)
            choice_dialog(session, "Begin the challenge?",
                          ["Yes.", "No."], _on_confirm)

    # ------------------------------------------------------------------
    # Crondis puzzle
    # ------------------------------------------------------------------
    # Mechanics (CrondisPuzzleDetector.java + dump.npc):
    #   One palm tree (size=5) at room center, visual stages 11700-11704.
    #   11700-11703 have op1=Water.  11704 (fully watered) has no ops.
    #   On live: player fills jug at waterfall tiles, waters tree,
    #   hitsplat shows amount absorbed (max 100), crocodiles attack.
    #   Simplified for sitting 2: each Water click advances one stage.
    #   Full jug/waterfall/crocodile mechanics are additive future work.

    def _enter_crondis(self, session):
        """Spawn the palm + ground water containers, start the croc
        spawner.  Water target scales with party size at room entry:
        175 + 125 per additional occupant (wiki)."""
        raid = self._raids.get(session.id)
        if raid is None:
            return
        occupants = max(1, len(session.occupants))
        raid.game_state["crondis"] = {
            "stage": 0,
            "complete": False,
            "palm_npc_index": None,
            "water": 0,
            "water_needed": (CRONDIS_WATER_BASE
                             + CRONDIS_WATER_PER_EXTRA * (occupants - 1)),
            "fills": {},                # username -> container fill 0-100
            "crocs": set(),             # live croc npc indexes
            "trap_statues": [],         # (x, z, shape, angle, anim)
            "trap_strips": [],          # (x, z, shape, angle, [tiles])
        }
        self._discover_crondis_traps(session,
                                     raid.game_state["crondis"])
        npc = self.manager.spawn_in_instance(
            session, PALM_STAGES[0], *PALM_SPAWN)
        if npc is not None:
            npc.wander_radius = 0
            npc.movement_locked = True
            raid.game_state["crondis"]["palm_npc_index"] = npc.index
            self._mark_npc_collision(npc)
            logger.info(f"toa: crondis palm spawned, npc_index={npc.index}")
        else:
            logger.warning("toa: failed to spawn crondis palm tree")

        # Ground water containers: DEFERRED 2 ticks.  OBJ_ADD is a
        # one-shot packet with no rebuild/zone-entry resend, and the
        # players' REBUILD from the swap_region telejump lands this
        # same tick — anything sent now is wiped client-side.
        self.manager.schedule(
            2, lambda: self._spawn_crondis_containers(session))

        # Croc spawner — self-rescheduling tick poll (Jad pattern).
        self.manager.schedule(3,
                              lambda: self._croc_tick(session, 0))

    def _spawn_crondis_containers(self, session):
        """Post-rebuild container spawn (obj 27295, op3=Take rides the
        generic ground-item take path)."""
        if session.id not in self.manager.sessions:
            return
        raid = self._raids.get(session.id)
        rs = raid.game_state.get("crondis") if raid else None
        if rs is None or raid.current_room != "crondis":
            return
        from engine.game.ground_obj import get_ground_objs
        region = self.manager.regions.get(session.id)
        if region is None:
            return
        players = self.manager._players_in(session)
        for sx, sz in CRONDIS_CONTAINER_SPAWNS:
            ix, iz = region.to_instance(sx, sz)
            get_ground_objs().spawn_and_send(
                players, CRONDIS_CONTAINER, 1, ix, iz,
                despawn_ticks=-1, tick=self._tick())
        # Retract the spears: 45416's model is the EXTENDED spear and
        # it's a static map loc — DEL them here, ADD+anim per volley.
        self._hide_trap_spears(session, rs)
        logger.info(f"toa: crondis containers spawned "
                    f"({len(CRONDIS_CONTAINER_SPAWNS)}), "
                    f"{len(rs['trap_strips'])} spears retracted, "
                    f"session={session.id}")

    def _hide_trap_spears(self, session, rs):
        """LOC_DEL every spear strip loc for every occupant."""
        from engine.game.loc_world import _send_loc_del_to
        players = self.manager._players_in(session)
        for x, z, shape, angle, _tiles in rs["trap_strips"]:
            for p in players:
                _send_loc_del_to(p, x, z, 0, shape, angle)

    def _crondis_state(self, session):
        """(inst_session, raid, rs) for a player in Crondis, else
        (None, None, None)."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return None, None, None
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return None, None, None
        return inst_session, raid, raid.game_state.get("crondis")

    def _on_fill_container(self, session, info, **_):
        """Waterfall op1=Fill — needs a container in the inventory."""
        from engine.game.inv import _get_inv, inv_has
        inst_session, raid, rs = self._crondis_state(session)
        if rs is None or rs["complete"]:
            return
        if not inv_has(_get_inv(session), CRONDIS_CONTAINER):
            self.manager._mes(session,
                              "You need a water container to fill.")
            return
        rs["fills"][session.username.lower()] = CRONDIS_FILL_AMOUNT
        session.player_info_state.set_sequence(ANIM_WATER_PALM)
        self.manager._mes(session, "You fill the water container.")

    def _on_check_container(self, session=None, **_):
        """Container iop1=Check."""
        _, _, rs = self._crondis_state(session)
        fill = 0 if rs is None else \
            rs["fills"].get(session.username.lower(), 0)
        self.manager._mes(
            session, f"The container holds {fill}/{CRONDIS_FILL_AMOUNT} "
                     f"units of water.")

    def _on_empty_container(self, session=None, **_):
        """Container iop2=Empty."""
        _, _, rs = self._crondis_state(session)
        if rs is not None:
            rs["fills"][session.username.lower()] = 0
        self.manager._mes(session, "You empty the water container.")

    def _on_water_palm(self, session, npc, info, **_):
        """Water the palm: dump the container's fill into the tree.
        Visual stage = progress fraction across the 5 palm NPCs."""
        inst_session, raid, rs = self._crondis_state(session)
        if rs is None or rs["complete"]:
            return
        if npc.index != rs.get("palm_npc_index"):
            return
        uname = session.username.lower()
        fill = rs["fills"].get(uname, 0)
        if fill <= 0:
            self.manager._mes(
                session, "Your container is empty — fill it at one of "
                         "the waterfalls.")
            return

        amount = min(fill, rs["water_needed"] - rs["water"])
        rs["fills"][uname] = 0
        rs["water"] += amount
        session.player_info_state.set_sequence(ANIM_WATER_PALM)
        npc.hitsplats.append((HITMARK_WATER_UP, amount, 0))
        self._sync_palm_stage(inst_session, rs)

        if rs["water"] >= rs["water_needed"]:
            self._complete_crondis(inst_session, rs)
        else:
            self.manager._mes(
                session,
                f"The palm absorbs the water. "
                f"({rs['water']}/{rs['water_needed']})")

    def _sync_palm_stage(self, inst_session, rs):
        """Transmog the palm to the stage matching water progress
        (stage = floor(progress * 4), stage 4 = fully watered)."""
        target = min(len(PALM_STAGES) - 1,
                     rs["water"] * (len(PALM_STAGES) - 1)
                     // max(1, rs["water_needed"]))
        if target == rs["stage"]:
            return
        npc = next((n for n in self.manager.npcs_for_instance(
                        inst_session.id)
                    if n.index == rs["palm_npc_index"]), None)
        if npc is None:
            return
        palm_x, palm_z = npc.cur_x, npc.cur_z
        self._clear_npc_collision(npc)
        self._despawn_one(inst_session, npc)
        next_npc = self.manager.spawn_npc_raw(
            inst_session, PALM_STAGES[target], palm_x, palm_z)
        rs["stage"] = target
        if next_npc is not None:
            next_npc.wander_radius = 0
            next_npc.movement_locked = True
            rs["palm_npc_index"] = next_npc.index
            self._mark_npc_collision(next_npc)

    def _complete_crondis(self, inst_session, rs):
        rs["complete"] = True
        self._sync_palm_stage(inst_session, rs)   # ensure stage 4
        # Transition lifecycle: STARTED → COMPLETED
        raid = self._raids.get(inst_session.id)
        if raid is not None:
            room = raid.get_or_create_room("crondis")
            if room.stage == toa_scaling.EncounterStage.STARTED:
                self._do_complete_room(inst_session, raid, room)
        # Despawn remaining crocs; spawner self-terminates on complete.
        for idx in list(rs["crocs"]):
            croc = next((n for n in self.manager.npcs_for_instance(
                             inst_session.id) if n.index == idx), None)
            if croc is not None:
                self._despawn_one(inst_session, croc)
        rs["crocs"].clear()
        self.manager._message_occupants(
            inst_session,
            "<col=00ff00>The palm tree is fully restored. "
            "The entry to Zebak's chamber is now open.</col>")
        logger.info(f"toa: crondis puzzle complete, "
                     f"session={inst_session.id}")

    # ------------------------------------------------------------------
    # Crondis crocodiles — walk to the palm and drain its water
    # ------------------------------------------------------------------
    def _discover_crondis_traps(self, session, rs):
        """Scan the instance's loc_angles copy for trap locs.
        allocate() rewrote the keys into instance coords, so the
        region rect filter is the whole job.  45416 is width=3 x
        length=1 — rotation 1/3 swaps the axis for the hit strip."""
        region = self.manager.regions.get(session.id)
        loader = getattr(self.manager._regions_backend, "_map_loader",
                         None)
        if region is None or loader is None:
            return
        for (x, z, level, loc_id), (shape, angle) in \
                loader.loc_angles.items():
            if level != 0 or not region.contains(x, z):
                continue
            if loc_id in (LOC_ROW_TRAP, LOC_COLUMN_TRAP):
                anim = (ANIM_TRAP_ACTIVATE if loc_id == LOC_ROW_TRAP
                        else ANIM_COLUMN_TRAP)
                rs["trap_statues"].append((x, z, shape, angle, anim))
            elif loc_id == LOC_ROW_TRAP_FIRE:
                if angle in (1, 3):     # rotated: strip runs north-south
                    tiles = [(x, z + i) for i in range(3)]
                else:                   # strip runs east-west
                    tiles = [(x + i, z) for i in range(3)]
                rs["trap_strips"].append((x, z, shape, angle, tiles))
        # Pair each strip with its nearest statue (1:1 in the map).
        unpaired_strips = list(rs["trap_strips"])
        pairs = []                          # (statue, strip-or-None)
        for statue in rs["trap_statues"]:
            strip = min(
                unpaired_strips,
                key=lambda s: max(abs(s[0] - statue[0]),
                                  abs(s[1] - statue[1])),
                default=None)
            if strip is not None:
                unpaired_strips.remove(strip)
            pairs.append((statue, strip))

        # Classify into the 4 corridors by region-local quadrant and
        # order each list entrance→waterfall (waterfalls sit at local
        # z=7 south / z=57 north; the room centre is ~local 32,32).
        region = self.manager.regions.get(session.id)
        bx, bz = region.base_x, region.base_z

        def _local(p):
            return p[0] - bx, p[1] - bz

        corridors = {"sw": [], "se": [], "nw": [], "ne": []}
        for statue, strip in pairs:
            lx, lz = _local(statue)
            key = (("s" if lz < 32 else "n")
                   + ("w" if lx < 32 else "e"))
            corridors[key].append((statue, strip))
        for key, lst in corridors.items():
            # Side-major ordering: indices 0-4 = LEFT wall
            # entrance→waterfall, 5-9 = RIGHT wall.  The corridor's
            # two walls DON'T straddle local x=32 (measured: west
            # corridors x=21/28, east x=35/42), so side is judged
            # against this corridor's own x midpoint.  "Left/right" =
            # facing the waterfall: south corridors face south
            # (left = higher x), north face north (left = lower x).
            if not lst:
                continue
            xs = [_local(st)[0] for st, _sp in lst]
            mid = (min(xs) + max(xs)) / 2.0
            south = key.startswith("s")

            def _side_left(pair, _mid=mid, _south=south):
                lx = _local(pair[0])[0]
                return (lx > _mid) if _south else (lx < _mid)

            def _along(pair, _south=south):
                lz = _local(pair[0])[1]
                return -lz if _south else lz    # entrance→waterfall

            lst.sort(key=lambda pair: (not _side_left(pair),
                                       _along(pair)))
            # Stash the side flags so the log matches the sort exactly.
            corridors[key] = [(st, sp, _side_left((st, sp)))
                              for st, sp in lst]

        rs["trap_corridors"] = {
            k: [(st, sp) for st, sp, _l in v]
            for k, v in corridors.items()}
        for key, lst in corridors.items():
            lines = ", ".join(
                f"{key}[{i}] {'L' if left else 'R'} local={_local(st)}"
                for i, (st, _sp, left) in enumerate(lst))
            logger.info(f"toa: trap map — corridor {key} "
                        f"({len(lst)} statues, L=0-4 R=5-9, "
                        f"entrance→waterfall): {lines}")
        logger.info(f"toa: crondis traps discovered — "
                    f"{len(rs['trap_statues'])} statues, "
                    f"{len(rs['trap_strips'])} strips, "
                    f"session={session.id}")

    def _trap_tick(self, session, rs, tick_no):
        """Pattern evaluator: every corridor's timeline runs
        concurrently against ticks-since-room-entry.  A firing step
        starts each listed statue's wind-up; the spear strike follows
        TRAP_WINDUP_TICKS later via the normal choreography."""
        corridors = rs.get("trap_corridors")
        if not corridors:
            return
        from engine.game.loc_world import _send_loc_anim_to
        players = None
        for key, lst in corridors.items():
            pattern = CRONDIS_TRAP_PATTERNS.get(
                key, CRONDIS_TRAP_PATTERNS["default"])
            phase = CRONDIS_TRAP_PHASES.get(key, 0)
            pos = (tick_no + phase) % max(1, pattern["cycle"])
            for offset, indices in pattern["steps"]:
                if pos != offset:
                    continue
                if indices == "all":
                    indices = range(len(lst))
                for i in indices:
                    if not (0 <= i < len(lst)):
                        continue
                    statue, strip = lst[i]
                    if players is None:
                        players = self.manager._players_in(session)
                    x, z, shape, angle, anim = statue
                    for p in players:
                        _send_loc_anim_to(p, x, z, 0, shape, angle,
                                          anim)
                    if strip is not None:
                        self.manager.schedule(
                            TRAP_WINDUP_TICKS,
                            lambda st=statue, s=strip:
                                self._trap_strike(session, rs, st, s))

    def _trap_strike(self, session, rs, statue, strip):
        """Stage 2 for ONE trap: spear appears + thrusts; damage
        TRAP_HIT_DELAY later.  Strip DEL via call_later (sends the
        packet between ticks so it arrives before the looping anim
        restarts); statue snap on the regular tick schedule."""
        if session.id not in self.manager.sessions:
            return
        import asyncio
        from engine.game.loc_world import (_send_loc_anim_to,
                                           _send_loc_add_to)
        players = self.manager._players_in(session)
        x, z, shape, angle, _tiles = strip
        for p in players:
            _send_loc_add_to(p, LOC_ROW_TRAP_FIRE, x, z, 0,
                             shape, angle)
            _send_loc_anim_to(p, x, z, 0, shape, angle,
                              ANIM_TRAP_SPEAR)
        self.manager.schedule(
            TRAP_HIT_DELAY,
            lambda: self._trap_damage(session, strip))
        # Strip DEL: call_later sends the packet between ticks,
        # arriving before the 90ct looping animation restarts.
        # inst_mgr.schedule batches with tick data — too late.
        asyncio.get_event_loop().call_later(
            SPEAR_VISIBLE_TICKS * 0.6 - 0.12,
            lambda: self._strip_del(session, strip))
        self.manager.schedule(
            SPEAR_VISIBLE_TICKS,
            lambda: self._trap_reset(session, statue, strip))

    def _strip_del(self, session, strip):
        """DEL the spear strip — called via asyncio.call_later so the
        packet is sent between ticks, arriving at the client before
        the looping animation (9565, no loops field) restarts."""
        if session.id not in self.manager.sessions:
            return
        from engine.game.loc_world import _send_loc_del_to
        x, z, shape, angle, _tiles = strip
        for p in self.manager._players_in(session):
            _send_loc_del_to(p, x, z, 0, shape, angle)

    def _trap_reset(self, session, statue, strip):
        """Snap the statue shut.  Strip was already DEL'd by
        _strip_del (via call_later, between ticks)."""
        if session.id not in self.manager.sessions:
            return
        if statue is None:
            return
        from engine.game.loc_world import _send_loc_anim_to
        sx, sz, sshape, sangle, _anim = statue
        for p in self.manager._players_in(session):
            _send_loc_anim_to(p, sx, sz, 0, sshape, sangle,
                              ANIM_TRAP_IDLE)

    def _trap_damage(self, session, strip):
        """Damage occupants standing on THIS strip's 3 tiles."""
        import random
        if session.id not in self.manager.sessions:
            return
        strip_tiles = set(strip[4])
        for p in self.manager._players_in(session):
            if (p.cur_x, p.cur_z) in strip_tiles:
                self._trap_hit(
                    p, random.randint(TRAP_DAMAGE_MIN, TRAP_DAMAGE_MAX))

    def _trap_hit(self, session, damage):
        """Typeless environmental hit — the _poison_hit landing block
        with the standard red hitmark."""
        from api.combat.combat_commons import (
            HITMARK_REGULAR_DAMAGE, HEADBAR_HEALTH_30, HEADBAR_SEGMENTS)
        from api.stats.stats import STAT_HITPOINTS, _send_stat
        damage = min(damage, session.hp)
        if damage <= 0:
            return
        session.hp -= damage
        pis = session.player_info_state
        pis.pending_hitsplats.append((HITMARK_REGULAR_DAMAGE, damage, 0))
        fill = session.hp * HEADBAR_SEGMENTS // session.max_hp
        pis.pending_headbar = (HEADBAR_HEALTH_30, fill)
        _, centi = session.stats[STAT_HITPOINTS]
        _send_stat(session, STAT_HITPOINTS, session.hp, centi // 100)
        if session.hp <= 0:
            from api.combat.death.player_death import player_death
            player_death(session, session.combat)

    def _croc_tick(self, session, tick_no):
        """Self-rescheduling per-tick croc AI (Jad healer pattern):
        spawn up to CROC_MAX_ALIVE, step each croc one tile toward the
        palm, bite (drain water) when adjacent to the palm's 5x5."""
        if session.id not in self.manager.sessions:
            return                              # instance gone
        raid = self._raids.get(session.id)
        rs = raid.game_state.get("crondis") if raid else None
        if (rs is None or rs["complete"]
                or raid.current_room != "crondis"):
            return                              # spawner terminates
        alive = {}
        for n in self.manager.npcs_for_instance(session.id):
            if n.index in rs["crocs"] and n.hp != 0:
                alive[n.index] = n
        rs["crocs"] = set(alive)

        # Spawn
        if (len(alive) < CROC_MAX_ALIVE
                and tick_no >= CROC_SPAWN_INTERVAL
                and tick_no % CROC_SPAWN_INTERVAL == 0):
            region = self.manager.regions.get(session.id)
            if region is not None:
                sx, sz = CROC_SPAWN_TILES[tick_no // CROC_SPAWN_INTERVAL
                                          % len(CROC_SPAWN_TILES)]
                croc = self.manager.spawn_in_instance(
                    session, CRONDIS_CROC, sx, sz)
                if croc is not None:
                    croc.max_hp = croc.max_hp or 30
                    croc.hp = croc.hp or croc.max_hp
                    rs["crocs"].add(croc.index)

        # Walk / eat + trap volley — one bad actor must not kill the
        # poll (the reschedule below is the room's heartbeat).
        try:
            palm = next((n for n in self.manager.npcs_for_instance(
                             session.id)
                         if n.index == rs.get("palm_npc_index")), None)
            if palm is not None:
                for croc in alive.values():
                    self._croc_step_or_eat(session, rs, croc, palm,
                                           tick_no)
            self._trap_tick(session, rs, tick_no)
        except Exception:
            logger.exception("toa: crondis tick actor failed")

        self.manager.schedule(1, lambda: self._croc_tick(session,
                                                         tick_no + 1))

    def _croc_step_or_eat(self, session, rs, croc, palm, tick_no):
        """One croc tick: adjacent to the palm footprint → bite every
        CROC_EAT_INTERVAL ticks; else one unvalidated step toward it
        (the arena floor is open; collision-blind is acceptable v1)."""
        # Palm is size 5: footprint palm.cur .. palm.cur+4.
        px0, pz0 = palm.cur_x, palm.cur_z
        px1, pz1 = px0 + 4, pz0 + 4
        # croc is size 2 — use its own footprint edge
        cx0, cz0 = croc.cur_x, croc.cur_z
        cx1, cz1 = cx0 + 1, cz0 + 1
        gap_x = max(px0 - cx1, cx0 - px1, 0)
        gap_z = max(pz0 - cz1, cz0 - pz1, 0)
        if gap_x <= 1 and gap_z <= 1 and (gap_x + gap_z) > 0 \
                or (gap_x == 0 and gap_z == 0):
            if tick_no % CROC_EAT_INTERVAL == 0 and rs["water"] > 0:
                bite = min(CROC_EAT_AMOUNT, rs["water"])
                rs["water"] -= bite
                palm.hitsplats.append((HITMARK_WATER_DOWN, bite, 0))
                inst_id = self.manager.instance_for_npc(palm)
                inst_session = self.manager.session_for_id(inst_id)
                if inst_session is not None:
                    self._sync_palm_stage(inst_session, rs)
            return
        # Step toward the palm centre, axis-priority on the larger gap
        tx, tz = px0 + 2, pz0 + 2
        dx = (tx > croc.cur_x) - (tx < croc.cur_x)
        dz = (tz > croc.cur_z) - (tz < croc.cur_z)
        if croc.target_index is not None:
            return                              # swinging at a player —
                                                # combat.py owns movement
        self.manager._server.npc_world.step_npc(croc, dx, dz)

    # ------------------------------------------------------------------
    # Boss teleport crystal (generic for all boss rooms)
    # ------------------------------------------------------------------
    def _on_boss_crystal(self, session, info, **_):
        """Teleport crystal in any boss room's entrance corridor.
        Resolves which room from the loc ID, runs lifecycle check,
        teleports to CHALLENGE_SPAWNS, and dispatches to the
        per-room boss spawner.
        Source: TOARaidArea.handleTeleportCrystal()."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return

        # Resolve which boss room this crystal belongs to
        loc_id = info.get("id") if isinstance(info, dict) else \
                 getattr(info, "id", None)
        room_key = CRYSTAL_TO_ROOM.get(loc_id)

        # LOC_CONTINUE_CRYSTAL (45137) is the generic puzzle→boss
        # crystal — resolve from the current room's path instead
        if loc_id == LOC_CONTINUE_CRYSTAL and room_key is None:
            raid = self._raids.get(inst_session.id)
            if raid is not None:
                path_idx = toa_scaling.ROOM_TO_PATH.get(
                    raid.current_room)
                if path_idx is not None:
                    room_key = toa_scaling.PATH_TO_BOSS.get(path_idx)

        if room_key is None:
            return

        raid = self._raids.get(inst_session.id)
        if raid is None:
            return

        room = raid.get_or_create_room(room_key)
        ps = raid.get_player(session.username.lower())
        is_ghost = ps.is_ghost if ps else False
        action = toa_mechanics.crystal_check(room, is_ghost)

        if action == toa_mechanics.CRYSTAL_BLOCK_GHOST:
            self.manager._mes(session,
                "A mysterious force prevents you from doing that.")
            return

        region = self.manager.regions.get(inst_session.id)
        if region is None:
            return

        def _do_enter():
            # Start the room lifecycle if not yet started
            if room.stage == toa_scaling.EncounterStage.NOT_STARTED:
                name = toa_mechanics.challenge_name_crystal(room_key)
                toa_mechanics.start_room(room, raid, self._tick(),
                                          name)
                for p in self.manager._players_in(inst_session):
                    self.manager._mes(p,
                        f"Challenge started: {name}")

            # Teleport to the boss arena
            spawn = toa_scaling.CHALLENGE_SPAWNS.get(room_key)
            if spawn is not None:
                from engine.game.movement import telejump
                ix, iz = region.to_instance(spawn[0], spawn[1])
                telejump(session, ix, iz, spawn[2] if len(spawn) > 2 else 0)

            # Dispatch to per-room boss spawner
            self._on_boss_room_entered(inst_session, raid, room_key)

        if action == toa_mechanics.CRYSTAL_CONFIRM:
            from api.player_output.dialogs import choice_dialog
            def _on_confirm(pick):
                if pick == 1:
                    _do_enter()
            choice_dialog(session, "Begin the challenge?",
                          ["Yes.", "No."], _on_confirm)
        else:
            _do_enter()

    def _on_boss_room_entered(self, session, raid, room_key):
        """Per-room boss spawn dispatch.  Called after the crystal
        teleports the player into the arena.  Each boss adds its
        own case here."""
        if room_key == "zebak":
            gs = raid.game_state.get("zebak")
            if gs is None or not gs.get("boss_spawned"):
                self._enter_zebak(session)
        # Future bosses:
        # elif room_key == "kephri":
        #     self._enter_kephri(session)
        # elif room_key == "baba":
        #     self._enter_baba(session)
        # elif room_key == "akkha":
        #     self._enter_akkha(session)
        # elif room_key == "wardens1":
        #     self._enter_wardens(session)

    # ==================================================================
    # Zebak boss room — controller-driven mechanics
    # ==================================================================
    # Auto-attacks (melee/ranged/magic) → zebak.py boss spec.
    # Everything else (tail sync, HP-threshold specials, acid pools,
    # boulders, jugs, tidal waves) → this controller.
    #
    # Great Roar sequence (verified against gameplay):
    #   1. Vomit: 9632 anim + projectiles (2194) to ground tiles
    #   2. Landing: acid locs + boulders + jugs appear simultaneously
    #   3. Reaction window: players push jugs, get behind boulders
    #   4. Roar: 9628 anim + earthquake dust (2184) + damage check
    #   5. Cleanup: boulders despawn, auto-attacks resume

    def _enter_zebak(self, session):
        """Spawn Zebak + tail at arena center.  Initialize fight state
        and start the per-tick controller loop."""
        region = self.manager.regions.get(session.id)
        if region is None:
            logger.warning("toa: no region for zebak spawn")
            return

        # Main body
        npc = self.manager.spawn_in_instance(
            session, ZEBAK_NORMAL, *ZEBAK_SPAWN)
        if npc is None:
            logger.warning("toa: failed to spawn zebak")
            return
        npc.wander_radius = 0
        npc.movement_locked = True
        npc.no_face_target = True
        npc.last_direction = 4

        # Tail (purely visual, same position + size)
        tail = self.manager.spawn_in_instance(
            session, ZEBAK_TAIL, *ZEBAK_TAIL_SPAWN)
        if tail is not None:
            tail.wander_radius = 0
            tail.movement_locked = True
            tail.last_direction = 4

        # Room state
        raid = self._raids.get(session.id)
        rs = raid.game_state.setdefault("zebak", {})
        rs.update({
            "boss_spawned": True,
            "zebak_index": npc.index,
            "tail_index": tail.index if tail else None,
            "last_anim": None,
            # Special-attack tracking
            "threshold_idx": 0,
            "special_type": SPECIAL_GREAT_ROAR,
            "special_active": False,
            "special_kind": None,
            "special_tick": 0,
            "special_cooldown": 0,
            # Vomit targets (stored between fire and landing)
            "pending_acid": [],
            # Acid pools: [(instance_x, instance_z), ...]
            "acid_tiles": [],
            # Active sub-NPC indices
            "boulder_indices": [],
            "jug_indices": [],
            "jug_pushes": {},
            "wave_indices": [],
            "wave_direction": 1,
            "wave_start_z": 0,
        })

        for player in self.manager._players_in(session):
            player.npc_info_state.render_distance = 124
        for player in self.manager._players_in(session):
            if self.manager.npc_force_aggro is not None:
                self.manager.npc_force_aggro(player, npc)

        logger.info(f"toa: zebak spawned idx={npc.index}, "
                     f"tail idx={tail.index if tail else None}")
        self.manager.schedule(
            2, lambda: self._zebak_tick(session, 0))

    # ------------------------------------------------------------------
    # Visual FX helpers
    # ------------------------------------------------------------------

    def _send_ground_proj(self, session, npc, spot_id, cfg, dst_x, dst_z):
        """Send a NPC → ground-coordinate projectile to all players.
        dst_index=0 = coordinate target (rsprot MapProjAnimV2).
        Returns end_time in client cycles.

        _send_proj_anim now broadcasts to everyone in visual range of
        the launch tile itself, so ONE call covers the whole party —
        the old per-player loop would deliver N copies to each."""
        from api.player_output.output import _send_proj_anim
        from engine.game.proj_types import proj_end_time
        dist = max(abs(dst_x - (npc.cur_x + npc.size // 2)),
                   abs(dst_z - (npc.cur_z + npc.size // 2)))
        end_time = proj_end_time(cfg, dist)
        _send_proj_anim(
            session, spot_id, cfg, end_time,
            npc.index + 1,
            npc.cur_x + npc.size // 2,
            npc.cur_z + npc.size // 2,
            0,
            dst_x, dst_z,
            npc.level)
        return end_time

    def _send_ground_spotanim(self, session, spot_id, x, z,
                              height=0, delay=0):
        """MAP_ANIM_SPECIFIC to all players.  Coords are absolute
        world/instance, converted to build-area-relative per player."""
        from net.packet_framing import JagBuf
        from net.protocol_defs_r243 import ServerProt
        for player in self.manager._players_in(session):
            ba_x = ((player.build_center_x >> 3) - 6) << 3
            ba_z = ((player.build_center_z >> 3) - 6) << 3
            rel_x = x - ba_x
            rel_z = z - ba_z
            if not (0 <= rel_x < 104 and 0 <= rel_z < 104):
                continue
            zone_x = rel_x & ~0x7
            x_in_zone = rel_x & 0x7
            zone_z = rel_z & ~0x7
            z_in_zone = rel_z & 0x7
            packed = (zone_x << 16) | (zone_z << 8) | \
                     (x_in_zone << 4) | z_in_zone
            buf = JagBuf(capacity=8)
            buf.p3_alt3(packed & 0xFFFFFF)
            buf.p1(height & 0xFF)
            buf.p2(delay & 0xFFFF)
            buf.p2_alt3(spot_id & 0xFFFF)
            player.writer.write(player.packet_writer.send_raw(
                ServerProt.MAP_ANIM_SPECIFIC, buf.to_bytes(),
                context=f"MAP_ANIM({spot_id} @{x},{z})"))

    def _send_npc_spotanim_all(self, session, npc, spot_id,
                               height=0, delay=0):
        """NPC_SPOTANIM_SPECIFIC to all instance occupants.

        _send_npc_spotanim now broadcasts in visual range itself; one
        call anchored on any occupant covers the party."""
        from api.player_output.output import _send_npc_spotanim
        _send_npc_spotanim(session, npc.index, spot_id, height, delay)

    # ------------------------------------------------------------------
    # Zebak NPC lookup + per-tick controller
    # ------------------------------------------------------------------

    def _zebak_npc(self, session, rs):
        """Return (zebak, tail) NPC objects or (None, None)."""
        zebak = tail = None
        for n in self.manager.npcs_for_instance(session.id):
            if n.index == rs.get("zebak_index"):
                zebak = n
            elif n.index == rs.get("tail_index"):
                tail = n
        return zebak, tail

    def _zebak_tick(self, session, tick_no):
        """Per-tick loop: tail anim sync, HP-threshold specials,
        acid damage, wave NPC movement."""
        raid = self._raids.get(session.id)
        if raid is None or raid.current_room != "zebak":
            return
        rs = raid.game_state.get("zebak")
        if rs is None or not rs.get("boss_spawned"):
            return

        zebak, tail = self._zebak_npc(session, rs)

        if zebak is None or getattr(zebak, "hp", 0) <= 0:
            if zebak is not None and zebak.hp <= 0:
                self._zebak_death_cleanup(session, rs, tail)
            return

        try:
            # 1) Tail anim sync (tail anim = main body anim + 1)
            if tail is not None and zebak.anim_id is not None:
                if zebak.anim_id != rs.get("last_anim"):
                    tail.anim_id = zebak.anim_id + 1
                    tail.anim_delay = zebak.anim_delay
            rs["last_anim"] = zebak.anim_id

            # 2) Lock facing — Zebak never turns to track players.
            #    Unconditional: face_index is transient (cleared to None
            #    each tick), but the client-side lock persists.  Sending
            #    FACE_RESET every tick is the safety net in case anything
            #    (retaliates, re-engage) slipped past no_face_target.
            zebak.face_index = -1

            # 2) HP-threshold specials
            if not rs["special_active"]:
                self._check_zebak_specials(
                    session, rs, zebak, tail, tick_no)
            else:
                self._process_special(
                    session, rs, zebak, tail, tick_no)

            # 3) Acid pool damage
            if rs["acid_tiles"] and tick_no % ACID_TICK_INTERVAL == 0:
                self._acid_damage(session, rs)

            # 4) Wave NPC movement
            if rs["wave_indices"]:
                self._wave_step(session, rs, tick_no)

        except Exception:
            logger.exception("toa: zebak tick error")

        self.manager.schedule(
            1, lambda: self._zebak_tick(session, tick_no + 1))

    # ------------------------------------------------------------------
    # HP-threshold special attack cycle
    # ------------------------------------------------------------------

    def _check_zebak_specials(self, session, rs, zebak, tail, tick_no):
        """Fire next special when HP crosses a threshold.
        85% / 70% / 55% / 40% — alternating Great Roar / Tidal Wave.
        No specials below 25% HP (enrage phase)."""
        # Enrage cutoff — below 25% HP, no more specials
        hp_frac = zebak.hp / max(1, zebak.max_hp)
        if hp_frac <= 0.25:
            return

        # Post-special cooldown — let auto-attacks resume before
        # firing the next threshold
        cd = rs.get("special_cooldown", 0)
        if cd > 0:
            rs["special_cooldown"] = cd - 1
            return

        idx = rs["threshold_idx"]
        if idx >= len(ZEBAK_SPECIAL_THRESHOLDS):
            return
        if hp_frac > ZEBAK_SPECIAL_THRESHOLDS[idx]:
            return

        rs["threshold_idx"] = idx + 1
        kind = rs["special_type"]
        rs["special_type"] = 1 - kind
        rs["special_active"] = True
        rs["special_kind"] = kind
        rs["special_tick"] = tick_no

        # Pause auto-attacks during the special
        zebak.action_delay = self._tick() + 200

        if kind == SPECIAL_GREAT_ROAR:
            self._start_great_roar(session, rs, zebak, tail, tick_no)
        else:
            self._start_tidal_wave(session, rs, zebak, tail, tick_no)

    def _process_special(self, session, rs, zebak, tail, tick_no):
        """Advance an in-progress special attack."""
        elapsed = tick_no - rs["special_tick"]
        kind = rs["special_kind"]
        if kind == SPECIAL_GREAT_ROAR:
            self._process_great_roar(session, rs, zebak, elapsed)
        elif kind == SPECIAL_TIDAL_WAVE:
            self._process_tidal_wave(session, rs, zebak, elapsed)

    def _end_special(self, rs, zebak):
        """Resume auto-attacks after a special finishes.
        Add a cooldown so the next threshold doesn't fire
        immediately on the next tick."""
        rs["special_active"] = False
        rs["special_kind"] = None
        rs["special_cooldown"] = 7      # 7 ticks of auto-attacks
                                        # before next special can fire
        zebak.action_delay = 0

    # ------------------------------------------------------------------
    # GREAT ROAR
    #   tick 0:                      vomit projectiles fire
    #   tick VOMIT_LAND_TICKS:       acid + boulders + jugs land
    #   tick VOMIT_LAND + REACTION:  roar shockwave + damage check
    #   tick ... + 3:                boulders despawn, special ends
    # ------------------------------------------------------------------

    def _start_great_roar(self, session, rs, zebak, tail, tick_no):
        """Phase 1: Zebak plays attack_special (9632), fires vomit
        projectiles (2194) to ground tiles."""
        # Vomit attack animation (same body motion as magic,
        # projectile is vomit instead of magic orb)
        zebak.anim_id = VOMIT_ANIM
        zebak.anim_delay = 0
        if tail is not None:
            tail.anim_id = VOMIT_TAIL_ANIM
            tail.anim_delay = 0

        # Fire visual projectiles + store targets for landing
        self._fire_vomit_projectiles(session, rs, zebak)

    def _fire_vomit_projectiles(self, session, rs, zebak):
        """Pick ROAR_ACID_COUNT target tiles, fire vomit projectiles
        to each.  Store targets in rs['pending_acid'] — LOC_ADD
        happens in _vomit_landing when projectiles arrive."""
        import random as _rng
        region = self.manager.regions.get(session.id)
        if region is None:
            return

        boss_tiles = set()
        for dx in range(zebak.size):
            for dz in range(zebak.size):
                boss_tiles.add((zebak.cur_x + dx, zebak.cur_z + dz))

        targets = []
        existing = set(rs["acid_tiles"])
        attempts = 0
        while len(targets) < ROAR_ACID_COUNT and attempts < 80:
            attempts += 1
            sx = _rng.randint(ARENA_X_MIN, ARENA_X_MAX)
            sz = _rng.randint(ARENA_Z_MIN, ARENA_Z_MAX)
            ix, iz = region.to_instance(sx, sz)
            if (ix, iz) in boss_tiles or (ix, iz) in existing:
                continue
            existing.add((ix, iz))
            targets.append((ix, iz, _rng.choice(ZEBAK_VOMIT_LOCS)))

        # Fire visual projectiles
        for ix, iz, _ in targets:
            self._send_ground_proj(
                session, zebak, SPOT_VOMIT_PROJ, PROJ_VOMIT, ix, iz)

        rs["pending_acid"] = targets
        logger.info(f"toa: zebak vomit — {len(targets)} projectiles "
                     f"fired")

    def _process_great_roar(self, session, rs, zebak, elapsed):
        """Tick-driven state machine for the Great Roar sequence."""
        if elapsed == VOMIT_LAND_TICKS:
            self._vomit_landing(session, rs)
        elif elapsed == VOMIT_LAND_TICKS + ROAR_REACTION_TICKS:
            self._fire_roar(session, rs)
        elif elapsed >= VOMIT_LAND_TICKS + ROAR_REACTION_TICKS + 3:
            self._cleanup_boulders(session, rs)
            self._end_special(rs, zebak)

    def _vomit_landing(self, session, rs):
        """Everything lands simultaneously: acid locs appear, boulders
        drop, jugs spawn."""
        from engine.game.loc_world import _zone_queue

        loc_world = getattr(self.manager._server, 'loc_world', None)

        # Place acid tiles
        for ix, iz, loc_id in rs.pop("pending_acid", []):
            _zone_queue.queue_loc_add(
                loc_id=loc_id, x=ix, z=iz, level=0,
                shape=VOMIT_SHAPE, angle=VOMIT_ANGLE)
            # Persist so acid survives zone re-entry
            if loc_world is not None:
                loc_world._changes[(ix, iz, 0, 3)] = {
                    "id": loc_id, "shape": VOMIT_SHAPE,
                    "angle": VOMIT_ANGLE,
                }
            rs["acid_tiles"].append((ix, iz))

        # Boulders
        self._spawn_boulders(session, rs)

        # Jugs
        self._spawn_jugs(session, rs)

        self.manager._message_occupants(
            session,
            "<col=ff9900>Acid pools form across the arena! "
            "Get behind the boulders!</col>")

    def _fire_roar(self, session, rs):
        """The roar shockwave — plays after the reaction window."""
        zebak, tail = self._zebak_npc(session, rs)
        if zebak is None:
            return

        # Roar animation on body + tail
        zebak.anim_id = ZEBAK_ANIM_ROAR
        zebak.anim_delay = 0
        if tail is not None:
            tail.anim_id = ZEBAK_ANIM_ROAR + 1
            tail.anim_delay = 0

        # Earthquake dust — every walkable tile in the arena.
        # Anchor on Zebak's SW corner (already instance coords) and
        # offset by the arena dimensions.  No to_instance() needed.
        #
        # Arena is offset east of Zebak:
        #   static Zebak = (3918, 5404), arena X = 3927..3942
        #   → X offset from zebak.cur_x = +9 .. +24
        #   static arena Z = 5399..5417
        #   → Z offset from zebak.cur_z = -5 .. +13
        arena_w = ARENA_X_MAX - ARENA_X_MIN + 1   # 16
        arena_h = ARENA_Z_MAX - ARENA_Z_MIN + 1   # 19
        x_off = ARENA_X_MIN - ZEBAK_SPAWN[0]       # 9
        z_off = ARENA_Z_MIN - ZEBAK_SPAWN[1]       # -5
        for dx in range(arena_w):
            for dz in range(arena_h):
                ix = zebak.cur_x + x_off + dx
                iz = zebak.cur_z + z_off + dz
                self._send_ground_spotanim(
                    session, SPOT_ROAR_DUST, ix, iz)

        self.manager._message_occupants(
            session,
            "<col=ff0000>The shockwave hits!</col>")

        self._roar_damage_check(session, rs, zebak)

    def _spawn_boulders(self, session, rs):
        """Spawn ROAR_BOULDER_COUNT boulder NPCs (11737, HP=150).
        Zebak spits each boulder (2172 travel projectile) then the
        NPC appears with a rock-fall spotanim (2195) on landing."""
        zebak, _ = self._zebak_npc(session, rs)
        for sx, sz in BOULDER_POSITIONS[:ROAR_BOULDER_COUNT]:
            npc = self.manager.spawn_in_instance(
                session, ZEBAK_BOULDER, sx, sz)
            if npc is not None:
                npc.wander_radius = 0
                npc.movement_locked = True
                rs["boulder_indices"].append(npc.index)
                self._mark_npc_collision(npc)
                # Travel projectile: boulder flies from Zebak to
                # landing site (2172 zebak_safespot_travel)
                if zebak is not None:
                    self._send_ground_proj(
                        session, zebak, SPOT_BOULDER_TRAVEL,
                        PROJ_VOMIT, npc.cur_x, npc.cur_z)
                # Dust cloud at landing site
                self._send_ground_spotanim(
                    session, SPOT_DUST_FALL,
                    npc.cur_x, npc.cur_z)
        logger.info(f"toa: {len(rs['boulder_indices'])} boulders "
                     f"spawned")

    def _spawn_jugs(self, session, rs):
        """Spawn ROAR_JUG_COUNT jug NPCs (11735, op1=Push/op3=Pull/
        op4=Hit).  Zebak spits each jug (2173 travel projectile)."""
        zebak, _ = self._zebak_npc(session, rs)
        for sx, sz in JUG_POSITIONS[:ROAR_JUG_COUNT]:
            npc = self.manager.spawn_in_instance(
                session, ZEBAK_JUG, sx, sz)
            if npc is not None:
                npc.wander_radius = 0
                npc.movement_locked = True
                rs["jug_indices"].append(npc.index)
                rs["jug_pushes"][npc.index] = 0
                # Travel projectile: jug flies from Zebak to
                # landing site (2173 zebak_waterjug_travel)
                if zebak is not None:
                    self._send_ground_proj(
                        session, zebak, SPOT_JUG_TRAVEL,
                        PROJ_VOMIT, npc.cur_x, npc.cur_z)
        logger.info(f"toa: {len(rs['jug_indices'])} jugs spawned")

    def _roar_damage_check(self, session, rs, zebak):
        """Players NOT within ROAR_SAFE_DIST of a boulder (with the
        boulder between them and Zebak) take ROAR_DAMAGE typeless."""
        from api.combat.combat_commons import HitType
        boulders = []
        for n in self.manager.npcs_for_instance(session.id):
            if n.index in rs["boulder_indices"]:
                boulders.append(n)

        bx = zebak.cur_x + zebak.size // 2
        bz = zebak.cur_z + zebak.size // 2

        for player in self.manager._players_in(session):
            px, pz = player.cur_x, player.cur_z
            safe = False
            for boulder in boulders:
                dist = max(abs(px - boulder.cur_x),
                           abs(pz - boulder.cur_z))
                if dist > ROAR_SAFE_DIST:
                    continue
                # Boulder must be between player and Zebak
                bd = abs(boulder.cur_x - bx) + abs(boulder.cur_z - bz)
                pd = abs(px - bx) + abs(pz - bz)
                if bd < pd:
                    safe = True
                    break
            if not safe:
                player.hp_current = max(0,
                    player.hp_current - ROAR_DAMAGE)
                player.player_info_state.add_hit(
                    ROAR_DAMAGE, HitType.TYPELESS)
                self.manager._mes(player,
                    "<col=ff0000>The shockwave slams into "
                    "you!</col>")

    def _cleanup_boulders(self, session, rs):
        """Despawn all active boulders after roar resolves."""
        for n in list(self.manager.npcs_for_instance(session.id)):
            if n.index in rs["boulder_indices"]:
                self._clear_npc_collision(n)
                self._despawn_one(session, n)
        rs["boulder_indices"].clear()

    # ------------------------------------------------------------------
    # Acid pool damage
    # ------------------------------------------------------------------

    def _acid_damage(self, session, rs):
        """Damage any player standing on an acid tile."""
        if not rs["acid_tiles"]:
            return
        acid_set = set(rs["acid_tiles"])
        from api.combat.combat_commons import HitType
        for player in self.manager._players_in(session):
            if (player.cur_x, player.cur_z) in acid_set:
                player.hp_current = max(0,
                    player.hp_current - ACID_DAMAGE)
                player.player_info_state.add_hit(
                    ACID_DAMAGE, HitType.TYPELESS)

    def _clear_acid_area(self, session, rs, center_x, center_z):
        """Remove acid tiles within JUG_CLEAR_RADIUS of center (5×5)."""
        from engine.game.loc_world import _zone_queue
        loc_world = getattr(self.manager._server, 'loc_world', None)
        to_remove = []
        for ax, az in rs["acid_tiles"]:
            if (abs(ax - center_x) <= JUG_CLEAR_RADIUS
                    and abs(az - center_z) <= JUG_CLEAR_RADIUS):
                _zone_queue.queue_loc_del(
                    x=ax, z=az, level=0,
                    shape=VOMIT_SHAPE, angle=VOMIT_ANGLE)
                if loc_world is not None:
                    loc_world._changes.pop((ax, az, 0, 3), None)
                to_remove.append((ax, az))
        for pos in to_remove:
            rs["acid_tiles"].remove(pos)
        return len(to_remove)

    # ------------------------------------------------------------------
    # Jug push / pull / hit (break)
    # ------------------------------------------------------------------

    def _zebak_state_for_player(self, session):
        """(inst_session, raid, rs) if the player is in the Zebak
        fight, else (None, None, None)."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return None, None, None
        raid = self._raids.get(inst_session.id)
        if raid is None or raid.current_room != "zebak":
            return None, None, None
        return inst_session, raid, raid.game_state.get("zebak")

    def _on_jug_push(self, session, npc, info, **_):
        """op1=Push — move jug 1 tile away from the player."""
        inst_session, raid, rs = self._zebak_state_for_player(session)
        if rs is None or npc.index not in rs.get("jug_indices", []):
            return
        dx = (npc.cur_x > session.cur_x) - (npc.cur_x < session.cur_x)
        dz = (npc.cur_z > session.cur_z) - (npc.cur_z < session.cur_z)
        if dx == 0 and dz == 0:
            dx = 1
        self._jug_move(inst_session, rs, npc, dx, dz)

    def _on_jug_pull(self, session, npc, info, **_):
        """op3=Pull — move jug 1 tile toward the player."""
        inst_session, raid, rs = self._zebak_state_for_player(session)
        if rs is None or npc.index not in rs.get("jug_indices", []):
            return
        dx = (session.cur_x > npc.cur_x) - (session.cur_x < npc.cur_x)
        dz = (session.cur_z > npc.cur_z) - (session.cur_z < npc.cur_z)
        self._jug_move(inst_session, rs, npc, dx, dz)

    def _on_jug_hit(self, session, npc, info, **_):
        """op2=Attack or op4=Hit — break jug immediately.
        Post-Sep 2022: jugs only need to be attacked once to break."""
        inst_session, raid, rs = self._zebak_state_for_player(session)
        if rs is None or npc.index not in rs.get("jug_indices", []):
            return
        self._jug_break(inst_session, rs, npc)

    def _jug_move(self, session, rs, npc, dx, dz):
        """Move a jug 1 tile.  If it lands on acid, break + clear."""
        pushes = rs["jug_pushes"].get(npc.index, 0) + 1
        rs["jug_pushes"][npc.index] = pushes
        new_x = npc.cur_x + dx
        new_z = npc.cur_z + dz
        self.manager._server.npc_world.step_npc(npc, dx, dz)
        if (new_x, new_z) in set(rs["acid_tiles"]):
            self._jug_break(session, rs, npc)

    def _jug_break(self, session, rs, npc):
        """Break a jug: water splash spotanim (2192 break + 2193
        splash travel), clear acid in a 5×5 area, despawn the jug."""
        self._send_ground_spotanim(
            session, SPOT_JUG_BREAK, npc.cur_x, npc.cur_z)
        self._send_ground_spotanim(
            session, SPOT_JUG_SPLASH, npc.cur_x, npc.cur_z)
        cleared = self._clear_acid_area(
            session, rs, npc.cur_x, npc.cur_z)
        self._despawn_one(session, npc)
        if npc.index in rs["jug_indices"]:
            rs["jug_indices"].remove(npc.index)
        rs["jug_pushes"].pop(npc.index, None)
        logger.info(f"toa: jug broke at ({npc.cur_x},{npc.cur_z}), "
                     f"cleared {cleared} acid tiles")
        if cleared > 0:
            self.manager._message_occupants(
                session,
                "<col=00ff00>The water jug shatters, "
                "washing away the acid!</col>")

    # ------------------------------------------------------------------
    # TIDAL WAVE — wave NPCs crossing the arena
    # ------------------------------------------------------------------

    def _start_tidal_wave(self, session, rs, zebak, tail, tick_no):
        """Tail slam anim → line of wave NPCs from one side."""
        rs["special_kind"] = SPECIAL_TIDAL_WAVE

        zebak.anim_id = ZEBAK_ANIM_TAIL_SLAM
        zebak.anim_delay = 0
        if tail is not None:
            tail.anim_id = ZEBAK_ANIM_TAIL_SLAM + 1
            tail.anim_delay = 0

        self.manager._message_occupants(
            session,
            "<col=3399ff>A tidal wave surges across the "
            "arena!</col>")
        self.manager.schedule(
            2, lambda: self._spawn_waves(session, rs))

    def _spawn_waves(self, session, rs):
        """Spawn a line of wave NPCs across the arena (X axis),
        moving along Z (south → north first, then alternating)."""
        import random as _rng
        region = self.manager.regions.get(session.id)
        if region is None:
            return

        direction = rs["wave_direction"]
        rs["wave_direction"] = -direction

        # One NPC per X tile across the full arena width, with
        # WAVE_GAP_COUNT random 1-tile gaps as safe lanes.
        positions = list(range(WAVE_LINE_LENGTH))
        gaps = set(_rng.sample(
            positions, min(WAVE_GAP_COUNT, len(positions))))

        # Spawn from the water beyond the arena edge
        spawn_z = WAVE_Z_SOUTH if direction > 0 else WAVE_Z_NORTH

        for i in range(WAVE_LINE_LENGTH):
            if i in gaps:
                continue
            sx = WAVE_X_MIN + i
            npc = self.manager.spawn_in_instance(
                session, ZEBAK_WAVE, sx, spawn_z)
            if npc is not None:
                npc.wander_radius = 0
                npc.movement_locked = True
                rs["wave_indices"].append(npc.index)

        logger.info(f"toa: tidal wave — "
                     f"{len(rs['wave_indices'])} wave NPCs, "
                     f"dir={'N' if direction > 0 else 'S'}")

    def _process_tidal_wave(self, session, rs, zebak, elapsed):
        """Despawn waves + end special after WAVE_DURATION."""
        if elapsed >= WAVE_DURATION + 4:
            self._cleanup_waves(session, rs)
            self._end_special(rs, zebak)

    def _wave_step(self, session, rs, tick_no):
        """Move all wave NPCs 1 tile per tick along Z, damage on
        contact."""
        import random as _rng
        from api.combat.combat_commons import HitType

        # direction was flipped when spawning; un-flip to get
        # the actual movement direction
        direction = -rs["wave_direction"]

        alive = []
        for n in self.manager.npcs_for_instance(session.id):
            if n.index in rs["wave_indices"]:
                alive.append(n)

        player_positions = {}
        for player in self.manager._players_in(session):
            player_positions[(player.cur_x, player.cur_z)] = player

        for wave in alive:
            new_z = wave.cur_z + direction
            hit_player = player_positions.get((wave.cur_x, new_z))
            if hit_player is not None:
                dmg = _rng.randint(WAVE_DAMAGE_MIN, WAVE_DAMAGE_MAX)
                hit_player.hp_current = max(0,
                    hit_player.hp_current - dmg)
                hit_player.player_info_state.add_hit(
                    dmg, HitType.TYPELESS)

            dz = 1 if direction > 0 else -1
            self.manager._server.npc_world.step_npc(wave, 0, dz)

            if ((direction > 0 and wave.cur_z > WAVE_Z_NORTH + 2) or
                    (direction < 0 and wave.cur_z < WAVE_Z_SOUTH - 2)):
                self._despawn_one(session, wave)
                if wave.index in rs["wave_indices"]:
                    rs["wave_indices"].remove(wave.index)

    def _cleanup_waves(self, session, rs):
        """Despawn all remaining wave NPCs."""
        for n in list(self.manager.npcs_for_instance(session.id)):
            if n.index in rs["wave_indices"]:
                self._despawn_one(session, n)
        rs["wave_indices"].clear()

    # ------------------------------------------------------------------
    # Zebak death cleanup
    # ------------------------------------------------------------------

    def _zebak_death_cleanup(self, session, rs, tail):
        """On Zebak death: body + tail death anims, despawn all
        sub-NPCs, clear acid pools."""
        # Body death anim (9634) → dead pose (9636) after 4 ticks
        zebak, _ = self._zebak_npc(session, rs)
        if zebak is not None:
            zebak.anim_id = ZEBAK_ANIM_DEATH
            zebak.anim_delay = 0
            def _body_dead():
                if zebak is not None:
                    zebak.anim_id = ZEBAK_ANIM_DEAD
                    zebak.anim_delay = 0
            self.manager.schedule(4, _body_dead)

        if tail is not None:
            tail.anim_id = ZEBAK_TAIL_ANIM_DEATH
            tail.anim_delay = 0
            def _tail_dead():
                if tail is not None:
                    tail.anim_id = ZEBAK_TAIL_ANIM_DEAD
                    tail.anim_delay = 0
            self.manager.schedule(4, _tail_dead)

        from engine.game.loc_world import _zone_queue
        loc_world = getattr(self.manager._server, 'loc_world', None)
        for ax, az in rs.get("acid_tiles", []):
            _zone_queue.queue_loc_del(
                x=ax, z=az, level=0,
                shape=VOMIT_SHAPE, angle=VOMIT_ANGLE)
            if loc_world is not None:
                loc_world._changes.pop((ax, az, 0, 3), None)
        rs["acid_tiles"] = []
        rs["pending_acid"] = []

        self._cleanup_boulders(session, rs)

        for n in list(self.manager.npcs_for_instance(session.id)):
            if n.index in rs.get("jug_indices", []):
                self._despawn_one(session, n)
        rs["jug_indices"] = []
        rs["jug_pushes"] = {}

        self._cleanup_waves(session, rs)

        logger.info("toa: zebak death — all sub-NPCs + acid "
                     "cleaned up")

    # ------------------------------------------------------------------
    # NPC helpers
    # ------------------------------------------------------------------
    def _mark_npc_collision(self, npc):
        """Add LOC collision to a stationary NPC's footprint so
        players path around it instead of walking through."""
        cmap = self.manager._server.map_loader.collision
        from engine.routefinder.collision_flags import LOC
        for dx in range(npc.size):
            for dz in range(npc.size):
                cmap.add(npc.cur_x + dx, npc.cur_z + dz, npc.level, LOC)

    def _clear_npc_collision(self, npc):
        """Remove LOC collision from a stationary NPC's footprint."""
        cmap = self.manager._server.map_loader.collision
        from engine.routefinder.collision_flags import LOC
        for dx in range(npc.size):
            for dz in range(npc.size):
                cmap.remove(npc.cur_x + dx, npc.cur_z + dz, npc.level, LOC)

    def _despawn_one(self, session, npc):
        """Remove a single NPC from the session and the world."""
        mgr = self.manager
        # Remove from session tracking
        spawned = mgr.spawned_npcs.get(session.id, [])
        try:
            spawned.remove(npc)
        except ValueError:
            pass
        mgr.npc_instance_index.pop(npc.index, None)
        # Remove from world
        if mgr.npc_despawner is not None:
            mgr.npc_despawner(npc)

    # ------------------------------------------------------------------
    # NPC death (stub — sitting 3+ wires boss kill gates)
    # ------------------------------------------------------------------
    def _on_npc_death(self, npc=None, **_):
        if npc is None:
            return
        inst_id = self.manager.instance_for_npc(npc)
        raid = self._raids.get(inst_id)
        if raid is None:
            return
        session = self.manager.session_for_id(inst_id)
        if session is None:
            return
        logger.info(f"toa: npc death type={npc.type_id} "
                     f"session={inst_id} room={raid.current_room}")

        # Crondis croc kill → drop it from the room's tracking set
        if npc.type_id == CRONDIS_CROC:
            rs = raid.game_state.get("crondis")
            if rs is not None:
                rs["crocs"].discard(npc.index)
            return

        # Zebak kill → lifecycle completion + death cleanup
        if npc.type_id in ZEBAK_BOSS_IDS:
            toa_mechanics.mark_path_cleared(raid, "zebak")
            rs = raid.game_state.get("zebak")
            if rs is not None:
                _, tail = self._zebak_npc(session, rs)
                self._zebak_death_cleanup(session, rs, tail)
            # Room lifecycle completion
            room = raid.get_or_create_room("zebak")
            if room.stage == toa_scaling.EncounterStage.STARTED:
                self._do_complete_room(session, raid, room)
            else:
                self.manager._message_occupants(
                    session,
                    "<col=00ff00>Zebak has been defeated! "
                    "The Path of Crondis is complete.</col>")
            logger.info(f"toa: path 'crondis' cleared, "
                         f"session={inst_id} "
                         f"total={len(raid.paths_cleared)}/4")
            return

        # Zebak jug death → clear acid around it
        if npc.type_id == ZEBAK_JUG:
            rs = raid.game_state.get("zebak")
            if rs is not None:
                self._jug_break(session, rs, npc)
            return

        # Zebak boulder death (shouldn't happen, handle gracefully)
        if npc.type_id == ZEBAK_BOULDER:
            rs = raid.game_state.get("zebak")
            if rs is not None and npc.index in rs.get(
                    "boulder_indices", []):
                self._clear_npc_collision(npc)
                rs["boulder_indices"].remove(npc.index)
            return

    # ------------------------------------------------------------------
    # Osmumten teleport NPC (spawned after boss death)
    # ------------------------------------------------------------------
    def _on_osmumten_click(self, session, npc, info, **_):
        """op1 on Osmumten (11689) → return to Nexus.
        Source: TOARaidArea.spawnTeleportNPC() usage."""
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return
        # Mark path as cleared (idempotent if already cleared)
        toa_mechanics.mark_path_cleared(raid, raid.current_room)
        # Return to nexus
        self._go_to_room(inst_session, "nexus")
        logger.info(f"toa: osmumten click, returning to nexus "
                     f"from {raid.current_room}")

    # ------------------------------------------------------------------
    # Logout handling
    # ------------------------------------------------------------------
    def _on_toa_logout(self, session=None, **_):
        """Bus: session_logout — if this player is in a ToA raid,
        process their logout (may count as a death if in-challenge).
        Source: TOARaidArea.onLogout()."""
        if session is None:
            return
        inst_session = self.manager.session_for_player(session)
        if inst_session is None or inst_session.key != self.key:
            return
        raid = self._raids.get(inst_session.id)
        if raid is None:
            return
        room = raid.get_or_create_room(raid.current_room)

        # Check if player is inside the challenge area
        region = self.manager.regions.get(inst_session.id)
        if region is not None:
            src_x, src_z = region.to_source(
                session.cur_x, session.cur_z)
        else:
            src_x, src_z = session.cur_x, session.cur_z
        is_inside = toa_scaling.inside_challenge_area(
            room.room_key, src_x, src_z, session.cur_level)

        li = toa_mechanics.process_logout(
            raid, room, session.username.lower(), is_inside)

        # Announce to remaining players
        if li.announce_msg is not None:
            for p in self.manager._players_in(inst_session):
                if p.username.lower() != session.username.lower():
                    self.manager._mes(p, li.announce_msg)

        # Remove from raid state
        toa_mechanics.process_leave(raid, session.username.lower())

        # Wipe check (logout death may be the last player alive)
        if li.should_die and room.stage == \
                toa_scaling.EncounterStage.STARTED:
            alive = self._count_alive_in_challenge(
                inst_session, raid, room)
            wipe = toa_mechanics.check_wipe(raid, room, alive)
            if wipe is not None:
                if wipe.can_retry:
                    self._do_room_reset(inst_session, raid, room, wipe)
                else:
                    self._do_raid_failure(inst_session, raid)

    # ------------------------------------------------------------------
    # Consumable restrictions
    # ------------------------------------------------------------------
    def _on_player_eat(self, player=None, **_):
        """Bus: player_eat — block food if ON_A_DIET is active.
        Source: TOARaidArea.eat()."""
        if player is None:
            return
        session = self.manager.session_for_player(player)
        if session is None or session.key != self.key:
            return
        raid = self._raids.get(session.id)
        if raid is None:
            return
        allowed, msg = toa_mechanics.can_eat(raid)
        if not allowed:
            self.manager._mes(player, msg)
            # Return value convention: if the bus supports cancellation,
            # the caller checks for False.  Otherwise this is advisory.
            return False

    def _on_player_drink(self, player=None, potion_boosts_hp=False,
                          **_):
        """Bus: player_drink — block HP potions if DEHYDRATION active.
        Source: TOARaidArea.drink().
        The caller must pass potion_boosts_hp=True if the potion
        has a non-debuff HP boost."""
        if player is None:
            return
        if not potion_boosts_hp:
            return  # non-HP potions are always allowed
        session = self.manager.session_for_player(player)
        if session is None or session.key != self.key:
            return
        raid = self._raids.get(session.id)
        if raid is None:
            return
        allowed, msg = toa_mechanics.can_drink_hp_potion(raid)
        if not allowed:
            self.manager._mes(player, msg)
            return False

    # ------------------------------------------------------------------
    # Player death in ToA
    # ------------------------------------------------------------------
    def _on_player_death(self, player=None, key=None, **_):
        """Bus: player_death — if this player is in a ToA instance,
        run the ToA death sequence instead of the default."""
        if player is None:
            return
        session = self.manager.session_for_player(player)
        if session is None or session.key != self.key:
            return
        self._handle_player_death(session, player)

    # ------------------------------------------------------------------
    # Room completion (called from _on_npc_death on boss kill)
    # ------------------------------------------------------------------
    def _do_complete_room(self, session, raid, room):
        """Drive the complete_room lifecycle + all per-player effects.
        Source: TOARaidArea.completeRoom()."""
        info = toa_mechanics.complete_room(room, raid, self._tick())

        # Spawn Osmumten teleport NPC (boss rooms only)
        spawn_data = toa_mechanics.osmumten_spawn_data(room.room_key)
        if spawn_data is not None:
            npc_id, ox, oz, facing = spawn_data
            osm = self.manager.spawn_in_instance(
                session, npc_id, ox, oz)
            if osm is not None:
                osm.wander_radius = 0
                osm.movement_locked = True
                osm.last_direction = facing

        # Per-player effects
        region = self.manager.regions.get(session.id)
        for player in self.manager._players_in(session):
            ps = raid.get_player(player.username.lower())
            is_ghost = ps.is_ghost if ps else False
            if region is not None:
                src_x, src_z = region.to_source(
                    player.cur_x, player.cur_z)
            else:
                src_x, src_z = player.cur_x, player.cur_z
            is_inside = toa_scaling.inside_challenge_area(
                room.room_key, src_x, src_z, player.cur_level)

            effects = toa_mechanics.complete_room_player_effects(
                info, is_ghost, is_inside)

            if effects["reset_player"]:
                player.hp_current = player.hp_max
            if effects["block_hits"]:
                player.invulnerable_ticks = effects["block_hits"]
            if effects["unghost"]:
                toa_mechanics.unghost_player(raid, player.username.lower())
            if effects["play_jingle"] is not None:
                for p2 in self.manager._players_in(session):
                    pass  # jingle wiring: future sitting
            if effects["teleport_to_spawn"] and effects["spawn_coord"]:
                coord = effects["spawn_coord"]
                if region is not None:
                    ix, iz = region.to_instance(coord[0], coord[1])
                    from engine.game.movement import telejump
                    telejump(player, ix, iz, coord[2] if len(coord) > 2 else 0)

        # Messages
        msgs = toa_mechanics.complete_messages(info)
        for target, text in msgs:
            if target == "all":
                self.manager._message_occupants(session, text)

        logger.info(f"toa: room complete '{room.room_key}' "
                     f"duration={info.duration_str}")

    # ------------------------------------------------------------------
    # Player death sequence (called by the combat system)
    # ------------------------------------------------------------------
    def _handle_player_death(self, session, player):
        """5-tick death sequence for a ToA player.
        Source: TOARaidArea.sendDeath()."""
        raid = self._raids.get(session.id)
        if raid is None:
            return
        room = raid.get_or_create_room(raid.current_room)

        # tick 0: immediate
        # (lock + stop handled by the combat system's death flow)

        # tick DEATH_RESOLVE (5): state mutation + respawn
        def _resolve():
            di = toa_mechanics.process_death(
                raid, room, player.username.lower())
            self.manager._mes(player, di.death_msg)
            if di.respawn_msg is not None:
                # Only show if other players are alive in challenge
                alive = self._count_alive_in_challenge(session, raid, room)
                if alive > 0:
                    self.manager._mes(player, di.respawn_msg)
            # Heal + unblock
            player.hp_current = player.hp_max
            # Teleport to spawn
            if di.spawn is not None:
                region = self.manager.regions.get(session.id)
                if region is not None:
                    ix, iz = region.to_instance(di.spawn[0], di.spawn[1])
                    player.cur_x, player.cur_z = ix, iz
                    player.cur_level = di.spawn[2] if len(di.spawn) > 2 else 0
                    player.player_info_state.teleported = True
            # Announce to other players
            for p in self.manager._players_in(session):
                if p.username.lower() != player.username.lower():
                    self.manager._mes(p, di.announce_msg)

        self.manager.schedule(toa_mechanics.DEATH_RESOLVE_TICK, _resolve)

        # tick DEATH_WIPE (7): wipe check
        def _wipe_check():
            alive = self._count_alive_in_challenge(session, raid, room)
            wipe = toa_mechanics.check_wipe(raid, room, alive)
            if wipe is None:
                return  # fight continues
            if wipe.can_retry:
                self._do_room_reset(session, raid, room, wipe)
            else:
                self._do_raid_failure(session, raid)

        self.manager.schedule(toa_mechanics.DEATH_WIPE_TICK, _wipe_check)

    def _count_alive_in_challenge(self, session, raid, room):
        """Count players who are alive + (inside challenge OR not ghost).
        Source: TOARaidArea.checkRoomReset() predicate."""
        count = 0
        region = self.manager.regions.get(session.id)
        for p in self.manager._players_in(session):
            ps = raid.player_states.get(p.username.lower())
            if ps is None:
                continue
            if region is not None:
                src_x, src_z = region.to_source(p.cur_x, p.cur_z)
            else:
                src_x, src_z = p.cur_x, p.cur_z
            in_area = toa_scaling.inside_challenge_area(
                room.room_key, src_x, src_z, p.cur_level)
            if in_area or not ps.is_ghost:
                count += 1
        return count

    # ------------------------------------------------------------------
    # Room reset (wipe with retry)
    # ------------------------------------------------------------------
    def _do_room_reset(self, session, raid, room, wipe):
        """Fade to black, reset room, un-ghost, give consolation.
        Source: TOARaidArea.checkRoomReset() + resetRoom()."""
        reset_info = toa_mechanics.reset_room(room, raid)
        for p in self.manager._players_in(session):
            ps = raid.get_player(p.username.lower())
            p.hp_current = p.hp_max
            if ps is not None:
                ps.is_ghost = False
            self.manager._mes(p, wipe.wipe_msg)
            if reset_info.give_consolation:
                pass  # give_item(p, consolation) — future sitting
        logger.info(f"toa: room reset '{room.room_key}', "
                     f"team_deaths={raid.team_deaths}")

    # ------------------------------------------------------------------
    # Raid failure (no retries left)
    # ------------------------------------------------------------------
    def _do_raid_failure(self, session, raid):
        """Raid over — teleport everyone out, clean up.
        Source: TOAManager.triggerTOAFailure()."""
        for p in self.manager._players_in(session):
            self.manager._mes(p,
                "You failed to survive the Tombs of Amascut.")
        # Leave triggers instance_player_leave → close_raid_hud
        self.manager.destroy(session)
        logger.info(f"toa: raid failure, session={session.id}")

    # ------------------------------------------------------------------
    # Varps
    # ------------------------------------------------------------------
    def _send_hud_varps(self, player):
        """Send zeroed HUD transmit varps to prevent CS2 errors.

        The HUD scripts fire on vartransmit of varps 3588-3592.
        Sending explicit zeroes ensures the client has values to
        read even though the full HUD wiring isn't done yet.
        """
        for varp_id in TOA_TRANSMIT_VARPS:
            player.varps.set_varp(varp_id, 0)
        for prot, payload, desc in player.varps.flush_changed():
            player.writer.write(player.packet_writer.send_raw(
                prot, payload, context=desc))
