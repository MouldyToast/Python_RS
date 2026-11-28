# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Greater demon."""
template = "melee"
npc_ids = [7871, 7872, 7873]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 76, "strength": 90, "defence": 81, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -10, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'Greater Demons', "masters": ['krystilia', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = '{{*}} Big, red, and incredibly evil.<br/>{{*}} Big, purple, and incredibly evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 41,
        "entries": [
            {"obj": "obj.adamant_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 40},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 150},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 3, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 1, "count": 10, "noted": True},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_demon", "num": 1, "den": 40},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
