"""Trident charge recipes and built-in spells from TSPS Trident.plugin.js."""

from dataclasses import dataclass
from random import random

from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_send

from content.items.powered_staff import (
    PRESET_TEXT, PoweredStaff, plain_amount, refund_resources, restricted, take_plain,
)

RUNES = ((560, 1), (562, 1), (554, 5))
COINS = 995
SCALES = 12934


@dataclass(frozen=True)
class Recipe:
    pairs: tuple[tuple[int, int], ...]
    max_charges: int
    swamp: bool = False
    full_ids: tuple[int, ...] = ()


RECIPES = (
    # Full variants precede the refillable variant for the same empty staff.
    Recipe(((11905, 11908), (11907, 11908), (33323, 33434), (33322, 33434)), 2500,
           full_ids=(11905, 33323)),
    Recipe(((12899, 12900), (33314, 33316)), 2500, swamp=True),
    Recipe(((22288, 22290), (33326, 33328)), 20_000),
    Recipe(((22292, 22294), (33318, 33320)), 20_000, swamp=True),
)


class Trident(PoweredStaff):
    charges_key = "trident-charges"
    cast_animation = 11430
    warning_interval = 100
    no_charges_message = "Your trident has no charges! You need to charge it with runes."
    ran_out_message = "Your trident has run out of charges."

    def __init__(self, server, recipe):
        self.pairs = recipe.pairs
        self.max_charges = recipe.max_charges
        self.full_ids = recipe.full_ids
        self.swamp = recipe.swamp
        if recipe.swamp:
            self.name = "Trident of the swamp"
            self.cast_graphic, self.travel_graphic, self.impact_graphic = 665, 1040, 1042
            self.minimum_max_hit, self.max_hit_offset = 4, -2
            self.resources = (*RUNES, (SCALES, 1))
            self.refunds = self.resources
        else:
            self.name = "Trident of the seas"
            self.cast_graphic, self.travel_graphic, self.impact_graphic = 1251, 1252, 1253
            self.minimum_max_hit, self.max_hit_offset = 1, -5
            self.resources = (*RUNES, (COINS, 10))
            self.refunds = RUNES
        super().__init__(server)

    def on_hit_landed(self, caster, target, damage, tick, proc):
        if self.swamp and damage > 0 and random() < 0.25:
            self.server.combat_system.npc_toxins.apply(target, caster, tick, 6, venom=True)

    def register(self, bus):
        for obj_id in self.item_ids:
            self.server.weapon_repo.register(obj_id, self)
            on_op_held(bus, 3, obj_id, self.check)
            on_op_worn(bus, 2, obj_id, self.check)
            if obj_id in self.uncharged_by_charged:
                on_op_held(bus, 4, obj_id, self.uncharge)
            for resource, _ in self.resources:
                on_op_held_u(bus, obj_id, resource, self.charge)

    def check(self, session, slot=None, wearpos=None, **_):
        staff = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        mes(session, f"Your {self.name} has {self.charges_of(staff):,} charges.")

    def charge(self, session, first_slot, second_slot, **_):
        inv = _get_inv(session)
        staff = inv[first_slot]
        if staff is None or staff[0] not in self.item_ids:
            return
        if restricted(inv[second_slot]):
            mes(session, PRESET_TEXT)
            return
        current = self.charges_of(staff)
        room = self.max_charges - current
        if room == 0:
            mes(session, "Your trident cannot hold any more charges.")
            return
        added = min(room, *(plain_amount(inv, obj) // amount for obj, amount in self.resources))
        if added <= 0:
            if all(inv_count(inv, obj) >= amount for obj, amount in self.resources):
                mes(session, PRESET_TEXT)
            else:
                resource = "Zulrah scales" if self.swamp else "coins"
                mes(session, f"You need death runes, chaos runes, fire runes and {resource} to charge this.")
            return
        for obj, amount in self.resources:
            take_plain(inv, obj, amount * added)
        inv[first_slot] = self.with_charges(staff, current + added)
        inv_send(session, inv)
        suffix = "" if added == 1 else "s"
        mes(session, f"You add {added} charge{suffix} to your trident. It now has {current + added} charges.")

    def uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        staff = inv[slot]
        count = self.charges_of(staff)
        if not count:
            mes(session, "Your trident has no charges to remove.")
            return
        refunds = [(obj, amount * count) for obj, amount in self.refunds]
        if not refund_resources(inv, self.server, refunds):
            mes(session, "Your inventory is too full to uncharge your trident.")
            return
        inv[slot] = self.with_charges(staff, 0)
        inv_send(session, inv)
        if self.swamp:
            mes(session, "You uncharge your trident and regain its runes and Zulrah scales.")
        else:
            mes(session, "You uncharge your trident and regain its runes. The coins are not refunded.")


class TridentPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        for recipe in RECIPES:
            Trident(server, recipe).register(bus)
