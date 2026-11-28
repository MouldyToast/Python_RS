# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Earth elemental."""
template = "melee"
npc_ids = [1366, 1367]
max_hit = 4                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 20, "strength": 35, "defence": 35, "hitpoints": 35, "magic": 10, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An earth elemental.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4868    # earth_elemental_rework_attack
block_anim = 4869     # earth_elemental_rework_defend
death_anim = 4870     # earth_elemental_rework_death
death_anim_ticks = 5

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Rock (elemental)'
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 13, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 9, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 36, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42},   # wiki
            {"obj": "obj.staff_of_earth", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 14},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
}
