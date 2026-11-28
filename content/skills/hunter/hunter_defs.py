"""
content/skills/hunter/hunter_defs.py — the Hunter tables (Phases
1+2+3: portable traps, deadfalls, net traps, pitfalls — levels
1→73+).

PURE DATA. No logic, no engine imports. Same contract as
firemaking_defs.py / woodcutting_defs.py: reviewable against the
source table without reading any code.

Ported from the Zenyte hunter source (Kris, 25-01/04/2020):
    hunter/node/TrapType.java        (trap table: locs, sounds)
    hunter/node/TrapPrey.java        (prey table: rates, xp, loot)
    hunter/node/PreyObject.java      (trapping/full loc variants)
    hunter/node/NetTrap.java         (sapling pairs + tree anims)
    hunter/npc/HunterNPC.java        (success formula constants)
    hunter/plugins/ItemTrapSetupAction.java   (portable timing)
    hunter/actions/CreateDeadfallAction.java  (deadfall timing)
    hunter/actions/CreateNetTrapAction.java   (net timing chain)

Every sym and numeric id was machine-checked against rev-239
osrs-dumps (obj.sym, npc.sym, loc.sym, seq.sym, spotanim.sym,
dump.obj, dump.loc, dump.npc): 205 syms/ids across three phases,
zero misses.

Phase 3 verification notes (rev-239):
    - Pitfalls are VARBIT-DRIVEN MULTILOCS, not loc swaps. The 16
      map pits (hunting_pitfall_1..16, all 2x2) each carry their OWN
      varbit (hunt_pitfall_state1..16) with children: 0
      invis_empty (op3=Trap), 1 invis_set (op1=Jump op2=Dismantle),
      2 invis_catching (op-less transient — Zenyte never sends it,
      neither do we), 3 full_<species>, 4 full_<species>_180 (both
      op2=Dismantle). Zenyte's sendBit is per-player, so a covered
      pit is a PER-PLAYER visual — ownership is implicit: you
      cannot see (or click) anyone else's covered pit, and two
      players can trap the same map pit independently.
    - The species is baked into the pit id: pits 1-6 (19253-19258)
      kyatt, 7-11 (19259-19263) larupia, 12-16 (19264-19268)
      graahk. The full_* child + fur syms lock the creature mapping
      (snow_tiger=kyatt, jaguar=larupia, leopard=graahk) and the
      caught varbit values 3/4 encode which SIDE the beast fell
      from, with 3↔4 flipped when the pit's angle is 1 or 2
      (PitfallHunterNPC.fallIn's nwVar/seVar).
    - Beasts (op1=Tease, size 2, no Attack op) fight the teaser via
      forced combat targeting until a pit is jumped. NPCs cannot
      exactmove in OSRS, so the leap-over visual is Zenyte's (and
      Jagex's) projectile trick: paired spotanims per species
      (kyatt 937/938, larupia 939/940, graahk 941/942 — the sym
      names are literally hunter_*_leaptrap_proj1/2) arcing over
      while the real NPC is stepped across underneath.
    - Furs come as shabby/perfect pairs; the dismantle payout keeps
      big bones + exactly ONE fur, 50/50 (Zenyte removes a random
      index from the three-item list).
    - Seq names self-document: 3067 agility_pyramid_gap_jump (the
      player's pit jump — a reused agility seq), 5227
      hunter_big_cat_defend (tease reaction), 5231
      hunter_bigcat_leap_npc, 5234 hunter_bigcat_fall_in_pit, 5236
      hunting_teasing_animal (player).

Phase 1 verification notes (rev-239):
    - BOTH portable trap items are stackable=yes in rev-239 dump.obj.
      The check-trap slot math accounts for this via the live
      stackable table, not a hardcoded flag.
    - Items carry the lay option on iop1=Lay (inventory) AND op4=Lay
      (ground item) — hunter.py registers both.
    - The mid-animation trapping_* locs carry no ops (unclickable
      during the dive) — correct, so they are NOT registered.
    - All portable trap locs are blockwalk=no.
    - Black chinchompa's odd trapping loc block (2025/2026/2028/2029,
      no 2027) is real; sym names confirm _n/_e/_s/_w.

Phase 2 verification notes (rev-239):
    - The deadfall map loc IS the "collapsed" id 19215
      (hunting_deadfall_boulder, op1=Set-trap, width=2): collapsing
      a deadfall restores the map state by construction. Built
      19217 carries op1=Dismantle op2=Investigate.
    - Kebbit trapping locs come in mirrored pairs (plain + _m):
      the boulder falls with the kebbit sticking out of whichever
      side it approached from — DeadfallHunterNPC's
      calculateFallingTrapId picks by rotation + prey side.
    - Net traps: sapling_up (op1=Set-trap) swaps to TWO 1x1 locs —
      sapling_set (bent tree, on the tree tile) + sapling_net_set
      (the net, one tile off in direction (N,E,S,W)[angle]); both
      carry op1=Dismantle op2=Investigate. Catching/full/failed/
      failing locs are single length=2 locs spanning BOTH tiles,
      anchored at the SW-most of the pair (angle 0/1 → tree tile,
      angle 2/3 → net tile — Zenyte's offsetLocation rule).
    - The failed (8973) and failing (8974) sapling locs are shared
      by all four species (sym'd "_orange" but Zenyte spawns them
      for every net trap); failed carries op1=Dismantle op2=Reset,
      full carries op1=Check op2=Reset.
    - Swamp lizard's loc family is sym'd "_green"
      (salamander_green npc 2906) — the sym names ARE the species
      mapping, which also exposes two Zenyte source bugs corrected
      here: NetTrap.RED pointed at NET_TRAP_ORANGE_SALAMANDER
      (red trees would have caught orange salamanders under the
      orange net loc), and the shared startLogsTrap gate checked
      PITFALL's level 31 for deadfalls (correct requirement: 23,
      restored here).
    - Seq names self-document: 5215 hunting_setting_sapling_trap
      (player, net lay), 5266 sapling_setting (LOC anim, tree
      bending), 5275/5277 huntingbeast approach/backoff (kebbit
      dive/retreat). 5268/5270 (sapling rising) are defined but
      never sent by Zenyte — not ported.

XP values match Zenyte one-for-one — full precision floats, wiki
units.
"""

