# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Armoured zombie."""
template = "ranged"
npc_ids = [14118, 14119, 14120, 14121, 14122]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 106, "strength": 94, "defence": 68, "hitpoints": 95, "magic": 1, "ranged": 94}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 110.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "This is a rotten one.<br/>This one sure looks grave.<br/>It hasn't quite got round to dying."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5568    # zombie_update_attack_normal
block_anim = 5567     # zombie_update_defend_normal
death_anim = 5569     # zombie_update_death_normal
death_anim_ticks = 4
extra_anims = {'zombie_update_ready_normal': 5565, 'zombie_update_walk_normal': 5566, 'zombie_update_attack_weapon': 5571, 'zombie_update_defend_weapon': 5574, 'zombie_update_death_weapon': 5575, 'zombie_update_attack_dragging': 5578, 'zombie_update_defend_dragging': 5579, 'zombie_update_death_dragging': 5580, 'zombie_update_attack_champion': 5581, 'zombie_update_walk_left_normal': 5788, 'zombie_update_walk_right_normal': 5789, 'zombie_update_thrawl_spawn': 9046, 'zombie_update_crawl_normal': 10111, 'zombie_update_run_normal': 10112, 'zombie_update_ready_normal_alt': 10726, 'zombie_update_ready_normal_thrall': 13675, 'zombie_update_walk_normal_thrall': 13676, 'zombie_update_walk_left_normal_thrall': 13677, 'zombie_update_walk_right_normal_thrall': 13678, 'zombie_update_death_normal_thrall': 13680, 'zombie_update_attack_normal_thrall': 13681, 'zombie_update_defend_normal_thrall': 13682, 'zombie_update_thrawl_spawn_raised': 13685}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity '~1/100'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.cosmicrune", "weight": 3, "count": "15..30"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "6..16"},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": "6..14"},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": "15..30"},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "6..14"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 11, "count": "20..50", "noted": True},   # wiki
            {"obj": "obj.rune_arrow", "weight": 8, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "20..30"},   # wiki
            {"obj": "obj.coins", "weight": 30, "count": "200..600"},   # wiki
            {"obj": "obj.cert_woodplank", "weight": 5, "count": 12, "noted": True},   # wiki
            {"obj": "obj.cert_plank_oak", "weight": 6, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_plank_teak", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_eye_of_newt", "weight": 1, "count": "4..8", "noted": True},   # wiki
            {"obj": "obj.rune_mace", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 1, "count": 6},   # wiki
            {"shared": "herb", "weight": 45},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.zombie_helmet_broken", "num": 1, "den": 600},   # wiki
        {"obj": "obj.zombie_axe_broken", "num": 1, "den": 600},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}
