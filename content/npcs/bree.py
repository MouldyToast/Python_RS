# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bree."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [2208]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 80, "defence": 130, "hitpoints": 162, "magic": 80, "ranged": 150}   # wiki
bonuses = {"attbns": 10, "strbns": 7, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 14, "dmagic": 18, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Champion of truth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 110     # fairy_attack
block_anim = 111      # fairy_block
death_anim = 113      # fairy_death
death_anim_ticks = 1
extra_anims = {'fairy_dragon_fire': 3347}   # db — review for spec use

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
