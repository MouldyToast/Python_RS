# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Brutal green dragon."""
template = "dragon"
npc_ids = [2918]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, magic, dragonfire'        # wiki
# max_hit above is first of wiki "18 (Melee; Magic), 50 (Dragonfire)" (multi-style)   VERIFY
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 268, "strength": 168, "defence": 168, "hitpoints": 175, "magic": 168, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 70, "dcrush": 70, "dmagic": 60, "dlight": 50, "dstandard": 50, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'It appears intelligent and savage.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weights sum 136 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.dragonhide_green", "count": 2},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "main": {
        "total": 136,
        "entries": [
            {"obj": "obj.adamant_dart_p", "weight": 5, "count": 25},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.brut_mithril_spear", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_knife", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_thrownaxe", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.adamant_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bloodrune", "weight": 29, "count": 20},   # wiki
            {"obj": "obj.lavarune", "weight": 8, "count": 35},   # wiki
            {"obj": "obj.steamrune", "weight": 6, "count": 37},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 17},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 10, "count": 12},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 3, "count": 5, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 242},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 621},   # wiki
            {"obj": "obj.curry", "weight": 2, "count": "1..2"},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_dragon", "num": 1, "den": 28},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}
