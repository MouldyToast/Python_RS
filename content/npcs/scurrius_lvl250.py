# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scurrius — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [7221]
attack_style = 'magic, ranged, melee'        # wiki
# max_hit above is first of wiki "13 (Melee), 14 (Magic), 13 (Ranged), 24 (Rockfall)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 300, "strength": 100, "defence": 100, "hitpoints": 1500, "magic": 100, "ranged": 100}   # wiki
bonuses = {"attbns": 150, "strbns": 10, "amagic": 150, "mbns": 20, "arange": 150, "rngbns": 10, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 10, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2137.5, "category": 'Rats', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 42.5   # wiki
examine = "You're never more than six feet away from one."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10692   # npc_rat_boss_attack_melee_01
block_anim = 10687    # npc_rat_boss_idle_01 (idle fallback)
death_anim = 10705    # npc_rat_boss_death_01
attack_sounds = ['synth_7688', 'synth_7628', 'synth_7678', 'synth_7677', 'synth_7653']
death_sounds = ['synth_7694', 'synth_7718', 'synth_7612', 'synth_7714', 'synth_7732']
extra_anims = {'npc_rat_boss_spawn_01': 10686, 'npc_rat_boss_attack_melee_02': 10693, 'npc_rat_boss_attack_ranged_01': 10694, 'npc_rat_boss_feeding_attack_ranged_01': 10695, 'npc_rat_boss_attack_magic_01': 10696, 'npc_rat_boss_feeding_attack_magic_01': 10697, 'npc_rat_boss_attack_stomp_01': 10698, 'npc_rat_boss_feeding_attack_stomp_01': 10699, 'npc_rat_boss_attack_summon_01': 10700, 'npc_rat_boss_attack_summon_02': 10701, 'npc_rat_boss_feeding_attack_summon_01': 10702, 'npc_rat_boss_feeding_attack_summon_02': 10703, 'npc_rat_boss_enrage_01': 10704, 'npc_rat_boss_enrage_02': 10706}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.raw_rat_meat"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        # VERIFY: weights sum 132 > scraper total 100 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 132,
        "entries": [
            {"obj": "obj.adamant_platebody", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_sq_shield", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 6, "count": "20..50"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 6, "count": "20..50"},   # wiki
            {"obj": "obj.chaosrune", "weight": 6, "count": "70..125"},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "40..90"},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": "10..30"},   # wiki
            {"obj": "obj.trout", "weight": 6, "count": "1..3"},   # wiki
            {"obj": "obj.tuna", "weight": 6, "count": "1..3"},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.lobster", "weight": 6, "count": "1..3"},   # wiki
            {"obj": "obj.1doserangerspotion", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.1dose2strength", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cheese", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "1000..9000"},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 3, "count": "20..35"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": "20..35"},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": "40..70"},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "30..50"},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": "5..15"},   # wiki
            {"obj": "obj.trout", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.tuna", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.lobster", "weight": 3, "count": "1..3"},   # wiki
            {"obj": "obj.shark", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.1doserangerspotion", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.1dose2strength", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cheese", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 25, "clue": "medium"},   # wiki
        {"obj": "obj.rat_boss_spine", "num": 1, "den": 33},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.scurriuspet", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.rat_boss_spine", "num": 1, "den": 33},   # wiki
    ],
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)
