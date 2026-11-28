# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual Mage — spell caster."""
template = "spell_caster"
npc_ids = [11292]
spell = "fire_wave"          # inferred: wiki max_hit=38        VERIFY
max_hit = 38                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 200)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 100, "hitpoints": 125, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 52, "mbns": 52, "arange": 0, "rngbns": 0, "dstab": 420, "dslash": 400, "dcrush": 420, "dmagic": 200, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 137.5, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
poisonous = {"damage": 4}   # wiki — poisons the player on hit
xp_bonus = 10.0   # wiki
examine = 'A dangerous looking spirit.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 422     # human_unarmedpunch
block_anim = 415      # human_staff_block
death_anim = 836      # human_death
death_anim_ticks = 2
extra_anims = {'human_ddagger_block': 378, 'human_dspear_slash': 380, 'human_dspear_stab': 381, 'human_dspear_block': 383, 'human_throw': 385, 'human_sword_stab': 386, 'human_sword_block': 387, 'human_sword_def': 388, 'human_sword_transdef': 389, 'human_sword_slash': 390, 'human_sword_transslash': 391, 'human_sword_lunge': 392, 'human_axe_smash': 396, 'human_axe_block': 397, 'human_blunt_block': 403, 'human_dhsword_stab': 405, 'human_dhsword_slash': 407, 'human_dhsword_block': 410, 'human_stafforb_block': 420, 'human_unarmedkick': 423, 'human_spear_spike': 428, 'human_spear_lunge': 429, 'human_spear_block': 430, 'human_spear_def': 431, 'human_spear_throw': 432, 'human_farmersfork_stab': 433, 'human_scythe_block': 435, 'human_scythe_slash': 437, 'human_spot_jump': 741, 'human_throw_gnomeball': 783, 'human_death_backwards': 837, 'human_banner_block': 1429, 'human_zamorakspear_block': 1709, 'human_zamorakspear_stab': 1711, 'human_zamorakspear_slash': 1712, 'human_wall_beast_specialattack_start': 1809, 'human_wall_beast_specialattack_ready': 1810, 'human_wall_beast_specialattack_end': 1811, 'human_casting_tele_block': 1819, 'human_casting_tele_block_staff': 1820, 'human_rubber_chicken_attack': 1833, 'human_rubber_chicken_block': 1834, 'human_toadcannon_attack': 2323, 'human_toadcannon_parry': 2324, 'human_toadcannon_fire': 2326, 'human_throw_bucket': 2450, 'human_become_skeleton_death': 2553, 'human_chinchompa_attack': 2779, 'human_play_with_pet_fish_spine': 2786, 'human_feed_pet_fish_spine': 2787, 'human_talk_to_pet_fish_spine': 2788, 'human_ball_attack': 3000, 'human_ball_kick_attack': 3001, 'human_ball_defend': 3002, 'human_chinchompa_defend': 3176, 'human_fungicide_pump_attack': 3331, 'human_fungicide_pump_defend': 3333, 'human_real_swimming_death': 3419, 'human_throw_hoop1': 3602, 'human_throw_hoop2': 3603, 'human_throw_dart1': 3605, 'human_throw_dart2': 3606, 'human_throw_arrow1': 3608, 'human_throw_arrow2': 3609, 'human_boxing_block': 3679, 'human_throw_away': 3685, 'human_knife_slash': 3747, 'human_use_staff_with_crystalball1_fire': 4049, 'human_use_staff_with_crystalball2_fire': 4050, 'human_use_staff_with_crystalball1_fire_battlestaff': 4057, 'human_use_staff_with_crystalball2_fire_battlestaff': 4058, 'human_use_staff_with_crystalball1_mystic_fire_staff': 4065, 'human_use_staff_with_crystalball2_mystic_fire_staff': 4066, 'human_inquisitors_mace_crush': 4503, 'human_nightmare_staff_crush': 4505, 'human_falconer_attack': 5162, 'human_falconer_defend': 5163, 'human_attack_salamander': 5247, 'human_ape_attack': 6278, 'human_ape_defend': 6279, 'human_death_reverse': 7330, 'human_dinhs_bulwark_crush': 7507, 'human_dinhs_bulwark_block': 7512, 'human_dragon_sword_spec': 7515, 'human_elder_maul_attack': 7516, 'human_elder_maul_block': 7517, 'human_chinchompa_attack_pvn': 7618, 'human_casting_tele_block_staff_priority': 7754, 'human_throw_egg_sara': 7994, 'human_throw_egg_guthix': 7995, 'human_throw_egg_zam': 7996, 'human_drink_from_vial_cadava_spotanim': 8149, 'human_spear_wall_spec': 8184, 'human_dhunter_lance_attack': 8288, 'human_dhunter_lance_slash': 8289, 'human_dhunter_lance_crush': 8290, 'human_jormungand_freed_spotanim': 8508, 'human_sword_slash_withdagger': 8638, 'human_carrot_sword_attack': 8640, 'human_carrot_sword_ready': 8642, 'human_death_loop': 9101, 'human_trophy_league03_block': 9160, 'human_xbows_league03_attack': 9205, 'human_xbows_league03_attack_pvn': 9206, 'human_trophy_league03_attack': 9262, 'human_banner_league03_attack': 9270, 'human_banner_league03_block': 9271, 'human_ski_attack': 9347, 'human_ski_defend': 9348, 'human_card_attack01': 9848, 'human_card_defend': 9853, 'human_weapon_bow_venator01_shoot': 9858, 'human_special_accursed': 9961, 'human_special_ursine': 9962, 'human_special02_ursine': 9963, 'human_special01_webweaver': 9964, 'human_casting_tele_block_staff_walkmerge': 10093, 'human_2h_axe_special': 10601, 'human_2h_axe_attack': 10602, 'human_2h_axe_defend': 10603, 'human_castlowlvlalchemy_fire': 10623, 'human_casthighlvlalchemy_fire': 10624, 'human_doom_scorpion_01_player_death_01': 10873, 'human_glaive_ralos01_charged_special': 10914, 'human_glaive_ralos01_uncharged_special': 10916, 'human_glaive_ralos01_uncharged_throw': 10922, 'human_glaive_ralos01_charged_throw': 10923, 'human_atlatl_attack_ranged_01': 11057, 'human_special_atlatl_01': 11060, 'human_spellspear_stab': 11119, 'human_special_voidwaker': 11240, 'human_special02_voidwaker': 11275, 'human_death_idle': 11419, 'human_grape_stomp': 11646, 'human_unarmedpunch_quick': 11736, 'human_unarmedkick_quick': 11737, 'human_throw_pumpkin_beige': 11760, 'human_throw_end': 11761, 'human_throw_pumpkin_white': 11762, 'human_throw_pumpkin_yellow': 11763, 'human_throw_pumpkin_orange': 11764, 'human_throw_pumpkin_red': 11765, 'human_throw_pumpkin_darkgreen': 11766, 'human_throw_pumpkin_powdergrey': 11767, 'human_special_khopesh': 11812, 'human_sword_def_leather_hit_3': 12331, 'human_sword_slash_withsound': 12332, 'human_staff_block_leather_hit_3': 12334, 'human_spear_spike_withsound': 12336, 'human_spear_block_leather_hit_3': 12337, 'human_eye_of_ayak_special': 12394, 'human_eye_of_ayak_normal': 12397, 'human_sailing_cannon01_small01_engage01': 13325, 'human_sailing_cannon01_small01_attack01': 13326, 'human_sailing_cannon01_small01_idle01': 13327, 'human_xmas25_christmas_dinner_attack': 13700, 'human_karambit_attack': 13753, 'human_infernal_tecpatl_attack': 13763, 'human_ibans_orn_melee': 13827, 'human_death_fade': 13992, 'human_weapons_aranei_magic_made_sword_idle': 14089, 'human_weapons_aranei_magic_made_sword_walk': 14090, 'human_weapons_aranei_magic_made_sword_run': 14091, 'human_weapons_aranei_magic_made_sword_unsheath': 14092, 'human_weapons_aranei_magic_made_sword_unsheath_loud': 14093, 'human_weapons_aranei_magic_made_sword_unsheath_silent': 14094, 'human_weapons_aranei_magic_made_sword_sheath': 14095, 'human_weapons_aranei_magic_made_sword_slash': 14096, 'human_weapons_hallowed_flail01_attack01': 14244, 'human_weapons_hallowed_flail01_defend': 14247, 'human_weapons_hallowed_flail01_attack02': 14249, 'human_weapons_crimson_kisten_attack': 14253, 'human_weapons_crimson_kisten_special': 14255, 'human_felling_charge_slow01': 14260, 'human_felling_charge_slow02': 14261, 'human_felling_charge_fast01': 14262, 'human_sword_slash_then_def_then_die': 14409, 'human_sword_def_then_die': 14410, 'human_sword_slash_then_def_then_die_quick': 14411, 'human_sword_def_then_die_quick': 14412}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (master)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (master)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weight rounded: 'Grimy avantoe' 3.125/128 -> 3
# drops VERIFY (scraper): main weight rounded: 'Grimy ranarr weed' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy snapdragon' 2.5/128 -> 2
# drops VERIFY (scraper): main weight rounded: 'Grimy torstol' 8.875/128 -> 9
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.airrune", "weight": 7, "count": 250},   # wiki
            {"obj": "obj.astralrune", "weight": 15, "count": "38..98"},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 25},   # wiki
            {"obj": "obj.lavarune", "weight": 9, "count": "30..60"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.mudrune", "weight": 7, "count": "40..70"},   # wiki
            {"obj": "obj.smokerune", "weight": 2, "count": "100..150"},   # wiki
            {"obj": "obj.soulrune", "weight": 3, "count": 25},   # wiki
            {"obj": "obj.unidentified_avantoe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_snapdragon", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_torstol", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "1300..1337"},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "6900..6942"},   # wiki
            {"obj": "obj.3dose2defense", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.3dose2restore", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.2doseancientbrew", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.3doseancientbrew", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 8, "count": "1..4", "noted": True},   # wiki
            {"obj": "obj.blood_essence_inactive", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": "1..10", "noted": True},   # wiki
            {"obj": "obj.nihil_shard", "weight": 1, "count": "5..9"},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 8, "count": 46, "noted": True},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.ancient_ceremonial_mask", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_top", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_legs", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_gloves", "num": 1, "den": 640},   # wiki
            {"obj": "obj.ancient_ceremonial_boots", "num": 1, "den": 640},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 96, "clue": "hard"},   # wiki
        {"obj": "obj.dragon_boots", "num": 1, "den": 128},   # wiki
    ],
}
