"""
content/powered_staves.py — Tumeken's shadow attack behavior (Phase 5g
of magic port).

Mirrors OpenRune content/other/special-weapons/.../magic/
TumekensShadowWeapons.kt: a WeaponMap registering two MagicWeapon
impls into the WeaponRepository — the charged staff's cast pipeline
and the uncharged variant's terminate-with-message. combat_pvn.
attack_magic_staff already sets the rate-4 staff delay and dispatches
here; Tumeken re-sets the delay to its special rate of 5 exactly as
the Kotlin does.

Grounded ids (rsmod .data/symbols, cross-checked against osrs-dumps
where the tables overlap):
  objs   tumekens_shadow=27275, tumekens_shadow_uncharged=27277
  seq    toa_sot_cast_b=9493
  spotanims  tumekens_shadow_casting=2125, _travel=2126, _impact=2127
             (rsmod spotanim.sym; numbering verified against the
             live-confirmed alch ids 112/113 in the same table)
  synths toa_shadow_weapon_cast_fire_01=6410,
         contact_darkness_impact=1460
  projanim.tumekens_shadow (OpenRune projectiles.toml, server-only):
    startHeight=250 endHeight=124 delay=56 angle=32
    lengthAdjustment=16 progress=40 stepMultiplier=10
  varobj tumeken_charges (varobjbit.toml): bits 0-14

Adaptation notes: no ProtectedAccess coroutines; the R6 return
convention applies (False stops the attack_loop — OpenRune's
stopCombat + `return true` pairs collapse to stop + return False,
same as elemental_spells.py). PvP attack overload deferred with the
rest of the PvP layer.
"""

__all__ = ["TumekensShadowWeaponsPlugin"]

import logging

from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import _play_player_anim, _send_player_spotanim
from api.stats.stats import STAT_MAGIC
from engine.events.event_bus import PluginScript
from api.combat.attack_registry import MagicWeapon

logger = logging.getLogger("rsprox.combat")

TUMEKENS_SHADOW = 27275
TUMEKENS_SHADOW_UNCHARGED = 27277
VAROBJ_TUMEKEN_CHARGES = "tumeken_charges"

_CAST_ANIM = 9493            # seq.toa_sot_cast_b
_CAST_SPOT = 2125            # spotanim.tumekens_shadow_casting
_TRAVEL_SPOT = 2126          # spotanim.tumekens_shadow_travel
_IMPACT_SPOT = 2127          # spotanim.tumekens_shadow_impact
_CAST_SOUND = 6410           # synth.toa_shadow_weapon_cast_fire_01
_HIT_SOUND = 1460            # synth.contact_darkness_impact
_SOUND_RADIUS = 10
_IMPACT_HEIGHT = 124
_ATTACK_RATE = 5             # Tumeken special rate (standard staves: 4)

# projanim.tumekens_shadow as a combat_core proj 7-tuple:
# (start_h, end_h, delay, angle, length_adj, progress, step_mult)
PROJ_TUMEKENS_SHADOW = (250, 124, 56, 32, 16, 40, 10)

_MSG_NO_CHARGES = ("Tumeken's Shadow has no charges! You need to "
                   "charge it with soul runes and chaos runes.")
_MSG_RAN_OUT = "Tumeken's shadow has run out of charges."


def _tumeken_max_hit(magic_lvl):
    """TumekensShadowWeapons.getMaxHit: (magicLvl / 3) + 1."""
    return magic_lvl // 3 + 1


class TumekensShadow(MagicWeapon):
    def __init__(self, manager, charges):
        self.manager = manager
        self.charges = charges

    def attack(self, session, target, attack, tick=0):
        manager = self.manager
        st = session.combat

        charge_result = self.charges.attempt_detract_weapon(
            session, VAROBJ_TUMEKEN_CHARGES)
        if charge_result.is_failure:
            manager.stop_combat(session)
            return False

        # Tumeken's Shadow has an attack rate of 5, unlike standard
        # powered staves which typically have a rate of 4.
        manager.set_next_attack_delay(st, tick, _ATTACK_RATE)

        _play_player_anim(session, st, _CAST_ANIM, ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, _CAST_SPOT)

        client_delay, hit_delay = manager.spawn_projectile(
            session, target, _TRAVEL_SPOT, proj=PROJ_TUMEKENS_SHADOW)

        if manager.roll_staff_splash(session, target, attack.style):
            manager.play_splash_fx(session, target, client_delay,
                                   _CAST_SOUND,
                                   sound_radius=_SOUND_RADIUS)
            manager.queue_splash_hit(session, st, target, client_delay,
                                     hit_delay, tick=tick)
        else:
            base_max_hit = _tumeken_max_hit(session.stats[STAT_MAGIC][0])
            damage = manager.roll_staff_max_hit(session, target,
                                                base_max_hit)
            manager.play_hit_fx(session, target, client_delay,
                                cast_sound=_CAST_SOUND,
                                sound_radius=_SOUND_RADIUS,
                                hit_spot=_IMPACT_SPOT,
                                hit_spot_height=_IMPACT_HEIGHT,
                                hit_sound=_HIT_SOUND)
            manager.give_combat_xp(session, target, attack, damage)
            manager.queue_magic_hit(session, st, target, damage,
                                    client_delay, hit_delay, tick=tick)

        if charge_result.fully_uncharged:
            manager.stop_combat(session)
            self._mes(session, _MSG_RAN_OUT)
            return False
        return manager.continue_combat(session)

    @staticmethod
    def _mes(session, text):
        from api.player_output.ui_api import mes
        mes(session, text)


class UnchargedTumekensShadow(MagicWeapon):
    def __init__(self, manager):
        self.manager = manager

    def attack(self, session, target, attack, tick=0):
        from api.player_output.ui_api import mes
        mes(session, _MSG_NO_CHARGES)
        self.manager.stop_combat(session)
        return False


class TumekensShadowWeaponsPlugin(PluginScript):
    """WeaponMap.register equivalent."""

    def startup(self, bus, server):
        repo = getattr(server, "weapon_repo", None)
        manager = getattr(server, "weapon_attack_manager", None)
        charges = getattr(server, "combat_charges", None)
        if None in (repo, manager, charges):
            logger.warning("powered_staves: weapon layer / charge "
                           "service unavailable — skipping")
            return
        repo.register(TUMEKENS_SHADOW_UNCHARGED,
                      UnchargedTumekensShadow(manager))
        repo.register(TUMEKENS_SHADOW,
                      TumekensShadow(manager, charges))
        logger.info("powered_staves: Tumeken's shadow registered "
                    "(charged + uncharged)")
