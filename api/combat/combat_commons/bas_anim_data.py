"""Resolve revision-243 weapon movement for the seven player appearance sequences.

PlayerInfoState.render_animations handles transformations and temporary overrides.
"""

from functools import cache
import json
from pathlib import Path


WEAPON_STANCES_PATH = Path(__file__).resolve().parents[3] / "data" / "definitions" / "tsps_weapon_stances.json"

# Default human BAS — seq IDs for unarmed player
# (ready, turn, walk_f, walk_b, walk_l, walk_r, run)
DEFAULT_BAS = (808, 823, 819, 820, 821, 822, 824)


@cache
def _tsps_weapon_stances():
    with WEAPON_STANCES_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    return tuple({int(item_id): tuple(stance) for item_id, stance in data[key].items()}
                 for key in ("stances", "femaleStances"))


def resolve_bas(righthand_id, gender=0):
    """Return the seven appearance sequences for the equipped item."""
    if righthand_id is None:
        return DEFAULT_BAS
    stances, female_stances = _tsps_weapon_stances()
    if gender == 1 and righthand_id in female_stances:
        return female_stances[righthand_id]
    return stances.get(righthand_id, DEFAULT_BAS)
