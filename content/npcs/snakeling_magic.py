"""The magic snakeling spawned by Zulrah."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, rotation
from api.bosses.spec.damage_expr import Accuracy, Roll
from api.bosses.spec.effect import Hit, Projectile, Scripted, Sequence, Sound
from content.npcs.snakeling_spell_caster import (
    attack_anim, attack_rate, block_anim, bonuses, death_anim, death_anim_ticks,
    examine, immunities, max_hit, stats,
)

npc_ids = [2046]
attack_style = "magic"
aggressive = False


def set_impact_tick(effect):
    # The shared projectile interpreter uses 1 + end // 30.
    # This projectile lands on the next server tick in TSPS.
    effect.st.incoming_hits[-1].land_tick = effect.tick + 1


spit = ability(
    anim=attack_anim,
    sound=Sound(224),
    projectile=Projectile(
        spotanim=1230,
        travel=(15, 16, 10, 0, 20, 92, 0),
        hit=Hit(Accuracy(Roll(0, max_hit)), "magic"),
    ),
)

spec = boss(
    "npc.2046",
    stats=dict(attack_rate=attack_rate),
    abilities={"spit": Sequence((spit, Sound(794, delay=30), Scripted(set_impact_tick)))},
    phases={"combat": phase(selector=rotation("spit"))},
)