from dataclasses import dataclass
from typing import Tuple

# ── data classes ──────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class TrapKind:
    """One PORTABLE trap type (Phase 1 — lay-anywhere).

    key:          internal key ("bird_snare" / "box_trap").
    item_sym:     obj.sym of the trap item (carries Lay on iop1/op4).
    level:        Hunter level required to LAY this trap.
    active_sym:   loc.sym of the set (armed) trap.
    broken_sym:   loc.sym of the failed/collapsed trap.
    player_anim:  seq played when the PLAYER checks/dismantles.
    setup_synth:  sound on beginning to lay.
    take_synth:   sound on picking the trap back up.
    catch_synth:  trap-snap sound — plays on success AND failure
                  (Zenyte HunterNPC.collapseOrDie plays it outside
                  the success branch).
    death_synth:  creature-caught sound — success only.
    box_style:    False → prey walks ONTO the trap tile and dives
                  (bird snare). True → prey stops within 1 tile and
                  the trapping loc is picked by approach direction
                  (box trap).
    """
    key: str
    item_sym: str
    level: int
    active_sym: str
    broken_sym: str
    player_anim: int
    setup_synth: int
    take_synth: int
    catch_synth: int
    death_synth: int
    box_style: bool


@dataclass(frozen=True, slots=True)
class PreyKind:
    """One catchable species for portable + deadfall traps.

    key:           internal key; also the skilling-pet source string.
    npc_sym:       npc.sym of the roaming creature.
    trap:          "bird_snare" / "box_trap" / "deadfall".
    level:         Hunter level required (gates prey approach AND the
                   success interpolation floor).
    never_fail:    Hunter level at which the catch chance hits 1.0.
    rate:          base catch rate out of 255 at exactly `level`.
    xp:            XP on a successful check.
    trapping_syms: loc.sym(s) shown while the creature dives in.
                   Birds: 1 entry. Box prey: 4 entries in Zenyte's
                   (n, e, s, w) order — indexed by the creature's
                   position relative to the trap (BoxTrapHunterNPC).
                   Kebbits: 2 entries (plain, _m) — indexed by
                   rotation + prey side (DeadfallHunterNPC.
                   calculateFallingTrapId; see hunter.py).
    full_sym:      loc.sym of the caught, checkable trap.
    loot:          ((obj sym, min, max), ...) granted on check.
    success_anim:  box-prey dive seq (birds use ANIM_BIRD_LAND;
                   kebbits use the shared DEADFALL kind anims).
    fail_anim:     box-prey recoil seq.
    """
    key: str
    npc_sym: str
    trap: str
    level: int
    never_fail: int
    rate: int
    xp: float
    trapping_syms: Tuple[str, ...]
    full_sym: str
    loot: Tuple[Tuple[str, int, int], ...]
    success_anim: int = 0
    fail_anim: int = 0


