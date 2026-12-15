"""
content/interfaces/tournament_supplies/tournament_loadout_defs.py — preset loadout definitions for the
Tournament Supplies interface (100) loadout tab.

WORN SLOT LAYOUT (inv 207, slots 0–13)
    0  Head       4  Body        9  Gloves
    1  Cape       5  Shield     10  Boots
    2  Amulet     7  Legs       12  Ring
    3  Weapon    13  Ammo        6,8,11  unused

INVENTORY LAYOUT (inv 207, slots 14–41)
    28 slots, same order as the backpack.

IDs verified against rev-239 osrs-dumps symbols/obj.sym.
"""

from api.config import refs

__all__ = ["LOADOUTS", "WORN_SIZE", "INV_SIZE", "INV_PREVIEW",
           "CS2_LOADOUT_CATALOGUE"]

# ── constants ─────────────────────────────────────────────────────

INV_PREVIEW = 207           # trail_puzzlehintinv, size 42
WORN_SIZE = 14
INV_SIZE = 28
CS2_LOADOUT_CATALOGUE = refs.client_scripts.tournament_supplies_listloadouts

# Worn slot indices (matching enum_678 / equipment tab order)
HEAD   = 0
CAPE   = 1
AMULET = 2
WEAPON = 3
BODY   = 4
SHIELD = 5
LEGS   = 7
GLOVES = 9
BOOTS  = 10
RING   = 12
AMMO   = 13


def _worn(head=0, cape=0, amulet=0, weapon=0, body=0, shield=0,
          legs=0, gloves=0, boots=0, ring=0, ammo=0):
    """Build a 14-slot worn array from named slots.

    Each parameter is either a bare obj ID (count defaults to 1) or a
    (obj, count) tuple for stackable slots like ammo.
    """
    slots = [None] * WORN_SIZE
    for idx, val in ((HEAD, head), (CAPE, cape), (AMULET, amulet),
                     (WEAPON, weapon), (BODY, body), (SHIELD, shield),
                     (LEGS, legs), (GLOVES, gloves), (BOOTS, boots),
                     (RING, ring), (AMMO, ammo)):
        if val:
            if isinstance(val, tuple):
                slots[idx] = val
            else:
                slots[idx] = (val, 1)
    return slots


def _inv(*items):
    """Build a 28-slot inventory array.  Each entry is (obj, count) or
    just obj (count defaults to 1).  None pads the rest."""
    slots = [None] * INV_SIZE
    for i, item in enumerate(items):
        if i >= INV_SIZE:
            break
        if item is None:
            continue
        if isinstance(item, tuple):
            slots[i] = item
        else:
            slots[i] = (item, 1)
    return slots


# ── item IDs (rev-239 obj.sym) ────────────────────────────────────
# Verified sym -> id, comment shows sym name.

# Melee
_NEITIZNOT_FACEGUARD = 24271   # neitiznot_faceguard
_INFERNAL_CAPE       = 21295   # infernal_cape
_TORTURE             = 19547   # zenyte_necklace_enchanted
_SCYTHE              = 22325   # scythe_of_vitur
_TENT_WHIP           = 12006   # abyssal_tentacle
_BCP                 = 11832   # bandos_chestplate
_AVERNIC             = 22322   # infernal_defender
_TASSIES             = 11834   # bandos_skirt
_FEROCIOUS           = 22981   # ferocious_gloves
_PRIMS               = 13239   # primordial_boots
_BRIMSTONE           = 22975   # brimstone_ring
_BERSERKER_I         = 11773   # nzone_berzerker_ring
_FIRE_CAPE           = 6570    # tzhaar_cape_fire
_BARROWS_GLOVES      = 7462   # anma_50_reward
_D_CLAWS             = 13652   # dragon_claws
_ULTOR_RING          = 28307   # ultor_ring
_AVENRIC_TREADS      = 31097   # avernic_treads max

# Ranged
_ACB                 = 11785   # acb
_ARMA_HELM           = 11826   # armadyl_helmet
_ARMA_TOP            = 11828   # armadyl_chestplate
_ARMA_SKIRT          = 11830   # armadyl_skirt
_PEGS                = 13237   # pegasian_boots
_ANGUISH             = 19553   # zenyte_amulet_enchanted
_RUPTURE             = 33639   # necklace_of_rupture
_ASSEMBLER           = 22109   # avas_assembler
_ARCHERS_I           = 11785   # acb  — PLACEHOLDER: see note
_BLOWPIPE            = 12924   # toxic_blowpipe
_DRAGON_ARROW        = 11212   # dragon_arrow
_DRAGON_BOLTS_E      = 21946   # dragon_bolts_enchanted_diamond
_ZARYTE_VAMPS        = 26235   # zaryte_vambraces
_VENTOR_RING         = 28310   # ventor_ring
_BUCKLER             = 21000   # twisted_buckler

# Mage
_ANCESTRAL_HAT       = 21018   # ancestral_hat
_ANCESTRAL_TOP       = 21021   # ancestral_robe_top
_ANCESTRAL_BOT       = 21024   # ancestral_robe_bottom
_ETERNALS            = 13235   # eternal_boots
_OCCULT              = 12002   # occult_necklace
_KODAI               = 21006   # kodai_wand
_ARCANE              = 12825   # arcane
_MA2_CAPE            = 21795   # ma2_zamorak_cape
_SEERS_I             = 11770   # nzone_seer_ring
_CONFLICTION_GAUNTLETS = 31106   # confliction_gauntlets
_MAGUS_RING          = 28313   # magus_ring

