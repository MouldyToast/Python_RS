"""Obligator combat and charging from the pinned TSPS item plugin."""

from api.areas.multiway import npc_in_multiway
from api.combat.attack_registry import MeleeWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_scripts.combat_pvn import queue_melee_swing
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import _play_player_anim, _send_player_spotanim, _synth_sound
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from engine.events.event_bus import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_count, inv_has_space, inv_remove, inv_send


OBLIGATOR = 34715
UNCHARGED = 34717
VAROBJ = "obligator_charges"
MAX_CHARGES = 20_000
BATCH_CHARGES = 30
MATERIALS = {34669: 1, 561: 60, 560: 60}  # Ascension shard, nature runes, death runes
THRUST_ANIMS = (15123, 15131)
SMASH_ANIMS = (15122, 15130)
THRUST_SPOTS = {False: (4424, 4426), True: (4423, 4425)}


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
        if npc.index != primary.index and not npc.dead
        and (npc.max_hp <= 0 or npc.hp > 0) and npc.defn is not None
        and any(op.lower() == "attack" for op in npc.defn.ops.values() if op)
        and npc_in_multiway(npc, session) and not tiles.isdisjoint(_footprint(npc))
    ]
    return sorted(candidates, key=lambda npc: max(abs(npc.cur_x - tx), abs(npc.cur_z - tz)))[:2]


class Obligator(MeleeWeapon):
    def __init__(self, server):
        self.server = server

    def attack(self, session, target, attack, tick=0):
        server = self.server
        combat = session.combat
        weapon = session.worn[WEARPOS_RIGHTHAND]
        equipment = server.combat_system.equipment
        npc_combat = server.combat_system.npc_combat
        mode = session.varps.get_varp(43) & 3
        sex = session.player_info_state.gender
        smash = mode == 2
        charged = (not smash and weapon[0] == OBLIGATOR
                   and server.obj_charges.get_charges(session, weapon, VAROBJ) > 0)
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
                crush = defs.defence_bonus("crush")
                rolls = 2 + sum(defs.defence_bonus(kind) > crush for kind in ("stab", "slash"))
                damage_percent = 100 + 20 * (min(npc.size, 3) - 1)
            queue_melee_swing(equipment, npc_combat, session, combat, npc, tick,
                              "crush", style, rolls=rolls, damage_percent=damage_percent)

        if charged and server.combat_charges.attempt_detract_weapon(session, VAROBJ).fully_uncharged:
            mes(session, "Your Obligator has run out of charges.")
        return True


class ObligatorPlugin(PluginScript):
    def startup(self, bus, server):
        self.server = server
        self.charges = server.obj_charges
        self.charges.register_varobj(VAROBJ, 0, 14)
        self.charges.register_variants(OBLIGATOR, UNCHARGED)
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

    def _charge(self, session, first_slot=-1, **_):
        inv = _get_inv(session)
        item = inv[first_slot] if 0 <= first_slot < len(inv) else None
        if item is None or item[0] not in (OBLIGATOR, UNCHARGED):
            return
        current = self.charges.get_charges(session, item, VAROBJ)
        # The current inventory stores no instance vars. Keep one charged
        # Obligator per character rather than mixing charge pools.
        if item[0] == UNCHARGED and current:
            mes(session, "You already have a charged Obligator.")
            return
        room = (MAX_CHARGES - current) // BATCH_CHARGES
        if room == 0:
            mes(session, "Your Obligator cannot hold any more charges.")
            return
        batches = min(room, *(inv_count(inv, obj) // amount for obj, amount in MATERIALS.items()))
        if batches == 0:
            mes(session, "You need an ascension shard, 60 nature runes and 60 death runes for 30 charges.")
            return
        for obj, amount in MATERIALS.items():
            inv_remove(inv, obj, amount * batches)
        added = batches * BATCH_CHARGES
        self.charges.add_charges(session, inv, first_slot, added, VAROBJ, MAX_CHARGES)
        if item[0] == OBLIGATOR:
            inv_send(session, inv)
        mes(session, f"You add {added} charges to your Obligator.")

    def _check_held(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if 0 <= slot < len(inv) and inv[slot] and inv[slot][0] == OBLIGATOR:
            self._check(session, inv[slot])

    def _check_worn(self, session, **_):
        self._check(session, session.worn[WEARPOS_RIGHTHAND])

    def _check(self, session, item):
        count = self.charges.get_charges(session, item, VAROBJ)
        mes(session, f"Your Obligator has {count:,} charges left.")

    def _uncharge(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or not inv[slot] or inv[slot][0] != OBLIGATOR:
            return
        left = self.charges.get_charges(session, inv[slot], VAROBJ)
        if left == 0:
            mes(session, "Your Obligator has no charges to remove.")
            return
        refunds = {obj: left * amount // BATCH_CHARGES for obj, amount in MATERIALS.items()}
        refunds = {obj: amount for obj, amount in refunds.items() if amount}
        new_stacks = sum(not inv_count(inv, obj) for obj in refunds)
        if new_stacks > sum(item is None for item in inv) or any(
            not inv_has_space(inv, self.server, obj, amount) for obj, amount in refunds.items()
        ):
            mes(session, "Your inventory is too full to hold the shards and runes.")
            return
        for obj, amount in refunds.items():
            inv_add(inv, self.server, obj, amount)
        self.charges.remove_all_charges(session, inv, slot, VAROBJ)
        mes(session, "You uncharge your Obligator, regaining its ascension shards and runes.")
