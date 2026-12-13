"""
content/skills/sailing/sailing_encounter_defs.py — Ocean encounters
and sailing side content.

Everything the player runs into while navigating:
  - Random ocean encounters (NPCs that spawn while sailing)
  - Salvaging wrecks (level-gated harvestable shipwrecks)
  - Rapids (navigation hazards gated by helm tier)
  - Lightning clouds (NPC hazard with charge animation)
  - Crystal extractor (boat-mounted facility)
  - Barracuda trials (timed sailing minigame, 3 courses)
  - Speed boost / luff system (chat triggers + duration)

Extracted from RuneLite sailing plugin v1.8.3 (LlemonDuck):
  features/oceanencounters/*, features/navigation/*,
  features/salvaging/*, features/barracudatrials/*,
  features/facilities/SpeedBoostInfoBox + CrystalExtractorHighlight.

NOTE: This file is the authoritative home for all encounter/hazard
data.  sailing_upgrade_defs.py should NOT duplicate these constants —
import from here instead.

Install: content/skills/sailing/sailing_encounter_defs.py
"""

from typing import Dict, FrozenSet, List, Tuple

from api.config import refs

# ═══════════════════════════════════════════════════════════════════
# OCEAN ENCOUNTER NPCs
#
# Random encounters that spawn near the boat while sailing.
# Detected client-side via NPC spawn events.  Each encounter type
# has one or more NPC IDs (variants for different tiers/appearances).
# ═══════════════════════════════════════════════════════════════════

# ── Mysterious Glow ──────────────────────────────────────────────
# Single underwater glow NPC.
NPC_MYSTERIOUS_GLOW = 15115

# ── Ocean Man ────────────────────────────────────────────────────
# Random ocean wanderer NPC.
NPC_OCEAN_MAN = 15116

# ── Giant Clam ───────────────────────────────────────────────────
# Two variants (open/closed or size variants).
NPC_GIANT_CLAM = (15120, 15122)

# ── Clue Turtle ──────────────────────────────────────────────────
# Single NPC — drops a clue scroll.
NPC_CLUE_TURTLE = 15124

# ── Lost Shipment ────────────────────────────────────────────────
# 6 variants (different cargo types or tiers).
NPC_LOST_SHIPMENT = tuple(range(15125, 15131))   # 15125–15130

# ── Clue Casket ──────────────────────────────────────────────────
# 6 variants (one per clue tier: beginner through master + elite).
NPC_CLUE_CASKET = tuple(range(15131, 15137))     # 15131–15136

# ── Castaway ─────────────────────────────────────────────────────
# 14 variants (different character appearances).
NPC_CASTAWAY = tuple(range(15137, 15151))         # 15137–15150


# ── Aggregate sets for handler registration ──────────────────────

ALL_ENCOUNTER_NPCS: FrozenSet[int] = frozenset(
    [NPC_MYSTERIOUS_GLOW, NPC_OCEAN_MAN, NPC_CLUE_TURTLE]
    + list(NPC_GIANT_CLAM)
    + list(NPC_LOST_SHIPMENT)
    + list(NPC_CLUE_CASKET)
    + list(NPC_CASTAWAY)
)

# Name lookup for logging/display
_ENCOUNTER_NAMES: Dict[int, str] = {}
_ENCOUNTER_NAMES[NPC_MYSTERIOUS_GLOW] = "Mysterious Glow"
_ENCOUNTER_NAMES[NPC_OCEAN_MAN] = "Ocean Man"
_ENCOUNTER_NAMES[NPC_CLUE_TURTLE] = "Clue Turtle"
for _npc in NPC_GIANT_CLAM:
    _ENCOUNTER_NAMES[_npc] = "Giant Clam"
for _npc in NPC_LOST_SHIPMENT:
    _ENCOUNTER_NAMES[_npc] = "Lost Shipment"
for _npc in NPC_CLUE_CASKET:
    _ENCOUNTER_NAMES[_npc] = "Clue Casket"
for _npc in NPC_CASTAWAY:
    _ENCOUNTER_NAMES[_npc] = "Castaway"

def encounter_name(npc_id: int) -> str:
    """Return the encounter name for an NPC ID, or 'Unknown'."""
    return _ENCOUNTER_NAMES.get(npc_id, "Unknown")

def is_ocean_encounter(npc_id: int) -> bool:
    """True if this NPC ID is a sailing ocean encounter."""
    return npc_id in ALL_ENCOUNTER_NPCS


# ═══════════════════════════════════════════════════════════════════
# SALVAGING WRECKS
#
# Shipwrecks scattered across the ocean.  Harvestable with salvaging
# hooks (boat facility).  Each wreck has an active (harvestable) and
# depleted (stump) state, both level-gated.
# 8 tiers, sailing levels 15–87.
# ═══════════════════════════════════════════════════════════════════

# loc_id → sailing level required
SALVAGE_WRECKS: Dict[int, int] = {
    60464: 15,
    60466: 26,
    60468: 35,
    60470: 53,
    60472: 64,
    60474: 73,
    60476: 80,
    60478: 87,
}

# Depleted stumps (same tier structure, same levels)
SALVAGE_STUMPS: Dict[int, int] = {
    60465: 15,
    60467: 26,
    60469: 35,
    60471: 53,
    60473: 64,
    60475: 73,
    60477: 80,
    60479: 87,
}

# Paired: active_loc → stump_loc
SALVAGE_WRECK_TO_STUMP: Dict[int, int] = {
    60464: 60465,
    60466: 60467,
    60468: 60469,
    60470: 60471,
    60472: 60473,
    60474: 60475,
    60476: 60477,
    60478: 60479,
}

ALL_SALVAGE_LOCS: FrozenSet[int] = frozenset(
    SALVAGE_WRECKS.keys() | SALVAGE_STUMPS.keys()
)

