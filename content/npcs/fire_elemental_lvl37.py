# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fire elemental."""
template = "melee"
npc_ids = [14150]
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 35, "strength": 35, "defence": 20, "hitpoints": 40, "magic": 20, "ranged": 20}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A fire elemental.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11947   # fire_minion_attack01
block_anim = 11945    # fire_minion_idle01 (idle fallback)
death_anim = 11957    # fire_minion_death01
death_anim_ticks = 3
attack_sounds = ['synth_10168', 'synth_10173']
death_sounds = ['synth_10178', 'synth_10174']
extra_anims = {'fire_minion_spawn_spotanim': 11955, 'fire_minion_spawn01': 11956, 'fire_minion_death_spotanim': 11958, 'fire_minion_explode_spotanim': 11962}   # db — review for spec use
