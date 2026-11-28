# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black dragon."""
template = "dragon"
npc_ids = [252, 253, 254, 255, 256, 257, 258, 259, 8085]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, dragonfire'        # wiki
# max_hit above is first of wiki "21 (Melee), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 200, "strength": 200, "defence": 200, "hitpoints": 190, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 70, "dcrush": 70, "dmagic": 60, "dlight": 50, "dstandard": 50, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 194.7, "category": 'Black Dragons', "masters": ['krystilia', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A fierce dragon with black scales!'   # wiki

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
        {"obj": "obj.dragonhide_black"},   # wiki  VERIFY: cache param_46=dragon_bones
        {"obj": "obj.chickenquest_dragon_coin"},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_knife", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_javelin", "weight": 20, "count": 30},   # wiki
            {"obj": "obj.adamant_dart_p", "weight": 7, "count": 16},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.airrune", "weight": 1, "count": 75},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 196},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 330},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 690},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 6, "count": 10},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.chocolate_cake", "weight": 3, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_dragon", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}
