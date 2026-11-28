# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Magic axe."""
template = "melee"
npc_ids = [2844, 7269]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 38, "strength": 38, "defence": 29, "hitpoints": 44, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 5, "dcrush": 15, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 44.0, "category": 'Magic Axes', "masters": ['krystilia']}   # wiki
examine = 'A magic axe with a mind of its own.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 185     # magicaxe_attack
block_anim = 186      # magicaxe_block
death_anim = 188      # magicaxe_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.iron_battleaxe"},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.iron_battleaxe", "weight": 475, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 256, "clue": "medium"},   # wiki
    ],
}
