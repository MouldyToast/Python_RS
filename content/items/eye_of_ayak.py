"""Eye of Ayak casting and charge lifecycle from TSPS EyeOfAyak.plugin.js."""

from random import randint

from api.config import refs
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.parsers.powered_staff_definitions import (
    cast_profile, item_pairs, resource_costs, staff_definition,
)
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _flush_varps, _observers_of
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import (
    on_op_held, on_op_held_u, on_op_worn, on_player_login, on_wearpos_change,
)
from api.stats.stats import STAT_MAGIC, xp_for_level
from content.items.powered_staff import (
    PRESET_TEXT, PoweredStaff, plain_amount, refund_resources, restricted, take_plain,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_send
from engine.game.item import item_meta, item_stack
from engine.game.loc_world import _send_sound_area_to
from engine.game.projectile import tile_distance

_DEFINITION = staff_definition("eyeOfAyak")
_CAST = cast_profile("eyeOfAyak")
(CHARGED, UNCHARGED), = item_pairs(_DEFINITION["pairs"])
MATERIAL_KEY = "eye-of-ayak-charge-material"
CHARGES_VARBIT = refs.varbits.charges_eye_of_ayak_quantity
RECIPES = {name: resource_costs(rows) for name, rows in _DEFINITION["materials"].items()}
(DEMON_TEAR, _), = RECIPES["tears"]
MATERIAL_NAMES = {"tears": "demon tears", "runes": "runes"}
DISMANTLE_TEARS = _DEFINITION["dismantleTears"]
LEVEL_REQUIRED = _DEFINITION["levelRequired"]


class EyeOfAyak(PoweredStaff):
    pairs = ((CHARGED, UNCHARGED),)
    charges_key = _DEFINITION["chargesKey"]
    max_charges = _DEFINITION["maxCharges"]
    attack_speed = _CAST["attack_speed"]
    attack_range = _CAST["attack_range"]
    minimum_max_hit = _CAST["minimum_max_hit"]
    max_hit_offset = _CAST["max_hit_offset"]
    cast_animation = _CAST["cast_animation"]
    cast_graphic = _CAST["cast_graphic"]
    cast_height = _CAST["cast_height"]
    travel_graphic = _CAST["travel_graphic"]
    impact_graphic = _CAST["impact_graphic"]
    impact_height = _CAST["impact_height"]
    land_sound = _CAST["land_sound"]
    defend_on_impact = _CAST["defend_on_impact"]
    projectile = _CAST["projectile"]
    no_charges_message = "The Eye of Ayak has no charges! You need to charge it with demon tears or runes."
    ran_out_message = "The Eye of Ayak has run out of charges."

    def projectile_end(self, distance):
        return max(53, super().projectile_end(distance))

    def send_impact_sound(self, session, target, sound, delay):
        for observer in _observers_of(target.cur_x, target.cur_z, target.level):
            if tile_distance(observer.cur_x, observer.cur_z, target.cur_x, target.cur_z) <= 15:
                _send_sound_area_to(observer, sound, target.cur_x, target.cur_z, target.level,
                                    delay=delay, range_tiles=10, drop_off=0)

    def roll_accurate_hit(self, session, target, maximum, multiplier=1.0):
        maximum = self.manager.calculate_staff_max_hit(session, target, maximum, multiplier)
        return max(int(maximum > 0), randint(0, maximum)), False

    def with_charges(self, item, value):
        updated = super().with_charges(item, value)
        if not value:
            meta = dict(item_meta(updated) or {})
            meta.pop(MATERIAL_KEY, None)
            return item_stack(updated[0], updated[1], meta)
        return updated

    def sync_worn_charges(self, session, **_):
        item = session.worn[WEARPOS_RIGHTHAND]
        count = self.charges_of(item) if item and item[0] == CHARGED else 0
        session.varps.set_varbit(CHARGES_VARBIT, count)

    def charge_used(self, session):
        self.sync_worn_charges(session)
        _flush_varps(session)

    @staticmethod
    def can_equip(session, item, result):
        if session.stats[STAT_MAGIC][1] < xp_for_level(LEVEL_REQUIRED) * 100:
            result["allow"] = False
            mes(session, f"You need a Magic level of at least {LEVEL_REQUIRED} to wear this.")

    def material_of(self, item):
        material = (item_meta(item) or {}).get(MATERIAL_KEY)
        return material if self.charges_of(item) > 0 and isinstance(material, str) and material in RECIPES else None

    def check(self, session, slot=None, wearpos=None, **_):
        item = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        material = self.material_of(item)
        if material is None:
            mes(session, "The Eye of Ayak has no charges.")
        else:
            count = self.charges_of(item)
            mes(session, f"The Eye of Ayak is charged with {MATERIAL_NAMES[material]}. "
                         f"It currently has {count:,} charges.")

    @staticmethod
    def charge_message(session, material, count):
        mes(session, f"The Eye of Ayak has been charged with {MATERIAL_NAMES[material]}. "
                     f"It currently has {count:,} charges.")

    @staticmethod
    def affordable(inv, material, count=plain_amount):
        return min(count(inv, obj) // quantity for obj, quantity in RECIPES[material])

    def charge_with_item(self, session, first_slot, second_slot, **_):
        inv = _get_inv(session)
        reagent = inv[second_slot]
        if restricted(reagent):
            mes(session, PRESET_TEXT)
            return
        self.charge(session, first_slot, "tears" if reagent[0] == DEMON_TEAR else "runes")

    def charge(self, session, slot, preferred=None, **_):
        inv = _get_inv(session)
        item = inv[slot]
        held = self.material_of(item)
        if held and preferred and held != preferred:
            mes(session, f"The Eye of Ayak is charged with {MATERIAL_NAMES[held]}, and thus can only "
                         f"be charged with more {MATERIAL_NAMES[held]}. "
                         f"You must fully uncharge it to use {MATERIAL_NAMES[preferred]}.")
            return
        material = held or preferred or ("tears" if self.affordable(inv, "tears") else "runes")
        room = self.max_charges - self.charges_of(item)
        if room <= 0:
            mes(session, "The Eye of Ayak cannot hold any more charges.")
            return
        most = min(room, self.affordable(inv, material))
        if most <= 0:
            if (self.affordable(inv, material, inv_count) or
                    (held is None and preferred is None and self.affordable(inv, "tears", inv_count))):
                mes(session, PRESET_TEXT)
            else:
                mes(session, "You need at least one chaos rune and two death runes or one demon tear "
                             "in order to charge the Eye of Ayak.")
            return

        def submit(amount):
            owned_slot = next((index for index, held in enumerate(inv) if held is item), None)
            if owned_slot is None:
                return
            added = min(amount, room, self.affordable(inv, material))
            if added <= 0:
                return
            for obj, quantity in RECIPES[material]:
                take_plain(inv, obj, added * quantity)
            count = self.charges_of(item) + added
            updated = self.with_charges(item, count)
            meta = dict(item_meta(updated) or {})
            meta[MATERIAL_KEY] = material
            inv[owned_slot] = item_stack(updated[0], updated[1], meta)
            inv_send(session, inv)
            self.charge_message(session, material, count)

        count_dialog(session, f"How many charges do you wish to add? (0 - {most:,})", submit)

    def uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        item = inv[slot]
        count = self.charges_of(item)
        if not count:
            mes(session, "The Eye of Ayak has no charges to remove.")
            return
        material = self.material_of(item) or "runes"

        def confirm(option):
            owned_slot = next((index for index, held in enumerate(inv) if held is item), None)
            if option != 1 or owned_slot is None:
                return
            refunds = [(obj, count * quantity) for obj, quantity in RECIPES[material]]
            if not refund_resources(inv, self.server, refunds):
                mes(session, "You don't have enough inventory space to uncharge the Eye of Ayak.")
                return
            inv[owned_slot] = self.with_charges(item, 0)
            inv_send(session, inv)
            mes(session, "You uncharge the Eye of Ayak.")

        choice_dialog(session, "Fully uncharge the Eye of Ayak?", ("Yes.", "No."), confirm)

    def dismantle(self, session, slot, **_):
        inv = _get_inv(session)
        item = inv[slot]

        def confirm(option):
            owned_slot = next((index for index, held in enumerate(inv) if held is item), None)
            if option != 1 or owned_slot is None:
                return
            inv[owned_slot] = None
            if not refund_resources(inv, self.server, [(DEMON_TEAR, DISMANTLE_TEARS)]):
                inv[owned_slot] = item
                mes(session, "You don't have enough inventory space to do that.")
                return
            inv_send(session, inv)
            mes(session, f"You dismantle the Eye of Ayak into {DISMANTLE_TEARS:,} demon tears.")

        choice_dialog(session, f"Dismantle the Eye of Ayak into {DISMANTLE_TEARS:,} demon tears?",
                      ("Yes.", "No."), confirm)


class EyeOfAyakPlugin(PluginScript):
    def startup(self, bus, server):
        eye = EyeOfAyak(server)
        for obj_id in eye.item_ids:
            server.weapon_repo.register(obj_id, eye)
            bus.subscribe("can_equip", obj_id, eye.can_equip)
            for recipe in RECIPES.values():
                for obj, _ in recipe:
                    on_op_held_u(bus, obj_id, obj, eye.charge_with_item)
        on_op_held(bus, 3, CHARGED, eye.check)
        on_op_held(bus, 4, CHARGED, eye.uncharge)
        on_op_worn(bus, 2, CHARGED, eye.check)
        on_op_held(bus, 3, UNCHARGED, eye.charge)
        on_op_held(bus, 4, UNCHARGED, eye.dismantle)
        on_wearpos_change(bus, eye.sync_worn_charges)
        on_player_login(bus, eye.sync_worn_charges)
