"""
content/skills/prayer/ectofuntus_defs.py — Ectofuntus data tables.

Ported from OpenRune:
  content/skills/prayer/ectofuntus/BoneGrinding.java   Bonemeal enum
  EctoWorshipEvents.kt and EctofuntusBonemeal.kt for worship (revision 243)

Original grinding and location IDs from rev-239 osrs-dumps:
  loc.sym   16648 ahoy_ectofuntus, 16654 ahoy_grinder_loader,
            16655 ahoy_grinder_handle, 16656 ahoy_grinder_chute,
            17116-17119 pool locs, 16113/16114 trapdoor,
            16108/16109 stairs
  obj.sym   4255-22758 bonemeal pots, 4286 bucket_ectoplasm,
            1931 pot_empty, 1925 bucket_empty, 4278 ectotoken
  seq.sym   1648-1651 ahoy anims, 4471 slime filling
  npc.sym   2988 ahoy_disciple
"""

from dataclasses import dataclass

__all__ = [
    "BONEMEAL_BY_BONE", "BonemealDef", "WORSHIP_XP",
    "LOC_BIN", "LOC_ECTOFUNTUS", "LOC_GRINDER_HANDLE",
    "LOC_GRINDER_LOADER",
    "LOC_STAIRS_DOWN", "LOC_STAIRS_UP",
    "LOC_TRAPDOOR_CLOSED", "LOC_TRAPDOOR_OPEN",
    "NPC_GHOST_DISCIPLE",
    "OBJ_BUCKET_EMPTY", "OBJ_BUCKET_SLIME", "OBJ_ECTOTOKEN",
    "OBJ_POT_EMPTY",
    "POOL_LOCS",
    "SEQ_BONE_DUMP", "SEQ_BONE_GRIND", "SEQ_BONEMEAL_COLLECT",
    "SEQ_ECTO_PRAY", "SEQ_SLIME_FILL",
    "STAIR_DESTINATIONS",
]


# ── locs ───────────────────────────────────────────────────────────
LOC_ECTOFUNTUS = 16648       # ahoy_ectofuntus, op1=Worship
LOC_GRINDER_LOADER = 16654   # ahoy_grinder_loader (item-on-loc only)
LOC_GRINDER_HANDLE = 16655   # ahoy_grinder_handle, op1=Wind op2=Status
LOC_BIN = 16656              # ahoy_grinder_chute, op1=Empty

POOL_LOCS = frozenset({
    17116,   # ahoy_gloopbubbles
    17117,   # ahoy_gloopbubbles_large
    17118,   # ahoy_gloopbubbles_larger
    17119,   # ahoy_new_green_floor
})

LOC_TRAPDOOR_CLOSED = 16113  # ahoy_trapdoor, op1=Open
LOC_TRAPDOOR_OPEN = 16114    # ahoy_trapdoor_open, op1=Climb-down op2=Close
LOC_STAIRS_UP = 16108        # ahoy_cavern_stairs, op1=Climb-up
LOC_STAIRS_DOWN = 16109      # ahoy_cavern_stairs_top, op1=Climb-down

# Staircase destinations: (loc_id, current_level) → (x, z, level)
# From OpenRune EctofuntusStaircase.java — the Ectofuntus basement
# is built across multiple map planes, connected by these teleports.
STAIR_DESTINATIONS = {
    (LOC_STAIRS_DOWN, 3): (3688, 9888, 2),
    (LOC_STAIRS_DOWN, 2): (3675, 9888, 1),
    (LOC_STAIRS_DOWN, 1): (3683, 9888, 0),
    (LOC_STAIRS_UP, 0):   (3687, 9888, 1),
    (LOC_STAIRS_UP, 1):   (3671, 9888, 2),
    (LOC_STAIRS_UP, 2):   (3692, 9888, 3),
}

# ── NPCs ───────────────────────────────────────────────────────────
NPC_GHOST_DISCIPLE = 2988    # ahoy_disciple, op1=Talk-to

# ── objs ───────────────────────────────────────────────────────────
OBJ_POT_EMPTY = 1931         # pot_empty
OBJ_BUCKET_EMPTY = 1925      # bucket_empty
OBJ_BUCKET_SLIME = 4286      # bucket_ectoplasm
OBJ_ECTOTOKEN = 4278         # ectotoken

