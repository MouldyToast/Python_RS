# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Menaphite Akh."""
# classification: wiki attack_style override ('slash')
template = "melee"
npc_ids = [11493]
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "? (melee), 80 (lightning)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 180, "dstandard": 180, "dheavy": 180}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9426    # bcs_charge_attack_loop
block_anim = 9426     # bcs_charge_attack_loop (idle fallback)
attack_sounds = ['synth_5599']
