"""
content/skills/magic/ancient_spells.py — the 16 Ancient Magicks combat spells +
the 3 standard-book holding spells (Bind / Snare / Entangle).

Follows the content/skills/magic/elemental_spells.py pattern: SpellAttack
implementations registered into the SpellAttackRegistry at plugin
startup by obj id (the spells themselves — levels, rune costs,
components, cast xp — are already loaded from the cache enum chain by
MagicSpellRegistry at boot; this file only supplies attack behavior).

Fx data verified against osrs-dumps (NOT the handoff table, which was
wrong in several places):
  - spotanim.sym: per-spell travel/impact ids. Ancients have NO caster
    spotanim (anim only). blood/shadow burst+barrage define NO travel
    graphic in the cache — the real client shows no projectile for
    those four; hit timing still uses the standard magic envelope.
  - seq.sym: 1978 zaros_casting (rush + blitz), 1979
    zaros_vertical_casting (burst + barrage), 710 human_castentangle
    (all three holding spells).
  - Sound ids from the OSRS wiki List_of_sound_IDs (Jagex-leaked
    config names): one shared cast sound per element (smoke_cast 183,
    shadow_cast 178, blood_cast 106, ice_cast 171) + per-tier impacts.

Mechanics (OSRS wiki, current behavior):
  - Smoke: poisons on a damaging hit (2 dmg rush/burst, 4 blitz/
    barrage). NPC poison infrastructure doesn't exist yet — STUBBED.
  - Shadow: lowers the target's Attack by 10% (rush/burst) or 15%
    (blitz/barrage) of its BASE level; does not stack — the drain only
    tops up to the base-minus-percent floor.
  - Blood: heals the caster 25% of damage dealt (summed across all
    AoE targets for burst/barrage).
  - Ice: freezes 8/16/24/32 ticks (rush/burst/blitz/barrage).
  - Burst/barrage hit every attackable NPC whose footprint overlaps
    the 3x3 area centred on the primary target (max 9 targets), each
    with an INDEPENDENT accuracy + damage roll — multiway areas only.
  - Bind/Snare/Entangle: hold 8/16/24 ticks AND deal up to 2/3/5
    damage on a successful hit (post-2015 behavior). Casting on an
    already-held (or immunity-window) target is refused before any
    runes are consumed: "Your target is already held by a magical
    force."
  - Re-hold rule for everything: freeze_npc() no-ops while the target
    is frozen or inside the 5-tick post-freeze immunity window.

Landing-time effects (on_land sitting): every on-hit effect in this
file fires via PendingHit.on_land when the hit LANDS
(apply_pending_hits), not at cast time — freeze/drain/heal start the
tick the impact graphic shows, use the APPLIED damage, and never fire
on fizzled hits (target died first). The older DWH/SGS/BGS spec
handlers still apply their effects at swing time; migrating them is a
one-line on_land= change each, left for a later sitting.
"""

__all__ = [
    "ANCIENT_SPELLS",
    "AncientSpellAttack",
    "AncientSpellsPlugin",
    "BIND_SPELLS",
    "BindSpellAttack",
    "BindSpellsPlugin",
]

import logging

from api.combat.attack_registry import SpellAttack
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import (
    _play_player_anim, _send_npc_spotanim, _send_player_spotanim,
    _synth_sound,
)
from api.player_output.ui_api import mes
from api.stats.stats import STAT_HITPOINTS, _send_stat
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.npc_world import (
    drain_npc_level, freeze_npc, is_npc_freeze_immune, is_npc_frozen,
    npc_effective_level,
)
from engine.game.proj_types import (
    PROJ_MAGIC_SPELL, SPOT_CAST_HEIGHT, SPOT_FAILEDSPELL_IMPACT,
    proj_end_time, proj_hit_delay,
)

logger = logging.getLogger("rsprox.combat")

