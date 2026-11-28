"""
toa_scaling.py — ToA foundation layer: static data + pure formulas.

Zero-dependency layer (no imports from our server codebase).
Everything above (lifecycle, death, barriers) imports from here.

Source: NR TOANPC.java, TOARaidParty.java, TOARaidArea.java,
        EncounterType.java, TOAPathType.java,
        toa_foundation_map_v1.md §§ 1-21.

Verified against NR rev-239 source on 2026-07-23.
"""

import math
import random


# ======================================================================
# 1. Encounter stages
# ======================================================================

class EncounterStage:
    """Room lifecycle states.  Every room starts NOT_STARTED.

    NOT_STARTED → STARTED:   first player crosses barrier / uses crystal
    STARTED     → COMPLETED: completeRoom() (boss death / puzzle clear)
    STARTED     → NOT_STARTED: resetRoom() (all players wiped)
    """
    NOT_STARTED = 0
    STARTED     = 1
    COMPLETED   = 2


# ======================================================================
# 2. Challenge area bounds
# ======================================================================
#
# Rectangular regions defining the active fight zone per encounter.
# Coords are source-region static (same space as ROOMS enter coords).
# insideChallengeArea() checks player coords against these.
#
# Source: EncounterType.java enum args (minChallengeLocation,
#         maxChallengeLocation) + CRONDIS_BOSS exclusion override.
# Cross-ref: toa_foundation_map_v1.md § 9.

CHALLENGE_BOUNDS = {
    "crondis":  {"min": (3923, 5250), "max": (3949, 5311)},
    "zebak":    {"min": (3904, 5387), "max": (3962, 5429),
                 "exclusions": [
                     # East corridor alcove
                     {"min": (3957, 5404), "max": (3960, 5414)},
                     # Passage between alcove and arena
                     {"min": (3952, 5406), "max": (3957, 5410)},
                 ]},
    "scabaras": {"min": (3533, 5268), "max": (3574, 5292)},
    "kephri":   {"min": (3543, 5400), "max": (3559, 5416)},
    "het":      {"min": (3670, 5267), "max": (3690, 5293)},
    "akkha":    {"min": (3670, 5395), "max": (3691, 5419), "level": 1},
    "apmeken":  {"min": (3797, 5267), "max": (3819, 5293)},
    "baba":     {"min": (3796, 5399), "max": (3823, 5418)},
    "wardens1": {"min": (3792, 5137), "max": (3825, 5171), "level": 1},
    "wardens2": {"min": (3924, 5151), "max": (3947, 5166), "level": 1},
}


def inside_challenge_area(room_key, x, z, level=0):
    """Check if (x, z, level) is inside the room's challenge rectangle,
    respecting exclusion zones (Zebak corridors).

    Returns False for rooms without defined bounds (nexus, tomb).
    Coords must be in source-region static space (pre-instance-offset).

    Source: EncounterType.insideChallengeArea() +
            CRONDIS_BOSS override.
    """
    bounds = CHALLENGE_BOUNDS.get(room_key)
    if bounds is None:
        return False

    # Level gate (akkha, wardens are on level 1)
    required_level = bounds.get("level", 0)
    if required_level != level:
        return False

    bmin = bounds["min"]
    bmax = bounds["max"]

    # Basic rectangle
    if not (bmin[0] <= x <= bmax[0] and bmin[1] <= z <= bmax[1]):
        return False

    # Exclusion zones
    for excl in bounds.get("exclusions", []):
        emin, emax = excl["min"], excl["max"]
        if emin[0] <= x <= emax[0] and emin[1] <= z <= emax[1]:
            return False

    return True


# ======================================================================
# 3. Challenge spawn locations + randomization
# ======================================================================
#
# challengeSpawnLocation: where the teleport crystal places the
# player, and the base coord for death-respawn teleportation.
#
# NOT the same as ROOMS.enter (which is the build-area anchor for
# the instance system).  These are gameplay spawn coords.
#
# Source: EncounterType.java constructor args (challengeSpawnLocation,
#         xRandomize, yRandomize).

