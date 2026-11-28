# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vanstrom Klause — spell caster."""
template = "spell_caster"
npc_ids = [9569, 9571]
spell = "fire_wave"          # inferred: cb=459        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 180, "hitpoints": 750, "magic": 180, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 16, "mbns": 18, "arange": 0, "rngbns": 0, "dstab": 34, "dslash": 34, "dcrush": 34, "dmagic": 34, "dlight": 34, "dstandard": 34, "dheavy": 34}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Formerly Ascertes Hallow, now an evil vampyre.'   # wiki
