# content/bosses/jad/spec.py — TzTok-Jad (Fight Cave wave 63 boss).
# Sources: OSRS Wiki (max hits, attack rate, mechanics),
# osrs-dumps rev 239 (NPC ID, seq.sym anim IDs, npc.sym),
# Rune-Server Elvarg thread + community (spotanim IDs 448/451).
#
# RSCM names verified at rev 239:
#   npc.tzhaar_fightcave_swarm_boss = 3127 (npc.sym)
#   seq.lordmagmus_attack = 2655 (melee bite)
#   seq.lordmagmus_fire   = 2656 (magic fireball)
#   seq.lordmagmus_smash  = 2652 (ranged leg-slam → boulder)
#   spotanim 448 = magic fireball projectile (no sym name at rev 239)
#   spotanim 451 = ranged boulder projectile  (no sym name at rev 239)
#
# Attack speed: 8 ticks.
# Max hits: melee 97, magic 97, ranged 97 (all three identical —
#   server uses getRandomMaxHit(this, 97, ...) for every style).
#
# Mechanics:
#   - At distance: 50/50 magic or ranged.
#   - Adjacent: 1/3 each melee, magic, ranged.
#   - Yt-HurKot healers spawn at < 125 HP (half max, via >> 1).
#
# Sound IDs (from TzTokJad.java static fields):
#   meleeAttackSound  = 408
#   mageAttackSound   = 162
#   rangedAttackSound = 163  (defined but UNUSED — ranged plays 408)
#   mageLandSound     = 163  (impact sound for both magic and ranged)
#
# NOTE: the ranged attack reuses meleeAttackSound (408) for the stomp,
# NOT rangedAttackSound. This matches the server source exactly.

"""TzTok-Jad — hand-written boss spec."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.effect import Delay, Hit, Projectile, Sound, Spotanim

npc_ids = [3127]                # npc.tzhaar_fightcave_swarm_boss

spec = boss(
    "npc.tzhaar_fightcave_swarm_boss",
    stats=dict(attack_rate=8, aggression_radius=15),
    abilities={
        # Melee: Jad bites the player — instant, adjacent only.
        # Server: setAnimation(2655), playSound(408),
        #         delayHit(0, ..., 97, STAB)
        "melee": ability(
            anim="seq.lordmagmus_attack",
            sound=Sound(408),
            hit=Hit(Roll(0, 97), "melee"),
        ),
        # Magic: Jad rears up, launches a fireball (the mage-pray tell).
        # Server fires THREE projectiles simultaneously (448/449/450)
        # with staggered delays (80/85/90) creating a trailing visual.
        # Hit lands at projectile travel time.
        #
        # Server projectile constructor params:
        #   (id, startH, endH, delay, duration, curve, startDist, groupWidth)
        #   HEAD:  Projectile(448, 140, 20, 80, 5, 50, 0, 0)
        #   BODY:  Projectile(449, 140, 20, 85, 5, 50, 0, 0)
        #   TRAIL: Projectile(450, 140, 20, 90, 5, 50, 0, 0)
        #
        # On arrival: GFX 157 (height 96) on target, sound 163.
        # Sound 162 plays on cast with a 20-unit delay.
        #
        # TODO: DSL may need extension to fire 3 projectiles per
        # ability — for now only the head (448) carries the hit.
        # Add Projectile(449, ...) and Projectile(450, ...) as
        # visual-only effects once the DSL supports it.
        "magic": ability(
            anim="seq.lordmagmus_fire",
            sound=Sound(162, delay=20),
            spotanim=Spotanim(447, height=580, delay=70, target="npc"),
            projectile=Projectile(
                spotanim=448,
                travel=(580, 20, 80, 5, 50, 0, 0),
                hit=Hit(Roll(0, 97), "magic"),
                hit_sound=163,
                impact=157,
            ),
        ),
        # Ranged: Jad slams front legs, boulder falls on player.
        # Server sequence (TzTokJad.java:113-126):
        #   tick 0: anim 2652, sound 408 (stomp — reuses melee sound)
        #   tick 2: GFX 451 on target, schedule delayHit(1, ...)
        #   tick 3: hit lands, GFX 157 (h=96) on target, sound 163
        #
        # Total: 3 ticks from animation to damage landing.
        "ranged": ability(
            # tick 2: boulder appears on player (after Delay)
            Delay(2),
            Spotanim(451, target="player"),
            # tick 3: impact — explosion + sound + hit (slot 1: both render)
            Delay(2),
            Sound(163),
            Spotanim(157, height=96, target="player", slot=1),
            anim="seq.lordmagmus_smash",
            sound=Sound(408),
            hit=Hit(Roll(0, 97), "ranged", delay=0),
        ),
    },
    phases={
        "combat": phase(selector=weighted(
            ("melee", 1, WithinMeleeRange),
            ("magic", 1),
            ("ranged", 1),
        )),
    },
)
