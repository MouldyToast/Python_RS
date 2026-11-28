# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [6453, 7486]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 47, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Why don't zombies ever wash?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platelegs", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.bronze_battleaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_knife", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.staff_of_air", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 4},   # wiki
            {"obj": "obj.mudrune", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.mcannonball", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.steel_arrow", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.firerune", "weight": 3, "count": 12},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 8},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 19},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 33},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 60},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 86},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 37},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 54},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 126},   # wiki
            {"obj": "obj.bowl_water", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.1dosefisherspotion", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.pot_flour", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.potlid", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.nails", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.plantpot_empty", "weight": 3, "count": 1},   # wiki
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.plank_oak", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rooftile", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unholy_symbol_mould", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.earth_orb", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
