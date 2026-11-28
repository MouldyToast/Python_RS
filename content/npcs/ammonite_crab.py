# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ammonite Crab."""
template = "melee"
npc_ids = [7799]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Praise Helix!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1312    # horror_crab_attack
block_anim = 1313     # horror_crab_defend
extra_anims = {'horror_crab_pincer_attack': 2368}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 129 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.seaweed"},   # cache param_46 (no wiki 100% section)
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.iron_pickaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.fossil_numulite", "weight": 29, "count": 4},   # wiki
            {"obj": "obj.fossil_numulite", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.fossil_numulite", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.fossil_volcanic_ash", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.oystershell", "weight": 12, "count": 2},   # wiki
            {"obj": "obj.oystershell", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 8, "count": "1..2"},   # wiki
            {"obj": "obj.oysterempty", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.oysterempty", "weight": 1, "count": 3},   # wiki
            {"nothing": True, "weight": 18},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.fossil_calcite", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fossil_pyrophosphite", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.seaweed_seed", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
