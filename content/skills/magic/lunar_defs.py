"""
content/skills/magic/lunar_defs.py — Lunar spellbook data.

Sitting M1: teleports.
Sitting M4: production spells — Bake Pie, Cure Plant, Humidify, Hunter
Kit, Superglass Make, Tan Leather, String Jewellery, Magic Imbue,
Fertile Soil, Plank Make, Recharge Dragonstone, Spin Flax, Geomancy,
Dream.

PURE DATA. Spell obj syms from rev-239 osrs-dumps (enum_1984 walk).

Destination tiles: RuneLite Skretzo/shortest-path
teleportation_spells.tsv (live-game-verified). Note the Lunar Home
Teleport lands in the Moonclan village (2113,3915 — same square block
as the Moonclan Teleport), not at Zenyte's 2086,3913 dock tile; the
tsv wins.

Cast fx (Zenyte LunarStructure, ids verified rev-239):
    seq 1816 (the lunar teleport cast — the dump labels it
    human_teleport_other_impact; every reference server uses 1816
    here and it is the live cast), spotanim 747 lunar_teleport_spotanim
    @ height 110.

The Defence-40 lunar gate (MagicSpell.hasDefenceRequirement) applies
to the M4/M5 spells, NOT to teleports — live-game teleports cast fine
at any Defence, so M1 does not carry the gate.

M4 fx verified against rev-239 osrs-dumps seq.sym / spotanim.sym /
synth.sym. Zenyte names (left) → dump names (right):
  4413 = lunar_human_magic_summon2     746 = quest_lunar_bakepie_spotanim
  4432 = quest_lunar_cure_plant        748 = quest_lunar_cure_plant_spot
  6294 = dream_player_humidify_spell  1061 = dream_humidify_spell_spotanim
  6303 = dream_player_hunter_box_spell 1074 = dream_hunter_spell_spotanim
  4412 = lunar_human_magic_summon1     729 = quest_lunar_magic_superglass
  722  = human_castbonestobananas      141 = bonestobananas_casting
  712  = human_castlowlvlalchemy       322 = lunar_tan_leather
  6298 = dream_player_make_plank_spell 1063 = dream_plank_make_spell_spotanim
  7118 = lunar_human_magic_geomancy   1285 = quest_lunar_spellbook_geomancy
  7627 = dream_spell_start             277 = troll_zeds (dream repeat gfx)
  7628 = dream_spell_end               730 = quest_lunar_spellbook_string_jewelery_spot_anim
  282  = lunar_enchant_dragonstone      724 = quest_lunar_spellbook_fertile_soil_spot_anim
"""

from api.config import refs
from content.skills.magic.magic_defs import BookFx, SpellTeleport

