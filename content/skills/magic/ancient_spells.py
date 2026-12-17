__all__ = [
    "ANCIENT_SPELLS",
    "AncientSpellAttack",
    "AncientSpellsPlugin",
]

import logging

from api.areas.multiway import in_multiway
from api.combat.attack_registry import SpellAttack
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _synth_sound
from api.stats.stats import heal_hitpoints
from engine.events.event_bus import PluginScript
from engine.game.npc_world import drain_npc_level, freeze_npc, npc_effective_level
from engine.game.proj_types import SPOT_FAILEDSPELL_IMPACT

logger = logging.getLogger("rsprox.combat")

SEQ_ZAROS_CASTING = 1978
SEQ_ZAROS_VERTICAL_CASTING = 1979
_IMPACT_HEIGHT = 0
_SPLASH_HEIGHT = 124
_AOE_MAX_TARGETS = 9

ANCIENT_SPELLS = {
    "50_smoke_rush":    {"obj": 4629, "max_hit": 13, "aoe": False,
                         "travel": 384, "impact": 385,
                         "cast": 183, "hit": 185,
                         "effect": ("poison", 2)},
    "62_smoke_burst":   {"obj": 4635, "max_hit": 17, "aoe": True,
                         "travel": 388, "impact": 389,
                         "cast": 183, "hit": 182,
                         "effect": ("poison", 2)},
    "74_smoke_blitz":   {"obj": 4641, "max_hit": 23, "aoe": False,
                         "travel": 386, "impact": 387,
                         "cast": 183, "hit": 181,
                         "effect": ("poison", 4)},
    "86_smoke_barrage": {"obj": 4647, "max_hit": 27, "aoe": True,
                         "travel": 390, "impact": 391,
                         "cast": 183, "hit": 180,
                         "effect": ("poison", 4)},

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


class AncientSpellAttack(SpellAttack):
    def cast_presentation(self, session, weapon):
        return (SEQ_ZAROS_VERTICAL_CASTING if self.aoe else SEQ_ZAROS_CASTING), self.cast_sound

    def __init__(self, manager, npc_world, name, max_hit, aoe,
                 travel, impact, cast_sound, hit_sound, effect,
                 effect_arg):
        self.manager = manager
        self.npc_world = npc_world
        self.name = name
        self.max_hit = max_hit
        self.aoe = aoe
        self.travel = travel
        self.impact = impact
        self.cast_sound = cast_sound
        self.hit_sound = hit_sound
        self.effect = effect
        self.effect_arg = effect_arg

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        st = session.combat

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            return False

        cast_anim, _ = self.cast_presentation(session, attack.weapon)
        _play_player_anim(session, st, cast_anim, ANIM_PRIO_ATTACK)
        if self.cast_sound is not None:
            _synth_sound(session, self.cast_sound)

        client_delay, hit_delay = manager.spawn_projectile(session, target, self.travel)

        targets = [target]
        if self.aoe and in_multiway(session):
            targets += self._aoe_secondaries(target)

        total_damage = 0
        landed = 0
        for i, npc in enumerate(targets):
            primary = (i == 0)
            if manager.roll_splash(session, npc, attack, cast_result):
                self._splash_fx(session, npc, client_delay, primary)
                manager.queue_splash_hit(session, st, npc,
                                         client_delay, hit_delay,
                                         tick=tick)
                continue
            damage = manager.roll_max_hit(session, npc, attack,
                                          cast_result, self.max_hit)
            total_damage += damage
            landed += 1
            if self.impact is not None:
                _send_npc_spotanim(session, npc.index, self.impact,
                                   height=_IMPACT_HEIGHT,
                                   delay=client_delay)
            if primary and self.hit_sound is not None:
                _synth_sound(session, self.hit_sound, delay=client_delay)
            manager.give_combat_xp(session, npc, attack, damage)
            manager.queue_magic_hit(session, st, npc, damage,
                                    client_delay, hit_delay, tick=tick,
                                    on_land=self._on_land)

        if len(targets) > 1:
            logger.info(f"[{session.username}] {self.name}: "
                        f"{landed}/{len(targets)} AoE targets hit "
                        f"({total_damage} total)")

        return manager.continue_combat_if_autocast(session)

    def _aoe_secondaries(self, target):
        """Attackable NPCs whose footprint overlaps the 3x3 centred on
        the primary target's SW tile, primary excluded, capped so the
        whole cast hits at most _AOE_MAX_TARGETS."""
        world = self.npc_world
        npc_combat = self.manager.npc_combat
        tx, tz = target.cur_x, target.cur_z
        out = []
        for npc in world.npcs_in_range(tx, tz, target.level, distance=5):
            if npc.index == target.index or npc.dead:
                continue
            if npc_combat.get(npc.type_id) is None:
                continue
            if (npc.cur_x <= tx + 1
                    and npc.cur_x + npc.size - 1 >= tx - 1
                    and npc.cur_z <= tz + 1
                    and npc.cur_z + npc.size - 1 >= tz - 1):
                out.append(npc)
            if len(out) >= _AOE_MAX_TARGETS - 1:
                break
        return out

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
        if self.effect == "heal":
            heal_hitpoints(session, damage * self.effect_arg // 100)
        elif self.effect == "freeze":
            if freeze_npc(npc, self.effect_arg, tick):
                logger.info(f"[{session.username}] {self.name}: froze "
                            f"{npc.name} until tick {npc.frozen_until}")
        elif self.effect == "attack_drain":
            defs = self.manager.npc_combat.get(npc.type_id)
            base = defs.attack
            floor_lvl = base - base * self.effect_arg // 100
            current = npc_effective_level(npc, defs, "attack")
            if current > floor_lvl:
                drain_npc_level(npc, defs, "attack",
                                current - floor_lvl)
                logger.info(f"[{session.username}] {self.name}: "
                            f"{npc.name} attack {current} -> "
                            f"{floor_lvl}")
        elif self.effect == "poison":
            logger.debug(f"ancient_spells: smoke poison stub "
                         f"({self.effect_arg} dmg, npc {npc.index})")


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

        count = 0
        for name, data in ANCIENT_SPELLS.items():
            spell = registry.get_obj_spell(data["obj"])
            if spell is None:
                logger.warning("ancient_spells: obj %d (%s) not in the "
                               "spell registry — skipping",
                               data["obj"], name)
                continue
            effect, effect_arg = data["effect"]
            repo.register(spell.obj, AncientSpellAttack(
                manager=manager,
                npc_world=server.npc_world,
                name=name,
                max_hit=data["max_hit"],
                aoe=data["aoe"],
                travel=data["travel"],
                impact=data["impact"],
                cast_sound=data["cast"],
                hit_sound=data["hit"],
                effect=effect,
                effect_arg=effect_arg,
            ))
            count += 1
        logger.info("ancient_spells: %d ancient spell attacks "
                    "registered", count)
