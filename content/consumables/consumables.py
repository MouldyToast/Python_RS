"""Food and potion handling adapted from Near Reality (Zenyte)."""

__all__ = ["ConsumablesPlugin", "apply_stamina"]

import logging
import math
import random
from functools import partial

from api.areas.wilderness import in_wilderness
from api.combat.combat_weapon.combat_equipment import WEARPOS_BACK, WEARPOS_RING
from api.config import refs
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN, PRAYER_CAPES
from api.script.script_dsl import on_op_held
from api.player_output.ui_api import mes, run_client_script, start_buff_timers
from api.player_output.output import _flush_varps, _play_player_anim, _synth_sound
from api.stats.stats import (
    STAT_HITPOINTS, STAT_PRAYER, base_level, boost_stat, current_level,
    add_run_energy, heal_hitpoints, set_current_level, set_run_energy,
)
from api.combat.combat_commons import ANIM_PRIO_ATTACK, COMBAT_ACTIVECOMBAT_DELAY
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.mechanics.toxins.player_poison import (
    HITMARK_POISON, apply_antidote, cure_poison, reduce_poison,
)
from engine.events.event_bus import PluginScript
from engine.game.player_queue import cancel_action, process_tick_actions, queue_at_tick
from engine.game.inv import (
    INV_WORN, _get_inv, _stackable_ids, get_inv, inv_add, inv_remove, inv_send,
)

from content.bosses.toa import toa_mechanics
from content.consumables.consumable_defs import (
    AGI, ATT, DEF, DEFAULT, FOODS, HP, INEDIBLE_FOODS, MAG, POTIONS,
    PRAY, RNG, STR, FoodDef,
)

logger = logging.getLogger("rsprox.consumables")

EAT_ANIM = 829
EAT_SOUND = 2393
DRINK_SOUND = 2401
KARAMBWAN_DELAY = 2

VARBIT_ANTIFIRE = refs.varbits.antifire_potion
VARBIT_SUPER_ANTIFIRE = refs.varbits.super_antifire_potion
ANTIFIRE_COUNTDOWNS = {
    VARBIT_ANTIFIRE: (30, "antifire"),
    VARBIT_SUPER_ANTIFIRE: (20, "super antifire"),
}
VARBIT_STAMINA = refs.varbits.stamina_active
STAMINA_DURATION = 200

HOLY_WRENCH = 6714
PRAYER_RESTORE_CAPES = (*PRAYER_CAPES, MAX_CAPE, MAX_CAPE_WORN)
IMBUED_RINGS_OF_THE_GODS = (13202, 25252, 26764)

POTION_PUSHES_ACTION_DELAY = False
POTION_DELAY = 3

ADRENALINE_DURATION = 250
TOA_WARNING_LEAD = 17
ADRENALINE_BUFF = 4375
SALT_DURATION = 800
SALT_REAPPLY_INTERVAL = 25
SALT_BUFF = 4376
SALT_TIMER = refs.varbits.toa_midraidloot_stats_timer
TOA_COMBAT_STATS = (ATT, STR, DEF, RNG, MAG)
TEARS_RESTORES = (
    *(("restore", stat, 0.25, 3) for stat in TOA_COMBAT_STATS),
    ("restore", PRAY, 0.25, 10),
)

DEFAULT_EAT_START = "You eat the %s."
DEFAULT_EAT_END = "It heals some health."

CONSUME_VERBS = {"eat", "drink", "apply", "crush", "crack"}


def _consumable_refusal(player, item):
    match item.gate:
        case "wilderness":
            if not in_wilderness(player):
                return "This blighted item can be used only in the Wilderness."
        case "wilderness_or_ferox":
            if not in_wilderness(player, include_ferox=True):
                return "The blighted potion can be used only in the Wilderness."
        case "nmz_overload":
            return "You can only sip an overload while in the Nightmare zone."
        case "nmz_potion":
            return "You can only sip the potion while in the Nightmare zone."
        case gate if gate not in (None, "toa"):
            return "You can't consume that here."

    food = isinstance(item, FoodDef)
    return toa_mechanics.consumable_refusal(
        player, raid_only=item.gate == "toa", food=food,
        restores_hp=not food and item.restores_hitpoints,
    )


