# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shockwave Colossus — spell caster."""
template = "spell_caster"
npc_ids = [12819]
spell = "fire_wave"          # inferred: wiki max_hit=56        VERIFY
max_hit = 56                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 190, "defence": 150, "hitpoints": 125, "magic": 350, "ranged": 220}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 55, "mbns": 35, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 15, "dcrush": 15, "dmagic": 5, "dlight": 35, "dstandard": 35, "dheavy": 35}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "If he had a theme song, it'd probably go with everything."   # wiki
