__all__ = [
    "DirectSpellAttack",
    "DirectSpellsPlugin",
    "freeze_on_land",
    "valid_spell_impact",
]

import logging
from dataclasses import dataclass
from functools import partial
from random import randrange

from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import SpellAttack
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_formulas.combat_attributes import PARAM_DEMON
from api.combat.combat_scripts.spells_fx_data import (
    CAST_ANIM_BY_TIER, DEMONBANE_SPELLS, ELEMENTAL_SPELLS, GOD_SPELLS, SPELLBOOK_INTERFACE, tier_max_hit,
)
from api.config import refs
from api.parsers.entity_defs import EntityDefs
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _send_player_spotanim
from api.player_output.ui_api import mes
from api.stats.stats import STAT_MAGIC
from content.skills.magic.arceuus_defs import DEMONBANE_ANIM
from content.skills.magic.magic import start_spell_timer
from engine.events.event_bus import PluginScript
from engine.game.movement import clear_route
from engine.game.player_queue import queue_action
from engine.game.npc_world import NpcWorld, freeze_npc, is_npc_freeze_immune
from engine.game.proj_types import SPOT_CAST_HEIGHT, SPOT_IMPACT_HEIGHT

logger = logging.getLogger("rsprox.combat")

_CATEGORY_STAFF = "category_1"

DARK_LURE_OBJ = 15303
DARK_LURE_COOLDOWN = refs.varbits.arceuus_dark_lure_cooldown
DARK_LURE_COOLDOWN_TICKS = 17
DARK_LURE_TICKS = 102

BIND_SPELLS = {
    3283: dict(max_hit=2, freeze_ticks=8, impact=181, cast_sound=101, hit_sound=99),
    3300: dict(max_hit=3, freeze_ticks=16, impact=180, cast_sound=186),
    3322: dict(max_hit=5, freeze_ticks=24, impact=179, cast_sound=151, hit_sound=153),
}

GRASP_SPELLS = {
    21826: dict(max_hit=12, bind_chance=10, freeze_ticks=2, launch=1856, bind_spot=1857, impact=1858),
    21829: dict(max_hit=17, bind_chance=25, freeze_ticks=3, launch=1859, bind_spot=1860, impact=1861),
    21832: dict(max_hit=24, bind_chance=50, freeze_ticks=4, launch=1862, bind_spot=1863, impact=1864),
}


@dataclass(kw_only=True)
class DirectSpellAttack(SpellAttack):
    manager: SpellAttackManager
    entity_defs: EntityDefs
    cast_anim: int
    impact: int
    max_hit: int = 0
    tier: str | None = None
    launch_height: int = SPOT_CAST_HEIGHT
    staff_anim: int | None = None
    launch: int | None = None
    travel: int | None = None
    cast_sound: int | None = None
    hit_sound: int | None = None
    impact_height: int = SPOT_IMPACT_HEIGHT

    def cast_presentation(self, session, weapon):
        if self.staff_anim is not None and weapon:
            definition = self.entity_defs.objs.get(weapon[0])
            if definition and definition.raw.get("category") == _CATEGORY_STAFF:
                return self.staff_anim, self.cast_sound
        return self.cast_anim, self.cast_sound

    def _roll_damage(self, session, target, attack, cast_result):
        manager = self.manager
        if manager.roll_splash(session, target, attack, cast_result):
            return None
        base_max_hit = tier_max_hit(self.tier, session.stats[STAT_MAGIC][0]) if self.tier else self.max_hit
        return manager.roll_max_hit(session, target, attack,
                                    cast_result, base_max_hit)

    def _roll_effect(self, session, tick):
        return None

    def _start_cast(self, session, target, attack, tick):
        result = self.manager.attempt_cast(session, attack, target, tick)
        if not result.is_failure:
            cast_anim, _ = self.cast_presentation(session, attack.weapon)
            _play_player_anim(session, session.combat, cast_anim, ANIM_PRIO_ATTACK)
            if self.launch is not None:
                _send_player_spotanim(session, self.launch, height=self.launch_height)
        return result

    def _splash(self, session, target, client_delay, hit_delay, tick):
        self.manager.play_splash_fx(session, target, client_delay, self.cast_sound)
        self.manager.queue_splash_hit(session, session.combat, target, client_delay, hit_delay, tick=tick)

    def _impact(self, session, target, client_delay):
        self.manager.play_hit_fx(session, target, client_delay, self.cast_sound,
                                 self.impact, self.impact_height, self.hit_sound)

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        result = self._start_cast(session, target, attack, tick)
        if result.is_failure:
            return False

        client_delay, hit_delay = manager.spawn_projectile(session, target, self.travel)
        damage = self._roll_damage(session, target, attack, result)
        if damage is None:
            self._splash(session, target, client_delay, hit_delay, tick)
        else:
            self._impact(session, target, client_delay)
            manager.give_combat_xp(session, target, attack, damage)
            manager.queue_magic_hit(session, session.combat, target, damage, client_delay, hit_delay,
                                    tick=tick, on_land=self._roll_effect(session, tick))
        return manager.continue_combat_if_autocast(session)


