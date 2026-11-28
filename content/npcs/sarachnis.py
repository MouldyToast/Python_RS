# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sarachnis."""
template = "ranged"
npc_ids = [8713]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 31                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, ranged'        # wiki
respawn = 17                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 200, "strength": 240, "defence": 150, "hitpoints": 400, "magic": 150, "ranged": 300}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 15, "rngbns": 15, "dstab": 60, "dslash": 40, "dcrush": 10, "dmagic": 150, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 430.0, "category": 'Spiders, Bosses', "masters": ['turael', 'spria', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = "I'm going to need a really big newspaper..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8147    # hosdun_spider_boss_attack_melee
block_anim = 8320     # hosdun_spider_boss_idle (idle fallback)
death_anim = 8318     # hosdun_spider_boss_death
death_anim_ticks = 7
extra_anims = {'hosdun_spider_boss_attack_ranged': 4410}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.dragon_med_helm", "num": 2, "den": 384},   # wiki
        {"obj": "obj.sarachnis_cudgel", "num": 1, "den": 384},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cert_battlestaff", "weight": 2, "count": "8..10", "noted": True},   # wiki
            {"obj": "obj.rune_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "80..100"},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": "175..200"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 5, "count": "125..150"},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "80..100"},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "80..100"},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 2, "count": "450..600"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_mithril", "weight": 2, "count": "175..225"},   # wiki
            {"obj": "obj.maple_seed", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.papaya_tree_seed", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.yew_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 6, "count": "60..90", "noted": True},   # wiki
            {"obj": "obj.cert_dragonhide_red", "weight": 5, "count": "15..25", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_sapphire", "weight": 4, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 3, "count": "30..40", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 3, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 2, "count": "8..10"},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 2, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 1, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 1, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "17000..25000"},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.potato_egg+tomato", "weight": 5, "count": "5..8"},   # wiki
            {"obj": "obj.cert_weapon_poison++", "weight": 2, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.crystal_key", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_village_spider_carcass", "weight": 1, "count": 10, "noted": True},   # wiki
            {"shared": "rareSeed", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_unidentified_kwuarm", "num": 15, "den": 800, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "num": 12, "den": 800, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "num": 12, "den": 800, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_avantoe", "num": 10, "den": 800, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "num": 9, "den": 800, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "num": 8, "den": 800, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "num": 8, "den": 800, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "num": 6, "den": 800, "count": "5..10", "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.hosdun_moon_page", "num": 1, "den": 5},   # wiki
        {"obj": "obj.hosdun_sun_page", "num": 1, "den": 5},   # wiki
        {"obj": "obj.hosdun_temple_page", "num": 1, "den": 5},   # wiki
        {"obj": "obj.hosdun_egg_sac_full", "num": 1, "den": 20},   # wiki
        {"obj": "obj.hosdun_grubby_key", "num": 1, "den": 15},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 40, "clue": "hard"},   # wiki
        {"obj": "obj.slayer_spider_silk", "num": 1, "den": 50},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 60, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_eyes", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.sarachnispet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
