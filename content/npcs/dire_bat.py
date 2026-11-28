# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dire bat."""
template = "melee"
npc_ids = [15757]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 300, "strength": 50, "defence": 160, "hitpoints": 90, "magic": 160, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 15, "dcrush": 10, "dmagic": 20, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A nasty fluffy thing with wings.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14012   # npc_bat_dire_attack_melee_01
block_anim = 14011    # npc_bat_dire_idle_01 (idle fallback)
death_anim = 14013    # npc_bat_dire_death_01
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bat_bones"},   # cache param_46 (= wiki)
    ],
}
