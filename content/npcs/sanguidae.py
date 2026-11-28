# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sanguidae."""
template = "melee"
npc_ids = [15756, 16223, 16224, 16225]
max_hit = 10                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 200, "strength": 90, "defence": 30, "hitpoints": 10, "magic": 30, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 5, "dcrush": 10, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A flying blood sucker.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14162   # myq6_sanguidae_attack_01
block_anim = 14161    # myq6_sanguidae_idle_01 (idle fallback)
death_anim = 14164    # myq6_sanguidae_death
death_anim_ticks = 3
extra_anims = {'myq6_sanguidae_spawn': 14165}   # db — review for spec use
