import random
from functools import partial

from api.obj_plugin.obj_take import take_ground_obj
from api.player_output.dialogs import held_choice_dialog
from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_obj
from content.bosses.toa.toa_scaling import EncounterStage
from engine.game.inv import _get_inv, inv_count, inv_remove, inv_send
from engine.game.item import item_meta, item_stack


CONTAINER = 27295
CAPACITY = 100
SPILL_SOUND = 2401
PICKUP = 827
SUPPLIES = ((3938, 5287), (3934, 5273))


def register(bus, server, instance_for):
    on_op_obj(bus, 3, CONTAINER, partial(take, server, instance_for))
    on_op_held(bus, 1, CONTAINER, check)
    on_op_held(bus, 2, CONTAINER, empty)


def take(server, instance_for, session, info, **_):
    instance = instance_for(session)
    if instance is None or instance.toa_raid.current_room != "crondis":
        return
    raid = instance.toa_raid
    if raid.room_states["crondis"].stage == EncounterStage.COMPLETED:
        mes(session, "You don't need a container right now.")
        return
    obj = info.get("ground_obj")
    if not any(source is obj for source in raid.game_state["crondis"]["containers"]):
        return
    if held_slot(session) is not None:
        mes(session, "You already have a container.")
        return
    if take_ground_obj(server, session, obj, repeatable=True):
        session.player_info_state.set_sequence(PICKUP)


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
    inv = _get_inv(session)
    if not inv.matches(slot, CONTAINER):
        return
    if water(session, slot) <= 0:
        mes(session, "It's already empty.")
        return

    def confirm(current, answer):
        if answer == 1 and set_water(session, current, 0):
            mes(session, "You empty your water container.")

    held_choice_dialog(session, inv[slot], "Empty water container",
                       ("Yes, empty water container.", "No."), confirm)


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
