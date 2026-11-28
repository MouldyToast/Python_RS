# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice elemental."""
template = "melee"
npc_ids = [14151]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 30, "strength": 30, "defence": 30, "hitpoints": 40, "magic": 30, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An ice elemental.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11950   # ice_minion_attack01
block_anim = 11948    # ice_minion_idle01 (idle fallback)
death_anim = 11951    # ice_minion_death01
death_anim_ticks = 3
attack_sounds = ['synth_10183', 'synth_10166']
death_sounds = ['synth_10182']
extra_anims = {'ice_minion_death_spotanim': 11952, 'ice_minion_spawn_spotanim': 11953, 'ice_minion_spawn01': 11954, 'ice_minion_explode_spotanim': 11960}   # db — review for spec use
