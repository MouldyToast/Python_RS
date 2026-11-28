# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Duke Sucellus — spell caster."""
template = "spell_caster"
npc_ids = [12191]
spell = "fire_wave"          # inferred: cb=1099        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'magic, crush'        # wiki
# max_hit above is first of wiki "81 (Melee), 71 (Magic), 121 (Gaze)" (multi-style)   VERIFY
respawn = 20                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 435, "strength": 500, "defence": 316, "hitpoints": 1697, "magic": 465, "ranged": 0}   # wiki
bonuses = {"attbns": 200, "strbns": 38, "amagic": 150, "mbns": 32, "arange": 0, "rngbns": 0, "dstab": 255, "dslash": 65, "dcrush": 190, "dmagic": 440, "dlight": 320, "dstandard": 320, "dheavy": 320}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 52.5   # wiki
examine = "That's a lot of eyes..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10176   # npc_duke_sucellus01_attack_melee_01
block_anim = 10175    # npc_duke_sucellus01_rig_idle_awake_01 (idle fallback)
death_anim = 10181    # npc_duke_sucellus01_death_01
attack_sounds = ['synth_7177', 'synth_7168', 'synth_7224']
death_sounds = ['synth_7238', 'synth_7171']
extra_anims = {'npc_duke_sucellus01_magic_attack_01': 10177, 'npc_duke_sucellus01_magic_attack_faster01': 10178, 'npc_duke_sucellus01_sight_attack_01': 10180, 'npc_duke_sucellus01_death_reset_01': 10182, 'npc_duke_sucellus01_death_singleframe_01': 10183}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Odd key' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Ancient blood ornament kit' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cert_bronze_chainbody", "weight": 1, "count": 1117, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_chainbody", "weight": 1, "count": 57, "noted": True},   # wiki
            {"obj": "obj.cert_adamant_chainbody", "weight": 1, "count": 610, "noted": True},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 1, "count": 57},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 1, "count": 200300, "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 1, "count": 6395, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": 216325, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": 3350, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 8, "count": 75112, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 3045, "noted": True},   # wiki
            {"obj": "obj.cert_sapphire", "weight": 1, "count": 2842, "noted": True},   # wiki
            {"obj": "obj.cert_emerald", "weight": 1, "count": 2842, "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 1, "count": 2842, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 5, "count": 4162, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 4162, "noted": True},   # wiki
            {"obj": "obj.cert_bronze_bar", "weight": 1, "count": 6395, "noted": True},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 2, "count": 166250},   # wiki
            {"obj": "obj.rune_javelin_head", "weight": 8, "count": 6090},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 8, "count": 6090},   # wiki
            {"obj": "obj.cert_raw_seaturtle", "weight": 1, "count": 200300, "noted": True},   # wiki
            {"obj": "obj.airrune", "weight": 1, "count": 200300},   # wiki
            {"obj": "obj.mistrune", "weight": 8, "count": 100150},   # wiki
            {"obj": "obj.chaosrune", "weight": 9, "count": 100150},   # wiki
            {"obj": "obj.soulrune", "weight": 2, "count": 6661000},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.magus_vestige", "num": 1, "den": 720},   # wiki
            {"obj": "obj.chromium_ingot", "num": 3, "den": 720},   # wiki
            {"obj": "obj.soulreaper_axe_eye", "num": 1, "den": 720},   # wiki
            {"obj": "obj.virtus_mask", "num": 1, "den": 2160},   # wiki
            {"obj": "obj.virtus_top", "num": 1, "den": 2160},   # wiki
            {"obj": "obj.virtus_legs", "num": 1, "den": 2160},   # wiki
            {"obj": "obj.duke_sucellus_tablet", "num": 10, "den": 258},   # wiki
            {"obj": "obj.dt2_awakeners_orb", "num": 2, "den": 97},   # wiki
            {"obj": "obj.ice_quartz", "num": 10, "den": 2066},   # wiki
            {"obj": "obj.pineapple_pizza", "num": 10, "den": 54, "count": "3..4"},   # wiki
            {"obj": "obj.3doseprayerrestore", "num": 10, "den": 54},   # wiki
            {"obj": "obj.2dose2combat", "num": 10, "den": 54},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 160, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 160, "clue": "medium"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 160, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 160, "clue": "elite"},   # wiki
        {"obj": "obj.dukesucelluspet", "num": 1, "den": 2500},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
