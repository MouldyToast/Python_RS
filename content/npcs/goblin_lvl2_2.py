# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goblin."""
template = "melee"
npc_ids = [5192, 5193, 5204, 5205, 5206, 5207, 5208]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 3, "strength": 1, "defence": 4, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -21, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -15, "dslash": -15, "dcrush": -15, "dmagic": -15, "dlight": -15, "dstandard": -15, "dheavy": -15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'An ugly green creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6188    # slice_surface_goblin_squat_attack_spear
block_anim = 6183     # slice_surface_goblin_defend
death_anim = 6182     # slice_surface_goblin_death
death_anim_ticks = 3
extra_anims = {'slice_surface_goblin_squat_unarmed_attack': 6184, 'slice_surface_goblin_squat_ready_spear': 6186, 'slice_surface_goblin_squat_walk_spear': 6187, 'slice_surface_goblin_squat_spear_attack_shield': 6199, 'slice_surface_goblin_squat_shield_spear_ready': 6200}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bronze_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bronze_spear", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.mindrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.bodyrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.bronze_javelin", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 34, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 13, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 16},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 24},   # wiki
            {"nothing": True, "weight": 8},   # wiki
            {"obj": "obj.hammer", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.slice_goblin_history_book", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.goblin_armour", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.grapes", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.red_cape", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_goblin_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_goblin", "num": 1, "den": 30},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 80, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
    ],
}