__all__ = [
    "FX", "HOME", "STUBS", "TELEPORTS",
    # M4 production fx
    "BAKE_PIE_ANIM", "BAKE_PIE_GFX", "BAKE_PIE_GFX_HEIGHT",
    "BAKE_PIE_CYCLE",
    "CURE_PLANT_ANIM", "CURE_PLANT_GFX", "CURE_PLANT_GFX_HEIGHT",
    "HUMIDIFY_ANIM", "HUMIDIFY_GFX", "HUMIDIFY_GFX_HEIGHT",
    "HUMIDIFY_SOUND", "HUMIDIFY_VESSELS",
    "HUNTER_KIT_ANIM", "HUNTER_KIT_GFX", "HUNTER_KIT_GFX_HEIGHT",
    "HUNTER_KIT_SOUND", "HUNTER_KIT_ID",
    "SUPERGLASS_ANIM", "SUPERGLASS_GFX", "SUPERGLASS_GFX_HEIGHT",
    "SUPERGLASS_SOUND",
    "TAN_LEATHER_ANIM", "TAN_LEATHER_GFX", "TAN_LEATHER_GFX_HEIGHT",
    "TAN_LEATHER_SOUND", "TAN_LEATHER_TABLE", "TAN_LEATHER_MAX",
    "STRING_JEWEL_ANIM", "STRING_JEWEL_GFX", "STRING_JEWEL_GFX_HEIGHT",
    "STRING_JEWEL_CYCLE", "STRING_JEWEL_TABLE",
    "MAGIC_IMBUE_ANIM", "MAGIC_IMBUE_GFX", "MAGIC_IMBUE_GFX_HEIGHT",
    "MAGIC_IMBUE_SOUND", "MAGIC_IMBUE_VARBIT", "MAGIC_IMBUE_TICKS",
    "FERTILE_SOIL_ANIM", "FERTILE_SOIL_GFX", "FERTILE_SOIL_GFX_HEIGHT",
    "PLANK_MAKE_ANIM", "PLANK_MAKE_GFX", "PLANK_MAKE_GFX_HEIGHT",
    "PLANK_MAKE_SOUND", "PLANK_MAKE_TABLE",
    "RECHARGE_DS_ANIM", "RECHARGE_DS_GFX", "RECHARGE_DS_GFX_HEIGHT",
    "RECHARGE_DS_SOUND", "RECHARGE_DS_TABLE",
    "SPIN_FLAX_ANIM", "SPIN_FLAX_GFX", "SPIN_FLAX_GFX_HEIGHT",
    "SPIN_FLAX_SOUND", "SPIN_FLAX_MAX",
    "GEOMANCY_ANIM", "GEOMANCY_GFX", "GEOMANCY_GFX_HEIGHT",
    "GEOMANCY_SOUND",
    "DREAM_SLEEP_ANIM", "DREAM_WAKE_ANIM", "DREAM_RENDER",
    "DREAM_GFX", "DREAM_GFX_CYCLE", "DREAM_HEAL_INTERVAL",
    # obj syms for registry lookups
    "LUNAR_PRODUCTION_SYMS",
]

# ══════════════════════════════════════════════════════════════════
# M1 — Teleports (unchanged from v1)
# ══════════════════════════════════════════════════════════════════

FX = BookFx(anim=1816, spotanim=747, spotanim_height=110, jump_delay=4)

# Lunar Home Teleport — no runes, 0 xp, 5-stage choreography.
HOME = SpellTeleport("01_lunar_home_tele", 2113, 3915)

TELEPORTS = (
    SpellTeleport("69_tele_moonclan", 2113, 3915),
    SpellTeleport("71_tele_zmialtar", 2468, 3246),        # Ourania
    SpellTeleport("72_tele_waterbirth", 2546, 3755),
    SpellTeleport("75_tele_barb_outpost", 2543, 3569),
    SpellTeleport("78_tele_port_khazard", 2636, 3167),
    SpellTeleport("85_tele_fish_guild", 2613, 3391),
    SpellTeleport("87_tele_catherby", 2801, 3449),
    SpellTeleport("89_tele_ghorrock", 2975, 3938),        # Ice Plateau
                                                          # (deep wildy)
)

# Tele Group casts need the target-accept prompt (OPPLAYERT sitting) —
# stubbed with a clean message until then.
_GROUP_MSG = ("Group teleports need the target-accept prompt before "
              "they can be cast.")

STUBS = (
    ("70_tele_moonclan_group", _GROUP_MSG),
    ("73_tele_waterbirth_group", _GROUP_MSG),
    ("76_tele_barb_outpost_group", _GROUP_MSG),
    ("79_tele_port_khazard_group", _GROUP_MSG),
    ("86_tele_fish_guild_group", _GROUP_MSG),
    ("88_tele_catherby_group", _GROUP_MSG),
    ("90_tele_ghorrock_group", _GROUP_MSG),
    ("lunar_minigame_teleport",
     "Minigame teleports aren't implemented on this server yet."),
)
# Teleport to Target (placeholder_caveorb4dot) is the SAME obj in all
# four book enums — its stub is registered once, from standard_defs.


# ══════════════════════════════════════════════════════════════════
# M4 — Lunar production spells
# ══════════════════════════════════════════════════════════════════

