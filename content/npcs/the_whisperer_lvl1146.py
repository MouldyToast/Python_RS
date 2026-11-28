# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Whisperer — spell caster."""
template = "spell_caster"
npc_ids = [12204, 12205]
spell = "fire_wave"          # inferred: cb=1146        VERIFY
attack_rate = 10                # cache param_14
attack_style = 'all'        # wiki
# max_hit above is first of wiki "70+ (x2) (Melee), 53 (Ranged), 45 (Magic), 70 (Screech), 75 (Soul Siphon)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 60)   # wiki
stats = {"attack": 378, "strength": 378, "defence": 300, "hitpoints": 2700, "magic": 225, "ranged": 243}   # wiki
bonuses = {"attbns": 140, "strbns": 30, "amagic": 190, "mbns": 58, "arange": 160, "rngbns": 70, "dstab": 180, "dslash": 300, "dcrush": 220, "dmagic": 10, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2700.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Dare you face the shadows?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10234   # npc_whisperer_01_attack_melee_01
block_anim = 10230    # npc_whisperer_01_idle_01 (idle fallback)
death_anim = 10260    # npc_whisperer_01_death_01
attack_sounds = ['synth_7284', 'synth_7389', 'synth_7408']
death_sounds = ['synth_7404', 'synth_7290', 'synth_7391', 'synth_7307']
extra_anims = {'npc_whisperer_01_spawn_01': 10227, 'npc_whisperer_01_spawn_02': 10228, 'npc_whisperer_01_attack_ranged_01': 10235, 'npc_whisperer_01_attack_ranged_02': 10236, 'npc_whisperer_01_attack_ranged_03': 10237, 'npc_whisperer_01_attack_ranged_04': 10238, 'npc_whisperer_01_attack_ranged_05': 10239, 'npc_whisperer_01_attack_ranged_06': 10240, 'npc_whisperer_01_attack_magic_01': 10241, 'npc_whisperer_01_attack_magic_02': 10242, 'npc_whisperer_01_attack_magic_03': 10243, 'npc_whisperer_01_attack_magic_04': 10244, 'npc_whisperer_01_attack_magic_05': 10245, 'npc_whisperer_01_attack_magic_06': 10246, 'npc_whisperer_01_attack_screech_01_start': 10250, 'npc_whisperer_01_attack_screech_01_idle': 10251, 'npc_whisperer_01_attack_screech_01_end': 10252, 'npc_whisperer_01_attack_screech_01_end_pet': 10253, 'npc_whisperer_01_teleport_summon_souls_01_attack': 10259, 'npc_whisperer_01_death_02': 10261, 'npc_whisperer_01_death_02_pet': 10262}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Ancient blood ornament kit' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cert_bronze_longsword", "weight": 1, "count": 1624, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_longsword", "weight": 1, "count": 710, "noted": True},   # wiki
            {"obj": "obj.cert_adamant_longsword", "weight": 1, "count": 914, "noted": True},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 2, "count": 70105, "noted": True},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 1, "count": 710},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 1, "count": "280;420", "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 1, "count": 88133, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": 303455, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 1, "count": 88133, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": 88133, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 8, "count": 105157, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 4263, "noted": True},   # wiki
            {"obj": "obj.cert_sapphire", "weight": 1, "count": 3959, "noted": True},   # wiki
            {"obj": "obj.cert_emerald", "weight": 1, "count": 3959, "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 1, "count": 3959, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 5, "count": 5887, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 5887, "noted": True},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 8, "count": 84126},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_unfeathered", "weight": 8, "count": 84126},   # wiki
            {"obj": "obj.cert_raw_monkfish", "weight": 1, "count": 7001050, "noted": True},   # wiki
            {"obj": "obj.waterrune", "weight": 1, "count": 280420},   # wiki
            {"obj": "obj.steamrune", "weight": 8, "count": 466700},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 140210},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": 466700},   # wiki
            {"obj": "obj.soulrune", "weight": 2, "count": 9331400},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.bellator_vestige", "num": 1, "den": 512},   # wiki
            {"obj": "obj.chromium_ingot", "num": 3, "den": 512},   # wiki
            {"obj": "obj.soulreaper_axe_staff", "num": 1, "den": 512},   # wiki
            {"obj": "obj.virtus_mask", "num": 1, "den": 1536},   # wiki
            {"obj": "obj.virtus_top", "num": 1, "den": 1536},   # wiki
            {"obj": "obj.virtus_legs", "num": 1, "den": 1536},   # wiki
            {"obj": "obj.whisperer_tablet", "num": 10, "den": 262},   # wiki
            {"obj": "obj.dt2_awakeners_orb", "num": 2, "den": 69},   # wiki
            {"obj": "obj.shadow_quartz", "num": 10, "den": 2093},   # wiki
            {"obj": "obj.2doseancientbrew", "num": 2, "den": 11},   # wiki
            {"obj": "obj.3doseprayerrestore", "num": 2, "den": 11},   # wiki
            {"obj": "obj.mantaray", "num": 2, "den": 11, "count": "3..4"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 160, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 160, "clue": "medium"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 160, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 160, "clue": "elite"},   # wiki
        {"obj": "obj.whispererpet", "num": 1, "den": 2000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
