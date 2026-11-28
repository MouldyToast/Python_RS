# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Eagle ray."""
template = "melee"
npc_ids = [15214]
max_hit = 3                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 1, "defence": 0, "hitpoints": 55, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = "Can't fly, despite its best efforts."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13270   # npc_eagleray01_attack01
block_anim = 13268    # npc_eagleray01_idle01 (idle fallback)
death_anim = 13271    # npc_eagleray01_death01
extra_anims = {'npc_eagleray01_death_loop01': 13272}   # db — review for spec use

# drops VERIFY (scraper): shared herb denominator 150 != main total 750
# drops VERIFY (scraper): shared combatHerb denominator 150 != main total 750
drops = {
    "pre_roll": [
        {"obj": "obj.ray_barbs", "num": 1, "den": 50},   # wiki
    ],
    "main": {
        "total": 750,
        "entries": [
            {"obj": "obj.coral_elkhorn_frag", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.flax_seed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.hemp_seed", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cotton_seed", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 35, "count": "1..2"},   # wiki  VERIFY: access den 150 != total
            {"shared": "combatHerb", "weight": 3},   # wiki  VERIFY: access den 150 != total
        ],
        "separate_rolls": [
            {"obj": "obj.cert_bucket_sand", "num": 14, "den": 150, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "num": 14, "den": 150, "count": "10..15", "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_eagle_ray_skin", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_eagle_ray_fin", "num": 1, "den": 2},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 75, "clue": "easy"},   # wiki
    ],
}
