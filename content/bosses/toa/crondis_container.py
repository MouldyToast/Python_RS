import random

from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from engine.game.inv import _get_inv, inv_count, inv_remove, inv_send
from engine.game.item import item_meta, item_stack


CONTAINER = 27295
CAPACITY = 100
SPILL_SOUND = 2401


def held_slot(player):
    return next((i for i, item in enumerate(_get_inv(player)) if item and item[0] == CONTAINER), None)


def water(player, slot):
    inv = _get_inv(player)
    if slot is None or not inv.matches(slot, CONTAINER):
        return 0
    return (item_meta(inv[slot]) or {}).get("water", 0)


def set_water(player, slot, amount):
    inv = _get_inv(player)
    if slot is None or not inv.matches(slot, CONTAINER):
        return False
    item = inv[slot]
    meta = dict(item_meta(item) or {})
    if amount:
        meta["water"] = amount
    else:
        meta.pop("water", None)
    inv[slot] = item_stack(*item, meta)
    inv_send(player, inv)
    return True


def check(session, slot, **_):
    if _get_inv(session).matches(slot, CONTAINER):
        mes(session, f"The container holds {water(session, slot)}/{CAPACITY} units of water.")


def empty(session, slot, **_):
    if set_water(session, slot, 0):
        mes(session, "You empty the water container.")


def spill(player):
    slot = held_slot(player)
    amount = water(player, slot)
    if amount <= 0:
        return
    remaining = amount - amount * 16 // 100 if random.randrange(20) == 0 else (amount + 1) // 2
    set_water(player, slot, remaining)
    mes(player, "Water spills out of your container.")
    _synth_sound(player, SPILL_SOUND)


def bite(player):
    slot = held_slot(player)
    amount = water(player, slot)
    if amount > 0:
        set_water(player, slot, max(0, amount - 10) if amount < 15 else (amount + 1) // 2)


def remove_all(player):
    inv = _get_inv(player)
    count = inv_count(inv, CONTAINER)
    if count:
        inv_remove(inv, CONTAINER, count)
        inv_send(player, inv)
