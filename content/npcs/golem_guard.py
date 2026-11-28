# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Golem guard."""
template = "melee"
npc_ids = [14125]
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 170, "strength": 170, "defence": 100, "hitpoints": 150, "magic": 170, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 180, "dslash": 200, "dcrush": 20, "dmagic": 40, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A rocky horror.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10776   # coa_stone_golem_attack
block_anim = 10777    # coa_stone_golem_defend
death_anim = 10779    # coa_stone_golem_death
death_anim_ticks = 4
attack_sounds = ['synth_9837', 'synth_9841']
block_sounds = ['synth_9832', 'synth_9834']
death_sounds = ['synth_9835', 'synth_9836']
