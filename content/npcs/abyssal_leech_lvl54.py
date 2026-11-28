# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal leech."""
template = "melee"
npc_ids = [12391]
max_hit = 2                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 10, "defence": 30, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 100, "dmagic": 50, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A blood-drinking denizen of the Abyss.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2181    # abyssal_leech_attack
block_anim = 2182     # abyssal_leech_defend
death_anim = 2183     # abyssal_leech_death
death_anim_ticks = 2
