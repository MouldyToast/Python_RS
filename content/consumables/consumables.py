"""Food and potion handling adapted from Near Reality (Zenyte)."""

__all__ = ["ConsumablesPlugin", "GATES", "register_gate",
           "add_run_energy", "send_run_energy"]

import logging
import math
import random
from functools import partial

from api.config import refs
from api.script.script_dsl import on_op_held
from api.player_output.ui_api import mes
from api.player_output.output import _play_player_anim, _synth_sound, _send
from api.stats.stats import (
    NUM_STATS, STAT_HITPOINTS, STAT_PRAYER, base_level, current_level,
    heal_hitpoints, set_current_level,
)
from api.combat.combat_commons import ANIM_PRIO_ATTACK, COMBAT_ACTIVECOMBAT_DELAY
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.mechanics.toxins.player_poison import (
    HITMARK_POISON, _set_severity, _severity, cure_poison, is_poisoned,
    weaken_venom,
)
from engine.events.event_bus import PluginScript
from engine.game.inv import (
    INV_WORN, _get_inv, _stackable_ids, get_inv, inv_add, inv_remove, inv_send,
)
from engine.game.player_queue import is_delayed
from net.player_codecs import run_energy

from content.consumables.consumable_defs import (
    AGI, ATT, DEF, DEFAULT, FOODS, HP, INEDIBLE_FOODS, MAG, POTIONS,
    PRAY, RNG, STR,
)

logger = logging.getLogger("rsprox.consumables")

EAT_ANIM = 829
EAT_SOUND = 2393
DRINK_SOUND = 2401
KARAMBWAN_DELAY = 2

VARBIT_ANTIFIRE = refs.varbits.antifire_potion
VARBIT_SUPER_ANTIFIRE = refs.varbits.super_antifire_potion
VARBIT_STAMINA = refs.varbits.stamina_active

HOLY_WRENCH = 6714
RING_OF_THE_GODS_I = 13202

POTION_PUSHES_ACTION_DELAY = False
POTION_DELAY = 3

BOOST_RESTORE_INTERVAL = 100
SALT_REAPPLY_INTERVAL = 25

DEFAULT_EAT_START = "You eat the %s."
DEFAULT_EAT_END = "It heals some health."

CONSUME_VERBS = {"eat", "drink", "apply", "crush", "crack"}

GATES = {
    "nmz_overload": None,
    "nmz_potion": None,
    "toa": None,
    "wilderness": None,
}

GATE_DENY = {
    "nmz_overload": "You can only sip an overload while in the "
                    "Nightmare zone.",
    "nmz_potion": "You can only sip the potion while in the "
                  "Nightmare zone.",
    "toa": "You can only consume this within the Tombs of Amascut.",
    "wilderness": "This blighted item can be used only in the "
                  "Wilderness.",
}


def register_gate(name, fn):
    GATES[name] = fn


def _gate_ok(session, gate):
    if gate is None:
        return True
    fn = GATES.get(gate)
    if fn is None or not fn(session):
        mes(session, GATE_DENY.get(gate, "You can't consume that here."))
        return False
    return True


def _carrying(session, *obj_ids):
    wanted = set(obj_ids)
    for inv_id in (None, INV_WORN):
        inv = _get_inv(session) if inv_id is None \
            else get_inv(session, INV_WORN)
        if inv is None:
            continue
        for entry in inv:
            if entry is not None and entry[0] in wanted:
                return True
    return False


def _apply_boosts(session, boosts):
    for kind, stat, percent, amount, *limits in boosts:
        current = current_level(session, stat)
        base = session.max_hp if stat == STAT_HITPOINTS else base_level(session.stats, stat)
        if kind == "boost":
            boosted = int(min(current, base) + amount + base * percent)
            if boosted > current:
                set_current_level(session, stat, boosted)
        elif kind == "restore":
            if current >= base:
                continue
            if stat == STAT_PRAYER and _carrying(session, HOLY_WRENCH, RING_OF_THE_GODS_I):
                percent += 0.02
            set_current_level(session, stat, min(base, current + amount + base * percent))
        elif kind == "debuff":
            set_current_level(session, stat, current - amount - math.floor(current * percent))
        elif kind == "capped":
            cap_percent, cap_amount = limits
            delta = amount + int(base * percent) * (1 if amount >= 0 else -1)
            cap = cap_amount + int(base * cap_percent) * (1 if cap_amount >= 0 else -1)
            set_current_level(session, stat, min(current + delta, base + cap))


