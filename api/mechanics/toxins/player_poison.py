"""
player_poison.py - player poison system (backlog: poisonous NPCs).
Goes to api/mechanics/toxins/player_poison.py (new package, mirroring
OpenRune api/mechanics/toxins - create empty __init__.py in
api/mechanics/ and api/mechanics/toxins/).

OpenRune reference (read in full this session):
api/mechanics/toxins/impl/PlayerPoison.kt + PlayerPoisonTimerScript.kt
+ Toxin.kt + combat-commons/CombatEffects.kt. Exact ports:

  damage_for_severity(s) = (s + 4) // 5          (ceil(s / 5))
  severity_for_initial_damage(d) = 5d - 4
  TICK_INTERVAL = 30 ticks (18s)
  apply: no-downgrade rule (skip when incoming damage < current, or
    equal damage with severity <= current), immediate first hit,
    severity decremented right after apply, then the 30-tick cycle:
    hit damage_for_severity(severity), severity -= 1, clear at 0.
  "You have been poisoned!" game message on apply.

Adaptations vs the Kotlin source (same shape as combat_effects'
freeze notes):
  * Severity is stored DIRECTLY in varp 102 ("poison" - verified in
    osrs-dumps varp.sym). This is MORE authentic than OpenRune's
    internal severity varp + orb-flag write: on the live game varp
    102's value IS the severity (RuneLite's poison plugin reads it
    and computes ceil(value/5) - the same formula), and any value
    > 0 drives the client's green HP-orb tint natively. Persistence
    is free: session.varps is saved by the account saver and
    restored at login.
  * No timer system - the next-fire tick lives on CombatState
    (poison_next_tick, created on demand). The per-tick processor
    self-arms when it sees severity > 0 with no timer (that IS the
    OpenRune onPlayerLogin rearm, without needing a login hook).
  * Death cures poison (OSRS): the processor clears severity the
    moment the dying sequence is active.
  * Poison hits are typeless and unsoundtracked (OpenRune queueHit
    HitType.Typeless, NoopPlayerHitModifier): hitmark 65 - POISON in
    RuneLite's HitsplatID, verified present in rev-239 dump.hitmark -
    straight HP subtraction, no defence/prayer, can kill.
  * Worn poison-immunity params (OpenRune enricher
    worn_poison_envenom_immunity) and the venom-supersedes check are
    handled by the toxin application helpers.

Wiring (the patch file):
  * combat_effects.poison() stub -> try_poison(initial_damage=...)
    - the boss Effect.Poison interpreter path (chance/outOf roll
    already lives there) works the moment this lands.
  * apply_incoming_hits (combat_nvp) -> try_poison_from_npc on every
    damaging NPC hit. The per-NPC file card's
    poisonous = {"damage": N} (wiki, loaded onto
    NpcCombatDefs.file_cards by Sitting D) supplies the initial
    damage; {"damage": None} VERIFY cards are skipped. Attempt-per-
    damaging-hit matches OpenRune's Effect.Poison default odds (1/1)
    with the no-downgrade rule as the natural limiter; per-NPC odds
    can ride the card later as inert data.
  * combat.py process_tick -> process_poison each tick.

REQUIRES Sitting D (file_cards) for the NPC on-hit path; the boss
effect path and ::poison command work standalone.
"""

__all__ = [
    "HITMARK_POISON",
    "POISON_VARP",
    "TICK_INTERVAL",
    "cure_poison",
    "damage_for_severity",
    "is_poisoned",
    "is_venomed",
    "process_poison",
    "severity_for_initial_damage",
    "try_poison",
    "try_poison_from_npc",
    "try_venom",
    "weaken_venom",
]

import logging

logger = logging.getLogger("rsprox.combat")

POISON_VARP = 102        # varp.sym: 102 = poison (severity; >0 = orb)
TICK_INTERVAL = 30       # OpenRune PlayerPoison.TICK_INTERVAL (18s)
VENOM_VARP_BASE = 1_000_000
VENOM_MAX_HIT = 20
HITMARK_VENOM = 5
VENOM_HELMS = frozenset((12931, 13197, 13199))
HITMARK_POISON = 65      # RuneLite HitsplatID.POISON; in dump.hitmark


