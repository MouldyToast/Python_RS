"""
content/skills/smithing/smithing_defs.py — Smithing data.

EVERY id here is a sym name resolved (and therefore validated) at
startup. Product LEVEL, BARS-REQUIRED and QUANTITY-PRODUCED are NOT
written down at all — they are read from the rev-239 cache enums the
client itself renders from (see smithing.py), so they cannot drift
from what the interface shows:

    enum_846  obj → smithing level   (188 entries; level 0 == 1)
    enum_845  obj → bars required
    enum_844  obj → quantity made    ("Smith set" items: nails ×15,
                                      dart tips ×10, arrowtips ×15,
                                      knives ×5, bolts ×10,
                                      javelin tips ×5)

THE PRODUCT GRID below is extracted from the client's own renderer,
script/[proc,smithing_setup].cs2 (rev-239 osrs-dumps) — one case per
bar, one ~smithing_item call per component. Machine-extracted and
validated: all syms exist in symbols/obj.sym and all have entries in
enums 845/846. Rev-specific quirks preserved verbatim:
    steel nails       -> sym `nails` (not nails_steel)
    adamant warhammer -> sym `adamnt_warhammer` (cache typo)
    bronze wire       -> `bronzecraftwire`
    iron spit         -> `spit_iron`
    adamant/rune javelin heads sit on other_1 (32), mithril's on
    other_3 (33) with the grapple tip on other_1 — the live layout.

INTERFACE 312 CHILDREN (symbols/component.sym):
    3 make_1  4 make_5  5 make_10  6 make_x  7 make_all  8 make_some
    9 dagger        10 sword         11 scimitar     12 longsword
    13 2h           14 axe           15 mace         16 warhammer
    17 battleaxe    18 claws         19 chainbody    20 platelegs
    21 plateskirt   22 platebody     23 nails        24 medhelm
    25 fullhelm     26 squareshield  27 kiteshield   28 other_2
    29 darttips     30 arrowheads    31 knives       32 other_1
    33 other_3      34 bolts         35 limbs        36 other_4
    37 other_5      38 other_6

DEFERRED (framework correctness over cosmetic completeness):
  * Sailing keel parts (other_4) and steel chain (other_5) — gated on
    ~sailing_unlocked client-side; sailing content is out of scope.
  * Lovakite/Shayzien (bar type 7) — needs the Lovakengj-only furnace
    (28563, the one Smelt-on-op1 loc) plus a smithing+crafting dual
    gate; niche quest-region content.
  * Blurite — quest content (The Knight's Sword); the rev-239
    interface does not even list it (enum_1253 is 1..7 with no
    blurite), the live game routes it through a dialogue.
  * Ring of forging CHARGE consumption (breaks after 140 in live) —
    the ring's 100%-iron effect IS implemented, the 140-use breakage
    is not (would want obj_charges wiring).
  * Smiths' Uniform speed bonus, Varrock armour double-bar at the
    Edgeville furnace, coal bag — the items/systems don't exist here
    yet.
  * Spacebar-to-repeat highlight (varbits 13894/13895 in
    blast_furnace_5) — cosmetic.

SMELTING VALUES: levels/xp are the canonical live values; Zenyte's
SmeltableBar and OpenRune's smithing table agree on every row.
Anims/sounds: anvil seq 898 human_smithing + synth 3771 (OpenRune
AnvilSmithingScript/GodSwordScript); furnace seq 899 human_furnace
(rev-239 seq.sym — supersedes Zenyte's stale 3243) + synth 2725
(OpenRune gamevals synth.rscm `furnace=2725`, matching Zenyte).
"""

from api.config import refs

__all__ = [
    "ANVILS", "FURNACES", "BAR_ORDER", "SMITH_XP", "GRID",
    "SMELTABLE", "GOLD_XP_WITH_GAUNTLETS", "HAMMERS",
    "RING_OF_FORGING", "GOLDSMITH_GAUNTLETS",
    "SMITHING_IFACE", "QUANTITY_VARP", "VARBIT_SMITHING_BAR_TYPE",
    "SEQ_SMITH", "SEQ_SMELT", "SEQ_PICKUP", "SYNTH_SMITH", "SYNTH_SMELT",
    "ENUM_QTY", "ENUM_BARS", "ENUM_LEVEL",
    "AMMO_MOULD", "DOUBLE_AMMO_MOULD", "CANNONBALL",
    "CANNONBALL_LEVEL", "CANNONBALL_XP",
    "CANNONBALL_QTY", "CANNONBALL_DOUBLE_QTY", "CANNONBALL_CYCLE",
]

# ── interface / var wiring ─────────────────────────────────────
SMITHING_IFACE = refs.interfaces.smithing            # interface.sym: smithing
QUANTITY_VARP = refs.varps.makexcrafting            # varp.sym: makexcrafting — shared with
                                # the generic skillmain interface; the
                                # client reads/writes it whole
