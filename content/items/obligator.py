"""Obligator combat and charging from the pinned TSPS item plugin."""

from api.config import refs
from api.areas.multiway import npc_in_multiway
from api.combat.attack_registry import MeleeWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_scripts.combat_pvn import queue_melee_swing
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.npc.combat_npc_defs import _ensure_npc_hp, melee_defence_bonus
from api.player_output.output import _play_player_anim, _send_player_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn, on_player_login
from content.items.powered_staff import PRESET_TEXT, plain_amount, refund_resources, restricted, take_plain
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import INV_INVENTORY, INV_WORN, _get_inv, inv_count, inv_send
from engine.game.item import item_meta, item_stack


OBLIGATOR = 34715
UNCHARGED = 34717
CHARGES_KEY = "obligator-charges"
LEGACY_CHARGES_KEY = "obligator_charges"
MAX_CHARGES = 20_000
BATCH_CHARGES = 30
MATERIALS = {34669: 1, 561: 60, 560: 60}  # Ascension shard, nature runes, death runes
THRUST_ANIMS = (15123, 15131)
SMASH_ANIMS = (15122, 15130)
THRUST_SPOTS = {False: (4424, 4426), True: (4423, 4425)}


def charges(item):
    value = (item_meta(item) or {}).get(CHARGES_KEY)
    return min(MAX_CHARGES, max(0, value)) if type(value) is int else 0


def with_charges(item, count):
    count = min(MAX_CHARGES, max(0, count))
    meta = dict(item_meta(item) or {})
    if count:
        meta[CHARGES_KEY] = count
    else:
        meta.pop(CHARGES_KEY, None)
    return item_stack(OBLIGATOR if count else UNCHARGED, item[1], meta)


def migrate_legacy_charges(session, **_):
    """Attach the old shared balance once, preferring the worn weapon."""
    legacy = session.obj_charges
    if not legacy:
        return
    count = legacy.get(LEGACY_CHARGES_KEY, 0)
    if type(count) is not int or count <= 0:
        legacy.pop(LEGACY_CHARGES_KEY, None)
        return

    order = (INV_WORN, INV_INVENTORY, *sorted(session.invs.keys() - {INV_WORN, INV_INVENTORY}))
    for inv_id in order:
        inv = session.invs.get(inv_id)
        if inv is None or inv.scope != "perm":
            continue
        for slot, item in enumerate(inv):
            if item is None or item[0] != OBLIGATOR or CHARGES_KEY in (item_meta(item) or {}):
                continue
            if item[1] > 1:
                free = inv.first_free()
                if free is None:
                    continue
                inv[free] = item_stack(OBLIGATOR, item[1] - 1, item_meta(item))
                item = item_stack(OBLIGATOR, 1, item_meta(item))
            inv[slot] = with_charges(item, count)
            legacy.pop(LEGACY_CHARGES_KEY)
            return


def _footprint(npc):
    return {(npc.cur_x + dx, npc.cur_z + dz)
            for dx in range(npc.size) for dz in range(npc.size)}


def _secondaries(world, session, primary):
    if not npc_in_multiway(primary, session):
        return []
    tx, tz, size = primary.cur_x, primary.cur_z, primary.size
    dx = int(session.cur_x < tx) - int(session.cur_x >= tx + size)
    dz = int(session.cur_z < tz) - int(session.cur_z >= tz + size)
    tiles = {(x + dx * step, z + dz * step)
             for x, z in _footprint(primary) for step in range(3)}
    candidates = [
        npc for npc in world.npcs_in_range(tx, tz, primary.level, distance=size + 8)
        if npc.slot_id != primary.slot_id and not npc.dead
        and (npc.max_hp <= 0 or npc.hp > 0) and npc.defn is not None
        and any(op.lower() == "attack" for op in npc.defn.ops.values() if op)
        and not tiles.isdisjoint(_footprint(npc)) and npc_in_multiway(npc, session)
    ]
    return sorted(candidates, key=lambda npc: (
        max(abs(npc.cur_x - tx), abs(npc.cur_z - tz)), npc.slot_id,
    ))[:2]


