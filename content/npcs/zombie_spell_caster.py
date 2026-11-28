# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie — spell caster."""
template = "spell_caster"
npc_ids = [8069]
spell = "fire_wave"          # inferred: wiki max_hit=19        VERIFY
max_hit = 19                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 160, "strength": 1, "defence": 62, "hitpoints": 54, "magic": 180, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 20, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 30, "dcrush": 35, "dmagic": 20, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 54.1, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'The walking dead.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 120,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.cosmicrune", "weight": 6, "count": 12},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 8},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mithril_bar", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 80},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 45},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "100..200"},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "seed", "weight": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.opal_bolttips", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_jade", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_redtopaz", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.pearl_bolttips", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "num": 5, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_ruby", "num": 6, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_diamond", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "num": 6, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "num": 3, "den": 6720, "count": "4..10"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
