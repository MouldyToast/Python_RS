# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lesser demon."""
template = "melee"
npc_ids = [2005, 2006, 2007, 2008, 2018, 3982, 7656, 7657, 7664, 12389]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 68, "strength": 70, "defence": 71, "hitpoints": 79, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -10, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 79.0, "category": 'Lesser Demons', "masters": ['krystilia', 'vannaka', 'chaeldar']}   # wiki
examine = 'Lesser, but still pretty big.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vile_ashes", "count": "1;2"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 120},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 450},   # wiki
            {"obj": "obj.jug_wine", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_demon", "num": 1, "den": 50},   # wiki
        {"obj": "obj.champions_challenge_lesserdemon", "num": 1, "den": 5000},   # wiki
    ],
}
