# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Crawler."""
template = "melee"
npc_ids = [12539]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 64, "strength": 59, "defence": 55, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
slayer = {"category": 'Cave Crawlers', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
poisonous = {"damage": 12}   # wiki — poisons the player on hit
examine = 'A dangerous looking beast.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 227     # crawler_attack
block_anim = 1504     # crawler_parry
death_anim = 228      # crawler_death
death_anim_ticks = 1

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "3..4", "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 12, "rolls": 9},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 9, "rolls": 9},   # wiki
            {"obj": "obj.vial_water", "weight": 13, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.white_berries", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.unicorn_horn_dust", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.red_spiders_eggs", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.snape_grass", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 8, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 29, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 10, "rolls": 9},   # wiki
            {"nothing": True, "weight": 29},   # wiki
            {"shared": "seed", "weight": 26},   # wiki
            {"shared": "herb", "weight": 22},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 40, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 40, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 40, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 40, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 40, "count": "60..150", "noted": True},   # wiki
        ],
    },
}