VARBIT_SMITHING_BAR_TYPE = refs.varbits.smithing_bar_type  # varbit.sym — varp 210 `smithbars`
                                 # bits 0..2. Varp 210 hosts ~10 OTHER
                                 # varbits in rev-239: NEVER send the
                                 # raw varp (the 2024 reference did —
                                 # stale for this rev).

ENUM_LEVEL = 846
ENUM_BARS = 845
ENUM_QTY = 844

SEQ_SMITH = 898                 # seq.sym: human_smithing
SEQ_SMELT = 899                 # seq.sym: human_furnace
SEQ_PICKUP = 827                # seq.sym: human_pickupfloor
SYNTH_SMITH = 3771              # OpenRune AnvilSmithingScript
SYNTH_SMELT = 2725              # OpenRune synth.rscm + Zenyte agree

HAMMERS = ("hammer", "imcando_hammer", "imcando_hammer_offhand")
RING_OF_FORGING = "ring_of_forging"
GOLDSMITH_GAUNTLETS = "gauntlets_of_goldsmithing"

# ── anvil / furnace locs ───────────────────────────────────────
# rev-239 dump.loc: 19 locs carry op1=Smith. Registered: the
# general-purpose anvils. Left out (quest/minigame variants — they
# land in the ::skillgaps worklist by design, which is the intended
# discovery path): elemental_workshop_workbench, ds2_ac_forge_anvil,
# sw_anvil, camdozaal_anvil (barronite, its own system),
# pvpa_fake_anvil, chasm_anvil, amenity_anvil_built.
ANVILS = (
    "dorics_anvil",                 # 2032
    "anvil",                        # 2098 — the generic world anvil
    "viking_anvil",                 # 4307
    "dwarf_keldagrim_anvil",        # 6151
    "dorgesh_blacksmith_anvil",     # 22726
    "brut_anvil",                   # 25350
    "lovakengj_anvil",              # 28564 (normal bars — the SHAYZIEN
                                    # work needs the special furnace,
                                    # not this anvil)
    "ds2_guild_blacksmith_anvil",   # 31624
    "darkm_anvil",                  # 39243
    "lumbridge_anvil",              # 39621
    "cam_torum_anvil",              # 51502
    "sangvesti_anvil",              # 61860
)

# Furnaces carry Smelt on op2 (op1 is unset on every standard furnace;
# the one op1=Smelt loc is 28563 lovakengj_furnace_large_01, the
# lovakite-only furnace — deferred with Shayzien). Left out:
# furnace_upass, iznot_clay_forge, zqfurnace_lit,
# lovaquest_tower_furnace_lit, bcs_furnace_lit (quest areas),
# furnace_lassar01_default01_shadow (shadow realm), cof_furnace,
# barracuda_furnace, grimstone_furnace, deepfin_furnace,
# amenity_furnace_built (newer content, unverified areas).
FURNACES = (
    "furnace",                      # 2031 — the generic world furnace
    "viking_furnace",               # 4305
    "dwarf_keldagrim_furnace",      # 6190
    "enakh_new_furnace_lit",        # 11011 (Nardah)
    "tzhaar_forge",                 # 11979
    "fairy_furnace",                # 12101 (Zanaris)
    "swan_furnace",                 # 12656
    "burgh_furnace_fired",          # 12810
    "varrock_diary_furnace",        # 16470 (Edgeville)
    "ahoy_new_furnace",             # 16658 (Port Phasmatys)
    "fai_falador_furnace",          # 24010
    "wilderness_resource_furnace",  # 26301
    "lovakengj_furnace_01",         # 28566 (normal smelting)
    "brimstone_furnace",            # 34343 (Mount Karuulm)
    "prif_furnace",                 # 36556
    "darkm_furnace",                # 39242
    "furnace_lassar01_default01",   # 48172
    "furnace3",                     # 50699
    "cam_torum_furnace",            # 51510
)

# ── bar types (enum_1253 mirror, index → bar sym) ──────────────
# Index IS the varbit 3216 value. 7 = lovakite_bar, deferred.
BAR_ORDER = {
    1: "bronze_bar",
    2: "iron_bar",
    3: "steel_bar",
    4: "mithril_bar",
    5: "adamantite_bar",
    6: "runite_bar",
}

# Smithing xp PER BAR CONSUMED (product xp = bars_required × this).
SMITH_XP = {
    "bronze_bar": 12.5,
    "iron_bar": 25.0,
    "steel_bar": 37.5,
    "mithril_bar": 50.0,
    "adamantite_bar": 62.5,
    "runite_bar": 75.0,
}

