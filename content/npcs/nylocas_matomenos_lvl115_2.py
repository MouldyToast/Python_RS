# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nylocas Matomenos."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8366, 10828]
max_hit = 11                    # wiki
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 15)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 100, "hitpoints": 100, "magic": 100, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Dripping with blood.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1040    # elemental_air_attack
block_anim = 1030     # elemental_fire_defend
death_anim = 8097     # elemental_death
death_anim_ticks = 2
death_sounds = ['synth_3980', 'synth_3289', 'synth_3984']
extra_anims = {'elemental_fire_ready': 1027, 'elemental_fire_walk': 1028, 'elemental_fire_attack': 1029, 'elemental_fire_death': 1031, 'elemental_fire_summon': 1032, 'elemental_earth_attack': 1035, 'elemental_earth_defend': 1036, 'elemental_earth_death': 1037, 'elemental_air_death': 1041, 'elemental_air_defend': 1042, 'elemental_water_attack': 1044, 'elemental_water_defend': 1046, 'elemental_water_death': 1048, 'elemental_spawn': 8098}   # db — review for spec use
