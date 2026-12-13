"""
content/skills/magic/standard_defs.py — standard spellbook data
(Sittings M1–M3: teleports, jewellery/bolt enchantments, superheat,
bones-to, telegrab, teleother, charge orbs, Charge).

PURE DATA. Spell obj syms from rev-239 osrs-dumps (enum_1982 walk +
the enum_5280→5281→5285 jewellery sublist chain). Levels / rune costs
/ components / cast xp for every CACHE spell come off the cache via
MagicSpellRegistry and are never duplicated here; only the bolt
enchantments carry their own level/runes/xp, because rev-239 has no
per-bolt spell objs (the book holds one Utility button, obj sym
50_slayer_dart — a repurposed slot, like the Kourend/Civitas quirks).

Destination tiles: RuneLite Skretzo/shortest-path
teleportation_spells.tsv (live-game-verified), cross-checked against
Zenyte SpellbookTeleport.java. One divergence resolved in Zenyte's
favour: the shortest-path row lists the Watchtower destination on
plane 0, but the spell verifiably lands on TOP of the tower (wiki +
Zenyte 2549,3114,2) — the tsv plane is a pathing-graph simplification.

Enchantment tables ported from Zenyte JewelleryEnchantment.java /
BoltEnchantment.java with every id machine-converted to its rev-239
sym (zero misses). Zenyte bugs fixed in the port:
    * ONYX_BOLT level 4 → 87 (typo; onyx jewellery tier level).
    * Onyx bolt xp 8.7 → 9.7/bolt: bolt xp mirrors the gem's
      jewellery-tier xp (sapphire 17.5, emerald 37, ruby 59, diamond
      67, dragonstone 78, onyx 97 — the castxp overlay confirms the
      jewellery side), so Zenyte's 8.7 and truncated 1.7 are typos.
    * Topaz-amulet gfx 114 → 115 (every other Lvl-3 item uses 115).
    * Superheat fail-splash gfx 339 is roving_mossgiant_impact in
      rev-239 — the correct failed-spell splash is the engine's
      SPOT_FAILEDSPELL_IMPACT (85); magic.py uses that instead.

Cast fx verified against rev-239 (symbols/seq.sym, spotanim.sym):
    seq 712 human_castlowlvlalchemy   (ring enchant — Jagex reuses it)
    seq 719/720/721 human_enchantamuletlvl1/2/3
    seq 722 human_castbonestobananas  spot 141 bonestobananas_casting
    seq 723 human_casttelegrab        (superheat shares the reach anim)
    seq 4462 human_xbow_enchant_arrowtip
    spot 114/115/116 enchant_amulet_lvl1/2/3, 452 enchant_amulet2_lvl6
    spot 238 enchant_ring, 148 superheatitem_casting,
    spot 759 xbows_enchanting_tips_spot
No cast sounds ship with M2 — neither Zenyte nor OpenRune carries
grounded synth ids for these spells (masterplan polish note).

enum_1809 (skillmulti verb table, rev-239 config/dump.enum):
    19 = "Enchant" — the bolt picker's chatbox verb.
"""

from dataclasses import dataclass
from typing import Optional, Tuple

from api.config import refs
from content.skills.magic.magic_defs import BookFx, SpellTeleport

__all__ = [
    "CHARGE_ANIM", "CHARGE_DELAY", "CHARGE_DURATION", "CHARGE_GFX",
    "CHARGE_GFX_HEIGHT", "CHARGE_MSG", "CHARGE_ORBS", "CHARGE_RECAST",
    "CHARGE_RECAST_MSG", "CHARGE_SYM", "ChargeOrb", "MODE_CHARGE",
    "ORB_ANIM", "ORB_CYCLE", "ORB_MENU_TITLE", "ORB_NO_ORB_MSG",
    "ORB_NOTHING_MSG", "ORB_UNPOWERED_SYM", "TELEGRAB",
    "TELEOTHER", "TeleotherSpell", "Telegrab",
    "BOLT_ENCHANTS", "BOLT_ANIM", "BOLT_GFX", "BOLT_CYCLE",
    "BOLT_MENU_TITLE", "BOLT_MSG", "BOLT_NO_BOLTS_MSG", "BOLT_SET_SIZE",
    "BONES_TO", "BONES", "BONES_ANIM", "BONES_GFX", "BONES_DELAY",
    "BONES_NONE_MSG", "BoltEnchant", "BonesSpell", "ENCHANT_DELAY",
    "ENCHANT_TIERS", "EnchantTier", "FX", "GFX_HEIGHT", "HOME",
    "MODE_ENCHANT", "RING_ANIM", "RING_GFX", "STUBS",
    "SUPERHEAT_ANIM", "SUPERHEAT_COAL_MSG", "SUPERHEAT_GFX",
    "SUPERHEAT_GFX_HEIGHT", "SUPERHEAT_NOT_ORE_MSG", "SUPERHEAT_SYM",
    "TELEPORTS", "UI_BACK_COMPONENT", "UI_JEWELLERY_SYM",
]

