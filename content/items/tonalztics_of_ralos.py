"""Item operations and charge ownership from TSPS TonalzticsOfRalos.plugin.js."""

from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from api.player_output.dialogs import choice_dialog
from api.player_output.output import _msg
from api.player_output.ui_api import count_dialog
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_count, inv_remove, inv_send
from engine.game.item import item_meta, item_stack

UNCHARGED = 28919
CHARGED = 28922
RALOS_IDS = frozenset({UNCHARGED, CHARGED})
SPLINTERS = 28924
MAX_CHARGES = 20_000
CHARGES_KEY = "tonalztics-of-ralos:charges"


def charges(item):
    value = (item_meta(item) or {}).get(CHARGES_KEY)
    return min(MAX_CHARGES, max(0, value)) if type(value) is int else 0


def with_charges(item, count):
    count = min(MAX_CHARGES, max(0, count))
    meta = dict(item_meta(item) or {})
    if count > 0:
        meta[CHARGES_KEY] = count
    else:
        meta.pop(CHARGES_KEY, None)
    return item_stack(CHARGED if count > 0 else UNCHARGED, 1, meta)


def refresh_worn(session, equip_ctx):
    from api.inv_plugin.combat_equipment_ops import after_equipment_change
    if equip_ctx is not None:
        after_equipment_change(equip_ctx, session, preserve_special=True)


def normalize_weapon(session, slot, equip_ctx):
    item = session.worn[slot]
    if item is not None and item[0] == CHARGED and not charges(item):
        session.worn[slot] = with_charges(item, 0)
        refresh_worn(session, equip_ctx)
    return session.worn[slot]


def spend_shot(session, slot, fired_item, equip_ctx):
    if fired_item[0] != CHARGED or session.worn[slot] is not fired_item:
        return
    left = charges(fired_item) - 1
    session.worn[slot] = with_charges(fired_item, left)
    if left == 0:
        refresh_worn(session, equip_ctx)
        _msg(session, "Your Tonalztics of Ralos has run out of charges.")


class TonalzticsOfRalosPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        for obj_id in RALOS_IDS:
            on_op_held_u(bus, obj_id, SPLINTERS, self._use_splinters)
        for op, handler in ((3, self._check), (4, self._charge), (5, self._uncharge)):
            on_op_held(bus, op, CHARGED, handler)
        on_op_worn(bus, 2, CHARGED, self._check)

    def _use_splinters(self, session, first_slot, **_):
        self._charge(session, slot=first_slot)

    def _check(self, session, slot=None, wearpos=None, **_):
        inv = _get_inv(session)
        container, index = (session.worn, wearpos) if wearpos is not None else (inv, slot)
        current = charges(container[index])
        if not current:
            container[index] = with_charges(container[index], 0)
            if wearpos is None:
                inv_send(session, inv)
            else:
                refresh_worn(session, self.server.combat_system.equip_ctx)
        _msg(session, f"Your Tonalztics of Ralos has {current:,} charges.")

    def _charge(self, session, slot, **_):
        inv = _get_inv(session)
        item = inv[slot]
        current = charges(item)
        room = MAX_CHARGES - current
        available = inv_count(inv, SPLINTERS)
        if not room:
            _msg(session, "Your Tonalztics of Ralos is already fully charged.")
            return
        if not available:
            _msg(session, "You don't appear to have any Sunfire splinter which you can use to charge your Tonalztics of Ralos.")
            return

        def submit(amount):
            if inv[slot] is not item or amount <= 0:
                return
            applied = min(amount, room, inv_count(inv, SPLINTERS))
            if applied <= 0:
                return
            inv_remove(inv, SPLINTERS, applied)
            inv[slot] = with_charges(item, current + applied)
            inv_send(session, inv)
            suffix = "" if applied == 1 else "s"
            _msg(session, f"You apply {applied:,} charge{suffix} to your Tonalztics of Ralos.")

        count_dialog(session, f"How many charges do you want to apply? (Up to {min(room, available)})", submit)

    def _uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        item = inv[slot]
        amount = charges(item)
        if not amount:
            inv[slot] = with_charges(item, 0)
            inv_send(session, inv)
            _msg(session, "Your Tonalztics of Ralos has no charges to remove.")
            return
        suffix = "" if amount == 1 else "s"

        def confirm(choice):
            if choice != 1 or inv[slot] is not item:
                return
            stack = next((entry for entry in inv if entry and entry[0] == SPLINTERS and not item_meta(entry)), None)
            if ((stack is not None and stack[1] + amount > 0x7fffffff)
                    or (stack is None and not inv.has_free_space())
                    or inv_add(inv, self.server, SPLINTERS, amount) != amount):
                _msg(session, "You don't have enough inventory space to uncharge your Tonalztics of Ralos.")
                return
            inv[slot] = with_charges(item, 0)
            inv_send(session, inv)
            _msg(session, f"You uncharge your Tonalztics of Ralos, regaining {amount:,} sunfire splinter{suffix} in the process.")

        choice_dialog(session, f"Uncharge your tonalztics? You'll regain {amount:,} sunfire splinter{suffix}.",
                      ["Proceed.", "Cancel."], confirm)



class ChargedRalosEffects(WeaponEffectPlugin):
    items = (CHARGED,)
    effects = WeaponEffects(normalize=normalize_weapon, finish_shot=spend_shot, paired_hits=True,
                            use_tile_distance=True, cap_to_hp=True, damage_ratio=(3, 4), suppress_autocast=True)



class UnchargedRalosEffects(WeaponEffectPlugin):
    items = (UNCHARGED,)
    effects = WeaponEffects(use_tile_distance=True, cap_to_hp=True, damage_ratio=(3, 4), suppress_autocast=True)
