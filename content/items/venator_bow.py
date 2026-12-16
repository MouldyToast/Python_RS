"""Venator bow charge state and ricochets from TSPS VenatorBow.plugin.js."""

from random import choice

from api.areas.multiway import npc_in_multiway
from api.combat.attack_registry import RangedWeapon
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.method.impl.ranged_combat_method import queue_ranged_hits, roll_ranged_hits
from api.combat.ranged.ranged_data import (
    ECHO_VENATOR_BOW, ECHO_VENATOR_BOW_UNCHARGED, VENATOR_BOW, VENATOR_BOWS, VENATOR_BOW_UNCHARGED,
)
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.dialogs import choice_dialog, item_statement, mesbox
from api.player_output.output import _broadcast_proj_anim, _synth_sound
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.events.event_bus import EventBus
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_count, inv_remove, inv_send
from engine.game.item import item_meta, item_stack
from engine.game.proj_types import ProjAnimType
from engine.game.projectile import create_projectile

MAX_CHARGES = 50_000
CHARGES_KEY = "venator-bow:charges"
ESSENCE = 27616
SHARD = 27614
SHARDS_PER_BOW = 5
CREATE_SOUND = 6647
NUMBER_WORDS = ("zero", "one", "two", "three", "four", "five")
CHARGED = {VENATOR_BOW: VENATOR_BOW_UNCHARGED, ECHO_VENATOR_BOW: ECHO_VENATOR_BOW_UNCHARGED}
UNCHARGED = {empty: full for full, empty in CHARGED.items()}
BOUNCE_RADIUS = 2
BOUNCE_CYCLES = 15
BOUNCE_PROJECTILE = 2007
BOUNCE_SOUNDS = (6672, 6735)


def charges(item):
    saved = (item_meta(item) or {}).get(CHARGES_KEY)
    return min(MAX_CHARGES, max(0, saved)) if type(saved) is int else 0


def with_charges(item, count):
    count = min(MAX_CHARGES, max(0, count))
    obj_id = item[0]
    meta = dict(item_meta(item) or {})
    if count:
        meta[CHARGES_KEY] = count
        obj_id = UNCHARGED.get(obj_id, obj_id)
    else:
        meta.pop(CHARGES_KEY, None)
        obj_id = CHARGED.get(obj_id, obj_id)
    return item_stack(obj_id, item[1], meta)


def charge_message(count):
    return f"Your venator bow has <col=ff0000>{count:,} charges</col> remaining."


def bounce_distance(origin, candidate):
    """Measure from the footprint of small NPCs and the centre of large NPCs."""
    if origin.level != candidate.level:
        return float("inf")
    size = max(1, origin.size)
    x1, z1 = origin.cur_x, origin.cur_z
    x2, z2 = x1 + size - 1, z1 + size - 1
    if size >= 3:
        x1 = x2 = x1 + size // 2
        z1 = z2 = z1 + size // 2
    candidate_size = max(1, candidate.size)
    x, z = candidate.cur_x, candidate.cur_z
    return max(0, x1 - (x + candidate_size - 1), x - x2,
               z1 - (z + candidate_size - 1), z - z2)


def next_target(session, origin, candidates, excluded):
    """Pick a nearest eligible NPC, choosing randomly among ties."""
    best = []
    best_distance = BOUNCE_RADIUS
    for npc in candidates:
        if npc.slot_id in excluded or npc.dead or (npc.max_hp > 0 and npc.hp <= 0):
            continue
        distance = bounce_distance(origin, npc)
        if distance > best_distance:
            continue
        if npc.defn is None or not any(op and op.lower() == "attack" for op in npc.defn.ops.values()):
            continue
        if not npc_in_multiway(npc, session):
            continue
        if distance < best_distance:
            best, best_distance = [], distance
        best.append(npc)
    return choice(best) if best else None


