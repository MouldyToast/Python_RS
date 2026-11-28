# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ranis Drakan — spell caster."""
template = "spell_caster"
npc_ids = [8244]
spell = "fire_wave"          # inferred: wiki max_hit=20        VERIFY
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic, slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 120, "defence": 120, "hitpoints": 400, "magic": 120, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 34, "amagic": 0, "mbns": 34, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 60, "dcrush": 60, "dmagic": 60, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 400.0, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'He looks haughty and arrogant.'   # wiki
