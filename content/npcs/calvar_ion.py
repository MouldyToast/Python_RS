# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Calvar'ion."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [11993, 11994]
max_hit = 26                    # wiki
attack_rate = 6                # wiki attack_speed
attack_style = 'slash, magic'        # wiki
respawn = 14                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 250, "defence": 225, "hitpoints": 150, "magic": 178, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 130, "dslash": 128, "dcrush": -10, "dmagic": 198, "dlight": 211, "dstandard": 211, "dheavy": 211}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 322.5, "category": 'Skeletons, Bosses', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Only the true lord & king of the lands can lift his burden.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9969    # npc_vetion_attack_magic_01
block_anim = 9973     # npc_vetion_defend_parry_01
death_anim = 9980     # npc_vetion_death_01
attack_sounds = ['synth_6862', 'synth_6850', 'synth_5893', 'synth_6955', 'synth_6856']
block_sounds = ['synth_6889', 'synth_6855']
death_sounds = ['synth_6978', 'synth_6948', 'synth_6975', 'synth_6851']
extra_anims = {'npc_vetion_attack_magic_02': 9970, 'npc_vetion_attack_melee_01': 9971, 'npc_vetion_attack_melee_02': 9972, 'npc_vetion_defend_parry_02': 9974, 'npc_vetion_defend_shield_01': 9975, 'npc_vetion_defend_shield_02': 9976, 'npc_vetion_spawn_01': 9977, 'npc_vetion_enrage_01': 9978, 'npc_vetion_enrage_02': 9979, 'npc_vetion_death_02': 9981}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.dark_crab", "weight": 5, "count": 8},   # wiki
            {"obj": "obj.4dose2restore", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.staff_of_zaros", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 220},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 120},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 180},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 180},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 4, "count": 17, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 3, "count": 7, "noted": True},   # wiki
            {"obj": "obj.uncut_dragonstone", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 6, "count": 200, "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 5, "count": 19, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_plank_oak", "weight": 5, "count": 220, "noted": True},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 3, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_mortmyremushroom", "weight": 2, "count": 120, "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 5, "count": 35, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 1, "count": 60, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 12000},   # wiki
            {"obj": "obj.yew_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 4, "count": 60, "noted": True},   # wiki
            {"obj": "obj.cert_sanfew_salve_4_dose", "weight": 5, "count": 6, "noted": True},   # wiki
            {"obj": "obj.wilderness_fishing_bait", "weight": 1, "count": 280},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dragon_2h_sword", "num": 1, "den": 358},   # wiki
            {"obj": "obj.dragon_pickaxe", "num": 1, "den": 358},   # wiki
            {"obj": "obj.wbr_vetion_skull", "num": 1, "den": 618},   # wiki
            {"obj": "obj.rotg", "num": 1, "den": 716},   # wiki
            {"obj": "obj.wbr_voidwaker_blade", "num": 1, "den": 912},   # wiki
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
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 100, "clue": "elite"},   # wiki
        {"obj": "obj.vetion_pet", "num": 1, "den": 2800},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
