"""Sanguinesti staff charging and life leech from TSPS."""

from random import random

from api.parsers.powered_staff_definitions import (
    cast_profile, item_pairs, resource_costs, staff_definition,
)
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from content.consumables.consumables import _heal
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_send

from content.items.powered_staff import (
    PRESET_TEXT, PoweredStaff, plain_amount, refund_resources, restricted, take_plain,
)

_DEFINITION = staff_definition("sanguinestiStaff")
_CAST = cast_profile("sanguinestiStaff")
(BLOOD_RUNE, RUNES_PER_CHARGE), = resource_costs(_DEFINITION["resources"])


class SanguinestiStaff(PoweredStaff):
    pairs = item_pairs(_DEFINITION["pairs"])
    charges_key = _DEFINITION["chargesKey"]
    max_charges = _DEFINITION["maxCharges"]
    minimum_max_hit = _CAST["minimum_max_hit"]
    max_hit_offset = _CAST["max_hit_offset"]
    cast_animation = _CAST["cast_animation"]
    cast_graphic = _CAST["cast_graphic"]
    travel_graphic = _CAST["travel_graphic"]
    impact_graphic = _CAST["impact_graphic"]
    impact_height = _CAST["impact_height"]
    proc_graphic = _CAST["proc_graphic"]
    no_charges_message = "Your Sanguinesti staff has no charges! You need to charge it with blood runes."
    ran_out_message = "Your Sanguinesti staff has run out of charges."

    def roll_accurate_hit(self, session, target, maximum):
        damage = self.manager.roll_staff_max_hit(session, target, maximum)
        proc = random() < 0.2
        return damage + (8 if proc else 0), proc

    def on_hit_landed(self, caster, target, damage, tick, proc):
        if proc:
            _heal(caster, damage // 2)

    def register(self, bus):
        for charged, uncharged in self.pairs:
            for obj in (charged, uncharged):
                self.server.weapon_repo.register(obj, self)
                on_op_held_u(bus, obj, BLOOD_RUNE, self.charge_with_runes)
            on_op_held(bus, 2, uncharged, self.refuse_wield)
            on_op_held(bus, 3, uncharged, self.prompt_charges)
            on_op_held(bus, 3, charged, self.check)
            on_op_held(bus, 4, charged, self.prompt_charges)
            on_op_held(bus, 5, charged, self.uncharge)
            on_op_worn(bus, 2, charged, self.check)

    @staticmethod
    def refuse_wield(session, obj_id, **_):
        name = "Sanguinesti staff" if obj_id == 22481 else "Holy sanguinesti staff"
        mes(session, f"Your {name} (uncharged) has no charges! You can use blood runes to power the staff.")

    def check(self, session, slot=None, wearpos=None, **_):
        staff = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        mes(session, f"Your Sanguinesti staff has {self.charges_of(staff):,} charges remaining.")

    def charge_with_runes(self, session, first_slot, second_slot, **_):
        if restricted(_get_inv(session)[second_slot]):
            mes(session, PRESET_TEXT)
            return
        self.prompt_charges(session, first_slot)

    def prompt_charges(self, session, slot, **_):
        inv = _get_inv(session)
        staff = inv[slot]
        if staff is None or staff[0] not in self.item_ids:
            return
        current = self.charges_of(staff)
        if current == self.max_charges:
            mes(session, "Your Sanguinesti staff is already fully charged.")
            return
        room = self.max_charges - current
        affordable = min(room, plain_amount(inv, BLOOD_RUNE) // RUNES_PER_CHARGE)
        if affordable < 1:
            mes(session, "You need two blood runes for each charge.")
            return

        def apply_charges(amount):
            if inv[slot] is not staff:
                return
            added = min(amount, room, plain_amount(inv, BLOOD_RUNE) // RUNES_PER_CHARGE)
            if added <= 0:
                return
            take_plain(inv, BLOOD_RUNE, added * RUNES_PER_CHARGE)
            inv[slot] = self.with_charges(staff, current + added)
            inv_send(session, inv)
            suffix = "" if added == 1 else "s"
            mes(session, f"You apply {added:,} charge{suffix} to your Sanguinesti staff.")

        count_dialog(session, f"How many charges do you want to apply? (Up to {affordable:,})", apply_charges)

    def uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        staff = inv[slot]
        count = self.charges_of(staff)
        if not count:
            mes(session, "Your Sanguinesti staff has no charges to remove.")
            return
        runes = count * RUNES_PER_CHARGE
        if not refund_resources(inv, self.server, [(BLOOD_RUNE, runes)]):
            mes(session, "Your inventory is too full to hold the blood runes.")
            return
        inv[slot] = self.with_charges(staff, 0)
        inv_send(session, inv)
        mes(session, f"You uncharge your Sanguinesti staff, regaining {runes:,} blood runes.")


class SanguinestiStaffPlugin(PluginScript):
    def startup(self, bus, server):
        SanguinestiStaff(server).register(bus)
