# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vardorvis."""
template = "melee"
npc_ids = [12223]
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "46-61 (Melee){{efn|name=def}}, 96 (axes)" (multi-style)   VERIFY
respawn = 17                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 420, "hitpoints": 1400, "magic": 215, "ranged": 0}   # wiki
bonuses = {"attbns": 190, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 215, "dslash": 65, "dcrush": 85, "dmagic": 580, "dlight": 580, "dstandard": 580, "dheavy": 580}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1400.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 95.0   # wiki
examine = 'How does he suck blood now?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10340   # npc_vardorvis_01_melee_01
block_anim = 10337    # npc_vardorvis_01_idle_01 (idle fallback)
death_anim = 10346    # npc_vardorvis_01_death_01
attack_sounds = ['synth_7075', 'synth_7116', 'synth_7113']
death_sounds = ['synth_7065', 'synth_7157', 'synth_7052']
extra_anims = {'npc_vardorvis_01_spawn_01': 10345, 'npc_vardorvis_01_death_01_pet': 10347}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Temple key (Desert Treasure II)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Ancient blood ornament kit' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cert_blankrune_high", "weight": 1, "count": 120180, "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 1, "count": 3857, "noted": True},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 1, "count": 3857, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": 130195, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": 3857, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 8, "count": 4567, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 1827, "noted": True},   # wiki
            {"obj": "obj.cert_sapphire", "weight": 1, "count": 1725, "noted": True},   # wiki
            {"obj": "obj.cert_emerald", "weight": 1, "count": 1725, "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 1, "count": 1725, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 5, "count": 2537, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 2537, "noted": True},   # wiki
            {"obj": "obj.rune_javelin_head", "weight": 8, "count": 3654},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 8, "count": 3654},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 2, "count": 100150},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 1, "count": 200300, "noted": True},   # wiki
            {"obj": "obj.bronze_javelin", "weight": 1, "count": 4263},   # wiki
            {"obj": "obj.mithril_javelin", "weight": 1, "count": 4263},   # wiki
            {"obj": "obj.adamant_javelin", "weight": 1, "count": 4263},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_onyx_enchanted", "weight": 1, "count": 6090},   # wiki
            {"obj": "obj.mindrune", "weight": 1, "count": 120180},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 120180},   # wiki
            {"obj": "obj.lavarune", "weight": 8, "count": 200300},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": 200300},   # wiki
            {"obj": "obj.soulrune", "weight": 2, "count": 400600},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.ultor_vestige", "num": 1, "den": 1088},   # wiki
            {"obj": "obj.chromium_ingot", "num": 3, "den": 1088},   # wiki
            {"obj": "obj.soulreaper_axe_head", "num": 1, "den": 1088},   # wiki
            {"obj": "obj.virtus_mask", "num": 1, "den": 3264},   # wiki
            {"obj": "obj.virtus_top", "num": 1, "den": 3264},   # wiki
            {"obj": "obj.virtus_legs", "num": 1, "den": 3264},   # wiki
            {"obj": "obj.vardorvis_tablet", "num": 2, "den": 51},   # wiki
            {"obj": "obj.dt2_awakeners_orb", "num": 10, "den": 806},   # wiki
            {"obj": "obj.blood_quartz", "num": 1, "den": 204},   # wiki
            {"obj": "obj.potato_tuna+sweetcorn", "num": 10, "den": 53, "count": "3..4"},   # wiki
            {"obj": "obj.3doseprayerrestore", "num": 10, "den": 53},   # wiki
            {"obj": "obj.2dose2combat", "num": 10, "den": 53},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 160, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 160, "clue": "medium"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 160, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 160, "clue": "elite"},   # wiki
        {"obj": "obj.vardorvispet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
