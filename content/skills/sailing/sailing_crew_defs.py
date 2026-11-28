"""
content/skills/sailing/sailing_crew_defs.py — Crewmate system data.

Covers the full crew management system: hiring, assigning to facilities,
and stat-based effectiveness.  Crewmate definitions live in cache DB
table 173; the server reads them at hire time and tracks active crew
via 5 slot varbits + 5 assignment varbits.

Extracted from RuneLite sailing plugin v1.8.3 (LlemonDuck):
  CrewmateIndex, CrewmateTracker, CrewmateAssignment, Crewmate model.

NOTE: This file is the authoritative home for all crew data.
sailing_task_defs.py should NOT duplicate these constants — import
from here instead.

Install: content/skills/sailing/sailing_crew_defs.py
"""

from typing import Dict, List, Optional, Tuple

# ═══════════════════════════════════════════════════════════════════
# DB TABLE 173 — CREWMATE DEFINITIONS (from cache)
#
# Each crewmate is a row in DB table 173 keyed by a unique integer ID.
# The plugin looks up a crewmate via:
#   client.getDBRowsByValue(173, column=0, tupleIndex=0, value=uniqueId)
# Then reads fields from the matched row.
# ═══════════════════════════════════════════════════════════════════

CREW_DB_TABLE = 173

# Column layout — client.getDBTableField(rowId, column, tupleIndex)
#
#   col  tuple  type     field
#   ───  ─────  ────     ─────
#     0    0    int      unique crewmate ID (the slot varbit value)
#     3    0    int      NPC type ID (for name lookup + model)
#    22    0    int      helmsmanship stat
#    23    0    int      privateering stat
#    24    0    int      deckhandiness stat
CREW_COL_UNIQUE_ID     = (0,  0)
CREW_COL_NPC_ID        = (3,  0)
CREW_COL_HELMSMANSHIP  = (22, 0)
CREW_COL_PRIVATEERING  = (23, 0)
CREW_COL_DECKHANDINESS = (24, 0)


# ═══════════════════════════════════════════════════════════════════
# CREW SLOT VARBITS
#
# 5 crew slots.  Each slot has two varbits:
#   - slot varbit:       holds the crewmate's unique ID (0 = empty)
#   - assignment varbit: holds which facility they're assigned to
#
# When a crewmate is hired, their unique ID is written to the slot
# varbit.  When assigned to a facility, the assignment varbit is set
# to one of the CREW_ASSIGNMENT_* values below.
# ═══════════════════════════════════════════════════════════════════

CREW_SLOTS: List[Tuple[int, int]] = [
    # (slot_varbit, assignment_varbit)
    (19468, 19478),
    (19469, 19479),
    (19470, 19480),
    (19471, 19481),
    (19472, 19482),
]

# Flat lookups
VB_CREW_SLOT_IDS      = frozenset(s[0] for s in CREW_SLOTS)
VB_CREW_ASSIGNMENT_IDS = frozenset(s[1] for s in CREW_SLOTS)
VB_ALL_CREW           = VB_CREW_SLOT_IDS | VB_CREW_ASSIGNMENT_IDS

# Reverse: varbit → slot index
_VB_TO_CREW_SLOT: Dict[int, int] = {}
for _i, (_sv, _av) in enumerate(CREW_SLOTS):
    _VB_TO_CREW_SLOT[_sv] = _i
    _VB_TO_CREW_SLOT[_av] = _i

def crew_slot_for_varbit(varbit_id: int) -> Optional[int]:
    """Return the crew slot index (0–4) for a crew varbit, or None."""
    return _VB_TO_CREW_SLOT.get(varbit_id)

# Slot varbit → assignment varbit
CREW_SLOT_TO_ASSIGNMENT: Dict[int, int] = {s: a for s, a in CREW_SLOTS}


# ═══════════════════════════════════════════════════════════════════
# CREW ASSIGNMENTS
#
# The assignment varbit value determines which boat facility the
# crewmate is working at.  Value 0 = unassigned.
# ═══════════════════════════════════════════════════════════════════

CREW_ASSIGN_UNASSIGNED   = 0
CREW_ASSIGN_SAILS        = 4
CREW_ASSIGN_REPAIRS      = 5
CREW_ASSIGN_WIND_CATCHER = 7
CREW_ASSIGN_HOOK_SKIFF   = 10    # salvaging hook (skiff-sized boats)
CREW_ASSIGN_HOOK_SLOOP_1 = 13    # salvaging hook 1 (sloop-sized boats)
CREW_ASSIGN_HOOK_SLOOP_2 = 14    # salvaging hook 2 (sloop-sized boats)

# Value → name (for logging / debug display)
CREW_ASSIGNMENT_NAMES: Dict[int, str] = {
    0:  "unassigned",
    4:  "sails",
    5:  "repairs",
    7:  "wind_catcher",
    10: "hook_skiff",
    13: "hook_sloop_1",
    14: "hook_sloop_2",
}

# Which assignments are hook positions
CREW_HOOK_ASSIGNMENTS = frozenset({
    CREW_ASSIGN_HOOK_SKIFF,
    CREW_ASSIGN_HOOK_SLOOP_1,
    CREW_ASSIGN_HOOK_SLOOP_2,
})

def assignment_name(value: int) -> str:
    """Return the human name for an assignment varbit value."""
    return CREW_ASSIGNMENT_NAMES.get(value, f"unknown({value})")

def is_hook_assignment(value: int) -> bool:
    """True if this assignment places the crewmate at a salvaging hook."""
    return value in CREW_HOOK_ASSIGNMENTS


# ═══════════════════════════════════════════════════════════════════
# CREWMATE STATS
#
# Each crewmate has three stats read from DB table 173.  These affect
# the effectiveness of the facility they're assigned to.
#
# The stats are integer values (observed range roughly 1–10 in the
# plugin's display, but the actual caps are defined by cache data).
# ═══════════════════════════════════════════════════════════════════

STAT_HELMSMANSHIP  = "helmsmanship"    # col 22 — steering/navigation
STAT_PRIVATEERING  = "privateering"    # col 23 — combat/boarding
STAT_DECKHANDINESS = "deckhandiness"   # col 24 — general crew tasks

CREW_STAT_NAMES = [STAT_HELMSMANSHIP, STAT_PRIVATEERING, STAT_DECKHANDINESS]
