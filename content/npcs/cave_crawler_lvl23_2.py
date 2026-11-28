# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave crawler."""
template = "melee"
npc_ids = [406, 407, 408, 409]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 22, "strength": 18, "defence": 18, "hitpoints": 22, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 5, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 22.0, "category": 'Cave Crawlers', "masters": ['turael', 'spria', 'mazchna']}   # wiki
poisonous = {"damage": 8}   # wiki — poisons the player on hit
examine = 'A spiky crawling critter.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 227     # crawler_attack
block_anim = 1504     # crawler_parry
death_anim = 228      # crawler_death
death_anim_ticks = 1

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Frozen tear' rarity=''
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "3..4"},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 9},   # wiki
            {"obj": "obj.vial_water", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.white_berries", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.unicorn_horn_dust", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.red_spiders_eggs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.snape_grass", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 29},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 10},   # wiki
            {"nothing": True, "weight": 29},   # wiki
            {"shared": "seed", "weight": 26},   # wiki
            {"shared": "herb", "weight": 22},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        # {"num": 1, "den": 1024},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
}
