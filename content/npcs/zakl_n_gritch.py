# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zakl'n Gritch."""
template = "ranged"
npc_ids = [3131]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 21                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 83, "strength": 76, "defence": 127, "hitpoints": 150, "magic": 50, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 20, "rngbns": 20, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -5, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.0, "category": 'Lesser Demons', "masters": ['vannaka', 'chaeldar']}   # wiki
examine = 'Scourge of the Light.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.steel_arrow", "weight": 7, "count": "95..100"},   # wiki
            {"obj": "obj.steel_dart", "weight": 8, "count": "95..100"},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.coins", "weight": 66, "count": "1300..1400"},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.potato_tuna+sweetcorn", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 8, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.3dose2attack", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.3dose2strength", "weight": 2, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.zamorak_spear", "num": 3, "den": 16129},   # wiki
            {"obj": "obj.coins", "num": 124, "den": 16129, "count": "1300..1400"},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 1524},   # wiki
            {"obj": "obj.coins", "num": 9, "den": 1524, "count": "1300..1400"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.nex_frozen_key_zamorak", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.champions_challenge_lesserdemon", "num": 1, "den": 5000},   # wiki
    ],
}
