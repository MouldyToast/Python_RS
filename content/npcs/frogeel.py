# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frogeel."""
template = "melee"
npc_ids = [3600]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 91, "strength": 89, "defence": 90, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Is it a frog, or is it an eel?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5842    # tol_frogeel_attack
block_anim = 5843     # tol_frogeel_defend
death_anim = 5841     # tol_frogeel_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_cave_eel", "count": "5..10"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.tol_plain_sack", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_tea", "num": 1, "den": 10},   # wiki
        ],
    },
}