CHALLENGE_SPAWNS = {
    "crondis":  (3943, 5280, 0),
    "zebak":    (3941, 5408, 0),
    "scabaras": (3575, 5280, 0),
    "kephri":   (3544, 5408, 0),
    "het":      (3667, 5280, 0),
    "akkha":    (3689, 5408, 1),
    "apmeken":  (3814, 5280, 0),
    "baba":     (3800, 5408, 0),
    "wardens1": (3808, 5166, 1),
    "wardens2": (3936, 5157, 1),
    "tomb":     (3680, 5170, 0),
}

# Spawn tile randomization — death respawn adds random offset.
# (max_dx, max_dz): actual offset is random(0, max_d*).
# Source: EncounterType constructor (xRandomize, yRandomize).
SPAWN_RANDOMIZATION = {
    "crondis":  (0, 2),
    "zebak":    (0, 2),
    "scabaras": (0, 2),
    "kephri":   (0, 2),
    "het":      (0, 2),
    "akkha":    (0, 2),
    "apmeken":  (0, 2),
    "baba":     (0, 2),
    "wardens1": (2, 0),
    "wardens2": (2, 0),
    "nexus":    (2, 0),
}

# General entry spawn randomization — where the nexus door drops you.
# Uses the same EncounterType (xRandomize, yRandomize) but off the
# entry spawnTile, not challengeSpawnLocation.
# Source: EncounterType.getRandomizedSpawnTile().
ENTRY_SPAWNS = {
    "nexus":    (3550, 5161, 0),
    "crondis":  (3954, 5279, 0),
    "zebak":    (3958, 5407, 0),
    "scabaras": (3522, 5279, 0),
    "kephri":   (3535, 5408, 0),
    "het":      (3698, 5279, 0),
    "akkha":    (3698, 5406, 1),
    "apmeken":  (3792, 5279, 0),
    "baba":     (3790, 5407, 0),
    "wardens1": (3807, 5176, 1),
    "wardens2": (3935, 5168, 1),
    "tomb":     (3680, 5170, 0),
}

ENTRY_RANDOMIZATION = {
    "nexus":    (2, 0),
    "crondis":  (0, 2),
    "zebak":    (0, 2),
    "scabaras": (0, 2),
    "kephri":   (0, 2),
    "het":      (0, 2),
    "akkha":    (0, 2),
    "apmeken":  (0, 2),
    "baba":     (0, 2),
    "wardens1": (2, 0),
    "wardens2": (2, 0),
    "tomb":     (0, 0),
}


def randomized_spawn(room_key):
    """Death-respawn location: challengeSpawn + random offset.

    Returns (x, z, level).
    Source: TOARaidArea.sendDeath() → getRandomizedSpawnTile().
    """
    base = CHALLENGE_SPAWNS.get(room_key)
    if base is None:
        return None
    dx_max, dz_max = SPAWN_RANDOMIZATION.get(room_key, (0, 0))
    dx = random.randint(0, dx_max) if dx_max > 0 else 0
    dz = random.randint(0, dz_max) if dz_max > 0 else 0
    return (base[0] + dx, base[1] + dz, base[2])


def randomized_entry(room_key):
    """Room-entry location: entrySpawn + random offset.

    Where the nexus door / room transition places the player.
    Returns (x, z, level).
    Source: EncounterType.getRandomizedSpawnTile().
    """
    base = ENTRY_SPAWNS.get(room_key)
    if base is None:
        return None
    dx_max, dz_max = ENTRY_RANDOMIZATION.get(room_key, (0, 0))
    dx = random.randint(0, dx_max) if dx_max > 0 else 0
    dz = random.randint(0, dz_max) if dz_max > 0 else 0
    return (base[0] + dx, base[1] + dz, base[2])


# Outside location — where the player goes on logout/failure/leave.
# Source: TOAManager.OUTSIDE_LOCATION + getRandomizedOutsideLocation().
OUTSIDE_LOCATION = (3358, 9113, 0)