# Obj sym names for the 14 M4 spells — used by magic.py to resolve
# MagicSpell from the cache registry.  The enum_1984 walk maps some of
# these to reused obj entries (leather=1741, caveorb4dot=2529,
# watering_can_dummy=6797, 79_dream=11148).
LUNAR_PRODUCTION_SYMS = (
    "65_bake_pie",
    "66_cure_plant",
    "68_humidify",
    "71_hunter_kit",
    "77_superglass",
    "leather",               # Tan Leather — obj 1741
    "80_string_jewelry",
    "82_magic_imbue",
    "83_treat_soil",         # Fertile Soil — obj 9125
    "86_plank_make",
    "caveorb4dot",           # Recharge Dragonstone — obj 2529
    "76_spin_flax",
    "watering_can_dummy",    # Geomancy — obj 6797
    "79_dream",
)

# ── Bake Pie ──────────────────────────────────────────────────────
# Zenyte BakePie.java: anim 4413, gfx 746@h100, 4-tick cycle.
# Scans inventory for the highest-level pie the player can cook,
# converts raw → cooked, awards 60 magic + cooking xp per pie.
BAKE_PIE_ANIM = 4413            # lunar_human_magic_summon2
BAKE_PIE_GFX = 746              # quest_lunar_bakepie_spotanim
BAKE_PIE_GFX_HEIGHT = 100
BAKE_PIE_CYCLE = 3              # ticks per pie (Zenyte 4000ms ≈ 3t)

# Raw → cooked pie table.  BakePie always succeeds (never burns).
# Levels and xp from cooking_defs.py, IDs from rev-239 obj.sym.
# Ordered by level ascending — BakePie iterates until it finds a raw
# pie the player CAN cook (Zenyte scans highest-first; we scan
# lowest-first but convert ONE pie per tick, same result).
#   (raw_id, cooked_id, cooking_level, cooking_xp)
BAKE_PIE_TABLE = (
    (2321, 2325, 10, 78),      # redberry pie
    (2319, 2327, 20, 110),     # meat pie
    (7168, 7170, 29, 128),     # mud pie
    (2317, 2323, 30, 130),     # apple pie
    (7176, 7178, 34, 138),     # garden pie
    (7186, 7188, 47, 164),     # fish pie
    (19656, 19662, 52, 180),   # botanical pie
    (21684, 21690, 60, 200),   # mushroom pie
    (7196, 7198, 70, 210),     # admiral pie
    (22789, 22795, 73, 210),   # dragonfruit pie
    (7206, 7208, 85, 240),     # wild pie
    (7216, 7218, 95, 260),     # summer pie
)

# ── Cure Plant ────────────────────────────────────────────────────
# Zenyte CurePlant.java: anim 4432, gfx 748@h120. Spell-on-loc
# (farming patch). Requires farming system interaction.
# DEFERRED — farming patch loc_u handler + diseased state not wired yet.
CURE_PLANT_ANIM = 4432          # quest_lunar_cure_plant
CURE_PLANT_GFX = 748            # quest_lunar_cure_plant_spot
CURE_PLANT_GFX_HEIGHT = 120

# ── Humidify ──────────────────────────────────────────────────────
# Zenyte Humidify.java: anim 6294, gfx 1061@h72, sound 3614.
# Single cast converts ALL fillable vessels in inventory.
HUMIDIFY_ANIM = 6294            # dream_player_humidify_spell
HUMIDIFY_GFX = 1061             # dream_humidify_spell_spotanim
HUMIDIFY_GFX_HEIGHT = 72
HUMIDIFY_SOUND = 3614           # synth_3614