FX = BookFx(anim=714, spotanim=111, spotanim_height=92,
            jump_delay=4, end_anim=715)

# Lumbridge Home Teleport — no runes, 0 xp (cache), 5-stage choreography.
HOME = SpellTeleport("48_home_teleport", 3221, 3218)

TELEPORTS = (
    SpellTeleport("25_varrock_teleport", 3213, 3424,
                  alt=(3165, 3479, 0)),                  # GE (medium diary)
    SpellTeleport("31_lumbridge_teleport", 3221, 3218),
    SpellTeleport("37_falador_teleport", 2964, 3378),
    SpellTeleport("45_camelot_teleport", 2757, 3479,
                  alt=(2726, 3487, 0)),                  # Seers' (hard diary)
    SpellTeleport("cert_deadman_level99_lamp",           # Kourend Castle —
                  1641, 3673),                           # cache name is wrong,
                                                         # params are Kourend's
    SpellTeleport("51_ardougne_teleport", 2662, 3305),
    SpellTeleport("placeholder_blighted_sack_snare",     # Civitas illa Fortis
                  1681, 3136),                           # (same cache quirk)
    SpellTeleport("58_watchtower_teleport", 2549, 3114, level=2,
                  alt=(2584, 3097, 0)),                  # Yanille (hard diary)
    SpellTeleport("61_trollheim_teleport", 2890, 3679),
    SpellTeleport("64_ape_atoll_teleport", 2797, 2798, level=1,
                  consume_sym="banana",
                  consume_msg="You need a banana to cast this spell."),
)

# Book entries that get a clean message instead of silence. Teleother
# ×3 and Teleport to Target are OPPLAYERT-cursor spells — clicking the
# book icon only arms the cursor client-side for the first two, but
# Teleport to Target does fire op1, so it gets a stub here.
STUBS = (
    ("67_house_teleport",
     "You need a player-owned house to use this spell, and "
     "construction isn't implemented on this server yet."),
    ("minigame_teleport",
     "Minigame teleports aren't implemented on this server yet."),
    ("56_teleport_boat_to_me",
     "Boat teleports need boat-location support before they can be cast."),
    ("67_teleport_me_to_boat",
     "Boat teleports need boat-location support before they can be cast."),
    ("placeholder_caveorb4dot",                          # Teleport to Target —
     "You have no target to teleport to."),             # the SAME obj sits in
)                                                        # all four book enums;
                                                         # this one stub covers
                                                         # every book.


# ════════════════════════════════════════════════════════════════════
# Sitting M2 — jewellery enchantments (sublist spells)
# ════════════════════════════════════════════════════════════════════
# The rev-239 book shows one "Jewellery Enchantments" button
# (placeholder_blighted_sack_wave, param_1883=1) that switches the
# spellbook to sublist 1 CLIENT-SIDE; the individual tier spells live
# in enum_5285 and reach the server as ordinary IF_BUTTONT casts on
# their own components (magic_spellbook:enchant_1 … enchant_7). Their
# levels/runes/cast-xp are cache truth via the registry (needs the
# M2 sublist patch); this table only maps base → product per tier
# plus the presentation split.
#
# fx by jewellery kind (Zenyte JewelleryEnchantment, ids verified):
#   ring     → seq 712 + spot 238 (every tier)
#   neck     → tier seq (719/720/721) + tier spot (114/115/116/452)
#   bracelet → tier seq, no spotanim

