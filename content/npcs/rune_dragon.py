# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rune dragon."""
template = "dragon"
npc_ids = [8027, 8031, 8091]
metal = True                   # cache sym word
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, ranged, magic, dragonfire'        # wiki
# max_hit above is first of wiki "29 (Melee), 31 (Ranged), 26 (Magic), 40 (range special), 50 (Dragonfire)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 284, "strength": 284, "defence": 276, "hitpoints": 330, "magic": 196, "ranged": 246}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 16, "arange": 0, "rngbns": 14, "dstab": 20, "dslash": 115, "dcrush": 90, "dmagic": 30, "dlight": 95, "dstandard": 95, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = 'Its scales seem to be made of runite.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 132 > modal denominator 127; total widened
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.runite_bar"},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 132,
        "entries": [
            {"obj": "obj.rune_platebody", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_arrow", "weight": 8, "count": "30..40"},   # wiki
            {"obj": "obj.wrathrune", "weight": 8, "count": "30..50"},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": "75..150"},   # wiki
            {"obj": "obj.deathrune", "weight": 7, "count": "50..100"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_unfeathered", "weight": 11, "count": "20..30"},   # wiki
            {"obj": "obj.rune_javelin_head", "weight": 15, "count": "20..30"},   # wiki
            {"obj": "obj.cert_dragonstone", "weight": 7, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 6, "count": "2..5", "noted": True},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 5, "count": "30..40"},   # wiki
            {"obj": "obj.dragon_bolts_unfeathered", "weight": 1, "count": "20..40"},   # wiki
            {"obj": "obj.wrath_talisman", "weight": 1, "count": 1},   # wiki
            {"shared": "usefulHerb", "weight": 8},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 300, "clue": "elite"},   # wiki
        {"obj": "obj.xbows_crossbow_limbs_dragon", "num": 1, "den": 800},   # wiki
        {"obj": "obj.dragon_lump", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 8000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
