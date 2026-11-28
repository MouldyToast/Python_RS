# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Penance Queen."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5775]
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, single and multi-target ranged'        # wiki
# max_hit above is first of wiki "13 (Ranged), 5 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 260, "strength": 92, "defence": 132, "hitpoints": 250, "magic": 1, "ranged": 116}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Run away! Run away!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5411    # barbassault_penacne_queen_new_attack
block_anim = 5410     # barbassault_penacne_queen_new_ready (idle fallback)
death_anim = 5412     # barbassault_penacne_queen_new_death
death_anim_ticks = 6
extra_anims = {'barbassault_penacne_queen_new_attack_ranged': 5413}   # db — review for spec use
