# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hoop Snake."""
template = "melee"
npc_ids = [7802]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 17                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 15, "strength": 10, "defence": 20, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Must catch the tail.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7685    # fossil_npc_hoopsnake_attack
block_anim = 7686     # fossil_npc_hoopsnake_defend

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 10,
        "entries": [
            {"obj": "obj.village_snake_hide", "weight": 3, "count": 1},   # wiki
        ],
    },
}
