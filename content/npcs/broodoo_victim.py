# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Broodoo victim — spell caster."""
template = "spell_caster"
npc_ids = [6409, 6411, 6413]
spell = "fire_strike"          # inferred: wiki max_hit=7        VERIFY
max_hit = 7                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 26, "hitpoints": 100, "magic": 60, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 25, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An undead victim of some ancient murderous ritual; his skin appears deep green.'   # wiki

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Tribal mask (poison)'
        # cache param_46=broodoomask_poison not in wiki 100% rows — wiki emitted, VERIFY
    ],
}
