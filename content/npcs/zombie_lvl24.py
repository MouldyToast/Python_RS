# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 3980, 3981]
max_hit = 3                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 19, "strength": 21, "defence": 16, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 7, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 9, "dslash": 8, "dcrush": 12, "dmagic": 10, "dlight": 11, "dstandard": 11, "dheavy": 11}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 30.0, "category": 'Zombies', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'The walking dead.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 158 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 158,
        "entries": [
            {"obj": "obj.iron_mace", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bronze_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 18},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 26},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 26, "count": 7},   # wiki
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.tinderbox", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 30},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
