"""Tumeken's shadow charge operations and built-in spell."""

import logging

from api.combat.combat_formulas.combat_attributes import CombatStaffAttributes
from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from api.combat.attack_registry import MagicWeapon
from api.combat.combat_commons import ANIM_PRIO_ATTACK, MagicAttackStyle, SYNTH_SPELLFAIL, cancel
from api.combat.combat_position import edge_distance
from api.parsers.equipment_group_definitions import TUMEKENS_SHADOW
from api.stats.stats import STAT_MAGIC, add_magic_defensive_xp, add_magic_xp
from engine.game.loc_world import _send_sound_area_to
from engine.game.proj_types import ProjAnimType, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT, proj_end_time
from engine.game.projectile import create_projectile, tile_distance

from engine.game.inv import INV_INVENTORY, _get_inv
from api.player_output.output import (
    _broadcast_proj_anim, _observers_of, _play_player_anim, _send_inv,
    _send_npc_spotanim, _send_player_spotanim, _synth_sound,
)
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from api.player_output.ui_api import count_dialog, mes

logger = logging.getLogger("rsprox.magic")

TUMEKENS_SHADOW_UNCHARGED = 27277
WEAPON_IDS = frozenset({TUMEKENS_SHADOW, TUMEKENS_SHADOW_UNCHARGED})
ATTACK_RANGE = 8
ATTACK_SPEED = 5
CAST_ANIMATION = 9493
CAST_GRAPHIC = 2125
TRAVEL_GRAPHIC = 2126
IMPACT_GRAPHIC = 2127
CAST_SOUND = 6410
IMPACT_SOUND = 1460
IMPACT_HEIGHT = 100
SOUND_RADIUS = 10

# TSPS TumekensShadow.plugin.js sends 62 * 4 and 31 * 4 in packet height units.
PROJECTILE = ProjAnimType(
    start_height=248, end_height=124, delay=56, angle=32,
    length_adjustment=16, progress=40, step_multiplier=10,
)
SOULRUNE = 566
CHAOSRUNE = 562
VAROBJ = "tumeken_charges"

MAX_CHARGES = 20_000
CHAOS_PER_CHARGE = 5
SOUL_PER_CHARGE = 2

_MSG_NO_CHARGES = ("Tumeken's Shadow has no charges! You need to "
                   "charge it with soul runes and chaos runes.")
_MSG_NO_SOUL = ("You don't appear to have any soul runes to charge "
                "Tumeken's shadow with.")
_MSG_NO_CHAOS = ("You don't appear to have any chaos runes to charge "
                 "Tumeken's shadow with.")
_MSG_FULL = "Your Tumeken's shadow is fully charged."
_MSG_NO_SPACE = ("You don't have enough inventory space for the runes "
                 "gained from uncharging Tumeken's Shadow.")


def _inv_total(inv, obj_id):
    return sum(c for o, c in filter(None, inv) if o == obj_id)


def _inv_del(inv, obj_id, count):
    """Strict aggregate delete across stacks (invDel). Caller verifies
    totals first; returns False (mutating nothing) when short."""
    if _inv_total(inv, obj_id) < count:
        return False
    remaining = count
    for i, slot in enumerate(inv):
        if remaining == 0:
            break
        if slot is None or slot[0] != obj_id:
            continue
        take = min(slot[1], remaining)
        inv[i] = (obj_id, slot[1] - take) if slot[1] > take else None
        remaining -= take
    return True


def _inv_add_stackable(inv, obj_id, count):
    """Merge into an existing stack or take the first free slot
    (invAddOrDrop with pre-checked space; runes are stackable)."""
    for i, slot in enumerate(inv):
        if slot is not None and slot[0] == obj_id:
            inv[i] = (obj_id, slot[1] + count)
            return True
    for i, slot in enumerate(inv):
        if slot is None:
            inv[i] = (obj_id, count)
            return True
    return False