@dataclass(kw_only=True)
class BindSpellAttack(DirectSpellAttack):
    freeze_ticks: int

    def attack(self, session, target, attack, tick=0):
        if is_npc_freeze_immune(target, tick):
            mes(session, "Your target is already held by a magical force.")
            self.manager.stop_combat(session)
            return False
        return super().attack(session, target, attack, tick=tick)

    def _roll_effect(self, session, tick):
        return self._hold_on_land

    def _hold_on_land(self, session, combat, npc, damage, tick):
        if npc.hp > 0:
            freeze_npc(npc, self.freeze_ticks, tick)


def valid_spell_impact(players, session, npc=None):
    if not session.logged_in or players.get(session.player_index) is not session:
        return False
    return npc is None or (not npc.dead and npc.hp > 0)


def freeze_on_land(players, npc_combat, ticks, bind_spot=None):
    def apply(session, combat, npc, damage, tick):
        if not valid_spell_impact(players, session, npc):
            return
        resistance = npc_combat.get(npc.type_id).freeze_resistance
        if resistance > 0 and randrange(100) < resistance:
            return
        if not freeze_npc(npc, ticks, tick):
            return
        if bind_spot is not None:
            _send_npc_spotanim(session, npc.index, bind_spot, slot=1)

    return apply


@dataclass(kw_only=True)
class GraspAttack(DirectSpellAttack):
    players: dict
    bind_chance: int
    freeze_ticks: int
    bind_spot: int

    def _roll_effect(self, session, tick):
        marked = session.combat.mark_of_darkness_until > tick
        chance = self.bind_chance * 2 if marked else self.bind_chance
        if randrange(100) < chance:
            return freeze_on_land(self.players, self.manager.npc_combat, self.freeze_ticks, self.bind_spot)


class NpcOnlyAttack(DirectSpellAttack):
    rejection: str

    def reject_player(self, session, target, info, *, spell):
        if session.hp <= 0 or session.combat.dying_ticks >= 0 or not self.manager.runes.can_cast_spell(session, spell):
            return
        if session.combat.target_index is not None:
            session.interaction = None
            if session.target_x >= 0:
                clear_route(session)
        self.reject_target(session)

    def reject_target(self, session, message=None):
        self.manager.stop_combat(session)
        mes(session, message or self.rejection)
        return False


@dataclass(kw_only=True)
class DarkLureAttack(NpcOnlyAttack):
    world: NpcWorld
    players: dict
    rejection = "This spell can only be cast on monsters."

    def attack(self, session, target, attack, tick=0):
        if session.combat.spell_ticks_left(DARK_LURE_COOLDOWN, tick):
            return self.reject_target(session, "You can only cast Dark Lure every 10 seconds.")
        if target.dark_lure_until > tick:
            return self.reject_target(session, "That creature is already under the effect of a Dark Lure.")

        result = self._start_cast(session, target, attack, tick)
        if result.is_failure:
            return False
        start_spell_timer(session, DARK_LURE_COOLDOWN, tick + DARK_LURE_COOLDOWN_TICKS)
        client_delay, hit_delay = self.manager.spawn_projectile(session, target, self.travel)
        if self.manager.roll_splash(session, target, attack, result):
            self._splash(session, target, client_delay, hit_delay, tick)
        else:
            self._impact(session, target, client_delay)
            generation = target.spawn_generation

            def lure(world):
                if world.get(target.index) is not target or target.spawn_generation != generation:
                    return
                if not valid_spell_impact(self.players, session, target):
                    return
                target.dark_lure_until = world.tick + DARK_LURE_TICKS
                target.route_to_player(session)

            queue_action(self.world, hit_delay, lure)
        return self.manager.continue_combat_if_autocast(session)


