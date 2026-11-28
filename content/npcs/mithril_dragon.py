# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mithril dragon."""
template = "dragon"
npc_ids = [2919, 8089]
metal = True                   # cache sym word
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, magic, magical ranged, dragonfire'        # wiki
# max_hit above is first of wiki "28 (Melee), 18 (Magic), 18 (Magical ranged), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 268, "strength": 268, "defence": 268, "hitpoints": 254, "magic": 168, "ranged": 168}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 100, "dcrush": 70, "dmagic": 30, "dlight": 90, "dstandard": 90, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 266.5, "category": 'Metal Dragons', "masters": ['nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'Experimenting with mithril gone bad!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 135 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.mithril_bar", "count": 3},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 135,
        "entries": [
            {"obj": "obj.rune_battleaxe", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_dart_p", "weight": 7, "count": 14},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_knife", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.rune_mace", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bloodrune", "weight": 19, "count": 27},   # wiki
            {"obj": "obj.rune_javelin", "weight": 14, "count": 8},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 6, "count": "10..21"},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.shark", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.brutal_2doseprayerrestore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.shark", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.brutal_2dose2attack", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2defense", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2strength", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": 600},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 876},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 7, "count": 15},   # wiki
            {"obj": "obj.brut_barbarian_bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.runite_bar", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.brut_document_0", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.brut_dragon_full_helm", "num": 1, "den": 32768},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 350, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