class Obligator(MeleeWeapon):
    def __init__(self, server):
        self.server = server

    def attack(self, session, target, attack, tick=0):
        server = self.server
        combat = session.combat
        weapon = session.worn[WEARPOS_RIGHTHAND]
        equipment = server.combat_system.equipment
        npc_combat = server.combat_system.npc_combat
        mode = session.varps.get_varp(refs.varps.com_mode) & 3
        sex = session.player_info_state.gender
        smash = mode == 2
        count = charges(weapon)
        charged = not smash and count > 0
        if smash:
            combat.action_delay = tick + 3
        anims = SMASH_ANIMS if smash else THRUST_ANIMS
        _play_player_anim(session, combat, anims[sex], ANIM_PRIO_ATTACK)
        _synth_sound(session, equipment.melee_attack_sound(weapon[0], mode))
        if not smash:
            _send_player_spotanim(session, THRUST_SPOTS[charged][sex])

        victims = [target]
        if not smash:
            victims.extend(_secondaries(server.npc_world, session, target))
        style = attack.style.name.lower()
        for npc in victims:
            _ensure_npc_hp(npc_combat, npc)
            rolls, damage_percent = 1, 100
            if charged:
                defs = npc_combat.get(npc.type_id)
                crush = melee_defence_bonus(defs, npc, "crush")
                rolls = 2 + sum(melee_defence_bonus(defs, npc, kind) > crush
                                for kind in ("stab", "slash"))
                damage_percent = 100 + 20 * (min(npc.size, 3) - 1)
            queue_melee_swing(equipment, npc_combat, session, combat, npc, tick,
                              "crush", style, rolls=rolls, damage_percent=damage_percent,
                              bind_target=True)

        if charged and session.worn[WEARPOS_RIGHTHAND] is weapon:
            session.worn[WEARPOS_RIGHTHAND] = with_charges(weapon, count - 1)
            if count == 1:
                after_equipment_change(server.combat_system.equip_ctx, session, preserve_special=True)
                mes(session, "Your Obligator has run out of charges.")
        return True


class ObligatorPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        on_player_login(bus, migrate_legacy_charges)
        method = Obligator(server)
        for weapon in (OBLIGATOR, UNCHARGED):
            server.weapon_repo.register(weapon, method)
            for material in MATERIALS:
                on_op_held_u(bus, weapon, material, self._charge)
            on_op_held(bus, 4, weapon, self._charge_option)
        on_op_held(bus, 3, OBLIGATOR, self._check_held)
        on_op_held(bus, 5, OBLIGATOR, self._uncharge)
        on_op_worn(bus, 2, OBLIGATOR, self._check_worn)
        on_op_worn(bus, 3, OBLIGATOR, self._charge_option)
        on_op_worn(bus, 2, UNCHARGED, self._charge_option)

    @staticmethod
    def _charge_option(session, **_):
        mes(session, "Use an ascension shard, 60 nature runes and 60 death runes on the Obligator to charge it.")

    def _charge(self, session, first_slot, second_slot, **_):
        inv = _get_inv(session)
        item = inv[first_slot]
        if restricted(inv[second_slot]):
            mes(session, PRESET_TEXT)
            return
        current = charges(item)
        room = (MAX_CHARGES - current) // BATCH_CHARGES
        if not room:
            mes(session, "Your Obligator cannot hold any more charges.")
            return
        batches = min(room, *(plain_amount(inv, obj) // amount for obj, amount in MATERIALS.items()))
        if not batches:
            if all(inv_count(inv, obj) >= amount for obj, amount in MATERIALS.items()):
                mes(session, PRESET_TEXT)
            else:
                mes(session, "You need an ascension shard, 60 nature runes and 60 death runes for 30 charges.")
            return
        for obj, amount in MATERIALS.items():
            take_plain(inv, obj, amount * batches)
        added = batches * BATCH_CHARGES
        inv[first_slot] = with_charges(item, current + added)
        inv_send(session, inv)
        mes(session, f"You add {added} charges to your Obligator.")

    def _check_held(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if 0 <= slot < len(inv) and inv[slot] and inv[slot][0] == OBLIGATOR:
            self._check(session, inv[slot])

    def _check_worn(self, session, **_):
        self._check(session, session.worn[WEARPOS_RIGHTHAND])

    def _check(self, session, item):
        count = charges(item)
        mes(session, f"Your Obligator has {count:,} charges left.")

    def _uncharge(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or not inv[slot] or inv[slot][0] != OBLIGATOR:
            return
        left = charges(inv[slot])
        if left == 0:
            mes(session, "Your Obligator has no charges to remove.")
            return
        refunds = [(obj, left * amount // BATCH_CHARGES) for obj, amount in MATERIALS.items()
                   if left * amount >= BATCH_CHARGES]
        if not refund_resources(inv, self.server, refunds):
            mes(session, "Your inventory is too full to hold the shards and runes.")
            return
        inv[slot] = with_charges(inv[slot], 0)
        inv_send(session, inv)
        mes(session, "You uncharge your Obligator, regaining its ascension shards and runes.")