def _has_prayer_restore_bonus(session):
    worn = get_inv(session, INV_WORN)
    cape = worn[WEARPOS_BACK]
    ring = worn[WEARPOS_RING]
    if cape and cape[0] in PRAYER_RESTORE_CAPES:
        return True
    if ring and ring[0] in IMBUED_RINGS_OF_THE_GODS:
        return True
    return any(item and (item[0] == HOLY_WRENCH or item[0] in PRAYER_RESTORE_CAPES)
               for item in _get_inv(session))


def _apply_boosts(session, boosts):
    for kind, stat, percent, amount, *limits in boosts:
        if kind == "boost":
            boost_stat(session, stat, amount, percent)
            continue
        current = current_level(session, stat)
        base = session.max_hp if stat == STAT_HITPOINTS else base_level(session.stats, stat)
        if kind in ("restore", "prayer_restore"):
            cap = base + int(base * limits[0]) if limits else base
            if current >= cap:
                continue
            if kind == "prayer_restore" and _has_prayer_restore_bonus(session):
                percent += 0.02
            set_current_level(session, stat, min(cap, current + amount + int(base * percent)))
        elif kind == "debuff":
            set_current_level(session, stat, current - amount - math.floor(current * percent))


def _angler_heal(base):
    return base // 10 + 2 * (base // 25) + 5 * (base // 93) + 2


def _fx_anglerfish(session, tick):
    boost_stat(session, STAT_HITPOINTS, _angler_heal(session.max_hp))


def _end_onion(session, fdef):
    if session.hp < session.max_hp:
        if fdef.name == "ONION":
            return ("It makes your eyes water, but it does heal some "
                    "health.")
        return ("It makes your eyes water a little, but it does heal "
                "some health.")
    return "It's sad to see a grown man cry."


def _end_anglerfish(session, fdef):
    if session.hp >= session.max_hp + _angler_heal(session.max_hp):
        return None
    return "It heals some health."


END_FNS = {
    "onion": _end_onion,
    "anglerfish": _end_anglerfish,
}


def _fx_yum(session, tick):
    if session.hp < session.max_hp:
        mes(session, "Yum!")


def _fx_yuck(session, tick):
    mes(session, "Yuck!")


def _fx_kebab(session, tick):
    roll = random.randint(1, 100)
    if roll <= 66:
        mes(session, "It heals some health.")
        heal_hitpoints(session, int(session.max_hp * 0.10))
    elif roll <= 87:
        mes(session, "That was a good kebab. You feel a lot better.")
        heal_hitpoints(session, random.randint(10, 20))
    elif roll <= 96:
        mes(session, "That kebab didn't seem to do a lot.")
    else:
        mes(session, "Wow, that was an amazing kebab! You feel really "
                     "invigorated.")
        heal_hitpoints(session, 30)
        for stat in (ATT, STR, DEF):
            _apply_boosts(session, (
                ("boost", stat, 0, random.randint(1, 3)),))


def _fx_rock_cake(session, tick):
    mes(session, "Ow! I nearly broke a tooth!")
    if session.hp > 1:
        apply_typeless_hit(session, int(math.ceil(session.hp * 0.1)))


def _fx_cave_nightshade(session, tick):
    mes(session, "Ahhhh! What have I done!")
    if session.hp > 1:
        apply_typeless_hit(session, min(session.hp - 1, 15))


def _fx_poison_karambwan(session, tick):
    if session.hp > 1:
        apply_typeless_hit(session, min(session.hp - 1, 5), HITMARK_POISON)


def _fx_run(amount):
    def fx(session, tick):
        add_run_energy(session, amount)
    return fx


def _fx_run_rnd_5_10(session, tick):
    add_run_energy(session, random.randint(5, 10))


def _fx_run_30_cure(session, tick):
    add_run_energy(session, 30)
    cure_poison(session)


def _fx_zamorak_damage(session, tick):
    apply_typeless_hit(session, int(math.floor(session.hp * 0.12)))


