# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lowerniel Drakan."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [16204]
max_hit = 69                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 400, "strength": 320, "defence": 100, "hitpoints": 3000, "magic": 320, "ranged": 320}   # wiki
bonuses = {"attbns": 100, "strbns": 70, "amagic": 300, "mbns": 10, "arange": 60, "rngbns": 10, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 200, "venom_resistance": 200}   # wiki
examine = 'The ruler of Morytania and the Lord of Vampyrium, untethered.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14309   # npc_lowerniel_drakan_melee_attack01
block_anim = 14300    # npc_lowerniel_drakan_idle01 (idle fallback)
death_anim = 14339    # npc_lowerniel_drakan_death01
attack_sounds = ['synth_11767', 'synth_11771', 'synth_11769', 'synth_11765', 'synth_11766']
death_sounds = ['synth_11772', 'synth_11773', 'synth_11774', 'synth_11758', 'synth_11759', 'synth_11760']
extra_anims = {'npc_lowerniel_drakan_melee_attack_lame_wing01': 14310, 'npc_lowerniel_drakan_magic_attack01': 14311, 'npc_lowerniel_drakan_magic_attack_lame_wing01': 14312, 'npc_lowerniel_drakan_death_final_frame01': 14340}   # db — review for spec use
