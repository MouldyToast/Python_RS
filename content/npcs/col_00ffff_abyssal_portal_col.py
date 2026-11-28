# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""<col=00ffff>Abyssal portal</col>."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7533]
max_hit = 0                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'none'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 264, "hitpoints": 370, "magic": 264, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 60, "dlight": 140, "dstandard": 140, "dheavy": 110}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A portal has opened into the Abyss!'   # wiki
