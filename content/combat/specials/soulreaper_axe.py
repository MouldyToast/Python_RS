"""Soul stacks and Behead from TSPS SoulreaperAxe.SpecialAttack.js."""

import random

from content.combat.special_attacks import LegacySpecialPlugin
from api.config import refs
from api.account.character.persistence_registry import PersistenceSegment
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_formulas.combat_formulas import hit_chance
from api.combat.combat_weapon.special_attack_registry import WeaponHooks
from api.player_output.output import _flush_varps, _play_player_anim, _send_player_spotanim
from engine.plugin.scripts.plugin_script import PluginScript

SPECIAL_NAME = "Behead"
STACKS_VARP = refs.varps.soulreaper_stacks
MAX_STACKS = 5
DECAY_TICKS = 50


def set_stacks(session, count, tick):
    state = session.combat
    state.soulreaper_stacks = count
    state.soulreaper_decay_tick = tick + DECAY_TICKS if count else 0
    session.varps.set_varp(STACKS_VARP, count)


def after_hit_rolled(session, tick, beheading):
    count = 0 if beheading else min(MAX_STACKS, session.combat.soulreaper_stacks + 1)
    set_stacks(session, count, tick)
    _flush_varps(session)


def strength_percent_bonus(session, beheading):
    return 0 if beheading else 6 * session.combat.soulreaper_stacks


def roll_damage(attack, defence, maximum, consumed):
    minimum = 0
    if consumed is not None:
        attack = attack * (100 + 12 * consumed) // 100
        maximum = maximum * (100 + 6 * consumed) // 100
        minimum = maximum * (6 * consumed) // 100
    if random.random() >= hit_chance(attack, defence):
        return 0
    damage = random.randint(minimum, maximum)
    return max(1, damage) if maximum else 0


def attack(_server, equipment, npc_combat, session, state, target, _spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import queue_melee_swing

    consumed = state.soulreaper_stacks
    _play_player_anim(session, state, 10173, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, 4008 if weapon_id == 33335 else 2430)
    stance = session.varps.get_varp(refs.varps.com_mode)
    attack_type, style = equipment.stance_type_style(weapon_id, stance)
    queue_melee_swing(equipment, npc_combat, session, state, target, tick, attack_type, style,
                      special_state=consumed)
    return True


class SoulreaperPersistence(PersistenceSegment):
    key = "soulreaper-axe:soul-stacks"

    def save(self, session):
        return session.combat.soulreaper_stacks or None

    def load(self, session, data):
        if type(data) is int:
            session.combat.soulreaper_stacks = max(0, min(MAX_STACKS, data))


class SoulreaperAxePlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        server.persistence_registry.register(SoulreaperPersistence())

        def resume_stacks(session, **_):
            set_stacks(session, session.combat.soulreaper_stacks, server.tick)

        bus.subscribe_unbound("player_login", resume_stacks)
        bus.subscribe_unbound("player_tick", self._decay)

    @staticmethod
    def _decay(session, tick):
        state = session.combat
        if state.soulreaper_decay_tick and tick >= state.soulreaper_decay_tick:
            set_stacks(session, state.soulreaper_stacks - 1, tick)


def melee_damage(equipment, session, tick, attack_type, attack_roll, defence_roll, maximum, special):
    damage = roll_damage(attack_roll, defence_roll, maximum, special)
    after_hit_rolled(session, tick, special is not None)
    return damage


class SoulreaperAxeSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
    hooks = WeaponHooks(melee_damage=melee_damage, strength_bonus=strength_percent_bonus)

    @staticmethod
    def accepts(mode, state):
        return mode == "melee" and state.cast_spell is None
