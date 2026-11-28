# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kalphite Soldier."""
template = "melee"
npc_ids = [957, 958]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 5, "dmagic": 50, "dlight": 50, "dstandard": 30, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 90.0, "category": 'Kalphite', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": 4}   # wiki — poisons the player on hit
examine = "I don't think insect repellent will work..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1185    # kalphite_attack_claws
block_anim = 6227     # kalphite_update_defend
death_anim = 6228     # kalphite_update_death
death_anim_ticks = 4
extra_anims = {'kalphite_queen_attack_claws': 1178, 'kalphite_attack_mandibles': 1184, 'kalphite_block': 1186, 'kalphite_death': 1190, 'kalphite_queen_ranged_attack': 1250, 'kalphite_ranged_attack': 1251, 'kalphite_update_jaws_attack': 6223, 'kalphite_update_larvae_jaws_attack': 6224, 'kalphite_update_claw_attack': 6225, 'kalphite_update_claw_lord_attack': 6226, 'kalphite_update_larvae_death': 6229, 'kalphite_update_lord_death': 6230, 'kalphite_update_ranged_attack': 6231, 'kalphite_update_queen_defend': 6232, 'kalphite_update_flying_queen_death': 6233, 'kalphite_update_flying_queen_ranged_attack': 6234, 'kalphite_update_flying_queen_stinger_attack': 6235, 'kalphite_update_flying_queen_defend': 6237, 'kalphite_update_queen_ranged_attack': 6240, 'kalphite_update_queen_jaws_attack': 6241, 'kalphite_update_queen_death': 6242, 'kalphite_update_flying_queen_emerge_spotanim': 6269, 'kalphite_queen_ranged_attack_dupe': 11813}   # db — review for spec use

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 30},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "1..4"},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 120},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 450},   # wiki
            {"obj": "obj.water_skin4", "weight": 3, "count": 1},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_kalphite", "num": 1, "den": 90},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
