"""
content/consumables.py — food & potions (eating and drinking).

Ported from Near Reality (Zenyte):
  content/consumables/Edible.java      eat flow (consume/applyEffects)
  content/consumables/Drinkable.java   drink flow + dose chain
  content/consumables/Consumable.java  Boost/Restoration/Debuff/CappedBoost
  content/consumables/ConsumableEffects.java  antifire/salt helpers
Data tables live in content/consumable_defs.py (machine-extracted +
hand-ported; see its header). This module owns all engine integration.

Delay model (Zenyte PlayerVariables food/potion/karambwan delays, kept
as ABSOLUTE ticks against server.tick, matching CombatState.action_delay
convention):
  - eat:            blocked while food OR potion delay pending; sets
                    food delay (3 ticks; pizzas/cake halves 1)
  - drink:          blocked while potion delay pending only; sets
                    potion delay 3.  This ordering is what produces the
                    real combo rule: food -> potion -> karambwan on one
                    tick works, potion-first blocks food.
  - karambwan:      combo=True defs check ONLY the karambwan clock,
                    then set karambwan(2) + potion(3) [+ the normal
                    food(3) via the default applyEffects path].
  - combat:         eating pushes the next swing back by the eat delay
                    when action-delayed or recently in combat
                    (st.last_combat + COMBAT_ACTIVECOMBAT_DELAY).
                    NR does NOT push it for potions; the wiki says sips
                    delay the next attack too — POTION_PUSHES_ACTION_
                    DELAY toggles the divergence (default: NR behavior).

Stat model integration: this is the module that introduces the
boost/drain split player.py:37 and combat_nvp.player_regen:987
anticipate.  session.stats[stat][0] is the VISIBLE level (drainable /
boostable), base derives from centi-xp (prayer_plugin._base_level
pattern).  Hitpoints live on session.hp / session.max_hp.  The
statBoostRestore loop (rsmod StatRegenScript: every 100 ticks each
stat steps 1 toward base; prayer excluded; hp handled by the existing
player_regen upward + overheal decay downward here) runs off the
"player_tick" unbound event.

Adaptation notes (engine differences, per module convention):
  - ForceTalk ("Yum!", "Ow! I nearly broke a tooth!") -> mes() chatbox
    fallback; no SAY extended-info setter exists yet (player_info.py
    lists the SAY mask but nothing writes it).
  - Venom does not exist (player_poison.py:41 inert stubs) — venom
    cures degrade to cure_poison(), venom immunity timers are stored
    for when the system lands.  Disease (Relicym's) is a logged no-op.
  - Antifire needs no new system: dragonfire_protection.py already
    reads varbits 3981/6101; the potions set them (refresh counts,
    Zenyte ticks/30 and ticks/20) and the tick hook counts them down.
  - Stamina stores the 200-tick window + varbit 25 for the orb; the
    actual drain reduction wires into the run-energy system when that
    lands (run energy itself is session.run_energy 0..100, Zenyte
    scale, sent as p2 0..10000 per rsprot UpdateRunEnergyEncoder).
  - Liquid adrenaline stores session.adrenaline_until; halving the
    spec cost is a one-line follow-up in the spec-cost deduction site.
  - NMZ / ToA / wilderness gates are registerable predicates (GATES);
    unregistered gates deny with the official message — faithful for
    NMZ (no such area), placeholder for ToA until its module registers.
  - Poison immunity needs the one-line try_poison gate from
    consumables_patch_v1.md.
"""

__all__ = ["ConsumablesPlugin", "GATES", "register_gate",
           "add_run_energy", "send_run_energy"]

import logging
import math
import random

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_held
from api.player_output.ui_api import mes
from api.player_output.output import _play_player_anim, _synth_sound, _send
from api.stats.stats import (
    NUM_STATS, STAT_HITPOINTS, STAT_PRAYER, _send_stat, xp_for_level,
)
from api.combat.combat_commons import (
    ANIM_PRIO_ATTACK, COMBAT_ACTIVECOMBAT_DELAY, HEADBAR_HEALTH_30,
    HEADBAR_SEGMENTS, HITMARK_REGULAR_DAMAGE,
)
from api.mechanics.toxins.player_poison import (
    HITMARK_POISON, _set_severity, _severity, cure_poison, is_poisoned,
)
from engine.game.inv import INV_WORN, _get_inv, get_inv, inv_add, inv_send
from net.protocol_defs_r239 import ServerProt

