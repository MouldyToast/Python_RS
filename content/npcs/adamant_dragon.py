# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Adamant dragon."""
template = "dragon"
npc_ids = [8030, 8090]
metal = True                   # cache sym word
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, ranged, magic, dragonfire'        # wiki
# max_hit above is first of wiki "29 (Melee), 20 (Ranged), 20 (Magic), 50 (Dragonfire), 25 (Poison special)" (multi-style)   VERIFY
respawn = 22                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 280, "strength": 280, "defence": 272, "hitpoints": 295, "magic": 186, "ranged": 186}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 110, "dcrush": 85, "dmagic": 30, "dlight": 95, "dstandard": 95, "dheavy": 65}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 324.5, "category": 'Metal Dragons', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Its scales seem to be made of adamantite.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.adamantite_bar", "count": 2},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 110,
        "entries": [
            {"obj": "obj.adamant_platebody", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 8, "count": "30..40"},   # wiki
            {"obj": "obj.wrathrune", "weight": 8, "count": "10..30"},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": "60..120"},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": "30..60"},   # wiki
            {"obj": "obj.adamant_javelin_head", "weight": 8, "count": "40..50"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite_unfeathered", "weight": 11, "count": "20..40"},   # wiki
            {"obj": "obj.cert_diamond", "weight": 7, "count": "1..3", "noted": True},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 7, "count": "20..30"},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 6, "count": "8..20", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 4, "count": "5..35", "noted": True},   # wiki
            {"obj": "obj.dragon_bolts_unfeathered", "weight": 1, "count": "15..20"},   # wiki
            {"obj": "obj.wrath_talisman", "weight": 1, "count": 1},   # wiki
            {"shared": "usefulHerb", "weight": 8},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 320, "clue": "elite"},   # wiki
        {"obj": "obj.xbows_crossbow_limbs_dragon", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dragon_slice", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 9000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
