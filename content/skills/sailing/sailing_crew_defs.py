"""
content/skills/sailing/sailing_crew_defs.py — Crewmate system data.

Prepared evidence for crew slot and assignment protocol. It has no
hiring or assignment consumer. Packed identities and stats live in
api/sailing/crew_tables.py (table 173).

Extracted from RuneLite sailing plugin v1.8.3 (LlemonDuck):
  CrewmateIndex, CrewmateTracker, CrewmateAssignment, Crewmate model.

"""

from typing import Dict, List, Optional, Tuple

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
