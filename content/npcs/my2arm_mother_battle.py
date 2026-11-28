# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""my2arm_mother_battle."""
template = "ranged"
npc_ids = [8478]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # cache param_14
attributes = []                # no wiki data
elemental_weakness = None      # no wiki data
stats = {}                     # no wiki data

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8158    # my2arm_troll_attack_melee
block_anim = 8154     # my2arm_troll_idle (idle fallback)
death_anim = 8160     # my2arm_troll_death
death_anim_ticks = 4
extra_anims = {'my2arm_troll_attack_ranged': 8159}   # db — review for spec use
