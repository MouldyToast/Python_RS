from bisect import bisect_right

__all__ = [
    "NUM_STATS",
    "STAT_AGILITY",
    "STAT_ATTACK",
    "STAT_CONSTRUCTION",
    "STAT_COOKING",
    "STAT_CRAFTING",
    "STAT_DEFENCE",
    "STAT_FARMING",
    "STAT_FIREMAKING",
    "STAT_FISHING",
    "STAT_FLETCHING",
    "STAT_HERBLORE",
    "STAT_HITPOINTS",
    "STAT_HUNTER",
    "STAT_IDS",
    "STAT_MAGIC",
    "STAT_MINING",
    "STAT_NAMES",
    "STAT_PRAYER",
    "STAT_RANGED",
    "STAT_RUNECRAFT",
    "STAT_SAILING",
    "STAT_SLAYER",
    "STAT_UNRELEASED",
    "STAT_SMITHING",
    "STAT_STRENGTH",
    "STAT_THIEVING",
    "STAT_WOODCUTTING",
    "XP_ACCURATE_CENTI",
    "XP_AGGRESSIVE_CENTI",
    "XP_CONTROLLED_CENTI",
    "XP_DEFENSIVE_CENTI",
    "XP_FOCUSED_CENTI",
    "XP_HITPOINTS_CENTI",
    "XP_SHARED_CENTI",
    "_add_xp",
    "add_combat_xp",
    "add_magic_defensive_xp",
    "add_magic_xp",
    "add_ranged_xp",
    "add_run_energy",
    "base_level",
    "boost_stat",
    "current_level",
    "heal_hitpoints",
    "init_stats",
    "send_run_energy",
    "send_stat",
    "set_current_level",
    "set_debug_level",
    "set_run_energy",
    "set_run_energy_units",
    "energy_units",
    "xp_for_level",
]


STAT_ATTACK = 0
STAT_DEFENCE = 1
STAT_STRENGTH = 2
STAT_HITPOINTS = 3
STAT_RANGED = 4
STAT_PRAYER = 5
STAT_MAGIC = 6
STAT_COOKING = 7
STAT_WOODCUTTING = 8
STAT_FLETCHING = 9
STAT_FISHING = 10
STAT_FIREMAKING = 11
STAT_CRAFTING = 12
STAT_SMITHING = 13
STAT_MINING = 14
STAT_HERBLORE = 15
STAT_AGILITY = 16
STAT_THIEVING = 17
STAT_SLAYER = 18
STAT_FARMING = 19
STAT_RUNECRAFT = 20
STAT_HUNTER = 21
STAT_CONSTRUCTION = 22
STAT_SAILING = 23
STAT_UNRELEASED = 24
NUM_STATS = 25

STAT_NAMES = ["attack", "defence", "strength", "hitpoints", "ranged",
              "prayer", "magic", "cooking", "woodcutting", "fletching",
              "fishing", "firemaking", "crafting", "smithing", "mining",
              "herblore", "agility", "thieving", "slayer", "farming",
              "runecraft", "hunter", "construction", "sailing",
              "unreleased"]

# name -> id, for skill tables and the ::skillgaps command.
STAT_IDS = {name: i for i, name in enumerate(STAT_NAMES)}

# XP rates (centi-xp per damage point):
XP_ACCURATE_CENTI = 400
XP_AGGRESSIVE_CENTI = 400
XP_DEFENSIVE_CENTI = 400
XP_CONTROLLED_CENTI = 133
XP_HITPOINTS_CENTI = 133
XP_FOCUSED_CENTI = 400
XP_SHARED_CENTI = 200


def xp_for_level(level):
    total = 0
    for lvl in range(1, level):
        total += int(lvl + 300 * 2 ** (lvl / 7.0))
    return total // 4


_LEVEL_THRESHOLDS = tuple(xp_for_level(level) * 100 for level in range(2, 100))


def _level_from_centi_xp(centi_xp):
    return 1 + bisect_right(_LEVEL_THRESHOLDS, centi_xp)


def base_level(stats, stat_id):
    _, centi_xp = stats.get(stat_id, (1, 0))
    return _level_from_centi_xp(centi_xp)


def init_stats():
    stats = {stat: [1, 0] for stat in range(NUM_STATS)}
    stats[STAT_HITPOINTS] = [10, xp_for_level(10) * 100]
    return stats


def current_level(session, stat_id):
    if stat_id == STAT_HITPOINTS:
        return session.hp
    return session.stats[stat_id][0]


def send_stat(session, stat_id, *, write=None):
    from net.player_codecs import update_stat
    from net.session_output import send

    level = current_level(session, stat_id)
    xp = session.stats[stat_id][1] // 100
    send(session, *update_stat(stat_id, level, xp),
         f"UPDATE_STAT({STAT_NAMES[stat_id]}={level})", write=write)


def set_current_level(session, stat_id, level):
    level = max(0, int(level))
    if current_level(session, stat_id) == level:
        return
    if stat_id == STAT_HITPOINTS:
        session.hp = level
    else:
        session.stats[stat_id] = [level, session.stats[stat_id][1]]
    send_stat(session, stat_id)


