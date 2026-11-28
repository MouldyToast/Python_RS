# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wall beast."""
template = "melee"
npc_ids = [476]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "4 (Melee), 18 (without Spiny helmet)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 30, "strength": 30, "defence": 16, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Wall Beasts', "masters": ['mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A big, scary hand!'   # wiki

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.airrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 7},   # wiki
            {"obj": "obj.bronze_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bronze_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_med_helm", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.steel_med_helm", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.unidentified_guam", "weight": 32, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 15},   # wiki
            {"obj": "obj.tinderbox", "weight": 21, "count": 1},   # wiki
            {"obj": "obj.bullseye_lantern_lens", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.torch_unlit", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bullseye_lantern_nolens", "weight": 5, "count": 1},   # wiki
            {"nothing": True, "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_hat_light", "num": 1, "den": 512},   # wiki
        ],
    },
}