# {empty_id: filled_id}. All verified rev-239 dump.obj.
HUMIDIFY_VESSELS = {
    1925: 1929,     # bucket_empty → bucket_water
    6667: 6668,     # fishbowl_empty → fishbowl_water
    1935: 1937,     # jug_empty → jug_water
    229: 227,       # vial_empty → vial_water
    20800: 20801,   # raids_vial_empty → raids_vial_water
    # Watering cans 0-7 → 8
    5331: 5340, 5333: 5340, 5334: 5340, 5335: 5340,
    5336: 5340, 5337: 5340, 5338: 5340, 5339: 5340,
    # Waterskins 0-3 → 4
    1831: 1823, 1829: 1823, 1827: 1823, 1825: 1823,
    # Bowl
    1923: 1921,     # bowl_empty → bowl_water
    # Clay → soft clay
    434: 1761,      # clay → softclay
    # Saplings (filled plantpots)
    5358: 5370, 5359: 5371, 5360: 5372, 5361: 5373,
    5362: 5374, 5363: 5375,
    5480: 5496, 5481: 5497, 5482: 5498, 5483: 5499,
    5484: 5500, 5485: 5501, 5486: 5502, 5487: 5503,
    21469: 21477, 21471: 21480,
    22848: 22856, 22850: 22859, 22862: 22866,
}

# ── Hunter Kit ────────────────────────────────────────────────────
# Zenyte HunterKit.java: anim 6303, gfx 1074@h62, sound 3615.
# Spawns obj 11159 (dream_hunter_box) — one at a time.
HUNTER_KIT_ANIM = 6303          # dream_player_hunter_box_spell
HUNTER_KIT_GFX = 1074           # dream_hunter_spell_spotanim
HUNTER_KIT_GFX_HEIGHT = 62
HUNTER_KIT_SOUND = 3615         # synth_3615
HUNTER_KIT_ID = 11159           # dream_hunter_box

# ── Superglass Make ───────────────────────────────────────────────
# Zenyte SuperglassMake.java: anim 4413, gfx 729@h92, sound 2896.
# Pairs sand (1783) with soda ash/seaweed/giant seaweed/swamp weed,
# producing molten glass + a bonus glass roll.
SUPERGLASS_ANIM = 4413          # lunar_human_magic_summon2
SUPERGLASS_GFX = 729            # quest_lunar_magic_superglass
SUPERGLASS_GFX_HEIGHT = 92
SUPERGLASS_SOUND = 2896         # synth_2896

SUPERGLASS_SAND = 1783          # bucket_sand
SUPERGLASS_GLASS = 1775         # molten_glass
# Secondary ingredients:  (obj_id, sand_consumed_per, glass_base)
# Giant seaweed (21504) consumes 6 sand and yields 6 glass (+ bonus).
# Regular (soda_ash 1781, seaweed 401, swamp_weed 10978) consume 1 sand
# and yield 1 glass (+ bonus).
SUPERGLASS_SOURCES = (
    (21504, 6, 6),  # giant_seaweed
    (1781, 1, 1),   # soda_ash
    (401, 1, 1),    # seaweed
    (10978, 1, 1),  # dorgesh_swamp_weed
)

# ── Tan Leather ───────────────────────────────────────────────────
# Zenyte TanLeather.java: anim 712, gfx 322@h92, sound 2879.
# Converts up to 5 hides per cast.
TAN_LEATHER_ANIM = 712          # human_castlowlvlalchemy
TAN_LEATHER_GFX = 322           # lunar_tan_leather
TAN_LEATHER_GFX_HEIGHT = 92
TAN_LEATHER_SOUND = 2879        # synth_2879
TAN_LEATHER_MAX = 5             # hides per cast

# {raw_id: tanned_id}
TAN_LEATHER_TABLE = {
    # Cowhide has a soft/hard toggle (Zenyte Setting.HARD_LEATHER_TAN);
    # we default to soft leather for simplicity.
    1739: 1741,     # cow_hide → leather
    # Dragonhides
    1753: 1745,     # dragonhide_green → dragon_leather
    1751: 2505,     # dragonhide_blue  → dragon_leather_blue
    1749: 2507,     # dragonhide_red   → dragon_leather_red
    1747: 2509,     # dragonhide_black → dragon_leather_black
}

# ── String Jewellery ──────────────────────────────────────────────
# Zenyte StringJewellery.java: anim 4412, gfx 730@h100, repeating
# 4-tick cycle (Zenyte 4000ms).  One string per cycle per rune cast.
STRING_JEWEL_ANIM = 4412        # lunar_human_magic_summon1
STRING_JEWEL_GFX = 730          # quest_lunar_spellbook_string_jewelery
STRING_JEWEL_GFX_HEIGHT = 100
STRING_JEWEL_CYCLE = 4          # ticks per string (Zenyte processWithDelay=3 + start=1)

