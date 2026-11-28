# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Butterfly ray."""
template = "melee"
npc_ids = [15216]
max_hit = 4                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 35, "defence": 15, "hitpoints": 83, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Disappointingly free of pretty patterns.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13260   # npc_butterflyray01_attack01
block_anim = 13258    # npc_butterflyray01_idle01 (idle fallback)
death_anim = 13261    # npc_butterflyray01_death01
extra_anims = {'npc_butterflyray01_death_loop01': 13262}   # db — review for spec use

# drops VERIFY (scraper): shared herb denominator 149 != main total 2980
# drops VERIFY (scraper): shared combatHerb denominator 149 != main total 2980
drops = {
    "pre_roll": [
        {"obj": "obj.ray_barbs", "num": 1, "den": 45},   # wiki
    ],
    "main": {
        "total": 2980,
        "entries": [
            {"obj": "obj.coral_elkhorn_frag", "weight": 72, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 36, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.flax_seed", "weight": 50, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.camphor_seed", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.ironwood_seed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rosewood_seed", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 39, "count": "1..2"},   # wiki  VERIFY: access den 149 != total
            {"shared": "combatHerb", "weight": 6},   # wiki  VERIFY: access den 149 != total
        ],
        "separate_rolls": [
            {"obj": "obj.cert_bucket_sand", "num": 6, "den": 149, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "num": 6, "den": 149, "count": "10..15", "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_butterfly_ray_skin", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_butterfly_ray_fin", "num": 1, "den": 2},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 85, "clue": "medium"},   # wiki
    ],
}
