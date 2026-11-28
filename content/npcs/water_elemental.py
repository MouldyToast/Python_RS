# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Water elemental."""
template = "melee"
npc_ids = [1370]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 30, "strength": 30, "defence": 30, "hitpoints": 30, "magic": 30, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A water elemental.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1044    # elemental_water_attack
block_anim = 1046     # elemental_water_defend
death_anim = 1048     # elemental_water_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.vial_water"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 13, "count": 15},   # wiki
            {"obj": "obj.naturerune", "weight": 9, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 36, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42},   # wiki
            {"obj": "obj.staff_of_water", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 14},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
}
