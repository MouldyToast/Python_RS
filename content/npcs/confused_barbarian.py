# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Confused barbarian."""
template = "melee"
npc_ids = [2920]
max_hit = 15                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 115, "strength": 114, "defence": 110, "hitpoints": 124, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 9, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": -3, "dlight": 2, "dstandard": 2, "dheavy": 2}   # wiki (cache params win at runtime until file-first refactor)
examine = 'He looks about, blankly.'   # wiki

drops = {
    "always": [
        {"obj": "obj.brut_barbarian_bones_bad"},   # cache param_46 (= wiki)
    ],
}
