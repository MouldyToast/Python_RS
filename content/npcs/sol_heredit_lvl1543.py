# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sol Heredit."""
template = "ranged"
npc_ids = [15696]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 7                # cache param_14
attack_style = 'various'        # wiki
# max_hit above is first of wiki "44 (Typeless AOE), 44 (Grapple), 15-25-35 (Triple Parry 1), 15-30-45 (Triple Parry 2)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 825, "dstandard": 825, "dheavy": 825}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True}   # wiki
xp_bonus = 85.0   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10882   # npc_colossi_finalboss_01_melee_attack
block_anim = 10874    # npc_colossi_finalboss_01_idle (idle fallback)
death_anim = 10888    # npc_colossi_finalboss_01_death
death_sounds = ['synth_8048', 'synth_8115', 'synth_8324', 'synth_8075', 'synth_8337', 'synth_8105', 'synth_8157', 'synth_8244', 'synth_8284']
extra_anims = {'npc_colossi_finalboss_01_melee_attack_telegraph': 10883, 'npc_colossi_finalboss_01_grapple_attack_telegraph': 10884}   # db — review for spec use
