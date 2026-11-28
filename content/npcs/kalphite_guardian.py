# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kalphite Guardian."""
template = "melee"
npc_ids = [959, 960, 962]
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 20                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 110, "strength": 110, "defence": 110, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 5, "dmagic": 50, "dlight": 50, "dstandard": 30, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 170.0, "category": 'Kalphite', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": 6}   # wiki — poisons the player on hit
examine = "I don't think insect repellent will work..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1185    # kalphite_attack_claws
block_anim = 6227     # kalphite_update_defend
death_anim = 6230     # kalphite_update_lord_death
death_anim_ticks = 6
extra_anims = {'kalphite_queen_attack_claws': 1178, 'kalphite_attack_mandibles': 1184, 'kalphite_block': 1186, 'kalphite_death': 1190, 'kalphite_queen_ranged_attack': 1250, 'kalphite_ranged_attack': 1251, 'kalphite_update_jaws_attack': 6223, 'kalphite_update_larvae_jaws_attack': 6224, 'kalphite_update_claw_attack': 6225, 'kalphite_update_claw_lord_attack': 6226, 'kalphite_update_death': 6228, 'kalphite_update_larvae_death': 6229, 'kalphite_update_ranged_attack': 6231, 'kalphite_update_queen_defend': 6232, 'kalphite_update_flying_queen_death': 6233, 'kalphite_update_flying_queen_ranged_attack': 6234, 'kalphite_update_flying_queen_stinger_attack': 6235, 'kalphite_update_flying_queen_defend': 6237, 'kalphite_update_queen_ranged_attack': 6240, 'kalphite_update_queen_jaws_attack': 6241, 'kalphite_update_queen_death': 6242, 'kalphite_update_flying_queen_emerge_spotanim': 6269, 'kalphite_queen_ranged_attack_dupe': 11813}   # db — review for spec use

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_dagger", "weight": 2, "count": 1},   # wiki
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
            {"obj": "obj.3dose1defense", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 23},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_kalphite", "num": 1, "den": 35},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
