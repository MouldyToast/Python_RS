"""
content/skills/magic/elemental_spells.py - the 20 standard-book elemental combat
spells (Phase 5a of magic port).

Mirrors OpenRune content/skills/magic/spell-attacks/standard/
ElementalSpells.kt: a SpellAttackMap that registers one
ElementalSpellAttack per spell into the SpellAttackRegistry at plugin
startup, replacing the combat_magic_ops.swing_magic monolith for
registry-dispatched casts.

Per-spell fx data (launch/travel/impact spotanims, cast/hit synths)
and the per-tier cast anims + max-hit breakpoints come from the
existing combat_magic tables (ELEMENTAL_SPELLS / CAST_ANIM_BY_TIER /
tier_max_hit) - those ids are the resolved values of the exact sym
names ElementalSpells.kt uses (e.g. spotanim.windstrike_casting,
synth.windstrike_cast_and_fire, seq.human_caststrike_staff), verified
against osrs-dumps graphic.sym/synth.sym/seq.sym, and the tier
breakpoints are line-identical to the Kotlin getMaxHit functions.

Attack choreography (ElementalSpellAttack.cast, ported 1:1):
  attemptCast (consume + cast xp; stop combat on failure)
  -> cast anim (staff variant if the weapon obj is category.staff=1)
  -> launch spotanim at height 92 -> projectile
  -> splash roll:
       splash: splash fx (radius 8) + splash hit
       hit:    base max hit from tier breakpoints -> damage roll
               -> hit fx (impact height 124) + combat xp + magic hit
  -> continue combat iff autocasting (R6 return value).

The per-swing attack delay (rate 5) is NOT set here - combat_pvn.
attack_magic_spell sets it before dispatch, mirroring OpenRune
PvNCombat.attackMagicSpell.
"""

__all__ = [
    "ElementalSpellAttack",
    "ElementalSpellsPlugin",
]

import logging

from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import _play_player_anim, _send_player_spotanim
from api.stats.stats import STAT_MAGIC
from engine.game.proj_types import SPOT_CAST_HEIGHT, SPOT_IMPACT_HEIGHT
from engine.plugin.scripts.plugin_script import PluginScript
from api.combat.attack_registry import SpellAttack

logger = logging.getLogger("rsprox.combat")

# OpenRune category.staff (gamevals category.rscm; every staff obj in
# dump.obj carries category=category_1 - battlestaves, mystic, SotD,
# powered staves included)
_CATEGORY_STAFF = "category_1"

_CAST_SOUND_RADIUS = 8  # ElementalSpells.kt soundRadius for cast/splash


class ElementalSpellAttack(SpellAttack):
    """One elemental spell's attack behavior (OpenRune private class
    ElementalSpellAttack)."""

    def cast_presentation(self, session, weapon):
        return (self.staff_anim if self._is_staff(weapon) else self.unarmed_anim), self.cast_sound

    def __init__(self, manager, entity_defs, staff_anim, unarmed_anim,
                 launch, travel, impact, cast_sound, hit_sound,
                 get_max_hit):
        self.manager = manager
        self.entity_defs = entity_defs
        self.staff_anim = staff_anim
        self.unarmed_anim = unarmed_anim
        self.launch = launch
        self.travel = travel
        self.impact = impact
        self.cast_sound = cast_sound
        self.hit_sound = hit_sound
        self.get_max_hit = get_max_hit

    def attack(self, session, target, attack, tick=0):
        return self._cast(session, target, attack, tick)

    def _roll_damage(self, session, target, attack, cast_result):
        manager = self.manager
        if manager.roll_splash(session, target, attack, cast_result):
            return None
        base_max_hit = self.get_max_hit(session.stats[STAT_MAGIC][0])
        return manager.roll_max_hit(session, target, attack,
                                    cast_result, base_max_hit)

    def _cast(self, session, target, attack, tick):
        manager = self.manager
        st = session.combat

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            # Combat already stopped inside attempt_cast.
            return False

        cast_anim, _ = self.cast_presentation(session, attack.weapon)
        _play_player_anim(session, st, cast_anim, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, self.launch,
                              height=SPOT_CAST_HEIGHT, delay=0)

        client_delay, hit_delay = manager.spawn_projectile(
            session, target, self.travel)
        spell_obj = attack.spell.obj

        damage = self._roll_damage(session, target, attack, cast_result)
        if damage is None:
            manager.play_splash_fx(session, target, client_delay,
                                   self.cast_sound,
                                   sound_radius=_CAST_SOUND_RADIUS)
            manager.queue_splash_hit(session, st, target, spell_obj,
                                     client_delay, hit_delay, tick=tick)
            return manager.continue_combat_if_autocast(session)

        manager.play_hit_fx(session, target, client_delay,
                            cast_sound=self.cast_sound,
                            hit_spot=self.impact,
                            hit_spot_height=SPOT_IMPACT_HEIGHT,
                            hit_sound=self.hit_sound,
                            sound_radius=_CAST_SOUND_RADIUS)
        manager.give_combat_xp(session, target, attack, damage)
        manager.queue_magic_hit(session, st, target, spell_obj, damage,
                                client_delay, hit_delay, tick=tick)
        return manager.continue_combat_if_autocast(session)

    def _is_staff(self, weapon):
        """OpenRune castStrikeAnim: obj isCategoryType(category.staff)."""
        if weapon is None:
            return False
        d = self.entity_defs.objs.get(weapon[0])
        return d is not None and d.raw.get("category") == _CATEGORY_STAFF


class ElementalSpellsPlugin(PluginScript):
    """SpellAttackMap equivalent: registers the 20 elemental attacks
    at plugin startup (OpenRune SpellAttackScript.registerAll flow)."""

    def startup(self, context, server):
        registry = getattr(server, "magic_spell_registry", None)
        repo = getattr(server, "spell_attack_repo", None)
        manager = getattr(server, "spell_attack_manager", None)
        if registry is None or repo is None or manager is None:
            logger.warning("elemental_spells: attack layer unavailable "
                           "(registry=%s repo=%s manager=%s) - skipping",
                           registry is not None, repo is not None,
                           manager is not None)
            return

        from api.combat.combat_scripts.spells_fx_data import (
            CAST_ANIM_BY_TIER, ELEMENTAL_SPELLS, SPELLBOOK_INTERFACE,
            tier_max_hit,
        )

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
            tier = data["tier"]
            repo.register(spell.obj, ElementalSpellAttack(
                manager=manager,
                entity_defs=server.entity_defs,
                staff_anim=staff_anim,
                unarmed_anim=unarmed_anim,
                launch=data["launch"],
                travel=data["travel"],
                impact=data["impact"],
                cast_sound=data["cast_synth"],
                hit_sound=data["hit_synth"],
                get_max_hit=(lambda lvl, _t=tier: tier_max_hit(_t, lvl)),
            ))
            count += 1
        logger.info("elemental_spells: %d spell attacks registered", count)
