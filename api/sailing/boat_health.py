"""Current and maximum HP in the existing per-boat saved varbit families.

TSPS BoatVarbits.Sailing.js projects current HP as fitted maximum less
damage. Keep that invariant when the fitted maximum changes, without
moving health between owners or slots.
"""
from api.config import refs
from content.skills.sailing.sailing_defs import stored_boat_hp_varbit


def stored_max_hp_varbit(slot):
    if not 1 <= slot <= 5:
        raise ValueError("invalid boat slot")
    return refs.varbits.sailing_boat_1_stored_maxhp + slot - 1


def current_boat_hp(varps, slot, fitted_max):
    current = varps.get_varbit(stored_boat_hp_varbit(slot))
    previous_max = varps.get_varbit(stored_max_hp_varbit(slot))
    if previous_max <= 0:
        # Old Python_RS saves wrote current HP only when repaired. No
        # stored HP/max pair means an untouched boat, not a capsize.
        return min(current, fitted_max) if current > 0 else fitted_max
    damage = max(0, previous_max - current)
    return max(0, fitted_max - damage)


def store_boat_hp(varps, slot, current, fitted_max):
    if not 0 <= current <= fitted_max or fitted_max <= 0:
        raise ValueError("invalid boat health")
    varps.set_varbit(stored_boat_hp_varbit(slot), current)
    varps.set_varbit(stored_max_hp_varbit(slot), fitted_max)


def sync_boat_hp(varps, slot, fitted_max, *, new_boat=False):
    current = fitted_max if new_boat else current_boat_hp(varps, slot, fitted_max)
    store_boat_hp(varps, slot, current, fitted_max)
    return current