@dataclass(frozen=True, slots=True)
class NetSpecies:
    """One net-trap species — tree family and prey unified (1:1).

    key:          internal key; also the skilling-pet source string.
    npc_sym:      npc.sym of the roaming salamander.
    level:        Hunter level required (lay gate AND prey gate).
    never_fail:   level at which the catch chance hits 1.0.
    rate:         base catch rate /255.
    xp:           XP on a successful check.
    young_sym:    loc.sym of the map sapling (op1=Set-trap).
    bent_sym:     loc.sym of the bent tree (armed, tree tile).
    net_sym:      loc.sym of the staked net (armed, net tile).
    catching_sym: loc.sym of the length-2 catch animation loc.
    full_sym:     loc.sym of the length-2 checkable loc.
    item_sym:     obj.sym of the caught salamander.
    """
    key: str
    npc_sym: str
    level: int
    never_fail: int
    rate: int
    xp: float
    young_sym: str
    bent_sym: str
    net_sym: str
    catching_sym: str
    full_sym: str
    item_sym: str


@dataclass(frozen=True, slots=True)
class PitPrey:
    """One pitfall species — the big cats (Zenyte TrapPrey PITFALL
    rows + FlyingCreatureProjectile pairs).

    key:           internal key; also the skilling-pet source string.
    npc_sym:       npc.sym of the roaming beast (op1=Tease, size 2).
    level:         Hunter level gating the CATCH roll only — teasing
                   works at any level, and an under-levelled roll
                   always fails (Zenyte HunterNPC.success returns
                   false outright below the requirement).
    never_fail:    level at which the catch chance hits 1.0.
    rate:          base catch rate /255.
    xp:            XP on a successful dismantle.
    shabby_sym:    obj.sym of the tatty fur.
    perfect_sym:   obj.sym of the perfect fur (payout keeps big
                   bones + exactly ONE of the two furs, 50/50).
    proj_left:     spotanim id — left half of the leap-over pair.
    proj_right:    spotanim id — right half.
    """
    key: str
    npc_sym: str
    level: int
    never_fail: int
    rate: int
    xp: float
    shabby_sym: str
    perfect_sym: str
    proj_left: int
    proj_right: int


# ── portable trap table (TrapType.java) ───────────────────────────
# The two dummy-NPC ids per row are deliberately NOT ported — see the
# hunter.py header (trap registry replaces them). The snare's
# collapsedAnimatedObjectId (9346) is unused by Zenyte too — dropped.

TRAPS = (
    TrapKind(
        key="bird_snare",
        item_sym="hunting_ojibway_bird_snare",      # 10006
        level=1,
        active_sym="hunting_ojibway_trap",          # 9345
        broken_sym="hunting_ojibway_trap_broken",   # 9344
        player_anim=5207,                           # dismantle_net
        setup_synth=2646, take_synth=2632,
        catch_synth=2637, death_synth=2625,
        box_style=False,
    ),
    TrapKind(
        key="box_trap",
        item_sym="hunting_box_trap",                # 10008
        level=27,
        active_sym="hunting_boxtrap_empty",         # 9380
        broken_sym="hunting_boxtrap_failed",        # 9385
        player_anim=5212,                           # setting_trap_small
        setup_synth=2636, take_synth=2632,
        catch_synth=2627, death_synth=362,
        box_style=True,
    ),
)


# ── deadfall (TrapType.DEADFALL row + CreateDeadfallAction) ───────
# No item: built from a knife + any logs on the map boulder. One
# deadfall per player (Hunter.hasDeadfallLaid) on top of the global
# cap. Zenyte's shared startLogsTrap gate wrongly checks PITFALL's
# level 31 — the true requirement, restored here, is 23 (wild
# kebbit's level, and the trap's own TrapType row).

DEADFALL_LEVEL = 23
DEADFALL_BOULDER_SYM = "hunting_deadfall_boulder"   # 19215 (map loc)
DEADFALL_BUILT_SYM = "hunting_deadfall_trap"        # 19217
DEADFALL_SETUP_SYNTH = 2645
DEADFALL_TAKE_SYNTH = 2632
DEADFALL_CATCH_SYNTH = 2631
DEADFALL_DEATH_SYNTH = 524
DEADFALL_SETUP_TICKS = 2        # ConstructableHunterTrapAction delay(2)
ANIM_KEBBIT_DIVE = 5275         # huntingbeast_approach (success)
ANIM_KEBBIT_RETREAT = 5277      # huntingbeast_backoff (failure)