# {unstrung_id: strung_id}
STRING_JEWEL_TABLE = {
    1673: 1692,     # gold amulet
    1675: 1694,     # sapphire amulet
    1677: 1696,     # emerald amulet
    1679: 1698,     # ruby amulet
    1681: 1700,     # diamond amulet
    1683: 1702,     # dragonstone amulet
    6579: 6581,     # onyx amulet
    19501: 19541,   # zenyte amulet
    21099: 21108,   # opal amulet
    21102: 21111,   # jade amulet
    21105: 21114,   # topaz amulet
    4082: 4081,     # crystalshard_necklace
    1714: 1716,     # holy symbol (nostringstar → stringstar)
    1720: 1722,     # unholy symbol (nostringsnake → stringsnake)
}

# ── Magic Imbue ───────────────────────────────────────────────────
# Zenyte MagicImbue.java: anim 722, gfx 141@h92, sound 2888.
# Sets varbit 5438 (magic_imbue_active) for 20 ticks (12 seconds).
# While active, combination runes craft without a talisman.
MAGIC_IMBUE_ANIM = 722          # human_castbonestobananas
MAGIC_IMBUE_GFX = 141           # bonestobananas_casting
MAGIC_IMBUE_GFX_HEIGHT = 92
MAGIC_IMBUE_SOUND = 2888        # synth_2888
MAGIC_IMBUE_VARBIT = refs.varbits.magic_imbue_active       # magic_imbue_active
MAGIC_IMBUE_TICKS = 20          # Zenyte: schedule(20, MAGIC_IMBUE)

# ── Fertile Soil ──────────────────────────────────────────────────
# Zenyte FertileSoil.java: anim 4413, gfx 724@h80. Spell-on-loc
# (farming patch). Treats patch with supercompost (or ultracompost
# if player has volcanic ash). DEFERRED — farming loc_u handler.
FERTILE_SOIL_ANIM = 4413        # lunar_human_magic_summon2
FERTILE_SOIL_GFX = 724          # quest_lunar_spellbook_fertile_soil
FERTILE_SOIL_GFX_HEIGHT = 80

# ── Plank Make ────────────────────────────────────────────────────
# Zenyte PlankMake.java: anim 6298, gfx 1063@h60, sound 3617.
# Spell-on-item: converts logs → plank and deducts coins.
PLANK_MAKE_ANIM = 6298          # dream_player_make_plank_spell
PLANK_MAKE_GFX = 1063           # dream_plank_make_spell_spotanim
PLANK_MAKE_GFX_HEIGHT = 60
PLANK_MAKE_SOUND = 3617         # synth_3617

# (log_id, plank_id, coin_cost)
PLANK_MAKE_TABLE = {
    1511: (960, 70),        # logs → plank (woodplank)
    1521: (8778, 175),      # oak_logs → oak_plank
    6333: (8780, 350),      # teak_logs → teak_plank
    6332: (8782, 1050),     # mahogany_logs → mahogany_plank
}
PLANK_MAKE_COINS = 995          # coins obj id

# ── Recharge Dragonstone ──────────────────────────────────────────
# Zenyte RechargeDragonstone.java: anim 712, gfx 282@h92, sound 139.
# Recharges all dragonstone jewellery in inventory to full charges.
RECHARGE_DS_ANIM = 712          # human_castlowlvlalchemy
RECHARGE_DS_GFX = 282           # lunar_enchant_dragonstone
RECHARGE_DS_GFX_HEIGHT = 92
RECHARGE_DS_SOUND = 139         # synth_139

# {depleted_id: full_id}
RECHARGE_DS_TABLE = {
    # Amulet of glory  (0-3 → 4 charges)
    1704: 1712, 1706: 1712, 1708: 1712, 1710: 1712,
    # Trimmed glory  (0-3 → 4)
    10362: 10354, 10360: 10354, 10358: 10354, 10356: 10354,
    # Skills necklace  (0-3 → 4)
    11113: 11105, 11111: 11105, 11109: 11105, 11107: 11105,
    # Combat bracelet  (0-3 → 4)
    11126: 11118, 11124: 11118, 11122: 11118, 11120: 11118,
}

