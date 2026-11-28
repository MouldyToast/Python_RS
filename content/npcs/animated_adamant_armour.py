# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Animated Adamant Armour."""
template = "melee"
npc_ids = [2455]
max_hit = 12                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 99, "strength": 99, "defence": 99, "hitpoints": 99, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 4, "strbns": 5, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 25, "dcrush": 19, "dmagic": 400, "dlight": 400, "dstandard": 400, "dheavy": 400}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Animated adamant armour.'   # wiki

drops = {
    "always": [
        {"obj": "obj.warguild_tokens", "count": 30},   # cache param_46 (= wiki)
        {"obj": "obj.adamant_full_helm"},   # wiki  VERIFY: cache param_46=warguild_tokens
        {"obj": "obj.adamant_platebody"},   # wiki  VERIFY: cache param_46=warguild_tokens
        {"obj": "obj.adamant_platelegs"},   # wiki  VERIFY: cache param_46=warguild_tokens
    ],
}
