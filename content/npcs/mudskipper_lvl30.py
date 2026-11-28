# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mudskipper."""
template = "melee"
npc_ids = [4820]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 10                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 29, "strength": 29, "defence": 26, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Not the most beautiful fish in the sea.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3433    # mudskipper_attack
block_anim = 3434     # mudskipper_block
death_anim = 3435     # mudskipper_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.hundred_pirate_mudskipper_hide"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.oystershell", "weight": 22, "count": 1},   # wiki
        ],
    },
}