def _fx_relicym(session, tick):
    logger.debug(f"[{session.username}] relicym's balm: disease system "
                 f"absent, no effect")


def _apply_antifire(varbit, duration, session, tick):
    session.antifire_deadlines[varbit] = tick + duration
    _update_antifire(session, varbit, duration)


def _update_antifire(session, varbit, remaining):
    interval, name = ANTIFIRE_COUNTDOWNS[varbit]
    session.varps.set_varbit(varbit, math.ceil(max(0, remaining) / interval))
    if remaining <= 0:
        session.antifire_deadlines[varbit] = 0
        mes(session, f"Your {name} potion has expired.")


def _reset_potion_timers(session, **_):
    _clear_toa_effects(session)
    cancel_action(session, VARBIT_STAMINA)
    session.varps.set_varbit(VARBIT_STAMINA, 0)
    session.antifire_deadlines = dict.fromkeys(ANTIFIRE_COUNTDOWNS, 0)
    for varbit in ANTIFIRE_COUNTDOWNS:
        session.varps.set_varbit(varbit, 0)


def apply_stamina(session, tick):
    queue_at_tick(session, VARBIT_STAMINA, tick + STAMINA_DURATION, _expire_stamina)
    session.varps.set_varbit(VARBIT_STAMINA, 1)


def _expire_stamina(session):
    session.varps.set_varbit(VARBIT_STAMINA, 0)
    mes(session, "Your stamina potion has expired.")


def _fx_stamina(session, tick):
    add_run_energy(session, 20)
    apply_stamina(session, tick)


def _fx_guthix_rest(session, tick):
    if session.hp < session.max_hp + 5:
        mes(session, "The tea boosts your hitpoints.")
    add_run_energy(session, 5)
    reduce_poison(session, tick)


def _fx_toa_tears(session, tick):
    _apply_boosts(session, TEARS_RESTORES)
    for ally in toa_mechanics.nearby_allies(session):
        if current_level(ally, PRAY) < base_level(ally.stats, PRAY):
            _apply_boosts(ally, (("restore", PRAY, 0.10, 10),))
            mes(ally, f"{session.username} has restored some of your prayer points.")


def _fx_toa_ambrosia(session, tick):
    for stat, base, percent, amount in (
        (HP, session.max_hp, 25, 2),
        (PRAY, base_level(session.stats, PRAY), 20, 5),
    ):
        target = base + base * percent // 100 + amount
        if current_level(session, stat) < target:
            set_current_level(session, stat, target)
    set_run_energy(session, 100)
    apply_antidote(session, tick, poison_ticks=1200)


def _refresh_salts(session, remaining):
    for stat in TOA_COMBAT_STATS:
        boost_stat(session, stat, 11, 0.16)
    add_run_energy(session, 25)
    session.varps.set_varbit(SALT_TIMER, math.ceil(remaining / SALT_REAPPLY_INTERVAL))


def _fx_toa_salt(session, tick):
    session.salt_until = tick + SALT_DURATION
    _refresh_salts(session, SALT_DURATION)
    start_buff_timers(session, tick, SALT_BUFF, duration=session.salt_until)


def _clear_salts(session):
    active = getattr(session, "salt_until", 0)
    session.salt_until = 0
    if getattr(session, "varps", None) is not None:
        session.varps.set_varbit(SALT_TIMER, 0)
    if active:
        for stat in TOA_COMBAT_STATS:
            set_current_level(session, stat, base_level(session.stats, stat))
        _flush_varps(session)
        run_client_script(session, refs.client_scripts.buff_bar_start, SALT_BUFF, 0)


def _start_restore(session, tick, restore):
    _apply_boosts(session, restore.boosts)
    deadline = tick + restore.duration
    session.toa_restores[restore] = deadline
    start_buff_timers(session, tick, restore.buff, duration=deadline)


def _clear_restore(session, restore):
    del session.toa_restores[restore]
    run_client_script(session, refs.client_scripts.buff_bar_start, restore.buff, 0)