# Any woodcutting log qualifies (Zenyte TreeDefinitions.findLogs).
# Syms mirror the firemaking-verified log table.
LOG_SYMS = (
    "logs", "achey_tree_logs", "oak_logs", "willow_logs",
    "teak_logs", "juniper_logs", "maple_logs", "mahogany_logs",
    "arctic_pine_log", "yew_logs", "magic_logs", "redwood_logs",
)
KNIFE_SYM = "knife"                                 # 946


# ── net traps (TrapType NET_TRAP_* + NetTrap.java) ────────────────
# Built from rope + small fishing net on a map sapling; both are
# returned on check/dismantle and floor-dropped on collapse. The
# failed/failing locs are shared across all four species.

NET_ROPE_SYM = "rope"                               # 954
NET_NET_SYM = "net"                                 # 303 (small net)
NET_FAILED_SYM = "hunting_sapling_failed_orange"    # 8973 (shared)
NET_FAILING_SYM = "hunting_sapling_failing_orange"  # 8974 (shared)
NET_SETUP_SYNTH = 2644
NET_TAKE_SYNTH = 2632
NET_CATCH_SYNTH = 795
NET_DEATH_SYNTH = 2652
NET_SETUP_TICKS = 1             # CreateNetTrapAction delay(1)
ANIM_NET_LAY = 5215             # hunting_setting_sapling_trap (player)
LOC_ANIM_SAPLING_BEND = 5266    # hunting_sapling_setting (loc anim)
# Zenyte defines rising anims 5268/5270 but never sends them.

# Zenyte NetTrap.RED wrongly maps to NET_TRAP_ORANGE_SALAMANDER —
# corrected here from the loc/npc sym families themselves.
NET_SPECIES = (
    NetSpecies(
        key="swamp_lizard", npc_sym="salamander_green",       # 2906
        level=29, never_fail=74, rate=115, xp=152.0,
        young_sym="hunting_sapling_up_swamp",                 # 9341
        bent_sym="hunting_sapling_set_swamp",                 # 9257
        net_sym="hunting_sapling_net_set_swamp",              # 9343
        catching_sym="hunting_sapling_catching_green",        # 9003
        full_sym="hunting_sapling_full_green",                # 9004
        item_sym="green_salamander",                          # 10149
    ),
    NetSpecies(
        key="orange_salamander", npc_sym="salamander_orange",  # 2903
        level=47, never_fail=88, rate=115, xp=224.0,
        young_sym="hunting_sapling_up_orange",                # 8732
        bent_sym="hunting_sapling_set_orange",                # 8730
        net_sym="hunting_sapling_net_set_orange",             # 8731
        catching_sym="hunting_sapling_catching_orange",       # 8972
        full_sym="hunting_sapling_full_orange",               # 8734
        item_sym="orange_salamander",                         # 10146
    ),
    NetSpecies(
        key="red_salamander", npc_sym="salamander_red",       # 2904
        level=59, never_fail=91, rate=115, xp=272.0,
        young_sym="hunting_sapling_up_red",                   # 8990
        bent_sym="hunting_sapling_set_red",                   # 8989
        net_sym="hunting_sapling_net_set_red",                # 8992
        catching_sym="hunting_sapling_catching_red",          # 8985
        full_sym="hunting_sapling_full_red",                  # 8986
        item_sym="red_salamander",                            # 10147
    ),
    NetSpecies(
        key="black_salamander", npc_sym="salamander_black",   # 2905
        level=67, never_fail=107, rate=115, xp=319.5,
        young_sym="hunting_sapling_up_black",                 # 9000
        bent_sym="hunting_sapling_set_black",                 # 8999
        net_sym="hunting_sapling_net_set_black",              # 9002
        catching_sym="hunting_sapling_catching_black",        # 8993
        full_sym="hunting_sapling_full_black",                # 8996
        item_sym="black_salamander",                          # 10148
    ),
)


# ── pitfalls (TrapType.PITFALL + the 16 multiloc pits) ────────────
# Built with knife + any logs on an uncovered pit (op3=Trap, or
# item-on-loc); no materials return. The covered/caught states are
# per-player varbit values on the pit's own multivar — see the
# Phase 3 verification notes. The single Zenyte consumer fires at 3
# minutes (not the portable 100/201 pair), and a catch resets the
# counter, giving another 3 minutes to dismantle.

