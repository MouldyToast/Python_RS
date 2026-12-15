"""
attack_manager.py — the toolkit spell and weapon attack
implementations call into (Merge 4 of the combat file consolidation;
formerly api/combat/combat_manager/spell_attack_manager.py +
api/weapons/weapon_attack_manager.py, Phases 4b/4d of the magic port).

SpellAttackManager mirrors OpenRune api/spells/attack/
SpellAttackManager.kt plus the magic-relevant PlayerAttackManager
methods it delegates to (queueMagicHit / queueSplashHit /
playMagicHitFx / playMagicSplashFx / spawnProjectile / giveCombatXp
Spell variant / continueCombatIfAutocast). Since rsprox-py has no
separate PlayerAttackManager, those helpers are implemented here
directly on combat_core primitives (PendingHit queue,
spotanim/synth/proj senders, XP helpers) — the manager surface is what
plugins call in OpenRune, so ports of SpellAttackMap content stay
mechanical.

WeaponAttackManager mirrors the magic-relevant surface of OpenRune
api/weapons/WeaponAttackManager.kt: rollStaffSplash / rollStaffAccuracy
/ rollStaffMaxHit / calculateStaffMaxHit / queueMagicHit /
queueSplashHit / playMagicHitFx / playSplashFx / spawnProjectile /
setNextAttackDelay / continueCombat / stopCombat / giveCombatXp (Staff
variant). Melee/Ranged wrappers land when special weapons need them.
Its hit queueing and fx delegate to SpellAttackManager's
implementations — in OpenRune both managers delegate to the same
PlayerAttackManager methods, so sharing one implementation preserves
parity.

Phase 6: the accuracy/max-hit entry points delegate to the
PvNMagicAccuracy/PvNMagicMaxHit formula services (constructed at boot,
injected via the constructors) — full attribute collection, sunfire
min-hit, spellbook modifiers, MagicAttackStyle bonus, staff attribute
collection, and the Tumeken damage multiplier included. When the
services are unavailable (accuracy/max_hit None) the pre-Phase-6
INTERIM rolls remain as the fallback (player_magic_attack_roll /
npc_magic_defence_roll / hit_chance).

Notable OpenRune quirk preserved: rollStaffMaxHit rolls 1..maxHit —
powered staves never roll a 0 on a successful accuracy roll (unlike
spells, which roll 0..max).

PvN only: `target` is an NPC. Player-target overloads land with PvP.

Attached to server.spell_attack_manager / server.weapon_attack_manager
during boot.
"""

__all__ = [
    "MAGIC_SPELL_ATTACK_RATE",
    "MAGIC_STAFF_ATTACK_RATE",
    "SpellAttackManager",
    "WeaponAttackManager",
]

import logging
import random

from api.combat.combat_commons import (
    ANIM_PRIO_DEFEND, HitType, PendingHit, SYNTH_SPELLFAIL,
    VARBIT_AUTOCAST_SET, cancel,
)
from api.player_output.output import (
    _play_npc_anim, _send_npc_spotanim, _broadcast_proj_anim, _synth_sound,
)
from api.stats.stats import (
    STAT_MAGIC, _add_xp, add_magic_defensive_xp, add_magic_xp,
)
from engine.game.proj_types import (
    ProjAnim,
    PROJ_MAGIC_SPELL, SPOT_FAILEDSPELL_IMPACT, SPOT_IMPACT_HEIGHT,
)
from api.combat.combat_formulas.combat_formulas import (
    hit_chance, npc_magic_defence_roll, player_magic_attack_roll,
)
from engine.game.proj_types import proj_end_time, proj_hit_delay

logger = logging.getLogger("rsprox.combat")

# OpenRune constants.combat_spell_attackrate
MAGIC_SPELL_ATTACK_RATE = 5

# OpenRune constants.combat_staff_attackrate
MAGIC_STAFF_ATTACK_RATE = 4

_SPLASH_HEIGHT = 124  # OpenRune playMagicSplashFx spotanim height


# ===========================================================================
# Spell attack manager (formerly combat_manager/spell_attack_manager.py)
# ===========================================================================