def _tick_restores(session, tick):
    for restore, deadline in tuple(session.toa_restores.items()):
        remaining = deadline - tick
        if 0 <= remaining < restore.duration and remaining % restore.interval == 0:
            _apply_boosts(session, restore.boosts)
        if remaining <= 0:
            _clear_restore(session, restore)
            mes(session, f"The effects of the {restore.name} have worn off.")


def _fx_toa_adrenaline(session, tick):
    session.adrenaline_until = tick + ADRENALINE_DURATION
    session.varps.set_varbit(refs.varbits.toa_midraidloot_energy_active, 1)
    start_buff_timers(session, tick, ADRENALINE_BUFF, duration=session.adrenaline_until)


def _clear_adrenaline(session):
    active = getattr(session, "adrenaline_until", 0)
    session.adrenaline_until = 0
    if getattr(session, "varps", None) is not None:
        session.varps.set_varbit(refs.varbits.toa_midraidloot_energy_active, 0)
    if active:
        run_client_script(session, refs.client_scripts.buff_bar_start, ADRENALINE_BUFF, 0)


def _clear_toa_effects(session, **_):
    _clear_salts(session)
    if not hasattr(session, "toa_restores"):
        session.toa_restores = {}
    for restore in tuple(session.toa_restores):
        _clear_restore(session, restore)
    _clear_adrenaline(session)


def _on_instance_leave(player, key, **_):
    if key == "toa":
        _clear_toa_effects(player)


EFFECTS = {
    "anglerfish": _fx_anglerfish,
    "yum": _fx_yum,
    "yuck": _fx_yuck,
    "kebab": _fx_kebab,
    "rock_cake": _fx_rock_cake,
    "cave_nightshade": _fx_cave_nightshade,
    "poison_karambwan": _fx_poison_karambwan,
    "run_5": _fx_run(5),
    "run_10": _fx_run(10),
    "run_20": _fx_run(20),
    "run_50": _fx_run(50),
    "run_rnd_5_10": _fx_run_rnd_5_10,
    "run_30_cure": _fx_run_30_cure,
    "zamorak_damage": _fx_zamorak_damage,
    "antipoison_150": partial(apply_antidote, poison_ticks=150, reduce_venom=True),
    "antipoison_600": partial(apply_antidote, poison_ticks=600, reduce_venom=True),
    "antipoison_900": partial(apply_antidote, poison_ticks=900, reduce_venom=True),
    "antidote_pp": partial(apply_antidote, poison_ticks=1200),
    "anti_venom": partial(apply_antidote, poison_ticks=1200, venom_ticks=100),
    "anti_venom_plus": partial(apply_antidote, poison_ticks=1500, venom_ticks=300),
    "ext_anti_venom": partial(apply_antidote, poison_ticks=1770, venom_ticks=630),
    "sanfew": partial(apply_antidote, poison_ticks=600),
    "relicym": _fx_relicym,
    "antifire_600": partial(_apply_antifire, VARBIT_ANTIFIRE, 600),
    "antifire_1200": partial(_apply_antifire, VARBIT_ANTIFIRE, 1200),
    "super_antifire_300": partial(_apply_antifire, VARBIT_SUPER_ANTIFIRE, 300),
    "super_antifire_600": partial(_apply_antifire, VARBIT_SUPER_ANTIFIRE, 600),
    "stamina": _fx_stamina,
    "guthix_rest": _fx_guthix_rest,
    "toa_tears": _fx_toa_tears,
    "toa_ambrosia": _fx_toa_ambrosia,
    "toa_salt": _fx_toa_salt,
    "toa_adrenaline": _fx_toa_adrenaline,
}


