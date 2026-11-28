# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Moss Giant."""
template = "melee"
npc_ids = [8736]
max_hit = 14                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'melee, magic'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 60, "strength": 60, "defence": 60, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 66, "strbns": 62, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'Moss Giants', "masters": ['vannaka']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Bigger than your average moss giant.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4658    # giant_update_moss_attack
block_anim = 4657     # giant_update_moss_defend
death_anim = 4659     # giant_update_moss_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_sq_shield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": "10..25"},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": "40..80"},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": "40..80"},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": "10..30"},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": "6..25"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": "10..25"},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 1, "count": "20..30"},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 2, "count": "10..15"},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": "10..20"},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": "6..10"},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 60},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "100..1000"},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "500..1500"},   # wiki
            {"obj": "obj.mithril_bar", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 1, "count": "2..6"},   # wiki
            {"obj": "obj.spinach_roll", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_moss_giant_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 24},   # wiki
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 200, "clue": "hard"},   # wiki
        {"obj": "obj.mossy_key", "num": 1, "den": 120},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
