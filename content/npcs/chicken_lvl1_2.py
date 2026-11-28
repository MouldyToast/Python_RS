# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chicken."""
template = "melee"
npc_ids = [10498, 10499]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3.0, "category": 'Birds'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5387    # lore_chicken_attack
block_anim = 5388     # lore_chicken_defend
death_anim = 5389     # lore_chicken_death
death_anim_ticks = 6

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_chicken"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.feather", "weight": 64, "count": 5},   # wiki
            {"obj": "obj.feather", "weight": 32, "count": 15},   # wiki
            {"nothing": True, "weight": 32},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 300, "clue": "beginner"},   # wiki
    ],
}
