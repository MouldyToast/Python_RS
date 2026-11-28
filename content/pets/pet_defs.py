"""content/pets/pet_defs.py — Pet system definitions.

Pure data, frozen dataclasses. No engine imports.

Every obj/npc ID verified against rev-239 osrs-dumps symbols/obj.sym
and symbols/npc.sym respectively. Metamorphosis enum IDs verified
against config/dump.enum; insurance varbit IDs verified against
symbols/varbit.sym. param_446 on pet items points to the metamorphosis
enum that lists all item variants in the group.

Follower NPC cache flags (dump.npc):
    follower=yes       — NPC is a pet/follower (opcode 122)
    lowpriorityops=yes — right-click ops sort below other entities
                         (controlled client-side by varbit 5599
                          followerops_deprioritised)

Pet items have ONLY iop5=Drop in the cache (no iop1–4). The server
intercepts the "drop" action and routes to summon logic instead.

Varps (refs.py, clientcode cc=17):
    447  follower_npc            — active pet NPC type id (0 = none)
    5612 follower_npc_secondary  — secondary pet type id  (0 = none)

Equipment tab:
    component 387:7 (wornitems:call_follower) — Call follower button

Source: osrs-dumps rev-239 + OpenRune KBD drop table reference
        (1 outOf 3000 weight "obj.kbdpet" count 1, tertiary).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ── Core dataclass ─────────────────────────────────────────────────────

@dataclass(frozen=True)
class PetDef:
    """One item ↔ NPC mapping entry.

    item:            obj.sym name  (the inventory item)
    item_id:         resolved obj id
    npc:             npc.sym name  (the follower NPC)
    npc_id:          resolved npc id
    display_name:    in-game pet name (from dump.npc 'name' field)
    source:          where the pet comes from (boss name, skill, activity)
    metamorph_group: key into METAMORPH_GROUPS if this item can morph
    insurance_varbit: varbit.sym name for the insurance flag (None = no
                      insurance available — quest followers etc.)
    pickup_op:       which OPNPC slot is "Pick-up" (3 or 4; some pets
                     put Metamorphosis on op3 and Pick-up on op4)
    """
    item:             str
    item_id:          int
    npc:              str
    npc_id:           int
    display_name:     str
    source:           str               = ""
    metamorph_group:  Optional[str]     = None
    insurance_varbit: Optional[str]     = None
    pickup_op:        int               = 3


# ── Metamorphosis groups ───────────────────────────────────────────────
# Each group maps a cache enum id to its ordered list of item sym names.
# The enum is stored in param_446 on each item; the server cycles
# through the list on the Metamorphosis OPNPC.  "int -> namedobj" type.

METAMORPH_GROUPS: dict[str, list[str]] = {
    # Boss pets
    "enum_285":  ["corepet", "corppet"],
    "enum_995":  ["smokepet", "smokepet_old"],
    "enum_1686": ["kqpet_walking", "kqpet_flying"],
    "enum_1687": ["snakepet", "snakepet_orange", "snakepet_blue"],
    "enum_1688": ["vetion_pet", "vetion_pet2",
                  "vetion_pet_legacy", "vetion_pet2_legacy"],
    "enum_1711": ["olmpet", "vespulapet", "vasapet", "vanguardpet",
                  "dogadilepet", "tektonpet",
                  "tektonenragedpet", "vespulaflyingpet"],
    "enum_1893": ["infernopet", "infernopet_zuk"],
    "enum_2176": ["hydrapet", "hydrapet_electric",
                  "hydrapet_fire", "hydrapet_extinguished"],
    "enum_2364": ["gauntletpet", "gauntletpet_corrupt"],
    "enum_2788": ["phoenixpet", "phoenixpet_green", "phoenixpet_blue",
                  "phoenixpet_white", "phoenixpet_purple"],
    "enum_3665": ["jad_pet", "jad_pet_inferno"],
    "enum_3733": ["molepet", "molepet_naked"],
    "enum_3856": ["verzikpet", "maidenpet", "bloatpet",
                  "nylocaspet", "sotetsegpet", "xarpuspet"],
    "enum_3938": ["nightmarepet", "nightmarepet_parasite"],
    "enum_3939": ["sarachnispet", "sarachnispet_orange",
                  "sarachnispet_blue"],
    "enum_4802": ["wardenpet_tumeken", "wardenpet_elidinis",
                  "wardenpet_akkha", "wardenpet_baba",
                  "wardenpet_kephri", "wardenpet_zebak",
                  "wardenpet_tumeken_destroyed",
                  "wardenpet_elidinis_destroyed"],
    "enum_4823": ["araxxorpet", "araxxorpet_cute"],
    "enum_4904": ["callisto_pet", "callisto_pet_legacy"],
    "enum_4905": ["venenatis_pet", "venenatis_pet_legacy"],
    "enum_4918": ["muspahpet", "muspahpet_melee", "muspahpet_shielded"],
    "enum_49":   ["dawnpet", "duskpet"],
    "enum_3349": ["rtbrandapet", "rteldricpet"],
    "enum_3554": ["soulwarspet_blue", "soulwarspet_red"],
    "enum_5774": ["gryphonbosspet", "gryphonbosspet_adult"],
    # Skilling pets
    "enum_1689": ["skillpethunter_grey", "skillpethunter_red",
                  "skillpethunter_black", "skillpethunter_gold"],
    "enum_1690": ["skillpetrunecrafting_fire", "skillpetrunecrafting_air",
                  "skillpetrunecrafting_mind", "skillpetrunecrafting_water",
                  "skillpetrunecrafting_earth", "skillpetrunecrafting_body",
                  "skillpetrunecrafting_cosmic", "skillpetrunecrafting_chaos",
                  "skillpetrunecrafting_nature", "skillpetrunecrafting_law",
                  "skillpetrunecrafting_death", "skillpetrunecrafting_soul",
                  "skillpetrunecrafting_astral", "skillpetrunecrafting_blood",
                  "skillpetrunecrafting_wrath", "skillpetrunecrafting_gotr"],
    "enum_1691": ["skillpetmining", "skillpetmining_tin",
                  "skillpetmining_copper", "skillpetmining_iron",
                  "skillpetmining_blurite", "skillpetmining_silver",
                  "skillpetmining_coal", "skillpetmining_gold",
                  "skillpetmining_mithril", "skillpetmining_granite",
                  "skillpetmining_adamantite", "skillpetmining_runite",
                  "skillpetmining_amethyst", "skillpetmining_lovakite",
                  "skillpetmining_elemental", "skillpetmining_daeyalt",
                  "skillpetmining_lead", "skillpetmining_rubium",
                  "skillpetmining_nickel"],
    "enum_2849": ["skillpetfarming", "skillpetfarming_crystal",
                  "skillpetfarming_dragon", "skillpetfarming_herb",
                  "skillpetfarming_lily", "skillpetfarming_redwood"],
    "enum_2861": ["skillpetagility", "skillpetagility_dark",
                  "skillpetagility_bone"],
    "enum_2946": ["skillpetthieving", "skillpetthieving_panda",
                  "skillpetthieving_tanuki"],
    "enum_3713": ["skillpetfish", "skillpetfish_tempoross"],
    "enum_3754": ["skillpetwc", "skillpet_wc_oak", "skillpet_wc_willow",
                  "skillpet_wc_maple", "skillpet_wc_yew",
                  "skillpet_wc_magic", "skillpet_wc_redwood",
                  "skillpet_wc_teak", "skillpet_wc_mahogany",
                  "skillpet_wc_arctic", "skillpet_wc_pheasant",
                  "skillpet_wc_fox", "skillpet_wc_camphor",
                  "skillpet_wc_ironwood", "skillpet_wc_jatoba",
                  "skillpet_wc_rosewood"],
}


# ── Insurance varbits ──────────────────────────────────────────────────
# varbit.sym name → varbit id.  One bit per pet; 1 = insured.
# The pet_insurance interface (if 148) reads these to show status.
# Separate dict so the system can look up by pet source or item.

INSURANCE_VARBITS: dict[str, int] = {
    "pet_insurance_corepet":           997,
    "pet_insurance_chaoselepet":       3962,
    "pet_insurance_supremepet":        4338,
    "pet_insurance_primepet":          4339,
    "pet_insurance_rexpet":            4340,
    "pet_insurance_penancepet":        4341,
    "pet_insurance_armadylpet":        4342,
    "pet_insurance_bandospet":         4343,
    "pet_insurance_saradominpet":      4344,
    "pet_insurance_zamorakpet":        4345,
    "pet_insurance_molepet":           4346,
    "pet_insurance_kbdpet":            4347,
    "pet_insurance_kqpet":             4348,
    "pet_insurance_smokepet":          4349,
    "pet_insurance_krakenpet":         4350,
    "pet_insurance_snakepet":          1526,
    "pet_insurance_venenatispet":      4429,
    "pet_insurance_callistopet":       4568,
    "pet_insurance_vetionpet":         4569,
    "pet_insurance_scorpiapet":        4570,
    "pet_insurance_jadpet":            4699,
    "pet_insurance_hellpet":           4726,
    "pet_insurance_abyssalsirepet":    204,
    "pet_insurance_bloodhound":        5181,
    "pet_insurance_skillpetfish":      4846,
    "pet_insurance_skillpetmining":    4847,
    "pet_insurance_skillpetwc":        4848,
    "pet_insurance_skillpethunter":    4849,
    "pet_insurance_skillpetagility":   2169,
    "pet_insurance_skillpetfarming":   2170,
    "pet_insurance_skillpetrunecraft": 2171,
    "pet_insurance_skillpetthieving":  2172,
    "pet_insurance_phoenixpet":        5363,
    "pet_insurance_olmpet":            5448,
    "pet_insurance_skotus":            5632,
    "pet_insurance_inferno":           5644,
    "pet_insurance_herbiboar":         5735,
    "pet_insurance_gargboss":          6013,
    "pet_insurance_chompypet":         6017,
    "pet_insurance_vorki":             6102,
    "pet_insurance_verzik":            6407,
    "pet_insurance_hydra":             7794,
    "pet_insurance_sarachnis":         8411,
    "pet_insurance_gauntlet":          8439,
    "pet_insurance_zalcano":           8440,
    "pet_insurance_nightmare":         10235,
    "pet_insurance_scurrius":          9582,
    "pet_insurance_tempoross":         11934,
    "pet_insurance_soulwars":          13172,
    "pet_insurance_nex":               13173,
    "pet_insurance_abyssal":           13711,
    "pet_insurance_wardens":           14470,
    "pet_insurance_muspah":            14714,
    "pet_insurance_whisperer":         15031,
    "pet_insurance_vardorvis":         15032,
    "pet_insurance_duke_sucellus":     15033,
    "pet_insurance_leviathan":         15034,
    "pet_insurance_solheredit":        9814,
    "pet_insurance_quetzal":           9815,
    "pet_insurance_araxxor":           16312,
    "pet_insurance_huey":              16313,
    "pet_insurance_amoxliatl":         16342,
    "pet_insurance_royaltitans":       16343,
    "pet_insurance_dom":               16345,
    "pet_insurance_skillpetsailing":   18178,
    "pet_insurance_gryphon":           18179,
    # Utility varbits (not per-pet):
    # "pet_insurance_discounted":      13977,  # 1 = discount applied
    # "pet_insurance_deposit":         13979,  # insurance deposit cost
    # "pet_insurance_reclaim":         13980,  # reclaim cost
    # "pet_insurance2_overview":       2168,   # interface state
    # "pet_insurance_credits_processed": 3210,
}


# ── Metamorph unlock varbits ──────────────────────────────────────────
# item_sym → varbit id.  Variants in this dict require the varbit to
# be 1 before appearing in the metamorphosis cycle.  Variants NOT in
# this dict are always available (base forms, freely-cycling pets).
#
# Source: osrs-dumps/symbols/varbit.sym — verified 2026-08-08.
#
# ToA warden pet — each boss form + both destroyed forms need their
# own unlock item consumed (toa_pet_morph_akkha etc.)
# Agility pet — dark form from Hallowed Sepulchre, bone from Varlamore.

MORPH_UNLOCK_VARBITS: dict[str, int] = {
    # ToA warden pet (enum_4802) — 6 locked variants
    "wardenpet_akkha":               14498,  # toa_unlocked_pet_morph_akkha
    "wardenpet_baba":                14499,  # toa_unlocked_pet_morph_baba
    "wardenpet_kephri":              14500,  # toa_unlocked_pet_morph_kephri
    "wardenpet_zebak":               14501,  # toa_unlocked_pet_morph_zebak
    "wardenpet_tumeken_destroyed":   14502,  # toa_unlocked_pet_morph_destroyed_tumeken
    "wardenpet_elidinis_destroyed":  14503,  # toa_unlocked_pet_morph_destroyed_elidinis
    # Agility pet (enum_2861) — 2 locked variants
    "skillpetagility_dark":          10416,  # hallowed_skillpet_dark_unlocked
    "skillpetagility_bone":          11353,  # agility_skillpet_bone_unlocked
    # Muspah pet (enum_4918) — repurpose league_morph_save_muspah (17601)
    # as the unlock flag. No real per-variant varbits exist; consuming
    # muspah_pet_morph (obj 27643) unlocks all alternate forms.
    "muspahpet_melee":               17601,  # league_morph_save_muspah
    "muspahpet_shielded":            17601,  # same varbit — one item unlocks all
    # Araxxor pet (enum_4823) — repurpose league_morph_save_araxxor (17602)
    "araxxorpet_cute":               17602,  # league_morph_save_araxxor
}


# ── Morph unlock items ────────────────────────────────────────────────
# obj_id → (metamorph_group, list_of_varbit_ids_to_set)
#
# When the player uses one of these items on their active follower
# (OPNPCT from the inventory), the item is consumed and the varbits
# are set, making the corresponding variant(s) appear in the
# metamorphosis cycle.
#
# Source: osrs-dumps/symbols/obj.sym — verified 2026-08-08.

MORPH_ITEMS: dict[int, tuple[str, list[int]]] = {
    # ToA warden pet — one item per boss form
    27377: ("enum_4802", [14498]),        # toa_pet_morph_akkha
    27378: ("enum_4802", [14499]),        # toa_pet_morph_baba
    27379: ("enum_4802", [14500]),        # toa_pet_morph_kephri
    27380: ("enum_4802", [14501]),        # toa_pet_morph_zebak
    27381: ("enum_4802", [14502, 14503]), # toa_pet_morph_wardens (both destroyed forms)
    # Muspah — one item unlocks all alternate forms
    27643: ("enum_4918", [17601]),        # muspah_pet_morph
    # Araxxor — one item unlocks the cute form
    29781: ("enum_4823", [17602]),        # araxxor_pet_morph
}


# ── Skilling pet resource transforms ──────────────────────────────────
# obj_id → target variant item_sym.  When used on the pet via OPNPCT
# (use item on NPC), transforms the pet directly to that variant.
# The item is NOT consumed — this is a convenience shortcut.
#
# Multiple obj IDs can map to the same variant (e.g. all herb seeds →
# skillpetfarming_herb, all granite sizes → skillpetmining_granite).
#
# IDs from osrs-dumps/symbols/obj.sym — verified 2026-08-08.

SKILLING_PET_TRANSFORMS: dict[int, str] = {
    # ── Rock Golem (enum_1691) — use ore on pet ──────────────────
    438:   "skillpetmining_tin",          # tin_ore
    436:   "skillpetmining_copper",       # copper_ore
    440:   "skillpetmining_iron",         # iron_ore
    668:   "skillpetmining_blurite",      # blurite_ore
    442:   "skillpetmining_silver",       # silver_ore
    453:   "skillpetmining_coal",         # coal
    444:   "skillpetmining_gold",         # gold_ore
    447:   "skillpetmining_mithril",      # mithril_ore
    6979:  "skillpetmining_granite",      # enakh_granite_tiny  (500g)
    6981:  "skillpetmining_granite",      # enakh_granite_small (2kg)
    6983:  "skillpetmining_granite",      # enakh_granite_medium(5kg)
    449:   "skillpetmining_adamantite",   # adamantite_ore
    451:   "skillpetmining_runite",       # runite_ore
    21347: "skillpetmining_amethyst",     # amethyst
    13356: "skillpetmining_lovakite",     # lovakite_ore
    2892:  "skillpetmining_elemental",    # elemental_workshop_ore
    24704: "skillpetmining_daeyalt",      # blankrune_daeyalt (daeyalt essence)
    31716: "skillpetmining_lead",         # lead_ore
    31719: "skillpetmining_nickel",       # nickel_ore
    # rubium_ore doesn't exist as a standalone item; rubium golem
    # variant might need rubium_splinters (31722) or rubium_geode (31724)
    31722: "skillpetmining_rubium",       # rubium_splinters
    31724: "skillpetmining_rubium",       # rubium_geode

    # ── Beaver (enum_3754) — use log on pet ──────────────────────
    1521:  "skillpet_wc_oak",             # oak_logs
    1519:  "skillpet_wc_willow",          # willow_logs
    1517:  "skillpet_wc_maple",           # maple_logs
    1515:  "skillpet_wc_yew",             # yew_logs
    1513:  "skillpet_wc_magic",           # magic_logs
    19669: "skillpet_wc_redwood",         # redwood_logs
    6333:  "skillpet_wc_teak",            # teak_logs
    6332:  "skillpet_wc_mahogany",        # mahogany_logs
    10810: "skillpet_wc_arctic",          # arctic_pine_log
    # Varlamore trees — pheasant/fox variants are from tail feathers,
    # not logs. Using the log items for camphor/ironwood/jatoba/rosewood:
    32904: "skillpet_wc_camphor",         # camphor_logs
    32907: "skillpet_wc_ironwood",        # ironwood_logs
    32902: "skillpet_wc_jatoba",          # jatoba_logs
    32910: "skillpet_wc_rosewood",        # rosewood_logs
    # Normal logs → reset to base beaver (use any plain log)
    1511:  "skillpetwc",                  # logs (normal)

    # ── Rift Guardian (enum_1690) — use talisman on pet ──────────
    1442:  "skillpetrunecrafting_fire",    # fire_talisman
    1438:  "skillpetrunecrafting_air",     # air_talisman
    1448:  "skillpetrunecrafting_mind",    # mind_talisman
    1444:  "skillpetrunecrafting_water",   # water_talisman
    1440:  "skillpetrunecrafting_earth",   # earth_talisman
    1446:  "skillpetrunecrafting_body",    # body_talisman
    1454:  "skillpetrunecrafting_cosmic",  # cosmic_talisman
    1452:  "skillpetrunecrafting_chaos",   # chaos_talisman
    1462:  "skillpetrunecrafting_nature",  # nature_talisman
    1458:  "skillpetrunecrafting_law",     # law_talisman
    1456:  "skillpetrunecrafting_death",   # death_talisman
    1460:  "skillpetrunecrafting_soul",    # soul_talisman
    # astral has no physical talisman in-game — variant may be gotr-only
    1450:  "skillpetrunecrafting_blood",   # blood_talisman
    22118: "skillpetrunecrafting_wrath",   # wrath_talisman

    # ── Tangleroot (enum_2849) — use seed on pet ─────────────────
    23810: "skillpetfarming_crystal",      # sote_crystal_seed
    22877: "skillpetfarming_dragon",       # dragonfruit_tree_seed
    22887: "skillpetfarming_lily",         # white_lily_seed
    22871: "skillpetfarming_redwood",      # redwood_tree_seed
    # Any herb seed → herb variant:
    5291:  "skillpetfarming_herb",         # guam_seed
    5292:  "skillpetfarming_herb",         # marrentill_seed
    5293:  "skillpetfarming_herb",         # tarromin_seed
    5294:  "skillpetfarming_herb",         # harralander_seed
    5295:  "skillpetfarming_herb",         # ranarr_seed
    5296:  "skillpetfarming_herb",         # toadflax_seed
    5297:  "skillpetfarming_herb",         # irit_seed
    5298:  "skillpetfarming_herb",         # avantoe_seed
    5299:  "skillpetfarming_herb",         # kwuarm_seed
    5300:  "skillpetfarming_herb",         # snapdragon_seed
    5301:  "skillpetfarming_herb",         # cadantine_seed
    5302:  "skillpetfarming_herb",         # lantadyme_seed
    5303:  "skillpetfarming_herb",         # dwarf_weed_seed
    5304:  "skillpetfarming_herb",         # torstol_seed
    30088: "skillpetfarming_herb",         # huasca_seed

    # ── DEFERRED: activity-based transforms (not OPNPCT) ─────────
    # These variants are unlocked by in-game activities, not by using
    # an item on the pet. They need hooks in the respective skill
    # plugins when those are implemented.
    #
    # Chinchompa (enum_1689) — catching a chinchompa while pet is out:
    #   red chinchompa catch   → skillpethunter_red
    #   black chinchompa catch → skillpethunter_black
    #   golden chinchompa catch→ skillpethunter_gold
    #   Hook: hunter skill → on_catch → check active pet group == enum_1689
    #
    # Beaver (enum_3754) — forestry event rewards:
    #   pheasant tail feather  → skillpet_wc_pheasant
    #   fox fur/pelt           → skillpet_wc_fox
    #   Hook: forestry/woodcutting → on_pheasant_catch / on_fox_catch
    #
    # Rift Guardian (enum_1690) — no physical talisman exists:
    #   astral (no talisman)   → skillpetrunecrafting_astral
    #     Hook: craft astral runes at astral altar while pet is out
    #   gotr variant           → skillpetrunecrafting_gotr
    #     Hook: Guardians of the Rift reward or completion
}

# Reverse lookup: which metamorph groups have resource transforms?
_TRANSFORM_GROUPS: set[str] = set()
for _target_sym in SKILLING_PET_TRANSFORMS.values():
    for _grp, _variants in METAMORPH_GROUPS.items():
        if _target_sym in _variants:
            _TRANSFORM_GROUPS.add(_grp)
            break


# ── Master pet table ───────────────────────────────────────────────────
# Built at module import time. Lookup dicts populated below.
#
# Convention: each PetDef uses the obj.sym / npc.sym canonical names.
# The IDs are hardcoded from the verified symbol tables so
# sym_resolve isn't needed at import time (pure data).

PET_DEFS: list[PetDef] = []

def _p(item, item_id, npc, npc_id, display_name, *,
       source="", mg=None, ins=None, pickup_op=3):
    PET_DEFS.append(PetDef(
        item=item, item_id=item_id, npc=npc, npc_id=npc_id,
        display_name=display_name, source=source,
        metamorph_group=mg, insurance_varbit=ins,
        pickup_op=pickup_op,
    ))

# ─── Boss pets ─────────────────────────────────────────────────────────

# Corporeal Beast / Dark Core (shared metamorph group enum_285)
_p("corepet",       12816, "core_pet",              318,
   "Dark core",   source="Corporeal Beast",
   mg="enum_285", ins="pet_insurance_corepet", pickup_op=3)
_p("corppet",       22318, "corp_pet",             8010,
   "Corporeal Critter", source="Corporeal Beast",
   mg="enum_285", ins="pet_insurance_corepet", pickup_op=3)

# Chaos Elemental
_p("chaoselepet",   11995, "chaos_elemental_pet",  2055,
   "Chaos Elemental Jr.", source="Chaos Elemental",
   ins="pet_insurance_chaoselepet")

# Dagannoth Kings
_p("supremepet",    12643, "supreme_pet",          6628,
   "Dagannoth Supreme Jr.", source="Dagannoth Supreme",
   ins="pet_insurance_supremepet")
_p("primepet",      12644, "prime_pet",             6629,
   "Dagannoth Prime Jr.", source="Dagannoth Prime",
   ins="pet_insurance_primepet")
_p("rexpet",        12645, "rex_pet",               6630,
   "Dagannoth Rex Jr.", source="Dagannoth Rex",
   ins="pet_insurance_rexpet")

# Giant Mole (metamorph enum_3733)
_p("molepet",       12646, "mole_pet",              6635,
   "Baby Mole",        source="Giant Mole",
   mg="enum_3733", ins="pet_insurance_molepet")
_p("molepet_naked", 25613, "mole_pet_naked",       10651,
   "Baby Mole-rat",    source="Giant Mole",
   mg="enum_3733", ins="pet_insurance_molepet")

# Kalphite Queen (metamorph enum_1686)
_p("kqpet_walking", 12647, "kq_pet_walking",       6638,
   "Kalphite Princess", source="Kalphite Queen",
   mg="enum_1686", ins="pet_insurance_kqpet", pickup_op=4)
_p("kqpet_flying",  12654, "kq_pet_flying",        6637,
   "Kalphite Princess", source="Kalphite Queen",
   mg="enum_1686", ins="pet_insurance_kqpet", pickup_op=4)

# Thermonuclear Smoke Devil (metamorph enum_995)
_p("smokepet",      12648, "smoke_pet",             6639,
   "Smoke Devil",      source="Thermonuclear Smoke Devil",
   mg="enum_995", ins="pet_insurance_smokepet", pickup_op=4)
_p("smokepet_old",  22663, "smoke_pet_old",         8483,
   "Smoke Devil",      source="Thermonuclear Smoke Devil",
   mg="enum_995", ins="pet_insurance_smokepet", pickup_op=4)

# God Wars Dungeon
_p("armadylpet",    12649, "armadyl_pet",           6631,
   "Kree'arra Jr.",    source="Kree'arra",
   ins="pet_insurance_armadylpet")
_p("bandospet",     12650, "bandos_pet",            6632,
   "General Graardor Jr.", source="General Graardor",
   ins="pet_insurance_bandospet")
_p("saradominpet",  12651, "saradomin_pet",         6633,
   "Zilyana Jr.",      source="Commander Zilyana",
   ins="pet_insurance_saradominpet")
_p("zamorakpet",    12652, "zamorak_pet",           6634,
   "K'ril Tsutsaroth Jr.", source="K'ril Tsutsaroth",
   ins="pet_insurance_zamorakpet")

# King Black Dragon
_p("kbdpet",        12653, "kbd_pet",               6636,
   "Prince Black Dragon", source="King Black Dragon",
   ins="pet_insurance_kbdpet")

# Kraken
_p("krakenpet",     12655, "kraken_pet",            6640,
   "Kraken",           source="Kraken",
   ins="pet_insurance_krakenpet")

# Barbarian Assault — Penance Queen
_p("penancepet",    12703, "penance_pet",           6674,
   "Penance Pet",      source="Barbarian Assault",
   ins="pet_insurance_penancepet")

# Zulrah (metamorph enum_1687)
_p("snakepet",      12921, "snake_pet_green",       2130,
   "Snakeling",        source="Zulrah",
   mg="enum_1687", ins="pet_insurance_snakepet", pickup_op=4)
_p("snakepet_orange", 12939, "snake_pet_orange",    2131,
   "Snakeling",        source="Zulrah",
   mg="enum_1687", ins="pet_insurance_snakepet", pickup_op=4)
_p("snakepet_blue",  12940, "snake_pet_blue",       2132,
   "Snakeling",        source="Zulrah",
   mg="enum_1687", ins="pet_insurance_snakepet", pickup_op=4)

# Chompy bird
_p("chompybird_pet", 13071, "chompy_bird_pet",     4002,
   "Chompy chick",     source="Chompy bird hunting",
   ins="pet_insurance_chompypet")

# Wilderness bosses (metamorph with legacy variants)
_p("venenatis_pet",     13177, "venenatispet",       5557,
   "Venenatis spiderling", source="Venenatis",
   mg="enum_4905", ins="pet_insurance_venenatispet", pickup_op=4)
_p("venenatis_pet_legacy", 27648, "venenatispet_legacy", 11985,
   "Venenatis spiderling", source="Venenatis",
   mg="enum_4905", ins="pet_insurance_venenatispet", pickup_op=4)
_p("callisto_pet",      13178, "callistopet",        5558,
   "Callisto cub",         source="Callisto",
   mg="enum_4904", ins="pet_insurance_callistopet", pickup_op=4)
_p("callisto_pet_legacy", 27649, "callistopet_legacy", 11986,
   "Callisto cub",         source="Callisto",
   mg="enum_4904", ins="pet_insurance_callistopet", pickup_op=4)
_p("vetion_pet",        13179, "vetionpet",          5559,
   "Vet'ion Jr.",          source="Vet'ion",
   mg="enum_1688", ins="pet_insurance_vetionpet", pickup_op=4)
_p("vetion_pet2",       13180, "vetionpet_2",        5560,
   "Vet'ion Jr.",          source="Vet'ion",
   mg="enum_1688", ins="pet_insurance_vetionpet", pickup_op=4)
_p("vetion_pet_legacy",  27650, "vetionpet_legacy",  11987,
   "Vet'ion Jr.",          source="Vet'ion",
   mg="enum_1688", ins="pet_insurance_vetionpet", pickup_op=4)
_p("vetion_pet2_legacy", 27651, "vetionpet_2_legacy", 11988,
   "Vet'ion Jr.",          source="Vet'ion",
   mg="enum_1688", ins="pet_insurance_vetionpet", pickup_op=4)
_p("scorpia_pet",       13181, "scorpiapet",         5561,
   "Scorpia's offspring",  source="Scorpia",
   ins="pet_insurance_scorpiapet")

# TzTok-Jad / TzKal-Zuk (metamorph enum_3665)
_p("jad_pet",          13225, "jadpet",              5893,
   "TzRek-Jad",            source="TzTok-Jad",
   mg="enum_3665", ins="pet_insurance_jadpet", pickup_op=4)
_p("jad_pet_inferno",  25519, "jadpet_inferno",     10625,
   "JalRek-Jad",           source="TzTok-Jad",
   mg="enum_3665", ins="pet_insurance_jadpet", pickup_op=4)

# Cerberus
_p("hell_pet",         13247, "hellpet",             3099,
   "Hellpuppy",            source="Cerberus",
   ins="pet_insurance_hellpet")

# Abyssal Sire
_p("abyssalsire_pet",  13262, "abyssalsire_pet",    5884,
   "Abyssal orphan",       source="Abyssal Sire",
   ins="pet_insurance_abyssalsirepet")

# Bloodhound (master clue)
_p("bloodhound_pet",   19730, "bloodhoundpet",      7232,
   "Bloodhound",           source="Master clue scroll",
   ins="pet_insurance_bloodhound")

# Vorkath
_p("vorkathpet",       21992, "vorkath_pet",         8029,
   "Vorki",                source="Vorkath",
   ins="pet_insurance_vorki")

# Skotizo
_p("skotizopet",       21273, "skotizo_pet",         7671,
   "Skotos",               source="Skotizo",
   ins="pet_insurance_skotus")

# Grotesque Guardians (metamorph enum_49: dawn/dusk)
_p("dawnpet",          21748, "dawn_pet",            7892,
   "Noon",                 source="Grotesque Guardians",
   mg="enum_49", ins="pet_insurance_gargboss", pickup_op=4)
_p("duskpet",          21750, "dusk_pet",            7893,
   "Midnight",             source="Grotesque Guardians",
   mg="enum_49", ins="pet_insurance_gargboss", pickup_op=4)

# Inferno (metamorph enum_1893)
_p("infernopet",       21291, "inferno_pet",         7675,
   "Jal-Nib-Rek",          source="TzKal-Zuk (Inferno)",
   mg="enum_1893", ins="pet_insurance_inferno", pickup_op=4)
_p("infernopet_zuk",   22319, "zuk_pet",             8011,
   "TzRek-Zuk",            source="TzKal-Zuk (Inferno)",
   mg="enum_1893", ins="pet_insurance_inferno", pickup_op=4)

# Chambers of Xeric — Olmlet (metamorph enum_1711)
_p("olmpet",           20851, "raids_olm_pet",       7520,
   "Olmlet",               source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("dogadilepet",      22376, "dogadile_pet",        8201,
   "Puppadile",            source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("tektonpet",        22378, "tekton_pet",          8202,
   "Tektiny",              source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("tektonenragedpet", 24656, "tekton_enraged_pet",  9513,
   "Enraged Tektiny",      source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("vanguardpet",      22380, "vanguard_pet",        8203,
   "Vanguard",             source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("vasapet",          22382, "vasa_pet",            8204,
   "Vasa Minirio",         source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("vespulapet",       22384, "vespula_pet",         8205,
   "Vespina",              source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)
_p("vespulaflyingpet", 24658, "vespula_flying_pet",  9514,
   "Flying Vespina",       source="Chambers of Xeric",
   mg="enum_1711", ins="pet_insurance_olmpet", pickup_op=4)

# Theatre of Blood — Lil' Zik (metamorph enum_3856)
_p("verzikpet",        22473, "verzik_pet",          8337,
   "Lil' Zik",            source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)
_p("maidenpet",        25748, "verzik_pet_maiden",  10870,
   "Lil' Maiden",         source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)
_p("bloatpet",         25749, "verzik_pet_bloat",   10871,
   "Lil' Bloat",          source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)
_p("nylocaspet",       25750, "verzik_pet_nylocas", 10872,
   "Lil' Nylo",           source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)
_p("sotetsegpet",      25751, "verzik_pet_sotetseg", 10873,
   "Lil' Sot",            source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)
_p("xarpuspet",        25752, "verzik_pet_xarpus",  10874,
   "Lil' Xarp",           source="Theatre of Blood",
   mg="enum_3856", ins="pet_insurance_verzik", pickup_op=4)

# Alchemical Hydra (metamorph enum_2176)
_p("hydrapet",             22746, "hydra_pet",             8492,
   "Ikkle Hydra",          source="Alchemical Hydra",
   mg="enum_2176", ins="pet_insurance_hydra", pickup_op=4)
_p("hydrapet_electric",    22748, "hydra_pet_electric",    8493,
   "Ikkle Hydra",          source="Alchemical Hydra",
   mg="enum_2176", ins="pet_insurance_hydra", pickup_op=4)
_p("hydrapet_fire",        22750, "hydra_pet_fire",        8494,
   "Ikkle Hydra",          source="Alchemical Hydra",
   mg="enum_2176", ins="pet_insurance_hydra", pickup_op=4)
_p("hydrapet_extinguished", 22752, "hydra_pet_extinguished", 8495,
   "Ikkle Hydra",          source="Alchemical Hydra",
   mg="enum_2176", ins="pet_insurance_hydra", pickup_op=4)

# Sarachnis (metamorph enum_3939)
_p("sarachnispet",         23495, "sarachnispet",          2144,
   "Sraracha",             source="Sarachnis",
   mg="enum_3939", ins="pet_insurance_sarachnis", pickup_op=4)
_p("sarachnispet_orange",  25842, "sarachnispet_orange",  11159,
   "Sraracha",             source="Sarachnis",
   mg="enum_3939", ins="pet_insurance_sarachnis", pickup_op=4)
_p("sarachnispet_blue",    25843, "sarachnispet_blue",    11160,
   "Sraracha",             source="Sarachnis",
   mg="enum_3939", ins="pet_insurance_sarachnis", pickup_op=4)

# The Gauntlet (metamorph enum_2364)
_p("gauntletpet",          23757, "gauntlet_pet",          8737,
   "Youngllef",            source="The Gauntlet",
   mg="enum_2364", ins="pet_insurance_gauntlet", pickup_op=4)
_p("gauntletpet_corrupt",  23759, "gauntlet_pet_corrupt",  8738,
   "Corrupted Youngllef",  source="The Gauntlet",
   mg="enum_2364", ins="pet_insurance_gauntlet", pickup_op=4)

# Zalcano
_p("zalcanopet",           23760, "zalcano_pet",           8739,
   "Smolcano",             source="Zalcano",
   ins="pet_insurance_zalcano")

# The Nightmare (metamorph enum_3938)
_p("nightmarepet",         24491, "nightmare_pet",         9399,
   "Little Nightmare",     source="The Nightmare",
   mg="enum_3938", ins="pet_insurance_nightmare", pickup_op=4)
_p("nightmarepet_parasite", 25836, "nightmare_pet_parasite", 8541,
   "Little Parasite",      source="The Nightmare",
   mg="enum_3938", ins="pet_insurance_nightmare", pickup_op=4)

# Nex
_p("nexpet",               26348, "nex_pet",              11277,
   "Nexling",              source="Nex",
   ins="pet_insurance_nex")

# Tempoross
_p("temporosspet",         25602, "tempoross_pet",        10637,
   "Tiny Tempor",          source="Tempoross",
   ins="pet_insurance_tempoross")

# Soul Wars (metamorph enum_3554)
_p("soulwarspet_blue",     25348, "soulwars_pet_blue",     3566,
   "Lil' Creator",        source="Soul Wars",
   mg="enum_3554", ins="pet_insurance_soulwars", pickup_op=4)
_p("soulwarspet_red",      25350, "soulwars_pet_red",      5008,
   "Lil' Destructor",     source="Soul Wars",
   mg="enum_3554", ins="pet_insurance_soulwars", pickup_op=4)

# Tombs of Amascut — Wardens (metamorph enum_4802)
_p("wardenpet_tumeken",           27352, "warden_pet_tumeken",           11812,
   "Tumeken's Guardian",          source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_elidinis",          27354, "warden_pet_elidinis",          11813,
   "Elidinis' Guardian",          source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_akkha",             27382, "warden_pet_akkha",             11846,
   "Akkhito",                     source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_baba",              27383, "warden_pet_baba",              11847,
   "Babi",                        source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_kephri",            27384, "warden_pet_kephri",            11848,
   "Kephriti",                    source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_zebak",             27385, "warden_pet_zebak",             11849,
   "Zebo",                        source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_tumeken_destroyed", 27386, "warden_pet_tumeken_destroyed", 11850,
   "Tumeken's Damaged Guardian",  source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)
_p("wardenpet_elidinis_destroyed", 27387, "warden_pet_elidinis_destroyed", 11851,
   "Elidinis' Damaged Guardian",  source="Tombs of Amascut",
   mg="enum_4802", ins="pet_insurance_wardens", pickup_op=4)

# Phantom Muspah (metamorph enum_4918)
_p("muspahpet",           27590, "muspah_pet",           12014,
   "Muphin",               source="Phantom Muspah",
   mg="enum_4918", ins="pet_insurance_muspah", pickup_op=4)
_p("muspahpet_melee",     27592, "muspah_pet_melee",     12015,
   "Muphin",               source="Phantom Muspah",
   mg="enum_4918", ins="pet_insurance_muspah", pickup_op=4)
_p("muspahpet_shielded",  27593, "muspah_pet_shielded",  12016,
   "Muphin",               source="Phantom Muspah",
   mg="enum_4918", ins="pet_insurance_muspah", pickup_op=4)

# Desert Treasure 2 bosses
_p("whispererpet",        28246, "whisperer_pet",        12157,
   "Wisp",                 source="The Whisperer",
   ins="pet_insurance_whisperer", pickup_op=4)
_p("vardorvispet",        28248, "vardorvis_pet",        12158,
   "Butch",                source="Vardorvis",
   ins="pet_insurance_vardorvis", pickup_op=4)
_p("dukesucelluspet",     28250, "duke_sucellus_pet",    12159,
   "Baron",                source="Duke Sucellus",
   ins="pet_insurance_duke_sucellus")
_p("leviathanpet",        28252, "leviathan_pet",        12160,
   "Lil'viathan",          source="The Leviathan",
   ins="pet_insurance_leviathan")

# Scurrius
_p("scurriuspet",         28801, "scurrius_pet",          7616,
   "Scurry",               source="Scurrius",
   ins="pet_insurance_scurrius", pickup_op=4)

# Sol Heredit
_p("solhereditpet",       28960, "solheredit_pet",       12857,
   "Smol Heredit",         source="Sol Heredit",
   ins="pet_insurance_solheredit")

# Quetzalcoatl
_p("quetzalpet",          28962, "quetzal_pet",          12858,
   "Quetzin",              source="The Quetzalcoatl",
   ins="pet_insurance_quetzal")

# Araxxor (metamorph enum_4823)
_p("araxxorpet",          29836, "araxxor_pet",          13683,
   "Nid",                  source="Araxxor",
   mg="enum_4823", ins="pet_insurance_araxxor", pickup_op=4)
_p("araxxorpet_cute",     29838, "araxxor_pet_cute",     13684,
   "Rax",                  source="Araxxor",
   mg="enum_4823", ins="pet_insurance_araxxor", pickup_op=4)

# The Hueycoatl
_p("hueypet",            30152, "huey_pet",             14045,
   "Huberte",              source="The Hueycoatl",
   ins="pet_insurance_huey")

# Amoxliatl
_p("amoxliatlpet",        30154, "amoxliatl_pet",       14046,
   "Moxi",                 source="Amoxliatl",
   ins="pet_insurance_amoxliatl")

# Royal Titans (metamorph enum_3349)
_p("rtbrandapet",         30622, "rtbranda_pet",        12593,
   "Bran",                 source="Royal Titans",
   mg="enum_3349", ins="pet_insurance_royaltitans", pickup_op=4)
_p("rteldricpet",         30624, "rteldric_pet",        12595,
   "Ric",                  source="Royal Titans",
   mg="enum_3349", ins="pet_insurance_royaltitans", pickup_op=4)

# Yama
_p("yamapet",             30888, "yama_pet",            14204,
   "Yami",                 source="Yama",
   pickup_op=4)

# The Doom of Mokhaiotl
_p("dompet",              31130, "dom_pet",             14785,
   "Dom",                  source="The Doom of Mokhaiotl",
   ins="pet_insurance_dom")

# Gryphon boss (metamorph enum_5774)
_p("gryphonbosspet",      31285, "gryphonboss_pet",     14931,
   "Gull",                 source="Shellbane Gryphon",
   mg="enum_5774", ins="pet_insurance_gryphon", pickup_op=4)
_p("gryphonbosspet_adult", 31287, "gryphonboss_pet_adult", 14932,
   "Gulliver",             source="Shellbane Gryphon",
   mg="enum_5774", ins="pet_insurance_gryphon", pickup_op=4)

# Cow Boss
_p("cowbosspet",          33124, "cowboss_pet",         15631,
   "Beef",                 source="Cow Boss",
   pickup_op=4)

# Maggot King
_p("maggotkingpet",       33642, "maggot_king_pet",    15740,
   "Maggot marquess",      source="Maggot King",
   pickup_op=4)

# ─── Skilling pets ─────────────────────────────────────────────────────

# Heron — Fishing (metamorph enum_3713)
_p("skillpetfish",            13320, "skillpet_fish",            6722,
   "Heron",                source="Fishing",
   mg="enum_3713", ins="pet_insurance_skillpetfish", pickup_op=4)
_p("skillpetfish_tempoross",  25600, "skillpet_fish_tempoross", 10636,
   "Great blue heron",     source="Fishing",
   mg="enum_3713", ins="pet_insurance_skillpetfish", pickup_op=4)

# Rock Golem — Mining (metamorph enum_1691)
_p("skillpetmining",             13321, "skillpet_mining_default",  7451,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_tin",         21187, "skillpet_mining_tin",      7452,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_copper",     21188, "skillpet_mining_copper",    7453,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_iron",       21189, "skillpet_mining_iron",      7454,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_blurite",    21190, "skillpet_mining_blurite",   7455,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_silver",     21191, "skillpet_mining_silver",    7642,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_coal",       21192, "skillpet_mining_coal",      7643,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_gold",       21193, "skillpet_mining_gold",      7644,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_mithril",    21194, "skillpet_mining_mithril",   7645,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_granite",    21195, "skillpet_mining_granite",   7646,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_adamantite", 21196, "skillpet_mining_adamantite", 7647,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_runite",     21197, "skillpet_mining_runite",    7648,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_amethyst",   21340, "skillpet_mining_amethyst",  7711,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_lovakite",   21358, "skillpet_mining_lovakite",  7739,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_elemental",  21359, "skillpet_mining_elemental", 7740,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_daeyalt",    21360, "skillpet_mining_daeyalt",   7741,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_lead",       31276, "skillpet_mining_lead",     14923,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_rubium",     31277, "skillpet_mining_rubium",   14924,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")
_p("skillpetmining_nickel",     31278, "skillpet_mining_nickel",   14925,
   "Rock Golem",            source="Mining",
   mg="enum_1691", ins="pet_insurance_skillpetmining")

# Beaver — Woodcutting (metamorph enum_3754)
_p("skillpetwc",              13322, "skillpetwc",              12181,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_oak",        28229, "skillpet_wc_oak",         12182,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_willow",     28230, "skillpet_wc_willow",      12183,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_maple",      28231, "skillpet_wc_maple",       12184,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_yew",        28232, "skillpet_wc_yew",         12185,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_magic",      28233, "skillpet_wc_magic",       12186,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_redwood",    28234, "skillpet_wc_redwood",     12187,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_teak",       28235, "skillpet_wc_teak",        12188,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_mahogany",   28236, "skillpet_wc_mahogany",    12189,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_arctic",     28237, "skillpet_wc_arctic",      12190,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_pheasant",   28669, "skillpet_wc_pheasant",    12549,
   "Pheasant",              source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_fox",        28670, "skillpet_wc_fox",         12550,
   "Fox",                   source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_camphor",    31279, "skillpet_wc_camphor",     14926,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_ironwood",   31280, "skillpet_wc_ironwood",    14927,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_jatoba",     31281, "skillpet_wc_jatoba",      14928,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)
_p("skillpet_wc_rosewood",   31282, "skillpet_wc_rosewood",    14929,
   "Beaver",                source="Woodcutting",
   mg="enum_3754", ins="pet_insurance_skillpetwc", pickup_op=4)

# Baby Chinchompa — Hunter (metamorph enum_1689)
_p("skillpethunter_red",    13323, "skillpet_hunter_red",      6756,
   "Baby Chinchompa",      source="Hunter",
   mg="enum_1689", ins="pet_insurance_skillpethunter", pickup_op=4)
_p("skillpethunter_grey",   13324, "skillpet_hunter_grey",     6757,
   "Baby Chinchompa",      source="Hunter",
   mg="enum_1689", ins="pet_insurance_skillpethunter", pickup_op=4)
_p("skillpethunter_black",  13325, "skillpet_hunter_black",    6758,
   "Baby Chinchompa",      source="Hunter",
   mg="enum_1689", ins="pet_insurance_skillpethunter", pickup_op=4)
_p("skillpethunter_gold",   13326, "skillpet_hunter_gold",     6759,
   "Baby Chinchompa",      source="Hunter",
   mg="enum_1689", ins="pet_insurance_skillpethunter", pickup_op=4)

# Giant Squirrel — Agility (metamorph enum_2861)
_p("skillpetagility",      20659, "skillpet_agility",          7351,
   "Giant Squirrel",       source="Agility",
   mg="enum_2861", ins="pet_insurance_skillpetagility", pickup_op=4)
_p("skillpetagility_dark", 24701, "skillpet_agility_dark",     9637,
   "Dark Squirrel",        source="Agility",
   mg="enum_2861", ins="pet_insurance_skillpetagility", pickup_op=4)
_p("skillpetagility_bone", 30151, "skillpet_agility_bone",    14044,
   "Bone Squirrel",        source="Agility",
   mg="enum_2861", ins="pet_insurance_skillpetagility", pickup_op=4)

# Tangleroot — Farming (metamorph enum_2849)
_p("skillpetfarming",         20661, "skillpet_farming",         7352,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")
_p("skillpetfarming_crystal", 24555, "skillpet_farming_crystal", 9497,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")
_p("skillpetfarming_dragon",  24557, "skillpet_farming_dragon",  9498,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")
_p("skillpetfarming_herb",    24559, "skillpet_farming_herb",    9499,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")
_p("skillpetfarming_lily",    24561, "skillpet_farming_lily",    9500,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")
_p("skillpetfarming_redwood", 24563, "skillpet_farming_redwood", 9501,
   "Tangleroot",            source="Farming",
   mg="enum_2849", ins="pet_insurance_skillpetfarming")

# Rocky — Thieving (metamorph enum_2946)
_p("skillpetthieving",        20663, "skillpet_thieving",         7353,
   "Rocky",                 source="Thieving",
   mg="enum_2946", ins="pet_insurance_skillpetthieving")
_p("skillpetthieving_panda",  24847, "skillpet_thieving_panda",   9852,
   "Red",                   source="Thieving",
   mg="enum_2946", ins="pet_insurance_skillpetthieving")
_p("skillpetthieving_tanuki", 24849, "skillpet_thieving_tanuki",  9853,
   "Ziggy",                 source="Thieving",
   mg="enum_2946", ins="pet_insurance_skillpetthieving")

# Rift Guardian — Runecrafting (metamorph enum_1690)
_p("skillpetrunecrafting_fire",   20665, "skillpet_runecrafting_fire",    7354,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_air",    20667, "skillpet_runecrafting_air",     7355,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_mind",   20669, "skillpet_runecrafting_mind",    7356,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_water",  20671, "skillpet_runecrafting_water",   7357,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_earth",  20673, "skillpet_runecrafting_earth",   7358,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_body",   20675, "skillpet_runecrafting_body",    7359,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_cosmic", 20677, "skillpet_runecrafting_cosmic",  7360,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_chaos",  20679, "skillpet_runecrafting_chaos",   7361,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_nature", 20681, "skillpet_runecrafting_nature",  7362,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_law",    20683, "skillpet_runecrafting_law",     7363,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_death",  20685, "skillpet_runecrafting_death",   7364,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_soul",   20687, "skillpet_runecrafting_soul",    7365,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_astral", 20689, "skillpet_runecrafting_astral",  7366,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_blood",  20691, "skillpet_runecrafting_blood",   7367,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_wrath",  21990, "skillpet_runecrafting_wrath",   8028,
   "Rift guardian",         source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")
_p("skillpetrunecrafting_gotr",   26899, "skillpet_runecrafting_gotr",   11428,
   "Greatish guardian",     source="Runecrafting",
   mg="enum_1690", ins="pet_insurance_skillpetrunecraft")

# Phoenix — Wintertodt (metamorph enum_2788)
_p("phoenixpet",         20693, "phoenix_pet",         7370,
   "Phoenix",             source="Wintertodt",
   mg="enum_2788", ins="pet_insurance_phoenixpet", pickup_op=4)
_p("phoenixpet_green",  24483, "phoenix_pet_green",    3081,
   "Phoenix",             source="Wintertodt",
   mg="enum_2788", ins="pet_insurance_phoenixpet", pickup_op=4)
_p("phoenixpet_blue",   24484, "phoenix_pet_blue",     3082,
   "Phoenix",             source="Wintertodt",
   mg="enum_2788", ins="pet_insurance_phoenixpet", pickup_op=4)
_p("phoenixpet_white",  24485, "phoenix_pet_white",    3083,
   "Phoenix",             source="Wintertodt",
   mg="enum_2788", ins="pet_insurance_phoenixpet", pickup_op=4)
_p("phoenixpet_purple", 24486, "phoenix_pet_purple",   3084,
   "Phoenix",             source="Wintertodt",
   mg="enum_2788", ins="pet_insurance_phoenixpet", pickup_op=4)

# Herbi — Herbiboar
_p("herbiboarpet",       21509, "herbiboar_pet",       7760,
   "Herbi",               source="Herbiboar",
   ins="pet_insurance_herbiboar")

# Abyssal protector — Guardians of the Rift
_p("abyssalpet",         26901, "abyssal_pet",        11429,
   "Abyssal protector",   source="Guardians of the Rift",
   ins="pet_insurance_abyssal")

# Soup — Sailing
_p("skillpetsailing",   31283, "skillpet_sailing",    14930,
   "Soup",                source="Sailing",
   ins="pet_insurance_skillpetsailing")


# ── Lookup dicts (built once at import) ────────────────────────────────

BY_ITEM_ID:  dict[int, PetDef]  = {}    # item obj id  → PetDef
BY_NPC_ID:   dict[int, PetDef]  = {}    # follower npc id → PetDef
BY_ITEM_SYM: dict[str, PetDef] = {}    # item sym name → PetDef

for _d in PET_DEFS:
    BY_ITEM_ID[_d.item_id]   = _d
    BY_NPC_ID[_d.npc_id]     = _d
    BY_ITEM_SYM[_d.item]     = _d
del _d


def is_pet_item(item_id: int) -> bool:
    """True if this obj id is a pet item that can be summoned."""
    return item_id in BY_ITEM_ID


def get_by_item(item_id: int) -> PetDef | None:
    """Look up a PetDef by inventory item id."""
    return BY_ITEM_ID.get(item_id)


def get_by_npc(npc_id: int) -> PetDef | None:
    """Look up a PetDef by follower NPC id."""
    return BY_NPC_ID.get(npc_id)


def metamorph_variants(group_key: str) -> list[str]:
    """Return the ordered list of item sym names in a metamorph group."""
    return METAMORPH_GROUPS.get(group_key, [])


def next_metamorph(current_item: str, group_key: str) -> str | None:
    """Given the current item sym and its group, return the next item
    in the cycle (wrapping around). Returns None if not found.
    Does NOT check unlock state — use next_unlocked_metamorph instead."""
    variants = METAMORPH_GROUPS.get(group_key)
    if not variants or current_item not in variants:
        return None
    idx = variants.index(current_item)
    return variants[(idx + 1) % len(variants)]


def is_variant_unlocked(item_sym: str, session) -> bool:
    """Check whether a metamorph variant is available to this player.
    Variants not in MORPH_UNLOCK_VARBITS are always available.
    Variants in the dict require the varbit to be 1."""
    varbit_id = MORPH_UNLOCK_VARBITS.get(item_sym)
    if varbit_id is None:
        return True  # no unlock gate — always available
    pv = getattr(session, "varps", session)
    return pv.get_varbit(varbit_id) == 1


def next_unlocked_metamorph(current_item: str, group_key: str,
                            session) -> str | None:
    """Return the next UNLOCKED variant in the cycle, skipping locked
    ones. Returns None if no other unlocked variant exists."""
    variants = METAMORPH_GROUPS.get(group_key)
    if not variants or current_item not in variants:
        return None
    idx = variants.index(current_item)
    n = len(variants)
    for offset in range(1, n):
        candidate = variants[(idx + offset) % n]
        if is_variant_unlocked(candidate, session):
            return candidate
    return None  # only the current form is unlocked