class SpellAttackManager:
    def __init__(self, rune_manager, equipment, npc_combat,
                 accuracy=None, max_hit=None):
        self.runes = rune_manager
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.accuracy = accuracy    # PvNMagicAccuracy (None = INTERIM)
        self.max_hit = max_hit      # PvNMagicMaxHit (None = INTERIM)

    # -- casting (OpenRune attemptCast / giveCastXp) -----------------------
    def attempt_cast(self, session, attack, target=None, tick=0):
        """Check and CONSUME requirements for attack.spell via
        MagicRuneManager.attempt_cast. On failure combat is stopped
        (mirroring OpenRune); on success the cast xp is granted.
        Damage xp is separate — call give_combat_xp."""
        cast_result = self.runes.attempt_cast(session, attack.spell)
        if cast_result.is_failure:
            self.stop_combat(session)
            return cast_result
        if target is not None:
            from api.combat.combat_weapon.special_attack_registry import equipped_effects
            cast = equipped_effects(self.equipment, session).spell_cast
            if cast:
                cast(session, target, tick)
        self.give_cast_xp(session, attack)
        return cast_result

    @staticmethod
    def give_cast_xp(session, attack):
        _add_xp(session, STAT_MAGIC, int(round(attack.spell.cast_xp * 100)))

    # -- combat flow --------------------------------------------------------
    @staticmethod
    def continue_combat_if_autocast(session):
        """R6 continue/stop value for the swing loop: True (continue)
        when autocasting, else False (stop). Mirrors OpenRune's
        continueCombatIfAutocast, adapted to attack_loop's convention
        of driving re-engagement from the swing return value."""
        return session.varps.get_varbit(VARBIT_AUTOCAST_SET) == 1

    @staticmethod
    def stop_combat(session):
        cancel(session)

    # -- xp (PlayerAttackManager.giveCombatXp Spell variant) -----------------
    @staticmethod
    def give_combat_xp(session, target, attack, damage):
        """Magic 2x (or 1.33x magic + 1x defence when defensive) and
        1.33x hitpoints per damage, capped to the target's remaining
        hp. add_magic_xp/add_magic_defensive_xp implement those
        multipliers (including the hitpoints share)."""
        capped = min(damage, target.hp)
        if attack.defensive:
            add_magic_defensive_xp(session, capped)
        else:
            add_magic_xp(session, capped)

    # -- accuracy / max hit (Phase 6 services, INTERIM fallback) --------------
    @staticmethod
    def _used_sunfire(cast_result):
        """AccuracyFormulae sunfireRune flag: consumedRune() &&
        usedSunfire (only Success.Consumed carries the flag)."""
        return (cast_result.consumed_rune
                and getattr(cast_result, "used_sunfire", False))

    def roll_spell_accuracy(self, session, target, attack, cast_result):
        """True if the spell lands (PvNMagicAccuracy.rollSpellAccuracy
        via AccuracyFormulae); INTERIM roll when the service is
        unavailable."""
        if self.accuracy is not None:
            return self.accuracy.roll_spell_accuracy(
                session, target, attack.spell.obj, attack.spell.spellbook,
                self._used_sunfire(cast_result))
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_ATTACK_MAGIC, worn_bonuses,
        )
        bonuses = worn_bonuses(self.equipment, session)
        atk_roll = player_magic_attack_roll(
            session.stats[STAT_MAGIC][0], bonuses[PARAM_ATTACK_MAGIC])
        defs = self.npc_combat.get(target.type_id)
        def_roll = npc_magic_defence_roll(defs, target)
        return random.random() < hit_chance(atk_roll, def_roll)

    def roll_splash(self, session, target, attack, cast_result):
        """Inverse of roll_spell_accuracy (OpenRune rollSplash)."""
        return not self.roll_spell_accuracy(session, target, attack,
                                            cast_result)

    def calculate_max_hit(self, session, target, attack, cast_result,
                          base_max_hit,
                          attack_rate=MAGIC_SPELL_ATTACK_RATE):
        """(min_hit, max_hit) range (PvNMagicMaxHit.getSpellMaxHit —
        full modifier chain incl. sunfire min-hit); 0..base_max_hit
        when the service is unavailable."""
        if self.max_hit is not None:
            return self.max_hit.get_spell_max_hit(
                session, target, attack.spell.obj, attack.spell.spellbook,
                base_max_hit, attack_rate, self._used_sunfire(cast_result))
        return (0, base_max_hit)

    def roll_max_hit(self, session, target, attack, cast_result,
                     base_max_hit,
                     attack_rate=MAGIC_SPELL_ATTACK_RATE):
        lo, hi = self.calculate_max_hit(session, target, attack,
                                        cast_result, base_max_hit,
                                        attack_rate)
        return random.randint(lo, hi)

    # -- projectile (PlayerAttackManager.spawnProjectile) --------------------
    @staticmethod
    def spawn_projectile(session, target, travel_spot,
                         proj=PROJ_MAGIC_SPELL):
        """Launch the spell projectile at `target`, returning
        (client_delay, hit_delay): client_delay is the projectile
        flight end time in client cycles (20ms), hit_delay the server
        cycle the hit should land (OpenRune 1 + clientDelay/30)."""
        size = target.size
        nx = min(max(session.cur_x, target.cur_x), target.cur_x + size - 1)
        nz = min(max(session.cur_z, target.cur_z), target.cur_z + size - 1)
        dist = max(abs(session.cur_x - nx), abs(session.cur_z - nz))
        client_delay = proj_end_time(proj, dist)
        hit_delay = proj_hit_delay(client_delay)
        projectile = ProjAnim.from_type(
            proj,
            spotanim=travel_spot,
            end_time=client_delay,
            source_index=-(session.player_index + 1),
            target_index=target.index + 1,
            start_coord=(target.level, session.cur_x, session.cur_z),
            end_coord=(target.level, target.cur_x, target.cur_z),
        )
        _broadcast_proj_anim(session, projectile)
        return client_delay, hit_delay

    # -- hit queueing (PlayerAttackManager.queueMagicHit/queueSplashHit) -----
    def queue_magic_hit(self, session, st, target, spell_obj, damage,
                        client_delay, hit_delay=None,
                        retaliation_delay=None, tick=0, on_land=None,
                        *, target_life=None, splash=False, defend_on_impact=False):
        """Queue a NON-SPLASH magic hit + retaliation + defend anim.
        Retaliation is queued alongside the hit (OpenRune queues it
        before the hit for death-mechanic ordering). `on_land` is the
        optional PendingHit landing-time effect callback — see
        apply_pending_hits."""
        if hit_delay is None:
            hit_delay = 1 + (client_delay // 30)
        if retaliation_delay is None:
            retaliation_delay = hit_delay
        target.retaliate_queue.append(
            (session.player_index, tick + retaliation_delay))
        st.engaged_npcs.add(target.index)
        st.pending_hits.append(PendingHit(
            target_index=target.index, damage=damage, delay=hit_delay,
            hit_type=HitType.MAGIC, source_index=session.player_index,
            on_land=on_land, target_life=target_life, splash=splash, defend_on_impact=defend_on_impact))
        target.aggressive_player = session.player_index
        target.last_combat = max(target.last_combat, tick)
        if not defend_on_impact:
            defs = self.npc_combat.get(target.type_id)
            _play_npc_anim(st, target, defs.block_anim, ANIM_PRIO_DEFEND, delay=client_delay)
        return hit_delay

    def queue_splash_hit(self, session, st, target, spell_obj,
                         client_delay, hit_delay=None, tick=0):
        """Queue a 0-damage splash hit. Retaliation after 1 cycle — a
        quirk of how splashing works (OpenRune queueSplashHit)."""
        return self.queue_magic_hit(
            session, st, target, spell_obj, damage=0,
            client_delay=client_delay, hit_delay=hit_delay,
            retaliation_delay=1, tick=tick)

    # -- fx (PlayerAttackManager.playMagicHitFx/playMagicSplashFx) -----------
    @staticmethod
    def play_hit_fx(session, target, client_delay, cast_sound,
                    hit_spot, hit_spot_height, hit_sound,
                    sound_radius=10):
        """Non-splash fx: cast sound immediately, hit spotanim + hit
        sound on the target at client_delay."""
        if cast_sound is not None:
            _synth_sound(session, cast_sound)
        if hit_spot is not None:
            _send_npc_spotanim(session, target.index, hit_spot,
                               height=hit_spot_height, delay=client_delay)
        if hit_sound is not None:
            _synth_sound(session, hit_sound, delay=client_delay)

    @staticmethod
    def play_splash_fx(session, target, client_delay, cast_sound,
                       sound_radius=10):
        """Splash fx: cast sound immediately, failedspell_impact
        spotanim (height 124) + spellfail sound at client_delay."""
        if cast_sound is not None:
            _synth_sound(session, cast_sound)
        _send_npc_spotanim(session, target.index, SPOT_FAILEDSPELL_IMPACT,
                           height=_SPLASH_HEIGHT, delay=client_delay)
        _synth_sound(session, SYNTH_SPELLFAIL, delay=client_delay)


# ===========================================================================
# Weapon attack manager (formerly api/weapons/weapon_attack_manager.py)
# ===========================================================================

class WeaponAttackManager:
    def __init__(self, equipment, npc_combat, spell_attack_manager=None,
                 accuracy=None, max_hit=None):
        self.equipment = equipment
        self.npc_combat = npc_combat
        self.accuracy = accuracy    # PvNMagicAccuracy (None = INTERIM)
        self.max_hit = max_hit      # PvNMagicMaxHit (None = INTERIM)
        # Shared hit/fx/projectile implementation (see module docstring)
        self._sam = spell_attack_manager or SpellAttackManager(
            rune_manager=None, equipment=equipment, npc_combat=npc_combat)

    # -- combat flow ----------------------------------------------------------
    @staticmethod
    def set_next_attack_delay(st, tick, cycles):
        st.action_delay = tick + cycles

    @staticmethod
    def continue_combat(session):
        """R6 continue value for the swing loop."""
        return True

    @staticmethod
    def stop_combat(session):
        cancel(session)

    # -- xp (PlayerAttackManager.giveCombatXp Staff variant) -------------------
    @staticmethod
    def give_combat_xp(session, target, attack, damage):
        """Staff xp: magic 2.0x + hitpoints 1.33x, capped to target hp
        (never defensive — powered staves have no defensive autocast)."""
        from api.stats.stats import add_magic_xp
        capped = min(damage, target.hp)
        add_magic_xp(session, capped)

    # -- accuracy / max hit (Phase 6 services, INTERIM fallback) ---------------
    def roll_staff_accuracy(self, session, target, attack_style=None,
                            multiplier=1.0, *, final_multiplier=1.0):
        """PvNMagicAccuracy.rollStaffAccuracy (attack_style =
        CombatAttack.Staff.style, multiplier = specialMultiplier);
        INTERIM roll when the service is unavailable."""
        if self.accuracy is not None:
            return self.accuracy.roll_staff_accuracy(
                session, target, attack_style, multiplier, final_multiplier)
        from api.combat.combat_weapon.combat_equipment import (
            PARAM_ATTACK_MAGIC, worn_bonuses,
        )
        bonuses = worn_bonuses(self.equipment, session)
        atk_roll = int(player_magic_attack_roll(
            session.stats[STAT_MAGIC][0],
            bonuses[PARAM_ATTACK_MAGIC]) * multiplier)
        atk_roll = int(atk_roll * final_multiplier)
        defs = self.npc_combat.get(target.type_id)
        def_roll = npc_magic_defence_roll(defs, target)
        return random.random() < hit_chance(atk_roll, def_roll)

    def roll_staff_splash(self, session, target, attack_style=None,
                          multiplier=1.0):
        return not self.roll_staff_accuracy(session, target, attack_style,
                                            multiplier)

    def calculate_staff_max_hit(self, session, target, base_max_hit,
                                multiplier=1.0):
        """PvNMagicMaxHit.getStaffMaxHit modifier chain (magic damage
        bonus, Tumeken x3/x4, salve/avarice/black mask);
        base_max_hit * multiplier when the service is unavailable."""
        if self.max_hit is not None:
            return self.max_hit.get_staff_max_hit(
                session, target, base_max_hit, multiplier)
        return int(base_max_hit * multiplier)

    def roll_staff_max_hit(self, session, target, base_max_hit,
                           multiplier=1.0):
        max_hit = self.calculate_staff_max_hit(session, target,
                                               base_max_hit, multiplier)
        return random.randint(1, max(1, max_hit))

    # -- shared hit / fx / projectile (delegate to SpellAttackManager) ---------
    def spawn_projectile(self, session, target, travel_spot, proj=None):
        from engine.game.proj_types import PROJ_MAGIC_SPELL
        return self._sam.spawn_projectile(
            session, target, travel_spot,
            proj if proj is not None else PROJ_MAGIC_SPELL)

    def queue_magic_hit(self, session, st, target, damage, client_delay,
                        hit_delay=None, tick=0, *, on_land=None, target_life=None, splash=False,
                        defend_on_impact=False):
        return self._sam.queue_magic_hit(
            session, st, target, spell_obj=None, damage=damage,
            client_delay=client_delay, hit_delay=hit_delay, tick=tick, on_land=on_land,
            target_life=target_life, splash=splash, defend_on_impact=defend_on_impact)

    def queue_splash_hit(self, session, st, target, client_delay,
                         hit_delay=None, tick=0):
        return self._sam.queue_splash_hit(
            session, st, target, spell_obj=None,
            client_delay=client_delay, hit_delay=hit_delay, tick=tick)

    def play_hit_fx(self, session, target, client_delay, cast_sound,
                    hit_spot, hit_spot_height, hit_sound,
                    sound_radius=10):
        self._sam.play_hit_fx(session, target, client_delay, cast_sound,
                              hit_spot, hit_spot_height, hit_sound,
                              sound_radius)

    def play_splash_fx(self, session, target, client_delay, cast_sound,
                       sound_radius=10):
        self._sam.play_splash_fx(session, target, client_delay,
                                 cast_sound, sound_radius)