def bounce_targets(world, session, primary):
    if not npc_in_multiway(primary, session):
        return
    candidates = world.npcs_in_range(session.cur_x, session.cur_z, session.cur_level)
    first = next_target(session, primary, candidates, {primary.slot_id})
    if first is None:
        return
    yield first
    # The second bounce can return to the primary. It cannot hit its origin.
    second = next_target(session, first, candidates, {first.slot_id})
    if second is not None:
        yield second


class VenatorBow(RangedWeapon):
    def __init__(self, server):
        self.server = server

    def attack(self, session, target, attack, tick=0):
        from api.combat.combat_scripts.combat_pvn import swing_ranged

        combat = self.server.combat_system
        bow = session.worn[WEARPOS_RIGHTHAND]
        return swing_ranged(
            combat.equipment, combat.npc_combat, session, session.combat, target, tick,
            equip_ctx=combat.equip_ctx, after_hits=self.hits if charges(bow) > 0 else None,
        )

    def hits(self, session, state, primary, style, tick, arrow_end, primary_delay):
        """Add the bow's bounces after the base hit and spend one charge."""
        combat = self.server.combat_system
        origin = primary
        targets = tuple(bounce_targets(self.server.npc_world, session, primary))
        for index, target in enumerate(targets):
            start = arrow_end + index * BOUNCE_CYCLES
            # TSPS height 31 is in quarter-height packet units.
            cfg = ProjAnimType(124, 124, start, 127, BOUNCE_CYCLES, 0, 0)
            flight = create_projectile(
                origin, target, cfg, spotanim=BOUNCE_PROJECTILE,
                end_time=start + BOUNCE_CYCLES, source_index=origin.slot_id + 1,
            )
            _broadcast_proj_anim(session, flight, target=target)
            _ensure_npc_hp(combat.npc_combat, target)
            defs = combat.npc_combat.get(target.type_id)
            rolled = roll_ranged_hits(
                combat.equipment, combat.npc_combat, session, target, defs, style,
                damage_ratio=(2, 3),
            )
            queue_ranged_hits(session, state, target, defs, style, tick, rolled, (primary_delay + index,))
            origin = target
        for sound in BOUNCE_SOUNDS[:len(targets)]:
            _synth_sound(session, sound)
        self.spend_charge(session, combat.equip_ctx)

    @staticmethod
    def spend_charge(session, equip_ctx):
        bow = session.worn[WEARPOS_RIGHTHAND]
        left = charges(bow) - 1
        session.worn[WEARPOS_RIGHTHAND] = with_charges(bow, left)
        if left == 0:
            after_equipment_change(equip_ctx, session, preserve_special=True)
            mes(session, "Your venator bow has run out of charges.")
        elif left % 500 == 0 or left in (100, 50):
            mes(session, charge_message(left))


class VenatorBowPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        from content.interfaces.bank.bank_item_ops import BANK_ITEM_OP_EVENT, OP_CONFIGURE_CHARGES

        self.server = server
        method = VenatorBow(server)
        for obj_id in VENATOR_BOWS:
            on_op_held_u(bus, obj_id, ESSENCE, self.charge)
            bus.subscribe_keyed(BANK_ITEM_OP_EVENT, EventBus.compose_long_key(obj_id, OP_CONFIGURE_CHARGES),
                          self.bank_item_op)
            if obj_id in CHARGED:
                server.weapon_repo.register(obj_id, method)
                on_op_held(bus, 3, obj_id, self.check)
                on_op_worn(bus, 2, obj_id, self.check)
                on_op_held(bus, 5, obj_id, self.uncharge)
        on_op_held(bus, 1, SHARD, self.combine_shards)

    @staticmethod
    def check(session, slot=None, wearpos=None, **_):
        bow = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        mes(session, charge_message(charges(bow)))

    @staticmethod
    def charge(session, first_slot, **_):
        inv = _get_inv(session)
        bow = inv[first_slot]
        room = MAX_CHARGES - charges(bow)
        if not room:
            mes(session, "Your venator bow is already fully charged.")
            return

        def submit(amount):
            if inv[first_slot] is not bow:
                return
            used = min(amount, room, inv_count(inv, ESSENCE))
            if used <= 0:
                return
            inv_remove(inv, ESSENCE, used)
            current = charges(bow) + used
            inv[first_slot] = with_charges(bow, current)
            inv_send(session, inv)
            item_statement(session, inv[first_slot][0],
                           f"You use {used:,} ancient essence to charge your venator bow. "
                           f"It now has <col=ff0000>{current:,}</col> charges.")

        most = min(room, inv_count(inv, ESSENCE))
        count_dialog(session, f"How many charges do you wish to add to your venator bow? (0 - {most:,})", submit)

    def uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        bow = inv[slot]
        amount = charges(bow)
        if not amount:
            return
        stack = next((item for item in inv if item and item[0] == ESSENCE and not item_meta(item)), None)
        if ((stack is not None and stack[1] + amount > 0x7fffffff)
                or inv_add(inv, self.server, ESSENCE, amount) != amount):
            mes(session, "You don't have enough inventory space to uncharge your venator bow.")
            return
        inv[slot] = with_charges(bow, 0)
        inv_send(session, inv)
        item_statement(session, inv[slot][0],
                       f"You uncharge your venator bow, regaining {amount:,} ancient essence.")

    def bank_item_op(self, session, bank, slot, item):
        from content.interfaces.bank.bank import is_bank_open

        if not is_bank_open(session):
            return
        if item[1] != 1:
            mes(session, "You can only configure one venator bow at a time.")
            return
        most = min(MAX_CHARGES, charges(item) + inv_count(bank, ESSENCE))
        count_dialog(session, f"How many charges do you want your venator bow to have? (0 - {most:,})",
                     lambda wanted: self.configure_charges(session, bank, item, wanted))

    def configure_charges(self, session, bank, bow, wanted):
        from api.bank.bank_storage import add_banked_item, remove_banked_item
        from content.interfaces.bank.bank import is_bank_open

        if not is_bank_open(session) or not any(item is bow for item in bank):
            return
        current = charges(bow)
        target = min(wanted, MAX_CHARGES, current + inv_count(bank, ESSENCE))
        if target < 0 or target == current:
            return
        if target > current:
            remove_banked_item(session, bank, ESSENCE, target - current)
        elif not add_banked_item(session, self.server, bank, ESSENCE, current - target):
            mes(session, "You don't have enough space in your bank account.")
            return

        # Essence may empty a numbered tab or add a new slot ahead of the bow.
        slot = next(index for index, item in enumerate(bank) if item is bow)
        bank[slot] = with_charges(bow, target)
        inv_send(session, bank)
        mes(session, charge_message(target))

    def combine_shards(self, session, **_):
        inv = _get_inv(session)
        missing = SHARDS_PER_BOW - inv_count(inv, SHARD)
        if missing > 0:
            mesbox(session, f"Creating a venator bow requires five venator shards. "
                            f"You need {NUMBER_WORDS[missing]} more.", None)
            return

        def confirm(choice):
            if choice == 1:
                self.create_bow(session, inv)

        mesbox(session, "Do you wish to use five venator shards to create a venator bow?"
                        "<br>This process is non-reversible.",
               lambda: choice_dialog(session, "Do you wish to create a venator bow?", ("Yes.", "No."), confirm))

    def create_bow(self, session, inv):
        if inv_count(inv, SHARD) < SHARDS_PER_BOW:
            return
        first = next(item for item in inv if item is not None and item[0] == SHARD)
        if not inv.has_free_space() and first[1] > SHARDS_PER_BOW:
            mes(session, "You don't have enough inventory space.")
            return
        inv_remove(inv, SHARD, SHARDS_PER_BOW)
        inv_add(inv, self.server, VENATOR_BOW_UNCHARGED)
        inv_send(session, inv)
        _synth_sound(session, CREATE_SOUND)
        item_statement(session, VENATOR_BOW_UNCHARGED,
                       "You use five venator shards to create a venator bow.")