from content.consumables.consumable_defs import (
    AGI, ATT, DEF, DEFAULT, FOODS, HP, INEDIBLE_FOODS, MAG, POTIONS,
    PRAY, RNG, STR,
)

logger = logging.getLogger("rsprox.consumables")

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

EAT_ANIM = 829                  # ConsumableAnimation.EAT_ANIM (drink too)
EAT_SOUND = 2393                # Edible.SOUND_EFFECT
DRINK_SOUND = 2401              # Drinkable.sound

VARBIT_ANTIFIRE = 3981          # dragonfire_protection VARBIT_ANTIFIRE_POTION
VARBIT_SUPER_ANTIFIRE = 6101    # ..VARBIT_SUPER_ANTIFIRE_POTION
VARBIT_STAMINA = 25             # stamina orb indicator (Zenyte sendBit(25,1))

HOLY_WRENCH = 6714              # +2% prayer restoration when carried
RING_OF_THE_GODS_I = 13202

# NR behavior: potions do not delay the next attack.  Wiki: they do.
POTION_PUSHES_ACTION_DELAY = False
POTION_DELAY = 3                # Drinkable.delay()

BOOST_RESTORE_INTERVAL = 100    # rsmod StatRegenScript stat regen cycle
SALT_REAPPLY_INTERVAL = 25      # smelling salts re-boost cadence

DEFAULT_EAT_START = "You eat the %s."
DEFAULT_EAT_END = "It heals some health."
DEFAULT_DRINK_START = "You drink some of your %s."
DEFAULT_DRINK_END = "You have %d dose%s of potion left."
DEFAULT_DRINK_EMPTY = "You have finished your potion."

# Inventory-op labels that mean "consume this".  Crush = smelling
# salts, Crack = blessed crystal scarab, Apply = silk dressing.
CONSUME_VERBS = {"eat", "drink", "apply", "crush", "crack"}

# ---------------------------------------------------------------------------
# area gates — registerable predicates.  None = area system absent:
# deny with the official line (faithful for NMZ, placeholder for ToA
# until content/toa_* registers one, wilderness until multiway exposes
# a check here).
# ---------------------------------------------------------------------------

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
    """Let area modules claim a gate: register_gate('toa', predicate).
    predicate(session) -> bool."""
    GATES[name] = fn


def _gate_ok(session, gate):
    if gate is None:
        return True
    fn = GATES.get(gate)
    if fn is None or not fn(session):
        mes(session, GATE_DENY.get(gate, "You can't consume that here."))
        return False
    return True


# ---------------------------------------------------------------------------
# stat access — the boost/drain split.  session.stats[stat][0] is the
# visible level; base = level implied by centi-xp; HP rides on
# session.hp / session.max_hp.
# ---------------------------------------------------------------------------

def _base_level(session, stat):
    """prayer_plugin._base_level pattern — xp-implied level."""
    cx = session.stats[stat][1]
    lvl = 1
    while lvl < 99 and cx // 100 >= xp_for_level(lvl + 1):
        lvl += 1
    return lvl


def _get_cur(session, stat):
    if stat == STAT_HITPOINTS:
        return session.hp
    return session.stats[stat][0]


def _get_base(session, stat):
    if stat == STAT_HITPOINTS:
        return session.max_hp
    return _base_level(session, stat)