def send_run_energy(session):
    e = getattr(session, "run_energy", 100.0)
    units = max(0, min(10000, int(e * 100)))
    _send(session, *run_energy(units), f"UPDATE_RUNENERGY({units})")


def add_run_energy(session, amount):
    e = getattr(session, "run_energy", 100.0)
    if e >= 100:
        return
    session.run_energy = min(100.0, e + amount)
    send_run_energy(session)


def _set_run_energy(session, value):
    session.run_energy = max(0.0, min(100.0, float(value)))
    send_run_energy(session)


def _angler_boost(base):
    return (0 if base < 10 else 3 if base < 20 else 4 if base < 25
            else 6 if base < 30 else 7 if base < 40 else 8 if base < 50
            else 11 if base < 60 else 12 if base < 70 else 13 if base < 75
            else 15 if base < 80 else 16 if base < 90 else 17 if base < 92
            else 22)


def _heal_anglerfish(session, fdef, tick):
    base = session.max_hp
    c = (2 if base < 25 else 4 if base < 50 else 6 if base < 75
         else 8 if base < 93 else 13)
    heal = base // 10 + c
    cap = base + _angler_boost(base)
    cur = session.hp
    if cur > cap + heal:
        return
    set_current_level(session, STAT_HITPOINTS, min(cur + heal, cap))


def _heal_overheal_flat(session, fdef, tick):
    heal = fdef.heal
    cap = session.max_hp + heal
    cur = session.hp
    if cur > cap + heal:
        return
    set_current_level(session, STAT_HITPOINTS, min(cur + heal, cap))


def _heal_silk_dressing(session, fdef, tick):
    session.silk_until = tick + 100


HEAL_FNS = {
    "anglerfish": _heal_anglerfish,
    "overheal_flat": _heal_overheal_flat,
    "silk_dressing": _heal_silk_dressing,
}


def _end_onion(session, fdef):
    if session.hp < session.max_hp:
        if fdef.name == "ONION":
            return ("It makes your eyes water, but it does heal some "
                    "health.")
        return ("It makes your eyes water a little, but it does heal "
                "some health.")
    return "It's sad to see a grown man cry."


def _end_anglerfish(session, fdef):
    if session.hp >= session.max_hp + _angler_boost(session.max_hp):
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


def _fx_antipoison(immunity_ticks):
    def fx(session, tick):
        if not weaken_venom(session, tick):
            cure_poison(session)
        session.poison_immune_until = tick + immunity_ticks
    return fx


def _fx_antidote_pp(session, tick):
    cure_poison(session)
    session.poison_immune_until = tick + 1200


def _fx_anti_venom(poison_ticks, venom_ticks):
    def fx(session, tick):
        cure_poison(session)
        session.poison_immune_until = tick + poison_ticks
        session.venom_immune_until = tick + venom_ticks
    return fx


def _fx_sanfew(session, tick):
    cure_poison(session)
    session.poison_immune_until = tick + 600


def _fx_relicym(session, tick):
    logger.debug(f"[{session.username}] relicym's balm: disease system "
                 f"absent, no effect")


