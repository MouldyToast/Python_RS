# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave bug."""
template = "melee"
npc_ids = [483]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 82, "strength": 80, "defence": 84, "hitpoints": 93, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 72, "dslash": 59, "dcrush": 35, "dmagic": 25, "dlight": 95, "dstandard": 95, "dheavy": 95}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 93.0, "category": 'Cave Bugs', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A big, smelly cave dweller.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6079    # monalisk_cave_bug_attack
block_anim = 6080     # monalisk_cave_bug_defend

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.water_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 15, "count": "1..10"},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": "1..170"},   # wiki
            {"obj": "obj.waterrune", "weight": 14, "count": "1..15"},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": "1..170"},   # wiki
            {"obj": "obj.firerune", "weight": 13, "count": "1..20"},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": "1..170"},   # wiki
            {"obj": "obj.coins", "weight": 14, "count": "1..40"},   # wiki
            {"obj": "obj.dorgesh_swamp_weed", "weight": 31, "count": "1..4"},   # wiki
            {"obj": "obj.dorgesh_swamp_weed", "weight": 10, "count": "5..8"},   # wiki
            {"shared": "herb", "weight": 19},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
