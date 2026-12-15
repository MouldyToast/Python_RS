"""
bas_anim_data.py - per-weapon base animation set (idle/walk/run).

TSPS idle, turn, directional walk and run values are verified against the revision-243 dump.
The legacy item gameplay catalogue supplies stances for items without a TSPS row.

The server sends these 7 seq IDs in the player appearance block
(pBaseAnimationSet in PlayerAppearanceEncoder.kt).  When the
player equips/unequips a weapon the appearance must be rebuilt
with the new BAS.

OpenRune RspCycle.kt BAS priority:
  1. Explicit BAS override (appearance.bas) — prayer/quest effects
  2. Transmog NPC anims
  3. Righthand weapon params (bas_readyanim etc.)
  4. Default human BAS
"""

from functools import cache
import json
from pathlib import Path

from api.parsers.item_gameplay_definitions import load_legacy_item_gameplay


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
    stance = stances.get(righthand_id)
    if stance is not None:
        return stance

    bas = load_legacy_item_gameplay().base_animations(righthand_id)
    if bas is None:
        return DEFAULT_BAS
    # Fill -1 gaps from defaults
    return tuple(b if b != -1 else d for b, d in zip(bas, DEFAULT_BAS))