def _fx_antifire(ticks):
    def fx(session, tick):
        session.antifire_until = tick + ticks
        session.varps.set_varbit(VARBIT_ANTIFIRE, ticks // 30)
    return fx


def _fx_super_antifire(ticks):
    def fx(session, tick):
        session.super_antifire_until = tick + ticks
        session.varps.set_varbit(VARBIT_SUPER_ANTIFIRE, ticks // 20)
    return fx


def _fx_stamina(session, tick):
    add_run_energy(session, 20)
    session.stamina_until = tick + 200
    session.varps.set_varbit(VARBIT_STAMINA, 1)


def _fx_guthix_rest(session, tick):
    if session.hp < session.max_hp + 5:
        mes(session, "The tea boosts your hitpoints.")
    add_run_energy(session, 5)
    if not weaken_venom(session, tick) and is_poisoned(session):
        sev = _severity(session) - 1
        if sev <= 0:
            cure_poison(session)
        else:
            _set_severity(session, sev)


def _fx_toa_tears(session, tick):
    cur = current_level(session, PRAY)
    base = base_level(session.stats, PRAY)
    set_current_level(session, PRAY, min(base, cur + base // 4 + 10))


def _fx_toa_ambrosia(session, tick):
    _set_run_energy(session, 100)
    cure_poison(session)
    session.poison_immune_until = tick + 1200
    base = session.max_hp
    set_current_level(session, STAT_HITPOINTS, base + base // 4 + 2)
    prayer = current_level(session, PRAY)
    set_current_level(session, PRAY, prayer + base_level(session.stats, PRAY) // 5 + 5)


def _apply_salt(session):
    for stat in (ATT, STR, DEF, MAG, RNG):
        cur = current_level(session, stat)
        base = base_level(session.stats, stat)
        set_current_level(session, stat, int(min(cur, base) + 11 + base * 0.16))


def _fx_toa_salt(session, tick):
    session.salt_until = tick + 800
    session.salt_clock = SALT_REAPPLY_INTERVAL
    _apply_salt(session)


def _fx_toa_scarab(session, tick):
    session.scarab_until = tick + 36


def _fx_toa_adrenaline(session, tick):
    session.adrenaline_until = tick + 250


def _fx_blighted_super_restore(session, tick):
    amount = int(8 + current_level(session, PRAY) * 0.27)
    _apply_boosts(session, tuple(
        ("restore", s, 0.25, amount)
        for s in range(23) if s != HP))


EFFECTS = {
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
    "antipoison_150": _fx_antipoison(150),
    "antipoison_600": _fx_antipoison(600),
    "antipoison_900": _fx_antipoison(900),
    "antidote_pp": _fx_antidote_pp,
    "anti_venom": _fx_anti_venom(1200, 100),
    "anti_venom_plus": _fx_anti_venom(1500, 300),
    "ext_anti_venom": _fx_anti_venom(1770, 630),
    "sanfew": _fx_sanfew,
    "relicym": _fx_relicym,
    "antifire_600": _fx_antifire(600),
    "antifire_1200": _fx_antifire(1200),
    "super_antifire_300": _fx_super_antifire(300),
    "super_antifire_600": _fx_super_antifire(600),
    "stamina": _fx_stamina,
    "guthix_rest": _fx_guthix_rest,
    "toa_tears": _fx_toa_tears,
    "toa_ambrosia": _fx_toa_ambrosia,
    "toa_salt": _fx_toa_salt,
    "toa_scarab": _fx_toa_scarab,
    "toa_adrenaline": _fx_toa_adrenaline,
    "blighted_super_restore": _fx_blighted_super_restore,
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

        bus.subscribe_unbound("player_tick", self._tick)
        logger.info(f"consumables: {len(FOODS)} foods, "
                    f"{len(INEDIBLE_FOODS)} inedible, {len(POTIONS)} "
                    f"potion chains; "
                    f"{nonstandard} routed off op1")
        if skipped:
            logger.warning(f"consumables: {len(skipped)} obj(s) have no "
                           f"consume option in the cache and were not "
                           f"registered: {sorted(skipped)}")

    @staticmethod
    def _consumable_inventory(session, slot, obj_id, gate):
        combat = session.combat
        if combat is None or combat.dying_ticks >= 0 or session.hp <= 0 or is_delayed(session):
            return None

        inv = _get_inv(session)
        if not 0 <= slot < len(inv):
            return None
        item = inv[slot]
        if item is None or item[0] != obj_id or item[1] <= 0:
            return None
        if not _gate_ok(session, gate) or inv[slot] != item:
            return None
        return inv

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
        if combat.action_delay > tick or combat.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            combat.action_delay = max(combat.action_delay, tick) + delay

    def _deny(self, session, slot=-1, obj_id=-1, **_):
        msg = INEDIBLE_FOODS.get(obj_id) or "Nothing interesting happens."
        mes(session, msg)

    def _eat(self, session, slot, obj_id, **_):
        food = FOODS[obj_id]
        inv = self._consumable_inventory(session, slot, obj_id, food.gate)
        if inv is None:
            return

        tick = self.server.tick
        if food.combo:
            if getattr(session, "karambwan_delay_until", 0) > tick:
                return
        elif (getattr(session, "food_delay_until", 0) > tick
              or getattr(session, "potion_delay_until", 0) > tick):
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
        if food.heal_fn:
            HEAL_FNS[food.heal_fn](session, food, tick)
        elif food.heal_range:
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
        inv = self._consumable_inventory(session, slot, obj_id, potion.gate)
        if inv is None:
            return
        tick = self.server.tick
        if getattr(session, "potion_delay_until", 0) > tick:
            return

        leftover = potion.ids[doses_left - 1] if doses_left else potion.vial
        if not self._consume_slot(inv, slot, obj_id, leftover):
            return
        self._drink_feedback(session, obj_id, potion, doses_left)
        inv_send(session, inv)

        session.potion_delay_until = tick + POTION_DELAY
        if POTION_PUSHES_ACTION_DELAY:
            self._push_action_delay(session, tick, POTION_DELAY)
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

    def _tick(self, session=None, tick=0, **_):
        if session is None or getattr(session, "stats", None) is None:
            return

        clock = getattr(session, "boost_restore_clock",
                        BOOST_RESTORE_INTERVAL)
        clock -= 1
        if clock <= 0:
            clock = BOOST_RESTORE_INTERVAL
            for stat in range(NUM_STATS):
                if stat in (STAT_PRAYER, STAT_HITPOINTS):
                    continue
                cur = session.stats[stat][0]
                base = base_level(session.stats, stat)
                if cur > base:
                    set_current_level(session, stat, cur - 1)
                elif cur < base:
                    set_current_level(session, stat, cur + 1)
            if session.hp > session.max_hp:
                set_current_level(session, STAT_HITPOINTS, session.hp - 1)
        session.boost_restore_clock = clock

        # antifire refresh counters -> the varbits dragonfire_protection
        # reads (set_varbit + varps.flush_changed dedupe repeat writes)
        af = getattr(session, "antifire_until", 0)
        if af:
            remaining = af - tick
            if remaining <= 0:
                session.antifire_until = 0
                session.varps.set_varbit(VARBIT_ANTIFIRE, 0)
                mes(session, "Your antifire potion has expired.")
            else:
                session.varps.set_varbit(
                    VARBIT_ANTIFIRE, (remaining + 29) // 30)
        saf = getattr(session, "super_antifire_until", 0)
        if saf:
            remaining = saf - tick
            if remaining <= 0:
                session.super_antifire_until = 0
                session.varps.set_varbit(VARBIT_SUPER_ANTIFIRE, 0)
                mes(session, "Your super antifire potion has expired.")
            else:
                session.varps.set_varbit(
                    VARBIT_SUPER_ANTIFIRE, (remaining + 19) // 20)

        # stamina window
        stam = getattr(session, "stamina_until", 0)
        if stam and stam - tick <= 0:
            session.stamina_until = 0
            session.varps.set_varbit(VARBIT_STAMINA, 0)
            mes(session, "Your stamina potion has expired.")

        # smelling salts: re-boost every 25 ticks, hard reset at expiry
        salt = getattr(session, "salt_until", 0)
        if salt:
            if salt - tick <= 0:
                session.salt_until = 0
                for stat in (ATT, STR, DEF, MAG, RNG):
                    set_current_level(session, stat, base_level(session.stats, stat))
                mes(session, "The effects of your smelling salt have "
                             "worn off, and you feel normal again.")
            else:
                sc = getattr(session, "salt_clock",
                             SALT_REAPPLY_INTERVAL) - 1
                if sc <= 0:
                    sc = SALT_REAPPLY_INTERVAL
                    _apply_salt(session)
                session.salt_clock = sc

        # silk dressing heal-over-time
        silk = getattr(session, "silk_until", 0)
        if silk and silk - tick > 0:
            heal_hitpoints(session, 1)
        elif silk:
            session.silk_until = 0