def damage_for_severity(severity):
    """OpenRune damageForSeverity: (severity + 4) / 5."""
    return (severity + 4) // 5


def severity_for_initial_damage(initial_damage):
    """OpenRune severityForInitialDamage: 5d - 4 (0 for d <= 0)."""
    return 0 if initial_damage <= 0 else 5 * initial_damage - 4


def _severity(session):
    return session.varps.get_varp(POISON_VARP)


def _set_severity(session, value):
    session.varps.set_varp(POISON_VARP, value)
    # dirty-flagged; the per-tick flush (player_main_process) sends
    # the VARP_SMALL/LARGE and the client tints the HP orb itself


def is_poisoned(session):
    return _severity(session) > 0


def is_venomed(session):
    return _severity(session) >= VENOM_VARP_BASE


def try_venom(session, tick=0):
    """Apply venom with a delayed first hit and escalating damage."""
    if (session.hp <= 0 or getattr(session, "god_mode", False)
            or getattr(session, "venom_immune_until", 0) > tick
            or any(item and item[0] in VENOM_HELMS for item in session.worn)
            or is_venomed(session)):
        return False
    _set_severity(session, VENOM_VARP_BASE)
    session.combat.poison_next_tick = tick + TICK_INTERVAL
    from api.player_output.ui_api import mes
    mes(session, "You have been envenomed!")
    return True


def weaken_venom(session, tick):
    """Downgrade active venom to normal poison."""
    if not is_venomed(session):
        return False
    _set_severity(session, severity_for_initial_damage(6))
    session.combat.poison_next_tick = tick + TICK_INTERVAL
    return True


def _worn_poison_immunity(session):
    """OpenRune hasWornPoisonEnvenomImmunity - inert stub: the
    worn_poison_envenom_immunity param is an OpenRune enricher param
    with no counterpart in our cache path."""
    return False


def try_poison(session, initial_damage=0, severity=0, tick=0):
    """OpenRune PlayerPoison.applyPoison, exact port. Returns True
    when poison was (re)applied. severity wins over initial_damage
    when both given (paramSeverity precedence)."""
    if _worn_poison_immunity(session) or is_venomed(session):
        return False
    if getattr(session, "god_mode", False):
        return False
    # consumables: antipoison / antidote / sanfew immunity window -
    # content/consumables.py sets session.poison_immune_until (ticks:
    # antipoison 150, super 600, antidote+ 900, antidote++ 1200,
    # sanfew 600, anti-venoms 1200/1500/1770).
    if getattr(session, "poison_immune_until", 0) > tick:
        return False
    stored = severity if severity > 0 \
        else severity_for_initial_damage(initial_damage)
    if stored <= 0:
        return False
    stored = min(stored, VENOM_VARP_BASE - 1)

    current = _severity(session)
    if current > 0:
        incoming_damage = damage_for_severity(stored)
        current_damage = damage_for_severity(current)
        if incoming_damage < current_damage:
            return False
        if incoming_damage == current_damage and stored <= current:
            return False

    st = session.combat
    _set_severity(session, stored)
    first_hit = initial_damage if initial_damage > 0 \
        else damage_for_severity(stored)
    _poison_hit(session, st, first_hit)

    remaining = stored - 1
    if remaining <= 0:
        cure_poison(session)
    else:
        _set_severity(session, remaining)
        st.poison_next_tick = tick + TICK_INTERVAL
    from api.player_output.ui_api import mes
    mes(session, "You have been poisoned!")
    logger.info(f"[{session.username}] poisoned: severity {stored} "
                f"(first hit {first_hit})")
    return True


