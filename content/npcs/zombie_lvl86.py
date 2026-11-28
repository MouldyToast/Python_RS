# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [6461]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 74, "strength": 80, "defence": 71, "hitpoints": 76, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 76.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Can't a body get any rest around here?"   # wiki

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
            {"obj": "obj.adamant_spear", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_pickaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.leather_gloves", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bronze_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_axe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bronze_javelin", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.adamant_arrow_p+", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mistrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.lavarune", "weight": 2, "count": 8},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 22, "count": 17},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 82},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 154},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 78},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 55},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 112},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 410},   # wiki
            {"obj": "obj.nails_black", "weight": 5, "count": 8},   # wiki
            {"obj": "obj.cert_hard_leather", "weight": 5, "count": 2, "noted": True},   # wiki
            {"obj": "obj.fishing_bait", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.cert_dwellberries", "weight": 2, "count": 4, "noted": True},   # wiki
            {"obj": "obj.pestle_and_mortar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.white_berries", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.pot_of_cream", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
