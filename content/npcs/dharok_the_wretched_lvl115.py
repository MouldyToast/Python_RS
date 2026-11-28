# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dharok the Wretched."""
template = "melee"
npc_ids = [1673]
attack_rate = 7                # cache param_14
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "29 (normal), 57 (at 1 Hitpoints)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 100, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 105, "amagic": -58, "mbns": 0, "arange": -18, "rngbns": 0, "dstab": 252, "dslash": 250, "dcrush": 244, "dmagic": -11, "dlight": 249, "dstandard": 249, "dheavy": 249}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 115.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 15.0   # wiki
examine = 'A vengeful spirit corrupted by dark magic.'   # wiki

drops = {
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
