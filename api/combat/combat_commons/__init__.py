"""
combat_commons — shared combat types, constants, and small data/effect
modules (mirrors OpenRune api/combat/combat-commons).

types.py (Merge 1) holds the merged combat_core + combat_state +
magic_types exports plus the ANIM_PRIO_*/FACE_RESET combat-anim
constants from the dissolved api/npc/npc_death. Everything public is
re-exported here — import from the package:

    from api.combat.combat_commons import CombatState, AttackType, ...

The stable package members (bas_anim_data, defend_anim_data,
combat_effects, dragonfire_protection) keep their own module paths.
"""

from api.combat.combat_commons.types import *          # noqa: F401,F403
from api.combat.combat_commons.types import __all__    # noqa: F401
