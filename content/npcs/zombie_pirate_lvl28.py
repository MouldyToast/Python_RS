# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie pirate."""
template = "melee"
npc_ids = [13490, 13491]
max_hit = 2                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 30, "strength": 15, "defence": 20, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Zombies, Pirates', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Aaaargh, me hearty!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        # VERIFY: weights sum 1638 > scraper total 1260 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 1638,
        "entries": [
            {"obj": "obj.bloodrune", "weight": 4, "count": "30..60"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.mindrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.battlestaff", "weight": 8, "count": "1..3"},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_sword", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.blighted_sack_icebarrage", "weight": 12, "count": "10..30"},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_mantaray", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_karambwan", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_4dose2restore", "weight": 12, "count": "1..3", "noted": True},   # wiki
            {"nothing": True, "weight": 189},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": "1000..8000"},   # wiki
            {"obj": "obj.zombie_pirate_wildy_key", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.adamant_seed", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.mcannonball", "weight": 12, "count": "20..100"},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "30..60"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.mindrune", "weight": 4, "count": "30..90"},   # wiki
            {"obj": "obj.battlestaff", "weight": 8, "count": "1..3"},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_sword", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.blighted_sack_icebarrage", "weight": 12, "count": "10..30"},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_mantaray", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_karambwan", "weight": 12, "count": "5..15", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_4dose2restore", "weight": 12, "count": "1..3", "noted": True},   # wiki
            {"nothing": True, "weight": 1071},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": "1000..8000"},   # wiki
            {"obj": "obj.zombie_pirate_wildy_key", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.adamant_seed", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.mcannonball", "weight": 12, "count": "20..100"},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 12, "count": "5..15", "noted": True},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.wilderness_blip_blocking_scroll", "num": 1, "den": 20000},   # wiki
            {"obj": "obj.wilderness_blip_blocking_scroll", "num": 3, "den": 200000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
