# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [2507, 2508, 2509]
max_hit = 5                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 55, "strength": 40, "defence": 48, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 7, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 19, "dslash": 18, "dcrush": 0, "dmagic": 20, "dlight": 21, "dstandard": 21, "dheavy": 21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Zombies', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'The walking dead.'   # wiki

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
        "total": 100,
        "entries": [
            {"obj": "obj.steel_arrow", "weight": 20, "count": "5..14"},   # wiki
            {"obj": "obj.bodyrune", "weight": 10, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "5..84"},   # wiki
            {"obj": "obj.beer", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.ashes", "weight": 4, "count": 1},   # wiki
            {"nothing": True, "weight": 40},   # wiki
            {"shared": "herb", "weight": 4},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
