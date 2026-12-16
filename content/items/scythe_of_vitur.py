"""The Scythe of Vitur's hit sequence and charging, from TSPS."""

import random

from api.config import refs
from api.areas.multiway import in_multiway, npc_in_multiway
from api.combat.attack_registry import MeleeWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, HitType, PendingHit
from api.combat.combat_formulas.combat_formulas import hit_chance
from api.combat.combat_position import edge_distance
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.method.impl.melee_combat_method import melee_rolls
from api.inv_plugin.combat_equipment_ops import after_equipment_change
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.dialogs import choice_dialog, item_statement, mesbox
from api.player_output.output import _flush_varps, _play_npc_anim, _play_player_anim, _synth_sound
from api.player_output.ui_api import count_dialog, mes
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_loc, on_op_loc_u, on_op_worn
from api.stats.stats import add_combat_xp
from content.items.powered_staff import PRESET_TEXT, plain_amount, refund_resources, take_plain
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import _get_inv, inv_count, inv_send
from engine.game.item import item_meta, item_stack


CHARGED = {22325: 22486, 25736: 25738, 25739: 25741}
UNCHARGED = {empty: full for full, empty in CHARGED.items()}
SCYTHES = CHARGED.keys() | UNCHARGED.keys()
CHARGES_KEY = "scythe-of-vitur-charges"
MAX_CHARGES = 20_000
CHARGES_PER_VIAL = 100
RUNES_PER_VIAL = 200
BLOOD_RUNE = 565
VIAL_OF_BLOOD, NOTED_VIAL_OF_BLOOD = 22446, 22447
WELL_LOCS = (33085, 32654, 32985)
WELL_VARBIT = refs.varbits.tob_lobby_well_contents  # tob_lobby_well_contents, in sets of 100 on a persistent varp
WELL_MAX_SETS = 10_000

_DIRECTIONS = ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1))


def charges(item):
    value = (item_meta(item) or {}).get(CHARGES_KEY)
    return min(MAX_CHARGES, max(0, value)) if type(value) is int else 0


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


def hit_count(target):
    return max(1, min(3, target.size))


def cleave_targets(world, session, primary):
    room = 3 - hit_count(primary)
    if not room or not in_multiway(session) or not npc_in_multiway(primary, session):
        return ()
    dx = (primary.cur_x > session.cur_x) - (primary.cur_x < session.cur_x)
    dz = (primary.cur_z > session.cur_z) - (primary.cur_z < session.cur_z)
    if not (dx or dz):
        return ()
    facing = _DIRECTIONS.index((dx, dz))
    tiles = tuple((session.cur_x + x, session.cur_z + z)
                  for x, z in (_DIRECTIONS[(facing + offset) % 8] for offset in (-1, 0, 1)))
    targets = []
    for npc in world.npcs_in_range(session.cur_x, session.cur_z, session.cur_level):
        if npc.index == primary.index or npc.dead or (npc.max_hp > 0 and npc.hp <= 0):
            continue
        if not any(npc.cur_x <= x < npc.cur_x + npc.size and npc.cur_z <= z < npc.cur_z + npc.size
                   for x, z in tiles):
            continue
        if edge_distance(primary, npc) > 2 or not npc_in_multiway(npc, session):
            continue
        if npc.defn is None or not any(op and op.lower() == "attack" for op in npc.defn.ops.values()):
            continue
        targets.append(npc)
        if len(targets) == room:
            break
    return targets


class ScytheOfVitur(MeleeWeapon):
    def __init__(self, server):
        self.server = server

    def attack(self, session, target, attack, tick=0):
        combat = self.server.combat_system
        equipment, npc_combat = combat.equipment, combat.npc_combat
        state = session.combat
        weapon = session.worn[WEARPOS_RIGHTHAND]
        mode = session.varps.get_varp(refs.varps.com_mode)
        attack_type, style = equipment.stance_type_style(weapon[0], mode)
        sequence = equipment.weapon_attack_animation(weapon[0], mode, attack_type, against_npc=True)
        _play_player_anim(session, state, sequence, ANIM_PRIO_ATTACK)
        _synth_sound(session, equipment.melee_attack_sound(weapon[0], mode))

        blows = []
        hit_index = 0
        for npc in (target, *cleave_targets(self.server.npc_world, session, target)):
            _ensure_npc_hp(npc_combat, npc)
            defs = npc_combat.get(npc.type_id)
            attack_roll, defence, maximum = melee_rolls(equipment, session, npc, defs, attack_type, style)
            chance = hit_chance(attack_roll, defence)
            remaining = npc.hp
            count = hit_count(target) if npc is target else 1
            hits = []
            for index in range(hit_index, hit_index + count):
                damage = random.randint(0, maximum >> index) if random.random() < chance else 0
                damage = min(damage, remaining)
                hits.append(damage)
                remaining -= damage
            blows.append((npc, hits))
            hit_index += count

        if weapon[0] in CHARGED and any(any(hits) for _, hits in blows):
            left = charges(weapon) - 1
            session.worn[WEARPOS_RIGHTHAND] = with_charges(weapon, left)
            if left <= 0:
                after_equipment_change(combat.equip_ctx, session, preserve_special=True)
                mes(session, "Your scythe of vitur has run out of charges.")

        block = npc_combat.get(target.type_id).block_anim
        if block >= 0:
            _play_npc_anim(state, target, block, ANIM_PRIO_DEFEND)
        # PendingHit has a default delay of zero; CombatFactory adds one tick for NPC targets.
        for npc, hits in blows:
            for damage in hits:
                add_combat_xp(session, style, damage)
                state.pending_hits.append(PendingHit(
                    target_index=npc.index, damage=damage, delay=1,
                    hit_type=HitType.MELEE, source_index=session.player_index,
                    target_life=(npc, npc.spawn_generation),
                ))
            npc.retaliate_queue.append((session.player_index, tick + 1))
            state.engaged_npcs.add(npc.index)
            npc.aggressive_player = session.player_index
            npc.last_combat = max(npc.last_combat, tick)
        return True


