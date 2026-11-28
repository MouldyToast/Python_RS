# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Great Olm (Left claw) — spell caster."""
template = "spell_caster"
npc_ids = [7555]
spell = "fire_wave"          # inferred: cb=750        VERIFY
max_hit = 0                    # wiki
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 375, "strength": 375, "defence": 262, "hitpoints": 600, "magic": 262, "ranged": 375}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "mbns": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "The Great Olm's great manicure."   # wiki
