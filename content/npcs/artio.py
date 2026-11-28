# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Artio."""
template = "ranged"
npc_ids = [11992]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 5                # wiki attack_speed
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "35 (Crush), 50 (Magic), 17 (Ranged)" (multi-style)   VERIFY
respawn = 11                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 270, "defence": 150, "hitpoints": 450, "magic": 90, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 60, "rngbns": 18, "dstab": 125, "dslash": 110, "dcrush": 110, "dmagic": 0, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 518.0, "category": 'Bears, Bosses', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 15.0   # wiki
examine = 'She looks mad that her forest has died.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10012   # npc_callisto_attack_melee01
block_anim = 10011    # npc_callisto_idle01 (idle fallback)
death_anim = 10017    # npc_callisto_death01
attack_sounds = ['synth_6937', 'synth_6873', 'synth_6900', 'synth_6849', 'synth_6890']
death_sounds = ['synth_6885', 'synth_5821', 'synth_5898', 'synth_6959']
extra_anims = {'npc_callisto_attack_ranged01': 10013, 'npc_callisto_attack_magic01': 10014, 'npc_callisto_spawn01': 10016}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.dark_crab", "weight": 5, "count": 9},   # wiki
            {"obj": "obj.4dose2restore", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 300},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 220},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 140},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 150},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 190},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 4, "count": 17, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 3, "count": 7, "noted": True},   # wiki
            {"obj": "obj.uncut_dragonstone", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 5, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_mahogany_logs", "weight": 6, "count": 200, "noted": True},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 3, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_toadflax", "weight": 1, "count": 40, "noted": True},   # wiki
            {"obj": "obj.cert_coconut", "weight": 2, "count": 30, "noted": True},   # wiki
            {"obj": "obj.cert_dragonhide_red", "weight": 3, "count": 55, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 12000},   # wiki
            {"obj": "obj.wilderness_fishing_bait", "weight": 1, "count": 300},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 4, "count": 60, "noted": True},   # wiki
            {"obj": "obj.yew_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dragon_2h_sword", "num": 1, "den": 358},   # wiki
            {"obj": "obj.dragon_pickaxe", "num": 1, "den": 358},   # wiki
            {"obj": "obj.wbr_callisto_claws", "num": 1, "den": 618},   # wiki
            {"obj": "obj.heavy_ring", "num": 1, "den": 716},   # wiki
            {"obj": "obj.wbr_voidwaker_hilt", "num": 1, "den": 912},   # wiki
            {"obj": "obj.blighted_anglerfish", "num": 1, "den": 18, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_karambwan", "num": 1, "den": 18, "count": "5..6"},   # wiki
            {"obj": "obj.blighted_3dose2restore", "num": 1, "den": 18, "count": "3..4"},   # wiki
            {"obj": "obj.blighted_4dose2restore", "num": 1, "den": 18, "count": "3..4"},   # wiki
            {"obj": "obj.2doserangerspotion", "num": 1, "den": 18, "count": "2..3"},   # wiki
            {"obj": "obj.2dose2combat", "num": 1, "den": 18, "count": "2..3"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.callisto_pet", "num": 1, "den": 2800},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
