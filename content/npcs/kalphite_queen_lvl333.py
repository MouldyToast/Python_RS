# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kalphite Queen."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [963, 965, 4303, 4304]
max_hit = 31                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, ranged, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 300, "strength": 300, "defence": 300, "hitpoints": 255, "magic": 150, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 535.4, "category": 'Kalphite, Bosses', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = "I don't think insect repellent will work..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1185    # kalphite_attack_claws
block_anim = 6232     # kalphite_update_queen_defend
death_anim = 6242     # kalphite_update_queen_death
death_anim_ticks = 5
extra_anims = {'kalphite_queen_attack_claws': 1178, 'kalphite_attack_mandibles': 1184, 'kalphite_block': 1186, 'kalphite_death': 1190, 'kalphite_queen_ranged_attack': 1250, 'kalphite_ranged_attack': 1251, 'kalphite_update_jaws_attack': 6223, 'kalphite_update_larvae_jaws_attack': 6224, 'kalphite_update_claw_attack': 6225, 'kalphite_update_claw_lord_attack': 6226, 'kalphite_update_defend': 6227, 'kalphite_update_death': 6228, 'kalphite_update_larvae_death': 6229, 'kalphite_update_lord_death': 6230, 'kalphite_update_ranged_attack': 6231, 'kalphite_update_flying_queen_death': 6233, 'kalphite_update_flying_queen_ranged_attack': 6234, 'kalphite_update_flying_queen_stinger_attack': 6235, 'kalphite_update_flying_queen_defend': 6237, 'kalphite_update_queen_ranged_attack': 6240, 'kalphite_update_queen_jaws_attack': 6241, 'kalphite_update_flying_queen_emerge_spotanim': 6269, 'kalphite_queen_ranged_attack_dupe': 11813}   # db — review for spec use

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Kq head (tattered)' rarity='Once'
drops = {
    "main": {
        "total": 126,
        "entries": [
            {"obj": "obj.cert_battlestaff", "weight": 5, "count": 10, "noted": True},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_knife_p++", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": 150},   # wiki
            {"obj": "obj.bloodrune", "weight": 6, "count": 100},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 5, "count": 500},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": 250},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 2, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 2, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 2, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 2, "count": 25, "noted": True},   # wiki
            {"obj": "obj.torstol_seed", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 3, "count": 25},   # wiki
            {"obj": "obj.papaya_tree_seed", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 5, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_bucket_sand", "weight": 4, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 4, "count": 250, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 4, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 3, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 3, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 3, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 10, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_cactus_potato", "weight": 8, "count": 100, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "15000..20000"},   # wiki
            {"obj": "obj.cert_grapes", "weight": 5, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_weapon_poison++", "weight": 5, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cert_cactus_spine", "weight": 3, "count": 10, "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.monkfish", "num": 1, "den": 9, "count": 3},   # wiki
            {"obj": "obj.shark", "num": 1, "den": 9, "count": 2},   # wiki
            {"obj": "obj.dark_crab", "num": 1, "den": 9, "count": 2},   # wiki
            {"obj": "obj.4dosepotionofsaradomin", "num": 1, "den": 9},   # wiki
            {"obj": "obj.4doseprayerrestore", "num": 1, "den": 9, "count": 2},   # wiki
            {"obj": "obj.4dose2restore", "num": 1, "den": 9},   # wiki
            {"obj": "obj.2dose2combat", "num": 1, "den": 9},   # wiki
            {"obj": "obj.3doserangerspotion", "num": 1, "den": 9},   # wiki
            {"obj": "obj.2dose2antipoison", "num": 1, "den": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_kalphite", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.poh_trophydrop_kalphitequeen", "num": 1, "den": 128},   # wiki
        {"obj": "obj.dragon_chainbody", "num": 1, "den": 128},   # wiki
        {"obj": "obj.dragon_2h_sword", "num": 1, "den": 256},   # wiki
        {"obj": "obj.dragon_pickaxe", "num": 1, "den": 400},   # wiki
        {"obj": "obj.jar_of_sand", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.kqpet_walking", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