@dataclass(frozen=True)
class EnchantTier:
    """One Lvl-N Enchant spell.

    sym        spell obj sym (registry key — sublist-loaded).
    neck_anim  seq for necklaces/amulets/bracelets at this tier.
    neck_gfx   spotanim for necklaces/amulets (bracelets play none).
    wrong_gems gem phrase for the wrong-item message.
    items      (base_sym, product_sym, kind) — kind ∈ ring/neck/bracelet.
    """
    sym: str
    neck_anim: int
    neck_gfx: int
    wrong_gems: str
    items: Tuple[Tuple[str, str, str], ...]


RING_ANIM = 712       # human_castlowlvlalchemy — shared by ring enchants
RING_GFX = 238        # enchant_ring
GFX_HEIGHT = 92
ENCHANT_DELAY = 3     # ticks of action_delay per cast (Zenyte 2000 ms)

ENCHANT_TIERS = (
    EnchantTier("07_enchant_amulet_lvl1", 719, 114, "sapphire or opal", (
        ("sapphire_ring", "ring_of_recoil", "ring"),
        ("sapphire_necklace", "necklace_of_minigames_8", "neck"),
        ("jewl_sapphire_bracelet_dummy", "jewl_bracelet_of_clay", "bracelet"),
        ("strung_sapphire_amulet", "amulet_of_magic", "neck"),
        ("opal_ring", "ring_of_pursuit", "ring"),
        ("opal_necklace", "dodgy_necklace", "neck"),
        ("opal_bracelet", "expeditious_bracelet", "bracelet"),
        ("strung_opal_amulet", "amulet_of_bounty", "neck"),
    )),
    EnchantTier("27_enchant_amulet_lvl2", 719, 114, "emerald or jade", (
        ("emerald_ring", "ring_of_dueling_8", "ring"),
        ("emerald_necklace", "magic_emerald_necklace", "neck"),
        ("jewl_emerald_bracelet", "jewl_castlewars_bracelet3", "bracelet"),
        ("strung_emerald_amulet", "amulet_of_defence", "neck"),
        ("magic_strung_emerald_amulet", "nature_amulet", "neck"),
        ("jade_ring", "ring_of_returning_5", "ring"),
        ("jade_necklace", "necklace_of_passage_5", "neck"),
        ("jade_bracelet", "flamtaer_bracelet", "bracelet"),
        ("strung_jade_amulet", "amulet_of_chemistry", "neck"),
    )),
    EnchantTier("49_enchant_amulet_lvl3", 720, 115, "ruby or topaz", (
        ("ruby_ring", "ring_of_forging", "ring"),
        ("ruby_necklace", "necklace_of_digsite_5", "neck"),   # museum unlock
        ("jewl_ruby_bracelet", "jewl_bracelet_of_innoculation", "bracelet"),
        ("strung_ruby_amulet", "amulet_of_strength", "neck"),
        ("topaz_ring", "vampyre_ring", "ring"),               # Efaritay's aid
        ("topaz_necklace", "necklace_of_faith", "neck"),
        ("topaz_bracelet", "bracelet_of_slaughter", "bracelet"),
        ("strung_topaz_amulet", "burning_amulet_5", "neck"),
    )),
    EnchantTier("57_enchant_amulet_lvl4", 720, 115, "diamond", (
        ("diamond_ring", "ring_of_life", "ring"),
        ("diamond_necklace", "jewl_necklace_of_phoenix", "neck"),
        ("jewl_diamond_bracelet", "jewl_runerunning_bracelet_5", "bracelet"),
        ("strung_diamond_amulet", "amulet_of_power", "neck"),
    )),
    EnchantTier("68_enchant_amulet_lvl5", 721, 116, "dragonstone", (
        ("dragonstone_ring", "ring_of_wealth", "ring"),
        ("dragonstone_necklace", "jewl_necklace_of_skills_4", "neck"),
        ("jewl_dragonstone_bracelet", "jewl_bracelet_of_combat_4",
         "bracelet"),
        ("strung_dragonstone_amulet", "amulet_of_glory_4", "neck"),
    )),
    EnchantTier("87_enchant_amulet_lvl6", 721, 452, "onyx", (
        ("onyx_ring", "enchanted_onyx_ring", "ring"),
        ("onyx_necklace", "jewl_beserker_necklace", "neck"),
        ("jewl_onyx_bracelet", "jewl_bracelet_regen", "bracelet"),
        ("strung_onyx_amulet", "enchanted_onyx_amulet", "neck"),
    )),
    EnchantTier("93_enchant_amulet_lvl7", 721, 452, "zenyte", (
        ("zenyte_ring", "zenyte_ring_enchanted", "ring"),
        ("zenyte_necklace", "zenyte_necklace_enchanted", "neck"),
        ("zenyte_bracelet", "zenyte_bracelet_enchanted", "bracelet"),
        ("zenyte_amulet", "zenyte_amulet_enchanted", "neck"),
    )),
)

