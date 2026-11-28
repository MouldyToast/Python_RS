# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Javelin Colossus."""
template = "ranged"
npc_ids = [12817]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 48                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged'        # wiki
# max_hit above is first of wiki "48, 49 (Relentless I), 51 (Relentless II), 54 (Relentless III)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 300, "defence": 190, "hitpoints": 220, "magic": 225, "ranged": 360}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 25, "rngbns": 20, "dstab": 15, "dslash": 15, "dcrush": 15, "dmagic": 20, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'At least he brought a loincloth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10892   # npc_colossi_javelin_01_range_attack
block_anim = 10889    # npc_colossi_javelin_01_idle (idle fallback)
death_anim = 10894    # npc_colossi_javelin_01_death
attack_sounds = ['synth_8357', 'synth_8347', 'synth_5792']
death_sounds = ['synth_8345', 'synth_8349', 'synth_8351', 'synth_8358']
extra_anims = {'npc_colossi_javelin_01_artillery_attack': 10893, 'npc_colossi_javelin_01_artillery_fire': 10899, 'npc_colossi_javelin_01_spearhead_fire_slow': 10900, 'npc_colossi_javelin_01_spearhead_fire_fast': 10901}   # db — review for spec use
