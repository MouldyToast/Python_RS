# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Phantom Muspah — spell caster."""
template = "spell_caster"
npc_ids = [12079]
spell = "fire_wave"          # inferred: cb=741        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic'        # wiki
# max_hit above is first of wiki "72 (Ranged), 79 (Magic), 80 (Shockwave)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 65)   # wiki
stats = {"attack": 280, "strength": 280, "defence": 200, "hitpoints": 75, "magic": 180, "ranged": 336}   # wiki
bonuses = {"attbns": 393, "strbns": 11, "amagic": 280, "mbns": 180, "arange": 64, "rngbns": 6, "dstab": 185, "dslash": 134, "dcrush": 120, "dmagic": 437, "dlight": 56, "dstandard": 56, "dheavy": 56}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1763.7, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 107.5   # wiki
examine = 'Imagination gone wild.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9918    # npc_muspah_attack_magic_01
block_anim = 9913     # npc_muspah_idle_01 (idle fallback)
death_anim = 9939     # npc_muspah_death_01
extra_anims = {'npc_muspah_attack_melee_01': 9920, 'npc_muspah_attack_ranged_01': 9922, 'npc_muspah_attack_summon_01': 9923, 'npc_muspah_attack_explosion_01': 9925, 'npc_muspah_teleport_attack_01': 9930, 'npc_muspah_spawn_01': 9938, 'npc_muspah_death_02': 9941, 'npc_muspah_smoke_death_01': 9948, 'npc_muspah_spike_spawn_01': 9949, 'npc_muspah_spike_spawn_02': 9952}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Charged ice' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weight rounded: 'Raw shark' 3.75/235 -> 4
# drops VERIFY (scraper): main weight rounded: 'Shark lure' 3.75/235 -> 4
# drops VERIFY (scraper): main weight rounded: 'Manta ray' 2.5/235 -> 2
drops = {
    "main": {
        "total": 235,
        "entries": [
            {"obj": "obj.cert_rune_kiteshield", "weight": 10, "count": 3, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 5, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.cert_rune_platelegs", "weight": 5, "count": 3, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.black_dragonhide_body", "weight": 5, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 4, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.rune_sword", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 10, "count": 146, "rolls": 2},   # wiki
            {"obj": "obj.soulrune", "weight": 10, "count": 380, "rolls": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": 428, "rolls": 2},   # wiki
            {"obj": "obj.smokerune", "weight": 15, "count": 314, "rolls": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 480, "rolls": 2},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 1964, "rolls": 2},   # wiki
            {"obj": "obj.mcannonball", "weight": 5, "count": 670, "rolls": 2},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 3, "count": 40, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.yew_seed", "weight": 5, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.torstol_seed", "weight": 5, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 5, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 5, "count": 3, "rolls": 2},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 4, "count": 5, "rolls": 2},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 3, "count": 5, "rolls": 2},   # wiki
            {"obj": "obj.spirit_tree_seed", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 10, "count": 22, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 10, "count": 180, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_plank_teak", "weight": 10, "count": 22, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_molten_glass", "weight": 15, "count": 89, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 2314, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_coal", "weight": 5, "count": 163, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": 18, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 2, "count": 101, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_water_orb", "weight": 15, "count": 21, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.dragon_bolts_unfeathered", "weight": 10, "count": 89, "rolls": 2},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 3, "count": 21, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 4, "count": 28, "noted": True},   # wiki
            {"obj": "obj.shark_lure", "weight": 4, "count": 56},   # wiki
            {"obj": "obj.cert_mantaray", "weight": 2, "count": 28, "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.ancient_essence", "num": 60, "den": 100, "count": "540..599"},   # wiki
            {"obj": "obj.ancient_essence", "num": 23, "den": 100, "count": "885..995"},   # wiki
            {"obj": "obj.ancient_essence", "num": 10, "den": 100, "count": "1970..2060"},   # wiki
            {"obj": "obj.frozen_cache", "num": 4, "den": 100},   # wiki
            {"obj": "obj.ancient_icon", "num": 2, "den": 100},   # wiki
            {"obj": "obj.venator_shard", "num": 1, "den": 100},   # wiki
            {"obj": "obj.shark", "num": 1, "den": 9, "count": "4..6"},   # wiki
            {"obj": "obj.summer_pie", "num": 1, "den": 9, "count": "4..6"},   # wiki
            {"obj": "obj.3doseancientbrew", "num": 1, "den": 9, "count": "1..2"},   # wiki
            {"obj": "obj.3doserangerspotion", "num": 1, "den": 9, "count": "1..3"},   # wiki
            {"obj": "obj.3dose2restore", "num": 1, "den": 9, "count": "2..3"},   # wiki
            {"obj": "obj.3doseprayerrestore", "num": 1, "den": 9, "count": "2..3"},   # wiki
            {"obj": "obj.cert_unidentified_kwuarm", "num": 5, "den": 752, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "num": 4, "den": 752, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "num": 4, "den": 752, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "num": 3, "den": 752, "count": 6, "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 30, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 45, "clue": "elite"},   # wiki
        {"obj": "obj.muspahpet", "num": 1, "den": 2500},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