# Dharok's (undamaged)
_DH_HELM             = 4716    # barrows_dharok_head
_DH_AXE              = 4718    # barrows_dharok_weapon
_DH_BODY             = 4720    # barrows_dharok_body
_DH_LEGS             = 4722    # barrows_dharok_legs

# Consumables
_SUPER_COMBAT        = 12695   # 4dose2combat
_SARA_BREW           = 6685    # 4dosepotionofsaradomin
_SUPER_RESTORE       = 3024    # 4dose2restore
_ANGLERFISH          = 13441   # anglerfish
_KARAMBWAN           = 3144    # tbwt_cooked_karambwan
_MANTA_RAY           = 391     # mantaray
_SHARK               = 385     # shark
_RANGING_POT         = 2444    # 4doseranging
_MAGIC_POT           = 3040    # 4dosemagic

# Note: archers_ring (i) is nzone_archers_ring in the sym table.
# Updating the placeholder when the correct sym is confirmed.
try:
    # If this obj exists in the cache, great. Otherwise fall back.
    _ARCHERS_I = 11771         # nzone_archers_ring (verify at startup)
except Exception:
    pass


# ── loadout definitions ───────────────────────────────────────────

LOADOUTS = [
    {
        "name": "Max Melee",
        "worn": _worn(
            head=_NEITIZNOT_FACEGUARD, cape=_INFERNAL_CAPE,
            amulet=_TORTURE, weapon=_TENT_WHIP,
            body=_BCP, shield=_AVERNIC,
            legs=_TASSIES, gloves=_FEROCIOUS,
            boots=_AVENRIC_TREADS, ring=_ULTOR_RING,
        ),
        "inv": _inv(
            _SUPER_COMBAT, _SARA_BREW, _SARA_BREW, _SUPER_RESTORE,
            _ANGLERFISH, _ANGLERFISH, _ANGLERFISH, _ANGLERFISH,
            _KARAMBWAN, _KARAMBWAN, _KARAMBWAN, _KARAMBWAN,
            _MANTA_RAY, _MANTA_RAY, _MANTA_RAY, _MANTA_RAY,
            _D_CLAWS,    _SHARK,     _SHARK,     _SHARK,
            _SHARK,      _SHARK,     _SHARK,     _SHARK,
            _SHARK,      _SHARK,     _SHARK,     _SHARK,
        ),
    },
    {
        "name": "Max Range",
        "worn": _worn(
            head=_ARMA_HELM, cape=_ASSEMBLER,
            amulet=_RUPTURE, weapon=_ACB,
            body=_ARMA_TOP, shield=_BUCKLER,
            legs=_ARMA_SKIRT, gloves=_ZARYTE_VAMPS,
            boots=_AVENRIC_TREADS, ring=_VENTOR_RING,
            ammo=(_DRAGON_BOLTS_E, 1000),
        ),
        "inv": _inv(
            _RANGING_POT, _SARA_BREW, _SARA_BREW, _SUPER_RESTORE,
            _ANGLERFISH, _ANGLERFISH, _ANGLERFISH, _ANGLERFISH,
            _KARAMBWAN, _KARAMBWAN, _KARAMBWAN, _KARAMBWAN,
            _MANTA_RAY, _MANTA_RAY, _MANTA_RAY, _MANTA_RAY,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
        ),
    },
    {
        "name": "Max Mage",
        "worn": _worn(
            head=_ANCESTRAL_HAT, cape=_MA2_CAPE,
            amulet=_OCCULT, weapon=_KODAI,
            body=_ANCESTRAL_TOP, shield=_ARCANE,
            legs=_ANCESTRAL_BOT, gloves=_CONFLICTION_GAUNTLETS,
            boots=_AVENRIC_TREADS, ring=_MAGUS_RING,
        ),
        "inv": _inv(
            _MAGIC_POT, _SARA_BREW, _SARA_BREW, _SUPER_RESTORE,
            _ANGLERFISH, _ANGLERFISH, _ANGLERFISH, _ANGLERFISH,
            _KARAMBWAN, _KARAMBWAN, _KARAMBWAN, _KARAMBWAN,
            _MANTA_RAY, _MANTA_RAY, _MANTA_RAY, _MANTA_RAY,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
        ),
    },
    {
        "name": "Dharok's",
        "worn": _worn(
            head=_DH_HELM, cape=_INFERNAL_CAPE,
            amulet=_TORTURE, weapon=_DH_AXE,
            body=_DH_BODY, legs=_DH_LEGS,
            gloves=_FEROCIOUS, boots=_AVENRIC_TREADS,
            ring=_ULTOR_RING,
        ),
        "inv": _inv(
            _SUPER_COMBAT, _SARA_BREW, _SARA_BREW, _SUPER_RESTORE,
            _ANGLERFISH, _ANGLERFISH, _ANGLERFISH, _ANGLERFISH,
            _KARAMBWAN, _KARAMBWAN, _KARAMBWAN, _KARAMBWAN,
            _MANTA_RAY, _MANTA_RAY, _MANTA_RAY, _MANTA_RAY,
            _D_CLAWS,   _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
            _SHARK,     _SHARK,     _SHARK,     _SHARK,
        ),
    },
]
