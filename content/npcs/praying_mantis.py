# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Praying mantis."""
template = "melee"
npc_ids = [15430, 15431, 15432]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 12, "strength": 12, "defence": 10, "hitpoints": 18, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 15, "dcrush": 5, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Wax on, wax off, grab a butterfly and eat it... Wait, what?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13483   # ti_mantis_stab_attack
block_anim = 13480    # ti_mantis_defend
death_anim = 13481    # ti_mantis_death
death_anim_ticks = 6
extra_anims = {'ti_mantis_slash_attack': 13482}   # db — review for spec use
