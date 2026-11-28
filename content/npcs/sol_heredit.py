# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sol Heredit."""
# classification: wiki attack_style override ('melee')
template = "melee"
npc_ids = [15554]
max_hit = 44                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 350, "strength": 400, "defence": 200, "hitpoints": 750, "magic": 300, "ranged": 350}   # wiki
bonuses = {"attbns": 250, "strbns": 5, "amagic": 0, "mbns": 0, "arange": 150, "rngbns": 5, "dstab": 65, "dslash": 5, "dcrush": 30, "dmagic": 750, "dlight": 825, "dstandard": 825, "dheavy": 825}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "It's stompin' time!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10882   # npc_colossi_finalboss_01_melee_attack
block_anim = 10874    # npc_colossi_finalboss_01_idle (idle fallback)
death_anim = 10888    # npc_colossi_finalboss_01_death
death_sounds = ['synth_8048', 'synth_8115', 'synth_8324', 'synth_8075', 'synth_8337', 'synth_8105', 'synth_8157', 'synth_8244', 'synth_8284']
extra_anims = {'npc_colossi_finalboss_01_melee_attack_telegraph': 10883, 'npc_colossi_finalboss_01_grapple_attack_telegraph': 10884}   # db — review for spec use