# Pure client-UI book entries: the sublist switch button and the
# sublist Back button send op1 like any spell; both get silent no-op
# handlers so the unhandled-click log stays clean. The Back button is
# NOT a registry spell (param_1884 filters it out of the sublist walk)
# — its component resolves by name instead.
UI_JEWELLERY_SYM = "placeholder_blighted_sack_wave"
UI_BACK_COMPONENT = "magic_spellbook:back_button"


# ════════════════════════════════════════════════════════════════════
# Sitting M2 — crossbow bolt enchantments
# ════════════════════════════════════════════════════════════════════
# One Utility book button (50_slayer_dart, magic_spellbook:xbows_enchant)
# opens a server-driven skillmulti chatbox listing the enchantable
# bolts in the backpack; each cast enchants a set of up to 10 bolts
# (fewer if fewer remain — proportional xp, Zenyte behaviour) for the
# full rune cost. Levels/runes/xp live HERE because no per-bolt spell
# objs exist in the cache; xp is per BOLT in tenths (× amount × 10 →
# hundredths for _add_xp).

@dataclass(frozen=True)
class BoltEnchant:
    bolt_sym: str
    product_sym: str
    level: int
    xp_tenths: int                              # per bolt
    runes: Tuple[Tuple[str, int], ...]


MODE_ENCHANT = 19            # enum_1809: "Enchant"
BOLT_ANIM = 4462             # human_xbow_enchant_arrowtip
BOLT_GFX = 759               # xbows_enchanting_tips_spot
BOLT_CYCLE = 3               # ticks per cast (Zenyte processWithDelay 2)
BOLT_SET_SIZE = 10
BOLT_MENU_TITLE = "What would you like to enchant?"
BOLT_NO_BOLTS_MSG = "You have no bolts to enchant."
BOLT_MSG = ("The magic of the runes coaxes out the true nature of "
            "the gem tips.")