def try_poison_from_npc(server, session, npc, tick):
    """On-hit hook for wiki-poisonous NPCs: reads the per-NPC file
    card (Sitting D file_cards) poisonous = {"damage": N}. VERIFY
    cards ({"damage": None}) and cardless NPCs no-op."""
    npc_combat = server.combat_system.npc_combat
    cards = getattr(npc_combat, "file_cards", None)
    if not cards:
        return False
    card = cards.get(npc.type_id)
    if card is None:
        return False
    pdata = card.get("poisonous")
    if not isinstance(pdata, dict):
        return False
    pdmg = pdata.get("damage")
    if not isinstance(pdmg, int) or pdmg <= 0:
        return False
    return try_poison(session, initial_damage=pdmg, tick=tick)


def cure_poison(session):
    """OpenRune PlayerPoison.clear: zero the severity varp, disarm
    the timer. (Future antipoison items call this.)"""
    _set_severity(session, 0)
    st = getattr(session, "combat", None)
    if st is not None:
        st.poison_next_tick = 0


def process_poison(session, st, tick):
    """Per-tick poison processor - the timer.player_poison
    equivalent. Called from CombatSystem.process_tick. Self-arms on
    the first tick it sees a persisted severity with no timer (the
    OpenRune onPlayerLogin rearm)."""
    severity = _severity(session)
    if severity <= 0:
        if getattr(st, "poison_next_tick", 0):
            st.poison_next_tick = 0
        return
    if st.dying_ticks >= 0:
        cure_poison(session)         # death cures poison (OSRS)
        return
    next_tick = getattr(st, "poison_next_tick", 0)
    if next_tick == 0:
        st.poison_next_tick = tick + TICK_INTERVAL   # login rearm
        return
    if tick < next_tick:
        return
    if severity >= VENOM_VARP_BASE:
        damage = min(VENOM_MAX_HIT, 6 + 2 * (severity - VENOM_VARP_BASE))
        _poison_hit(session, st, damage, hitmark=HITMARK_VENOM)
        if damage < VENOM_MAX_HIT:
            _set_severity(session, severity + 1)
        st.poison_next_tick = tick + TICK_INTERVAL
        return
    # OpenRune onPoisonTimerTick: hit at current severity, decrement
    _poison_hit(session, st, damage_for_severity(severity))
    severity -= 1
    if severity <= 0:
        cure_poison(session)
    else:
        _set_severity(session, severity)
        st.poison_next_tick = tick + TICK_INTERVAL


def _poison_hit(session, st, damage, hitmark=HITMARK_POISON):
    """Land a typeless toxin hit: straight HP
    subtraction, headbar + stat resend, death at 0 - the
    apply_incoming_hits landing block minus source validation and
    sounds (poison outlives its source and is silent)."""
    from api.combat.combat_commons import (
        HEADBAR_HEALTH_30, HEADBAR_SEGMENTS)
    from api.stats.stats import STAT_HITPOINTS, _send_stat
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


# ── Live-gate command (AdminCommands.poisonTest counterpart) ─────────
# ::poison <damage> - poison yourself as if hit by a wiki-poisonous
# NPC with that damage; ::poison 0 cures. The in-game check for the
# live gate without hunting down a cave slime.
from api.cheat.cheat_handler_builder import CommandError, command
from api.player_output.output import _msg

@command("poison", usage="<damage>",
         help="Poison yourself (initial damage); 0 cures")
def cmd_poison(session, server, args):
    if not args or not args[0].lstrip("-").isdigit():
        raise CommandError("Need a damage value (0 cures)")
    dmg = int(args[0])
    if dmg <= 0:
        cure_poison(session)
        _msg(session, "Poison cured.")
        return
    tick = getattr(server, "tick", 0)
    ok = try_poison(session, initial_damage=dmg, tick=tick)
    if is_venomed(session):
        _msg(session, "Venom prevents poison from being applied.")
        return
    sev = _severity(session)
    _msg(session, f"poison: applied={ok} severity={sev} "
                  f"(next hit {damage_for_severity(sev)})")


from engine.plugin.scripts.plugin_script import PluginScript


class PoisonCommandScript(PluginScript):
    def startup(self, context, server):
        from api.script.script_event_extensions import register_commands
        register_commands(context, server, globals())
