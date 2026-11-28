# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Swordchick."""
template = "melee"
npc_ids = [3603]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 41, "strength": 42, "defence": 45, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Definitely not a chicken or a swordfish.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5387    # lore_chicken_attack
block_anim = 5388     # lore_chicken_defend
death_anim = 5389     # lore_chicken_death
death_anim_ticks = 6

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.feather", "count": "10..40"},   # wiki
    ],
    "main": {
        "total": 10,
        "entries": [
            {"obj": "obj.tol_tea", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_black_sack", "num": 3, "den": 20},   # wiki
        ],
    },
}
