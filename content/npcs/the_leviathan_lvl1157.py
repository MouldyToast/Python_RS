# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Leviathan — spell caster."""
template = "spell_caster"
npc_ids = [12214]
spell = "fire_wave"          # inferred: cb=1157        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'melee, ranged, magic'        # wiki
# max_hit above is first of wiki "86 (Melee orb & Bite), 41 (Ranged orb), 55 (Magic orb), 75 (Smoke Blast)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 525, "strength": 630, "defence": 287, "hitpoints": 2700, "magic": 280, "ranged": 280}   # wiki
bonuses = {"attbns": 200, "strbns": 22, "amagic": 160, "mbns": 58, "arange": 300, "rngbns": 26, "dstab": 260, "dslash": 190, "dcrush": 230, "dmagic": 280, "dlight": 50, "dstandard": 50, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2700.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 187.5   # wiki
examine = 'An unfathomably huge sea creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10283   # npc_leviathan_01_melee_01
block_anim = 10276    # npc_leviathan_01_idle_01 (idle fallback)
death_anim = 10293    # npc_leviathan_01_death
attack_sounds = ['synth_7029']
extra_anims = {'npc_leviathan_01_melee_02': 10284, 'npc_leviathan_01_spawn': 10291}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Ancient blood ornament kit' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cosmic_soul_catalyst", "weight": 1, "count": 15002250},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 1, "count": 5785, "noted": True},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 1, "count": 5785, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": 195292, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 8, "count": 67101, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": 5785, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 2740, "noted": True},   # wiki
            {"obj": "obj.cert_sapphire", "weight": 1, "count": 2538, "noted": True},   # wiki
            {"obj": "obj.cert_emerald", "weight": 1, "count": 2538, "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 1, "count": 2538, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 5, "count": 3756, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 3756, "noted": True},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 8, "count": 5481},   # wiki
            {"obj": "obj.dragon_bolts_unfeathered", "weight": 2, "count": 150225},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 1, "count": 90135},   # wiki
            {"obj": "obj.cert_raw_mantaray", "weight": 1, "count": 180270, "noted": True},   # wiki
            {"obj": "obj.anglerfish", "weight": 8, "count": 46},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 1, "count": 6394},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 1, "count": 6394},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 1, "count": 6394},   # wiki
            {"obj": "obj.rune_arrow", "weight": 8, "count": 5481},   # wiki
            {"obj": "obj.bodyrune", "weight": 1, "count": 180270},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 180270},   # wiki
            {"obj": "obj.smokerune", "weight": 8, "count": 300450},   # wiki
            {"obj": "obj.soulrune", "weight": 2, "count": 600900},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.venator_vestige", "num": 1, "den": 768},   # wiki
            {"obj": "obj.chromium_ingot", "num": 3, "den": 768},   # wiki
            {"obj": "obj.soulreaper_axe_lure", "num": 1, "den": 768},   # wiki
            {"obj": "obj.virtus_mask", "num": 1, "den": 2304},   # wiki
            {"obj": "obj.virtus_top", "num": 1, "den": 2304},   # wiki
            {"obj": "obj.virtus_legs", "num": 1, "den": 2304},   # wiki
            {"obj": "obj.leviathan_tablet", "num": 10, "den": 258},   # wiki
            {"obj": "obj.dt2_awakeners_orb", "num": 10, "den": 536},   # wiki
            {"obj": "obj.smoke_quartz", "num": 1, "den": 206},   # wiki
            {"obj": "obj.3doseprayerrestore", "num": 10, "den": 54},   # wiki
            {"obj": "obj.2doserangerspotion", "num": 10, "den": 54},   # wiki
            {"obj": "obj.seaturtle", "num": 10, "den": 54, "count": "3..4"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 160, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 160, "clue": "medium"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 160, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 160, "clue": "elite"},   # wiki
        {"obj": "obj.leviathanpet", "num": 1, "den": 2500},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
