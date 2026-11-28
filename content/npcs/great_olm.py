# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Great Olm — spell caster."""
template = "spell_caster"
npc_ids = [7554]
spell = "fire_wave"          # inferred: cb=1043        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 375, "strength": 375, "defence": 225, "hitpoints": 800, "magic": 375, "ranged": 375}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "mbns": 0, "rngbns": 0, "dstab": 200, "dslash": 200, "dcrush": 200, "dmagic": 200, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "Ferocious. It's unnerving."   # wiki