PITFALL_LEVEL = 31
PIT_SETUP_SYNTH = 2639
PIT_TAKE_SYNTH = 2649
PIT_CATCH_SYNTH = 2638          # beast lands in the pit
PIT_GROWL_SYNTH = 667           # beast dies in the pit
PIT_JUMP_SYNTH = 2635           # player leaps the pit
PIT_TEASE_SYNTH = 2524
PIT_SETUP_TICKS = 2             # ConstructableHunterTrapAction delay(2)
PIT_LIFETIME_TICKS = 300        # addConsumer(3 minutes)
PIT_TEASE_DELAY_TICKS = 2
BEAST_RESPAWN_TICKS = 10        # PitfallHunterNPC.getRespawnDelay
MAX_FOLLOW_DISTANCE = 10        # beast gives up beyond this
ANIM_PLAYER_JUMP = 3067         # agility_pyramid_gap_jump
ANIM_PLAYER_TEASE = 5236        # hunting_teasing_animal
ANIM_BEAST_TEASE = 5227         # hunter_big_cat_defend
ANIM_BEAST_LEAP = 5231          # hunter_bigcat_leap_npc
ANIM_BEAST_DIE = 5234           # hunter_bigcat_fall_in_pit
PLAYER_JUMP_TILES = 3           # PitfallObject.jump ±3
BEAST_LEAP_TILES = 4            # PitfallHunterNPC.jumpOver ±4
TEASING_STICK_SYM = "hunting_teasing_stick"         # 10029

# Per-player varbit values on each pit's multivar.
VB_PIT_EMPTY = 0
VB_PIT_SET = 1
VB_PIT_CATCHING = 2             # transient child — Zenyte never
                                # sends it; kept for documentation
VB_PIT_FULL = 3                 # beast fell from the NW/SE side...
VB_PIT_FULL_180 = 4             # ...3↔4 flipped at pit angle 1/2
                                # (fallIn's nwVar/seVar)

# Multiloc children (shared across all 16 pits). Ops from dump.loc:
# empty op3=Trap; set op1=Jump op2=Dismantle; fulls op2=Dismantle;
# catching carries no ops.
PIT_EMPTY_SYM = "hunting_pitfall_invis_empty"       # 19227
PIT_SET_SYM = "hunting_pitfall_invis_set"           # 19228
PIT_CATCHING_SYM = "hunting_pitfall_invis_catching"  # 19229
PIT_FULL_SYMS = (
    "hunter_pitfall_full_graahk",                   # 19231
    "hunter_pitfall_full_larupia",                  # 19232
    "hunter_pitfall_full_kyatt",                    # 19233
    "hunter_pitfall_full_graahk_180",               # 19234
    "hunter_pitfall_full_larupia_180",              # 19235
    "hunter_pitfall_full_kyatt_180",                # 19236
)

# The 16 map pits: (loc sym, varbit sym, species key). Species is
# baked into the id block — 19253-58 kyatt, 19259-63 larupia,
# 19264-68 graahk — verified from each pit's multiloc=3 child.
PITS = tuple(
    (f"hunting_pitfall_{n}", f"hunt_pitfall_state{n}",
     ("sabre_toothed_kyatt" if n <= 6
      else "spined_larupia" if n <= 11
      else "horned_graahk"))
    for n in range(1, 17)
)

# TrapPrey rows: (rate, neverFail, npc, level, xp) + fur pairs +
# FlyingCreatureProjectile (left, right).
PIT_PREY = (
    PitPrey(
        key="spined_larupia", npc_sym="hunting_jaguar",       # 2908
        level=31, never_fail=68, rate=145, xp=180.0,
        shabby_sym="hunting_fur_jaguar_shabby",               # 10093
        perfect_sym="hunting_fur_jaguar_perfect",             # 10095
        proj_left=939, proj_right=940,
    ),
    PitPrey(
        key="horned_graahk", npc_sym="hunting_leopard",       # 2909
        level=41, never_fail=80, rate=145, xp=240.0,
        shabby_sym="hunting_fur_leopard_shabby",              # 10097
        perfect_sym="hunting_fur_leopard_perfect",            # 10099
        proj_left=941, proj_right=942,
    ),
    PitPrey(
        key="sabre_toothed_kyatt",
        npc_sym="hunting_snow_tiger",                         # 2907
        level=55, never_fail=97, rate=145, xp=300.0,
        shabby_sym="hunting_fur_tiger_shabby",                # 10101
        perfect_sym="hunting_fur_tiger_perfect",              # 10103
        proj_left=937, proj_right=938,
    ),
)
BIG_BONES_SYM = "big_bones"                                   # 532


# ── prey table (TrapPrey.java + PreyObject.java) ──────────────────

_BIRD = "bird_snare"
_BOX = "box_trap"
_DF = "deadfall"