# ── anims ──────────────────────────────────────────────────────────
SEQ_BONE_GRIND = 1648        # ahoy_bone_grind (crank handle)
SEQ_BONE_DUMP = 1649         # ahoy_bone_dump (load bones)
SEQ_BONEMEAL_COLLECT = 1650  # ahoy_fillbucket_bonedust (collect)
SEQ_ECTO_PRAY = 1651         # ahoy_prayer (worship)
SEQ_SLIME_FILL = 4471        # quest_ahoy_human_filling_bucket

# EctoWorshipEvents uses the first held output in EctofuntusBonemeal order.
# Several bones share a pot. Each pot has one worship reward, independent of burial XP.
WORSHIP_XP = {
    30975: 12,   # Alan
    4255: 18,    # bones
    4256: 21,    # bat
    4257: 60,    # big, long or curved
    4258: 18,    # burnt
    4259: 64,    # burnt jogre
    4271: 60,    # jogre
    4852: 90,    # zogre
    4260: 120,   # babydragon or wyrmling
    4261: 288,   # dragon
    4262: 18,    # wolf
    4267: 20,    # monkey
    4263: 20,    # small ninja monkey
    4264: 18,    # medium ninja monkey
    4265: 72,    # gorilla
    4266: 80,    # bearded gorilla
    4269: 18,    # large zombie monkey
    4270: 12,    # skeleton
    6728: 500,   # dagannoth
    6810: 288,   # wyvern
    11922: 340,  # lava dragon
    4853: 336,   # fayrg
    4854: 384,   # raurg
    4855: 560,   # ourg
    5615: 100,   # shaikahan
    22116: 600,  # superior dragon
    31335: 400,  # frost dragon
    22754: 200,  # wyrm or strykewyrm
    22756: 320,  # drake
    22758: 440,  # hydra
}

# ── bonemeal table ─────────────────────────────────────────────────
# Maps bone obj_id → bonemeal pot obj_id.
# From OpenRune BoneGrinding.Bonemeal enum; every pair verified
# against rev-239 obj.sym.


@dataclass(frozen=True)
class BonemealDef:
    bone_id: int        # input bone obj_id
    bonemeal_id: int    # output bonemeal pot obj_id
    name: str           # display name for messages


BONEMEAL_TABLE = (
    BonemealDef(526,   4255, "bones"),              # pot_bonemeal
    BonemealDef(530,   4256, "bat bones"),           # pot_bonemeal_bat
    BonemealDef(532,   4257, "big bones"),           # pot_bonemeal_big
    BonemealDef(528,   4258, "burnt bones"),          # pot_bonemeal_burnt
    BonemealDef(3127,  4259, "burnt jogre bones"),   # pot_bonemeal_burnt_jogre
    BonemealDef(534,   4260, "babydragon bones"),    # pot_bonemeal_babydragon
    BonemealDef(536,   4261, "dragon bones"),        # pot_bonemeal_dragon
    BonemealDef(2859,  4262, "wolf bones"),          # pot_bonemeal_wolf
    BonemealDef(3183,  4267, "monkey bones"),        # pot_bonemeal_normal_monkey
    BonemealDef(3125,  4271, "jogre bones"),         # pot_bonemeal_jogre
    BonemealDef(4812,  4852, "zogre bones"),         # pot_bonemeal_zogre
    BonemealDef(4830,  4853, "fayrg bones"),         # pot_bonemeal_ancestral_fayg
    BonemealDef(4832,  4854, "raurg bones"),         # pot_bonemeal_ancestral_raurg
    BonemealDef(4834,  4855, "ourg bones"),          # pot_bonemeal_ancestral_ourg
    BonemealDef(3123,  5615, "shaikahan bones"),     # pot_bonemeal_beast
    BonemealDef(6729,  6728, "dagannoth bones"),     # pot_bonemeal_dagannoth
    BonemealDef(6812,  6810, "wyvern bones"),        # pot_bonemeal_wyvern
    BonemealDef(11943, 11922, "lava dragon bones"),  # pot_bonemeal_lavadragon
    BonemealDef(22124, 22116, "superior dragon bones"),  # pot_bonemeal_dragon_superior
    BonemealDef(22780, 22754, "wyrm bones"),         # pot_bonemeal_wyrm
    BonemealDef(22783, 22756, "drake bones"),        # pot_bonemeal_drake
    BonemealDef(22786, 22758, "hydra bones"),        # pot_bonemeal_hydra
)

BONEMEAL_BY_BONE = {d.bone_id: d for d in BONEMEAL_TABLE}
