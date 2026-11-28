# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Big Evil Chicken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15547]
spell = "fire_wave"          # inferred: wiki max_hit=26        VERIFY
max_hit = 26                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 255, "strength": 255, "defence": 25, "hitpoints": 1000, "magic": 300, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 25, "dmagic": 255, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A big chicken.'   # wiki