def salvage_level(loc_id: int) -> int:
    """Return the sailing level needed for a wreck/stump, or 0."""
    return SALVAGE_WRECKS.get(loc_id, SALVAGE_STUMPS.get(loc_id, 0))


# ═══════════════════════════════════════════════════════════════════
# RAPIDS — navigation hazards
#
# Water rapids placed on ocean routes.  Ships take damage if the
# helm tier is below the rapids' gate tier.  The client highlights
# safe vs dangerous rapids based on the boat's equipped helm.
# ═══════════════════════════════════════════════════════════════════

# Rapid type locs → minimum helm tier ordinal to pass safely
#   0=bronze, 1=iron, 2=steel, 3=mithril, 4=adamant, 5=rune, 6=dragon
RAPIDS_HELM_GATE: Dict[int, int] = {
    60352: 1,    # requires iron helm or better
    60353: 3,    # requires mithril helm or better
    60354: 5,    # requires rune helm or better
    # 60355 has no listed requirement (safe/cosmetic variant)
}

# All rapids loc IDs (4 typed + 70 cosmetic/variant)
RAPIDS_TYPED_LOCS = frozenset({60352, 60353, 60354, 60355})
RAPIDS_VARIANT_LOCS = frozenset(range(59376, 59446))  # 59376–59445
ALL_RAPIDS_LOCS: FrozenSet[int] = RAPIDS_TYPED_LOCS | RAPIDS_VARIANT_LOCS

def rapids_helm_requirement(loc_id: int) -> int:
    """Return the minimum helm tier ordinal for a rapids loc, or -1
    if no requirement (safe to pass with any helm)."""
    return RAPIDS_HELM_GATE.get(loc_id, -1)


# ═══════════════════════════════════════════════════════════════════
# LIGHTNING CLOUDS — navigation hazard NPC
# ═══════════════════════════════════════════════════════════════════

NPC_LIGHTNING_CLOUD    = 15490
ANIM_LIGHTNING_CHARGE  = 13141    # plays before strike (danger state)


# ═══════════════════════════════════════════════════════════════════
# CRYSTAL EXTRACTOR — boat-mounted facility
#
# Collects resources while sailing.  Two loc states:
#   active (harvestable) and inactive (depleted/recharging).
# ═══════════════════════════════════════════════════════════════════

LOC_CRYSTAL_EXTRACTOR_ACTIVE   = 59702
LOC_CRYSTAL_EXTRACTOR_INACTIVE = 59703
ANIM_CRYSTAL_HARVEST           = 13177


# ═══════════════════════════════════════════════════════════════════
# BARRACUDA TRIALS — sailing minigame
#
# Three timed sailing courses with three difficulty levels each.
# The player races through checkpoints; completion count is tracked
# in a per-course varp.  Difficulty is selected at the start and
# stored in varbit 18410.
# ═══════════════════════════════════════════════════════════════════

VB_BARRACUDA_DIFFICULTY = refs.varbits.sailing_bt_in_trial
# Values:  0 = not in a trial
#          1 = entering (treated as swordfish)
#          2 = swordfish difficulty
#          3 = shark difficulty
#          4 = marlin difficulty

BARRACUDA_DIFF_SWORDFISH = 2
BARRACUDA_DIFF_SHARK     = 3
BARRACUDA_DIFF_MARLIN    = 4

BARRACUDA_DIFFICULTY_NAMES: Dict[int, str] = {
    2: "Swordfish",
    3: "Shark",
    4: "Marlin",
}

# Per-course definitions
# area = (x, z, width, height) — world area bounding box
# kc_varp = the varp that tracks completion count
# steps = (swordfish_steps, shark_steps, marlin_steps) — checkpoints per difficulty

BARRACUDA_TEMPOR_TANTRUM = {
    "name": "Tempor Tantrum",
    "area": (2944, 2751, 192, 192),
    "kc_varp": 4998,
    "steps": (1, 2, 3),
}

BARRACUDA_JUBBLY_JIVE = {
    "name": "Jubbly Jive",
    "area": (2210, 2880, 278, 192),
    "kc_varp": 4999,
    "steps": (1, 2, 3),
}

BARRACUDA_GWENITH_GLIDE = {
    "name": "Gwenith Glide",
    "area": (2026, 3071, 269, 582),
    "kc_varp": 5000,
    "steps": (3, 5, 8),
}

BARRACUDA_TRIALS: List[dict] = [
    BARRACUDA_TEMPOR_TANTRUM,
    BARRACUDA_JUBBLY_JIVE,
    BARRACUDA_GWENITH_GLIDE,
]

BARRACUDA_KC_VARPS: FrozenSet[int] = frozenset(
    t["kc_varp"] for t in BARRACUDA_TRIALS
)

def barracuda_by_location(x: int, z: int) -> dict:
    """Return the trial dict if (x,z) is inside a trial area, or None."""
    for trial in BARRACUDA_TRIALS:
        ax, az, w, h = trial["area"]
        if ax <= x < ax + w and az <= z < az + h:
            return trial
    return None


# ═══════════════════════════════════════════════════════════════════
# SPEED BOOST / LUFF SYSTEM
#
# Triggered by the sails facility or stored wind motes.
# Duration depends on the sail mast tier (see sailing_upgrade_defs).
# ═══════════════════════════════════════════════════════════════════

LUFF_SPRITE_ID = 7075

# Chat messages that trigger the speed boost timer
MSG_LUFF_SAIL   = "You trim the sails, catching the wind for a burst of speed!"
MSG_LUFF_STORED = "You release the wind mote for a burst of speed!"

# Duration formula:
#   boost_ticks = SailMastTier.boost_ticks[size_class] + 1
# (the +1 accounts for the activation tick itself)
