# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Molanisk."""
template = "melee"
npc_ids = [1]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 60)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 50, "hitpoints": 52, "magic": 0, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 45, "dslash": 45, "dcrush": 35, "dmagic": 30, "dlight": 55, "dstandard": 55, "dheavy": 55}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 52.0, "category": 'Molanisks', "masters": ['vannaka']}   # wiki
examine = "A strange mole-like being.<br/>'''When on the wall''': That white dot looks like an eye!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6012    # monalisk_creature_attack
block_anim = 6013     # monalisk_creature_defend
death_anim = 6014     # monalisk_creature_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": "1..14"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": "1..5"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": "1..7"},   # wiki
            {"obj": "obj.mudrune", "weight": 2, "count": "1..15"},   # wiki
            {"obj": "obj.dorgesh_swamp_weed", "weight": 37, "count": "1..4"},   # wiki
            {"obj": "obj.dorgesh_swamp_weed", "weight": 10, "count": "5..8"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1..75"},   # wiki
            {"obj": "obj.mole_claw", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 32},   # wiki
            {"shared": "gem", "weight": 7},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
