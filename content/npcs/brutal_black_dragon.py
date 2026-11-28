# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Brutal black dragon."""
template = "dragon"
npc_ids = [7275]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, magic, dragonfire'        # wiki
# max_hit above is first of wiki "29 (Melee; Magic), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 330, "strength": 210, "defence": 258, "hitpoints": 315, "magic": 250, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 70, "dcrush": 70, "dmagic": 60, "dlight": 50, "dstandard": 50, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 346.4, "category": 'Black Dragons', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'It appears intelligent and savage.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 136 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.dragonhide_black", "count": 2},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 136,
        "entries": [
            {"obj": "obj.brut_rune_spear", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.rune_spear", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.rune_dart", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.rune_longsword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_dragonhide_body", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_knife", "weight": 2, "count": 25},   # wiki
            {"obj": "obj.rune_thrownaxe", "weight": 2, "count": 30},   # wiki
            {"obj": "obj.black_dragon_vambraces", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_platebody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_javelin", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": 75},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.soulrune", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.lawrune", "weight": 7, "count": 75},   # wiki
            {"obj": "obj.rune_arrow", "weight": 7, "count": 75},   # wiki
            {"obj": "obj.cert_lava_scale", "weight": 4, "count": 5, "noted": True},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 3, "count": 40},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 2, "count": 40},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 2, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 370},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": "540..929"},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 2200},   # wiki
            {"obj": "obj.anglerfish", "weight": 8, "count": 2},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dragon_platelegs", "num": 1, "den": 512},   # wiki
            {"obj": "obj.dragon_plateskirt", "num": 1, "den": 512},   # wiki
            {"obj": "obj.dragon_spear", "num": 1, "den": 512},   # wiki
            {"obj": "obj.uncut_dragonstone", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_dragon", "num": 1, "den": 20},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}
