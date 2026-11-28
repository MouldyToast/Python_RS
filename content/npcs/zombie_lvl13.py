# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [26, 27, 28, 29, 30, 31, 32, 34, 37, 38, 39, 40, 41]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 8, "strength": 9, "defence": 10, "hitpoints": 22, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 22.0, "category": 'Zombies', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Dead man walking.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 153 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 153,
        "entries": [
            {"obj": "obj.bronze_med_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bronze_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 7, "count": 5},   # wiki
            {"obj": "obj.bodyrune", "weight": 5, "count": 6},   # wiki
            {"obj": "obj.mindrune", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.airrune", "weight": 4, "count": 13},   # wiki
            {"obj": "obj.iron_arrow", "weight": 4, "count": 8},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 6},   # wiki
            {"obj": "obj.coins", "weight": 36, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 18},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 13},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 28},   # wiki
            {"obj": "obj.fishing_bait", "weight": 37, "count": 5},   # wiki
            {"nothing": True, "weight": 8},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 25},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
