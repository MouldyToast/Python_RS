__all__ = [
    "ANCIENT_SPELLS",
    "AncientSpellAttack",
    "AncientSpellsPlugin",
]

import logging
from dataclasses import dataclass
from random import randrange

from api.areas.multiway import npc_in_multiway
from api.combat.attack_manager import SpellAttackManager
from api.combat.attack_registry import SpellAttack
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.mechanics.toxins.npc_poison import NpcToxins
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _synth_sound
from api.spells_autocast.autocast_weapons import ANCIENT_SCEPTRE_SYMS
from api.stats.stats import heal_hitpoints
from content.skills.magic.elemental_spells import freeze_on_land, valid_spell_impact
from engine.events.event_bus import PluginScript
from engine.game.npc_world import NpcWorld, drain_npc_level, npc_effective_level
from engine.game.proj_types import SPOT_FAILEDSPELL_IMPACT
from engine.routefinder.line_validator import has_line_of_sight

logger = logging.getLogger("rsprox.combat")

SEQ_ZAROS_CASTING = 1978
SEQ_ZAROS_VERTICAL_CASTING = 1979
_IMPACT_HEIGHT = 0
_SPLASH_HEIGHT = 124
_AOE_MAX_TARGETS = 9
_SMOKE_POISON_CHANCE = 8

ANCIENT_SPELLS = {
    "50_smoke_rush":    {"obj": 4629, "max_hit": 13, "aoe": False,
                         "travel": 384, "impact": 385,
                         "cast": 183, "hit": 185,
                         "effect": ("poison", 10)},
    "62_smoke_burst":   {"obj": 4635, "max_hit": 17, "aoe": True,
                         "travel": 388, "impact": 389,
                         "cast": 183, "hit": 182,
                         "effect": ("poison", 10)},
    "74_smoke_blitz":   {"obj": 4641, "max_hit": 23, "aoe": False,
                         "travel": 386, "impact": 387,
                         "cast": 183, "hit": 181,
                         "effect": ("poison", 20)},
    "86_smoke_barrage": {"obj": 4647, "max_hit": 27, "aoe": True,
                         "travel": 390, "impact": 391,
                         "cast": 183, "hit": 180,
                         "effect": ("poison", 20)},

    "52_shadow_rush":    {"obj": 4630, "max_hit": 14, "aoe": False,
                          "travel": 378, "impact": 379,
                          "cast": 178, "hit": 179,
                          "effect": ("attack_drain", 10)},
    "64_shadow_burst":   {"obj": 4636, "max_hit": 18, "aoe": True,
                          "travel": None, "impact": 382,
                          "cast": 178, "hit": 177,
                          "effect": ("attack_drain", 10)},
    "76_shadow_blitz":   {"obj": 4642, "max_hit": 24, "aoe": False,
                          "travel": 380, "impact": 381,
                          "cast": 178, "hit": 176,
                          "effect": ("attack_drain", 15)},
    "88_shadow_barrage": {"obj": 4648, "max_hit": 28, "aoe": True,
                          "travel": None, "impact": 383,
                          "cast": 178, "hit": 175,
                          "effect": ("attack_drain", 15)},

    "56_blood_rush":    {"obj": 4632, "max_hit": 15, "aoe": False,
                         "travel": 372, "impact": 373,
                         "cast": 106, "hit": 110,
                         "effect": ("heal", 25)},
    "68_blood_burst":   {"obj": 4638, "max_hit": 21, "aoe": True,
                         "travel": None, "impact": 376,
                         "cast": 106, "hit": 105,
                         "effect": ("heal", 25)},
    "80_blood_blitz":   {"obj": 4644, "max_hit": 25, "aoe": False,
                         "travel": 374, "impact": 375,
                         "cast": 106, "hit": 104,
                         "effect": ("heal", 25)},
    "92_blood_barrage": {"obj": 4650, "max_hit": 29, "aoe": True,
                         "travel": None, "impact": 377,
                         "cast": 106, "hit": 102,
                         "effect": ("heal", 25)},

    "58_ice_rush":    {"obj": 4633, "max_hit": 16, "aoe": False,
                       "travel": 360, "impact": 361,
                       "cast": 171, "hit": 173,
                       "effect": ("freeze", 8)},
    "70_ice_burst":   {"obj": 4639, "max_hit": 22, "aoe": True,
                       "travel": 366, "impact": 367,
                       "cast": 171, "hit": 170,
                       "effect": ("freeze", 16)},
    "82_ice_blitz":   {"obj": 4645, "max_hit": 26, "aoe": False,
                       "travel": 362, "impact": 363,
                       "cast": 171, "hit": 169,
                       "effect": ("freeze", 24)},
    "94_ice_barrage": {"obj": 4651, "max_hit": 30, "aoe": True,
                       "travel": 368, "impact": 369,
                       "cast": 171, "hit": 168,
                       "effect": ("freeze", 32)},
}


