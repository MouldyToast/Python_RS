"""
spec_attack_registry.py — Special attack + ranged ammo data for all OSRS weapons.

§ 1 — Special attack types (SpecType)
  Each spec attack has up to 6 animation components:
    1. player_seq       — attack animation on the player
    2. player_spotanim  — glow/effect on the player (attacker)
    3. target_spotanim  — impact graphic on the target (defender)
    4. projectile_spot  — travel spotanim (ranged/magic projectile)
    5. attack_synth     — sound when spec fires
    6. impact_synth     — sound when hit lands on target

§ 2 — Weapon → spec mapping (WEAPON_SPECS)
  262 weapons mapped to their spec type name + energy cost.

§ 3 — Ranged ammo projectiles (AmmoProjectile)
  175 ammo items with projectile spotanim mappings.
  Used by the ranged spec pipeline and default ranged swing.

§ 4 — Enchanted bolt proc effects (BoltProc)
  10 gem types with target spotanim + effect keyword.

Sources: osrs-dumps enum 1739/906, symbols, OpenRune RSCM/items.toml,
         RuneLite gameval SpotanimID.java, wiki multiplier/effect overrides.

Coverage: 88 spec types, 262 weapons, 175 ammo items, 10 bolt procs.
          seq: 81/88, player_spot: 57/88, effects: 73/88.

Install path: content/combat/spec_attack_registry.py
"""
from dataclasses import dataclass

from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.zaryte_crossbow import EVOKE

@dataclass(frozen=True)
class SpecType:
    name: str
    # --- Multipliers ---
    accuracy_mult: float | None = None  # None = normal, -1.0 = guaranteed hit
    damage_mult: float | None = None     # None = normal (1.0)
    hit_count: int = 1
    effects: tuple[str, ...] = ()
    # --- Player animations (on the attacker) ---
    seq_id: int | None = None            # player attack animation
    player_spotanim_id: int | None = None # glow/effect on player
    # --- Target animations (on the defender) ---
    target_spotanim_id: int | None = None # impact graphic on target
    # --- Projectile (ranged/magic only) ---
    projectile_spotanim_id: int | None = None  # travel visual
    # --- Sound ---
    attack_synth_id: int | None = None   # sound on attack
    impact_synth_id: int | None = None   # sound on hit
    # --- Effect details ---
    defence_drain_pct: int | None = None
    heal_pct: int | None = None
    prayer_restore_pct: int | None = None
    min_hit: int | None = None


