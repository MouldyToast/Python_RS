"""Warped sceptre built-in casting and charge actions from TSPS."""

from random import randint

from api.config import refs
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.parsers.powered_staff_definitions import (
    cast_profile, item_pairs, resource_costs, staff_definition,
)
from api.player_output.dialogs import choice_dialog, item_statement
from api.player_output.output import _flush_varps, _send
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import (
    on_op_held, on_op_held_u, on_op_worn, on_player_login, on_player_logout, on_wearpos_change,
)
from api.stats.stats import STAT_MAGIC, xp_for_level
from content.items.powered_staff import (
    PRESET_TEXT, PoweredStaff, plain_amount, refund_resources, refunds_fit, restricted, take_plain,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_send
from net.interface_output import trigger_on_dialog_abort

_DEFINITION = staff_definition("warpedSceptre")
_CAST = cast_profile("warpedSceptre")
(CHARGED, UNCHARGED), = item_pairs(_DEFINITION["pairs"])
CHARGES_VARBIT = refs.varbits.charges_warped_sceptre_quantity
BUSY_VARBIT = refs.varbits.busy
LEVEL_REQUIRED = _DEFINITION["levelRequired"]
RUNES = resource_costs(_DEFINITION["resources"])


class WarpedSceptre(PoweredStaff):
    pairs = ((CHARGED, UNCHARGED),)
    max_charges = _DEFINITION["maxCharges"]
    charges_key = _DEFINITION["chargesKey"]
    cast_animation = _CAST["cast_animation"]
    cast_graphic = _CAST["cast_graphic"]
    travel_graphic = _CAST["travel_graphic"]
    impact_graphic = _CAST["impact_graphic"]
    projectile = _CAST["projectile"]
    cast_sound = _CAST["cast_sound"]
    cast_height = _CAST["cast_height"]
    impact_height = _CAST["impact_height"]
    impact_at_landing = _CAST["impact_at_landing"]
    no_charges_message = "Your warped sceptre has no charges! You need to charge it with chaos runes and earth runes."
    ran_out_message = "<col=ff3045>Your warped sceptre has run out of charges!</col>"

    def base_max_hit(self, session):
        return (8 * session.stats[STAT_MAGIC][0] + 96) // 37

    def roll_accurate_hit(self, session, target, maximum):
        maximum = max(0, self.manager.calculate_staff_max_hit(session, target, maximum))
        # TSPS rolls from zero inclusive and raises successful zeroes to one before defences.
        return max(int(maximum > 0), randint(0, maximum)), False

    def hit_delay(self, distance, _end):
        return 1 + (1 + distance) // 3

    def sync_worn_charges(self, session, **_):
        staff = session.worn[WEARPOS_RIGHTHAND]
        count = self.charges_of(staff) if staff and staff[0] == CHARGED else 0
        session.varps.set_varbit(CHARGES_VARBIT, count)

    def charge_used(self, session):
        self.sync_worn_charges(session)
        _flush_varps(session)

    @staticmethod
    def can_equip(session, item, result):
        if session.stats[STAT_MAGIC][1] < xp_for_level(LEVEL_REQUIRED) * 100:
            result["allow"] = False
            mes(session, f"You need a Magic level of at least {LEVEL_REQUIRED} to wear this.")
        elif item[0] == UNCHARGED:
            result["allow"] = False
            mes(session, "Your warped sceptre must be charged with runes before it can be used. "
                         "You need 2 chaos runes and 5 earth runes per charge.")

    def check(self, session, slot=None, wearpos=None, **_):
        staff = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        count = self.charges_of(staff)
        noun = "charge" if count == 1 else "charges"
        mes(session, f"Your warped sceptre has {count:,} {noun} remaining.")

    def affordable_charges(self, inv, staff, count=plain_amount):
        return min(self.max_charges - self.charges_of(staff),
                   *(count(inv, obj_id) // quantity for obj_id, quantity in RUNES))

    def charge_with_runes(self, session, first_slot, second_slot, **_):
        if restricted(_get_inv(session)[second_slot]):
            mes(session, PRESET_TEXT)
            return
        self.charge(session, first_slot)

    def charge(self, session, slot, **_):
        inv = _get_inv(session)
        staff = inv[slot]
        if self.charges_of(staff) >= self.max_charges:
            mes(session, "Your warped sceptre is already fully charged.")
            return
        most = self.affordable_charges(inv, staff)
        if most <= 0:
            if self.affordable_charges(inv, staff, inv_count) > 0:
                mes(session, PRESET_TEXT)
            else:
                mes(session, "You don't have enough runes to charge your warped sceptre. "
                             "You need 2 chaos runes and 5 earth runes per charge.")
            return

        def submit(amount):
            self.close_charging_interface(session)
            owned_slot = self.find_staff(inv, staff)
            if owned_slot is None:
                return
            current = self.charges_of(staff)
            added = min(amount, self.affordable_charges(inv, staff))
            if added <= 0:
                return
            for obj_id, quantity in RUNES:
                take_plain(inv, obj_id, added * quantity)
            updated = self.with_charges(staff, current + added)
            inv[owned_slot] = updated
            self.refresh(session, inv)
            noun = "charge" if added == 1 else "charges"
            text = f"You add {added:,} {noun} to your warped sceptre."
            if current:
                text = (f"You add an additional {added:,} {noun} to your warped sceptre. "
                        f"It now has {current + added:,} charges in total.")
            self.item_statement(session, updated, text)

        self.close_charging_interface(session)
        count_dialog(session, f"How many charges do you want to add? (0 - {most:,})", submit)
        self.mark_interface_busy(session, "pending_count_input")

    def uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        staff = inv[slot]
        amount = self.charges_of(staff)
        if amount <= 0:
            return
        refunds = [(obj_id, amount * quantity) for obj_id, quantity in RUNES]
        if not refunds_fit(inv, refunds):
            self.refund_space_message(session)
            return

        def confirm(option):
            self.close_charging_interface(session)
            owned_slot = self.find_staff(inv, staff)
            if option != 1 or owned_slot is None:
                return
            if not refund_resources(inv, self.server, refunds):
                self.refund_space_message(session)
                return
            updated = self.with_charges(staff, 0)
            inv[owned_slot] = updated
            self.refresh(session, inv)
            self.item_statement(session, updated, "You uncharge your warped sceptre, regaining "
                                f"{amount * 2:,} chaos runes and {amount * 5:,} earth runes in the process.")

        self.close_charging_interface(session)
        choice_dialog(session, "Fully uncharge your warped sceptre?", ("Yes.", "No."), confirm)
        self.mark_interface_busy(session, "pending_choice_input")

    @staticmethod
    def find_staff(inv, staff):
        return next((slot for slot, item in enumerate(inv) if item is staff), None)

    @staticmethod
    def refund_space_message(session):
        mes(session, "You don't have enough inventory space for the runes gained from uncharging your warped sceptre.")

    def refresh(self, session, inv):
        inv_send(session, inv)
        inv_send(session, session.worn)
        self.sync_worn_charges(session)

    def item_statement(self, session, item, text):
        item_statement(session, item[0], text, lambda: self.close_charging_interface(session), announce=False)
        self.mark_interface_busy(session, "pending_item_statement")

    @staticmethod
    def mark_interface_busy(session, pending_attr):
        session.warped_sceptre_interface = (pending_attr, getattr(session, pending_attr))
        session.varps.set_varbit(BUSY_VARBIT, 1)
        _flush_varps(session)

    @staticmethod
    def close_charging_interface(session, **_):
        interface = getattr(session, "warped_sceptre_interface", None)
        if interface is None:
            return
        session.warped_sceptre_interface = None
        pending_attr, pending = interface
        if getattr(session, pending_attr) is pending:
            setattr(session, pending_attr, None)
            if pending_attr == "pending_count_input":
                _send(session, *trigger_on_dialog_abort(), "abort warped sceptre prompt")
        session.varps.set_varbit(BUSY_VARBIT, 0)
        _flush_varps(session)


class WarpedSceptrePlugin(PluginScript):
    def startup(self, bus, server):
        sceptre = WarpedSceptre(server)
        for obj_id in sceptre.item_ids:
            server.weapon_repo.register(obj_id, sceptre)
            bus.subscribe("can_equip", obj_id, sceptre.can_equip)
            on_op_held(bus, 4, obj_id, sceptre.charge)
            for rune, _ in RUNES:
                on_op_held_u(bus, obj_id, rune, sceptre.charge_with_runes)
        on_op_held(bus, 3, CHARGED, sceptre.check)
        on_op_worn(bus, 2, CHARGED, sceptre.check)
        on_op_held(bus, 5, CHARGED, sceptre.uncharge)
        on_wearpos_change(bus, sceptre.sync_worn_charges)
        on_player_login(bus, sceptre.sync_worn_charges)
        on_player_logout(bus, sceptre.close_charging_interface)
        bus.subscribe_unbound("dialog_close", sceptre.close_charging_interface)
