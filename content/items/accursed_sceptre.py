"""The Accursed and Thammaron's sceptres from TSPS AccursedSceptre.plugin.js."""

from random import randint

from api.config import refs
from api.areas.wilderness import is_in_location
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.inv_plugin.combat_equipment_ops import _confirm_destroy, after_equipment_change
from api.parsers.powered_staff_definitions import (
    cast_profile, item_id, item_pairs, staff_definition,
)
from api.player_output.dialogs import item_statement
from api.player_output.output import _flush_varps, _send, _synth_sound
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn, on_player_logout
from api.stats.stats import STAT_MAGIC, xp_for_level
from content.items.powered_staff import PRESET_TEXT, PoweredStaff, refund_resources, restricted
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_count, inv_remove, inv_send
from engine.game.item import item_meta, item_stack
from net.interface_output import trigger_on_dialog_abort

_DEFINITION = staff_definition("accursedSceptre")
_CAST = cast_profile("accursedSceptre")
(ACCURSED, ACCURSED_U), (THAMMARONS, THAMMARONS_U) = item_pairs(_DEFINITION["builtInPairs"])
(ACCURSED_A, ACCURSED_AU), (THAMMARONS_A, THAMMARONS_AU) = item_pairs(_DEFINITION["autocastPairs"])
BUILT_IN = {ACCURSED: ACCURSED_U, THAMMARONS: THAMMARONS_U}
AUTOCAST = {ACCURSED_A: ACCURSED_AU, THAMMARONS_A: THAMMARONS_AU}
UNCHARGED_BY_CHARGED = BUILT_IN | AUTOCAST
CHARGED_BY_UNCHARGED = {empty: active for active, empty in UNCHARGED_BY_CHARGED.items()}
SWAP = dict(zip((ACCURSED, ACCURSED_U, THAMMARONS, THAMMARONS_U),
                (ACCURSED_A, ACCURSED_AU, THAMMARONS_A, THAMMARONS_AU)))
SWAP.update({other: original for original, other in SWAP.items()})
ACCURSED_FORMS = {ACCURSED, ACCURSED_U, ACCURSED_A, ACCURSED_AU}
CHARGES_KEY = _DEFINITION["chargesKey"]
DEPOSIT_META = "accursed-sceptre-deposit"
UNPAID_META = "accursed-sceptre-unpaid"
ETHER, SKULL = item_id(_DEFINITION["ether"]), item_id(_DEFINITION["skull"])
ACTIVATION_ETHER = _DEFINITION["activationEther"]
MAX_CHARGES = _DEFINITION["maxCharges"]
DISMANTLE_ETHER = _DEFINITION["dismantleEther"]
BUSY_VARBIT = refs.varbits.busy
WILDERNESS_MULTIPLIER = _DEFINITION["wildernessMultiplier"]
NO_ETHER = "There is not enough revenant ether left powering your sceptre."


def replace_item(item, obj_id=None, **changes):
    meta = dict(item_meta(item) or {})
    for key, value in changes.items():
        if value is None:
            meta.pop(key, None)
        else:
            meta[key] = value
    return item_stack(item[0] if obj_id is None else obj_id, item[1], meta)


def charges(item):
    value = (item_meta(item) or {}).get(CHARGES_KEY, 0)
    return min(MAX_CHARGES, max(0, value)) if type(value) is int else 0


def wilderness_target(target):
    return is_in_location(target.cur_x, target.cur_z, target.level)


def passive_staff(session, target):
    item = session.worn[WEARPOS_RIGHTHAND]
    if item is None or item[0] not in UNCHARGED_BY_CHARGED:
        return False
    if not charges(item) and getattr(session, "accursed_sceptre_paid_item", None) is not item:
        return False
    return wilderness_target(target)


def spell_cast(session, target, tick):
    """A committed spellbook cast pays once for the Wilderness passive."""
    item = session.worn[WEARPOS_RIGHTHAND]
    if item is None or item[0] not in UNCHARGED_BY_CHARGED or not wilderness_target(target):
        return
    previous_tick, previous_item = getattr(session, "accursed_sceptre_payment", (None, None))
    if previous_tick == tick:
        if previous_item is item:
            session.accursed_sceptre_paid_item = item
        return
    if not charges(item):
        return
    left = charges(item) - 1
    updated = replace_item(item, **{CHARGES_KEY: left or None})
    session.worn[WEARPOS_RIGHTHAND] = updated
    session.accursed_sceptre_payment = tick, updated
    session.accursed_sceptre_paid_item = updated


def finish_spell_cast(session):
    if getattr(session, "accursed_sceptre_paid_item", None) is not None:
        session.accursed_sceptre_paid_item = None