# ─── Spec type definitions ────────────────────────────────────────────
SPEC_TYPES: dict[str, SpecType] = {
    "Abyssal Puncture": SpecType(name="Abyssal Puncture", accuracy_mult=1.25, damage_mult=0.85, hit_count=2, effects=("guaranteed_hit",), seq_id=3300, target_spotanim_id=1283),
    "Annihilate": SpecType(name="Annihilate", damage_mult=1.2, effects=("aoe",), seq_id=427),
    "Armadyl Eye": SpecType(
        name="Armadyl Eye", accuracy_mult=2.0, effects=("double_bolt_proc_chance",),
        seq_id=ARMADYL_EYE.sequence, projectile_spotanim_id=ARMADYL_EYE.projectile,
        attack_synth_id=ARMADYL_EYE.sound,
    ),
    "Backstab": SpecType(name="Backstab", effects=("defence_drain",), seq_id=4198, player_spotanim_id=704),
    "Bear Down": SpecType(name="Bear Down", accuracy_mult=2.0, effects=("damage_over_time", "prevent_run", "stat_drain",), seq_id=9962, player_spotanim_id=2341, target_spotanim_id=2342),
    "Behead": SpecType(name="Behead", effects=("heal", "scaling_stacks",), seq_id=10173, player_spotanim_id=2430),
    "Binding Tentacle": SpecType(name="Binding Tentacle", effects=("poison",), seq_id=1658, player_spotanim_id=1283),
    "Blood Sacrifice": SpecType(name="Blood Sacrifice", accuracy_mult=2.0, damage_mult=1.1, seq_id=9171, player_spotanim_id=1996, target_spotanim_id=754),
    "Blood infusion": SpecType(name="Blood infusion", accuracy_mult=1.25, damage_mult=1.25, effects=("guaranteed_hit", "self_damage", "set_effect_proc",), seq_id=10990, player_spotanim_id=2792, attack_synth_id=7917),
    "Break Shackles": SpecType(name="Break Shackles", effects=("scaling_bind",), seq_id=11055, player_spotanim_id=2791),
    "Brutal Swing": SpecType(name="Brutal Swing", effects=("multi_accuracy_roll",), seq_id=14255, player_spotanim_id=3908, attack_synth_id=11874),
    "Burning barrage": SpecType(name="Burning barrage", hit_count=3, effects=("burn", "triple_hit",), seq_id=11140),
    "Celebrate": SpecType(name="Celebrate", seq_id=10036, player_spotanim_id=2364),
    "Chainhit": SpecType(name="Chainhit", effects=("chain",), seq_id=385, player_spotanim_id=257),
    "Cleave": SpecType(name="Cleave", damage_mult=1.25, seq_id=1058, player_spotanim_id=248, attack_synth_id=2529),
    "Concentrated Shot": SpecType(name="Concentrated Shot", accuracy_mult=1.25, damage_mult=1.25, seq_id=7222, target_spotanim_id=344, attack_synth_id=2536),
    "Condemn": SpecType(name="Condemn", accuracy_mult=1.5, damage_mult=1.5, effects=("stat_drain",), seq_id=9961),
    "Crystalline Severance": SpecType(name="Crystalline Severance", seq_id=426, player_spotanim_id=1888, projectile_spotanim_id=1887),
    "Descent of Darkness": SpecType(name="Descent of Darkness", damage_mult=1.3, hit_count=2, seq_id=426, player_spotanim_id=1111, target_spotanim_id=1103, projectile_spotanim_id=1101, attack_synth_id=3731, impact_synth_id=3737, min_hit=5),
    "Disrupt": SpecType(name="Disrupt", effects=("guaranteed_hit",), seq_id=11275, player_spotanim_id=2834, target_spotanim_id=2363),
    "Division": SpecType(name="Division", accuracy_mult=1.5, effects=("defence_drain",)),
    "Duality": SpecType(name="Duality", hit_count=2, effects=("double_hit",), seq_id=8291, projectile_spotanim_id=699),
    "Echo slash": SpecType(name="Echo slash", accuracy_mult=2.0, effects=("all_godsword_effects",), seq_id=11893),
    "Eclipse": SpecType(name="Eclipse", accuracy_mult=1.5, effects=("consume_burn",), seq_id=11060, player_spotanim_id=2797, target_spotanim_id=2798),
    "Energy Drain": SpecType(name="Energy Drain", accuracy_mult=1.25, effects=("energy_drain", "stat_drain",), seq_id=1658, player_spotanim_id=341),
    "Entice": SpecType(name="Entice", effects=("team_accuracy_buff",), seq_id=12150, player_spotanim_id=3282, target_spotanim_id=3283),
    "Eviscerate": SpecType(name="Eviscerate", accuracy_mult=1.5, effects=("true_max_hit",), seq_id=11222, player_spotanim_id=2833),
    "Evoke": SpecType(
        name="Evoke", accuracy_mult=2.0, effects=("guaranteed_bolt_proc_on_accurate_hit",),
        seq_id=EVOKE.sequence, projectile_spotanim_id=EVOKE.projectile, attack_synth_id=EVOKE.sound,
    ),
    "Explosive Shatter": SpecType(name="Explosive Shatter", effects=("instant",), seq_id=13761, player_spotanim_id=3750, target_spotanim_id=3752, projectile_spotanim_id=3751),
    "Favour of the War God": SpecType(name="Favour of the War God", effects=("disable_prayers", "bypass_prayer",), seq_id=6147),
    "Feint": SpecType(name="Feint", damage_mult=1.2, effects=("defence_reduction",), seq_id=7525),
    "Ferocity": SpecType(name="Ferocity", effects=("instant",), seq_id=13754, attack_synth_id=11318),
    "Fishstabber": SpecType(name="Fishstabber", effects=("skilling_boost",), seq_id=7393, attack_synth_id=2538),
    "Flames of Ralos": SpecType(name="Flames of Ralos", accuracy_mult=1.5, damage_mult=1.5, effects=("burn",), seq_id=12297, player_spotanim_id=3336),
    "Hammer Blow": SpecType(name="Hammer Blow", accuracy_mult=1.5, effects=("flat_damage_bonus",), seq_id=1378, player_spotanim_id=1450, min_hit=5),
    "Hamstring": SpecType(name="Hamstring", damage_mult=1.2, effects=("energy_drain", "reduced_next_delay",), seq_id=11468, player_spotanim_id=2921, projectile_spotanim_id=1623),
    "Healing Blade": SpecType(name="Healing Blade", accuracy_mult=2.0, damage_mult=1.1, effects=("heal",), seq_id=7640, player_spotanim_id=1209),
    "Ice Cleave": SpecType(name="Ice Cleave", accuracy_mult=2.0, damage_mult=1.1, effects=("freeze",), seq_id=7638, player_spotanim_id=1210, target_spotanim_id=369),
    "Immolate": SpecType(name="Immolate", accuracy_mult=1.5, effects=("magic_scaling",), seq_id=8532, player_spotanim_id=1760, target_spotanim_id=1759),
    "Impale": SpecType(name="Impale", accuracy_mult=1.1, damage_mult=1.1, seq_id=923, player_spotanim_id=274),
    "Invocate": SpecType(name="Invocate", effects=("prayer_restore",), seq_id=8532, player_spotanim_id=1762, target_spotanim_id=1761, prayer_restore_pct=50),
    "Lightning Strike": SpecType(name="Lightning Strike", damage_mult=1.3, hit_count=2, effects=("aoe", "double_hit",)),
    "Lingering Lightning": SpecType(name="Lingering Lightning", hit_count=2, effects=("aoe", "double_hit",), seq_id=11812, player_spotanim_id=3030, target_spotanim_id=3033),
    "Liquify": SpecType(name="Liquify", accuracy_mult=2.0, effects=("stat_boost",), seq_id=6118, player_spotanim_id=1048),
    "Lumber Up": SpecType(name="Lumber Up", effects=("skilling_boost",), seq_id=2876, attack_synth_id=2531),
    "Momentum Throw": SpecType(name="Momentum Throw", accuracy_mult=1.25, seq_id=7521, player_spotanim_id=1317, projectile_spotanim_id=1318),
    "Penance": SpecType(name="Penance", damage_mult=1.005, effects=("scaling_prayer",), seq_id=3299, target_spotanim_id=1284),
    "Phantom Strike": SpecType(name="Phantom Strike", effects=("damage_over_time",), seq_id=11467, player_spotanim_id=2919, projectile_spotanim_id=1620),
    "Power of Death": SpecType(name="Power of Death", effects=("disable_prayers", "melee_protection",), seq_id=7083, player_spotanim_id=1228),
    "Powershot": SpecType(name="Powershot", accuracy_mult=-1, effects=("guaranteed_hit",), seq_id=426, player_spotanim_id=250, projectile_spotanim_id=471),
    "Powerstab": SpecType(name="Powerstab", effects=("aoe",), seq_id=3157, player_spotanim_id=559),
    "Pulsate": SpecType(name="Pulsate"),
    "Pulverize": SpecType(name="Pulverize", accuracy_mult=1.25, seq_id=11124, player_spotanim_id=2804, target_spotanim_id=2805, defence_drain_pct=35),
    "Puncture": SpecType(name="Puncture", accuracy_mult=1.15, damage_mult=1.15, hit_count=2, effects=("double_hit",), seq_id=1062, player_spotanim_id=252),
    "Quick Smash": SpecType(name="Quick Smash", effects=("instant",), seq_id=1667, player_spotanim_id=340),
    "Rampage": SpecType(name="Rampage", effects=("stat_drain",), seq_id=1056, attack_synth_id=2538),
    "Rapid Burst": SpecType(name="Rapid Burst", accuracy_mult=0.8, damage_mult=1.1, hit_count=2, effects=("double_hit",), seq_id=13145, player_spotanim_id=3486),
    "Retainer": SpecType(name="Retainer", seq_id=8010),
    "Rock Knocker": SpecType(name="Rock Knocker", effects=("skilling_boost",), seq_id=7138, attack_synth_id=2655),
    "Sanctuary": SpecType(name="Sanctuary", effects=("defence_drain",), seq_id=1057),
    "Saradomin's Lightning": SpecType(name="Saradomin's Lightning", damage_mult=1.1, effects=("extra_magic_hit",), seq_id=1132, player_spotanim_id=1213),
    "Scatter ashes": SpecType(name="Scatter ashes", effects=("demonbane_cast", "energy_refund",)),
    "Scorching shackles": SpecType(name="Scorching shackles", accuracy_mult=1.3, effects=("bind", "burn",), seq_id=11133, player_spotanim_id=2806, target_spotanim_id=2908, projectile_spotanim_id=2807),
    "Seeking Lunge": SpecType(name="Seeking Lunge", effects=("fixed_damage_pct",), seq_id=14259, player_spotanim_id=3941, attack_synth_id=11876),
    "Sever": SpecType(name="Sever", effects=("disable_prayers",), seq_id=1872, player_spotanim_id=347),
    "Shatter": SpecType(name="Shatter", accuracy_mult=1.25, damage_mult=1.5, seq_id=1060, player_spotanim_id=251),
    "Shield Bash": SpecType(name="Shield Bash", accuracy_mult=1.2, effects=("aoe",), seq_id=7511, player_spotanim_id=1336),
    "Shove": SpecType(name="Shove", effects=("stun", "no_damage",), seq_id=1064, player_spotanim_id=253, target_spotanim_id=254),
    "Slice and Dice": SpecType(name="Slice and Dice", hit_count=4, effects=("quad_hit",), seq_id=7514, target_spotanim_id=1171),
    "Smash": SpecType(name="Smash", damage_mult=1.5, effects=("defence_drain",), seq_id=1378, player_spotanim_id=251, target_spotanim_id=1292, defence_drain_pct=30),
    "Snapshot": SpecType(name="Snapshot", accuracy_mult=10 / 7, hit_count=2, effects=("double_hit",), seq_id=1074, player_spotanim_id=256, projectile_spotanim_id=249, attack_synth_id=2545),
    "Snipe": SpecType(name="Snipe", effects=("defence_drain",), seq_id=4199, player_spotanim_id=698, projectile_spotanim_id=696),
    "Sol Slam": SpecType(name="Sol Slam", effects=("aoe",)),
    "Soul Rend": SpecType(name="Soul Rend", accuracy_mult=2.0, damage_mult=1.3, effects=("magic_defence_drain",), seq_id=12394, player_spotanim_id=3364, target_spotanim_id=3365, attack_synth_id=10329),
    "Soulshot": SpecType(name="Soulshot", accuracy_mult=-1, effects=("guaranteed_hit", "magic_drain",), seq_id=426),
    "Spear Wall": SpecType(name="Spear Wall", damage_mult=0.5, effects=("aoe", "melee_ranged_immunity",), seq_id=8184, target_spotanim_id=1627),
    "Sunder": SpecType(name="Sunder", accuracy_mult=2.0, damage_mult=1.1, effects=("defence_drain",), seq_id=5870, player_spotanim_id=1027),
    "Swarm": SpecType(name="Swarm", hit_count=4, effects=("poison", "quad_hit",), seq_id=9964, target_spotanim_id=2355, projectile_spotanim_id=2354),
    "Sweep": SpecType(name="Sweep", effects=("aoe",), seq_id=1203, player_spotanim_id=274, target_spotanim_id=1231),
    "The Judgement": SpecType(name="The Judgement", accuracy_mult=2.0, damage_mult=1.375, seq_id=7644, player_spotanim_id=1211),
    "Toxic Siphon": SpecType(name="Toxic Siphon", accuracy_mult=2.0, damage_mult=1.5, seq_id=5061, target_spotanim_id=1043),
    "Tumeken's Light": SpecType(name="Tumeken's Light", effects=("heal", "prayer_restore", "poison", "energy_drain", "stat_drain",)),
    "Unleash": SpecType(name="Unleash", accuracy_mult=1.05, damage_mult=1.05, effects=("scaling_energy",), seq_id=11171),
    "Virulence": SpecType(name="Virulence", effects=("poison", "instant",), seq_id=11513, player_spotanim_id=2930),
    "Warstrike": SpecType(name="Warstrike", accuracy_mult=2.0, damage_mult=1.21, effects=("stat_drain",), seq_id=7642, player_spotanim_id=1212),
    "Weaken": SpecType(name="Weaken", hit_count=2, effects=("stat_drain",), seq_id=2890, player_spotanim_id=483),
    "Wild Stab": SpecType(name="Wild Stab", accuracy_mult=1.25, damage_mult=1.25, effects=("bypass_prayer", "disable_prayers",), seq_id=7515, player_spotanim_id=1369),
    "Wrath of Amascut": SpecType(name="Wrath of Amascut", accuracy_mult=2.0, damage_mult=1.25, seq_id=9544, player_spotanim_id=2128, attack_synth_id=6408),
}