@dataclass(kw_only=True)
class AncientSpellAttack(SpellAttack):
    manager: SpellAttackManager
    npc_world: NpcWorld
    toxins: NpcToxins
    players: dict
    sceptres: frozenset[int]
    name: str
    max_hit: int
    aoe: bool
    travel: int | None
    impact: int
    cast_sound: int
    hit_sound: int
    effect: tuple[str, int]

    def cast_presentation(self, session, weapon):
        return (SEQ_ZAROS_VERTICAL_CASTING if self.aoe else SEQ_ZAROS_CASTING), self.cast_sound

    def _cast_effect(self, weapon):
        effect, strength = self.effect
        sceptre = weapon is not None and weapon[0] in self.sceptres
        if effect == "freeze":
            ticks = strength * 11 // 10 if sceptre else strength
            return freeze_on_land(self.players, self.manager.npc_combat, ticks)
        if effect == "poison":
            severity = strength + 1 if sceptre else strength

            def poison(session, combat, npc, damage, tick):
                if valid_spell_impact(self.players, session, npc) and randrange(_SMOKE_POISON_CHANCE) == 0:
                    self.toxins.apply(npc, session, tick, severity)

            return poison
        return self._on_land

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        st = session.combat

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            return False

        cast_anim, cast_sound = self.cast_presentation(session, attack.weapon)
        _play_player_anim(session, st, cast_anim, ANIM_PRIO_ATTACK)
        _synth_sound(session, cast_sound)
        client_delay, hit_delay = manager.spawn_projectile(session, target, self.travel)
        on_land = self._cast_effect(attack.weapon)
        targets = [target]
        if self.aoe and npc_in_multiway(target, session):
            targets.extend(self._aoe_secondaries(session, target))

        total_damage = 0
        landed = 0
        for npc in targets:
            primary = npc is target
            if manager.roll_splash(session, npc, attack, cast_result):
                self._splash_fx(session, npc, client_delay, primary)
                manager.queue_splash_hit(session, st, npc, client_delay, hit_delay, tick=tick)
                continue
            damage = manager.roll_max_hit(session, npc, attack, cast_result, self.max_hit)
            total_damage += damage
            landed += 1
            manager.play_hit_fx(session, npc, client_delay, None, self.impact, _IMPACT_HEIGHT,
                                self.hit_sound if primary else None)
            manager.give_combat_xp(session, npc, attack, damage)
            manager.queue_magic_hit(session, st, npc, damage, client_delay, hit_delay, tick=tick, on_land=on_land)

        if len(targets) > 1:
            logger.info(f"[{session.username}] {self.name}: "
                        f"{landed}/{len(targets)} AoE targets hit "
                        f"({total_damage} total)")

        return manager.continue_combat_if_autocast(session)

    def _aoe_secondaries(self, session, target):
        world = self.npc_world
        x, z = target.cur_x, target.cur_z
        victims = []
        for npc in world.npcs_in_range(x, z, target.level, distance=6):
            if npc is target or npc.dead or not npc.defn or not npc.defn.raw.get("op2"):
                continue
            if not (x - npc.size <= npc.cur_x <= x + 1 and z - npc.size <= npc.cur_z <= z + 1):
                continue
            if not npc_in_multiway(npc, session):
                continue
            if world.collision is not None and not has_line_of_sight(
                world.collision, target.level, x, z, npc.cur_x, npc.cur_z,
                target.size, target.size, npc.size, npc.size,
            ):
                continue
            _ensure_npc_hp(self.manager.npc_combat, npc)
            if npc.hp > 0:
                victims.append(npc)
            if len(victims) == _AOE_MAX_TARGETS - 1:
                break
        return victims

    def _splash_fx(self, session, npc, client_delay, primary):
        if primary:
            self.manager.play_splash_fx(session, npc, client_delay, cast_sound=None)
        else:
            _send_npc_spotanim(session, npc.index,
                               SPOT_FAILEDSPELL_IMPACT,
                               height=_SPLASH_HEIGHT, delay=client_delay)

    def _on_land(self, session, st, npc, damage, tick):
        if damage <= 0:
            return
        effect, strength = self.effect
        if effect == "heal":
            heal_hitpoints(session, damage * strength // 100)
        elif effect == "attack_drain":
            defs = self.manager.npc_combat.get(npc.type_id)
            base = defs.attack
            floor_lvl = base - base * strength // 100
            current = npc_effective_level(npc, defs, "attack")
            if current > floor_lvl:
                drain_npc_level(npc, defs, "attack",
                                current - floor_lvl)
                logger.info(f"[{session.username}] {self.name}: "
                            f"{npc.name} attack {current} -> "
                            f"{floor_lvl}")


class AncientSpellsPlugin(PluginScript):
    def startup(self, bus, server):
        registry = getattr(server, "magic_spell_registry", None)
        repo = getattr(server, "spell_attack_repo", None)
        manager = getattr(server, "spell_attack_manager", None)
        if registry is None or repo is None or manager is None:
            logger.warning("ancient_spells: attack layer unavailable "
                           "(registry=%s repo=%s manager=%s) — skipping",
                           registry is not None, repo is not None,
                           manager is not None)
            return

        objects = server.entity_defs.objs_by_sym
        sceptres = frozenset(objects[sym].id for sym in ANCIENT_SCEPTRE_SYMS if sym in objects)
        count = 0
        for name, data in ANCIENT_SPELLS.items():
            spell = registry.get_obj_spell(data["obj"])
            if spell is None:
                logger.warning("ancient_spells: obj %d (%s) not in the "
                               "spell registry — skipping",
                               data["obj"], name)
                continue
            repo.register(spell.obj, AncientSpellAttack(
                manager=manager,
                npc_world=server.npc_world,
                toxins=server.combat_system.npc_toxins,
                players=server._players,
                sceptres=sceptres,
                name=name,
                max_hit=data["max_hit"],
                aoe=data["aoe"],
                travel=data["travel"],
                impact=data["impact"],
                cast_sound=data["cast"],
                hit_sound=data["hit"],
                effect=data["effect"],
            ))
            count += 1
        logger.info("ancient_spells: %d ancient spell attacks "
                    "registered", count)
