__all__ = [
    "DirectSpellAttack",
    "DirectSpellsPlugin",
]

import logging
from dataclasses import dataclass
from functools import partial

from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import SpellAttack
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.combat.combat_formulas.combat_attributes import PARAM_DEMON
from api.combat.combat_scripts.spells_fx_data import (
    CAST_ANIM_BY_TIER, DEMONBANE_SPELLS, ELEMENTAL_SPELLS, GOD_SPELLS, SPELLBOOK_INTERFACE, tier_max_hit,
)
from api.parsers.entity_defs import EntityDefs
from api.player_output.output import _play_player_anim, _send_player_spotanim
from api.player_output.ui_api import mes
from api.stats.stats import STAT_MAGIC
from content.skills.magic.arceuus_defs import DEMONBANE_ANIM
from engine.events.event_bus import PluginScript
from engine.game.movement import clear_route
from engine.game.proj_types import SPOT_CAST_HEIGHT, SPOT_IMPACT_HEIGHT

logger = logging.getLogger("rsprox.combat")

_CATEGORY_STAFF = "category_1"
_CAST_SOUND_RADIUS = 8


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

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        combat = session.combat

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            return False

        cast_anim, _ = self.cast_presentation(session, attack.weapon)
        _play_player_anim(session, combat, cast_anim, ANIM_PRIO_ATTACK)
        if self.launch is not None:
            _send_player_spotanim(session, self.launch, height=self.launch_height)

        client_delay, hit_delay = manager.spawn_projectile(
            session, target, self.travel)
        spell_obj = attack.spell.obj

        damage = self._roll_damage(session, target, attack, cast_result)
        if damage is None:
            manager.play_splash_fx(session, target, client_delay,
                                   self.cast_sound,
                                   sound_radius=_CAST_SOUND_RADIUS)
            manager.queue_splash_hit(session, combat, target, spell_obj,
                                     client_delay, hit_delay, tick=tick)
            return manager.continue_combat_if_autocast(session)

        manager.play_hit_fx(session, target, client_delay,
                            cast_sound=self.cast_sound,
                            hit_spot=self.impact,
                            hit_spot_height=self.impact_height,
                            hit_sound=self.hit_sound,
                            sound_radius=_CAST_SOUND_RADIUS)
        manager.give_combat_xp(session, target, attack, damage)
        manager.queue_magic_hit(session, combat, target, spell_obj, damage,
                                client_delay, hit_delay, tick=tick)
        return manager.continue_combat_if_autocast(session)


class DemonbaneAttack(DirectSpellAttack):
    def reject_player(self, session, target, info, *, spell):
        if session.hp <= 0 or session.combat.dying_ticks >= 0 or not self.manager.runes.can_cast_spell(session, spell):
            return
        if session.combat.target_index is not None:
            session.interaction = None
            if session.target_x >= 0:
                clear_route(session)
        self.reject_target(session)

    def reject_target(self, session):
        self.manager.stop_combat(session)
        mes(session, "This spell only affects demons.")
        return False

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

        for obj, data in GOD_SPELLS.items():
            if registry.get_obj_spell(obj) is None:
                logger.warning("Missing god spell object %d", obj)
                continue
            repo.register(obj, DirectSpellAttack(
                manager=manager, entity_defs=server.entity_defs, cast_anim=811,
                impact=data["impact"], impact_height=0, max_hit=20,
            ))
            count += 1

        for obj, data in DEMONBANE_SPELLS.items():
            spell = registry.get_obj_spell(obj)
            if spell is None:
                logger.warning("Missing demonbane spell object %d", obj)
                continue
            attack = DemonbaneAttack(
                manager=manager, entity_defs=server.entity_defs, cast_anim=DEMONBANE_ANIM,
                launch_height=0, impact_height=0, **data,
            )
            repo.register(obj, attack)
            bus.subscribe("player_t", spell.component, partial(attack.reject_player, spell=spell))
            count += 1
        logger.info("Registered %d direct spell attacks", count)