# ─── Weapon → spec type + energy mapping ───────────────────────────────
# Energy is in tenths-of-percent: 250 = 25%, 500 = 50%, 1000 = 100%
WEAPON_SPECS: dict[int, tuple[str, int]] = {
    # Abyssal Puncture
    13265: ("Abyssal Puncture", 250),  # abyssal_dagger
    13267: ("Abyssal Puncture", 250),  # abyssal_dagger_p
    13269: ("Abyssal Puncture", 250),  # abyssal_dagger_p+
    13271: ("Abyssal Puncture", 250),  # abyssal_dagger_p++
    27861: ("Abyssal Puncture", 350),  # bh_abyssal_dagger_imbue
    27863: ("Abyssal Puncture", 350),  # bh_abyssal_dagger_p_imbue
    27865: ("Abyssal Puncture", 350),  # bh_abyssal_dagger_p+_imbue
    27867: ("Abyssal Puncture", 350),  # bh_abyssal_dagger_p++_imbue
    # Annihilate
    21902: ("Annihilate", 600),  # xbows_crossbow_dragon
    28053: ("Annihilate", 600),  # bh_xbows_crossbow_dragon_corrupted
    33460: ("Annihilate", 600),  # br_xbows_crossbow_dragon
    # Armadyl Eye
    11785: ("Armadyl Eye", 500),  # acb
    23611: ("Armadyl Eye", 500),  # br_acb
    # Backstab
    8872: ("Backstab", 750),  # dttd_bone_dagger
    8874: ("Backstab", 750),  # dttd_bone_dagger_p
    8876: ("Backstab", 750),  # dttd_bone_dagger_p+
    8878: ("Backstab", 750),  # dttd_bone_dagger_p++
    # Bear Down
    27660: ("Bear Down", 500),  # wild_cave_ursine_charged
    # Behead
    28338: ("Behead", 1),  # soulreaper
    33335: ("Behead", 1),  # soulreaper_axe_orn
    # Binding Tentacle
    12006: ("Binding Tentacle", 500),  # abyssal_tentacle
    26484: ("Binding Tentacle", 500),  # league_3_whip_tentacle
    # Blood Sacrifice
    26233: ("Blood Sacrifice", 500),  # ancient_godsword
    27184: ("Blood Sacrifice", 500),  # br_ancient_godsword
    # Blood infusion
    28997: ("Blood infusion", 250),  # dual_macuahuitl
    29850: ("Blood infusion", 250),  # br_dual_macuahuitl
    # Break Shackles
    28988: ("Break Shackles", 500),  # frostmoon_spear
    29849: ("Break Shackles", 500),  # br_frostmoon_spear
    # Brutal Swing
    33631: ("Brutal Swing", 500),  # crimson_kisten
    # Burning barrage
    29577: ("Burning barrage", 300),  # bone_claws
    33200: ("Burning barrage", 300),  # br_bone_claws
    # Celebrate
    27810: ("Celebrate", 250),  # osb10_dragon_candle
    # Chainhit
    805: ("Chainhit", 100),  # rune_thrownaxe
    # Cleave
    1305: ("Cleave", 250),  # dragon_longsword
    27859: ("Cleave", 150),  # bh_dragon_longsword_imbue
    28033: ("Cleave", 250),  # bh_dragon_longsword_corrupted
    # Concentrated Shot
    19478: ("Concentrated Shot", 650),  # light_ballista
    19481: ("Concentrated Shot", 650),  # heavy_ballista
    23630: ("Concentrated Shot", 650),  # br_heavy_ballista
    26712: ("Concentrated Shot", 650),  # heavy_ballista_ornament
    27188: ("Concentrated Shot", 650),  # br_light_ballista
    # Condemn
    27665: ("Condemn", 500),  # wild_cave_accursed_charged
    27679: ("Condemn", 500),  # wild_cave_accursed_charged_recol
    # Crystalline Severance
    30340: ("Crystalline Severance", 250),  # echo_gauntlet_crystal_dagger_t3
    # Descent of Darkness
    11235: ("Descent of Darkness", 550),  # darkbow
    12765: ("Descent of Darkness", 550),  # darkbow_green
    12766: ("Descent of Darkness", 550),  # darkbow_blue
    12767: ("Descent of Darkness", 550),  # darkbow_yellow
    12768: ("Descent of Darkness", 550),  # darkbow_white
    20408: ("Descent of Darkness", 550),  # br_darkbow
    27853: ("Descent of Darkness", 550),  # bh_darkbow_imbue
    29599: ("Descent of Darkness", 550),  # deadman_blighted_dark_bow
    29611: ("Descent of Darkness", 550),  # deadman_darkbow
    # Disrupt
    27690: ("Disrupt", 500),  # voidwaker
    27869: ("Disrupt", 500),  # br_voidwaker
    28531: ("Disrupt", 500),  # deadman_blighted_voidwaker
    29607: ("Disrupt", 500),  # deadman_voidwaker
    # Division
    28919: ("Division", 500),  # tonalztics_of_ralos_uncharged
    28922: ("Division", 500),  # tonalztics_of_ralos_charged
    # Duality
    22804: ("Duality", 250),  # dragon_knife
    22806: ("Duality", 250),  # dragon_knife_p
    22808: ("Duality", 250),  # dragon_knife_p+
    22810: ("Duality", 250),  # dragon_knife_p++
    27157: ("Duality", 250),  # br_dragon_knife
    # Echo slash
    30367: ("Echo slash", 500),  # echo_godsword
    # Eclipse
    29000: ("Eclipse", 500),  # eclipse_atlatl
    29851: ("Eclipse", 500),  # br_eclipse_atlatl
    # Energy Drain
    4151: ("Energy Drain", 500),  # abyssal_whip
    12773: ("Energy Drain", 500),  # abyssal_whip_lava
    12774: ("Energy Drain", 500),  # abyssal_whip_ice
    20405: ("Energy Drain", 500),  # br_abyssal_whip
    26482: ("Energy Drain", 500),  # league_3_whip
    # Entice
    30759: ("Entice", 250),  # soulflame_horn
    # Eviscerate
    26219: ("Eviscerate", 250),  # osmumtens_fang
    27246: ("Eviscerate", 250),  # osmumtens_fang_ornament
    33174: ("Eviscerate", 250),  # br_osmumtens_fang
    # Evoke
    26374: ("Evoke", 750),  # zaryte_xbow
    27186: ("Evoke", 750),  # br_zaryte_xbow
    # Explosive Shatter
    33255: ("Explosive Shatter", 5),  # lithic_sceptre_charged
    # Favour of the War God
    11061: ("Favour of the War God", 1000),  # ancient_goblin_mace
    # Feint
    22613: ("Feint", 250),  # vestas_longsword
    23615: ("Feint", 250),  # br_vestas_longsword
    24617: ("Feint", 250),  # bh_vestas_longsword
    27904: ("Feint", 250),  # vestas_longsword_bh
    # Ferocity
    33249: ("Ferocity", 500),  # fang_of_the_hound
    # Fishstabber
    21028: ("Fishstabber", 1000),  # dragon_harpoon
    21031: ("Fishstabber", 1000),  # infernal_harpoon
    21033: ("Fishstabber", 1000),  # infernal_harpoon_empty
    23762: ("Fishstabber", 1000),  # crystal_harpoon
    23764: ("Fishstabber", 1000),  # crystal_harpoon_inactive
    25114: ("Fishstabber", 1000),  # league_trailblazer_harpoon
    # Flames of Ralos
    30955: ("Flames of Ralos", 300),  # arkan_blade
    # Hammer Blow
    21742: ("Hammer Blow", 600),  # granite_hammer
    # Hamstring
    22634: ("Hamstring", 250),  # morrigans_thrownaxe
    27912: ("Hamstring", 500),  # morrigans_thrownaxe_bh
    # Healing Blade
    11806: ("Healing Blade", 500),  # sgs
    20372: ("Healing Blade", 500),  # sgsg
    # Ice Cleave
    11808: ("Ice Cleave", 500),  # zgs
    20374: ("Ice Cleave", 500),  # zgsg
    # Immolate
    24424: ("Immolate", 550),  # nightmare_staff_volatile
    25517: ("Immolate", 550),  # br_nightmare_staff_volatile
    29602: ("Immolate", 550),  # deadman_blighted_volatile_staff
    29609: ("Immolate", 550),  # deadman_nightmare_staff_volatile
    # Impale
    3101: ("Impale", 250),  # rune_claws
    # Invocate
    24425: ("Invocate", 550),  # nightmare_staff_eldritch
    # Lightning Strike
    33041: ("Lightning Strike", 600),  # deadman_thunder_khopesh
    # Lingering Lightning
    30388: ("Lingering Lightning", 500),  # thunder_khopesh
    # Liquify
    11037: ("Liquify", 750),  # olaf2_brine_sabre
    # Lumber Up
    6739: ("Lumber Up", 1000),  # dragon_axe
    13241: ("Lumber Up", 1000),  # infernal_axe
    13242: ("Lumber Up", 1000),  # infernal_axe_empty
    20011: ("Lumber Up", 1000),  # 3a_axe
    23673: ("Lumber Up", 1000),  # crystal_axe
    23675: ("Lumber Up", 1000),  # crystal_axe_inactive
    25110: ("Lumber Up", 1000),  # league_trailblazer_axe
    28217: ("Lumber Up", 1000),  # dragon_axe_2h
    28220: ("Lumber Up", 1000),  # crystal_axe_2h
    28223: ("Lumber Up", 1000),  # crystal_axe_2h_inactive
    28226: ("Lumber Up", 1000),  # 3a_axe_2h
    # Momentum Throw
    20849: ("Momentum Throw", 250),  # dragon_thrownaxe
    21207: ("Momentum Throw", 250),  # br_dragon_thrownaxe
    # Penance
    13263: ("Penance", 500),  # abyssal_bludgeon
    # Phantom Strike
    22636: ("Phantom Strike", 500),  # morrigans_javelin
    23619: ("Phantom Strike", 500),  # br_morrigans_javelin
    27916: ("Phantom Strike", 500),  # morrigans_javelin_bh
    # Power of Death
    11791: ("Power of Death", 1000),  # sotd
    12902: ("Power of Death", 1000),  # toxic_sotd
    12904: ("Power of Death", 1000),  # toxic_sotd_charged
    22296: ("Power of Death", 1000),  # staff_of_light
    23613: ("Power of Death", 1000),  # br_sotd
    24144: ("Power of Death", 1000),  # staff_of_balance
    33035: ("Power of Death", 1000),  # toxic_sotd_deadman
    33036: ("Power of Death", 1000),  # toxic_sotd_charged_deadman
    # Powershot
    859: ("Powershot", 350),  # magic_longbow
    10284: ("Powershot", 350),  # trail_composite_bow_magic
    # Powerstab
    7158: ("Powerstab", 600),  # dragon_2h_sword
    20559: ("Powerstab", 600),  # br_dragon_2h
    28051: ("Powerstab", 600),  # bh_dragon_2h_sword_corrupted
    # Pulsate
    22516: ("Pulsate", 350),  # verzik_special_weapon
    # Pulverize
    21003: ("Pulverize", 500),  # elder_maul
    21205: ("Pulverize", 500),  # br_elder_maul
    27100: ("Pulverize", 500),  # elder_maul_ornament
    # Puncture
    1215: ("Puncture", 250),  # dragon_dagger
    1231: ("Puncture", 250),  # dragon_dagger_p
    5680: ("Puncture", 250),  # dragon_dagger_p+
    5698: ("Puncture", 250),  # dragon_dagger_p++
    20407: ("Puncture", 250),  # br_dragon_dagger
    28019: ("Puncture", 250),  # bh_dragon_dagger_corrupted
    28021: ("Puncture", 250),  # bh_dragon_dagger_p_corrupted
    28023: ("Puncture", 250),  # bh_dragon_dagger_p+_corrupted
    28025: ("Puncture", 250),  # bh_dragon_dagger_p++_corrupted
    # Quick Smash
    4153: ("Quick Smash", 600),  # granite_maul
    12848: ("Quick Smash", 600),  # granite_maul_pretty
    20557: ("Quick Smash", 500),  # br_granite_maul
    24225: ("Quick Smash", 500),  # granite_maul_plus
    24227: ("Quick Smash", 500),  # granite_maul_pretty_plus
    # Rampage
    1377: ("Rampage", 1000),  # dragon_battleaxe
    28037: ("Rampage", 1000),  # bh_dragon_battleaxe_corrupted
    # Rapid Burst
    31583: ("Rapid Burst", 250),  # rosewood_blowpipe
    # Retainer
    7639: ("Retainer", 100),  # burgh_rod_command_final_10
    7640: ("Retainer", 100),  # burgh_rod_command_final_9
    7641: ("Retainer", 100),  # burgh_rod_command_final_8
    7642: ("Retainer", 100),  # burgh_rod_command_final_7
    7643: ("Retainer", 100),  # burgh_rod_command_final_6
    7644: ("Retainer", 100),  # burgh_rod_command_final_5
    7645: ("Retainer", 100),  # burgh_rod_command_final_4
    7646: ("Retainer", 100),  # burgh_rod_command_final_3
    7647: ("Retainer", 100),  # burgh_rod_command_final_2
    7648: ("Retainer", 100),  # burgh_rod_command_final_1
    22398: ("Retainer", 100),  # ivandis_flail
    24699: ("Retainer", 100),  # blisterwood_flail
    33718: ("Retainer", 100),  # hallowed_flail
    # Rock Knocker
    11920: ("Rock Knocker", 1000),  # dragon_pickaxe
    12797: ("Rock Knocker", 1000),  # dragon_pickaxe_pretty
    13243: ("Rock Knocker", 1000),  # infernal_pickaxe
    13244: ("Rock Knocker", 1000),  # infernal_pickaxe_empty
    20014: ("Rock Knocker", 1000),  # 3a_pickaxe
    23677: ("Rock Knocker", 1000),  # zalcano_pickaxe
    23680: ("Rock Knocker", 1000),  # crystal_pickaxe
    23682: ("Rock Knocker", 1000),  # crystal_pickaxe_inactive
    25112: ("Rock Knocker", 1000),  # league_trailblazer_pickaxe
    # Sanctuary
    35: ("Sanctuary", 1000),  # excalibur
    # Saradomin's Lightning
    11838: ("Saradomin's Lightning", 1000),  # saradomin_sword
    12808: ("Saradomin's Lightning", 650),  # blessed_saradomin_sword
    12809: ("Saradomin's Lightning", 650),  # blessed_saradomin_sword_degraded
    # Scatter ashes
    29594: ("Scatter ashes", 250),  # purging_staff
    33184: ("Scatter ashes", 250),  # br_purging_staff
    # Scorching shackles
    29591: ("Scorching shackles", 250),  # scorching_bow
    # Seeking Lunge
    33722: ("Seeking Lunge", 500),  # sunspear
    # Sever
    4587: ("Sever", 550),  # dragon_scimitar
    20000: ("Sever", 550),  # dragon_scimitar_ornament
    20406: ("Sever", 550),  # br_dragon_scimitar
    28031: ("Sever", 550),  # bh_dragon_scimitar_corrupted
    # Shatter
    1434: ("Shatter", 250),  # dragon_mace
    27857: ("Shatter", 150),  # bh_dragon_mace_imbue
    28027: ("Shatter", 250),  # bh_dragon_mace_corrupted
    # Shield Bash
    21015: ("Shield Bash", 500),  # dinhs_bulwark
    28682: ("Shield Bash", 500),  # dinhs_bulwark_ornament
    # Shove
    1249: ("Shove", 250),  # dragon_spear
    1263: ("Shove", 250),  # dragon_spear_p
    3176: ("Shove", 250),  # tbwt_dragon_spear_kp
    5716: ("Shove", 250),  # dragon_spear_p+
    5730: ("Shove", 250),  # dragon_spear_p++
    11824: ("Shove", 250),  # zamorak_spear
    11889: ("Shove", 250),  # zamorak_hasta
    28041: ("Shove", 250),  # bh_dragon_spear_corrupted
    28043: ("Shove", 250),  # bh_dragon_spear_p_corrupted
    28045: ("Shove", 250),  # bh_dragon_spear_p+_corrupted
    28047: ("Shove", 250),  # bh_dragon_spear_p++_corrupted
    # Slice and Dice
    13652: ("Slice and Dice", 500),  # dragon_claws
    20784: ("Slice and Dice", 500),  # br_dragon_claws
    26708: ("Slice and Dice", 500),  # dragon_claws_ornament
    28039: ("Slice and Dice", 500),  # bh_dragon_claws_corrupted
    28534: ("Slice and Dice", 500),  # deadman_blighted_dragon_claws
    # Smash
    13576: ("Smash", 500),  # dragon_warhammer
    20785: ("Smash", 500),  # br_dragon_warhammer
    22622: ("Smash", 350),  # statius_warhammer
    23620: ("Smash", 350),  # br_statius_warhammer
    26710: ("Smash", 500),  # dragon_warhammer_ornament
    27908: ("Smash", 350),  # statius_warhammer_bh
    28035: ("Smash", 500),  # bh_dragon_warhammer_corrupted
    # Snapshot
    861: ("Snapshot", 550),  # magic_shortbow
    12788: ("Snapshot", 500),  # magic_shortbow_i
    20558: ("Snapshot", 550),  # br_magic_bow
    # Snipe
    8880: ("Snipe", 750),  # dttd_bone_crossbow
    # Sol Slam
    30369: ("Sol Slam", 7),  # weapon_of_sol
    # Soul Rend
    31113: ("Soul Rend", 500),  # eye_of_ayak
    # Soulshot
    6724: ("Soulshot", 1000),  # daganoth_cave_magic_shortbow
    # Spear Wall
    22610: ("Spear Wall", 500),  # vestas_spear
    27900: ("Spear Wall", 500),  # vestas_spear_bh
    # Sunder
    10887: ("Sunder", 500),  # brain_anchor
    27855: ("Sunder", 500),  # bh_brain_anchor_imbue
    # Swarm
    27655: ("Swarm", 500),  # wild_cave_webweaver_charged
    # Sweep
    3204: ("Sweep", 300),  # dragon_halberd
    23987: ("Sweep", 300),  # crystal_halberd
    24125: ("Sweep", 300),  # crystal_halberd_2500
    28049: ("Sweep", 300),  # bh_dragon_halberd_corrupted
    # The Judgement
    11802: ("The Judgement", 500),  # ags
    20368: ("The Judgement", 500),  # agsg
    20593: ("The Judgement", 500),  # br_ags
    28537: ("The Judgement", 500),  # deadman_blighted_ags
    29605: ("The Judgement", 500),  # deadman_ags
    # Toxic Siphon
    12926: ("Toxic Siphon", 500),  # toxic_blowpipe_loaded
    28688: ("Toxic Siphon", 500),  # toxic_blowpipe_loaded_ornament
    # Tumeken's Light
    27291: ("Tumeken's Light", 750),  # keris_partisan_sun
    # Unleash
    22731: ("Unleash", 50),  # brut_dragon_spear
    22734: ("Unleash", 50),  # brut_dragon_spear_p
    22737: ("Unleash", 50),  # brut_dragon_spear_p+
    22740: ("Unleash", 50),  # brut_dragon_spear_p++
    22743: ("Unleash", 50),  # brut_dragon_spear_kp
    # Virulence
    29796: ("Virulence", 500),  # noxious_halberd
    33178: ("Virulence", 500),  # br_noxious_halberd
    # Warstrike
    11804: ("Warstrike", 500),  # bgs
    20370: ("Warstrike", 500),  # bgsg
    # Weaken
    6746: ("Weaken", 500),  # darklight
    19675: ("Weaken", 500),  # arclight
    29589: ("Weaken", 500),  # emberlight
    30305: ("Weaken", 500),  # arclight_inactive
    # Wild Stab
    21009: ("Wild Stab", 400),  # dragon_shortsword
    21206: ("Wild Stab", 400),  # br_dragon_sword
    28029: ("Wild Stab", 400),  # bh_dragon_shortsword_corrupted
    # Wrath of Amascut
    27287: ("Wrath of Amascut", 750),  # keris_partisan_corruption
}


