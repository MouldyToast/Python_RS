"""Player melee rolls shared by ordinary attacks and weapon methods."""

from api.combat.combat_formulas.combat_formulas import melee_attack_roll, melee_max_hit, npc_defence_roll
from api.combat.combat_formulas.prayer_bonuses import melee_attack_prayer_pct, melee_strength_prayer_pct
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_CRUSH, PARAM_ATTACK_SLASH, PARAM_ATTACK_STAB, PARAM_MELEE_STRENGTH, worn_bonuses,
)
from api.npc.combat_npc_defs import melee_defence_bonus
from api.stats.stats import STAT_ATTACK, STAT_STRENGTH
from engine.game.npc_world import npc_effective_level


def melee_rolls(equipment, session, npc, defs, attack_type, style, *, strength_percent_bonus=0):
    bonuses = worn_bonuses(equipment, session)
    attack_bonus = bonuses[{"stab": PARAM_ATTACK_STAB, "slash": PARAM_ATTACK_SLASH,
                            "crush": PARAM_ATTACK_CRUSH}[attack_type]]
    attack = melee_attack_roll(
        session.stats[STAT_ATTACK][0], style, attack_bonus, melee_attack_prayer_pct(session),
    )
    defence = npc_defence_roll(npc_effective_level(npc, defs, "defence"), melee_defence_bonus(defs, npc, attack_type))
    maximum = melee_max_hit(
        session.stats[STAT_STRENGTH][0], style, bonuses[PARAM_MELEE_STRENGTH],
        melee_strength_prayer_pct(session) + strength_percent_bonus,
    )
    return attack, defence, maximum
