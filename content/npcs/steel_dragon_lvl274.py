# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Steel dragon."""
template = "dragon"
npc_ids = [7255]
metal = True                   # cache sym word
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, dragonfire'        # wiki
# max_hit above is first of wiki "24 (Melee), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 235, "strength": 235, "defence": 235, "hitpoints": 250, "magic": 130, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 70, "dcrush": 70, "dmagic": 30, "dlight": 90, "dstandard": 90, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 256.2, "category": 'Metal Dragons', "masters": ['konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Its scales seem to be made of steel.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 129 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.steel_bar", "count": 5},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "pre_roll": [
        {"obj": "obj.dragon_plateskirt", "num": 1, "den": 512},   # wiki
        {"obj": "obj.dragon_platelegs", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.rune_dart_p", "weight": 7, "count": 12},   # wiki
            {"obj": "obj.rune_mace", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_knife", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.rune_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bloodrune", "weight": 19, "count": 20},   # wiki
            {"obj": "obj.rune_javelin", "weight": 20, "count": 7},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 6, "count": "2..12"},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": 470},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 650},   # wiki
            {"obj": "obj.3dose2attack", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_limbs_runite", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.runite_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.2dose2defense", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.curry", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.curry", "weight": 1, "count": 2},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 64, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
