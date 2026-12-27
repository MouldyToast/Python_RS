"""King Black Dragon combat shared by the public spawn and personal lairs."""

import random

from api.bosses.dsl.boss_dsl import boss, phase, rotation
from api.bosses.runtime.effect_interpreter import NpcRoll
from api.bosses.spec.damage_expr import Fixed
from api.bosses.spec.effect import Anim, Hit, Poison, Projectile, Scripted
from api.combat.combat_commons.combat_effects import freeze
from api.combat.combat_commons.dragonfire_protection import ANTIFIRE_SHIELDS, antifire_level, wearing_any
from api.combat.combat_formulas.prayer_bonuses import VARBIT_PROTECT_MAGIC
from api.combat.combat_position import edge_distance
from api.player_output.ui_api import mes, spam
from api.stats.stats import STAT_HITPOINTS, current_level, set_current_level
from content.bosses.kbd.instance import KING
from engine.world import current_world

npc_ids = [KING]
FIRE, POISON, ICE, SHOCK = 393, 394, 395, 396


def breath_max(special, shield, prayer, tier):
    if special:
        return 10 if shield else 15 if prayer else 50
    if tier >= 2:
        return 0
    if shield:
        return 0 if tier else 15
    if prayer:
        return 5 if tier else 20
    return 50 if tier else 65


def breath_messages(player, shield, prayer, tier):
    if tier >= 2:
        spam(player, "Your super antifire potion completely protects you from the dragon fire!")
        return
    if shield:
        spam(player, "Your shield absorbs most of the dragon fire!")
    elif prayer:
        spam(player, "Your prayers resist some of the dragon fire!")
    else:
        mes(player, "You're horribly burnt by the dragon fire!")
    if tier:
        spam(player, "Your antifire potion helps to protect you from the dragon's breath!")


def breath(effect, kind):
    player = effect.session
    shield = wearing_any(player, ANTIFIRE_SHIELDS)
    prayer = player.varps.get_varbit(VARBIT_PROTECT_MAGIC)
    tier = antifire_level(player)
    damage = random.randint(0, breath_max(kind != FIRE, shield, prayer, tier))
    effect.run(Anim(84))
    effect.run(Projectile(
        spotanim=kind, travel=(172, 124, 40, 16, 0, 64, 10), from_centre=True,
        hit=Hit(Fixed(damage), "typeless"), hit_delay=lambda cycles: (cycles + 29) // 30,
    ))
    breath_messages(player, shield, prayer, tier)
    current_world().bus.publish_unbound("dragonfire_breath", session=player, attacker=effect.npc)
    if kind == FIRE or not damage or random.randrange(8 if shield or prayer else 2):
        return
    if kind == ICE:
        freeze(player, 10, effect.tick, message="You're chilled to the bone by the dragon's icy breath!")
    elif kind == POISON:
        effect.run(Poison(damage=8))
    elif kind == SHOCK:
        for stat in player.stats:
            if stat != STAT_HITPOINTS and current_level(player, stat) > 1:
                set_current_level(player, stat, max(1, current_level(player, stat) - 2))


def attack(effect):
    kind = getattr(effect.encounter, "next_breath", FIRE)
    if kind is None:
        effect.run(Anim(91))
        effect.run(Hit(NpcRoll(), "melee", delay=1))
    else:
        breath(effect, kind)
    if edge_distance(effect.session, effect.npc) <= 1 and random.randrange(3):
        effect.encounter.next_breath = None
    elif random.randrange(2):
        effect.encounter.next_breath = random.choice((ICE, POISON, SHOCK))
    else:
        effect.encounter.next_breath = FIRE


spec = boss(
    "npc.king_dragon",
    stats=dict(attack_rate=4, aggression_radius=8, attack_range=8),
    abilities={"attack": Scripted(attack)},
    phases={"combat": phase(selector=rotation("attack"))},
)