def randomized_outside():
    """Randomized overworld exit: (3358+rand(0,2), 9113+rand(0,1), 0).
    Source: TOAManager.getRandomizedOutsideLocation().
    """
    return (3358 + random.randint(0, 2), 9113 + random.randint(0, 1), 0)


# ======================================================================
# 4. Osmumten teleport NPC
# ======================================================================
#
# Spawned by spawnTeleportNPC() after boss death.  Players use this
# NPC to leave the boss room and return to the nexus.
#
# Source: EncounterType.npcLocation, TOARaidArea.spawnTeleportNPC().

OSMUMTEN_NPC_ID = 11689

OSMUMTEN_LOCATIONS = {
    "zebak":    (3928, 5408),
    "kephri":   (3558, 5408),
    "akkha":    (3673, 5407),
    "baba":     (3817, 5408),
    "wardens1": (3808, 5158),
    # wardens2 has no Osmumten — goes to reward room.
    # Reward room npcLocation = (3680, 5143) but that's the
    # chest, not Osmumten.
}


def osmumten_facing(room_key):
    """Facing direction for the Osmumten NPC.

    EAST if challengeSpawn.x > npcLocation.x, else WEST.
    Source: TOARaidArea.spawnTeleportNPC().
    """
    spawn = CHALLENGE_SPAWNS.get(room_key)
    npc_loc = OSMUMTEN_LOCATIONS.get(room_key)
    if spawn is None or npc_loc is None:
        return 1  # EAST fallback
    return 1 if spawn[0] > npc_loc[0] else 3   # 1=EAST, 3=WEST


# ======================================================================
# 5. Music tracks + jingles
# ======================================================================
#
# Source: EncounterType.soundTrack field.

ENCOUNTER_MUSIC = {
    "nexus":    "Beneath Cursed Sands",
    "crondis":  "Test of Resourcefulness",
    "zebak":    "Jaws of Gluttony",
    "scabaras": "Test of Isolation",
    "kephri":   "A Mother's Curse",
    "het":      "Test of Strength",
    "akkha":    "Sands of Time",
    "apmeken":  "Test of Companionship",
    "baba":     "Ape-ex Predator",
    "wardens1": "Amascut's Promise",
    "wardens2": "Amascut's Promise",
    "tomb":     "Laid to Rest",
}

# Source: TOARaidArea.completeRoom(), resetRoom(),
#         spawnTeleportNPC(), checkRoomReset().
JINGLE_PUZZLE_COMPLETE = 295
JINGLE_BOSS_KILL       = 296
JINGLE_WIPE            = 90


# ======================================================================
# 6. Ghost player
# ======================================================================

# Source: TOARaidArea.turnIntoDeadGhost() → GHOST_PLAYER_NPC_ID.
# Players transformed to this NPC ID appear as ghosts to others.
GHOST_PLAYER_NPC_ID = 11695

# Source: TOARaidArea.handleBarrier() + handleTeleportCrystal().
# GFX + sound played on teleport crystal use.
TELEPORT_GFX   = 409
TELEPORT_SOUND = 198


# ======================================================================
# 7. Path system
# ======================================================================
#
# Four paths, each: puzzle → boss.  Path completion order affects
# boss level scaling via WALK_THE_PATH family.
#
# Source: TOAPathType.java, toa_foundation_map_v1.md § 13.

class TOAPath:
    APMEKEN  = 0
    SCABARAS = 1
    HET      = 2
    CRONDIS  = 3
    COUNT    = 4

PATH_NAMES = {
    TOAPath.APMEKEN:  "Apmeken",
    TOAPath.SCABARAS: "Scabaras",
    TOAPath.HET:      "Het",
    TOAPath.CRONDIS:  "Crondis",
}

# Nexus door entrances — where each path door stands in the nexus.
# Source: TOAPathType.entranceLocation.
PATH_ENTRANCES = {
    TOAPath.APMEKEN:  (3562, 5146),
    TOAPath.SCABARAS: (3559, 5155),
    TOAPath.HET:      (3539, 5146),
    TOAPath.CRONDIS:  (3541, 5155),
}