def get_spec(obj_id: int) -> tuple[SpecType, int] | None:
    """Look up spec type and energy cost for a weapon obj ID.
    Returns (SpecType, energy_tenths) or None.
    """
    entry = WEAPON_SPECS.get(obj_id)
    if entry is None:
        return None
    spec_name, energy = entry
    spec_type = SPEC_TYPES.get(spec_name)
    if spec_type is None:
        return None
    return spec_type, energy


# ═══════════════════════════════════════════════════════════════════════
# § 3 — Ranged ammo projectiles
# ═══════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class AmmoProjectile:
    travel_id: int | None = None       # spotanim: arrow/bolt in flight
    launch_id: int | None = None       # spotanim: glow at shooter on release
    double_id: int | None = None       # spotanim: dark bow double-shot launch


@dataclass(frozen=True)
class BoltProc:
    target_spotanim_id: int             # spotanim on target when proc fires
    effect: str                          # effect keyword


# ─── Ammo obj_id → projectile spotanims ─────────────────────────────
AMMO_PROJECTILES: dict[int, AmmoProjectile] = {
    78: AmmoProjectile(travel_id=16, launch_id=25, double_id=1110),  # ice_arrow
    800: AmmoProjectile(travel_id=36, launch_id=43),  # bronze_thrownaxe
    801: AmmoProjectile(travel_id=35, launch_id=42),  # iron_thrownaxe
    802: AmmoProjectile(travel_id=37, launch_id=44),  # steel_thrownaxe
    803: AmmoProjectile(travel_id=38, launch_id=45),  # mithril_thrownaxe
    804: AmmoProjectile(travel_id=39, launch_id=46),  # adamnt_thrownaxe
    805: AmmoProjectile(travel_id=41, launch_id=48),  # rune_thrownaxe
    806: AmmoProjectile(travel_id=226, launch_id=232),  # bronze_dart
    807: AmmoProjectile(travel_id=227, launch_id=233),  # iron_dart
    808: AmmoProjectile(travel_id=228, launch_id=234),  # steel_dart
    809: AmmoProjectile(travel_id=229, launch_id=235),  # mithril_dart
    810: AmmoProjectile(travel_id=230, launch_id=236),  # adamant_dart
    811: AmmoProjectile(travel_id=231, launch_id=237),  # rune_dart
    812: AmmoProjectile(travel_id=226, launch_id=232),  # bronze_dart_p
    813: AmmoProjectile(travel_id=227, launch_id=233),  # iron_dart_p
    814: AmmoProjectile(travel_id=228, launch_id=234),  # steel_dart_p
    815: AmmoProjectile(travel_id=229, launch_id=235),  # mithril_dart_p
    816: AmmoProjectile(travel_id=230, launch_id=236),  # adamant_dart_p
    817: AmmoProjectile(travel_id=231, launch_id=237),  # rune_dart_p
    825: AmmoProjectile(travel_id=200),  # bronze_javelin
    826: AmmoProjectile(travel_id=201),  # iron_javelin
    827: AmmoProjectile(travel_id=202),  # steel_javelin
    828: AmmoProjectile(travel_id=203),  # mithril_javelin
    829: AmmoProjectile(travel_id=204),  # adamant_javelin
    830: AmmoProjectile(travel_id=205),  # rune_javelin
    863: AmmoProjectile(travel_id=213, launch_id=220),  # iron_knife
    864: AmmoProjectile(travel_id=212, launch_id=219),  # bronze_knife
    865: AmmoProjectile(travel_id=214, launch_id=221),  # steel_knife
    866: AmmoProjectile(travel_id=216, launch_id=223),  # mithril_knife
    867: AmmoProjectile(travel_id=217, launch_id=224),  # adamant_knife
    868: AmmoProjectile(travel_id=218, launch_id=225),  # rune_knife
    869: AmmoProjectile(travel_id=215, launch_id=222),  # black_knife
    870: AmmoProjectile(travel_id=212, launch_id=219),  # bronze_knife_p
    871: AmmoProjectile(travel_id=213, launch_id=220),  # iron_knife_p
    872: AmmoProjectile(travel_id=214, launch_id=221),  # steel_knife_p
    873: AmmoProjectile(travel_id=216, launch_id=223),  # mithril_knife_p
    874: AmmoProjectile(travel_id=215, launch_id=222),  # black_knife_p
    875: AmmoProjectile(travel_id=217, launch_id=224),  # adamant_knife_p
    876: AmmoProjectile(travel_id=218, launch_id=225),  # rune_knife_p
    877: AmmoProjectile(travel_id=27),  # bolt
    878: AmmoProjectile(travel_id=27),  # poison_bolt
    879: AmmoProjectile(travel_id=27),  # opal_bolt
    880: AmmoProjectile(travel_id=27),  # pearl_bolt
    882: AmmoProjectile(travel_id=10, launch_id=19, double_id=1104),  # bronze_arrow
    883: AmmoProjectile(travel_id=10, launch_id=19, double_id=1104),  # bronze_arrow_p
    884: AmmoProjectile(travel_id=9, launch_id=18, double_id=1105),  # iron_arrow
    885: AmmoProjectile(travel_id=9, launch_id=18, double_id=1105),  # iron_arrow_p
    886: AmmoProjectile(travel_id=11, launch_id=20, double_id=1106),  # steel_arrow
    887: AmmoProjectile(travel_id=11, launch_id=20, double_id=1106),  # steel_arrow_p
    888: AmmoProjectile(travel_id=12, launch_id=21, double_id=1107),  # mithril_arrow
    889: AmmoProjectile(travel_id=12, launch_id=21, double_id=1107),  # mithril_arrow_p
    890: AmmoProjectile(travel_id=13, launch_id=22, double_id=1108),  # adamant_arrow
    891: AmmoProjectile(travel_id=13, launch_id=22, double_id=1108),  # adamant_arrow_p
    892: AmmoProjectile(travel_id=15, launch_id=24, double_id=1109),  # rune_arrow
    893: AmmoProjectile(travel_id=15, launch_id=24, double_id=1109),  # rune_arrow_p
    2866: AmmoProjectile(travel_id=242, launch_id=243),  # ogre_arrow
    3093: AmmoProjectile(travel_id=34, launch_id=273),  # black_dart
    3094: AmmoProjectile(travel_id=34, launch_id=273),  # black_dart_p
    4160: AmmoProjectile(travel_id=326, launch_id=325),  # slayer_broad_arrows
    4740: AmmoProjectile(travel_id=993),  # barrows_karil_ammo
    5616: AmmoProjectile(travel_id=10, launch_id=19, double_id=1104),  # bronze_arrow_p+
    5617: AmmoProjectile(travel_id=9, launch_id=18, double_id=1105),  # iron_arrow_p+
    5618: AmmoProjectile(travel_id=11, launch_id=20, double_id=1106),  # steel_arrow_p+
    5619: AmmoProjectile(travel_id=12, launch_id=21, double_id=1107),  # mithril_arrow_p+
    5620: AmmoProjectile(travel_id=13, launch_id=22, double_id=1108),  # adamant_arrow_p+
    5621: AmmoProjectile(travel_id=15, launch_id=24, double_id=1109),  # rune_arrow_p+
    5622: AmmoProjectile(travel_id=10, launch_id=19, double_id=1104),  # bronze_arrow_p++
    5623: AmmoProjectile(travel_id=9, launch_id=18, double_id=1105),  # iron_arrow_p++
    5624: AmmoProjectile(travel_id=11, launch_id=20, double_id=1106),  # steel_arrow_p++
    5625: AmmoProjectile(travel_id=12, launch_id=21, double_id=1107),  # mithril_arrow_p++
    5626: AmmoProjectile(travel_id=13, launch_id=22, double_id=1108),  # adamant_arrow_p++
    5627: AmmoProjectile(travel_id=15, launch_id=24, double_id=1109),  # rune_arrow_p++
    5628: AmmoProjectile(travel_id=226, launch_id=232),  # bronze_dart_p+
    5629: AmmoProjectile(travel_id=227, launch_id=233),  # iron_dart_p+
    5630: AmmoProjectile(travel_id=228, launch_id=234),  # steel_dart_p+
    5631: AmmoProjectile(travel_id=34, launch_id=273),  # black_dart_p+
    5632: AmmoProjectile(travel_id=229, launch_id=235),  # mithril_dart_p+
    5633: AmmoProjectile(travel_id=230, launch_id=236),  # adamant_dart_p+
    5634: AmmoProjectile(travel_id=231, launch_id=237),  # rune_dart_p+
    5635: AmmoProjectile(travel_id=226, launch_id=232),  # bronze_dart_p++
    5636: AmmoProjectile(travel_id=227, launch_id=233),  # iron_dart_p++
    5637: AmmoProjectile(travel_id=228, launch_id=234),  # steel_dart_p++
    5638: AmmoProjectile(travel_id=34, launch_id=273),  # black_dart_p++
    5639: AmmoProjectile(travel_id=229, launch_id=235),  # mithril_dart_p++
    5640: AmmoProjectile(travel_id=230, launch_id=236),  # adamant_dart_p++
    5641: AmmoProjectile(travel_id=231, launch_id=237),  # rune_dart_p++
    5654: AmmoProjectile(travel_id=212, launch_id=219),  # bronze_knife_p+
    5655: AmmoProjectile(travel_id=213, launch_id=220),  # iron_knife_p+
    5656: AmmoProjectile(travel_id=214, launch_id=221),  # steel_knife_p+
    5657: AmmoProjectile(travel_id=216, launch_id=223),  # mithril_knife_p+
    5658: AmmoProjectile(travel_id=215, launch_id=222),  # black_knife_p+
    5659: AmmoProjectile(travel_id=217, launch_id=224),  # adamant_knife_p+
    5660: AmmoProjectile(travel_id=218, launch_id=225),  # rune_knife_p+
    5661: AmmoProjectile(travel_id=212, launch_id=219),  # bronze_knife_p++
    5662: AmmoProjectile(travel_id=213, launch_id=220),  # iron_knife_p++
    5663: AmmoProjectile(travel_id=214, launch_id=221),  # steel_knife_p++
    5664: AmmoProjectile(travel_id=216, launch_id=223),  # mithril_knife_p++
    5665: AmmoProjectile(travel_id=215, launch_id=222),  # black_knife_p++
    5666: AmmoProjectile(travel_id=217, launch_id=224),  # adamant_knife_p++
    5667: AmmoProjectile(travel_id=218, launch_id=225),  # rune_knife_p++
    6522: AmmoProjectile(travel_id=442),  # tzhaar_throwingring
    8882: AmmoProjectile(travel_id=696),  # dttd_bone_crossbow_bolt
    9140: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_iron
    9141: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_steel
    9142: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril
    9143: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite
    9144: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite
    9236: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_bronze_tipped_opal_enchanted
    9237: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_blurite_tipped_jade_enchanted
    9238: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_iron_tipped_pearl_enchanted
    9240: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_tipped_sapphire_enchanted
    9241: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_tipped_emerald_enchanted
    9242: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_tipped_ruby_enchanted
    9243: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_tipped_diamond_enchanted
    9244: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_tipped_dragonstone_enchanted
    9245: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_tipped_onyx_enchanted
    9287: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_iron_poisoned
    9288: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_steel_poisoned
    9289: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_poisoned
    9290: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_poisoned
    9291: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_poisoned
    9294: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_iron_poisoned+
    9295: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_steel_poisoned+
    9296: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_poisoned+
    9297: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_poisoned+
    9298: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_poisoned+
    9301: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_iron_poisoned++
    9302: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_steel_poisoned++
    9303: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_poisoned++
    9304: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_poisoned++
    9305: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_poisoned++
    9335: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_blurite_tipped_jade
    9337: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_tipped_sapphire
    9338: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_mithril_tipped_emerald
    9339: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_tipped_ruby
    9340: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_adamantite_tipped_diamond
    9341: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_tipped_dragonstone
    9342: AmmoProjectile(travel_id=27),  # xbows_crossbow_bolts_runite_tipped_onyx
    10033: AmmoProjectile(travel_id=908),  # chinchompa_captured
    10034: AmmoProjectile(travel_id=909),  # chinchompa_big_captured
    11212: AmmoProjectile(travel_id=1120, launch_id=1116, double_id=1111),  # dragon_arrow
    11227: AmmoProjectile(travel_id=1120, launch_id=1116, double_id=1111),  # dragon_arrow_p
    11228: AmmoProjectile(travel_id=1120, launch_id=1116, double_id=1111),  # dragon_arrow_p+
    11229: AmmoProjectile(travel_id=1120, launch_id=1116, double_id=1111),  # dragon_arrow_p++
    11230: AmmoProjectile(travel_id=1122, launch_id=1123),  # dragon_dart
    11231: AmmoProjectile(travel_id=1122, launch_id=1123),  # dragon_dart_p
    11233: AmmoProjectile(travel_id=1122, launch_id=1123),  # dragon_dart_p+
    11234: AmmoProjectile(travel_id=1122, launch_id=1123),  # dragon_dart_p++
    11959: AmmoProjectile(travel_id=1272),  # chinchompa_black
    19484: AmmoProjectile(travel_id=1301),  # dragon_javelin
    20849: AmmoProjectile(travel_id=1319, launch_id=1320),  # dragon_thrownaxe
    21326: AmmoProjectile(travel_id=1384, launch_id=1385, double_id=1383),  # amethyst_arrow
    21332: AmmoProjectile(travel_id=1384, launch_id=1385, double_id=1383),  # amethyst_arrow_p
    21334: AmmoProjectile(travel_id=1384, launch_id=1385, double_id=1383),  # amethyst_arrow_p+
    21336: AmmoProjectile(travel_id=1384, launch_id=1385, double_id=1383),  # amethyst_arrow_p++
    21905: AmmoProjectile(travel_id=1468),  # dragon_bolts
    21924: AmmoProjectile(travel_id=1468),  # dragon_bolts_p
    21926: AmmoProjectile(travel_id=1468),  # dragon_bolts_p+
    21928: AmmoProjectile(travel_id=1468),  # dragon_bolts_p++
    21932: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_opal
    21934: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_jade
    21936: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_pearl
    21938: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_topaz
    21940: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_sapphire
    21942: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_emerald
    21944: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_ruby
    21946: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_diamond
    21948: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_dragonstone
    21950: AmmoProjectile(travel_id=1468),  # dragon_bolts_enchanted_onyx
    22634: AmmoProjectile(travel_id=1623, launch_id=1624),  # morrigans_thrownaxe
    22636: AmmoProjectile(travel_id=1620, launch_id=1619),  # morrigans_javelin
    22804: AmmoProjectile(travel_id=28),  # dragon_knife
    22806: AmmoProjectile(travel_id=697),  # dragon_knife_p
    22808: AmmoProjectile(travel_id=697),  # dragon_knife_p+
    22810: AmmoProjectile(travel_id=697),  # dragon_knife_p++
}


