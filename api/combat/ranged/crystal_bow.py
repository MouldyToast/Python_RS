"""Crystal weapon definitions from TSPS ranged/CrystalBow.ts."""

from api.combat.ranged.ranged_data import BOW_OF_FAERDHINEN_ARROWS

INACTIVE_BOW_OF_FAERDHINEN = 25862
BOW_OF_FAERDHINEN = 25865


SHOTS_META = "crystal-bow:shots-in-stage"
SHOTS_PER_STAGE = 250
_STAGES = tuple(zip(range(4214, 4224), range(11749, 11759)))
_STAGE_INDEX = {item: index for index, pair in enumerate(_STAGES) for item in pair}
_ATTACK = (100, 100, 96, 92, 88, 84, 80, 76, 72, 68)
_STRENGTH = (78, 78, 76, 74, 72, 70, 68, 66, 64, 62)


def stage_bonuses(item_id):
    index = _STAGE_INDEX.get(item_id)
    return None if index is None else (_ATTACK[index], _STRENGTH[index])


def spend_crystal_shot(item):
    """Keep the counter on the bow so switching equipment cannot reset it."""
    from engine.game.item import item_meta, item_stack

    item_id, count = item[:2]
    index = _STAGE_INDEX.get(item_id)
    if index is None:
        return item
    meta = dict(item_meta(item) or {})
    shots = meta.pop(SHOTS_META, 0) + 1
    if shots < SHOTS_PER_STAGE:
        meta[SHOTS_META] = shots
    else:
        imbued = int(item_id == _STAGES[index][1])
        next_pair = _STAGES[index + 1] if index + 1 < len(_STAGES) else (4212, 11748)
        item_id = next_pair[imbued]
    return item_stack(item_id, count, meta)