def material_sets(inv):
    vials = plain_amount(inv, VIAL_OF_BLOOD) + plain_amount(inv, NOTED_VIAL_OF_BLOOD)
    return min(vials, plain_amount(inv, BLOOD_RUNE) // RUNES_PER_VIAL)


def take_materials(inv, sets):
    unnoted = min(sets, plain_amount(inv, VIAL_OF_BLOOD))
    take_plain(inv, VIAL_OF_BLOOD, unnoted)
    take_plain(inv, NOTED_VIAL_OF_BLOOD, sets - unnoted)
    take_plain(inv, BLOOD_RUNE, sets * RUNES_PER_VIAL)


def only_preset_materials(inv):
    return (inv_count(inv, VIAL_OF_BLOOD) + inv_count(inv, NOTED_VIAL_OF_BLOOD) > 0
            and inv_count(inv, BLOOD_RUNE) >= RUNES_PER_VIAL)


def well_sets(session):
    return min(WELL_MAX_SETS, max(0, session.varps.get_varbit(WELL_VARBIT)))


def set_well(session, count):
    session.varps.set_varbit(WELL_VARBIT, count)
    _flush_varps(session)


def scythe_room(item):
    return (MAX_CHARGES - charges(item)) // CHARGES_PER_VIAL


class ScytheOfViturPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        method = ScytheOfVitur(server)
        for obj_id in SCYTHES:
            server.weapon_repo.register(obj_id, method)
            for material in (VIAL_OF_BLOOD, BLOOD_RUNE):
                on_op_held_u(bus, obj_id, material, self.charge)
            if obj_id in CHARGED:
                on_op_held(bus, 3, obj_id, self.check)
                on_op_worn(bus, 2, obj_id, self.check)
                on_op_held(bus, 4, obj_id, self.uncharge)
        for loc_id in WELL_LOCS:
            on_op_loc(bus, 1, loc_id, self.charge_at_well)
            on_op_loc(bus, 2, loc_id, self.fill_well)
            on_op_loc(bus, 3, loc_id, self.check_well)
            on_op_loc(bus, 4, loc_id, self.empty_well)
            on_op_loc_u(bus, loc_id, self.scythe_on_well)

    @staticmethod
    def check(session, slot=None, wearpos=None, **_):
        item = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        mes(session, f"Your scythe of vitur has {charges(item):,} charges left.")

    @staticmethod
    def charge(session, first_slot, **_):
        inv = _get_inv(session)
        item = inv[first_slot]
        room = scythe_room(item)
        if not room:
            mes(session, "Your scythe cannot hold any more charges.")
            return
        sets = min(room, material_sets(inv))
        if not sets:
            mes(session, PRESET_TEXT if only_preset_materials(inv) else
                "You need a vial of blood and 200 blood runes for 100 charges.")
            return
        take_materials(inv, sets)
        added = sets * CHARGES_PER_VIAL
        inv[first_slot] = with_charges(item, charges(item) + added)
        inv_send(session, inv)
        mes(session, f"You add {added} charges to your scythe.")

    @staticmethod
    def uncharge(session, slot, **_):
        inv = _get_inv(session)
        if not charges(inv[slot]):
            mes(session, "Your scythe has no charges to remove.")
            return
        inv[slot] = with_charges(inv[slot], 0)
        inv_send(session, inv)
        mes(session, "You uncharge your scythe of vitur. The blood runes and vials of blood are lost.")

    def fill_well(self, session, **_):
        inv = _get_inv(session)
        if well_sets(session) >= WELL_MAX_SETS:
            mesbox(session, "The well is full.", None)
            return
        if not material_sets(inv):
            self.missing_materials(session, inv)
            return

        def prompt():
            most = min(material_sets(inv), WELL_MAX_SETS - well_sets(session))
            if most:
                count_dialog(session, f"How many sets of 100 charges do you wish to add? (Up to {most:,})",
                             lambda amount: self.fill_well_sets(session, amount))

        mesbox(session, "Mixing 1 vial of blood with the power of 200 blood runes into this well "
                        "will add 100 charges per set.", prompt)

    @staticmethod
    def missing_materials(session, inv):
        mes(session, PRESET_TEXT if only_preset_materials(inv) else
            "You need at least 200 blood runes and 1 vial of blood to start filling the well.")

    def fill_well_sets(self, session, requested):
        if requested < 1:
            return
        inv = _get_inv(session)
        current = well_sets(session)
        sets = min(requested, material_sets(inv), WELL_MAX_SETS - current)
        if sets < 1:
            self.missing_materials(session, inv)
            return
        take_materials(inv, sets)
        inv_send(session, inv)
        set_well(session, current + sets)
        amount = "one charge" if sets == 1 else f"{sets:,} charges"
        mesbox(session, f"You fill the well with {amount}.", None)

    @staticmethod
    def check_well(session, **_):
        sets = well_sets(session)
        text = "The well is empty."
        if sets:
            suffix = "" if sets == 1 else "s"
            text = f"The well contains {sets:,} set{suffix} of 100 charges."
        mesbox(session, text, None)

    def empty_well(self, session, **_):
        sets = well_sets(session)
        if not sets:
            mesbox(session, "The well is empty.", None)
            return
        inv = _get_inv(session)
        runes = sets * RUNES_PER_VIAL
        if not refund_resources(inv, self.server, [(BLOOD_RUNE, runes), (NOTED_VIAL_OF_BLOOD, sets)]):
            mes(session, "You don't have enough inventory space.")
            return
        inv_send(session, inv)
        set_well(session, 0)
        suffix = "" if sets == 1 else "s"
        mesbox(session, f"You take {runes:,} blood runes and {sets:,} vial{suffix} of blood "
                        "out of the well - which are magically converted to noted form.", None)

    def charge_at_well(self, session, **_):
        inv = _get_inv(session)
        item = next((entry for entry in inv if entry and entry[0] in SCYTHES), None)
        if item is None:
            mesbox(session, "You have nothing that can be charged here.", None)
            return
        self.scythe_at_well(session, item)

    def scythe_on_well(self, session, info, **_):
        inv = _get_inv(session)
        slot = info["sub"]
        item = inv[slot] if 0 <= slot < len(inv) else None
        if item is None or item[0] != info["obj"] or item[0] not in SCYTHES:
            mes(session, "Nothing interesting happens.")
            return
        self.scythe_at_well(session, item)

    def scythe_at_well(self, session, item):
        if item[0] not in CHARGED:
            self.lower_scythe(session, item)
            return

        def select(option):
            if not any(entry is item for entry in _get_inv(session)):
                return
            if option == 1:
                self.lower_scythe(session, item)
            elif option == 2:
                self.offer_uncharge(session, item)

        choice_dialog(session, "Select an option", ("Charge the scythe", "Uncharge the scythe"), select)

    def lower_scythe(self, session, item):
        if not scythe_room(item):
            item_statement(session, item[0], "Your scythe cannot hold any more charges.")
            return
        if not well_sets(session):
            mesbox(session, "The well is empty.", None)
            return

        def prompt():
            if not any(entry is item for entry in _get_inv(session)):
                return
            most = min(well_sets(session), scythe_room(item))
            if most:
                count_dialog(session, f"How many sets of 100 charges do you wish to apply? (Up to {most:,})",
                             lambda amount: self.apply_sets(session, item, amount))

        item_statement(session, item[0], "You lower your scythe into the well...", prompt)

    def apply_sets(self, session, item, requested):
        inv = _get_inv(session)
        slot = next((index for index, entry in enumerate(inv) if entry is item), None)
        sets = min(requested, well_sets(session), scythe_room(item))
        if slot is None or sets < 1:
            return
        added = sets * CHARGES_PER_VIAL
        inv[slot] = updated = with_charges(item, charges(item) + added)
        inv_send(session, inv)
        set_well(session, well_sets(session) - sets)
        definitions = self.server.combat_system.equipment
        item_statement(session, updated[0], f"You apply {added:,} charges to your {definitions.name(updated[0])}.")

    def offer_uncharge(self, session, item):
        sets = charges(item) // CHARGES_PER_VIAL
        if not sets:
            item_statement(session, item[0], "Your scythe does not have enough charges to deposit.")
            return
        if well_sets(session) + sets > WELL_MAX_SETS:
            mesbox(session, "The well cannot hold any more charges.", None)
            return
        item_statement(session, item[0],
                       f"If you uncharge your scythe into the well, {sets * CHARGES_PER_VIAL:,} charges "
                       "will be added to the well.",
                       lambda: choice_dialog(session, "Select an option", ("Proceed", "Cancel"),
                                             lambda option: self.uncharge_into_well(session, item) if option == 1 else None))

    @staticmethod
    def uncharge_into_well(session, item):
        inv = _get_inv(session)
        slot = next((index for index, entry in enumerate(inv) if entry is item), None)
        sets = charges(item) // CHARGES_PER_VIAL
        total = well_sets(session) + sets
        if slot is None or not sets or total > WELL_MAX_SETS:
            return
        inv[slot] = updated = with_charges(item, 0)
        inv_send(session, inv)
        set_well(session, total)
        item_statement(session, updated[0], f"You uncharge your scythe into the well. "
                       f"It now contains {total:,} sets of 100 charges.")