BOLT_ENCHANTS = (
    BoltEnchant("opal_bolt",
                "xbows_crossbow_bolts_bronze_tipped_opal_enchanted",
                4, 9, (("cosmicrune", 1), ("airrune", 2))),
    BoltEnchant("dragon_bolts_unenchanted_opal",
                "dragon_bolts_enchanted_opal",
                4, 9, (("cosmicrune", 1), ("airrune", 2))),
    BoltEnchant("xbows_crossbow_bolts_mithril_tipped_sapphire",
                "xbows_crossbow_bolts_mithril_tipped_sapphire_enchanted",
                7, 175, (("cosmicrune", 1), ("mindrune", 1),
                         ("waterrune", 1))),
    BoltEnchant("dragon_bolts_unenchanted_sapphire",
                "dragon_bolts_enchanted_sapphire",
                7, 175, (("cosmicrune", 1), ("mindrune", 1),
                         ("waterrune", 1))),
    BoltEnchant("xbows_crossbow_bolts_blurite_tipped_jade",
                "xbows_crossbow_bolts_blurite_tipped_jade_enchanted",
                14, 19, (("cosmicrune", 1), ("earthrune", 2))),
    BoltEnchant("dragon_bolts_unenchanted_jade",
                "dragon_bolts_enchanted_jade",
                14, 19, (("cosmicrune", 1), ("earthrune", 2))),
    BoltEnchant("pearl_bolt",
                "xbows_crossbow_bolts_iron_tipped_pearl_enchanted",
                24, 29, (("cosmicrune", 1), ("waterrune", 2))),
    BoltEnchant("dragon_bolts_unenchanted_pearl",
                "dragon_bolts_enchanted_pearl",
                24, 29, (("cosmicrune", 1), ("waterrune", 2))),
    BoltEnchant("xbows_crossbow_bolts_mithril_tipped_emerald",
                "xbows_crossbow_bolts_mithril_tipped_emerald_enchanted",
                27, 37, (("cosmicrune", 1), ("naturerune", 1),
                         ("airrune", 3))),
    BoltEnchant("dragon_bolts_unenchanted_emerald",
                "dragon_bolts_enchanted_emerald",
                27, 37, (("cosmicrune", 1), ("naturerune", 1),
                         ("airrune", 3))),
    BoltEnchant("xbows_crossbow_bolts_steel_tipped_redtopaz",
                "xbows_crossbow_bolts_steel_tipped_redtopaz_enchanted",
                29, 33, (("cosmicrune", 1), ("firerune", 2))),
    BoltEnchant("dragon_bolts_unenchanted_topaz",
                "dragon_bolts_enchanted_topaz",
                29, 33, (("cosmicrune", 1), ("firerune", 2))),
    BoltEnchant("xbows_crossbow_bolts_adamantite_tipped_ruby",
                "xbows_crossbow_bolts_adamantite_tipped_ruby_enchanted",
                49, 59, (("cosmicrune", 1), ("bloodrune", 2),
                         ("firerune", 5))),
    BoltEnchant("dragon_bolts_unenchanted_ruby",
                "dragon_bolts_enchanted_ruby",
                49, 59, (("cosmicrune", 1), ("bloodrune", 2),
                         ("firerune", 5))),
    BoltEnchant("xbows_crossbow_bolts_adamantite_tipped_diamond",
                "xbows_crossbow_bolts_adamantite_tipped_diamond_enchanted",
                57, 67, (("cosmicrune", 1), ("lawrune", 2),
                         ("earthrune", 10))),
    BoltEnchant("dragon_bolts_unenchanted_diamond",
                "dragon_bolts_enchanted_diamond",
                57, 67, (("cosmicrune", 1), ("lawrune", 2),
                         ("earthrune", 10))),
    BoltEnchant("xbows_crossbow_bolts_runite_tipped_dragonstone",
                "xbows_crossbow_bolts_runite_tipped_dragonstone_enchanted",
                68, 78, (("cosmicrune", 1), ("soulrune", 1),
                         ("earthrune", 15))),
    BoltEnchant("dragon_bolts_unenchanted_dragonstone",
                "dragon_bolts_enchanted_dragonstone",
                68, 78, (("cosmicrune", 1), ("soulrune", 1),
                         ("earthrune", 15))),
    BoltEnchant("xbows_crossbow_bolts_runite_tipped_onyx",
                "xbows_crossbow_bolts_runite_tipped_onyx_enchanted",
                87, 97, (("cosmicrune", 1), ("deathrune", 1),
                         ("firerune", 20))),
    BoltEnchant("dragon_bolts_unenchanted_onyx",
                "dragon_bolts_enchanted_onyx",
                87, 97, (("cosmicrune", 1), ("deathrune", 1),
                         ("firerune", 20))),
)


# ════════════════════════════════════════════════════════════════════
# Sitting M2 — Superheat Item
# ════════════════════════════════════════════════════════════════════
# Spell-on-ore; the bar tables come from smithing_defs.SMELTABLE (the
# canonical smelting data — magic.py maps any non-coal material of a
# bar to its row, so casting on tin works like copper). Iron special:
# 30+ Smithing and 2+ coal in the backpack → steel bar, else iron.
# Magic xp is the registry cast_xp (53); Smithing xp is the row's, with
# the goldsmith-gauntlet override for gold (smithing_defs).

SUPERHEAT_SYM = "43_superheat_item"
SUPERHEAT_ANIM = 723             # human_casttelegrab — the live spell
                                 # reuses the reach-out cast
SUPERHEAT_GFX = 148              # superheatitem_casting
SUPERHEAT_GFX_HEIGHT = 100
SUPERHEAT_COAL_MSG = ("You need to cast the spell on the primary ore "
                      "of the bar instead of coal.")
SUPERHEAT_NOT_ORE_MSG = "You need to cast superheat item on ore."


