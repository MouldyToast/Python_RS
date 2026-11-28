# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Undead Druid — spell caster."""
template = "spell_caster"
npc_ids = [2145]
spell = "fire_wave"          # inferred: cb=105        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "22 (Magic), 11 (Melee)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 60, "strength": 50, "defence": 60, "hitpoints": 140, "magic": 115, "ranged": 0}   # wiki
bonuses = {"attbns": 50, "strbns": 50, "amagic": 100, "mbns": 50, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 30, "dcrush": 80, "dmagic": 140, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 147.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A fallen worshiper of a forgotten religion.'   # wiki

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
        "total": 100,
        "entries": [
            {"obj": "obj.air_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 5, "count": "200..300"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "200..300"},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": "20..30"},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": "50..80"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": "20..30"},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "20..30"},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": "20..30"},   # wiki
            {"obj": "obj.mudrune", "weight": 3, "count": "30..70"},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.cert_eye_of_newt", "weight": 2, "count": "25..30", "noted": True},   # wiki
            {"obj": "obj.cert_cactus_potato", "weight": 2, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 2, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 2, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "1000..5000"},   # wiki
            {"obj": "obj.amulet_of_defence", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.amulet_of_magic", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.amulet_of_strength", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 22, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.hosdun_temple_mask", "num": 1, "den": 1000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.hosdun_moon_page", "num": 1, "den": 20},   # wiki
        {"obj": "obj.hosdun_sun_page", "num": 1, "den": 20},   # wiki
        {"obj": "obj.hosdun_temple_page", "num": 1, "den": 20},   # wiki
        {"obj": "obj.hosdun_grubby_key", "num": 1, "den": 75},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
