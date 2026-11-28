# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Obor."""
template = "ranged"
npc_ids = [7416]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "22 (Melee), 26 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 90, "strength": 100, "defence": 60, "hitpoints": 120, "magic": 1, "ranged": 120}   # wiki
bonuses = {"attbns": 100, "strbns": 68, "amagic": 0, "mbns": 0, "arange": 100, "rngbns": 65, "dstab": 35, "dslash": 40, "dcrush": 45, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 129.0, "category": 'Hill Giants', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'He looks very dangerous.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.giant_bones"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        # VERIFY: weights sum 254 > scraper total 135 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 254,
        "entries": [
            {"obj": "obj.iron_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 14, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 52},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 88},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 1},   # wiki
            {"obj": "obj.iron_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 14, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 52},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 88},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 1},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.hillgiant_boss_key", "num": 1, "den": 16},   # wiki
            {"obj": "obj.hillgiant_boss_key", "num": 1, "den": 16},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 50, "clue": "beginner"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 50, "clue": "beginner"},   # wiki
    ],
}