# ════════════════════════════════════════════════════════════════════
# Sitting M2 — Bones to Bananas / Peaches
# ════════════════════════════════════════════════════════════════════
# One click converts EVERY convertible bone in the backpack for a flat
# cast xp (registry). Convertible set per the OSRS wiki: normal,
# burnt, bat, bleached, jogre, wolf, monkey (all seven MM variants),
# Alan's, and big bones — explicitly NOT long/curved/dragon bones.
# ("Animals' bones" postdates rev-239; no matching obj exists in the
# cache, so it is omitted.)

@dataclass(frozen=True)
class BonesSpell:
    sym: str
    product_sym: str
    noun: str                    # "bananas" / "peaches" for the message


BONES_ANIM = 722                 # human_castbonestobananas
BONES_GFX = 141                  # bonestobananas_casting
BONES_DELAY = 2                  # ticks of action_delay (Zenyte 1000 ms)
BONES_NONE_MSG = "You aren't holding any bones!"

BONES_TO = (
    BonesSpell("15_bones_bananas", "banana", "bananas"),
    BonesSpell("60_bones_peaches", "peach", "peaches"),
)

BONES = (
    "bones", "bones_burnt", "bat_bones", "big_bones", "wolf_bones",
    "tbwt_jogre_bones", "shade_bleached_bones", "alan_bones",
    "mm_normal_monkey_bones", "mm_small_ninja_monkey_bones",
    "mm_medium_ninja_monkey_bones", "mm_normal_gorilla_monkey_bones",
    "mm_bearded_gorilla_monkey_bones", "mm_small_zombie_monkey_bones",
    "mm_large_zombie_monkey_bones",
)


# ════════════════════════════════════════════════════════════════════
# Sitting M3 — Telekinetic Grab (OPOBJT)
# ════════════════════════════════════════════════════════════════════
# Cast on a ground item: pursue until within 10 tiles WITH projectile
# line of sight (Zenyte TelekineticGrabFollowAction: fire when
# distance < 11 and not projectile-clipped), then anim 723 + caster
# gfx 142, projectile 143 to the tile, catch gfx 144 AT the tile one
# tick before landing, and the pickup on landing — re-resolved
# against the ground registry ("Too late - It's gone!" on the race).
# Full inventory pulls the item to the caster's tile instead (Zenyte
# addItem onFailure → spawnFloorItem). Projectile heights use the
# engine's validated magic-spell cfg shape with a ground-level end
# height (Zenyte's raw ctor numbers are unit-ambiguous; the engine
# cfg is the source of truth for wire units).
# spotanim.sym: 142 telegrab_casting, 143 telegrab_travel,
# 144 telegrab_impact. synth 3006 (Zenyte cast sound); the tile-area
# sound 3007 needs the SOUND_AREA zone payload — polish note.

from dataclasses import dataclass as _dataclass


@_dataclass(frozen=True)
class Telegrab:
    sym: str
    cast_anim: int
    cast_gfx: int
    travel_spot: int
    impact_spot: int
    proj_cfg: tuple
    synth: int
    rng: int
    delay: int
    reach_msg: str
    gone_msg: str


TELEGRAB = Telegrab(
    sym="33_tele_grab",
    cast_anim=723,               # human_casttelegrab
    cast_gfx=142, travel_spot=143, impact_spot=144,
    proj_cfg=(172, 0, 51, 16, -5, 64, 10),   # PROJ_MAGIC_SPELL shape,
    synth=3006,                              # ground-level end height
    rng=10, delay=3,                         # Zenyte 2000 ms
    reach_msg="I can't reach that.",
    gone_msg="Too late - It's gone!",
)


# ════════════════════════════════════════════════════════════════════
# Sitting M3 — Teleother Lumbridge / Falador / Camelot (OPPLAYERT)
# ════════════════════════════════════════════════════════════════════
# Cast on another player: pursue to 10 tiles + LOS, then check the
# target accepts aid (varbit 4180 option_acceptaid) and has no
# teleother offer pending, play anim 1818 + gfx 343, award the cast
# xp, and open interface 326 (teleport_other) on the TARGET with the
# caster's name (326:89) and destination (326:91). Accept (326:97)
# runs the standard-book teleport choreography on the target — the
# Zenyte TeleportCollection.TELEOTHER_* entries are plain NORMAL
# teleports — with no runes and no xp (the caster paid both).
# Decline (326:99) just clears the offer. Destinations are the M1
# standard-teleport city tiles.
# seq.sym 1818 human_teleport_other_casting,
# spotanim.sym 343 teleport_other_casting.

