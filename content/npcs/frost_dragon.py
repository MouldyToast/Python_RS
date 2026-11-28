# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Frost dragon."""
template = "dragon"
npc_ids = [14922]
attack_rate = 4                # wiki attack_speed
attack_style = 'melee, dragonfire'        # wiki
respawn = 7                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 180, "strength": 150, "defence": 150, "hitpoints": 230, "magic": 150, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 90, "dcrush": 15, "dmagic": 50, "dlight": 70, "dstandard": 50, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 235.5, "category": 'Frost Dragons', "masters": ['Nieve', 'Duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Ice to see you, to see you ice!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.frost_dragon_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_sheet", "num": 1, "den": 100},   # wiki
    ],
    "main": {
        "total": 130,
        "entries": [
            {"obj": "obj.rune_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamnt_warhammer", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "20..30"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "100..200"},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 500},   # wiki
            {"obj": "obj.airrune", "weight": 11, "count": "100..200"},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": "60..80"},   # wiki
            {"obj": "obj.mistrune", "weight": 10, "count": "40..60"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "10..20"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 2, "count": "12..20"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 4, "count": "20..35"},   # wiki
            {"obj": "obj.rune_knife", "weight": 5, "count": "10..20"},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 4, "count": "5..10"},   # wiki
            {"obj": "obj.dragon_bones_superior", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 3, "count": 1, "noted": True},   # wiki
            {"obj": "obj.nails_dragon", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "50..100"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "200..500"},   # wiki
            {"obj": "obj.apple_pie", "weight": 5, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
}
