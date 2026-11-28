# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ocelot."""
template = "melee"
npc_ids = [14545, 14546, 14547]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 10)   # wiki
stats = {"attack": 30, "strength": 25, "defence": 30, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Its intricate patterns make it the most beautiful cat in all of Varlamore.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12496   # npc_ocelot_combat_melee
block_anim = 12495    # npc_ocelot_combat_idle (idle fallback)
death_anim = 12497    # npc_ocelot_combat_death
death_anim_ticks = 4
attack_sounds = ['synth_10484']
death_sounds = ['synth_7866']

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}
