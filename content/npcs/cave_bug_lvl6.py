# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave bug."""
template = "melee"
npc_ids = [481]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 6, "strength": 5, "defence": 6, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 5, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Cave Bugs', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A nasty crawling critter.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6079    # monalisk_cave_bug_attack
block_anim = 6080     # monalisk_cave_bug_defend

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 8},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.unidentified_guam", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.unicorn_horn_dust", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.snape_grass", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.red_spiders_eggs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.tinderbox", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.candle_lantern_empty", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.unlit_candle", "weight": 5, "count": 1},   # wiki
            {"nothing": True, "weight": 48},   # wiki
            {"shared": "herb", "weight": 23},   # wiki
        ],
    },
}
