"""
content/skills/sailing/sailing_upgrade_defs.py — Boat upgrade tiers.

All loc IDs extracted from RuneLite sailing plugin v1.8.3 (LlemonDuck).
Covers the boat component upgrade system: hull materials, helm metals,
sail materials, cargo hold tiers, and salvaging hooks.

Each facility has 7 tiers across 3 size classes (raft/skiff/sloop).
The loc IDs are what appears on the boat deck — the server places the
correct loc during boarding based on the player's upgrade state.

Install: content/skills/sailing/sailing_upgrade_defs.py
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

# ═══════════════════════════════════════════════════════════════════
# SIZE CLASSES
# ═══════════════════════════════════════════════════════════════════

SIZE_RAFT  = 0
SIZE_SKIFF = 1
SIZE_SLOOP = 2

SIZE_CLASS_NAMES = {0: "raft", 1: "skiff", 2: "sloop"}

# World entity config IDs per size class (from SailingUtil)
WE_TYPE_BY_SIZE = {
    SIZE_RAFT:  1,
    SIZE_SKIFF: 2,
    SIZE_SLOOP: 3,
}


# ═══════════════════════════════════════════════════════════════════
# TIER DEFINITIONS
#
# Each tier is a tuple of loc IDs: (raft, skiff, sloop).
# The index into the tuple matches the SIZE_* constants above.
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class FacilityTier:
    """One upgrade tier for a boat facility."""
    name: str
    ordinal: int            # 0=wood/bronze, 6=rosewood/dragon
    loc_ids: Tuple[int, ...]   # loc IDs per size class (raft, skiff, sloop, ...)

    def loc_for_size(self, size: int) -> Optional[int]:
        if size < len(self.loc_ids):
            return self.loc_ids[size]
        return None


# ── Hull tiers (also identify size class) ────────────────────────

HULL_TIERS = [
    FacilityTier("wood",      0, (59494, 59501, 59508)),
    FacilityTier("oak",       1, (59495, 59502, 59509)),
    FacilityTier("teak",      2, (59496, 59503, 59510)),
    FacilityTier("mahogany",  3, (59497, 59504, 59511)),
    FacilityTier("camphor",   4, (59498, 59505, 59512)),
    FacilityTier("ironwood",  5, (59499, 59506, 59513)),
    FacilityTier("rosewood",  6, (59500, 59507, 59514)),
]

# Reverse: hull loc ID → (tier, size_class)
_HULL_LOOKUP: Dict[int, Tuple[FacilityTier, int]] = {}
for _t in HULL_TIERS:
    for _sz, _loc in enumerate(_t.loc_ids):
        _HULL_LOOKUP[_loc] = (_t, _sz)

def hull_from_loc(loc_id: int) -> Optional[Tuple[FacilityTier, int]]:
    """Return (tier, size_class) for a hull loc ID, or None."""
    return _HULL_LOOKUP.get(loc_id)


# ── Helm tiers ───────────────────────────────────────────────────
# 9 loc IDs per tier (3 size classes × 3 variants per size)

HELM_TIERS = [
    FacilityTier("bronze",  0, (59554,59555,59556, 59576,59577,59578, 59598,59599,59600)),
    FacilityTier("iron",    1, (59557,59558,59559, 59579,59580,59581, 59601,59602,59603)),
    FacilityTier("steel",   2, (59560,59561,59562, 59582,59583,59584, 59604,59605,59606)),
    FacilityTier("mithril", 3, (59563,59564,59565, 59585,59586,59587, 59607,59608,59609)),
    FacilityTier("adamant", 4, (59566,59567,59568, 59588,59589,59590, 59610,59611,59612)),
    FacilityTier("rune",    5, (59569,59570,59571, 59591,59592,59593, 59613,59614,59615)),
    FacilityTier("dragon",  6, (59572,59573,59574, 59594,59595,59596, 59616,59617,59618)),
]

_HELM_LOOKUP: Dict[int, FacilityTier] = {}
for _t in HELM_TIERS:
    for _loc in _t.loc_ids:
        _HELM_LOOKUP[_loc] = _t

def helm_from_loc(loc_id: int) -> Optional[FacilityTier]:
    return _HELM_LOOKUP.get(loc_id)


# ── Sail mast tiers ──────────────────────────────────────────────
# 3 loc IDs per tier (one per size class)

@dataclass(frozen=True)
class SailMastTier:
    """Sail mast tier with speed boost durations."""
    name: str
    ordinal: int
    loc_ids: Tuple[int, int, int]    # (raft, skiff, sloop)
    boost_ticks: Tuple[int, int, int]  # speed boost duration per size

SAIL_MAST_TIERS = [
    SailMastTier("wood",      0, (59530, 59537, 59544), (20, 20, 20)),
    SailMastTier("oak",       1, (59531, 59538, 59545), (22, 22, 22)),
    SailMastTier("teak",      2, (59532, 59539, 59546), (24, 24, 24)),
    SailMastTier("mahogany",  3, (59533, 59540, 59547), (26, 27, 27)),
    SailMastTier("camphor",   4, (59534, 59541, 59548), (30, 30, 30)),
    SailMastTier("ironwood",  5, (59535, 59542, 59549), (33, 33, 33)),
    SailMastTier("rosewood",  6, (59536, 59543, 59550), (36, 36, 36)),
]

_SAIL_MAST_LOOKUP: Dict[int, SailMastTier] = {}
for _t in SAIL_MAST_TIERS:
    for _loc in _t.loc_ids:
        _SAIL_MAST_LOOKUP[_loc] = _t

def sail_mast_from_loc(loc_id: int) -> Optional[SailMastTier]:
    return _SAIL_MAST_LOOKUP.get(loc_id)

# Sail pattern locs (cosmetic — shared across all tiers)
SAIL_PATTERN_LOCS = tuple(range(29506, 29536))  # 29506–29535


# ── Cargo hold tiers ─────────────────────────────────────────────
# 9 loc IDs per tier, capacity varies by size class

@dataclass(frozen=True)
class CargoTier:
    """Cargo hold tier with per-size capacity."""
    name: str
    ordinal: int
    loc_ids: Tuple[int, ...]          # 9 loc IDs (3 size classes × cargo/no_cargo variants)
    capacity: Tuple[int, int, int]    # (raft, skiff, sloop)

CARGO_HOLD_TIERS = [
    CargoTier("wood",      0,
              (60245,60581,60577, 60259,60604,60603, 60273,60630,60629),
              (20,  30,  40)),
    CargoTier("oak",       1,
              (60247,60583,60582, 60261,60606,60605, 60275,60632,60631),
              (30,  45,  60)),
    CargoTier("teak",      2,
              (60249,60586,60584, 60263,60620,60607, 60277,60634,60633),
              (45,  60,  75)),
    CargoTier("mahogany",  3,
              (60251,60590,60588, 60265,60622,60621, 60279,60636,60635),
              (60,  90, 120)),
    CargoTier("camphor",   4,
              (60253,60594,60592, 60267,60624,60623, 60281,60638,60637),
              (80, 120, 160)),
    CargoTier("ironwood",  5,
              (60255,60598,60596, 60269,60626,60625, 60283,60640,60639),
              (105, 150, 210)),
    CargoTier("rosewood",  6,
              (60257,60602,60601, 60271,60628,60627, 60285,60642,60641),
              (120, 180, 240)),
]

_CARGO_LOOKUP: Dict[int, CargoTier] = {}
for _t in CARGO_HOLD_TIERS:
    for _loc in _t.loc_ids:
        _CARGO_LOOKUP[_loc] = _t

def cargo_from_loc(loc_id: int) -> Optional[CargoTier]:
    return _CARGO_LOOKUP.get(loc_id)

# All cargo hold loc IDs (for handler registration)
ALL_CARGO_HOLD_LOCS = set()
for _t in CARGO_HOLD_TIERS:
    ALL_CARGO_HOLD_LOCS.update(_t.loc_ids)


# ── Salvaging hook tiers ─────────────────────────────────────────
# 4 loc IDs per tier

SALVAGING_HOOK_TIERS = [
    FacilityTier("bronze",  0, (60483, 60490, 60497, 60498)),
    FacilityTier("iron",    1, (60484, 60491, 60499, 60500)),
    FacilityTier("steel",   2, (60485, 60492, 60501, 60502)),
    FacilityTier("mithril", 3, (60486, 60493, 60503, 60504)),
    FacilityTier("adamant", 4, (60487, 60494, 60505, 60506)),
    FacilityTier("rune",    5, (60488, 60495, 60507, 60508)),
    FacilityTier("dragon",  6, (60489, 60496, 60509, 60510)),
]

_HOOK_LOOKUP: Dict[int, FacilityTier] = {}
for _t in SALVAGING_HOOK_TIERS:
    for _loc in _t.loc_ids:
        _HOOK_LOOKUP[_loc] = _t

def hook_from_loc(loc_id: int) -> Optional[FacilityTier]:
    return _HOOK_LOOKUP.get(loc_id)