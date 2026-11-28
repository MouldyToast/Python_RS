# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Maniacal monkey."""
template = "melee"
npc_ids = [6803]
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 65.0, "category": 'Monkeys'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 220     # monkey_attack
block_anim = 221      # monkey_block
death_anim = 223      # monkey_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.mm_small_ninja_monkey_bones"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.maple_shortbow", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.plank_oak", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.unidentified_guam", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.banana", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow_p++", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.2doseantipoison", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.1doseprayerrestore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rope", "weight": 1, "count": 1},   # wiki
        ],
    },
}