class TumekensShadowChargingPlugin(PluginScript):
    def __init__(self):
        self.charges = None

    def startup(self, context, server):
        bus = context.event_bus
        charges = getattr(server, "obj_charges", None)
        if charges is None:
            logger.warning("tumekens_charging: obj_charges service "
                           "unavailable — skipping")
            return
        self.charges = charges
        charges.register_varobj(VAROBJ, 0, 14)
        charges.register_variants(charged=TUMEKENS_SHADOW, uncharged=TUMEKENS_SHADOW_UNCHARGED)

        on_op_held(bus, 2, TUMEKENS_SHADOW_UNCHARGED, self._wield_uncharged)
        on_op_held(bus, 3, TUMEKENS_SHADOW_UNCHARGED, self._op_charge)
        on_op_held(bus, 4, TUMEKENS_SHADOW, self._op_charge)
        on_op_held(bus, 5, TUMEKENS_SHADOW, self._op_uncharge)
        on_op_held(bus, 3, TUMEKENS_SHADOW, self._op_check_held)
        on_op_worn(bus, 2, TUMEKENS_SHADOW, self._op_check_worn)

        for staff in (TUMEKENS_SHADOW, TUMEKENS_SHADOW_UNCHARGED):
            for rune in (SOULRUNE, CHAOSRUNE):
                on_op_held_u(bus, staff, rune, self._op_charge_u)

        logger.info("tumekens_charging: held/worn/held-u ops registered")

    # ── op entries ───────────────────────────────────────────────────

    def _wield_uncharged(self, session, **_):
        mes(session, _MSG_NO_CHARGES)

    def _op_charge(self, session, slot=-1, **_):
        self._charge(session, slot)

    def _op_charge_u(self, session, first_slot=-1, **_):
        # onOpHeldU(staff, rune): first = the staff.
        self._charge(session, first_slot)

    def _op_check_held(self, session, slot=-1, **_):
        inv = _get_inv(session)
        obj = inv[slot] if 0 <= slot < len(inv) else None
        self._check_charges(session, obj)

    def _op_check_worn(self, session, **_):
        from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
        self._check_charges(session, session.worn[WEARPOS_RIGHTHAND])

    # ── charge (TumekensShadowCharging.charge) ───────────────────────

    def _charge(self, session, slot):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        if _inv_total(inv, SOULRUNE) == 0:
            mes(session, _MSG_NO_SOUL)
            return
        if _inv_total(inv, CHAOSRUNE) == 0:
            mes(session, _MSG_NO_CHAOS)
            return

        # Official behavior: the count dialog shows as long as the
        # player has at least one of each rune, even if the total is
        # not enough to apply a single charge.
        curr = self.charges.get_charges(session, inv[slot], VAROBJ)
        if curr >= MAX_CHARGES:
            mes(session, _MSG_FULL)
            return

        max_apply = min(MAX_CHARGES - curr, self._max_rune_charges(inv))
        question = (f"How many charges do you want to apply? "
                    f"(Up to {max_apply})")
        obj_id = inv[slot][0]

        def on_count(count, _slot=slot, _obj=obj_id):
            self._apply_charges(session, _slot, _obj, count)

        count_dialog(session, question, on_count)

    def _apply_charges(self, session, slot, expect_obj, count):
        """Revalidate the staff and runes when the count dialog resumes."""
        inv = _get_inv(session)
        cur_obj = inv[slot] if 0 <= slot < len(inv) else None
        if cur_obj is None or cur_obj[0] != expect_obj:
            return
        curr = self.charges.get_charges(session, cur_obj, VAROBJ)
        max_apply = min(MAX_CHARGES - curr, self._max_rune_charges(inv))
        requested = min(count, max_apply)
        if requested <= 0:
            return

        # invDel(chaos, soul) — strict, all-or-nothing.
        if _inv_total(inv, CHAOSRUNE) < requested * CHAOS_PER_CHARGE:
            return
        if _inv_total(inv, SOULRUNE) < requested * SOUL_PER_CHARGE:
            return
        _inv_del(inv, CHAOSRUNE, requested * CHAOS_PER_CHARGE)
        _inv_del(inv, SOULRUNE, requested * SOUL_PER_CHARGE)

        result = self.charges.add_charges(session, inv, slot, requested,
                                          VAROBJ, MAX_CHARGES)
        _send_inv(session, INV_INVENTORY, inv)
        from api.obj_charges.obj_charges import Charge
        if isinstance(result, Charge.Failure):
            return
        # Official message: uses "charges" even for a single charge.
        mes(session, f"You apply {requested} charges to your "
                     f"Tumeken's shadow.")

    @staticmethod
    def _max_rune_charges(inv):
        chaos = _inv_total(inv, CHAOSRUNE) // CHAOS_PER_CHARGE
        soul = _inv_total(inv, SOULRUNE) // SOUL_PER_CHARGE
        return min(chaos, soul)

    # ── check (TumekensShadowCharging.checkCharges) ───────────────────

    def _check_charges(self, session, obj):
        n = self.charges.get_charges(session, obj, VAROBJ)
        mes(session, f"Tumeken's shadow has {n} charges remaining.")

    # ── uncharge (TumekensShadowCharging.uncharge) ─────────────────────

    def _op_uncharge(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        curr = self.charges.get_charges(session, inv[slot], VAROBJ)
        if curr == 0:
            self.charges.remove_all_charges(session, inv, slot, VAROBJ)
            return

        space_req = 2
        if _inv_total(inv, SOULRUNE) > 0:
            space_req -= 1
        if _inv_total(inv, CHAOSRUNE) > 0:
            space_req -= 1
        free = sum(1 for s in inv if s is None)
        if free < space_req:
            mes(session, _MSG_NO_SPACE)
            return

        # choice2 confirmation skipped — no dialogue engine (see doc).
        removed = self.charges.remove_all_charges(session, inv, slot,
                                                  VAROBJ)
        if removed <= 0:
            return
        soul = removed * SOUL_PER_CHARGE
        chaos = removed * CHAOS_PER_CHARGE
        _inv_add_stackable(inv, SOULRUNE, soul)
        _inv_add_stackable(inv, CHAOSRUNE, chaos)
        _send_inv(session, INV_INVENTORY, inv)
        mes(session, f"You uncharge your Tumeken's shadow, regaining "
                     f"{soul:,} soul runes and {chaos:,} chaos runes "
                     f"in the process.")


def base_max_hit(magic_level):
    return magic_level // 3 + 1


def bonus_multiplier(in_toa):
    return 4 if in_toa else 3


def scaled_damage_bonus(bonus, in_toa):
    # Magic damage uses tenths of a percent. The Shadow caps the worn bonus at 100%.
    return min(1000, bonus * bonus_multiplier(in_toa))


def _play_area_sound(session, source, sound):
    x, z = source.cur_x, source.cur_z
    level = session.cur_level if source is session else source.level
    for observer in _observers_of(x, z, level):
        # The browser currently plays synth packets. Use the area sound for
        # other listeners and keep one synth for the caster.
        if observer is not session and tile_distance(observer.cur_x, observer.cur_z, x, z) <= 15:
            _send_sound_area_to(observer, sound, x, z, level, range_tiles=SOUND_RADIUS, drop_off=0)
    _synth_sound(session, sound)


class TumekensShadow(MagicWeapon):
    owns_attack_delay = True

    def cast_presentation(self, session, weapon):
        return CAST_ANIMATION, CAST_SOUND

    def __init__(self, manager, charges):
        self.manager = manager
        self.charges = charges

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        state = session.combat
        charge = self.charges.attempt_detract_weapon(session, VAROBJ)
        if charge.is_failure:
            mes(session, _MSG_NO_CHARGES)
            manager.stop_combat(session)
            return False

        if charge.fully_uncharged:
            mes(session, "Your Tumeken's shadow has run out of charges.")
        manager.set_next_attack_delay(state, tick, ATTACK_SPEED)

        _play_area_sound(session, session, CAST_SOUND)
        _play_player_anim(session, state, CAST_ANIMATION, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, CAST_GRAPHIC)
        end = proj_end_time(PROJECTILE, edge_distance(session, target))
        projectile = create_projectile(session, target, PROJECTILE, spotanim=TRAVEL_GRAPHIC, end_time=end)
        _broadcast_proj_anim(session, projectile, target=target)

        accurate = manager.roll_staff_accuracy(session, target, attack.style)
        damage = 0
        if accurate:
            maximum = base_max_hit(session.stats[STAT_MAGIC][0])
            damage = min(target.hp, manager.roll_staff_max_hit(session, target, maximum))
            award_xp = add_magic_defensive_xp if attack.style is MagicAttackStyle.Longrange else add_magic_xp
            award_xp(session, damage)

        def impact(caster, _state, npc, _damage, _tick):
            if npc.dead or caster.hp <= 0:
                return
            graphic = IMPACT_GRAPHIC if accurate else SPOT_FAILEDSPELL_IMPACT
            height = IMPACT_HEIGHT if accurate else SPOT_IMPACT_HEIGHT
            _send_npc_spotanim(caster, npc.slot_id, graphic, height=height)
            _play_area_sound(caster, npc, IMPACT_SOUND if accurate else SYNTH_SPELLFAIL)

        # PoweredStaff.hits uses the travel time in server ticks; CombatFactory
        # adds the NPC processing tick as the hit enters the queue.
        hit_delay = max(1, end // 30) + 1
        manager.queue_magic_hit(
            session, state, target, damage, end, hit_delay, tick=tick,
            on_land=impact, target_life=(target, target.spawn_generation), splash=not accurate,
        )
        if charge.fully_uncharged:
            manager.stop_combat(session)
            return False
        return manager.continue_combat(session)


class UnchargedTumekensShadow(MagicWeapon):
    owns_attack_delay = True

    def attack(self, session, target, attack, tick=0):
        mes(session, _MSG_NO_CHARGES)
        cancel(session)
        return False


class TumekensShadowWeaponsPlugin(PluginScript):
    def startup(self, context, server):
        server.weapon_repo.register(TUMEKENS_SHADOW_UNCHARGED, UnchargedTumekensShadow())
        server.weapon_repo.register(
            TUMEKENS_SHADOW, TumekensShadow(server.weapon_attack_manager, server.combat_charges),
        )



class TumekensShadowEffects(WeaponEffectPlugin):
    items = (TUMEKENS_SHADOW,)
    effects = WeaponEffects(staff_range=ATTACK_RANGE, accuracy_bonus=bonus_multiplier,
                            damage_bonus=scaled_damage_bonus,
                            staff_attribute=CombatStaffAttributes.TumekensShadow)



class EmptyShadowEffects(WeaponEffectPlugin):
    items = (TUMEKENS_SHADOW_UNCHARGED,)
    effects = WeaponEffects(staff_range=ATTACK_RANGE)
