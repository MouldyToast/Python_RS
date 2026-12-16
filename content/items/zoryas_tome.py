"""Zorya's tome item operations and built-in cast from pinned TSPS."""

from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from dataclasses import dataclass
from random import randint
from time import monotonic

from api.config import refs
from api.combat.attack_registry import MagicWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle, SYNTH_SPELLFAIL, cancel
from api.combat.combat_position import edge_distance
from api.player_output.output import (
    _broadcast_proj_anim, _flush_varps, _msg, _observers_of, _play_player_anim,
    _send_npc_spotanim, _send_player_spotanim,
)
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from api.stats.stats import add_magic_defensive_xp, add_magic_xp
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import _get_inv, inv_add, inv_count, inv_send
from engine.game.item import item_meta, item_stack
from engine.game.loc_world import _send_sound_area_to
from engine.game.proj_types import PROJ_MAGIC_SPELL, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT, proj_end_time
from engine.game.projectile import create_projectile

CHARGED = 34725
UNCHARGED = 34727
TOME_IDS = frozenset({CHARGED, UNCHARGED})
RUNES = ((9075, 3), (561, 2))
CHARGES_KEY = "zoryas-tome-charges"
PRESET_TEXT = "Preset items cannot be used for this."
MAX_CHARGES = 20_000
ATTACK_RANGE = 7
ATTACK_SPEED = 3
NO_CHARGES = "Your Zorya's tome has no charges! You need to charge it with astral and nature runes."
STANDARD = (15139, 15146, 4433, 4435, 4427, 4429)
SPECIAL = (15140, 15147, 4432, 4434, 4428, 4430)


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
    return item_stack(CHARGED if count else UNCHARGED, 1, meta)


def refresh_worn(session, server):
    from api.inv_plugin.combat_equipment_ops import after_equipment_change
    after_equipment_change(server.combat_system.equip_ctx, session, preserve_special=True)


def restricted(item):
    meta = item_meta(item) or {}
    return any(meta.get(key) for key in ("preset", "untradeable", "unbankable"))


@dataclass
class Flow:
    attacks: int
    expires: float


def active_flow(state, now):
    flow = state.zoryas_flow
    return flow if flow is not None and flow.attacks > 0 and now < flow.expires else None


class ZoryasTome(MagicWeapon):
    owns_attack_delay = True

    def cast_presentation(self, session, weapon):
        return STANDARD[1 if session.player_info_state.gender == 1 else 0], None

    def __init__(self, server):
        self.server = server
        self.manager = server.weapon_attack_manager

    def attack(self, session, target, attack, tick=0):
        state = session.combat
        tome = session.worn[3]
        remaining = charges(tome)
        if tome is None or tome[0] != CHARGED or not remaining:
            _msg(session, NO_CHARGES)
            cancel(session)
            return False

        session.worn[3] = with_charges(tome, remaining - 1)
        if remaining == 1:
            refresh_worn(session, self.server)
            _msg(session, "Your Zorya's tome has run out of charges.")

        armed = session.varps.get_varp(refs.varps.sa_attack)
        energy = session.varps.get_varp(refs.varps.sa_energy)
        special = bool(armed and energy >= 500)
        flow = active_flow(state, monotonic())
        buffed = not special and flow is not None
        if special:
            session.varps.set_varp(refs.varps.sa_energy, energy - 500)
        elif buffed:
            flow.attacks -= 1
        if armed:
            session.varps.set_varp(refs.varps.sa_attack, 0)
            _flush_varps(session)

        state.action_delay = tick + (2 if buffed else ATTACK_SPEED)
        anim, female_anim, start, female_start, travel, impact = SPECIAL if special else STANDARD
        female = session.player_info_state.gender == 1
        _play_player_anim(session, state, female_anim if female else anim, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, female_start if female else start, height=100)
        distance = edge_distance(session, target)
        # TSPS Projectile.getTiming normalizes the tome's 0/20, 43/31 spell shape.
        projectile = create_projectile(
            session, target, PROJ_MAGIC_SPELL, spotanim=travel,
            end_time=proj_end_time(PROJ_MAGIC_SPELL, distance),
        )
        _broadcast_proj_anim(session, projectile, target=target)
        # The tome's own hits method uses MagicCombatMethod.hitDelay and resolves
        # its impact when the hit lands, independently of the flight's end cycle.
        delay = 2 + (1 + distance) // 3
        boosted = special or buffed
        accurate = self.manager.roll_staff_accuracy(session, target, attack.style, 2.5 if boosted else 1.0)
        damage = 0
        if accurate:
            maximum = self.manager.calculate_staff_max_hit(session, target, 18, 1.6 if boosted else 1.0)
            roll = max(1, randint(0, maximum)) if maximum > 0 else 0
            damage = min(target.hp, roll)
            award_xp = add_magic_defensive_xp if attack.style is MagicAttackStyle.Longrange else add_magic_xp
            award_xp(session, damage)

        def resolve(caster, combat, npc, _damage, _tick):
            if not npc.dead:
                if accurate:
                    _send_npc_spotanim(caster, npc.slot_id, impact)
                else:
                    _send_npc_spotanim(caster, npc.slot_id, SPOT_FAILEDSPELL_IMPACT, height=SPOT_IMPACT_HEIGHT)
                    for observer in _observers_of(npc.cur_x, npc.cur_z, npc.level):
                        _send_sound_area_to(observer, SYNTH_SPELLFAIL, npc.cur_x, npc.cur_z,
                                            npc.level, range_tiles=10)
            if special and accurate:
                now = monotonic()
                combat.zoryas_flow = Flow(5 if active_flow(combat, now) else 3, now + 30)

        self.manager.queue_magic_hit(
            session, state, target, damage, projectile.end_time, delay, tick=tick,
            on_land=resolve, target_life=(target, target.spawn_generation), splash=not accurate,
        )
        return True


class ZoryasTomePlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        tome = ZoryasTome(server)
        for obj in TOME_IDS:
            server.weapon_repo.register(obj, tome)
            for rune, _ in RUNES:
                on_op_held_u(bus, obj, rune, self._charge)
            on_op_held(bus, 4, obj, self._charge_option)
        on_op_held(bus, 3, CHARGED, self._check)
        on_op_held(bus, 5, CHARGED, self._uncharge)
        on_op_worn(bus, 2, CHARGED, self._check)
        on_op_worn(bus, 3, CHARGED, self._charge_option)
        on_op_worn(bus, 2, UNCHARGED, self._charge_option)

    @staticmethod
    def _charge_option(session, **_):
        _msg(session, "Use 3 astral runes and 2 nature runes a charge on the tome to charge it.")

    @staticmethod
    def _check(session, slot=None, wearpos=None, **_):
        item = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        _msg(session, f"Your Zorya's tome has {charges(item):,} charges left.")

    def _charge(self, session, first_slot, second_slot, **_):
        inv = _get_inv(session)
        if restricted(inv[second_slot]):
            _msg(session, PRESET_TEXT)
            return
        tome = inv[first_slot]
        room = MAX_CHARGES - charges(tome)
        if not room:
            _msg(session, "Your Zorya's tome is already fully charged.")
            return
        counts = {rune: sum(item[1] for item in inv if item and item[0] == rune and not restricted(item))
                  for rune, _ in RUNES}
        applied = min(room, *(counts[rune] // quantity for rune, quantity in RUNES))
        if not applied:
            if all(inv_count(inv, rune) >= quantity for rune, quantity in RUNES):
                _msg(session, PRESET_TEXT)
            else:
                _msg(session, "You need three astral runes and two nature runes for each charge.")
            return
        for rune, quantity in RUNES:
            remaining = applied * quantity
            for slot, item in enumerate(inv):
                if not remaining:
                    break
                if item is None or item[0] != rune or restricted(item):
                    continue
                taken = min(remaining, item[1])
                left = item[1] - taken
                inv[slot] = item_stack(rune, left, item_meta(item)) if left else None
                remaining -= taken
        inv[first_slot] = with_charges(tome, charges(tome) + applied)
        inv_send(session, inv)
        _msg(session, f"You apply {applied:,} charge{'' if applied == 1 else 's'} to your Zorya's tome.")

    def _uncharge(self, session, slot, **_):
        inv = _get_inv(session)
        tome = inv[slot]
        count = charges(tome)
        if not count:
            _msg(session, "Your Zorya's tome has no charges to remove.")
            return
        free = inv.free_space()
        for rune, quantity in RUNES:
            stack = next((item for item in inv if item and item[0] == rune and not item_meta(item)), None)
            if stack is None:
                free -= 1
            if free < 0 or (stack is not None and stack[1] + quantity * count > 0x7fffffff):
                _msg(session, "Your inventory is too full to hold the runes.")
                return
        for rune, quantity in RUNES:
            inv_add(inv, self.server, rune, quantity * count)
        inv[slot] = with_charges(tome, 0)
        inv_send(session, inv)
        _msg(session, f"You uncharge your Zorya's tome, regaining {count * 3:,} astral and {count * 2:,} nature runes.")



class ZoryasTomeEffects(WeaponEffectPlugin):
    items = TOME_IDS
    effects = WeaponEffects(staff_range=ATTACK_RANGE, category="PoweredStaff", owns_special=True)
