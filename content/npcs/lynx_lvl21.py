# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lynx."""
template = "melee"
npc_ids = [11068]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 16, "defence": 18, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "Who's a good kitty?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9092    # npc_lynx_combat_melee
block_anim = 9091     # npc_lynx_combat_idle (idle fallback)
death_anim = 9093     # npc_lynx_combat_death
death_anim_ticks = 4
extra_anims = {'npc_lynx_combat_spawn': 9094}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}
