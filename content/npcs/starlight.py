# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Starlight."""
template = "melee"
npc_ids = [2206]
max_hit = 15                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 125, "defence": 120, "hitpoints": 160, "magic": 125, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 5, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'Bane of darkness.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6376    # unicorn_rework_attack
block_anim = 6375     # unicorn_rework_defend
death_anim = 6377     # unicorn_rework_death
death_anim_ticks = 3
extra_anims = {'unicorn_rework_pitfall_death': 10928, 'unicorn_rework_leap_proj1': 10930, 'unicorn_rework_leap_proj2': 10931}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.steel_arrow", "weight": 8, "count": "95..100"},   # wiki
            {"obj": "obj.steel_dart", "weight": 8, "count": "95..100"},   # wiki
            {"obj": "obj.lawrune", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.monkfish", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.summer_pie", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 62, "count": "1300..1400"},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 8, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "weight": 7, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_unicorn_horn", "weight": 8, "count": 6, "noted": True},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.saradomin_sword", "num": 3, "den": 16129},   # wiki
            {"obj": "obj.coins", "num": 124, "den": 16129, "count": "1400..1500"},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.coins", "num": 9, "den": 1524, "count": "1300..1400"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.nex_frozen_key_saradomin", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
