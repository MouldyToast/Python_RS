# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jubster."""
template = "melee"
npc_ids = [3604]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 82, "strength": 78, "defence": 81, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A jubbly bird with claws.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6800    # jubbly_update_attack
block_anim = 6802     # jubbly_update_defend
death_anim = 6801     # jubbly_update_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.100_jubbly_meat_raw", "count": "3..7"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.tol_gold_sack", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_tea", "num": 1, "den": 10},   # wiki
        ],
    },
}