# seq.sym — ancients share one anim pair across all 16 spells:
# single-target tiers (rush/blitz) hunch over, multi-target tiers
# (burst/barrage) raise both arms. No staff/unarmed variants.
SEQ_ZAROS_CASTING = 1978            # rush + blitz
SEQ_ZAROS_VERTICAL_CASTING = 1979   # burst + barrage
SEQ_HUMAN_CASTENTANGLE = 710        # bind/snare/entangle (all three)

_CAST_SOUND_RADIUS = 8      # same radius the elemental spells use
_IMPACT_HEIGHT = 0          # ancient + bind impacts engulf the target
                            # from ground level (ice block / vines),
                            # unlike elemental impacts at height 124
_SPLASH_HEIGHT = 124        # attack_manager._SPLASH_HEIGHT
_AOE_MAX_TARGETS = 9        # burst/barrage cap, primary included

# bind/snare/entangle share the caster graphic + projectile
# (spotanim.sym: 177 entangle_casting, 178 entangle_travel); only the
# impact differs per spell (181/180/179).
_BIND_CAST_SPOT = 177
_BIND_TRAVEL = 178

# ── Ancient Magicks data ───────────────────────────────────────────────
# obj      — spell dummy obj id (obj.sym; verified 4629-4651)
# max_hit  — base max hit (wiki, pre-modifier)
# aoe      — burst/barrage 3x3 (also selects the cast anim)
# travel   — projectile spotanim, or None (no projectile in the cache)
# impact   — target spotanim (rendered at height 0)
# cast/hit — synth ids (wiki config names; hit sound primary-only)
# effect   — ("freeze", ticks) / ("poison", dmg) / ("heal", pct) /
#            ("attack_drain", pct)
ANCIENT_SPELLS = {
    # ── Smoke (poison on damaging hit — STUB until npc poison) ─────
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

    # ── Shadow (non-stacking Attack drain; burst/barrage have no
    #    projectile in the cache) ───────────────────────────────────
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

    # ── Blood (heal 25% of damage dealt; burst/barrage have no
    #    projectile in the cache) ───────────────────────────────────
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

    # ── Ice (freeze on damaging hit) ───────────────────────────────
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

# ── Bind / Snare / Entangle data ───────────────────────────────────────
# Damage-dealing holds (post-2015: max 2/3/5). Freeze applies on ANY
# non-splash hit, damage 0 included. snare only has the combined
# "snare_all" sound (186) in the config names — played at cast, no
# separate impact sound.
BIND_SPELLS = {
    "20_bind":     {"obj": 3283, "max_hit": 2, "freeze_ticks": 8,
                    "impact": 181, "cast": 101, "hit": 99},
    "50_snare":    {"obj": 3300, "max_hit": 3, "freeze_ticks": 16,
                    "impact": 180, "cast": 186, "hit": None},
    "79_entangle": {"obj": 3322, "max_hit": 5, "freeze_ticks": 24,
                    "impact": 179, "cast": 151, "hit": 153},
}

MSG_ALREADY_HELD = "Your target is already held by a magical force."


def _proj_delays(session, target):
    """(client_delay, hit_delay) for the standard magic-spell
    projectile envelope WITHOUT sending a projectile — the same
    distance math as SpellAttackManager.spawn_projectile, used by the
    four projectile-less blood/shadow burst+barrage spells so their
    hits land on the same clock as the rest of the book."""
    size = target.size
    nx = min(max(session.cur_x, target.cur_x), target.cur_x + size - 1)
    nz = min(max(session.cur_z, target.cur_z), target.cur_z + size - 1)
    dist = max(abs(session.cur_x - nx), abs(session.cur_z - nz))
    client_delay = proj_end_time(PROJ_MAGIC_SPELL, dist)
    return client_delay, proj_hit_delay(client_delay)


class AncientSpellAttack(SpellAttack):
    """One Ancient Magicks spell's attack behavior. Same choreography
    as ElementalSpellAttack plus: no caster spotanim, optional
    projectile, 3x3 AoE with independent per-target rolls, and an
    on-hit effect (freeze / drain / heal / poison-stub)."""

    def cast_presentation(self, session, weapon):
        return (SEQ_ZAROS_VERTICAL_CASTING if self.aoe else SEQ_ZAROS_CASTING), self.cast_sound

    def __init__(self, manager, server, name, obj_id, max_hit, aoe,
                 travel, impact, cast_sound, hit_sound, effect,
                 effect_arg):
        self.manager = manager
        self.server = server
        self.name = name
        self.obj_id = obj_id
        self.max_hit = max_hit
        self.aoe = aoe
        self.travel = travel
        self.impact = impact
        self.cast_sound = cast_sound
        self.hit_sound = hit_sound
        self.effect = effect
        self.effect_arg = effect_arg

    def attack(self, session, target, attack, tick=0):
        return self._cast(session, target, attack, tick)

    def _cast(self, session, target, attack, tick):
        manager = self.manager
        st = session.combat

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            # Combat already stopped inside attempt_cast.
            return False

        cast_anim, _ = self.cast_presentation(session, attack.weapon)
        _play_player_anim(session, st, cast_anim, ANIM_PRIO_ATTACK)
        # No caster spotanim — verified: ancients show the anim only.
        if self.cast_sound is not None:
            _synth_sound(session, self.cast_sound)

        if self.travel is not None:
            client_delay, hit_delay = manager.spawn_projectile(
                session, target, self.travel)
        else:
            client_delay, hit_delay = _proj_delays(session, target)

        targets = [target]
        if self.aoe and self._in_multiway(session):
            targets += self._aoe_secondaries(target)

        spell_obj = attack.spell.obj
        total_damage = 0
        landed = 0
        for i, npc in enumerate(targets):
            primary = (i == 0)
            if manager.roll_splash(session, npc, attack, cast_result):
                self._splash_fx(session, npc, client_delay, primary)
                manager.queue_splash_hit(session, st, npc, spell_obj,
                                         client_delay, hit_delay,
                                         tick=tick)
                continue
            damage = manager.roll_max_hit(session, npc, attack,
                                          cast_result, self.max_hit)
            total_damage += damage
            landed += 1
            if self.impact is not None:
                _send_npc_spotanim(session, npc.slot_id, self.impact,
                                   height=_IMPACT_HEIGHT,
                                   delay=client_delay)
            if primary and self.hit_sound is not None:
                _synth_sound(session, self.hit_sound, delay=client_delay)
            manager.give_combat_xp(session, npc, attack, damage)
            manager.queue_magic_hit(session, st, npc, spell_obj, damage,
                                    client_delay, hit_delay, tick=tick,
                                    on_land=self._on_land)

        if len(targets) > 1:
            logger.info(f"[{session.username}] {self.name}: "
                        f"{landed}/{len(targets)} AoE targets hit "
                        f"({total_damage} total)")

        return manager.continue_combat_if_autocast(session)

    # -- AoE -----------------------------------------------------------
    @staticmethod
    def _in_multiway(session):
        # Burst/barrage only spread in multiway — single-way areas hit
        # the primary target only (real single-combat rule).
        from api.areas.multiway import in_multiway
        return in_multiway(session)

    def _aoe_secondaries(self, target):
        """Attackable NPCs whose footprint overlaps the 3x3 centred on
        the primary target's SW tile, primary excluded, capped so the
        whole cast hits at most _AOE_MAX_TARGETS."""
        world = self.server.npc_world
        npc_combat = self.manager.npc_combat
        tx, tz = target.cur_x, target.cur_z
        out = []
        # distance=5 over-fetches so large NPCs whose SW tile sits
        # outside the 3x3 still get the footprint-overlap test.
        for npc in world.npcs_in_range(tx, tz, target.level, distance=5):
            if npc.slot_id == target.slot_id or npc.dead:
                continue
            if npc_combat.get(npc.type_id) is None:
                continue            # not attackable — no combat defs
            if (npc.cur_x <= tx + 1
                    and npc.cur_x + npc.size - 1 >= tx - 1
                    and npc.cur_z <= tz + 1
                    and npc.cur_z + npc.size - 1 >= tz - 1):
                out.append(npc)
            if len(out) >= _AOE_MAX_TARGETS - 1:
                break
        return out

    # -- fx ------------------------------------------------------------
    def _splash_fx(self, session, npc, client_delay, primary):
        if primary:
            # spellfail spotanim + sound (cast sound already played)
            self.manager.play_splash_fx(session, npc, client_delay,
                                        cast_sound=None,
                                        sound_radius=_CAST_SOUND_RADIUS)
        else:
            # secondaries: splash graphic only — no per-target sound
            _send_npc_spotanim(session, npc.slot_id,
                               SPOT_FAILEDSPELL_IMPACT,
                               height=_SPLASH_HEIGHT, delay=client_delay)

    # -- landing-time on-hit effects -----------------------------------
    def _on_land(self, session, st, npc, damage, tick):
        """PendingHit.on_land — fired by apply_pending_hits when the
        hit lands, with the APPLIED damage. Fizzled hits (target died
        first) never reach here. Blood heals per landed hit (25% of
        each hit, floored — per-hitsplat healing, so an AoE cast heals
        as each target's hit arrives)."""
        if damage <= 0:
            return
        if self.effect == "heal":
            self._heal(session, damage)
        elif self.effect == "freeze":
            if freeze_npc(npc, self.effect_arg, tick):
                logger.info(f"[{session.username}] {self.name}: froze "
                            f"{npc.name} until tick {npc.frozen_until}")
        elif self.effect == "attack_drain":
            defs = self.manager.npc_combat.get(npc.type_id)
            base = getattr(defs, "attack")
            floor_lvl = base - base * self.effect_arg // 100
            current = npc_effective_level(npc, defs, "attack")
            if current > floor_lvl:
                # Non-stacking: only ever drains down to the
                # base-minus-percent floor (wiki: shadow spells don't
                # stack until the stat restores).
                drain_npc_level(npc, defs, "attack",
                                current - floor_lvl)
                logger.info(f"[{session.username}] {self.name}: "
                            f"{npc.name} attack {current} -> "
                            f"{floor_lvl}")
        elif self.effect == "poison":
            # NPC poison infrastructure doesn't exist yet (only
            # NPC→player poison in player_poison.py). Stub per the
            # handoff — lands with the npc-poison sitting.
            logger.debug(f"ancient_spells: smoke poison stub "
                         f"({self.effect_arg} dmg, npc {npc.slot_id})")

    def _heal(self, session, damage):
        heal = damage * self.effect_arg // 100
        if heal <= 0:
            return
        new_hp = min(session.max_hp, session.hp + heal)
        if new_hp > session.hp:
            session.hp = new_hp
            _, centi = session.stats[STAT_HITPOINTS]
            _send_stat(session, STAT_HITPOINTS, session.hp, centi // 100)
            logger.info(f"[{session.username}] {self.name}: healed to "
                        f"{session.hp} (dmg={damage})")


class BindSpellAttack(SpellAttack):
    """Bind / Snare / Entangle: freeze on any non-splash hit + a small
    independent damage roll (max 2/3/5). Refuses to cast (runes kept)
    on a target that's held or inside the immunity window."""

    def cast_presentation(self, session, weapon):
        return SEQ_HUMAN_CASTENTANGLE, self.cast_sound

    def __init__(self, manager, name, obj_id, max_hit, freeze_ticks,
                 impact, cast_sound, hit_sound):
        self.manager = manager
        self.name = name
        self.obj_id = obj_id
        self.max_hit = max_hit
        self.freeze_ticks = freeze_ticks
        self.impact = impact
        self.cast_sound = cast_sound
        self.hit_sound = hit_sound

    def attack(self, session, target, attack, tick=0):
        return self._cast(session, target, attack, tick)

    def _cast(self, session, target, attack, tick):
        manager = self.manager
        st = session.combat

        # Pre-cast refusal — the wiki-documented behavior: no runes
        # consumed, no xp, cast doesn't happen.
        if is_npc_frozen(target, tick) \
                or is_npc_freeze_immune(target, tick):
            mes(session, MSG_ALREADY_HELD)
            manager.stop_combat(session)
            return False

        cast_result = manager.attempt_cast(session, attack, target, tick)
        if cast_result.is_failure:
            return False

        _play_player_anim(session, st, SEQ_HUMAN_CASTENTANGLE,
                          ANIM_PRIO_ATTACK)
        _send_player_spotanim(session, _BIND_CAST_SPOT,
                              height=SPOT_CAST_HEIGHT, delay=0)

        client_delay, hit_delay = manager.spawn_projectile(
            session, target, _BIND_TRAVEL)
        spell_obj = attack.spell.obj

        if manager.roll_splash(session, target, attack, cast_result):
            manager.play_splash_fx(session, target, client_delay,
                                   self.cast_sound,
                                   sound_radius=_CAST_SOUND_RADIUS)
            manager.queue_splash_hit(session, st, target, spell_obj,
                                     client_delay, hit_delay, tick=tick)
            return manager.continue_combat_if_autocast(session)

        # Hold on ANY successful (non-splash) hit — the damage roll
        # is independent and may be 0 without cancelling the hold. The
        # hold applies when the hit LANDS (_hold_on_land), so the
        # vines appear the same tick the target stops.
        damage = manager.roll_max_hit(session, target, attack,
                                      cast_result, self.max_hit)
        manager.play_hit_fx(session, target, client_delay,
                            cast_sound=self.cast_sound,
                            hit_spot=self.impact,
                            hit_spot_height=_IMPACT_HEIGHT,
                            hit_sound=self.hit_sound,
                            sound_radius=_CAST_SOUND_RADIUS)
        manager.give_combat_xp(session, target, attack, damage)
        manager.queue_magic_hit(session, st, target, spell_obj, damage,
                                client_delay, hit_delay, tick=tick,
                                on_land=self._hold_on_land)
        return manager.continue_combat_if_autocast(session)

    def _hold_on_land(self, session, st, npc, damage, tick):
        """PendingHit.on_land — unlike the ice spells, the hold
        applies on ANY landed non-splash hit, damage 0 included."""
        if freeze_npc(npc, self.freeze_ticks, tick):
            logger.info(f"[{session.username}] {self.name}: held "
                        f"{npc.name} until tick {npc.frozen_until}")


class AncientSpellsPlugin(PluginScript):
    """Registers the 16 Ancient Magicks attacks at plugin startup
    (auto-discovered by load_plugins — no game_server.py wiring)."""

    def startup(self, context, server):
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
                server=server,
                name=name,
                obj_id=spell.obj,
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


class BindSpellsPlugin(PluginScript):
    """Registers Bind / Snare / Entangle at plugin startup."""

    def startup(self, context, server):
        registry = getattr(server, "magic_spell_registry", None)
        repo = getattr(server, "spell_attack_repo", None)
        manager = getattr(server, "spell_attack_manager", None)
        if registry is None or repo is None or manager is None:
            logger.warning("bind_spells: attack layer unavailable "
                           "(registry=%s repo=%s manager=%s) — skipping",
                           registry is not None, repo is not None,
                           manager is not None)
            return

        count = 0
        for name, data in BIND_SPELLS.items():
            spell = registry.get_obj_spell(data["obj"])
            if spell is None:
                logger.warning("bind_spells: obj %d (%s) not in the "
                               "spell registry — skipping",
                               data["obj"], name)
                continue
            repo.register(spell.obj, BindSpellAttack(
                manager=manager,
                name=name,
                obj_id=spell.obj,
                max_hit=data["max_hit"],
                freeze_ticks=data["freeze_ticks"],
                impact=data["impact"],
                cast_sound=data["cast"],
                hit_sound=data["hit"],
            ))
            count += 1
        logger.info("bind_spells: %d holding spell attacks registered",
                    count)