# Nexus return spawns — where you land in the nexus after completing
# a path (facing the next door).
# Source: TOAPathType(spawnTile, xRand, yRand, faceDirection).
PATH_RETURN_SPAWNS = {
    TOAPath.APMEKEN:  {"spawn": (3561, 5146), "dx": 0, "dz": 2, "face": 3},   # WEST
    TOAPath.SCABARAS: {"spawn": (3558, 5154), "dx": 0, "dz": 0, "face": 6},   # SW
    TOAPath.HET:      {"spawn": (3541, 5146), "dx": 0, "dz": 2, "face": 1},   # EAST
    TOAPath.CRONDIS:  {"spawn": (3544, 5154), "dx": 0, "dz": 0, "face": 4},   # SE
}

# Path index → puzzle room key
PATH_TO_PUZZLE = {
    TOAPath.APMEKEN:  "apmeken",
    TOAPath.SCABARAS: "scabaras",
    TOAPath.HET:      "het",
    TOAPath.CRONDIS:  "crondis",
}

# Path index → boss room key
PATH_TO_BOSS = {
    TOAPath.APMEKEN:  "baba",
    TOAPath.SCABARAS: "kephri",
    TOAPath.HET:      "akkha",
    TOAPath.CRONDIS:  "zebak",
}

# Room key → path index (both puzzle and boss rooms)
ROOM_TO_PATH = {}
for _idx in range(TOAPath.COUNT):
    ROOM_TO_PATH[PATH_TO_PUZZLE[_idx]] = _idx
    ROOM_TO_PATH[PATH_TO_BOSS[_idx]] = _idx


# ======================================================================
# 8. Room classification
# ======================================================================

PUZZLE_ROOMS = frozenset({"crondis", "scabaras", "het", "apmeken"})
BOSS_ROOMS   = frozenset({"zebak", "kephri", "akkha", "baba",
                           "wardens1", "wardens2"})

# The final encounter — triggers setCompletion() on completeRoom().
FINAL_ENCOUNTER = "wardens2"


def is_puzzle(room_key):
    return room_key in PUZZLE_ROOMS


def is_boss(room_key):
    return room_key in BOSS_ROOMS


# ======================================================================
# 9. NPC stat scaling
# ======================================================================
#
# Every ToA boss NPC uses these formulas.  The factors are computed
# once at spawn time and stored on the NPC instance.
#
# Source: TOANPC.java constructor + setMaxHealth().
# Cross-ref: toa_foundation_map_v1.md § 10.

def compute_scaling_factors(raid_level, boss_level=0):
    """Compute ToA NPC scaling factors.

    Args:
        raid_level: sum of active invocation level modifiers (0-600+).
        boss_level: per-path boss level (0 = no path invocations active,
                    increased by WALK_THE_PATH family + completion
                    order).

    Returns:
        (raid_factor, level_factor, damage_factor, accuracy_factor)

    Source: TOANPC.java lines 36-39.
    """
    level_factor = (0.08 + (boss_level - 1) * 0.05) \
                   if boss_level > 0 else 0.0
    raid_factor = 1.0 + (raid_level / 5.0) * 0.02
    damage_factor = min(2.5, raid_factor + level_factor)
    accuracy_factor = raid_factor
    return raid_factor, level_factor, damage_factor, accuracy_factor


def scale_defence(base_defence, raid_factor):
    """Scale NPC defence stat by raid factor.

    Source: TOANPC.java line 40.
    """
    return math.floor(base_defence * raid_factor)


def scale_hp(base_hp, raid_factor, level_factor, team_size):
    """Scale NPC hitpoints for team size + raid level + boss level.

    team_size is locked at room start (originalPlayers.size()),
    NOT the current player count.

    Source: TOANPC.setMaxHealth() lines 46-48.
    """
    team_size_factor = 1.0 + (team_size - 1) * 0.9
    hp_factor = raid_factor * team_size_factor * (1.0 + level_factor)
    return math.floor(base_hp * hp_factor)


