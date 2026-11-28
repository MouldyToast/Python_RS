# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Kendal."""
template = "melee"
npc_ids = [1377, 1378, 6383]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 65, "strength": 65, "defence": 60, "hitpoints": 50, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 5, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": -10, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Is that a bear... or a man?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1760    # bearsuit_attack
block_anim = 1758     # bearsuit_defend
death_anim = 1759     # bearsuit_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.mdaughter_bear_helmet"},   # wiki
    ],
}
