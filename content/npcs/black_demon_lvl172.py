# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black demon."""
template = "melee"
npc_ids = [240, 1432, 2048, 2049, 2050, 2051, 2052, 5874, 5875, 5876, 5877, 6357, 12385]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 145, "strength": 148, "defence": 152, "hitpoints": 157, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -10, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 157.0, "category": 'Black Demons', "masters": ['krystilia', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A big, scary, jet-black demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.malicious_ashes", "count": "1;2"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.black_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 7},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 37},   # wiki
            {"obj": "obj.lawrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 132},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 220},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 460},   # wiki
            {"obj": "obj.lobster", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.3dose1defense", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 23},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_demon", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