class DemonbaneAttack(NpcOnlyAttack):
    rejection = "This spell only affects demons."

    def attack(self, session, target, attack, tick=0):
        if not target.defn or not target.defn.param_int(PARAM_DEMON):
            return self.reject_target(session)
        return super().attack(session, target, attack, tick=tick)


class DirectSpellsPlugin(PluginScript):
    def startup(self, bus, server):
        registry = getattr(server, "magic_spell_registry", None)
        repo = getattr(server, "spell_attack_repo", None)
        manager = getattr(server, "spell_attack_manager", None)
        if registry is None or repo is None or manager is None:
            logger.warning("elemental_spells: attack layer unavailable "
                           "(registry=%s repo=%s manager=%s) - skipping",
                           registry is not None, repo is not None,
                           manager is not None)
            return

        count = 0
        for child, data in ELEMENTAL_SPELLS.items():
            spell = registry.get_by_component(
                (SPELLBOOK_INTERFACE << 16) | child)
            if spell is None:
                logger.warning("elemental_spells: no registry spell for "
                               "component 218:%d (%s)", child,
                               data.get("name"))
                continue
            staff_anim, unarmed_anim = CAST_ANIM_BY_TIER[data["tier"]]
            repo.register(spell.obj, DirectSpellAttack(
                manager=manager,
                entity_defs=server.entity_defs,
                staff_anim=staff_anim,
                cast_anim=unarmed_anim,
                launch=data["launch"],
                travel=data["travel"],
                impact=data["impact"],
                cast_sound=data["cast_synth"],
                hit_sound=data["hit_synth"],
                tier=data["tier"],
            ))
            count += 1

        def available_spells(definitions):
            for obj, data in definitions.items():
                spell = registry.get_obj_spell(obj)
                if spell is None:
                    logger.warning("Missing spell object %d", obj)
                    continue
                yield spell, data

        for spell, data in available_spells(BIND_SPELLS):
            repo.register(spell.obj, BindSpellAttack(
                manager=manager, entity_defs=server.entity_defs, cast_anim=710,
                launch=177, travel=178, impact_height=0, **data,
            ))
            count += 1

        for spell, data in available_spells(GRASP_SPELLS):
            repo.register(spell.obj, GraspAttack(
                manager=manager, entity_defs=server.entity_defs, players=server._players,
                cast_anim=8972, launch_height=0, impact_height=0, **data,
            ))
            count += 1

        for spell, data in available_spells(GOD_SPELLS):
            repo.register(spell.obj, DirectSpellAttack(
                manager=manager, entity_defs=server.entity_defs, cast_anim=811,
                impact=data["impact"], impact_height=0, max_hit=20,
            ))
            count += 1

        def register_npc_spell(spell, attack):
            repo.register(spell.obj, attack)
            bus.subscribe("player_t", spell.component, partial(attack.reject_player, spell=spell))

        spell = registry.get_obj_spell(DARK_LURE_OBJ)
        if spell is not None:
            attack = DarkLureAttack(
                manager=manager, entity_defs=server.entity_defs, world=server.npc_world, players=server._players,
                cast_anim=8974, launch=1882, launch_height=0, travel=1883, impact=1884,
            )
            register_npc_spell(spell, attack)
            count += 1

        for spell, data in available_spells(DEMONBANE_SPELLS):
            attack = DemonbaneAttack(
                manager=manager, entity_defs=server.entity_defs, cast_anim=DEMONBANE_ANIM,
                launch_height=0, impact_height=0, **data,
            )
            register_npc_spell(spell, attack)
            count += 1
        logger.info("Registered %d direct spell attacks", count)