PREY = (
    # ── birds (snare) ─────────────────────────────────────────────
    PreyKind(
        key="crimson_swift", npc_sym="hunting_bird_jungle",   # 5549
        trap=_BIRD, level=1, never_fail=32, rate=100, xp=34.0,
        trapping_syms=("hunting_ojibway_trap_trapping_jungle",),  # 9349
        full_sym="hunting_ojibway_trap_full_jungle",              # 9373
        loot=(("bones", 1, 1), ("spit_raw_bird_meat", 1, 1),
              ("hunting_jungle_feather", 5, 10)),                 # red
    ),
    PreyKind(
        key="golden_warbler", npc_sym="hunting_bird_desert",  # 5551
        trap=_BIRD, level=5, never_fail=37, rate=100, xp=47.0,
        trapping_syms=("hunting_ojibway_trap_trapping_desert",),  # 9376
        full_sym="hunting_ojibway_trap_full_desert",              # 9377
        loot=(("bones", 1, 1), ("spit_raw_bird_meat", 1, 1),
              ("hunting_desert_feather", 5, 10)),                 # yellow
    ),
    PreyKind(
        key="copper_longtail", npc_sym="hunting_bird_woodland",  # 5552
        trap=_BIRD, level=9, never_fail=41, rate=100, xp=61.0,
        trapping_syms=("hunting_ojibway_trap_trapping_woodland",),  # 9378
        full_sym="hunting_ojibway_trap_full_woodland",              # 9379
        loot=(("bones", 1, 1), ("spit_raw_bird_meat", 1, 1),
              ("hunting_woodland_feather", 5, 10)),               # orange
    ),
    PreyKind(
        key="cerulean_twitch", npc_sym="hunting_bird_polar",  # 5550
        trap=_BIRD, level=11, never_fail=43, rate=100, xp=64.5,
        trapping_syms=("hunting_ojibway_trap_trapping_polar",),   # 9374
        full_sym="hunting_ojibway_trap_full_polar",               # 9375
        loot=(("bones", 1, 1), ("spit_raw_bird_meat", 1, 1),
              ("hunting_polar_feather", 5, 10)),                  # blue
    ),
    PreyKind(
        key="tropical_wagtail", npc_sym="multicoloured_bird",  # 5548
        trap=_BIRD, level=19, never_fail=51, rate=100, xp=95.2,
        trapping_syms=("hunting_ojibway_trap_trapping_coloured",),  # 9347
        full_sym="hunting_ojibway_trap_full_coloured",              # 9348
        loot=(("bones", 1, 1), ("spit_raw_bird_meat", 1, 1),
              ("hunting_stripy_bird_feather", 5, 10)),            # stripy
    ),
    # ── box prey ──────────────────────────────────────────────────
    PreyKind(
        key="ferret", npc_sym="hunting_ferret",               # 1505
        trap=_BOX, level=27, never_fail=72, rate=145, xp=115.0,
        trapping_syms=("hunting_boxtrap_trapping_ferret_n",   # 9394
                       "hunting_boxtrap_trapping_ferret_e",   # 9395
                       "hunting_boxtrap_trapping_ferret_s",   # 9396
                       "hunting_boxtrap_trapping_ferret_w"),  # 9397
        full_sym="hunting_boxtrap_full_ferret",               # 9384
        loot=(("hunting_ferret", 1, 1),),                     # 10092
        success_anim=5191, fail_anim=5192,
    ),
    PreyKind(
        key="grey_chinchompa", npc_sym="hunting_chinchompa",  # 2910
        trap=_BOX, level=53, never_fail=94, rate=145, xp=198.25,
        trapping_syms=("hunting_boxtrap_trapping_chinchompa_n",   # 9386
                       "hunting_boxtrap_trapping_chinchompa_e",   # 9387
                       "hunting_boxtrap_trapping_chinchompa_s",   # 9388
                       "hunting_boxtrap_trapping_chinchompa_w"),  # 9389
        full_sym="hunting_boxtrap_full_chinchompa",               # 9382
        loot=(("chinchompa_captured", 1, 1),),                    # 10033
        success_anim=5184, fail_anim=5185,
    ),
    PreyKind(
        key="red_chinchompa", npc_sym="hunting_chinchompa_big",  # 2911
        trap=_BOX, level=63, never_fail=107, rate=115, xp=265.0,
        trapping_syms=("hunting_boxtrap_trapping_chinchompa_big_n",  # 9390
                       "hunting_boxtrap_trapping_chinchompa_big_e",  # 9391
                       "hunting_boxtrap_trapping_chinchompa_big_s",  # 9392
                       "hunting_boxtrap_trapping_chinchompa_big_w"),  # 9393
        full_sym="hunting_boxtrap_full_chinchompa_big",              # 9383
        loot=(("chinchompa_big_captured", 1, 1),),                   # 10034
        success_anim=5184, fail_anim=5185,
    ),
    PreyKind(
        key="black_chinchompa", npc_sym="hunting_chinchompa_black",  # 2912
        trap=_BOX, level=73, never_fail=107, rate=115, xp=315.0,
        trapping_syms=("hunting_boxtrap_trapping_chinchompa_black_n",  # 2025
                       "hunting_boxtrap_trapping_chinchompa_black_e",  # 2026
                       "hunting_boxtrap_trapping_chinchompa_black_s",  # 2028
                       "hunting_boxtrap_trapping_chinchompa_black_w"),  # 2029
        full_sym="hunting_boxtrap_full_chinchompa_black",              # 721
        loot=(("chinchompa_black", 1, 1),),                            # 11959
        success_anim=5184, fail_anim=5185,
    ),
    # ── kebbits (deadfall) ────────────────────────────────────────
    # trapping_syms = (plain, mirrored) falling-boulder variants,
    # picked by boulder rotation + prey side (see hunter.py).
    PreyKind(
        key="wild_kebbit", npc_sym="huntingbeast_claws",      # 1349
        trap=_DF, level=23, never_fail=60, rate=115, xp=128.0,
        trapping_syms=("hunting_deadfall_trapping_claw",      # 20131
                       "hunting_deadfall_trapping_claw_m"),   # 20647
        full_sym="hunting_deadfall_full_claw",                # 20651
        loot=(("bones", 1, 1), ("huntingbeast_claws", 1, 1)),  # 10113
    ),
    PreyKind(
        key="barb_tailed_kebbit",
        npc_sym="huntingbeast_barbedtail",                    # 1348
        trap=_DF, level=33, never_fail=70, rate=115, xp=168.0,
        trapping_syms=("hunting_deadfall_trapping_barbed",    # 20129
                       "hunting_deadfall_trapping_barbed_m"),  # 20130
        full_sym="hunting_deadfall_full_barbed",              # 20650
        loot=(("bones", 1, 1), ("hunting_barbed_harpoon", 1, 1)),  # 10129
    ),
    PreyKind(
        key="prickly_kebbit", npc_sym="huntingbeast_spiky",   # 1346
        trap=_DF, level=37, never_fail=75, rate=115, xp=204.0,
        trapping_syms=("hunting_deadfall_trapping_spike",     # 19218
                       "hunting_deadfall_trapping_spike_m"),  # 19219
        full_sym="hunting_deadfall_full_spike",               # 20648
        loot=(("bones", 1, 1), ("huntingbeast_spike", 1, 1)),  # 10105
    ),
    PreyKind(
        key="sabre_toothed_kebbit",
        npc_sym="huntingbeast_sabreteeth",                    # 1347
        trap=_DF, level=51, never_fail=90, rate=115, xp=200.0,
        trapping_syms=("hunting_deadfall_trapping_sabre",     # 19851
                       "hunting_deadfall_trapping_sabre_m"),  # 20128
        full_sym="hunting_deadfall_full_sabre",               # 20649
        loot=(("bones", 1, 1), ("huntingbeast_sabreteeth", 1, 1)),  # 10109
    ),
)


