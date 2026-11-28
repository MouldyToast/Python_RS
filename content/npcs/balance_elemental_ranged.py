# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Balance Elemental."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [13528]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 275, "strength": 286, "defence": 275, "hitpoints": 750, "magic": 275, "ranged": 275}   # wiki
bonuses = {"attbns": 0, "strbns": 22, "amagic": 0, "mbns": 22, "arange": 0, "rngbns": 22, "dstab": 5, "dslash": 0, "dcrush": -40, "dmagic": -40, "dlight": 5, "dstandard": 0, "dheavy": -40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Elementally balanced.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11354   # npc_balance_elemental_fire_attack01
block_anim = 11352    # npc_balance_elemental_fire_idle01 (idle fallback)
death_anim = 11360    # npc_balance_elemental_fire_death_part01
death_anim_ticks = 4
attack_sounds = ['synth_9205', 'synth_9173']
death_sounds = ['synth_9083', 'synth_9110', 'synth_9116', 'synth_9104']
extra_anims = {'npc_balance_elemental_fire_attack_special01': 11355}   # db — review for spec use