# ── the anvil product grid — {bar_sym: {child_id: product_sym}} ─
_STD = {         # the 19 slots every metal shares, bronze syms shown
    9: "dagger", 10: "sword", 11: "scimitar", 12: "longsword",
    13: "2h_sword", 14: "axe", 15: "mace", 16: "warhammer",
    17: "battleaxe", 18: "claws", 19: "chainbody", 20: "platelegs",
    21: "plateskirt", 22: "platebody", 24: "med_helm",
    25: "full_helm", 26: "sq_shield", 27: "kiteshield",
}


def _metal(prefix):
    """The shared 18 weapon/armour slots for one metal prefix."""
    return {child: f"{prefix}_{role}" for child, role in _STD.items()}


GRID = {
    "bronze_bar": {
        **_metal("bronze"),
        23: "nails_bronze",
        29: "bronze_dart_tip",
        30: "bronze_arrowheads",
        31: "bronze_knife",
        32: "bronzecraftwire",
        33: "bronze_javelin_head",
        34: "xbows_crossbow_bolts_bronze_unfeathered",
        35: "xbows_crossbow_limbs_bronze",
    },
    "iron_bar": {
        **_metal("iron"),
        23: "nails_iron",
        28: "oil_lantern_frame",
        29: "iron_dart_tip",
        30: "iron_arrowheads",
        31: "iron_knife",
        32: "spit_iron",
        33: "iron_javelin_head",
        34: "xbows_crossbow_bolts_iron_unfeathered",
        35: "xbows_crossbow_limbs_iron",
    },
    "steel_bar": {
        **_metal("steel"),
        23: "nails",
        28: "bullseye_lantern_nolens",
        29: "steel_dart_tip",
        30: "steel_arrowheads",
        31: "steel_knife",
        32: "studs",
        33: "steel_javelin_head",
        34: "xbows_crossbow_bolts_steel_unfeathered",
        35: "xbows_crossbow_limbs_steel",
    },
    "mithril_bar": {
        **_metal("mithril"),
        23: "nails_mithril",
        29: "mithril_dart_tip",
        30: "mithril_arrowheads",
        31: "mithril_knife",
        32: "xbows_grapple_tip_mithril",
        33: "mithril_javelin_head",
        34: "xbows_crossbow_bolts_mithril_unfeathered",
        35: "xbows_crossbow_limbs_mithril",
    },
    "adamantite_bar": {
        **_metal("adamant"),
        16: "adamnt_warhammer",     # cache typo, verbatim
        23: "nails_adamant",
        29: "adamant_dart_tip",
        30: "adamant_arrowheads",
        31: "adamant_knife",
        32: "adamant_javelin_head",     # javelin on other_1 here
        34: "xbows_crossbow_bolts_adamantite_unfeathered",
        35: "xbows_crossbow_limbs_adamantite",
    },
    "runite_bar": {
        **_metal("rune"),
        23: "nails_rune",
        29: "rune_dart_tip",
        30: "rune_arrowheads",
        31: "rune_knife",
        32: "rune_javelin_head",        # javelin on other_1 here too
        34: "xbows_crossbow_bolts_runite_unfeathered",
        35: "xbows_crossbow_limbs_runite",
    },
}

# ── smelting — (bar_sym, level, xp, ((material_sym, count), …)) ─
# Iron is the special row: 50% success bare, 100% with a worn ring of
# forging; failure still consumes the ore. Gold pays
# GOLD_XP_WITH_GAUNTLETS instead of its base xp with the goldsmith
# gauntlets worn (22.5 + 33.7 — the live bonus).
SMELTABLE = (
    ("bronze_bar",     1,  6.25, (("copper_ore", 1), ("tin_ore", 1))),
    ("iron_bar",      15, 12.5,  (("iron_ore", 1),)),
    ("silver_bar",    20, 13.67, (("silver_ore", 1),)),
    ("steel_bar",     30, 17.5,  (("iron_ore", 1), ("coal", 2))),
    ("gold_bar",      40, 22.5,  (("gold_ore", 1),)),
    ("mithril_bar",   50, 30.0,  (("mithril_ore", 1), ("coal", 4))),
    ("adamantite_bar", 70, 37.5, (("adamantite_ore", 1), ("coal", 6))),
    ("runite_bar",    85, 50.0,  (("runite_ore", 1), ("coal", 8))),
)

GOLD_XP_WITH_GAUNTLETS = 56.2

# ── cannonball smithing (furnace, ammo mould) ─────────────────
# 1 steel bar → 4 cannonballs (8 with double ammo mould).
# Requires ammo mould in inventory (not consumed).
# obj.sym verified: mcannonball (2), ammo_mould (4),
# double_ammo_mould (27012).
AMMO_MOULD = "ammo_mould"
DOUBLE_AMMO_MOULD = "double_ammo_mould"
CANNONBALL = "mcannonball"
CANNONBALL_LEVEL = 35
CANNONBALL_XP = 25.6
CANNONBALL_QTY = 4
CANNONBALL_DOUBLE_QTY = 8
CANNONBALL_CYCLE = 8            # ticks per make (vs 5 for bar smelting)
