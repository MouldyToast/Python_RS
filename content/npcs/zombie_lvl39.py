# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie."""
template = "melee"
npc_ids = [880]
max_hit = 4                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 30, "strength": 30, "defence": 30, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A human zombie.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 299     # zombie_attack
block_anim = 300      # zombie_block
death_anim = 302      # zombie_death
death_anim_ticks = 1
extra_anims = {'zombie_torso_death': 2817, 'zombie_head_death': 2819, 'zombie_death_melt': 2820, 'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_defend_normal': 5567, 'zombie_update_attack_normal': 5568, 'zombie_update_death_normal': 5569, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.zogre_brentle_vahn_backpack"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
