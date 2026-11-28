# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rockslug."""
template = "melee"
npc_ids = [421, 422, 14423]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 22, "strength": 27, "defence": 27, "hitpoints": 27, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 27.0, "category": 'Rockslugs', "masters": ['mazchna']}   # wiki
examine = 'The slime of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1567    # rockslug_attack
block_anim = 1565     # rockslug_defend
death_anim = 1568     # rockslug_death
death_anim_ticks = 2

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 30, "count": 5},   # wiki
            {"obj": "obj.earthrune", "weight": 4, "count": 42},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.coal", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 22, "count": 1},   # wiki
            {"obj": "obj.bronze_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.mithril_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dwarven_stout", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.hammer", "weight": 10, "count": 1},   # wiki
            {"shared": "seed", "weight": 9},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_gloves_light", "num": 1, "den": 512},   # wiki
        ],
    },
}
