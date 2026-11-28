# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goblin guard."""
template = "melee"
npc_ids = [5369]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 250                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 32, "strength": 37, "defence": 37, "hitpoints": 43, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 8, "strbns": 5, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 4, "dslash": 6, "dcrush": 6, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 43.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = "He doesn't look like he'd trust his own mother."   # wiki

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
            {"obj": "obj.bronze_sq_shield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bronze_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bodyrune", "weight": 5, "count": 7},   # wiki
            {"obj": "obj.waterrune", "weight": 6, "count": 6},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.bolt", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 1},   # wiki
            {"nothing": True, "weight": 38},   # wiki
            {"obj": "obj.hammer", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.slice_goblin_history_book", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.goblin_armour", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.chefs_hat", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brass_necklace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.air_talisman", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_goblin_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_goblin", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 64, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
    ],
}
