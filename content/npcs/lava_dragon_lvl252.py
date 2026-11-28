# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lava dragon."""
template = "dragon"
npc_ids = [6593]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, dragonfire'        # wiki
# max_hit above is first of wiki "23 (Melee), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 14                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 240, "strength": 220, "defence": 220, "hitpoints": 230, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 90, "dcrush": 90, "dmagic": 80, "dlight": 70, "dstandard": 70, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 248.0, "category": 'Lava Dragons', "masters": ['krystilia']}   # wiki
xp_bonus = 5.0   # wiki
examine = "It's dripping with molten lava."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): main weights sum 130 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.lava_dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.dragonhide_black"},   # wiki  VERIFY: cache param_46=lava_dragon_bones
        {"obj": "obj.lava_scale"},   # wiki  VERIFY: cache param_46=lava_dragon_bones
    ],
    "main": {
        "total": 130,
        "entries": [
            {"obj": "obj.rune_dart", "weight": 6, "count": 12},   # wiki
            {"obj": "obj.rune_knife", "weight": 4, "count": 8},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_javelin", "weight": 10, "count": 20},   # wiki
            {"obj": "obj.firerune", "weight": 7, "count": 75},   # wiki
            {"obj": "obj.bloodrune", "weight": 7, "count": 20},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 6, "count": 30},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.lavarune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.lavarune", "weight": 4, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": 66},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 2960},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 690},   # wiki
            {"obj": "obj.fire_talisman", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_fire_orb", "weight": 5, "count": 15, "noted": True},   # wiki
            {"obj": "obj.chocolate_cake", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 7, "count": 15},   # wiki
            {"shared": "herb", "weight": 5, "count": "1..2"},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_dragon", "num": 1, "den": 18},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
}