# ─── Enchanted bolt proc effects ────────────────────────────────────
# These fire on hit via probability roll, NOT on every shot.
# The spotanim plays on the TARGET when the proc triggers.
BOLT_PROC_EFFECTS: dict[str, BoltProc] = {
    "diamond": BoltProc(target_spotanim_id=758, effect="armour_piercing"),  # XBOWS_DIAMOND_TIPS_SPOTANIM
    "dragonstone": BoltProc(target_spotanim_id=756, effect="dragonfire"),  # XBOWS_DRAGONS_BREATH_SPOT_ANIM
    "emerald": BoltProc(target_spotanim_id=752, effect="poison"),  # XBOWS_MAGICAL_POISON_SPOT_ANIM
    "jade": BoltProc(target_spotanim_id=755, effect="knockback"),  # XBOWS_EARTHS_FURY_SPOT_ANIM
    "onyx": BoltProc(target_spotanim_id=754, effect="life_leech"),  # XBOWS_BLOOD_SACRIFICE_SPOT_ANIM
    "opal": BoltProc(target_spotanim_id=749, effect="extra_ranged_damage"),  # XBOWS_LUCKY_LIGHTENING_STRIKE_SPOT_ANIM
    "pearl": BoltProc(target_spotanim_id=750, effect="extra_water_damage"),  # XBOWS_SEA_CURSE_WATERFALL_SPOT_ANIM
    "ruby": BoltProc(target_spotanim_id=753, effect="blood_forfeit"),  # XBOWS_LIFE_LEACH_SPOT_ANIM
    "sapphire": BoltProc(target_spotanim_id=751, effect="prayer_drain"),  # XBOWS_CLEAR_MIND_GLOWING_SPOT_ANIM
    "topaz": BoltProc(target_spotanim_id=757, effect="magic_drain"),  # XBOWS_DOWN_TO_EARTH_SPOT_ANIM
}


def get_ammo_projectile(obj_id: int) -> AmmoProjectile | None:
    """Look up projectile spotanims for an ammo item."""
    return AMMO_PROJECTILES.get(obj_id)

