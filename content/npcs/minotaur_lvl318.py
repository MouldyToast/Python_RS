# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Minotaur."""
template = "melee"
npc_ids = [12812, 12813]
max_hit = 74                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 300, "strength": 360, "defence": 190, "hitpoints": 225, "magic": 250, "ranged": 120}   # wiki
bonuses = {"attbns": 15, "strbns": 64, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 12, "dstandard": 12, "dheavy": 12}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = "The least milkable cow I've ever seen."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10843   # npc_minotaur_boss_attack_melee
block_anim = 10841    # npc_minotaur_boss_defend
death_anim = 10846    # npc_minotaur_boss_death
death_anim_ticks = 3
attack_sounds = ['synth_8044']
block_sounds = ['synth_8035']
death_sounds = ['synth_8033', 'synth_8036', 'synth_8039', 'synth_8040']
extra_anims = {'npc_minotaur_boss_attack_magic': 10844, 'npc_minotaur_boss_spawn': 10845, 'npc_minotaur_boss_attack_melee_louder': 11747, 'npc_minotaur_boss_death_louder': 11748}   # db — review for spec use
