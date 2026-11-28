# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cockathrice."""
template = "melee"
npc_ids = [7393]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 63, "strength": 78, "defence": 78, "hitpoints": 95, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 20, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 950.0, "category": 'Cockatrice', "masters": ['mazchna', 'vannaka']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Careful where he puts that beak!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1562    # cockatrice_attack
block_anim = 1560     # cockatrice_defend
death_anim = 1563     # cockatrice_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_sword", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_dagger", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.iron_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.iron_javelin", "weight": 1, "count": 5, "rolls": 3},   # wiki
            {"obj": "obj.steel_longsword", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 4, "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 6, "rolls": 3},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 7, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": 15, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 5, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 28, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 62, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 21, "count": 1, "rolls": 3},   # wiki
            {"nothing": True, "weight": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_boots_light", "num": 1, "den": 512, "rolls": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 10, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.poh_trophydrop_cockatrice", "num": 1, "den": 1000},   # wiki
    ],
}
