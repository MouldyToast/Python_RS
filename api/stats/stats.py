"""
stats.py — stat ids, the OSRS xp table, xp accrual/level-ups, and the
UPDATE_STAT_V2 wire helper (S2 stats split).

Joint carve per migration_structure_v2 Appendix A: the STAT_*/xp chunk
from combat_core.py and the xp_for_level/_send_stat/STAT_NAMES chunk
from commands.py — one module, both sources. Mirrors OpenRune
api/stats (PlayerSkillXP) + PlayerAttackManager.giveCombatXp.

SKILL FRAMEWORK CHANGE: this file is now the single source of truth for
all 24 stat ids. The duplicate literal block that lived in
api/game_process/player/player_login_process.py has been removed in favour of
importing from here. The ids were verified against osrs-dumps
symbols/stat.sym and rsmod .data/symbols/stat.sym — attack=0 ..
sailing=23, exact order match, so the move carries no renumbering risk.
"""

from engine.game.stat.player_stat_map import PlayerStatMap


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
    "_send_stat",
    "add_combat_xp",
    "add_magic_defensive_xp",
    "add_magic_xp",
    "add_ranged_xp",
    "init_stats",
    "xp_for_level",
]


# Stat ids — the single source of truth for the whole codebase.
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
    """Standard OSRS xp table."""
    total = 0
    for lvl in range(1, level):
        total += int(lvl + 300 * 2 ** (lvl / 7.0))
    return total // 4


def init_stats(stats: PlayerStatMap) -> None:
    """Initialize the existing player map before applying saved segments."""
    stats.clear()
    for stat_id in range(NUM_STATS):
        level = 10 if stat_id == STAT_HITPOINTS else 1
        stats.set_base_level(stat_id, level)
        stats.set_current_level(stat_id, level)
        stats.set_xp(stat_id, xp_for_level(level))


def _send_stat(session, stat_id, level, xp=None):
    from api.player_output.output import _send
    from net.player_codecs import update_stat
    debug_level_set = xp is None        # ::lvl / ::master / ::resetstats
    if xp is None:
        xp = xp_for_level(level)
    _send(session, *update_stat(stat_id, level, xp),
          f"UPDATE_STAT({STAT_NAMES[stat_id]}={level})")
    # Debug level-sets sync the server-side stat model (combat.py).
    # Callers passing an EXPLICIT xp (combat._add_xp, ::heal) own
    # session.stats themselves — overwriting here would truncate
    # combat's centi-xp precision (1.33x hp xp accrual).
    stats = getattr(session, "stats", None)
    if debug_level_set and stats is not None and stat_id in stats:
        stats.set_base_level(stat_id, level)
        stats.set_current_level(stat_id, level)
        stats.set_xp(stat_id, xp)
        if stat_id == STAT_HITPOINTS:
            session.max_hp = level
            session.hp = level
        try:
            from api.combat.combat_formulas.combat_formulas import combat_level
            pis = session.player_info_state
            pis.combat_level = combat_level(stats)
            pis.needs_appearance = True
        except Exception:
            pass


def _add_xp(session, stat_id, centi):
    """Accrue centi-xp, handle level-ups, push UPDATE_STAT_V2.

    NOTE: skills should call api.skills.skill_xp.stat_advance() rather
    than this directly — that is where the XP rate stack, outfit
    bonuses and (eventually) the level-up presentation live. This
    remains the low-level accrual primitive.
    """
    from api.player_output.output import _msg
    from api.combat.combat_formulas.combat_formulas import combat_level
    stats = session.stats
    base = stats.get_base_level(stat_id)
    level = base
    previous_xp = stats.get_fine_xp(stat_id)
    cx = min(stats.MAX_FINE_XP, previous_xp + centi)
    if cx > previous_xp:
        stats.set_fine_xp(stat_id, cx)
    xp = stats.get_xp(stat_id)
    while cx > previous_xp and level < 99 and xp >= xp_for_level(level + 1):
        level += 1
    leveled = level > base
    if leveled:
        stats.set_base_level(stat_id, level)
        if stats.get_current_level(stat_id) == base:
            stats.set_current_level(stat_id, level)
    if stat_id == STAT_HITPOINTS:
        if leveled:
            gained = level - session.max_hp
            session.max_hp = level
            session.hp = min(level, session.hp + max(0, gained))
        _send_stat(session, stat_id, session.hp, xp)
    else:
        _send_stat(session, stat_id, stats.get_current_level(stat_id), xp)
    if leveled:
        name = STAT_NAMES[stat_id].capitalize()
        _msg(session, f"Congratulations, you've just advanced "
                      f"{'an' if name[0] in 'AEIOU' else 'a'} {name} "
                      f"level. You are now level {level}.")
        pis = session.player_info_state
        pis.combat_level = combat_level(session.stats)
        pis.needs_appearance = True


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