# ── loc placement ─────────────────────────────────────────────────
# Portable traps: ItemTrapSetupAction places shape 10
# (CENTREPIECE_STRAIGHT) rotation 2, and every state swap keeps it.
# Anchored traps (deadfall/net) inherit the MAP loc's shape+angle
# instead — every spawned state loc copies them (Zenyte:
# this.object.getType(), this.object.getRotation()).
TRAP_LOC_SHAPE = 10
TRAP_LOC_ANGLE = 2

# Sapling → net tile offset: direction (N, E, S, W) indexed by the
# sapling's angle (HunterUtils.youngTreeDirections). The length-2
# collapsed locs anchor at the SW-most tile of the pair: angle 0/1 →
# the tree tile, angle 2/3 → the net tile.
NET_TILE_OFFSET = {0: (0, 1), 1: (1, 0), 2: (0, -1), 3: (-1, 0)}

# ── player animations ─────────────────────────────────────────────
ANIM_LAY = 5208          # human_laytrap
ANIM_BIRD_LAND = 5171    # bird_landontrap  (prey, snare dive)
ANIM_BIRD_RISE = 5172    # bird_leavetrap   (prey, snare failure)

# ── timing (all Zenyte tick values) ───────────────────────────────
SETUP_TICKS = 3          # ItemTrapSetupAction delay(3)
FRESH_TICKS = 15         # HunterTrap.isFreshTrap: prey ignore traps
                         # younger than this (lets the layer walk off)
