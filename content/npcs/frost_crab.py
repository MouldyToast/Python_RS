# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frost Crab."""
template = "melee"
npc_ids = [13789, 13791]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -50, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'No one likes crabs...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1312    # horror_crab_attack
block_anim = 1313     # horror_crab_defend
extra_anims = {'horror_crab_pincer_attack': 2368}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 182 > modal denominator 180; total widened
drops = {
    "main": {
        "total": 182,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.iron_pickaxe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 39, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 24},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 36},   # wiki
            {"obj": "obj.waterrune", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.tin_ore", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.copper_ore", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.iron_ore", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.chisel", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.bucket_water", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.spinach_roll", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.softclay", "weight": 4, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.frozen_tear", "num": 1, "den": 90, "count": 5},   # wiki
        # {"num": 1, "den": 1354},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
