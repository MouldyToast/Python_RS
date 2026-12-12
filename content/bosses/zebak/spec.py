# content/bosses/zebak/spec.py — Zebak boss spec (ToA sitting 3).
#
# Data sources (read, not guessed):
#   ZebakDetector.java — attack animations, hit delays, graphics IDs
#   toa_npc_definitions.txt — stat block (HP, attack, str, def, etc.)
#   toa_seq_symbols.txt — full animation roster (idle, attacks, death)
#   toa_spotanim_symbols.txt — spotanim IDs for ranged + roar
#   toa_npc_symbols.txt — NPC IDs for all phases
#
# Phase model (simplified for sitting 3):
#   "combat"  → 11730 (toa_zebak): melee + ranged + roar
#   "enraged" → 11732 (toa_zebak_enraged): enraged variants at 40% HP
#   Death transmog → 11733 (toa_zebak_dead)
#
# Deferred to later sittings:
#   Wave spawns (11738), blood clouds (11742), jug mechanics (11735),
#   acid tiles (game objects 45570-45576), tail attack targeting.

"""Zebak — Tombs of Amascut (Path of Crondis boss)."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.boss_spec import ProjectileConfig
from api.bosses.spec.effect import Anim, Hit, Projectile, Spotanim


# --- NPC IDs (toa_npc_symbols.txt) ------------------------------------
#   11730  toa_zebak           normal
#   11732  toa_zebak_enraged   enraged phase
#   11733  toa_zebak_dead      death anim (not a combat form)
npc_ids = [11730, 11732]

# --- Animations (toa_seq_symbols.txt) ---------------------------------
#   9618  npc_zebak01_idle
#   9620  npc_zebak01_attack_melee
#   9622  npc_zebak01_attack_melee_enraged
#   9624  npc_zebak01_attack_ranged
#   9626  npc_zebak01_attack_ranged_enraged
#   9628  npc_zebak01_attack_roar        (AoE scream → earthquake)
#   9630  npc_zebak01_attack_tail
#   9634  npc_zebak01_death
#
# Projectile/spotanim seqs:
#   9639  projectile_zebak_ranged01
#   9640  projectile_zebak_ranged01_enraged
#   9641  spotanim_zebak_ranged01

# --- Spotanims (toa_spotanim_symbols.txt) -----------------------------
#   2178  zebak_range_projanim_initial
#   2179  zebak_range_projanim_initial_enraged
#   2183  spotanim_zebak_ranged01         (on-hit)
#   2184  zebak_roar_wave_dust            (earthquake graphics)

# --- Stats (toa_npc_definitions.txt) ----------------------------------
#   hitpoints=580, attack=250, strength=140, defence=70,
#   magic=100, ranged=120, size=9
#   param_14=7 → attack_rate (7 ticks = 4.2s)
#   param_10=100 → aggression radius

# --- Combat timings (ZebakDetector.java) ------------------------------
#   CHOMP_HIT_DELAY_IN_TICKS = 2

spec = boss(
    "npc.toa_zebak", "npc.toa_zebak_enraged",
    stats=dict(attack_rate=7, aggression_radius=10),
    abilities={
        # ── Normal phase abilities ────────────────────────────
        "melee": ability(
            anim=Anim(9620),                # npc_zebak01_attack_melee
            hit=Hit(Roll(0, 38), "melee", delay=2),   # wiki max 38
        ),
        "ranged": ability(
            anim=Anim(9624),                      # npc_zebak01_attack_ranged
            projectile=Projectile(
                spotanim=2178,              # zebak_range_projanim_initial
                config=ProjectileConfig(start_height=240, end_height=220),
                hit=Hit(Roll(0, 16), "ranged", delay=3),   # wiki max 16
            ),
        ),
        "magic": ability(
            anim=Anim(9632),                      # npc_zebak01_attack_special (jug throw)
            projectile=Projectile(
                spotanim=2176,              # zebak_mage_projanim_initial
                config=ProjectileConfig(start_height=240, end_height=220),
                hit=Hit(Roll(0, 16), "magic", delay=3),   # wiki max 16
            ),
        ),
        # roar is a SPECIAL ATTACK (HP-threshold driven by toa_instance),
        # NOT an auto-attack.  Kept as data; excluded from selectors.
        "roar": ability(
            anim=Anim(9628),                      # npc_zebak01_attack_roar
            spotanim=Spotanim(2184, delay=30),    # zebak_roar_wave_dust
            hit=Hit(Roll(0, 50), "typeless", delay=4),
        ),

        # ── Enraged phase abilities ───────────────────────────
        "melee_enraged": ability(
            anim=Anim(9622),                      # npc_zebak01_attack_melee_enraged
            hit=Hit(Roll(0, 42), "melee", delay=2),
        ),
        "ranged_enraged": ability(
            anim=Anim(9626),                      # npc_zebak01_attack_ranged_enraged
            projectile=Projectile(
                spotanim=2179,              # zebak_range_projanim_initial_enraged
                config=ProjectileConfig(start_height=240, end_height=220),
                hit=Hit(Roll(0, 50), "ranged", delay=3),
            ),
        ),
        "magic_enraged": ability(
            anim=Anim(9632),                      # same jug throw anim, enraged spotanim
            projectile=Projectile(
                spotanim=2177,              # zebak_mage_projanim_initial_enraged
                config=ProjectileConfig(start_height=240, end_height=220),
                hit=Hit(Roll(0, 50), "magic", delay=3),
            ),
        ),
        # roar_enraged — controller-driven special, not auto-attack
        "roar_enraged": ability(
            anim=Anim(9628),
            spotanim=Spotanim(2184, delay=30),
            hit=Hit(Roll(10, 60), "typeless", delay=4),
        ),
    },
    phases={
        "combat": phase(
            lock_movement=True,
            selector=weighted(
                ("melee", 3, WithinMeleeRange),
                ("ranged", 4),
                ("magic", 4),
            ),
        ),
        "enraged": phase(
            entry_hp=0.25,                  # wiki: enrage at ~25% HP
            transmog="npc.toa_zebak_enraged",
            lock_movement=True,
            idle_anim=9618,                 # npc_zebak01_idle (same model)
            selector=weighted(
                ("melee_enraged", 3, WithinMeleeRange),
                ("ranged_enraged", 3),
                ("magic_enraged", 3),
                ("roar_enraged", 3),
            ),
        ),
    },
)