def _set_cur(session, stat, level):
    level = max(0, int(level))
    if stat == STAT_HITPOINTS:
        if session.hp == level:
            return
        session.hp = level
        _, centi = session.stats[STAT_HITPOINTS]
        _send_stat(session, STAT_HITPOINTS, level, centi // 100)
        return
    cur, centi = session.stats[stat]
    if cur == level:
        return
    session.stats[stat] = [level, centi]
    _send_stat(session, stat, level, centi // 100)


def _carrying(session, *obj_ids):
    """Zenyte player.carryingItem — inventory or worn."""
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
    """Consumable.java Boost/Restoration/Debuff/CappedBoost, exact
    math (float truncation artifacts and all)."""
    for t in boosts:
        kind, stat, perc, amt = t[0], t[1], t[2], t[3]
        cur = _get_cur(session, stat)
        base = _get_base(session, stat)
        if kind == "boost":
            new = int(min(cur, base) + amt + base * perc)
            if new >= cur:
                _set_cur(session, stat, new)
        elif kind == "restore":
            if cur >= base:
                continue
            p = perc
            if stat == STAT_PRAYER and _carrying(
                    session, HOLY_WRENCH, RING_OF_THE_GODS_I):
                p += 0.02       # Restoration.hasPrayerBoostItem
            _set_cur(session, stat, min(base, int(cur + amt + base * p)))
        elif kind == "debuff":
            _set_cur(session, stat,
                     max(0, int(cur - amt - math.floor(cur * perc))))
        elif kind == "capped":
            cap_perc, cap_amt = t[4], t[5]
            delta = int(base * perc) * (1 if amt >= 0 else -1) + amt
            cap = int(base * cap_perc) * (1 if cap_amt >= 0 else -1) \
                + cap_amt
            add = delta if delta + cur <= base + cap \
                else base + cap - cur
            _set_cur(session, stat, cur + add)


def _heal(session, amount):
    """player.heal — cap at max, never reduce an overheal."""
    if amount <= 0 or session.hp >= session.max_hp:
        return
    _set_cur(session, STAT_HITPOINTS,
             min(session.hp + amount, session.max_hp))


def _self_hit(session, damage, hitmark=HITMARK_REGULAR_DAMAGE):
    """Rock cake / zamorak brew self-damage — the player_poison
    _poison_hit landing block with a selectable splat."""
    st = session.combat
    damage = min(damage, session.hp)
    if damage <= 0:
        return
    session.hp -= damage
    pis = session.player_info_state
    pis.pending_hitsplats.append((hitmark, damage, 0))
    fill = session.hp * HEADBAR_SEGMENTS // session.max_hp
    pis.pending_headbar = (HEADBAR_HEALTH_30, fill)
    _, centi = session.stats[STAT_HITPOINTS]
    _send_stat(session, STAT_HITPOINTS, session.hp, centi // 100)
    if session.hp <= 0:
        from api.combat.death.player_death import player_death
        player_death(session, st)


# ---------------------------------------------------------------------------
# run energy — Zenyte 0..100 scale on session.run_energy, wire p2
# 0..10000 (rsprot UpdateRunEnergyEncoder, @Consistent).
# ---------------------------------------------------------------------------

def send_run_energy(session):
    e = getattr(session, "run_energy", 100.0)
    units = max(0, min(10000, int(e * 100)))
    _send(session, ServerProt.UPDATE_RUNENERGY,
          units.to_bytes(2, "big"), f"UPDATE_RUNENERGY({units})")


def add_run_energy(session, amount):
    e = getattr(session, "run_energy", 100.0)
    if e >= 100:
        return
    session.run_energy = min(100.0, e + amount)
    send_run_energy(session)


def _set_run_energy(session, value):
    session.run_energy = max(0.0, min(100.0, float(value)))
    send_run_energy(session)


# ---------------------------------------------------------------------------
# heal_fn / end_fn registries — the anglerfish-class overrides
# ---------------------------------------------------------------------------

def _angler_boost(base):
    """Food.java ANGLERFISH heal() boost tiers."""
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
    if cur > cap + heal:        # verbatim Zenyte guard
        return
    _set_cur(session, STAT_HITPOINTS, min(cur + heal, cap))


def _heal_overheal_flat(session, fdef, tick):
    """HONEY_LOCUST — heal that may overheal to base + heal."""
    heal = fdef.heal
    cap = session.max_hp + heal
    cur = session.hp
    if cur > cap + heal:
        return
    _set_cur(session, STAT_HITPOINTS, min(cur + heal, cap))


def _heal_silk_dressing(session, fdef, tick):
    """SILK_DRESSING — 100-tick heal-over-time (Zenyte TickVariable
    SILK_DRESSING; +1 hp/tick approximation, flagged in defs)."""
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
    # appearance gender is hardcoded male (player_info.py:1013)
    return "It's sad to see a grown man cry."


def _end_anglerfish(session, fdef):
    if session.hp >= session.max_hp + _angler_boost(session.max_hp):
        return None
    return "It heals some health."


END_FNS = {
    "onion": _end_onion,
    "anglerfish": _end_anglerfish,
}


# ---------------------------------------------------------------------------
# effects registry — Food/Potion onConsumption bodies.  Signature:
# fn(session, server, tick).  Run BEFORE heal and boosts, matching
# Zenyte applyEffects ordering.
# ---------------------------------------------------------------------------

def _fx_yum(session, server, tick):
    if session.hp < session.max_hp:
        mes(session, "Yum!")            # ForceTalk fallback (see header)


def _fx_yuck(session, server, tick):
    mes(session, "Yuck!")


def _fx_kebab(session, server, tick):
    """Food.java KEBAB — the 1-100 outcome table."""
    roll = random.randint(1, 100)
    if roll <= 66:
        mes(session, "It heals some health.")
        _heal(session, int(session.max_hp * 0.10))
    elif roll <= 87:
        mes(session, "That was a good kebab. You feel a lot better.")
        _heal(session, random.randint(10, 20))
    elif roll <= 96:
        mes(session, "That kebab didn't seem to do a lot.")
    else:
        mes(session, "Wow, that was an amazing kebab! You feel really "
                     "invigorated.")
        _heal(session, 30)
        for stat in (ATT, STR, DEF):
            _apply_boosts(session, (
                ("boost", stat, 0, random.randint(1, 3)),))


def _fx_rock_cake(session, server, tick):
    mes(session, "Ow! I nearly broke a tooth!")
    if session.hp > 1:
        _self_hit(session, int(math.ceil(session.hp * 0.1)))


def _fx_cave_nightshade(session, server, tick):
    mes(session, "Ahhhh! What have I done!")
    if session.hp > 1:
        _self_hit(session, min(session.hp - 1, 15))


def _fx_poison_karambwan(session, server, tick):
    if session.hp > 1:
        _self_hit(session, min(session.hp - 1, 5), HITMARK_POISON)


def _fx_spider_stick(session, server, tick):
    """SPIDER_ON_STICK returns the skewer stick (stackable, so added
    rather than left in the slot — Zenyte comment)."""
    inv = _get_inv(session)
    inv_add(inv, server, 6305, 1)
    inv_send(session, inv)


def _fx_run(amount):
    def fx(session, server, tick):
        add_run_energy(session, amount)
    return fx


def _fx_run_rnd_5_10(session, server, tick):
    add_run_energy(session, random.randint(5, 10))


def _fx_run_30_cure(session, server, tick):
    add_run_energy(session, 30)
    cure_poison(session)


def _fx_zamorak_damage(session, server, tick):
    _self_hit(session, int(math.floor(session.hp * 0.12)))


def _fx_antipoison(immunity_ticks):
    def fx(session, server, tick):
        cure_poison(session)
        session.poison_immune_until = tick + immunity_ticks
    return fx


def _fx_antidote_pp(session, server, tick):
    cure_poison(session)                # venom cure -> poison cure (stub)
    session.poison_immune_until = tick + 1200


def _fx_anti_venom(poison_ticks, venom_ticks):
    def fx(session, server, tick):
        cure_poison(session)            # resetVenom stub — no venom yet
        session.poison_immune_until = tick + poison_ticks
        session.venom_immune_until = tick + venom_ticks
    return fx


def _fx_sanfew(session, server, tick):
    cure_poison(session)                # + cureDisease: no disease system
    session.poison_immune_until = tick + 600


def _fx_relicym(session, server, tick):
    # Zenyte weakenDisease — no disease system exists; logged no-op.
    logger.debug(f"[{session.username}] relicym's balm: disease system "
                 f"absent, no effect")


def _fx_antifire(ticks):
    def fx(session, server, tick):
        session.antifire_until = tick + ticks
        session.varps.set_varbit(VARBIT_ANTIFIRE, ticks // 30)
    return fx


def _fx_super_antifire(ticks):
    def fx(session, server, tick):
        session.super_antifire_until = tick + ticks
        session.varps.set_varbit(VARBIT_SUPER_ANTIFIRE, ticks // 20)
    return fx


def _fx_stamina(session, server, tick):
    add_run_energy(session, 20)
    session.stamina_until = tick + 200
    session.varps.set_varbit(VARBIT_STAMINA, 1)
    # drain-reduction wires into the run-energy drain when it lands


def _fx_guthix_rest(session, server, tick):
    if session.hp < session.max_hp + 5:
        mes(session, "The tea boosts your hitpoints.")
    add_run_energy(session, 5)
    # venom branch collapses to the poison branch (no venom system)
    if is_poisoned(session):
        sev = _severity(session) - 1
        if sev <= 0:
            cure_poison(session)
        else:
            _set_severity(session, sev)


def _fx_toa_tears(session, server, tick):
    """TOA_TEARS prayer top-up (base/4 + 10, capped at base).  The
    adjacent-player share is skipped — single-player server."""
    cur = _get_cur(session, PRAY)
    base = _get_base(session, PRAY)
    _set_cur(session, PRAY, min(base, cur + base // 4 + 10))


def _fx_toa_ambrosia(session, server, tick):
    _set_run_energy(session, 100)
    cure_poison(session)
    session.poison_immune_until = tick + 1200
    base = session.max_hp
    _set_cur(session, STAT_HITPOINTS,
             base + int(math.floor(base * 0.25)) + 2)
    pcur = _get_cur(session, PRAY)
    pbase = _get_base(session, PRAY)
    _set_cur(session, PRAY, pcur + int(math.floor(pbase * 0.2)) + 5)


def _apply_salt(session):
    """ConsumableEffects.applySalt — overload-style (.16, 11) on the
    five combat skills."""
    for stat in (ATT, STR, DEF, MAG, RNG):
        cur = _get_cur(session, stat)
        base = _get_base(session, stat)
        _set_cur(session, stat, int(min(cur, base) + 11 + base * 0.16))


def _fx_toa_salt(session, server, tick):
    session.salt_until = tick + 800
    session.salt_clock = SALT_REAPPLY_INTERVAL
    _apply_salt(session)


def _fx_toa_scarab(session, server, tick):
    # timer only — the scarab's prayer mechanics are a ToA follow-up
    session.scarab_until = tick + 36


def _fx_toa_adrenaline(session, server, tick):
    # spec-cost halving reads this in the spec deduction site (follow-up)
    session.adrenaline_until = tick + 250


def _fx_blighted_super_restore(session, server, tick):
    amount = int(8 + _get_cur(session, PRAY) * 0.27)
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
    "spider_stick": _fx_spider_stick,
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


# ---------------------------------------------------------------------------
# the plugin
# ---------------------------------------------------------------------------

class ConsumablesPlugin(PluginScript):

    def startup(self, bus, server):
        self.server = server
        # defs-local stat ids MUST match api/stats/stats.py
        from api.stats.stats import (
            STAT_AGILITY, STAT_ATTACK, STAT_DEFENCE, STAT_MAGIC,
            STAT_RANGED, STAT_STRENGTH)
        assert (ATT, DEF, STR, HP, RNG, PRAY, MAG, AGI) == (
            STAT_ATTACK, STAT_DEFENCE, STAT_STRENGTH, STAT_HITPOINTS,
            STAT_RANGED, STAT_PRAYER, STAT_MAGIC, STAT_AGILITY), \
            "consumable_defs stat ids drifted from api.stats"

        # Register on the op index the CACHE carries the verb on, not a
        # hardcoded op1.  20 objs put Eat on iop3/iop4 (Dwellberries,
        # White pearl, the Servery set, the Tithe fruits, Watermelon)
        # and a handler on op1 there can never fire — the client only
        # sends the ops the obj actually has.  entity_defs is loaded at
        # game_server.py:639, plugins at :982, so defs are ready here.
        objs = server.entity_defs.objs

        def _register(obj_id, handler):
            """-> op index used, or None if the obj has no consume op."""
            d = objs.get(obj_id)
            iops = d.iops if d is not None else {}
            for idx in sorted(iops):
                if iops[idx].strip().lower() in CONSUME_VERBS:
                    on_op_held(bus, idx, obj_id, handler)
                    return idx
            if not iops:
                return None
            on_op_held(bus, 1, obj_id, handler)   # unknown label, op1
            return 1

        skipped = []
        nonstandard = 0
        for obj_id in FOODS:
            op = _register(obj_id, self._eat)
            if op is None:
                skipped.append(obj_id)
            elif op != 1:
                nonstandard += 1
        for obj_id in INEDIBLE_FOODS:
            op = _register(obj_id, self._deny)
            if op is None:
                skipped.append(obj_id)
            elif op != 1:
                nonstandard += 1
        self.potion_by_id = {}
        for pdef in POTIONS:
            for obj_id in pdef.ids:
                self.potion_by_id[obj_id] = pdef
                op = _register(obj_id, self._drink)
                if op is None:
                    skipped.append(obj_id)
                elif op != 1:
                    nonstandard += 1
        bus.subscribe_unbound("player_tick", self._tick)
        logger.info(f"consumables: {len(FOODS)} foods, "
                    f"{len(INEDIBLE_FOODS)} inedible, {len(POTIONS)} "
                    f"potion chains ({len(self.potion_by_id)} dose ids); "
                    f"{nonstandard} routed off op1")
        if skipped:
            logger.warning(f"consumables: {len(skipped)} obj(s) have no "
                           f"inventory ops in the cache and were not "
                           f"registered: {sorted(skipped)}")

    # -- shared helpers -------------------------------------------------

    def _obj_name(self, obj_id):
        d = self.server.entity_defs.objs.get(obj_id)
        return d.name if d is not None else f"item {obj_id}"

    @staticmethod
    def _valid_slot(session, slot, obj_id):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)):
            return None
        entry = inv[slot]
        if entry is None or entry[0] != obj_id:
            return None
        return inv

    @staticmethod
    def _alive(session):
        st = getattr(session, "combat", None)
        if st is None or getattr(st, "dying_ticks", -1) >= 0:
            return False
        return session.hp > 0

    @staticmethod
    def _push_action_delay(session, tick, delay):
        """Edible.applyEffects — extend the next swing while delayed or
        recently in combat."""
        st = session.combat
        if st.action_delay > tick or \
                st.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            base = st.action_delay if st.action_delay > tick else tick
            st.action_delay = base + delay

    # -- inedibles ------------------------------------------------------

    def _deny(self, session, slot=-1, obj_id=-1, **_):
        msg = INEDIBLE_FOODS.get(obj_id) or "Nothing interesting happens."
        mes(session, msg)

    # -- eat ------------------------------------------------------------

    def _eat(self, session, slot=-1, obj_id=-1, **_):
        server = self.server
        tick = server.tick
        fdef = FOODS.get(obj_id)
        if fdef is None or not self._alive(session):
            return
        inv = self._valid_slot(session, slot, obj_id)
        if inv is None:
            return
        if not _gate_ok(session, fdef.gate):
            return
        # canConsume: food AND potion clocks; karambwan-class checks
        # only its own clock (Food.java COOKED_KARAMBWAN override)
        if fdef.combo:
            if getattr(session, "karambwan_delay_until", 0) > tick:
                return
        else:
            if getattr(session, "food_delay_until", 0) > tick or \
                    getattr(session, "potion_delay_until", 0) > tick:
                return

        name = self._obj_name(obj_id).lower()
        _synth_sound(session, EAT_SOUND)
        _play_player_anim(session, session.combat, EAT_ANIM,
                          ANIM_PRIO_ATTACK)
        start = DEFAULT_EAT_START if fdef.start is DEFAULT \
            or fdef.start == DEFAULT else fdef.start
        if start:
            mes(session, start % name if "%s" in start else start)
        # end message BEFORE effects — Zenyte consume() ordering
        if fdef.end_fn:
            end = END_FNS[fdef.end_fn](session, fdef)
        elif fdef.end == DEFAULT:
            end = DEFAULT_EAT_END if session.hp < session.max_hp else None
        else:
            end = fdef.end
        if end:
            mes(session, end)

        # leftover in the same slot, else consume one (purple sweets
        # stack — decrement, don't clear)
        if fdef.leftover is not None:
            inv[slot] = (fdef.leftover, 1)
        else:
            _, count = inv[slot]
            inv[slot] = (obj_id, count - 1) if count > 1 else None
        inv_send(session, inv)

        # applyEffects
        session.food_delay_until = tick + fdef.delay
        self._push_action_delay(session, tick, fdef.delay)
        if fdef.combo:
            session.karambwan_delay_until = tick + 2
            session.potion_delay_until = tick + 3
        if fdef.effect:
            EFFECTS[fdef.effect](session, server, tick)
        if fdef.heal_fn:
            HEAL_FNS[fdef.heal_fn](session, fdef, tick)
        elif fdef.heal_range:
            _heal(session, random.randint(*fdef.heal_range))
        elif fdef.heal_pct:
            _heal(session, int(math.ceil(session.max_hp * fdef.heal_pct)))
        elif fdef.heal:
            _heal(session, fdef.heal)
        if fdef.boosts:
            _apply_boosts(session, fdef.boosts)
        logger.debug(f"[{session.username}] ate {fdef.name or name} "
                     f"(hp {session.hp}/{session.max_hp})")

    # -- drink ----------------------------------------------------------

    @staticmethod
    def _potion_display_name(raw_name):
        """Drinkable.consume name munge: lower, strip parens/dose
        digits and ' potion', re-append ' potion'."""
        n = raw_name.lower()
        for ch in "()1234":
            n = n.replace(ch, "")
        return n.replace(" potion", "").strip() + " potion"

    def _drink(self, session, slot=-1, obj_id=-1, **_):
        server = self.server
        tick = server.tick
        pdef = self.potion_by_id.get(obj_id)
        if pdef is None or not self._alive(session):
            return
        inv = self._valid_slot(session, slot, obj_id)
        if inv is None:
            return
        if not _gate_ok(session, pdef.gate):
            return
        if getattr(session, "potion_delay_until", 0) > tick:
            return

        name = self._potion_display_name(self._obj_name(obj_id))
        _play_player_anim(session, session.combat, EAT_ANIM,
                          ANIM_PRIO_ATTACK)
        _synth_sound(session, DRINK_SOUND)
        start = DEFAULT_DRINK_START if pdef.start == DEFAULT else pdef.start
        if start:
            mes(session, start % name if "%s" in start else start)

        dose_index = pdef.ids.index(obj_id)    # == doses left after sip
        doses_left = dose_index
        if doses_left == 0:
            empty = DEFAULT_DRINK_EMPTY if pdef.empty == DEFAULT \
                else pdef.empty
            if empty:
                mes(session, empty)
        else:
            end = DEFAULT_DRINK_END if pdef.end == DEFAULT else pdef.end
            if end:
                mes(session, end % (doses_left,
                                    "" if doses_left == 1 else "s")
                    if "%d" in end else end)

        # dose chain: down one id, vial at the end (None = ToA style)
        if dose_index > 0:
            inv[slot] = (pdef.ids[dose_index - 1], 1)
        elif pdef.vial is not None:
            inv[slot] = (pdef.vial, 1)
        else:
            inv[slot] = None
        inv_send(session, inv)

        # applyEffects
        session.potion_delay_until = tick + POTION_DELAY
        if POTION_PUSHES_ACTION_DELAY:
            self._push_action_delay(session, tick, POTION_DELAY)
        if pdef.effect:
            EFFECTS[pdef.effect](session, server, tick)
        if pdef.boosts:
            _apply_boosts(session, pdef.boosts)
        logger.debug(f"[{session.username}] drank {pdef.key} "
                     f"({doses_left} doses left)")

    # -- per-tick timers ------------------------------------------------

    def _tick(self, session=None, tick=0, **_):
        if session is None or getattr(session, "stats", None) is None:
            return

        # statBoostRestore (rsmod StatRegenScript): every 100 ticks each
        # stat steps 1 toward base.  Prayer never auto-restores; hp
        # regens up in player_regen, decays overheal down here.
        clock = getattr(session, "boost_restore_clock",
                        BOOST_RESTORE_INTERVAL)
        clock -= 1
        if clock <= 0:
            clock = BOOST_RESTORE_INTERVAL
            for stat in range(NUM_STATS):
                if stat in (STAT_PRAYER, STAT_HITPOINTS):
                    continue
                cur = session.stats[stat][0]
                base = _base_level(session, stat)
                if cur > base:
                    _set_cur(session, stat, cur - 1)
                elif cur < base:
                    _set_cur(session, stat, cur + 1)
            if session.hp > session.max_hp:
                _set_cur(session, STAT_HITPOINTS, session.hp - 1)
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
                    _set_cur(session, stat, _base_level(session, stat))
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
            _heal(session, 1)
        elif silk:
            session.silk_until = 0
