# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [6459]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 72, "strength": 73, "defence": 62, "hitpoints": 73, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 73.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Somebody tell him he's already dead!"   # wiki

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
            {"obj": "obj.steel_warhammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.willow_shortbow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bronze_thrownaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.leather_boots", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_spear_p++", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_plateskirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_arrow", "weight": 3, "count": 11},   # wiki
            {"obj": "obj.steel_dart", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 52},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 298},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 67},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 135},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 27},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 95},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 132},   # wiki
            {"obj": "obj.knife", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.cup_of_tea", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 14, "noted": True},   # wiki
            {"obj": "obj.3doserangerspotion", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.nails_rune", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.fire_orb", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.gold_necklace", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.holy_symbol_mould", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.limestonebrick", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.tinderbox", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.magic_logs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.ring_of_dueling_3", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.garlic", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
