"""Trident charge recipes and built-in spells from TSPS Trident.plugin.js."""

from dataclasses import dataclass
from random import random

from api.parsers.powered_staff_definitions import (
    cast_profile, item_id, item_pairs, resource_costs, staff_definition,
)
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_send

from content.items.powered_staff import (
    PRESET_TEXT, PoweredStaff, plain_amount, refund_resources, restricted, take_plain,
)

_DEFINITION = staff_definition("trident")
_CAST = cast_profile("trident")
RUNES = resource_costs(_DEFINITION["runes"])
(COINS, _COINS_PER_CHARGE), = resource_costs([_DEFINITION["coins"]])
(SCALES, _SCALES_PER_CHARGE), = resource_costs([_DEFINITION["scales"]])


@dataclass(frozen=True)
class Recipe:
    pairs: tuple[tuple[int, int], ...]
    max_charges: int
    swamp: bool = False
    full_ids: tuple[int, ...] = ()


# Preserve the recipe and pair order: full variants precede the refillable
# variant for the same empty staff, so charging resolves to the latter.
RECIPES = tuple(
    Recipe(item_pairs(recipe["pairs"]), recipe["maxCharges"],
           swamp=recipe["spell"] == "swamp",
           full_ids=tuple(item_id(pair["charged"]) for pair in recipe["pairs"] if pair.get("startsFull")))
    for recipe in _DEFINITION["recipes"]
)


class Trident(PoweredStaff):
    charges_key = _DEFINITION["chargesKey"]
    cast_animation = _CAST["cast_animation"]
    warning_interval = _CAST["warning_interval"]
    no_charges_message = "Your trident has no charges! You need to charge it with runes."
    ran_out_message = "Your trident has run out of charges."

    def __init__(self, server, recipe):
        self.pairs = recipe.pairs
        self.max_charges = recipe.max_charges
        self.full_ids = recipe.full_ids
        self.swamp = recipe.swamp
        spell = cast_profile("trident", "swamp" if recipe.swamp else "seas")
        self.name = spell["name"]
        self.cast_graphic = spell["cast_graphic"]
        self.travel_graphic = spell["travel_graphic"]
        self.impact_graphic = spell["impact_graphic"]
        self.minimum_max_hit = spell["minimum_max_hit"]
        self.max_hit_offset = spell["max_hit_offset"]
        if recipe.swamp:
            self.resources = (*RUNES, (SCALES, _SCALES_PER_CHARGE))
            self.refunds = self.resources
        else:
            self.resources = (*RUNES, (COINS, _COINS_PER_CHARGE))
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
    def startup(self, bus, server):
        for recipe in RECIPES:
            Trident(server, recipe).register(bus)