def boost_stat(session, stat_id, amount, percent=0):
    current = current_level(session, stat_id)
    base = session.max_hp if stat_id == STAT_HITPOINTS else base_level(session.stats, stat_id)
    boosted = int(min(current, base) + amount + base * percent)
    if boosted > current:
        set_current_level(session, stat_id, boosted)


def heal_hitpoints(session, amount):
    if amount > 0 and session.hp < session.max_hp:
        set_current_level(session, STAT_HITPOINTS, min(session.hp + amount, session.max_hp))


def energy_units(percent):
    # Saved percentages such as 0.29 land just below a whole unit in binary.
    return int(max(0, min(10000, percent * 100 + 1e-6)))


def send_run_energy(session, *, write=None):
    from net.player_codecs import run_energy
    from net.session_output import send

    units = session.run_energy_units
    send(session, *run_energy(units), f"UPDATE_RUNENERGY({units})", write=write)


def set_run_energy_units(session, units):
    units = int(max(0, min(10000, units)))
    if not units and (session.running or session.ctrl_run is not None):
        from engine.game.movement import _sync_run_varp
        session.ctrl_run = None
        session.running = False
        _sync_run_varp(session)
    if session.run_energy_units != units:
        session.run_energy_units = units
        send_run_energy(session)


def set_run_energy(session, percent):
    set_run_energy_units(session, energy_units(percent))


def add_run_energy(session, percent):
    if percent > 0:
        set_run_energy_units(session, session.run_energy_units + int(percent * 100 + .5))


def _refresh_combat_level(session):
    from api.combat.combat_formulas.combat_formulas import combat_level

    info = session.player_info_state
    info.combat_level = combat_level(session.stats)
    info.needs_appearance = True


def set_debug_level(session, stat_id, level):
    session.stats[stat_id] = [level, xp_for_level(level) * 100]
    if stat_id == STAT_HITPOINTS:
        session.hp = session.max_hp = level
    send_stat(session, stat_id)
    _refresh_combat_level(session)


def _add_xp(session, stat_id, centi):
    from api.player_output.output import _msg

    current, previous_xp = session.stats[stat_id]
    centi_xp = previous_xp + centi
    previous_level = _level_from_centi_xp(previous_xp)
    level = _level_from_centi_xp(centi_xp)
    advanced = level > previous_level
    if advanced and (current == previous_level or stat_id == STAT_HITPOINTS):
        current = level
    session.stats[stat_id] = [current, centi_xp]

    if advanced and stat_id == STAT_HITPOINTS:
        gained = level - session.max_hp
        session.max_hp = level
        session.hp = min(level, session.hp + max(0, gained))
    send_stat(session, stat_id)
    if advanced:
        name = STAT_NAMES[stat_id].capitalize()
        _msg(session, f"Congratulations, you've just advanced "
                      f"{'an' if name[0] in 'AEIOU' else 'a'} {name} "
                      f"level. You are now level {level}.")
        _refresh_combat_level(session)


def add_combat_xp(session, style, damage):
    """rsmod PlayerAttackManager.giveCombatXp — melee."""
    if damage <= 0:
        return
    if style == "accurate":
        _add_xp(session, STAT_ATTACK, damage * XP_ACCURATE_CENTI)
    elif style == "aggressive":
        _add_xp(session, STAT_STRENGTH, damage * XP_AGGRESSIVE_CENTI)
    elif style == "defensive":
        _add_xp(session, STAT_DEFENCE, damage * XP_DEFENSIVE_CENTI)
    elif style == "controlled":
        for stat in (STAT_ATTACK, STAT_STRENGTH, STAT_DEFENCE):
            _add_xp(session, stat, damage * XP_CONTROLLED_CENTI)
    _add_xp(session, STAT_HITPOINTS, damage * XP_HITPOINTS_CENTI)


def add_ranged_xp(session, rstyle, damage):
    """rsmod giveCombatXp (CombatAttack.Ranged)."""
    if damage <= 0:
        return
    if rstyle == "longrange":
        _add_xp(session, STAT_RANGED, damage * XP_SHARED_CENTI)
        _add_xp(session, STAT_DEFENCE, damage * XP_SHARED_CENTI)
    else:
        _add_xp(session, STAT_RANGED, damage * XP_FOCUSED_CENTI)
    _add_xp(session, STAT_HITPOINTS, damage * XP_HITPOINTS_CENTI)


def add_magic_defensive_xp(session, damage):
    """rsmod giveCombatXp (CombatAttack.Spell, defensive autocast)."""
    if damage <= 0:
        return
    _add_xp(session, STAT_MAGIC, damage * XP_HITPOINTS_CENTI)
    _add_xp(session, STAT_DEFENCE, damage * 100)
    _add_xp(session, STAT_HITPOINTS, damage * XP_HITPOINTS_CENTI)


def add_magic_xp(session, damage):
    """rsmod giveCombatXp (CombatAttack.Spell, non-defensive)."""
    if damage <= 0:
        return
    _add_xp(session, STAT_MAGIC, damage * XP_SHARED_CENTI)
    _add_xp(session, STAT_HITPOINTS, damage * XP_HITPOINTS_CENTI)
