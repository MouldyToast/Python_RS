# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kalphite Worker."""
template = "melee"
npc_ids = [955, 956, 961]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 20, "strength": 20, "defence": 20, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 1, "dmagic": 10, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Kalphite', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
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
            {"obj": "obj.iron_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_javelin", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.steel_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.hardleather_body", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 7},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 34, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 28},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 42},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 62},   # wiki
            {"obj": "obj.water_skin4", "weight": 21, "count": 1},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_kalphite", "num": 1, "den": 250},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
