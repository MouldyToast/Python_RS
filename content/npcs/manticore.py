# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Manticore."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12818]
attack_rate = 10                # cache param_14
attack_style = 'melee, ranged, magic'        # wiki
# max_hit above is first of wiki "31 (Melee), 36 (Ranged), 31 (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 300, "strength": 300, "defence": 250, "hitpoints": 250, "magic": 300, "ranged": 350}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 10, "dlight": 25, "dstandard": 25, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "He's smiling at you!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10868   # npc_manticore_01_triple_charge
block_anim = 10863    # npc_manticore_01_idle (idle fallback)
death_anim = 10866    # npc_manticore_01_death
attack_sounds = ['synth_8381', 'synth_8384', 'synth_8376', 'synth_8393', 'synth_8395']
death_sounds = ['synth_8373', 'synth_8407', 'synth_8396', 'synth_8403']
extra_anims = {'npc_manticore_01_death_explode': 10867, 'npc_manticore_01_triple_throw': 10869, 'npc_manticore_01_spawn_01': 10870, 'npc_manticore_01_spawn_02': 10871}   # db — review for spec use