# ── Spin Flax ─────────────────────────────────────────────────────
# Zenyte SpinFlax.java: anim 4413, gfx 729@h92, sound 3615.
# Converts up to 5 flax → bow string per cast.
SPIN_FLAX_ANIM = 4413           # lunar_human_magic_summon2
SPIN_FLAX_GFX = 729             # quest_lunar_magic_superglass (shared)
SPIN_FLAX_GFX_HEIGHT = 92
SPIN_FLAX_SOUND = 3615          # synth_3615
SPIN_FLAX_MAX = 5               # flax per cast
SPIN_FLAX_FLAX = 1779           # flax
SPIN_FLAX_STRING = 1777         # bow_string

# ── Geomancy ──────────────────────────────────────────────────────
# Zenyte Geomancy.java: anim 7118, gfx 1285@h0 delay30, sound 2891.
# Opens the farming patch overview interface (179). The interface
# display logic is complex (farming state per-patch) — M4 casts the
# spell and stubs the interface with a message.
GEOMANCY_ANIM = 7118            # lunar_human_magic_geomancy
GEOMANCY_GFX = 1285             # quest_lunar_spellbook_geomancy
GEOMANCY_GFX_HEIGHT = 0
GEOMANCY_GFX_DELAY = 30
GEOMANCY_SOUND = 2891           # synth_2891

# ── Dream ─────────────────────────────────────────────────────────
# Zenyte Dream.java: sleep anim 7627, wake anim 7628, render 6296,
# gfx 277 (repeats every 3+1 ticks). Heals 1 HP every 34 ticks while
# sleeping. Wakes on movement or full HP.
DREAM_SLEEP_ANIM = 7627         # dream_spell_start
DREAM_WAKE_ANIM = 7628          # dream_spell_end
DREAM_RENDER = 6296             # render anim (lying down idle)
DREAM_GFX = 277                 # troll_zeds (zzz bubbles)
DREAM_GFX_CYCLE = 4             # ticks between gfx plays
DREAM_HEAL_INTERVAL = 34        # ticks between 1-HP heals

# ══════════════════════════════════════════════════════════════════
# M5 — Lunar targeted + utility spells
# ══════════════════════════════════════════════════════════════════

LUNAR_M5_SYMS = (
    "94_vengeance",
    "93_vengeance_other",
    "71_cure_me",
    "68_cure_other",
    "74_cure_group",
    "92_heal_other",
    "95_heal_group",
    "91_energy_transfer",
    "84_statboost_pot_share",
    "81_res_pot_share",
    "67_npc_contact",
    "66_monster_examine",
    "75_stat_spy",
    "96_spellbook_swap",
)

# ── Vengeance ─────────────────────────────────────────────────────
VENG_ANIM = 8316            # vengeance_spell_anim_nostalling
VENG_GFX = 725              # quest_lunar_spellbook_vengeance_spot_anim
VENG_GFX_HEIGHT = 92
VENG_SOUND = 2907
VENG_COOLDOWN_VARBIT = refs.varbits.vengeance_timelimit # vengeance_timelimit
VENG_COOLDOWN_TICKS = 50    # 30 seconds

# ── Vengeance Other ───────────────────────────────────────────────
VENG_OTHER_ANIM = 4411      # quest_lunar_pushing_magic_animation
VENG_OTHER_GFX = 726        # quest_lunar_spellbook_vengeance_other
VENG_OTHER_GFX_HEIGHT = 92
VENG_OTHER_SOUND = 2908

# ── Cure Me ───────────────────────────────────────────────────────
CURE_ME_ANIM = 4411
CURE_ME_GFX = 742           # quest_lunar_cure_me_spot
CURE_ME_GFX_HEIGHT = 92
CURE_ME_SOUND = 2884