class AccursedSceptre(PoweredStaff):
    pairs = tuple(UNCHARGED_BY_CHARGED.items())
    charges_key = CHARGES_KEY
    max_charges = MAX_CHARGES
    swap_when_empty = _CAST["swap_when_empty"]
    no_charges_message = NO_ETHER
    cast_animation = _CAST["cast_animation"]
    travel_graphic = _CAST["travel_graphic"]
    projectile = _CAST["projectile"]
    impact_at_landing = _CAST["impact_at_landing"]
    impact_graphic = _CAST["impact_graphic"]
    impact_sound = _CAST["impact_sound"]

    def charge_used(self, session):
        session.accursed_sceptre_payment = self.server.tick, session.worn[WEARPOS_RIGHTHAND]

    def base_max_hit(self, session):
        staff = session.worn[WEARPOS_RIGHTHAND]
        offset = 6 if staff[0] in ACCURSED_FORMS else 8
        return max(0, session.stats[STAT_MAGIC][0] // 3 - offset)

    def hit_delay(self, distance, _end):
        return 1 + (1 + distance) // 3

    def roll_accuracy(self, session, target, style, special=False):
        # This cast has already spent its charge, so its final charge still gets the passive.
        multiplier = WILDERNESS_MULTIPLIER if wilderness_target(target) else 1.0
        return self.manager.roll_staff_accuracy(
            session, target, style, 1.5 if special else 1.0, final_multiplier=multiplier)

    def roll_accurate_hit(self, session, target, maximum, special=False):
        multiplier = WILDERNESS_MULTIPLIER if wilderness_target(target) else 1.0
        maximum = self.manager.calculate_staff_max_hit(session, target, maximum, multiplier)
        if special:
            maximum = maximum * 3 // 2
        return max(int(maximum > 0), randint(0, maximum)), False

    @staticmethod
    def can_equip(session, item, result):
        level = (_DEFINITION["accursedLevelRequired"] if item[0] in ACCURSED_FORMS
                 else _DEFINITION["thammaronsLevelRequired"])
        if session.stats[STAT_MAGIC][1] < xp_for_level(level) * 100:
            result["allow"] = False
            mes(session, f"You need a Magic level of at least {level} to wear this.")

    @staticmethod
    def check(session, slot=None, wearpos=None, **_):
        item = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        mes(session, f"Your sceptre has {charges(item):,} charges left powering it.")

    def swap(self, session, slot=None, wearpos=None, **_):
        if wearpos is not None:
            item = session.worn[wearpos]
            session.worn[wearpos] = replace_item(item, SWAP[item[0]])
            after_equipment_change(self.server.combat_system.equip_ctx, session)
        else:
            inv = _get_inv(session)
            item = inv[slot]
            inv[slot] = replace_item(item, SWAP[item[0]])
            inv_send(session, inv)
            inv_send(session, session.worn)

    def charge_sceptre(self, session, first_slot, **_):
        inv = _get_inv(session)
        item = inv[first_slot]
        activated = item[0] in UNCHARGED_BY_CHARGED
        deposit = 0 if activated else ACTIVATION_ETHER
        ether = inv_count(inv, ETHER)
        if ether < deposit:
            mes(session, "You need 1,000 revenant ether to activate the weapon.")
            return
        most = min(ether - deposit, MAX_CHARGES - charges(item))
        if activated and most == 0:
            mes(session, "Your sceptre cannot hold any more ether.")
            return

        def submit(amount):
            self.close_charge_prompt(session)
            self.add_ether(session, inv, item, amount)

        self.close_charge_prompt(session)
        session.varps.set_varbit(BUSY_VARBIT, 1)
        _flush_varps(session)
        count_dialog(session, f"How many ether would you like to add? (0 - {most:,})", submit)
        session.accursed_sceptre_prompt = submit

    @staticmethod
    def close_charge_prompt(session, **_):
        prompt = getattr(session, "accursed_sceptre_prompt", None)
        if prompt is None:
            return
        session.accursed_sceptre_prompt = None
        if session.pending_count_input is prompt:
            session.pending_count_input = None
            _send(session, *trigger_on_dialog_abort(), "abort sceptre ether prompt")
        session.varps.set_varbit(BUSY_VARBIT, 0)
        _flush_varps(session)

    def add_ether(self, session, inv, item, amount):
        slot = next((index for index, held in enumerate(inv) if held is item), None)
        if slot is None:
            return
        activated = item[0] in UNCHARGED_BY_CHARGED
        deposit = 0 if activated else ACTIVATION_ETHER
        ether = inv_count(inv, ETHER)
        current = charges(item)
        added = max(0, min(amount, ether - deposit, MAX_CHARGES - current))
        if ether < deposit or (activated and added <= 0):
            return
        inv_remove(inv, ETHER, deposit + added)
        if not activated:
            item = replace_item(item, CHARGED_BY_UNCHARGED[item[0]], **{DEPOSIT_META: True})
            mes(session, "You use 1,000 ether to activate the weapon.")
        inv[slot] = self.with_charges(item, current + added)
        inv_send(session, inv)
        if added > 0:
            further = "a further " if deposit else ""
            mes(session, f"You add {further}{added:,} revenant ether to your weapon, "
                         f"giving it a total of {current + added:,} charges.")

    def ask_first(self, session, slot, item, title, note, confirm):
        _confirm_destroy(self.server.combat_system.equip_ctx, session, slot, *item,
                         title=title, note=note, confirm=confirm)

    def uncharge(self, session, slot, **_):
        item = _get_inv(session)[slot]
        self.ask_first(session, slot, item, "Are you sure you want to uncharge it?",
                       "If you uncharge this weapon, all the revenant ether will be returned to your inventory.",
                       self.uncharge_now)

    def uncharge_now(self, session, inv, slot, item):
        paid = (item_meta(item) or {}).get(DEPOSIT_META) is True
        returned = charges(item) + (ACTIVATION_ETHER if paid else 0)
        if returned and not refund_resources(inv, self.server, [(ETHER, returned)]):
            mes(session, "You don't have enough inventory space to uncharge your sceptre.")
            return
        changes = {CHARGES_KEY: None, DEPOSIT_META: None}
        if not paid:
            changes[UNPAID_META] = True
        inv[slot] = replace_item(item, UNCHARGED_BY_CHARGED[item[0]], **changes)
        inv_send(session, inv)
        _synth_sound(session, 2381)

    def dismantle(self, session, slot, **_):
        inv = _get_inv(session)
        item = inv[slot]
        if restricted(item):
            mes(session, PRESET_TEXT)
            return
        title = "Are you sure you want to dismantle this weapon?"
        if item[0] in ACCURSED_FORMS:
            self.ask_first(session, slot, item, title, "You will receive its components back.", self.split_now)
            return
        if (item_meta(item) or {}).get(UNPAID_META) is True:
            mes(session, "Your sceptre was never activated with ether, so it cannot be dismantled.")
            return

        def confirm():
            owned_slot = next((index for index, held in enumerate(inv) if held is item), None)
            if owned_slot is not None:
                self.ask_first(session, owned_slot, item, title,
                               "Your weapon will be broken down for <col=ef1020>7500 Revenant ether</col>.",
                               self.dismantle_thammarons_now)

        suffix = "au" if item[0] == THAMMARONS_AU else "u"
        item_statement(session, item[0], f"Thammaron's sceptre ({suffix}) will be dismantled for "
                       "<col=ef1020>7500<br><col=ef1020>Revenant ether</col>.", confirm, announce=False)

    def split_now(self, session, inv, slot, item):
        if not inv.has_free_space():
            mes(session, "You don't have enough inventory space to do that.")
            return
        thammarons = THAMMARONS_AU if item[0] == ACCURSED_AU else THAMMARONS_U
        inv[slot] = replace_item(item, thammarons)
        inv_add(inv, self.server, SKULL)
        inv_send(session, inv)

    def dismantle_thammarons_now(self, session, inv, slot, item):
        inv[slot] = None
        if not refund_resources(inv, self.server, [(ETHER, DISMANTLE_ETHER)]):
            inv[slot] = item
            mes(session, "You don't have enough inventory space to dismantle your sceptre.")
            return
        inv_send(session, inv)


class AccursedSceptrePlugin(PluginScript):
    def startup(self, bus, server):
        sceptre = AccursedSceptre(server)
        for obj_id in BUILT_IN.keys() | BUILT_IN.values():
            server.weapon_repo.register(obj_id, sceptre)
        for obj_id in SWAP:
            bus.subscribe("can_equip", obj_id, sceptre.can_equip)
            on_op_held_u(bus, obj_id, ETHER, sceptre.charge_sceptre)
            on_op_held(bus, 4, obj_id, sceptre.swap)
            on_op_worn(bus, 3, obj_id, sceptre.swap)
            if obj_id in UNCHARGED_BY_CHARGED:
                on_op_held(bus, 3, obj_id, sceptre.check)
                on_op_held(bus, 5, obj_id, sceptre.uncharge)
                on_op_worn(bus, 2, obj_id, sceptre.check)
            else:
                on_op_held(bus, 3, obj_id, sceptre.dismantle)
                on_op_worn(bus, 2, obj_id, sceptre.swap)
        bus.subscribe_unbound("dialog_close", sceptre.close_charge_prompt)
        on_player_logout(bus, sceptre.close_charge_prompt)
