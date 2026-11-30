"""
stats.py — stat ids, the OSRS xp table, xp accrual/level-ups, and the
UPDATE_STAT_V2 wire helper (S2 stats split).

Joint carve per migration_structure_v2 Appendix A: the STAT_*/xp chunk
from combat_core.py and the xp_for_level/_send_stat/STAT_NAMES chunk
from commands.py — one module, both sources. Mirrors OpenRune
api/stats (PlayerSkillXP) + PlayerAttackManager.giveCombatXp.

SKILL FRAMEWORK CHANGE: this file is now the single source of truth for
all 24 stat ids. The duplicate literal block that lived in
engine/process/player_login_process.py has been removed in favour of
importing from here. The ids were verified against osrs-dumps
symbols/stat.sym and rsmod .data/symbols/stat.sym — attack=0 ..
sailing=23, exact order match, so the move carries no renumbering risk.
"""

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


def init_stats():
    """Fresh account stats: everything 1/0xp, hitpoints 10/1154xp."""
    stats = {}
    for stat_id in range(NUM_STATS):
        if stat_id == STAT_HITPOINTS:
            stats[stat_id] = [10, xp_for_level(10) * 100]
        else:
            stats[stat_id] = [1, 0]
    return stats


def _send_stat(session, stat_id, level, xp=None):
    from api.player_output.output import _build_update_stat, _send
    from net.protocol_defs_r243 import ServerProt
    debug_level_set = xp is None        # ::lvl / ::master / ::resetstats
    if xp is None:
        xp = xp_for_level(level)
    _send(session, ServerProt.UPDATE_STAT_V2,
          _build_update_stat(stat_id, level, xp),
          f"UPDATE_STAT({STAT_NAMES[stat_id]}={level})")
    # Debug level-sets sync the server-side stat model (combat.py).
    # Callers passing an EXPLICIT xp (combat._add_xp, ::heal) own
    # session.stats themselves — overwriting here would truncate
    # combat's centi-xp precision (1.33x hp xp accrual).
    stats = getattr(session, "stats", None)
    if debug_level_set and stats is not None and stat_id in stats:
        stats[stat_id] = [level, xp * 100]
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
    from api.cheat.commands import _msg
    from api.combat.combat_formulas.combat_formulas import combat_level
    level, cx = session.stats[stat_id]
    cx += centi
    leveled = False
    while level < 99 and cx // 100 >= xp_for_level(level + 1):
        level += 1
        leveled = True
    session.stats[stat_id] = [level, cx]
    if stat_id == STAT_HITPOINTS:
        if leveled:
            gained = level - session.max_hp
            session.max_hp = level
            session.hp = min(level, session.hp + max(0, gained))
        _send_stat(session, stat_id, session.hp, cx // 100)
    else:
        _send_stat(session, stat_id, level, cx // 100)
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
