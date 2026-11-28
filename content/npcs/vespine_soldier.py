# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vespine soldier."""
template = "melee"
npc_ids = [7538, 7539]
max_hit = 20                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 225, "strength": 225, "defence": 60, "hitpoints": 150, "magic": 60, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": -8, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": -8, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 30, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 15}   # wiki — poisons the player on hit
examine = 'A soldier of Queen Vespula.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7450    # vespula_attack_ranged
block_anim = 7451     # vespula_defend
death_anim = 7458     # vespula_death_walking
death_anim_ticks = 2
attack_sounds = ['synth_385']
extra_anims = {'vespula_attack_melee_flying': 7454, 'vespula_attack_ranged_flying': 7455, 'vespula_defend_flying': 7456, 'vespula_death_flying': 7459}   # db — review for spec use
