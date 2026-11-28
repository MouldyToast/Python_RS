# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chasm Crawler."""
template = "melee"
npc_ids = [14031]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 64, "strength": 59, "defence": 55, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 41, "dslash": 43, "dcrush": 23, "dmagic": 24, "dlight": 40, "dstandard": 20, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 600.0, "category": 'Cave Crawlers', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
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
            {"obj": "obj.bronze_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "3..4", "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 12, "rolls": 3},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 9, "rolls": 3},   # wiki
            {"obj": "obj.vial_water", "weight": 13, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.white_berries", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.unicorn_horn_dust", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.red_spiders_eggs", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.snape_grass", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 3, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 8, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 29, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 10, "rolls": 3},   # wiki
            {"nothing": True, "weight": 29},   # wiki
            {"shared": "seed", "weight": 26},   # wiki
            {"shared": "herb", "weight": 22},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            # {"num": 1, "den": 729},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
        ],
    },
}
