# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Swamp Crab."""
template = "melee"
npc_ids = [8297, 8298]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 50, "hitpoints": 75, "magic": 50, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 100, "dmagic": 100, "dlight": -55, "dstandard": -55, "dheavy": -55}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
examine = 'No one likes crabs...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1312    # horror_crab_attack
block_anim = 1313     # horror_crab_defend
extra_anims = {'horror_crab_pincer_attack': 2368}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.mortmyremushroom", "count": 3},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.bronze_axe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.iron_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.logs", "weight": 4, "count": 8},   # wiki
            {"obj": "obj.oak_logs", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.tin_ore", "weight": 4, "count": 4},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.willow_logs", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.mortmyremushroom", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.yew_logs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": "4..10"},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 42},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 120},   # wiki
            {"obj": "obj.seaweed", "weight": 4, "count": "2..8"},   # wiki
            {"obj": "obj.knife", "weight": 29, "count": 4},   # wiki
            {"obj": "obj.chisel", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.hollow_bark", "weight": 9, "count": "1..2"},   # wiki
            {"obj": "obj.spinach_roll", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 96, "clue": "easy"},   # wiki
    ],
}
