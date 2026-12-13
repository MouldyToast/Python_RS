"""Dark Bow flights from TSPS DarkBow.SpecialAttack.js."""

import logging
import random

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, HitType, MSG_NO_AMMO, PendingHit
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_defence_roll, player_ranged_attack_roll, player_ranged_max_hit,
)
from api.combat.combat_formulas.prayer_bonuses import ranged_attack_prayer_pct, ranged_strength_prayer_pct
from api.combat.combat_manager.ranged_ammo import check_ammo, spend_quiver_shot
from api.combat.combat_weapon.combat_equipment import (
    PARAM_ATTACK_RANGED, PARAM_RANGED_STRENGTH, WEARPOS_QUIVER, worn_bonuses,
)
from api.combat.method.impl.ranged_combat_method import start_graphic
from api.combat.ranged.ranged_data import AMMUNITION, ammunition_base_id
from api.combat.weapon_profile import ranged_profile
from api.npc.combat_npc_defs import ranged_defence_bonus
from api.player_output.output import (
    _broadcast_proj_anim, _msg, _play_npc_anim, _play_player_anim,
    _send_npc_spotanim, _send_player_spotanim, _synth_sound,
)
from api.stats.stats import STAT_RANGED, add_ranged_xp
from engine.game.npc_world import npc_effective_level
from engine.game.proj_types import ProjAnimType
from engine.game.projectile import create_projectile, tile_distance

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Descent of Darkness"
_DARK_BOW_SPECIAL_PROJECTILE = ProjAnimType(
    start_height=160, end_height=144, delay=41, angle=5,
    length_adjustment=5, progress=11, step_multiplier=5,
)


def can_attack(equipment, session, weapon_id):
    ammo = session.worn[WEARPOS_QUIVER]
    if not check_ammo(equipment, session, weapon_id, ammo):
        return False
    if ammo[1] < 2:
        _msg(session, MSG_NO_AMMO)
        return False
    return True


def attack(server, equipment, npc_combat, session, st, npc, spec, weapon_id, tick):
    ammo_id = ammunition_base_id(session.worn[WEARPOS_QUIVER][0])
    ammo = AMMUNITION[ammo_id]
    dragon = ammo_id in (11212, 33595)
    mult, min_hit, cap, effect, impact = (
        (1.5, 8, 48, 1099, 1100) if dragon else (1.3, 5, None, 1101, 1103)
    )
    variant = "Descent of Dragons" if dragon else SPECIAL_NAME
    style = equipment.ranged_fight_style(weapon_id, session.varps.get_varp(refs.varps.com_mode))
    rstyle = style.name
    st.action_delay += 1

    _play_player_anim(session, st, spec.seq_id, ANIM_PRIO_ATTACK)
    launch = start_graphic(ammo_id, ammo.launch_graphic)
    if launch is not None:
        _send_player_spotanim(session, launch, height=96, delay=0, slot=1)
    _synth_sound(session, 3731)
    _synth_sound(session, 3733 if dragon else 3736)

    # Special timing measures between actor tiles, even for multi-tile NPCs.
    distance = tile_distance(session.cur_x, session.cur_z, npc.cur_x, npc.cur_z)
    first_end, second_end = 46 + 5 * distance, 55 + 10 * distance
    for end, angle in ((first_end, 5), (second_end, 25)):
        cfg = _DARK_BOW_SPECIAL_PROJECTILE._replace(angle=angle)
        for spotanim in (effect, ammo.projectile_id):
            projectile = create_projectile(session, npc, cfg, spotanim=spotanim, end_time=end)
            _broadcast_proj_anim(session, projectile, target=npc)
        _synth_sound(session, 3737, delay=end)
    _send_npc_spotanim(session, npc.index, impact, height=96, delay=second_end)
    spend_quiver_shot(session, npc, WEARPOS_QUIVER, amount=2)

    delays = [shot.hit_delay(distance) + 1 for shot in ranged_profile(weapon_id, "DARK_BOW").shots]
    defs = npc_combat.get(npc.type_id)
    _acc = getattr(npc_combat, '_pvn_ranged_accuracy', None)
    _mhit = getattr(npc_combat, '_pvn_ranged_max_hit', None)
    _atype = style.attack_type

    if _mhit is not None:
        max_hit = _mhit.get_max_hit(session, npc, _atype, rstyle,
                                    special_multiplier=mult)
    else:
        bonuses = worn_bonuses(equipment, session)
        max_hit = int(player_ranged_max_hit(
            session.stats[STAT_RANGED][0], rstyle,
            bonuses[PARAM_RANGED_STRENGTH],
            ranged_strength_prayer_pct(session)) * mult)

    rolled = []
    for _ in range(2):
        if _acc is not None:
            hit = _acc.roll_ranged_accuracy(session, npc, _atype,
                                            rstyle)
        else:
            bonuses = worn_bonuses(equipment, session)
            atk_roll = player_ranged_attack_roll(
                session.stats[STAT_RANGED][0], rstyle,
                bonuses[PARAM_ATTACK_RANGED],
                ranged_attack_prayer_pct(session))
            def_roll = npc_defence_roll(
                npc_effective_level(npc, defs, "defence"),
                ranged_defence_bonus(defs, _atype))
            hit = random.random() < hit_chance(atk_roll, def_roll)
        if hit:
            damage = max(min_hit, random.randint(0, max_hit))
            if cap is not None:
                damage = min(damage, cap)
        else:
            damage = min_hit            # guaranteed even on a miss
        rolled.append(damage)


    for damage, delay in zip(rolled, delays):
        add_ranged_xp(session, rstyle, min(damage, npc.hp))
        st.pending_hits.append(PendingHit(
            target_index=npc.index, damage=damage, delay=delay,
            hit_type=HitType.RANGED, source_index=session.player_index))
    npc.retaliate_queue.append((session.player_index, tick + delays[0]))
    st.engaged_npcs.add(npc.index)
    npc.aggressive_player = session.player_index
    npc.last_combat = max(npc.last_combat, tick)
    _play_npc_anim(st, npc, defs.block_anim, ANIM_PRIO_DEFEND,
                   delay=first_end)

    logger.info(f"[{session.username}] spec '{variant}' vs "
                f"{npc.name}: hits={rolled} max={max_hit} "
                f"(min {min_hit}/arrow"
                f"{', cap ' + str(cap) if cap else ''})")
    return True
