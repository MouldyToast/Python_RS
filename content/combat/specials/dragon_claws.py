"""Slice and Dice; weapon-specific handler (TSPS DragonClaw.SpecialAttack.js)."""

import logging
import random

from content.combat.special_attacks import LegacySpecialPlugin
from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, melee_attack_roll, melee_max_hit, npc_defence_roll,
)
from api.combat.combat_formulas.prayer_bonuses import (
    melee_attack_prayer_pct, melee_strength_prayer_pct,
)
from api.combat.combat_manager.special_attack_manager import _ATYPE_PARAM, _finish_melee_hit
from api.combat.combat_weapon.combat_equipment import PARAM_MELEE_STRENGTH, worn_bonuses
from api.player_output.output import (
    _play_npc_anim, _play_player_anim, _send_npc_spotanim, _synth_sound,
)
from api.stats.stats import STAT_ATTACK, STAT_STRENGTH
from api.combat.combat_weapon.special_attack_registry import get_special_animation_overrides
from engine.game.npc_world import npc_effective_level

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Slice and Dice"


# ═══════════════════════════════════════════════════════════════════════
# Dragon claws — Slice and Dice: quad-hit distribution
#
# Algorithm (OSRS Wiki / community-verified):
#   Roll accuracy once. On hit, roll damage D (0..max).
#   Pattern 1 (D > 0): [D, D//2, D//4, D - D//2 - D//4]
#     (remainder absorbs rounding — total always equals D + D//2 + D//4 + rem)
#   Pattern 2 (D == 0, re-roll hit): [0, D2, D2//2, D2 - D2//2]
#   Pattern 3 (D2 == 0, re-roll hit): [0, 0, D3+1, D3]
#   Pattern 4 (all miss or zero): [0, 0, 0, min(1, max_hit)]
# ═══════════════════════════════════════════════════════════════════════

def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    com_mode = session.varps.get_varp(refs.varps.com_mode)
    atype, style = equipment.stance_type_style(weapon_id, com_mode)
    defs = npc_combat.get(npc.type_id)

    # --- Resolve anims (once) ---
    seq = spec.seq_id
    target_spot = spec.target_spotanim_id
    overrides = get_special_animation_overrides(weapon_id)
    if overrides:
        seq = overrides.get("seq_id", seq)
        target_spot = overrides.get("target_spotanim_id", target_spot)
    if seq is not None:
        _play_player_anim(session, st, seq, ANIM_PRIO_ATTACK)
    if spec.attack_synth_id is not None:
        _synth_sound(session, spec.attack_synth_id)

    # --- Retaliation + defend anim ---
    npc.retaliate_queue.append((session.player_index, tick + 1))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND)

    # --- Accuracy + damage setup ---
    bonuses = worn_bonuses(equipment, session)
    att_bonus = bonuses[_ATYPE_PARAM[atype]]
    atk_roll = melee_attack_roll(
        session.stats[STAT_ATTACK][0], style, att_bonus,
        melee_attack_prayer_pct(session))
    def_roll = npc_defence_roll(
        npc_effective_level(npc, defs, "defence"),
        defs.defence_bonus(atype))
    max_hit = melee_max_hit(
        session.stats[STAT_STRENGTH][0], style,
        bonuses[PARAM_MELEE_STRENGTH],
        melee_strength_prayer_pct(session))

    def _roll_hit():
        return random.random() < hit_chance(atk_roll, def_roll)

    # --- Distribution algorithm ---
    hits = [0, 0, 0, 0]
    if _roll_hit():
        d = random.randint(0, max_hit)
        if d > 0:
            # Pattern 1: [D, D//2, D//4, remainder]
            h2 = d // 2
            h3 = d // 4
            hits = [d, h2, h3, d - h2 - h3]
        else:
            # D == 0, re-roll
            if _roll_hit():
                d2 = random.randint(0, max_hit)
                if d2 > 0:
                    # Pattern 2: [0, D2, D2//2, remainder]
                    h3 = d2 // 2
                    hits = [0, d2, h3, d2 - h3]
                else:
                    # Pattern 3: guaranteed minimum
                    hits = [0, 0, 1, 1]
            else:
                # Second roll missed
                if _roll_hit():
                    d3 = random.randint(0, max_hit)
                    if d3 > 0:
                        # Pattern 3: [0, 0, D3+1, D3]
                        hits = [0, 0, d3 + 1, d3]
                    else:
                        hits = [0, 0, 1, 1]
                else:
                    # All missed — guaranteed minimum
                    hits = [0, 0, 0, max(1, min(1, max_hit))]
    else:
        # First roll missed entirely — no damage, but claws still
        # attempt patterns 2-4 (OSRS: first miss = all miss)
        hits = [0, 0, 0, 0]

    # --- Target spotanim on any nonzero hit ---
    total = sum(hits)
    if target_spot is not None and total > 0:
        _send_npc_spotanim(session, npc.index, target_spot)

    # --- Queue all 4 hits + XP ---
    for h in hits:
        _finish_melee_hit(equipment, session, st, npc, weapon_id, h,
                          delay=1)

    logger.info(f"[{session.username}] claws: "
                f"{hits} total={total}")
    return True


class DragonClawsSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