# ── Cure Other ────────────────────────────────────────────────────
CURE_OTHER_ANIM = 4411
CURE_OTHER_GFX = 736        # quest_lunar_spellbook_energy_cure_spot_anim
CURE_OTHER_GFX_HEIGHT = 92
CURE_OTHER_CAST_SOUND = 2886
CURE_OTHER_AREA_SOUND = 2889

# ── Cure Group ────────────────────────────────────────────────────
CURE_GROUP_ANIM = 4411
CURE_GROUP_GFX = 736
CURE_GROUP_GFX_HEIGHT = 92
CURE_GROUP_CAST_SOUND = 2886
CURE_GROUP_AREA_SOUND = 2889

# ── Heal Other ────────────────────────────────────────────────────
HEAL_OTHER_ANIM = 4411
HEAL_OTHER_GFX = 736
HEAL_OTHER_GFX_HEIGHT = 92
HEAL_OTHER_PLAYER_SOUND = 2895
HEAL_OTHER_TARGET_SOUND = 2892

# ── Heal Group ────────────────────────────────────────────────────
HEAL_GROUP_ANIM = 4409      # quest_lunar_spell_cast_spell_on_group
HEAL_GROUP_GFX = 745        # quest_lunar_spellbook_heal_group
HEAL_GROUP_GFX_HEIGHT = 90
HEAL_GROUP_CAST_SOUND = 2894
HEAL_GROUP_TARGET_SOUND = 2892

# ── Energy Transfer ───────────────────────────────────────────────
ENERGY_TRANS_ANIM = 4411
ENERGY_TRANS_GFX = 734      # quest_lunar_spellbook_energy_exchange
ENERGY_TRANS_GFX_HEIGHT = 100

# ── Boost Potion Share ────────────────────────────────────────────
BOOST_SHARE_ANIM = 4413
BOOST_SHARE_GFX = 733       # quest_lunar_spellbook_cure_poison
BOOST_SHARE_GFX_HEIGHT = 92
BOOST_SHARE_PLAYER_SOUND = 2901
BOOST_SHARE_TARGET_SOUND = 2904

# ── Stat Restore Pot Share ────────────────────────────────────────
RESTORE_SHARE_ANIM = 4413
RESTORE_SHARE_GFX = 733
RESTORE_SHARE_GFX_HEIGHT = 92
RESTORE_SHARE_PLAYER_SOUND = 2899
RESTORE_SHARE_TARGET_SOUND = 2897

# ── NPC Contact ───────────────────────────────────────────────────
NPC_CONTACT_ANIM = 4413
NPC_CONTACT_GFX = 728       # quest_lunar_magic_flax_strim
NPC_CONTACT_GFX_HEIGHT = 92
NPC_CONTACT_SOUND = 3618

# ── Monster Examine ───────────────────────────────────────────────
MONSTER_EXAMINE_ANIM = 6293  # dream_player_monsterexam_statspy
MONSTER_EXAMINE_PLAYER_GFX = 1059
MONSTER_EXAMINE_PLAYER_GFX_HEIGHT = 32
MONSTER_EXAMINE_NPC_GFX = 736
MONSTER_EXAMINE_SOUND = 3620

# ── Stat Spy ──────────────────────────────────────────────────────
STAT_SPY_ANIM = 6293
STAT_SPY_PLAYER_GFX = 1060  # dream_spell_playerexam_statspy
STAT_SPY_PLAYER_GFX_HEIGHT = 32
STAT_SPY_TARGET_GFX = 736
STAT_SPY_TARGET_GFX_HEIGHT = 40
STAT_SPY_PLAYER_SOUND = 3621
STAT_SPY_TARGET_SOUND = 3620

# ── Spellbook Swap ────────────────────────────────────────────────
SPELLBOOK_SWAP_ANIM = 6299  # dream_player_spellbook_swap
SPELLBOOK_SWAP_GFX = 1062   # dream_spellbook_spotanim
SPELLBOOK_SWAP_GFX_HEIGHT = 10
SPELLBOOK_SWAP_VARBIT = refs.varbits.spellbook
SPELLBOOK_SWAP_DURATION = 200 # ticks (2 minutes)