@_dataclass(frozen=True)
class TeleotherSpell:
    sym: str
    place: str                   # 326:91 destination text
    x: int
    z: int
    level: int = 0


TELEOTHER = (
    TeleotherSpell("74_teleother_lumbridge", "Lumbridge", 3221, 3218),
    TeleotherSpell("82_teleother_falador", "Falador", 2964, 3378),
    TeleotherSpell("90_teleother_camelot", "Camelot", 2757, 3479),
)

TELEOTHER_ANIM = 1818
TELEOTHER_GFX = 343
TELEOTHER_DELAY = 3              # Zenyte 2000 ms
TELEOTHER_RANGE = 10
TELEOTHER_IFACE = refs.interfaces.teleport_other
TELEOTHER_NAME_COMPONENT = "teleport_other:casters_name"       # 326:89
TELEOTHER_PLACE_COMPONENT = "teleport_other:teleport_location"  # 326:91
TELEOTHER_ACCEPT_COMPONENT = "teleport_other:teleport_accept"   # 326:97
TELEOTHER_DECLINE_COMPONENT = "teleport_other:teleport_decline"  # 326:99
ACCEPT_AID_VARBIT = refs.varbits.option_acceptaid         # option_acceptaid
TELEOTHER_NO_AID_MSG = "The other player isn't accepting aid."
TELEOTHER_BUSY_MSG = "The other player is busy."


# ════════════════════════════════════════════════════════════════════
# Sitting M3 — Charge Orbs (OPLOCT on the obelisks)
# ════════════════════════════════════════════════════════════════════
# Cast on the matching obelisk loc: opens a quantity picker (verb 11
# "Charge", enum_1809), then a production loop — one orb per cast,
# every 5 ticks (Zenyte processWithDelay return-4; the live ~3 s/orb
# rate). The cache spell obj_reqs carry 3 cosmic + 30 elemental + 1
# stafforb (unpowered orb, obj 567), so attempt_cast consumes the orb
# alongside the runes and the freed slot always fits the product.
# Casting a charge spell on the WRONG obelisk (or using an item on
# one) gives the classic line. seq 726 human_castchargeorb;
# spotanims 149/150/151/152 charge{water,wind,earth,fire}orb_casting.

@_dataclass(frozen=True)
class ChargeOrb:
    sym: str
    obelisk_sym: str
    product_sym: str
    gfx: int


CHARGE_ORBS = (
    ChargeOrb("56_charge_water_orb", "obelisk_water",
              "water_orb", 149),
    ChargeOrb("60_charge_earth_orb", "obelisk_earth",
              "earth_orb", 151),
    ChargeOrb("63_charge_fire_orb", "obelisk_fire",
              "fire_orb", 152),
    ChargeOrb("66_charge_air_orb", "obelisk_air",
              "air_orb", 150),
)

MODE_CHARGE = 11                 # enum_1809: "Charge"
ORB_ANIM = 726                   # human_castchargeorb
ORB_CYCLE = 5
ORB_UNPOWERED_SYM = "stafforb"   # obj 567
ORB_MENU_TITLE = "How many orbs would you like to charge?"
ORB_NO_ORB_MSG = "You must be holding an orb to enchant it."
ORB_NOTHING_MSG = "Nothing interesting happens."


# ════════════════════════════════════════════════════════════════════
# Sitting M3 — Charge (self-buff)
# ════════════════════════════════════════════════════════════════════
# Book click: 60-second recast gate, then a 6-minute buff
# (session.magic_charge_until — the god-spell max-hit consumer reads
# it from combat, masterplan integration note), anim 811 + gfx 111
# h100, cast xp from the cache (180). seq 811 human_casting.

CHARGE_SYM = "80_charge"
CHARGE_ANIM = 811
CHARGE_GFX = 111
CHARGE_GFX_HEIGHT = 100
CHARGE_DURATION = 600            # ticks (6 min)
CHARGE_RECAST = 100              # ticks (60 s)
CHARGE_DELAY = 2                 # Zenyte 1000 ms
CHARGE_MSG = "<col=ef1020>You feel charged with magic power.</col>"
CHARGE_RECAST_MSG = ("You can't recast that yet, your current "
                     "Charge is too strong.")