# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [6741]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 75                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4.2, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'The walking dead.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 268 > modal denominator 256; total widened
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 268,
        "entries": [
            {"obj": "obj.bones", "weight": 1, "count": 10},   # wiki
            {"obj": "obj.big_bones", "weight": 1, "count": 10},   # wiki
            {"obj": "obj.dragon_bones", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.big_bones", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.dragon_bones", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.dragon_bones", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.big_bones", "weight": 51, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 20, "count": 2},   # wiki
            {"obj": "obj.big_bones", "weight": 15, "count": 6},   # wiki
            {"obj": "obj.bones", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.airrune", "weight": 20, "count": 40},   # wiki
            {"obj": "obj.cosmicrune", "weight": 20, "count": 5},   # wiki
            {"obj": "obj.chaosrune", "weight": 20, "count": 35},   # wiki
            {"obj": "obj.chaosrune", "weight": 15, "count": 50},   # wiki
            {"obj": "obj.fishing_bait", "weight": 24, "count": 27},   # wiki
            {"obj": "obj.fishing_bait", "weight": 40, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 26},   # wiki
            {"shared": "gem", "weight": 14},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}
