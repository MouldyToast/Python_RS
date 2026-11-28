# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vanstrom Klause."""
template = "melee"
npc_ids = [3735]
max_hit = 16                    # wiki
attack_rate = 8                # cache param_14
attack_style = 'melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 136, "defence": 150, "hitpoints": 155, "magic": 150, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An evil vampyre.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4701    # myq3_vampire_grounded_attack
block_anim = 4704     # myq3_vampire_grounded_defend_female
death_anim = 4708     # myq3_vampire_grounded_death
death_anim_ticks = 3
extra_anims = {'myq3_vampire_grounded_defend_male': 4705}   # db — review for spec use