class ConsumablesPlugin(PluginScript):

    def startup(self, bus, server):
        self.server = server
        from api.stats.stats import (
            STAT_AGILITY, STAT_ATTACK, STAT_DEFENCE, STAT_MAGIC,
            STAT_RANGED, STAT_STRENGTH)
        assert (ATT, DEF, STR, HP, RNG, PRAY, MAG, AGI) == (
            STAT_ATTACK, STAT_DEFENCE, STAT_STRENGTH, STAT_HITPOINTS,
            STAT_RANGED, STAT_PRAYER, STAT_MAGIC, STAT_AGILITY), \
            "consumable_defs stat ids drifted from api.stats"

        skipped = []
        nonstandard = 0

        def register(obj_id, handler):
            nonlocal nonstandard
            obj = server.entity_defs.objs.get(obj_id)
            options = obj.iops if obj is not None else {}
            for op, label in sorted(options.items()):
                if label.strip().lower() not in CONSUME_VERBS:
                    continue
                on_op_held(bus, op, obj_id, handler)
                if op != 1:
                    nonstandard += 1
                return
            skipped.append(obj_id)

        for obj_id in FOODS:
            register(obj_id, self._eat)
        for obj_id in INEDIBLE_FOODS:
            register(obj_id, self._deny)
        for potion in POTIONS:
            for doses_left, obj_id in enumerate(potion.ids):
                register(obj_id, partial(self._drink, potion, doses_left))

        bus.subscribe_unbound("session_engine_login", _reset_potion_timers)
        bus.subscribe_unbound("player_tick", self._tick)
        bus.subscribe_unbound("special_attack_adjust_cost", self._adjust_special_cost)
        bus.subscribe_unbound("instance_player_leave", _on_instance_leave)
        bus.subscribe_unbound("session_logout", _clear_toa_effects)
        bus.subscribe_unbound("player_death_finish", _clear_toa_effects)
        logger.info(f"consumables: {len(FOODS)} foods, "
                    f"{len(INEDIBLE_FOODS)} inedible, {len(POTIONS)} "
                    f"potion chains; "
                    f"{nonstandard} routed off op1")
        if skipped:
            logger.warning(f"consumables: {len(skipped)} obj(s) have no "
                           f"consume option in the cache and were not "
                           f"registered: {sorted(skipped)}")

    @staticmethod
    def _consumable_inventory(session, slot, obj_id, definition):
        inv = _get_inv(session)
        if not 0 <= slot < len(inv):
            return None
        item = inv[slot]
        if item is None or item[0] != obj_id or item[1] <= 0:
            return None
        refusal = _consumable_refusal(session, definition)
        if refusal:
            mes(session, refusal)
            return None
        return inv if inv[slot] == item else None

    def _consume_slot(self, inv, slot, obj_id, leftover):
        if leftover is None:
            if inv[slot][1] > 1 and obj_id not in _stackable_ids(self.server):
                return False
            return inv_remove(inv, obj_id, slot=slot) == 1

        if inv[slot] != (obj_id, 1):
            return False
        if leftover in _stackable_ids(self.server):
            inv[slot] = None
            inv_add(inv, self.server, leftover)
        else:
            inv[slot] = (leftover, 1)
        return True

    @staticmethod
    def _push_action_delay(session, tick, delay):
        combat = session.combat
        if session.action_delay > tick or combat.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            session.action_delay = max(session.action_delay, tick) + delay

    def _deny(self, session, slot=-1, obj_id=-1, **_):
        msg = INEDIBLE_FOODS.get(obj_id) or "Nothing interesting happens."
        mes(session, msg)

    def _eat(self, session, slot, obj_id, **_):
        food = FOODS[obj_id]
        tick = self.server.tick
        if food.combo:
            if getattr(session, "karambwan_delay_until", 0) > tick:
                return
        elif (getattr(session, "food_delay_until", 0) > tick
              or getattr(session, "potion_delay_until", 0) > tick):
            return

        inv = self._consumable_inventory(session, slot, obj_id, food)
        if inv is None:
            return
        if not self._consume_slot(inv, slot, obj_id, food.leftover):
            return
        self._food_feedback(session, obj_id, food)
        inv_send(session, inv)

        session.food_delay_until = tick + food.delay
        self._push_action_delay(session, tick, food.delay)
        if food.combo:
            session.karambwan_delay_until = tick + KARAMBWAN_DELAY
            session.potion_delay_until = tick + POTION_DELAY
        if food.effect:
            EFFECTS[food.effect](session, tick)
        if food.heal_range:
            heal_hitpoints(session, random.randint(*food.heal_range))
        elif food.heal_pct:
            heal_hitpoints(session, math.ceil(session.max_hp * food.heal_pct))
        elif food.heal:
            heal_hitpoints(session, food.heal)
        if food.boosts:
            _apply_boosts(session, food.boosts)
        logger.debug("[%s] ate %s (hp %s/%s)", session.username, food.name or obj_id,
                     session.hp, session.max_hp)

    def _food_feedback(self, session, obj_id, food):
        _synth_sound(session, EAT_SOUND)
        _play_player_anim(session, session.combat, EAT_ANIM, ANIM_PRIO_ATTACK)
        start = DEFAULT_EAT_START if food.start == DEFAULT else food.start
        if start:
            name = self.server.entity_defs.objs[obj_id].name.lower()
            mes(session, start % name if "%s" in start else start)
        if food.end_fn:
            end = END_FNS[food.end_fn](session, food)
        elif food.end == DEFAULT:
            end = DEFAULT_EAT_END if session.hp < session.max_hp else None
        else:
            end = food.end
        if end:
            mes(session, end)

    def _drink(self, potion, doses_left, session, slot, obj_id, **_):
        tick = self.server.tick
        if getattr(session, "potion_delay_until", 0) > tick:
            return

        inv = self._consumable_inventory(session, slot, obj_id, potion)
        if inv is None:
            return
        leftover = potion.ids[doses_left - 1] if doses_left else potion.vial
        if not self._consume_slot(inv, slot, obj_id, leftover):
            return
        self._drink_feedback(session, obj_id, potion, doses_left)
        inv_send(session, inv)

        session.potion_delay_until = tick + POTION_DELAY
        if POTION_PUSHES_ACTION_DELAY:
            self._push_action_delay(session, tick, POTION_DELAY)
        if potion.timed_restore:
            _start_restore(session, tick, potion.timed_restore)
        if potion.effect:
            EFFECTS[potion.effect](session, tick)
        if potion.boosts:
            _apply_boosts(session, potion.boosts)
        logger.debug("[%s] drank %s (%s doses left)", session.username, potion.key, doses_left)

    def _drink_feedback(self, session, obj_id, potion, doses_left):
        _play_player_anim(session, session.combat, EAT_ANIM, ANIM_PRIO_ATTACK)
        _synth_sound(session, DRINK_SOUND)
        start = potion.start
        if start:
            if "%s" in start:
                name = self.server.entity_defs.objs[obj_id].name.lower().partition("(")[0].strip()
                start = start % (name.removesuffix(" potion") + " potion")
            mes(session, start)

        end = potion.end if doses_left else potion.empty
        if end == DEFAULT:
            unit = "dose" if doses_left == 1 else "doses"
            end = f"You have {doses_left} {unit} of potion left."
        if end:
            mes(session, end)

    def _adjust_special_cost(self, event):
        if getattr(event.player, "adrenaline_until", 0) > self.server.tick:
            event.divisor = 2

    def _tick(self, session=None, tick=0, **_):
        if session is None or getattr(session, "stats", None) is None:
            return

        for varbit, deadline in session.antifire_deadlines.items():
            if deadline:
                _update_antifire(session, varbit, deadline - tick)

        process_tick_actions(session, tick, keys=(VARBIT_STAMINA,))

        if session.toa_restores and session.hp > 0:
            _tick_restores(session, tick)

        if session.adrenaline_until:
            remaining = session.adrenaline_until - tick
            if remaining <= 0:
                _clear_adrenaline(session)
                mes(session, "The effects of the liquid adrenaline have worn off.")
            elif remaining == TOA_WARNING_LEAD:
                mes(session, "The effects of the liquid adrenaline will wear off in 10 seconds.")

        if session.salt_until:
            remaining = session.salt_until - tick
            if remaining <= 0:
                _clear_salts(session)
                mes(session, "The effects of the smelling salts have worn off.")
            elif remaining == TOA_WARNING_LEAD:
                mes(session, "The effects of the smelling salts will wear off in 10 seconds.")
                _refresh_salts(session, remaining)
            elif remaining < SALT_DURATION and remaining % SALT_REAPPLY_INTERVAL == 0:
                _refresh_salts(session, remaining)
