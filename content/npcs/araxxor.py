# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Araxxor — spell caster."""
template = "spell_caster"
npc_ids = [13668]
spell = "fire_wave"          # inferred: cb=890        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'all'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 320, "strength": 320, "defence": 170, "hitpoints": 1020, "magic": 218, "ranged": 241}   # wiki
bonuses = {"attbns": 218, "strbns": 10, "amagic": 260, "mbns": 5, "arange": 283, "rngbns": 35, "dstab": 160, "dslash": 75, "dcrush": 15, "dmagic": 237, "dlight": 218, "dstandard": 218, "dheavy": 218}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1708.0, "category": 'Araxytes, Bosses, Spiders', "masters": ['nieve', 'duradel', 'turael', 'spria', 'konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 67.5   # wiki
examine = 'A seriously scary spider.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11479   # npc_araxxor_01_attack_magic_01
block_anim = 11473    # npc_araxxor_01_idle_01 (idle fallback)
death_anim = 11481    # npc_araxxor_01_death_01
death_anim_ticks = 5
attack_sounds = ['synth_9416', 'synth_9419', 'synth_9422']
death_sounds = ['synth_9434', 'synth_9471', 'synth_9420', 'synth_9393']
extra_anims = {'npc_araxxor_01_attack_ranged_01': 11476, 'npc_araxxor_01_attack_acid_leak_01': 11477, 'npc_araxxor_01_attack_acid_spray_01': 11478, 'npc_araxxor_01_attack_melee_01': 11480, 'npc_araxxor_01_spawn_01': 11482, 'npc_araxxor_01_attack_slow_melee_01': 11483, 'npc_araxxor_01_attack_slow_ranged_01': 11484, 'npc_araxxor_01_death_loop_01': 11485, 'npc_araxxor_01_death_loot_01': 11486, 'npc_araxxor_01_attack_melee_enraged_01': 11487, 'npc_araxxor_01_enrage_transition_01': 11488, 'npc_araxxor_01_enrage_transition_02': 11489, 'npc_araxxor_01_acid_cannon_01': 11493}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Coagulated venom' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 115,
        "entries": [
            {"obj": "obj.cert_rune_kiteshield", "weight": 8, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_rune_platelegs", "weight": 8, "count": 2, "noted": True},   # wiki
            {"obj": "obj.dragon_mace", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.cert_rune_2h_sword", "weight": 1, "count": 5, "noted": True},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 250},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 80},   # wiki
            {"obj": "obj.mudrune", "weight": 1, "count": 100},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 180},   # wiki
            {"obj": "obj.yew_seed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": 120, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 4, "count": 85, "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 4, "count": 21, "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 3, "count": 70, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 12, "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 1, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "weight": 1, "count": 120, "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 1, "count": 1200, "noted": True},   # wiki
            {"obj": "obj.teleportscroll_spidercave", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.cert_earth_orb", "weight": 6, "count": 45, "noted": True},   # wiki
            {"obj": "obj.araxyte_venom_sack", "weight": 5, "count": 6},   # wiki
            {"obj": "obj.cert_mortmyremushroom", "weight": 4, "count": 24, "noted": True},   # wiki
            {"obj": "obj.cert_antidote++3", "weight": 4, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 3, "count": 8, "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 2, "count": 40, "noted": True},   # wiki
            {"obj": "obj.araxyte_venom_sack", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.cert_hollow_bark", "weight": 1, "count": 15, "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.noxious_halberd_part_3", "num": 1, "den": 200},   # wiki
            {"obj": "obj.noxious_halberd_part_1", "num": 1, "den": 200},   # wiki
            {"obj": "obj.noxious_halberd_part_2", "num": 1, "den": 200},   # wiki
            {"obj": "obj.araxyte_fang", "num": 1, "den": 600},   # wiki
            {"obj": "obj.araxyte_venom_sack", "num": 1, "den": 16},   # wiki
            {"obj": "obj.1dose2combat", "num": 1, "den": 16},   # wiki
            {"obj": "obj.4doseprayerrestore", "num": 1, "den": 8},   # wiki
            {"obj": "obj.shark", "num": 1, "den": 16, "count": "2..3"},   # wiki
            {"obj": "obj.wild_pie", "num": 1, "den": 16, "count": "2..3"},   # wiki
            {"obj": "obj.poh_araxyte_head", "num": 1, "den": 250},   # wiki
            {"obj": "obj.jar_of_venom", "num": 1, "den": 1500},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 50, "clue": "elite"},   # wiki
        {"obj": "obj.araxxorpet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