def scale_combat_level(base_combat_level, raid_factor,
                        level_factor, team_size):
    """Compute display combat level for a scaled NPC.

    Source: TOANPC.setMaxHealth() line 51.
    """
    team_size_factor = 1.0 + (team_size - 1) * 0.9
    hp_factor = raid_factor * team_size_factor * (1.0 + level_factor)
    return math.floor(
        base_combat_level * (1.0 + max(0, hp_factor - 1.0) / 4))


def get_max_hit(base, damage_factor):
    """Flat scaled damage for specials, push damage, poison, bleeds.

    Always hits.  Not used for normal melee/range/magic rolls.
    Source: TOANPC.getMaxHit() lines 78-80.
    """
    return math.floor(base * damage_factor)


def get_party_damage_multiplier(raid_level):
    """Party-level multiplier.  Used for blood spell damage scaling.

    Source: TOARaidParty.getDamageMultiplier() lines 201-203.
    """
    return min(1.0 + raid_level * 0.004, 2.5)


def compute_attack_speed(base_speed, boss_level, last_phase=False):
    """Dynamic NPC attack speed.

    Boss level reduces attack speed (faster attacks).
    Last phase reduces further (much faster).

    Used by Zebak; other bosses may have different speed logic.

    Source: Zebak.java constructor + last phase block.

    Args:
        base_speed: base attack rate in ticks (Zebak = 7).
        boss_level: per-path boss level (0+).
        last_phase: True if boss is in final enrage phase.

    Returns:
        attack speed in ticks (lower = faster, min 2).
    """
    speed = base_speed - min(2, boss_level // 2)
    if last_phase:
        speed = max(2, speed - 3)
    return max(2, speed)


# ======================================================================
# 10. Point scoring + death penalty
# ======================================================================
#
# Damage → points via per-boss multiplier.  Death subtracts points.
#
# Source: TOARaidArea.hit() lines 405-410,
#         TOARaidArea.sendDeath() line 518.
# Cross-ref: toa_foundation_map_v1.md §§ 11, 7a.

# Point multiplier per boss (from NPC encounter files).
# Multiply by capped damage to get points earned per hit.
# Point multiplier per boss NPC.
# Multiply by capped damage to get points earned per hit.
# Source: each boss NPC's getPointMultiplier() override.
POINT_MULTIPLIERS = {
    "zebak":            1.5,
    "kephri":           1.0,    # NR value — verify against wiki
    "baba":             2.0,    # Jagex official blog, NOT NR's 0.0 (NR bug)
    "baboon_puzzle":    1.2,    # Jagex official blog
    "akkha":            1.0,    # NR value — verify against wiki
    "wardens_obelisk":  1.5,
    "wardens_static":   2.0,
    "wardens_flying":   2.5,
    "wardens_moving":   2.0,
    "wardens_core":     0.0,    # Jagex official blog — cores give NO points
}


def compute_hit_points(damage, npc_remaining_hp, point_multiplier):
    """Points earned from a single hit on a ToA NPC.

    Damage is capped at remaining HP (overkill doesn't award points).
    Returns (capped_damage, points_earned).

    Source: TOARaidArea.hit() lines 406-409.
    """
    capped = min(damage, npc_remaining_hp)
    points = math.floor(capped * point_multiplier)
    return capped, points


# NPC lifecycle flags — all TOANPC subclasses share these.
# Room modules should apply these when spawning ToA boss NPCs.
# Source: TOANPC.java overrides.
#
# isCycleHealable = False   — no natural HP regen between ticks
# setRespawnTask = no-op    — bosses don't respawn automatically
# preserveStatsOnTransformation = True — transmog keeps scaled HP/stats
# processNPC: if target is ghost player → clear target
#
# These are documentation constants, not executable code — room
# modules enforce them via NPC spawn flags.
TOA_NPC_NO_REGEN = True
TOA_NPC_NO_RESPAWN = True
TOA_NPC_PRESERVE_STATS_ON_TRANSMOG = True


def death_point_penalty(current_points):
    """New point total after a death.

    penalty = max(1000, floor(points × 0.2))
    Source: TOARaidArea.sendDeath() line 518.
    """
    penalty = max(1000, math.floor(current_points * 0.2))
    return max(0, current_points - penalty)


# ======================================================================
# 11. Invocation queries
# ======================================================================
#
# Thin helpers that read invocation bitfields directly, avoiding
# circular imports with toa_party.py.  Bit values are param_1159
# from the struct cache — stable across revisions.
#
# Source: TOAPartySettings.isActive() + getBitMapIndex().
# Bit positions verified against toa_party.INVOCATIONS table.

def _inv_active(invocations, bit):
    """Check if the invocation with the given bit index is active.

    invocations: [int, int, int] bitfield array (same format as
                 toa_party.ToaParty.invocations).
    bit: param_1159 value from the struct (1-based, 1-46+).

    Source: TOAPartySettings.isActive() line 74 +
            getBitMapIndex() line 81.
    """
    field = 2 if bit > 61 else (1 if bit > 30 else 0)
    return (invocations[field] & (1 << (bit % 31))) != 0


# Foundation invocation bit indices (param_1159 from toa_party table).
# These are the ones that affect the shared infrastructure, not
# individual boss mechanics.
#
# Attempt limit (exclusive group 3)
BIT_TRY_AGAIN     = 1
BIT_PERSISTENCE   = 2
BIT_SOFTCORE      = 3
BIT_HARDCORE      = 4

# Time limit (exclusive group 4)
BIT_WALK_FOR_IT   = 5
BIT_JOG_FOR_IT    = 6
BIT_RUN_FOR_IT    = 7
BIT_SPRINT_FOR_IT = 8

# Path level (group 6 + group 9)
BIT_WALK_THE_PATH = 12
BIT_PATHSEEKER    = 13
BIT_PATHFINDER    = 14
BIT_PATHMASTER    = 15

# Restrictions
BIT_QUIET_PRAYERS   = 16
BIT_DEADLY_PRAYERS  = 17
BIT_ON_A_DIET       = 18
BIT_DEHYDRATION     = 19
BIT_OVERLY_DRAINING = 20

# Boss-specific invocation bit indices.
# These are checked by individual room modules, but defined here
# so all bit constants live in one place.
# Source: InvocationType.java struct IDs → param_1159 indices.

# Kephri
BIT_LIVELY_LARVAE   = 21    # InvocationType.LIVELY_LARVAE (437)
BIT_MORE_OVERLORDS  = 22    # InvocationType.MORE_OVERLORDS (438)
BIT_BLOWING_MUD     = 23    # InvocationType.BLOWING_MUD (439)
BIT_MEDIC           = 24    # InvocationType.MEDIC (440)

# Ba-Ba / Apmeken
BIT_AERIAL_ASSAULT  = 25    # InvocationType.AERIAL_ASSAULT (441)

# Zebak / Crondis
BIT_NOT_JUST_A_HEAD = 26    # InvocationType.NOT_JUST_A_HEAD (442)
BIT_ARTERIAL_SPRAY  = 28    # InvocationType.ARTERIAL_SPRAY (444)
BIT_BLOOD_THINNERS  = 29    # InvocationType.BLOOD_THINNERS (445)
BIT_UPSET_STOMACH   = 31    # InvocationType.UPSET_STOMACH (447) — note: crosses into bitmap[1]

# Akkha / Het
BIT_DOUBLE_TROUBLE  = 32    # InvocationType.DOUBLE_TROUBLE (448)
BIT_KEEP_BACK       = 33    # InvocationType.KEEP_BACK (449)
BIT_STAY_VIGILANT   = 34    # InvocationType.STAY_VIGILANT (542)
BIT_FEELING_SPECIAL = 35    # InvocationType.FEELING_SPECIAL (543)

# Ba-Ba additional
BIT_MIND_THE_GAP       = 36    # InvocationType.MIND_THE_GAP (603)
BIT_JUNGLE_JAPES       = 37    # InvocationType.JUNGLE_JAPES (949)
BIT_SHAKING_THINGS_UP  = 38    # InvocationType.SHAKING_THINGS_UP (1275)
BIT_BOULDERDASH        = 39    # InvocationType.BOULDERDASH (1276)

# General modifiers
BIT_ANCIENT_HASTE   = 40    # InvocationType.ANCIENT_HASTE (1278)
BIT_ACCELERATION    = 41    # InvocationType.ACCELERATION (1688)
BIT_PENETRATION     = 42    # InvocationType.PENETRATION (2874)
BIT_OVERCLOCKED     = 43    # InvocationType.OVERCLOCKED (2933)
BIT_OVERCLOCKED_2   = 44    # InvocationType.OVERCLOCKED_2 (2934)
BIT_INSANITY        = 45    # InvocationType.INSANITY (2971)
BIT_GOTTA_HAVE_FAITH = 46   # InvocationType.GOTTA_HAVE_FAITH (752)


def get_permitted_deaths(invocations):
    """Permitted team wipe count from invocations.

    Returns -1 = unlimited (default, no attempt invocation active).
    Source: TOARaidParty constructor lines 65-73.
    """
    if _inv_active(invocations, BIT_TRY_AGAIN):   return 10
    if _inv_active(invocations, BIT_PERSISTENCE):  return 5
    if _inv_active(invocations, BIT_SOFTCORE):     return 3
    if _inv_active(invocations, BIT_HARDCORE):     return 1
    return -1


def get_time_limit_minutes(invocations):
    """Time limit in minutes from invocations.

    Returns -1 = no limit (default).
    Source: TOARaidParty constructor lines 56-63.
    """
    if _inv_active(invocations, BIT_WALK_FOR_IT):   return 40
    if _inv_active(invocations, BIT_JOG_FOR_IT):    return 35
    if _inv_active(invocations, BIT_RUN_FOR_IT):    return 30
    if _inv_active(invocations, BIT_SPRINT_FOR_IT): return 25
    return -1


def get_time_penalty(invocations):
    """Raid level penalty if time limit exceeded.

    Subtracted from raid level at completion.
    Source: TOARaidParty.setCompletion() lines 172-179.
    """
    if _inv_active(invocations, BIT_WALK_FOR_IT):   return 10
    if _inv_active(invocations, BIT_JOG_FOR_IT):    return 15
    if _inv_active(invocations, BIT_RUN_FOR_IT):    return 20
    if _inv_active(invocations, BIT_SPRINT_FOR_IT): return 25
    return 0


def is_on_a_diet(invocations):
    """ON_A_DIET active → cannot eat food in the raid."""
    return _inv_active(invocations, BIT_ON_A_DIET)


def is_dehydration(invocations):
    """DEHYDRATION active → cannot drink HP-restoring potions."""
    return _inv_active(invocations, BIT_DEHYDRATION)


def is_overly_draining(invocations):
    """OVERLY_DRAINING active → prayer drain modifier."""
    return _inv_active(invocations, BIT_OVERLY_DRAINING)


def is_quiet_prayers(invocations):
    """QUIET_PRAYERS active → prayer drain modifier."""
    return _inv_active(invocations, BIT_QUIET_PRAYERS)


def is_deadly_prayers(invocations):
    """DEADLY_PRAYERS active → wrong prayer = damage."""
    return _inv_active(invocations, BIT_DEADLY_PRAYERS)


# ======================================================================
# 12. Timing helpers
# ======================================================================
#
# Source: TOARaidArea.formatTime().

TICKS_PER_SECOND = 1000 // 600          # ~1.667, but integer: 1
SECONDS_PER_TICK = 0.6

def ticks_to_seconds(ticks):
    """Convert game ticks to real seconds."""
    return ticks * SECONDS_PER_TICK

def ticks_to_minutes(ticks):
    """Convert game ticks to real minutes."""
    return ticks * SECONDS_PER_TICK / 60.0

def minutes_to_ticks(minutes):
    """Convert real minutes to game ticks."""
    return int(minutes * 60 / SECONDS_PER_TICK)


def format_time(ticks):
    """Format tick count as M:SS or H:MM:SS string.

    Source: TOARaidArea.formatTime() lines 374-393.
    """
    if ticks < 0:
        return "0:00"
    total_seconds = ticks * SECONDS_PER_TICK
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = int(total_seconds % 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


# ======================================================================
# 13. Raid mode determination
# ======================================================================
#
# Source: TOAPartySettings.getMode() lines 87-94.

def get_raid_mode(raid_level):
    """Raid mode string from raid level.

    ≥300 = Expert, ≥150 = Normal, else Entry.
    """
    if raid_level >= 300:
        return "Expert"
    if raid_level >= 150:
        return "Normal"
    return "Entry"


# ======================================================================
# 14. Completion scoring
# ======================================================================
#
# Source: TOARaidParty.setCompletion() lines 167-186.

def compute_completion(raid_level, total_time_ticks, time_limit_minutes,
                        invocations):
    """Compute final raid level and time-challenge result at
    raid completion.

    Args:
        raid_level: current raid level (sum of invocation modifiers).
        total_time_ticks: elapsed ticks since raid start.
        time_limit_minutes: from get_time_limit_minutes(), -1 = none.
        invocations: [int, int, int] bitfield array.

    Returns:
        (completed_raid_level, failed_time_challenge)
    """
    completed = raid_level
    failed = False
    if time_limit_minutes != -1:
        limit_ticks = minutes_to_ticks(time_limit_minutes)
        if total_time_ticks > limit_ticks:
            penalty = get_time_penalty(invocations)
            completed = raid_level - penalty
            failed = (penalty > 0)
    return completed, failed


# ======================================================================
# 15. Area properties
# ======================================================================
#
# Source: TOARaidArea class-level overrides,
#         toa_foundation_map_v1.md § 20.

# All ToA rooms are multi-combat.
TOA_IS_MULTIWAY = True

# Cannot place cannons / traps: "You can't do this right now."
TOA_CAN_LAY = False

# Dropped item visibility rules:
# Untradeable: visible 0 ticks (instant disappear), invisible 300 ticks.
# Tradeable: default behavior (-1 = server default).
TOA_UNTRADEABLE_VISIBLE_TICKS   = 0
TOA_UNTRADEABLE_INVISIBLE_TICKS = 300
TOA_TRADEABLE_VISIBLE_TICKS     = -1
TOA_TRADEABLE_INVISIBLE_TICKS   = -1

# Chunk coordinates — source region chunks for instance copying.
# Cross-reference with ROOMS dict in toa_instance.py to ensure
# region IDs map to the same source data.
# Source: EncounterType.java constructor (chunkX, chunkY).
ENCOUNTER_CHUNKS = {
    "nexus":    (440, 640),
    "crondis":  (488, 656),
    "zebak":    (488, 672),
    "scabaras": (440, 656),
    "kephri":   (440, 672),
    "het":      (456, 656),
    "akkha":    (456, 672),
    "apmeken":  (472, 656),
    "baba":     (472, 672),
    "wardens1": (472, 640),
    "wardens2": (488, 640),
    "tomb":     (456, 640),
}

# Block incoming hits grace periods (ticks).
GRACE_ROOM_COMPLETE = 3
GRACE_ROOM_LEAVE    = 5

# View distance — set on room entry, reset on leave.
# Boss arenas are large (Zebak is size 9 + 20-tile arena).
# Extended view ensures the whole fight is visible.
# Source: TOARaidArea.enter() + leave().
VIEW_DISTANCE_ARENA  = 104   # Player.SCENE_DIAMETER — extended view
VIEW_DISTANCE_NORMAL = 52    # Player.SMALL_VIEWPORT_RADIUS — default

# Honey locust consolation on room reset (if not on_a_diet and
# not raid failure).
CONSOLATION_ITEM    = 27288     # Honey locust
CONSOLATION_MIN     = 4
CONSOLATION_MAX     = 6