LIFETIME_TICKS = 100     # addConsumer(100): an untouched ACTIVE trap
                         # falls over 60s after being set
EVENT_TICKS = 101        # collapse()/postCollapse() set the counter
                         # here, so the decay consumer below fires
                         # exactly 60s after the last state change
DECAY_TICKS = 201        # addConsumer(201): a collapsed/full trap
                         # decays if never handled
NET_FAIL_TICKS = 301     # HunterTrap.failNetTrap sets the counter
                         # here after a salamander escapes...
NET_FINALIZE_TICKS = 302  # ...so the failing→failed loc swap fires
                          # one tick later...
NET_DECAY_TICKS = 401    # ...and the failed net collapses (rope +
                          # net floor-dropped) 60s after the escape
CHECK_DELAY_TICKS = 2    # CheckPlacedTrap delay(2)
DISMANTLE_DELAY_TICKS = 1  # DismantlePlacedTrap schedule(…, 1)
RESET_RELAY_TICKS = 2    # CheckPlacedTrap.scheduleSetup ticks==2
PREY_RESPAWN_TICKS = 5   # HunterNPC.getRespawnDelay
FLOOR_ITEM_TICKS = 200   # dropped trap items / setup floor item

# ── prey AI ───────────────────────────────────────────────────────
SEEK_DISTANCE = 3        # HunterUtils.SEEK_DISTANCE
ENGAGE_DENOM = 7         # checkTraps: Utils.random(6) != 0 → skip
                         # (i.e. a 1-in-7 roll per candidate per tick)
ENGAGE_TIMEOUT_TICKS = 25  # port addition: a walking prey that cannot
                           # reach the trap gives up (Zenyte relies on
                           # its pathfinder; our greedy walk needs an
                           # explicit bail-out)
ENGAGE_BLOCK_LIMIT = 8     # port addition: consecutive fully-blocked
                           # steps before giving up early

# ── trap limits ───────────────────────────────────────────────────
# HunterUtils.getMaximumLayableTraps: 1 + level/20 (+1 in wilderness —
# deferred to the W1-W5 wilderness sittings; see hunter.py). One
# deadfall per player at a time on top of the cap.
MAX_TRAPS_LEVEL_DIV = 20

# ── messages ──────────────────────────────────────────────────────
MSG_BEGIN_LAY = "You begin setting up the trap."
MSG_BEGIN_BUILD = "You start setting up the trap.."
MSG_CANT_HERE = "You cannot lay a trap here."
MSG_LEVEL_FMT = ("You need a Hunter level of at least {level} to lay "
                 "this trap.")
MSG_MAX_TRAPS_FMT = ("You may setup only {count} trap{s} at a time at "
                     "your Hunter level.")
MSG_FALLEN_FMT = "The {name} that you laid has fallen over."
MSG_DEADFALL_COLLAPSED = ("The deadfall trap you have constructed "
                          "has collapsed.")
MSG_NET_COLLAPSED = "The net trap that you set has collapsed."
MSG_ONE_DEADFALL = "You cannot lay more than one deadfall trap."
MSG_NEED_LOGS = ("You need both a knife and some logs to set-up "
                 "this trap.")
MSG_NEED_NET = ("You need both a rope and a small fishing net to "
                "set-up this trap.")
MSG_TREE_USED = "This tree has already been used to set up a trap."
MSG_DISMANTLE = "You dismantle the trap."
MSG_CAUGHT_FMT = "You've caught {article} {name}."
MSG_NOT_YOURS = "This isn't your trap."
MSG_NO_SPACE_FMT = ("You don't have enough inventory space. You need "
                    "{count} more inventory slot{s}.")
MSG_INVESTIGATE_SMOKE = "This trap hasn't been smoked."
MSG_INVESTIGATE_BAIT = "This trap has been set without any bait."
MSG_NOTHING_INTERESTING = "Nothing interesting happens."
MSG_PIT_COLLAPSED = "The pitfall you have constructed has collapsed."
MSG_NEED_TEASING_FMT = "You need a teasing stick to tease the {name}."
MSG_SAME_PIT_FMT = ("The {name} won't jump the same pit twice in a "
                    "row.")
MSG_CAUGHT_PIT_FMT = "You've caught {article} {name}!"
