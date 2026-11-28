# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rock Crab."""
template = "melee"
npc_ids = [100, 102]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Crabs', "masters": ['mazchna', 'vannaka', 'chaeldar']}   # wiki
examine = 'No one likes crabs...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1312    # horror_crab_attack
block_anim = 1313     # horror_crab_defend
extra_anims = {'horror_crab_pincer_attack': 2368}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.iron_pickaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.tin_ore", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.oystershell", "weight": 12, "count": 2},   # wiki
            {"obj": "obj.oystershell", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.oysterempty", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.oysterempty", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 36},   # wiki
            {"nothing": True, "weight": 19},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.spinach_roll", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
