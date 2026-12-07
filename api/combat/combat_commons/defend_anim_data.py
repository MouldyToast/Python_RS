"""
defend_anim_data.py - per-item defend animation (param.defend_anim).

Source: OpenRune items.toml (weapon overrides + category defaults)
+ osrs-dumps dump.obj (shields: wearpos=lefthand -> human_shield_defence).
1173 items across 33 distinct sequences.

Shields use human_shield_defence (1156) — a dedicated shield block
animation distinct from human_unarmedblock (424).  Items with explicit
overrides (e.g. Dinh's Bulwark -> 7512) keep their specific animation.
Defenders (parryingdagger) also use human_shield_defence.

OpenRune PlayerExtensions.resolveDefendAnim priority:
  1. lefthand (shield) defend_anim, if != human_unarmedblock
  2. righthand (weapon) defend_anim
  3. fallback: human_unarmedblock (424)

Items not in this dict use the default (424).
"""

UNARMED_BLOCK_ANIM = 424

# {obj_id: defend_seq_id}
DEFEND_ANIMS = {
    34715: 15133, 34717: 15133,  # Obligator (charged and uncharged)
    # seq.human_ddagger_hack (377)
    19912: 377,  # zombie_head
    # seq.human_ddagger_block (378)
    1215: 378, 1231: 378, 5680: 378, 5698: 378,  # dragon_dagger, dragon_dagger_p, dragon_dagger_p+, dragon_dagger_p++
    10581: 378, 10582: 378, 10583: 378, 10584: 378,  # contact_keris, contact_keris_p, contact_keris_p+, contact_keris_p++
    20407: 378, 20779: 378, 22316: 378, 22719: 378,  # br_dragon_dagger, hw16_reward_knife, osb5_sword, xmas18_candycane
    # seq.human_dspear_block (383)
    1249: 383, 1263: 383, 3176: 383, 5716: 383,  # dragon_spear, dragon_spear_p, tbwt_dragon_spear_kp, dragon_spear_p+
    5730: 383,  # dragon_spear_p++
    # seq.human_sword_def (388)
    35: 388, 278: 388, 667: 388, 746: 388,  # excalibur, cattleprod, faladian_sword, deathdagger
    747: 388, 975: 388, 1203: 388, 1205: 388,  # deathdaggerdone, machette, iron_dagger, bronze_dagger
    1207: 388, 1209: 388, 1211: 388, 1213: 388,  # steel_dagger, mithril_dagger, adamant_dagger, rune_dagger
    1217: 388, 1219: 388, 1221: 388, 1223: 388,  # black_dagger, iron_dagger_p, bronze_dagger_p, steel_dagger_p
    1225: 388, 1227: 388, 1229: 388, 1233: 388,  # mithril_dagger_p, adamant_dagger_p, rune_dagger_p, black_dagger_p
    1235: 388, 1277: 388, 1279: 388, 1281: 388,  # poisoned_dagger_p, bronze_sword, iron_sword, steel_sword
    1283: 388, 1285: 388, 1287: 388, 1289: 388,  # black_sword, mithril_sword, adamant_sword, rune_sword
    1291: 388, 1293: 388, 1295: 388, 1297: 388,  # bronze_longsword, iron_longsword, steel_longsword, black_longsword
    1299: 388, 1301: 388, 1303: 388, 1305: 388,  # mithril_longsword, adamant_longsword, rune_longsword, dragon_longsword
    1321: 388, 1323: 388, 1325: 388, 1327: 388,  # bronze_scimitar, iron_scimitar, steel_scimitar, black_scimitar
    1329: 388, 1331: 388, 1333: 388, 2402: 388,  # mithril_scimitar, adamant_scimitar, rune_scimitar, silverlight
    2952: 388, 2961: 388, 2963: 388, 3757: 388,  # dagger_wolfbane, silver_sickle, silver_sickle_blessed, viking_sword
    3899: 388, 4068: 388, 4503: 388, 4508: 388,  # iron_sickle, castlewars_sword, castlewars_sword_2, castlewars_sword_3
    4587: 388, 5668: 388, 5670: 388, 5672: 388,  # dragon_scimitar, iron_dagger_p+, bronze_dagger_p+, steel_dagger_p+
    5674: 388, 5676: 388, 5678: 388, 5682: 388,  # mithril_dagger_p+, adamant_dagger_p+, rune_dagger_p+, black_dagger_p+
    5684: 388, 5686: 388, 5688: 388, 5690: 388,  # poisoned_dagger_p+, iron_dagger_p++, bronze_dagger_p++, steel_dagger_p++
    5692: 388, 5694: 388, 5696: 388, 5700: 388,  # mithril_dagger_p++, adamant_dagger_p++, rune_dagger_p++, black_dagger_p++
    5702: 388, 6313: 388, 6315: 388, 6317: 388,  # poisoned_dagger_p++, machette_opal, machette_jade, machette_redtopaz
    6523: 388, 6525: 388, 6591: 388, 6593: 388,  # tzhaar_splitsword, tzhaar_knife, white_dagger, white_dagger_p
    6595: 388, 6597: 388, 6605: 388, 6607: 388,  # white_dagger_p+, white_dagger_p++, white_sword, white_longsword
    6611: 388, 6745: 388, 6746: 388, 7140: 388,  # white_scimitar, agrith_silverlight_dyed, darklight, fever_cutlass_unlucky_jenkins_lucky_cutlass
    7141: 388, 7142: 388, 7409: 388, 7433: 388,  # fever_cutlass_brasshand_harry, fever_rapier_mallard, fairy_enchanted_secateurs, hundred_spoon
    7435: 388, 7437: 388, 7443: 388, 7447: 388,  # hundred_whisk, hundred_spork, hundred_skewer, hundred_knife
    7451: 388, 7675: 388, 7806: 388, 8872: 388,  # hundred_cleaver, poh_wooden_sword, soulbane_anger_swordq, dttd_bone_dagger
    8874: 388, 8876: 388, 8878: 388, 9703: 388,  # dttd_bone_dagger_p, dttd_bone_dagger_p+, dttd_bone_dagger_p++, aide_shortsword
    10129: 388, 10146: 388, 10147: 388, 10148: 388,  # hunting_barbed_harpoon, orange_salamander, red_salamander, black_salamander
    10149: 388, 11037: 388, 11711: 388, 11902: 388,  # green_salamander, olaf2_brine_sabre, nzone_fairysecateurs, leafbladed_sword
    12357: 388, 12389: 388, 13108: 388, 13109: 388,  # katana, rune_scimitar_gold, wilderness_sword_easy, wilderness_sword_medium
    13110: 388, 13111: 388, 19675: 388, 20000: 388,  # wilderness_sword_hard, wilderness_sword_elite, arclight, dragon_scimitar_ornament
    20406: 388, 20483: 388, 20554: 388, 20781: 388,  # br_dragon_scimitar, castlewars_sword_3_broken, br_obsidian_sword, hw16_cutscene_knife
    21009: 388, 21028: 388, 21031: 388, 21033: 388,  # dragon_shortsword, dragon_harpoon, infernal_harpoon, infernal_harpoon_empty
    21059: 388, 21206: 388, 21646: 388, 22324: 388,  # mistmyst_cutscene_knife, br_dragon_sword, granite_longsword, ghrazi_rapier
    22331: 388, 22433: 388, 22435: 388, 22613: 388,  # deadman_starter_sword, silver_sickle_emerald, silver_sickle_enchanted, vestas_longsword
    23206: 388, 23330: 388, 23332: 388, 23334: 388,  # dual_sai, rune_scimitar_guthix, rune_scimitar_saradomin, rune_scimitar_zamorak
    23615: 388, 23628: 388, 23762: 388, 23764: 388,  # br_vestas_longsword, br_ghrazi_rapier, crystal_harpoon, crystal_harpoon_inactive
    23823: 388, 23864: 388, 23995: 388, 23997: 388,  # gauntlet_harpoon_hm, gauntlet_harpoon, blade_of_saeldor, blade_of_saeldor_inactive
    24157: 388, 24537: 388, 24539: 388, 24551: 388,  # castlewars_sword_3_trouver, easter20_carrot_sword, easter20_carrot_sword_gold, blade_of_saeldor_infinite
    24617: 388, 24619: 388, 24693: 388, 24695: 388,  # bh_vestas_longsword, bh_vestas_longsword_inactive, silver_sickle_ruby, silver_sickle_ruby_enchanted
    24697: 388, 24880: 388, 25059: 388, 25114: 388,  # blisterwood_sickle, wearable_saw, trailblazer_harpoon, league_trailblazer_harpoon
    25367: 388, 25373: 388, 25734: 388, 25870: 388,  # trailblazer_harpoon_empty, trailblazer_harpoon_no_infernal, ghrazi_rapier_or, blade_of_saeldor_infinite_ithell
    25872: 388, 25874: 388, 25876: 388, 25878: 388,  # blade_of_saeldor_infinite_iorwerth, blade_of_saeldor_infinite_trahaearn, blade_of_saeldor_infinite_cadarn, blade_of_saeldor_infinite_crwys
    25880: 388, 25882: 388, 26219: 388, 27246: 388,  # blade_of_saeldor_infinite_meilyr, blade_of_saeldor_infinite_amlodd, osmumtens_fang, osmumtens_fang_ornament
    27690: 388, 27859: 388, 27869: 388, 27904: 388,  # voidwaker, bh_dragon_longsword_imbue, br_voidwaker, vestas_longsword_bh
    27906: 388, 28019: 388, 28021: 388, 28023: 388,  # vestas_longsword_bh_inactive, bh_dragon_dagger_corrupted, bh_dragon_dagger_p_corrupted, bh_dragon_dagger_p+_corrupted
    28025: 388, 28029: 388, 28031: 388, 28033: 388,  # bh_dragon_dagger_p++_corrupted, bh_dragon_shortsword_corrupted, bh_dragon_scimitar_corrupted, bh_dragon_longsword_corrupted
    28531: 388, 28834: 388, 29084: 388, 29589: 388,  # deadman_blighted_voidwaker, mountain_salamander, sulphur_blades, emberlight
    29607: 388, 30305: 388, 30340: 388, 30342: 388,  # deadman_voidwaker, arclight_inactive, echo_gauntlet_crystal_dagger_t3, trailblazer_reloaded_harpoon
    30343: 388, 30349: 388, 30369: 388, 30388: 388,  # trailblazer_reloaded_harpoon_empty, trailblazer_reloaded_harpoon_no_infernal, weapon_of_sol, thunder_khopesh
    # seq.human_axe_block (397)
    1265: 397, 1267: 397, 1269: 397, 1271: 397,  # bronze_pickaxe, iron_pickaxe, steel_pickaxe, adamant_pickaxe
    1273: 397, 1275: 397, 1349: 397, 1351: 397,  # mithril_pickaxe, rune_pickaxe, iron_axe, bronze_axe
    1353: 397, 1355: 397, 1357: 397, 1359: 397,  # steel_axe, mithril_axe, adamant_axe, rune_axe
    1361: 397, 1363: 397, 1365: 397, 1367: 397,  # black_axe, iron_battleaxe, steel_battleaxe, black_battleaxe
    1369: 397, 1371: 397, 1373: 397, 1375: 397,  # mithril_battleaxe, adamant_battleaxe, rune_battleaxe, bronze_battleaxe
    1377: 397, 3095: 397, 3096: 397, 3097: 397,  # dragon_battleaxe, bronze_claws, iron_claws, steel_claws
    3098: 397, 3099: 397, 3100: 397, 3101: 397,  # black_claws, mithril_claws, adamant_claws, rune_claws
    4890: 397, 6587: 397, 6589: 397, 6739: 397,  # barrows_dharok_weapon_broken, white_claws, white_battleaxe, dragon_axe
    7671: 397, 7673: 397, 7807: 397, 10491: 397,  # poh_boxing_gloves_red, poh_boxing_gloves_blue, soulbane_anger_axeq, anma_axe
    11719: 397, 11720: 397, 11721: 397, 11920: 397,  # nzone_rune_pickaxe, nzone_mithril_pickaxe, nzone_iron_pickaxe, dragon_pickaxe
    12297: 397, 12797: 397, 13241: 397, 13242: 397,  # black_pickaxe, dragon_pickaxe_pretty, infernal_axe, infernal_axe_empty
    13243: 397, 13244: 397, 20011: 397, 20014: 397,  # infernal_pickaxe, infernal_pickaxe_empty, 3a_axe, 3a_pickaxe
    20552: 397, 20727: 397, 23276: 397, 23279: 397,  # br_rune_battleaxe, leafbladed_battleaxe, trail_gilded_pickaxe, trail_gilded_axe
    23673: 397, 23675: 397, 23677: 397, 23680: 397,  # crystal_axe, crystal_axe_inactive, zalcano_pickaxe, crystal_pickaxe
    23682: 397, 23821: 397, 23822: 397, 23862: 397,  # crystal_pickaxe_inactive, gauntlet_axe_hm, gauntlet_pickaxe_hm, gauntlet_axe
    23863: 397, 25063: 397, 25066: 397, 25110: 397,  # gauntlet_pickaxe, trailblazer_pickaxe, trailblazer_axe, league_trailblazer_axe
    25112: 397, 25369: 397, 25371: 397, 25376: 397,  # league_trailblazer_pickaxe, trailblazer_pickaxe_empty, trailblazer_axe_empty, trailblazer_pickaxe_no_infernal
    25378: 397, 28037: 397, 28039: 397, 28196: 397,  # trailblazer_axe_no_infernal, bh_dragon_battleaxe_corrupted, bh_dragon_claws_corrupted, bronze_axe_2h
    28199: 397, 28202: 397, 28205: 397, 28208: 397,  # iron_axe_2h, steel_axe_2h, black_axe_2h, mithril_axe_2h
    28211: 397, 28214: 397, 28217: 397, 28220: 397,  # adamant_axe_2h, rune_axe_2h, dragon_axe_2h, crystal_axe_2h
    28223: 397, 28226: 397, 28534: 397, 28810: 397,  # crystal_axe_2h_inactive, 3a_axe_2h, deadman_blighted_dragon_claws, zombie_axe
    29577: 397, 30345: 397, 30346: 397, 30347: 397,  # bone_claws, trailblazer_reloaded_pickaxe, trailblazer_reloaded_pickaxe_empty, trailblazer_reloaded_axe
    30348: 397, 30351: 397, 30352: 397,  # trailblazer_reloaded_axe_empty, trailblazer_reloaded_pickaxe_no_infernal, trailblazer_reloaded_axe_no_infernal
    # seq.human_blunt_block (403)
    1335: 403, 1337: 403, 1339: 403, 1341: 403,  # iron_warhammer, bronze_warhammer, steel_warhammer, black_warhammer
    1343: 403, 1345: 403, 1347: 403, 1409: 403,  # mithril_warhammer, adamnt_warhammer, rune_warhammer, ibanstaff
    1420: 403, 1422: 403, 1424: 403, 1426: 403,  # iron_mace, bronze_mace, steel_mace, black_mace
    1428: 403, 1430: 403, 1432: 403, 1434: 403,  # mithril_mace, adamant_mace, rune_mace, dragon_mace
    2415: 403, 2416: 403, 2417: 403, 4599: 403,  # saradomin_staff, guthix_staff, zamorak_staff, blackjack_oak
    4600: 403, 4755: 403, 4962: 403, 4982: 403,  # blackjack_willow, barrows_verac_weapon, barrows_torag_weapon_broken, barrows_verac_weapon_100
    4983: 403, 4984: 403, 4985: 403, 4986: 403,  # barrows_verac_weapon_75, barrows_verac_weapon_50, barrows_verac_weapon_25, barrows_verac_weapon_broken
    5018: 403, 6408: 403, 6410: 403, 6412: 403,  # cave_goblin_bone_club, roguetrader_bj_assault_oak, roguetrader_bj_defend_oak, roguetrader_bj_assault_willow
    6414: 403, 6416: 403, 6418: 403, 6420: 403,  # roguetrader_bj_defend_willow, roguetrader_bj_maple, roguetrader_bj_assault_maple, roguetrader_bj_defend_maple
    6527: 403, 6601: 403, 6613: 403, 7441: 403,  # tzhaar_mace, white_mace, white_warhammer, hundred_frying_pan
    7445: 403, 7449: 403, 7808: 403, 10888: 403,  # hundred_rollingpin, hundred_hammer, soulbane_anger_maceq, brain_broken_anchor
    11061: 403, 11707: 403, 12375: 403, 12377: 403,  # ancient_goblin_mace, goblinraid_warhammer, black_cane, adamant_cane
    12379: 403, 12658: 403, 13576: 403, 19941: 403,  # rune_cane, ibanstaff_upgraded, dragon_warhammer, heavy_casket
    20164: 403, 20243: 403, 20249: 403, 20785: 403,  # large_spade, town_crier_bell, clueless_scroll, br_dragon_warhammer
    21354: 403, 21742: 403, 21865: 403, 22622: 403,  # midsummer_fan, granite_hammer, xmas17_sprite_net, statius_warhammer
    22840: 403, 23108: 403, 23360: 403, 23528: 403,  # golden_tench, birthday_cake, joint_of_ham, sarachnis_cudgel
    23620: 403, 23820: 403, 23861: 403, 24219: 403,  # br_statius_warhammer, gauntlet_sceptre_hm, gauntlet_sceptre, swift_blade
    24372: 403, 24374: 403, 24376: 403, 24395: 403,  # twisted_dragon_trophy, twisted_rune_trophy, twisted_adamant_trophy, twisted_cane
    24417: 403, 24727: 403, 24792: 403, 25013: 403,  # inquisitors_mace, hallowed_hammer, severed_leg, trailblazer_cane
    25042: 403, 25044: 403, 25046: 403, 25500: 403,  # trailblazer_dragon_trophy, trailblazer_rune_trophy, trailblazer_adamant_trophy, osb8_banana_weapon
    25625: 403, 25633: 403, 25641: 403, 25643: 403,  # barronite_mace_broken, imcando_hammer_broken, barronite_mace, barronite_mace_trouver
    25644: 403, 26511: 403, 26513: 403, 26515: 403,  # imcando_hammer, league_3_adamant_trophy, league_3_rune_trophy, league_3_dragon_trophy
    26517: 403, 26710: 403, 27189: 403, 27198: 403,  # league_3_cane, dragon_warhammer_ornament, br_barrows_verac_weapon, br_inquisitors_mace
    27580: 403, 27586: 403, 27645: 403, 27810: 403,  # xmas22_nutcracker_staff01, xmas22_nutcracker_staff02, league_3_cardthrow, osb10_dragon_candle
    27820: 403, 27857: 403, 27908: 403, 27910: 403,  # osb10_balloons, bh_dragon_mace_imbue, statius_warhammer_bh, statius_warhammer_bh_inactive
    28027: 403, 28035: 403, 28128: 403, 28748: 403,  # bh_dragon_mace_corrupted, bh_dragon_warhammer_corrupted, pride23_crossbow, league_4_torch
    28751: 403, 28753: 403, 28755: 403, 28792: 403,  # league_4_dragon_trophy, league_4_rune_trophy, league_4_adamant_trophy, rat_bone_mace
    29850: 403, 29889: 403, 29911: 403, 30428: 403,  # br_dual_macuahuitl, glacial_temotli, doti_propsword, league5_relic_hunter_cane
    30465: 403, 30467: 403, 30469: 403,  # league_5_dragon_trophy, league_5_rune_trophy, league_5_adamant_trophy
    # seq.human_dhsword_block (410)
    1307: 410, 1309: 410, 1311: 410, 1313: 410,  # bronze_2h_sword, iron_2h_sword, steel_2h_sword, black_2h_sword
    1315: 410, 1317: 410, 1319: 410, 6609: 410,  # mithril_2h_sword, adamant_2h_sword, rune_2h_sword, white_2h_sword
    7158: 410, 7439: 410, 10858: 410, 20155: 410,  # dragon_2h_sword, hundred_spatula, shadow_maj_shadow_sword, rune_2h_sword_gold
    20555: 410, 20559: 410, 23282: 410,  # br_rune_2h, br_dragon_2h, trail_gilded_spade
    # seq.human_staff_block (415)
    772: 415, 4170: 415, 4675: 415, 6908: 415,  # dramen_staff, slayer_staff, staff_of_zaros, magictraining_wand_beg
    6910: 415, 6912: 415, 6914: 415, 7639: 415,  # magictraining_wand_appr, magictraining_wand_teach, magictraining_wand_master, burgh_rod_command_final_10
    7640: 415, 7641: 415, 7642: 415, 7643: 415,  # burgh_rod_command_final_9, burgh_rod_command_final_8, burgh_rod_command_final_7, burgh_rod_command_final_6
    7644: 415, 7645: 415, 7646: 415, 7647: 415,  # burgh_rod_command_final_5, burgh_rod_command_final_4, burgh_rod_command_final_3, burgh_rod_command_final_2
    7648: 415, 9013: 415, 9044: 415, 9046: 415,  # burgh_rod_command_final_1, sos_skull_sceptre, ntk_jewelled_sceptre_3, ntk_jewelled_sceptre_2
    9048: 415, 9050: 415, 9084: 415, 9091: 415,  # ntk_jewelled_sceptre_1, ntk_jewelled_sceptre_0, lunar_moonclan_liminal_staff, dramen_staff_air
    9092: 415, 9093: 415, 10440: 415, 10442: 415,  # dramen_staff_fire, dramen_staff_water, trail_saradomin_staff, trail_guthix_staff
    10444: 415, 12199: 415, 12263: 415, 12275: 415,  # trail_zamorak_staff, trail_ancient_staff, trail_armadyl_staff, trail_bandos_staff
    12422: 415, 12439: 415, 13074: 415, 13075: 415,  # trail_mage_wand, royal_sceptre, ntk_jewelled_sceptre_8, ntk_jewelled_sceptre_7
    13076: 415, 13077: 415, 13078: 415, 20553: 415,  # ntk_jewelled_sceptre_6, ntk_jewelled_sceptre_5, ntk_jewelled_sceptre_4, br_beginner_wand
    20556: 415, 20560: 415, 21006: 415, 21255: 415,  # br_apprentice_wand, br_master_wand, kodai_wand, slayer_staff_enchanted
    21276: 415, 22647: 415, 23342: 415, 23617: 415,  # sos_skull_sceptre_imbued, zuriels_staff, 3a_druidic_staff, br_zuriels_staff
    23626: 415, 25987: 415, 25989: 415, 26945: 415,  # br_kodai_wand, tumekens_heka, tumekens_heka_uncharged, pharaohs_sceptre
    26948: 415, 26950: 415, 27920: 415,  # pharaohs_sceptre_charged, pharaohs_sceptre_charged_initial, zuriels_staff_bh
    # seq.human_stafforb_block (420)
    1379: 420, 1381: 420, 1383: 420, 1385: 420,  # plainstaff, staff_of_air, staff_of_water, staff_of_earth
    1387: 420, 1389: 420, 1391: 420, 1393: 420,  # staff_of_fire, magic_staff, battlestaff, fire_battlestaff
    1395: 420, 1397: 420, 1399: 420, 1401: 420,  # water_battlestaff, air_battlestaff, earth_battlestaff, mystic_fire_staff
    1403: 420, 1405: 420, 1407: 420, 1410: 420,  # mystic_water_staff, mystic_air_staff, mystic_earth_staff, brokenibanstaff
    3053: 420, 3054: 420, 4866: 420, 6562: 420,  # lava_battlestaff, mystic_lava_staff, barrows_ahrim_weapon_broken, mud_battlestaff
    6563: 420, 6603: 420, 8841: 420, 11709: 420,  # mystic_mud_staff, white_magic_staff, pest_void_knight_mace, goblinraid_staff
    11787: 420, 11789: 420, 11791: 420, 11889: 420,  # steam_battlestaff, mystic_steam_battlestaff, sotd, zamorak_hasta
    11905: 420, 11907: 420, 11908: 420, 11998: 420,  # tots, tots_charged, tots_uncharged, smoke_battlestaff
    12000: 420, 12795: 420, 12796: 420, 12899: 420,  # mystic_smoke_battlestaff, steam_battlestaff_pretty, mystic_steam_battlestaff_pretty, toxic_tots_charged
    12900: 420, 12902: 420, 12904: 420, 20431: 420,  # toxic_tots_uncharged, toxic_sotd, toxic_sotd_charged, br_ancient_staff
    20473: 420, 20730: 420, 20733: 420, 20736: 420,  # pest_void_knight_mace_broken, mist_battlestaff, mystic_mist_battlestaff, dust_battlestaff
    20739: 420, 21198: 420, 21200: 420, 22288: 420,  # mystic_dust_battlestaff, lava_battlestaff_pretty, mystic_lava_staff_pretty, tots_i_charged
    22290: 420, 22292: 420, 22294: 420, 22296: 420,  # tots_i_uncharged, toxic_tots_i_charged, toxic_tots_i_uncharged, staff_of_light
    22323: 420, 22335: 420, 22368: 420, 22370: 420,  # sanguinesti_staff, deadman_starter_staff, nature_staff_uncharged, nature_staff_charged
    22481: 420, 22516: 420, 22552: 420, 22555: 420,  # sanguinesti_staff_uncharged, verzik_special_weapon, wild_cave_sceptre_uncharged, wild_cave_sceptre_charged
    22978: 420, 23363: 420, 23613: 420, 23852: 420,  # dragonhunter_lance, staff_of_bobcat, br_sotd, gauntlet_magic_t1_hm
    23853: 420, 23854: 420, 23898: 420, 23899: 420,  # gauntlet_magic_t2_hm, gauntlet_magic_t3_hm, gauntlet_magic_t1, gauntlet_magic_t2
    23900: 420, 24144: 420, 24181: 420, 24422: 420,  # gauntlet_magic_t3, staff_of_balance, pest_void_knight_mace_trouver, nightmare_staff
    24423: 420, 24424: 420, 24425: 420, 25517: 420,  # nightmare_staff_harmonised, nightmare_staff_volatile, nightmare_staff_eldritch, br_nightmare_staff_volatile
    25731: 420, 25733: 420, 27275: 420, 27277: 420,  # sanguinesti_staff_or, sanguinesti_staff_uncharged_or, tumekens_shadow, tumekens_shadow_uncharged
    27624: 420, 27626: 420, 27662: 420, 27665: 420,  # ancient_sceptre, ancient_sceptre_trouver, wild_cave_accursed_uncharged, wild_cave_accursed_charged
    27676: 420, 27679: 420, 27785: 420, 27788: 420,  # wild_cave_accursed_uncharged_recol, wild_cave_accursed_charged_recol, wild_cave_sceptre_uncharged_recol, wild_cave_sceptre_charged_recol
    27922: 420, 28238: 420, 28240: 420, 28242: 420,  # zuriels_staff_bh_inactive, ancient_sceptre_blood_broken, ancient_sceptre_smoke_broken, ancient_sceptre_ice_broken
    28244: 420, 28260: 420, 28262: 420, 28264: 420,  # ancient_sceptre_shadow_broken, ancient_sceptre_blood, ancient_sceptre_ice, ancient_sceptre_smoke
    28266: 420, 28473: 420, 28474: 420, 28475: 420,  # ancient_sceptre_shadow, ancient_sceptre_blood_trouver, ancient_sceptre_ice_trouver, ancient_sceptre_smoke_trouver
    28476: 420, 28547: 420, 28549: 420, 28583: 420,  # ancient_sceptre_shadow_trouver, deadman_blighted_tumekens_shadow, deadman_blighted_tumekens_shadow_uncharged, warped_sceptre_uncharged
    28585: 420, 28796: 420, 29594: 420, 29602: 420,  # warped_sceptre, rat_bone_staff, purging_staff, deadman_blighted_volatile_staff
    29609: 420, 30070: 420,  # deadman_nightmare_staff_volatile, dragonhunter_wand
    # seq.human_spear_block (430)
    1237: 430, 1239: 430, 1241: 430, 1243: 430,  # bronze_spear, iron_spear, steel_spear, mithril_spear
    1245: 430, 1247: 430, 1251: 430, 1253: 430,  # adamant_spear, rune_spear, bronze_spear_p, iron_spear_p
    1255: 430, 1257: 430, 1259: 430, 1261: 430,  # steel_spear_p, mithril_spear_p, adamant_spear_p, rune_spear_p
    3170: 430, 3171: 430, 3172: 430, 3173: 430,  # tbwt_bronze_spear_kp, tbwt_iron_spear_kp, tbwt_steel_spear_kp, tbwt_mithril_spear_kp
    3174: 430, 3175: 430, 3190: 430, 3192: 430,  # tbwt_adamant_spear_kp, tbwt_rune_spear_kp, bronze_halberd, iron_halberd
    3194: 430, 3196: 430, 3198: 430, 3200: 430,  # steel_halberd, black_halberd, mithril_halberd, adamant_halberd
    3202: 430, 3204: 430, 4158: 430, 4580: 430,  # rune_halberd, dragon_halberd, slayer_leafbladed_spear, black_spear
    4582: 430, 4584: 430, 4726: 430, 4910: 430,  # black_spear_p, tbwt_black_spear_kp, barrows_guthan_weapon, barrows_guthan_weapon_100
    4911: 430, 4912: 430, 4913: 430, 4914: 430,  # barrows_guthan_weapon_75, barrows_guthan_weapon_50, barrows_guthan_weapon_25, barrows_guthan_weapon_broken
    5016: 430, 5704: 430, 5706: 430, 5708: 430,  # cave_goblin_bone_spear, bronze_spear_p+, iron_spear_p+, steel_spear_p+
    5710: 430, 5712: 430, 5714: 430, 5718: 430,  # mithril_spear_p+, adamant_spear_p+, rune_spear_p+, bronze_spear_p++
    5720: 430, 5722: 430, 5724: 430, 5726: 430,  # iron_spear_p++, steel_spear_p++, mithril_spear_p++, adamant_spear_p++
    5728: 430, 5734: 430, 5736: 430, 6526: 430,  # rune_spear_p++, black_spear_p+, black_spear_p++, tzhaar_staff
    6599: 430, 6760: 430, 6762: 430, 6764: 430,  # white_halberd, makinghistory_guthix_polestaff, makinghistory_saradomin_polestaff, makinghistory_zamorak_polestaff
    7809: 430, 10010: 430, 10150: 430, 11259: 430,  # soulbane_anger_spearq, hunting_butterfly_net, noose_wand, ii_magic_butterfly_net
    11367: 430, 11369: 430, 11371: 430, 11373: 430,  # brut_bronze_spear, brut_iron_spear, brut_steel_spear, brut_mithril_spear
    11375: 430, 11377: 430, 11379: 430, 11381: 430,  # brut_adamant_spear, brut_rune_spear, brut_bronze_spear_p, brut_bronze_spear_kp
    11382: 430, 11384: 430, 11386: 430, 11388: 430,  # brut_bronze_spear_p+, brut_bronze_spear_p++, brut_iron_spear_p, brut_iron_spear_kp
    11389: 430, 11391: 430, 11393: 430, 11395: 430,  # brut_iron_spear_p+, brut_iron_spear_p++, brut_steel_spear_p, brut_steel_spear_kp
    11396: 430, 11398: 430, 11400: 430, 11402: 430,  # brut_steel_spear_p+, brut_steel_spear_p++, brut_mithril_spear_p, brut_mithril_spear_kp
    11403: 430, 11405: 430, 11407: 430, 11409: 430,  # brut_mithril_spear_p+, brut_mithril_spear_p++, brut_adamant_spear_p, brut_adamant_spear_kp
    11410: 430, 11412: 430, 11414: 430, 11416: 430,  # brut_adamant_spear_p+, brut_adamant_spear_p++, brut_rune_spear_p, brut_rune_spear_kp
    11417: 430, 11419: 430, 12373: 430, 12926: 430,  # brut_rune_spear_p+, brut_rune_spear_p++, dragon_cane, toxic_blowpipe_loaded
    13080: 430, 13081: 430, 13082: 430, 13083: 430,  # nzone_crystal_halberd_new, nzone_crystal_halberd_1000, nzone_crystal_halberd_900, nzone_crystal_halberd_800
    13084: 430, 13085: 430, 13086: 430, 13087: 430,  # nzone_crystal_halberd_700, nzone_crystal_halberd_600, nzone_crystal_halberd_500, nzone_crystal_halberd_400
    13088: 430, 13089: 430, 13090: 430, 13091: 430,  # nzone_crystal_halberd_300, nzone_crystal_halberd_200, nzone_crystal_halberd_100, crystal_halberd_new
    13092: 430, 13093: 430, 13094: 430, 13095: 430,  # crystal_halberd_1000, crystal_halberd_900, crystal_halberd_800, crystal_halberd_700
    13096: 430, 13097: 430, 13098: 430, 13099: 430,  # crystal_halberd_600, crystal_halberd_500, crystal_halberd_400, crystal_halberd_300
    13100: 430, 13101: 430, 20158: 430, 20161: 430,  # crystal_halberd_200, crystal_halberd_100, rune_spear_gold, brut_rune_spear_gold
    20397: 430, 21649: 430, 22610: 430, 22731: 430,  # br_halberd, merfolk_trident, vestas_spear, brut_dragon_spear
    22734: 430, 22737: 430, 22740: 430, 22743: 430,  # brut_dragon_spear_p, brut_dragon_spear_p+, brut_dragon_spear_p++, brut_dragon_spear_kp
    23849: 430, 23850: 430, 23851: 430, 23895: 430,  # gauntlet_melee_t1_hm, gauntlet_melee_t2_hm, gauntlet_melee_t3_hm, gauntlet_melee_t1
    23896: 430, 23897: 430, 23987: 430, 23989: 430,  # gauntlet_melee_t2, gauntlet_melee_t3, crystal_halberd, crystal_halberd_inactive
    24125: 430, 27900: 430, 27902: 430, 28041: 430,  # crystal_halberd_2500, vestas_spear_bh, vestas_spear_bh_inactive, bh_dragon_spear_corrupted
    28043: 430, 28045: 430, 28047: 430, 28049: 430,  # bh_dragon_spear_p_corrupted, bh_dragon_spear_p+_corrupted, bh_dragon_spear_p++_corrupted, bh_dragon_halberd_corrupted
    28688: 430, 29796: 430,  # toxic_blowpipe_loaded_ornament, noxious_halberd
    # seq.human_scythe_block (435)
    1419: 435, 22325: 435, 22486: 435, 25736: 435,  # scythe, scythe_of_vitur, scythe_of_vitur_uncharged, scythe_of_vitur_or
    25738: 435, 25739: 435, 25741: 435, 28543: 435,  # scythe_of_vitur_uncharged_or, scythe_of_vitur_bl, scythe_of_vitur_uncharged_bl, deadman_blighted_scythe_of_vitur
    28545: 435,  # deadman_blighted_scythe_of_vitur_uncharged
    # seq.human_shield_defence (1156)
    1171: 1156, 1173: 1156, 1175: 1156, 1177: 1156,  # wooden_shield, bronze_sq_shield, iron_sq_shield, steel_sq_shield
    1179: 1156, 1181: 1156, 1183: 1156, 1185: 1156,  # black_sq_shield, mithril_sq_shield, adamant_sq_shield, rune_sq_shield
    1187: 1156, 1189: 1156, 1191: 1156, 1193: 1156,  # dragon_sq_shield, bronze_kiteshield, iron_kiteshield, steel_kiteshield
    1195: 1156, 1197: 1156, 1199: 1156, 1201: 1156,  # black_kiteshield, mithril_kiteshield, adamant_kiteshield, rune_kiteshield
    1540: 1156, 2589: 1156, 2597: 1156, 2603: 1156,  # antidragonbreathshield, black_kiteshield_trim, black_kiteshield_gold, adamant_kiteshield_trim
    2611: 1156, 2621: 1156, 2629: 1156, 2659: 1156,  # adamant_kiteshield_gold, rune_kiteshield_gold, rune_kiteshield_trim, rune_kiteshield_zamorak
    2667: 1156, 2675: 1156, 2890: 1156, 3122: 1156,  # rune_kiteshield_saradomin, rune_kiteshield_guthix, elemental_shield, granite_shield
    3488: 1156, 3758: 1156, 4072: 1156, 4156: 1156,  # rune_kiteshield_goldplate, viking_shield, castlewars_shield, slayer_mirror_shield
    4224: 1156, 4225: 1156, 4226: 1156, 4227: 1156,  # roving_crystal_shield_new, roving_crystal_shield_1000, roving_crystal_shield_900, roving_crystal_shield_800
    4228: 1156, 4229: 1156, 4230: 1156, 4231: 1156,  # roving_crystal_shield_700, roving_crystal_shield_600, roving_crystal_shield_500, roving_crystal_shield_400
    4232: 1156, 4233: 1156, 4234: 1156, 4235: 1156,  # roving_crystal_shield_300, roving_crystal_shield_200, roving_crystal_shield_100, cert_roving_crystal_shield_new
    4507: 1156, 4512: 1156, 6215: 1156, 6217: 1156,  # castlewars_shield_2, castlewars_shield_3, broodoo_poisonshield_10, broodoo_poisonshield_9
    6219: 1156, 6221: 1156, 6223: 1156, 6225: 1156,  # broodoo_poisonshield_8, broodoo_poisonshield_7, broodoo_poisonshield_6, broodoo_poisonshield_5
    6227: 1156, 6229: 1156, 6231: 1156, 6233: 1156,  # broodoo_poisonshield_4, broodoo_poisonshield_3, broodoo_poisonshield_2, broodoo_poisonshield_1
    6235: 1156, 6237: 1156, 6239: 1156, 6241: 1156,  # broodoo_poisonshield, broodoo_diseaseshield_10, broodoo_diseaseshield_9, broodoo_diseaseshield_8
    6243: 1156, 6245: 1156, 6247: 1156, 6249: 1156,  # broodoo_diseaseshield_7, broodoo_diseaseshield_6, broodoo_diseaseshield_5, broodoo_diseaseshield_4
    6251: 1156, 6253: 1156, 6255: 1156, 6257: 1156,  # broodoo_diseaseshield_3, broodoo_diseaseshield_2, broodoo_diseaseshield_1, broodoo_diseaseshield
    6259: 1156, 6261: 1156, 6263: 1156, 6265: 1156,  # broodoo_combatshield_10, broodoo_combatshield_9, broodoo_combatshield_8, broodoo_combatshield_7
    6267: 1156, 6269: 1156, 6271: 1156, 6273: 1156,  # broodoo_combatshield_6, broodoo_combatshield_5, broodoo_combatshield_4, broodoo_combatshield_3
    6275: 1156, 6277: 1156, 6279: 1156, 6524: 1156,  # broodoo_combatshield_2, broodoo_combatshield_1, broodoo_combatshield, tzhaar_spikeshield
    6631: 1156, 6633: 1156, 7332: 1156, 7334: 1156,  # white_sq_shield, white_kiteshield, black_heraldic_kiteshield1, adamant_heraldic_kiteshield1
    7336: 1156, 7338: 1156, 7340: 1156, 7342: 1156,  # rune_heraldic_kiteshield1, black_heraldic_kiteshield2, adamant_heraldic_kiteshield2, rune_heraldic_kiteshield2
    7344: 1156, 7346: 1156, 7348: 1156, 7350: 1156,  # black_heraldic_kiteshield3, adamant_heraldic_kiteshield3, rune_heraldic_kiteshield3, black_heraldic_kiteshield4
    7352: 1156, 7354: 1156, 7356: 1156, 7358: 1156,  # adamant_heraldic_kiteshield4, rune_heraldic_kiteshield4, black_heraldic_kiteshield5, adamant_heraldic_kiteshield5
    7360: 1156, 7676: 1156, 8714: 1156, 8716: 1156,  # rune_heraldic_kiteshield5, poh_wooden_shield, poh_shield_arrav_rune, poh_shield_asgarnia_rune
    8718: 1156, 8720: 1156, 8722: 1156, 8724: 1156,  # poh_shield_dorgeshuun_rune, poh_shield_dragon_rune, poh_shield_fairy_rune, poh_shield_guthix_rune
    8726: 1156, 8728: 1156, 8730: 1156, 8732: 1156,  # poh_shield_ham_rune, poh_shield_horse_rune, poh_shield_jogre_rune, poh_shield_kandarin_rune
    8734: 1156, 8736: 1156, 8738: 1156, 8740: 1156,  # poh_shield_misthalin_rune, poh_shield_money_rune, poh_shield_saradomin_rune, poh_shield_skull_rune
    8742: 1156, 8744: 1156, 8746: 1156, 8748: 1156,  # poh_shield_varrock_rune, poh_shield_zamorak_rune, poh_shield_arrav, poh_shield_asgarnia
    8750: 1156, 8752: 1156, 8754: 1156, 8756: 1156,  # poh_shield_dorgeshuun, poh_shield_dragon, poh_shield_fairy, poh_shield_guthix
    8758: 1156, 8760: 1156, 8762: 1156, 8764: 1156,  # poh_shield_ham, poh_shield_horse, poh_shield_jogre, poh_shield_kandarin
    8766: 1156, 8768: 1156, 8770: 1156, 8772: 1156,  # poh_shield_misthalin, poh_shield_money, poh_shield_saradomin, poh_shield_skull
    8774: 1156, 8776: 1156, 8844: 1156, 8845: 1156,  # poh_shield_varrock, poh_shield_zamorak, bronze_parryingdagger, iron_parryingdagger
    8846: 1156, 8847: 1156, 8848: 1156, 8849: 1156,  # steel_parryingdagger, black_parryingdagger, mithril_parryingdagger, adamant_parryingdagger
    8850: 1156, 8856: 1156, 9704: 1156, 9731: 1156,  # rune_parryingdagger, warguild_shield, aide_shield, elemental_mind_shield
    9898: 1156, 10352: 1156, 10826: 1156, 11283: 1156,  # skillcape_defend_shield1, trail_fighter_shield, fremmenik_round_shield, dragonfire_shield
    11284: 1156, 11710: 1156, 11759: 1156, 11760: 1156,  # dragonfire_shield_uncharged, nzone_antidragonshield, nzone_crystal_shield_new, nzone_crystal_shield_1000
    11761: 1156, 11762: 1156, 11763: 1156, 11764: 1156,  # nzone_crystal_shield_900, nzone_crystal_shield_800, nzone_crystal_shield_700, nzone_crystal_shield_600
    11765: 1156, 11766: 1156, 11767: 1156, 11768: 1156,  # nzone_crystal_shield_500, nzone_crystal_shield_400, nzone_crystal_shield_300, nzone_crystal_shield_200
    11769: 1156, 11924: 1156, 11926: 1156, 12213: 1156,  # nzone_crystal_shield_100, malediction_ward, odium_ward, bronze_kiteshield_gold
    12223: 1156, 12233: 1156, 12243: 1156, 12281: 1156,  # bronze_kiteshield_trim, iron_kiteshield_trim, iron_kiteshield_gold, mithril_kiteshield_gold
    12291: 1156, 12418: 1156, 12468: 1156, 12478: 1156,  # mithril_kiteshield_trim, dragon_sq_shield_gold, rune_kiteshield_ancient, rune_kiteshield_armadyl
    12488: 1156, 12806: 1156, 12807: 1156, 12829: 1156,  # rune_kiteshield_bandos, malediction_ward_pretty, odium_ward_pretty, spirit_shield
    12831: 1156, 12954: 1156, 13117: 1156, 13118: 1156,  # blessed_spirit_shield, dragon_parryingdagger, falador_shield_easy, falador_shield_medium
    13119: 1156, 13120: 1156, 16890: 1156, 16891: 1156,  # falador_shield_hard, falador_shield_elite, placeholder_roving_crystal_shield_new, placeholder_nzone_crystal_shield_new
    19722: 1156, 20152: 1156, 20166: 1156, 20181: 1156,  # dragon_parryingdagger_t, rune_sq_shield_gold, wooden_shield_gold, steel_kiteshield_gold
    20196: 1156, 20272: 1156, 20714: 1156, 20716: 1156,  # steel_kiteshield_trim, cabbage_shield, tome_of_fire, tome_of_fire_uncharged
    20846: 1156, 21000: 1156, 21633: 1156, 21634: 1156,  # raids_cluefest_kiteshield, twisted_buckler, wyvern_shield, wyvern_shield_uncharged
    21695: 1156, 21895: 1156, 22002: 1156, 22003: 1156,  # runefest17_shield, dragon_kiteshield, dragonfire_ward, dragonfire_ward_uncharged
    22127: 1156, 22129: 1156, 22131: 1156, 22133: 1156,  # poh_shield_arrav_adamant, poh_shield_asgarnia_adamant, poh_shield_dorgeshuun_adamant, poh_shield_dragon_adamant
    22135: 1156, 22137: 1156, 22139: 1156, 22141: 1156,  # poh_shield_fairy_adamant, poh_shield_guthix_adamant, poh_shield_ham_adamant, poh_shield_horse_adamant
    22143: 1156, 22145: 1156, 22147: 1156, 22149: 1156,  # poh_shield_jogre_adamant, poh_shield_kandarin_adamant, poh_shield_misthalin_adamant, poh_shield_money_adamant
    22151: 1156, 22153: 1156, 22155: 1156, 22157: 1156,  # poh_shield_saradomin_adamant, poh_shield_skull_adamant, poh_shield_varrock_adamant, poh_shield_zamorak_adamant
    22244: 1156, 22251: 1156, 22254: 1156, 22257: 1156,  # dragon_kiteshield_gold, oak_shield, willow_shield, maple_shield
    22260: 1156, 22263: 1156, 22266: 1156, 22269: 1156,  # yew_shield, magic_shield, redwood_shield, leather_shield
    22272: 1156, 22275: 1156, 22278: 1156, 22281: 1156,  # snakeskin_shield, green_dhide_shield, blue_dhide_shield, red_dhide_shield
    22284: 1156, 22322: 1156, 23188: 1156, 23191: 1156,  # black_dhide_shield, infernal_defender, blessed_dhide_shield_guthix, blessed_dhide_shield_saradomin
    23194: 1156, 23197: 1156, 23200: 1156, 23203: 1156,  # blessed_dhide_shield_zamorak, blessed_dhide_shield_ancient, blessed_dhide_shield_armadyl, blessed_dhide_shield_bandos
    23230: 1156, 23597: 1156, 23599: 1156, 23642: 1156,  # rune_parryingdagger_t, br_dragon_parryingdagger, br_spirit_shield, br_blessed_spirit_shield
    23991: 1156, 23993: 1156, 24127: 1156, 24136: 1156,  # crystal_shield, crystal_shield_inactive, crystal_shield_2500, bronze_parryingdagger_trouver
    24137: 1156, 24138: 1156, 24139: 1156, 24140: 1156,  # iron_parryingdagger_trouver, steel_parryingdagger_trouver, black_parryingdagger_trouver, mithril_parryingdagger_trouver
    24141: 1156, 24142: 1156, 24143: 1156, 24161: 1156,  # adamant_parryingdagger_trouver, rune_parryingdagger_trouver, dragon_parryingdagger_trouver, castlewars_shield_3_trouver
    24186: 1156, 24266: 1156, 24428: 1156, 24430: 1156,  # infernal_defender_trouver, v_shield, xmas19_shield_1, xmas19_shield_2
    24431: 1156, 24437: 1156, 25574: 1156, 25576: 1156,  # xmas19_shield_3, xmas19_gingerbread_shield, tome_of_water, tome_of_water_uncharged
    25818: 1156, 25985: 1156, 27008: 1156, 27009: 1156,  # book_of_the_dead, elidinis_ward, dragon_parryingdagger_t_trouver, rune_parryingdagger_t_trouver
    27185: 1156, 27251: 1156, 27253: 1156, 27358: 1156,  # br_rune_parryingdagger, elidinis_ward_fortified, elidinis_ward_ornament, br_tome_of_fire
    27550: 1156, 27551: 1156, 27552: 1156, 27553: 1156,  # infernal_defender_ghommal_5, infernal_defender_ghommal_5_trouver, infernal_defender_ghommal_6, infernal_defender_ghommal_6_trouver
    28059: 1156, 28807: 1156, 29433: 1156, 29435: 1156,  # bh_dragon_sq_shield_corrupted, dov_shield_of_arrav, easter24_reward_book_easter, easter24_reward_book_easter_open
    30064: 1156, 30066: 1156, 33176: 1156, 33186: 1156,  # tome_of_earth, tome_of_earth_uncharged, br_elidinis_ward_fortified, br_dragonfire_shield
    33188: 1156,  # br_twisted_buckler
    # seq.human_banner_block (1429)
    4037: 1429, 4039: 1429, 6773: 1429, 6774: 1429,  # castlewars_saradomin_banner, castlewars_zamorak_banner, vc_rat_pole, vc_rat_pole_1
    6775: 1429, 6776: 1429, 6777: 1429, 6778: 1429,  # vc_rat_pole_2, vc_rat_pole_3, vc_rat_pole_4, vc_rat_pole_5
    6779: 1429, 7804: 1429, 8650: 1429, 8652: 1429,  # vc_rat_pole_6, soulbane_zaros_spear, poh_banner_arrav, poh_banner_asgarnia
    8654: 1429, 8656: 1429, 8658: 1429, 8660: 1429,  # poh_banner_dorgeshuun, poh_banner_dragon, poh_banner_fairy, poh_banner_guthix
    8662: 1429, 8664: 1429, 8666: 1429, 8668: 1429,  # poh_banner_ham, poh_banner_horse, poh_banner_jogre, poh_banner_kandarin
    8670: 1429, 8672: 1429, 8674: 1429, 8676: 1429,  # poh_banner_misthalin, poh_banner_money, poh_banner_saradomin, poh_banner_skull
    8678: 1429, 8680: 1429, 8966: 1429, 8967: 1429,  # poh_banner_varrock, poh_banner_zamorak, brew_flag_1, brew_flag_2
    8968: 1429, 8969: 1429, 8970: 1429, 8971: 1429,  # brew_flag_3, brew_flag_4, brew_flag_5, brew_flag_6
    11891: 1429, 11892: 1429, 13141: 1429, 13142: 1429,  # saradomin_reward_banner, zamorak_reward_banner, western_banner_easy, western_banner_medium
    13143: 1429, 13144: 1429, 13328: 1429, 20251: 1429,  # western_banner_hard, western_banner_elite, charity_banner, arceuus_banner
    20254: 1429, 20257: 1429, 20260: 1429, 20263: 1429,  # hosidius_banner, lovakengj_banner, piscarilius_banner, shayzien_banner
    24413: 1429, 25056: 1429, 25822: 1429, 28702: 1429,  # twisted_banner, trailblazer_banner, akd_protest_banner, league_4_banner
    30430: 1429,  # league_5_banner
    # seq.slayer_abyssal_whip_defend (1659)
    4151: 1659, 6541: 1659, 12006: 1659, 12773: 1659,  # abyssal_whip, twocats_mouse_toy, abyssal_tentacle, abyssal_whip_lava
    12774: 1659, 20405: 1659, 26482: 1659, 26484: 1659,  # abyssal_whip_ice, br_abyssal_whip, league_3_whip, league_3_whip_tentacle
    # seq.slayer_granite_maul_defend (1666)
    4153: 1666, 6528: 1666, 7668: 1666, 12848: 1666,  # granite_maul, tzhaar_maul, gadderanks_warhammer, granite_maul_pretty
    13263: 1666, 20557: 1666, 20756: 1666, 23235: 1666,  # abyssal_bludgeon, br_granite_maul, hillgiant_boss_club, tzhaar_maul_t
    24225: 1666, 24227: 1666,  # granite_maul_plus, granite_maul_pretty_plus
    # seq.human_zamorakspear_block (1709)
    11824: 1709, 28988: 1709, 29849: 1709,  # zamorak_spear, frostmoon_spear, br_frostmoon_spear
    # seq.human_rubber_chicken_block (1834)
    4566: 1834, 20590: 1834, 21209: 1834,  # rubber_chicken, stale_baguette, birthday_balloons
    # seq.barrows_quarterstaff_defend (2079)
    4710: 2079, 4862: 2079, 4863: 2079, 4864: 2079,  # barrows_ahrim_weapon, barrows_ahrim_weapon_100, barrows_ahrim_weapon_75, barrows_ahrim_weapon_50
    4865: 2079, 23653: 2079,  # barrows_ahrim_weapon_25, br_barrows_ahrim_weapon
    # seq.human_toadcannon_parry (2324)
    6082: 2324, 12727: 2324,  # mourning_paint_gun, goblin_rpg
    # seq.human_chinchompa_defend (3176)
    7170: 3176, 10033: 3176, 10034: 3176, 11959: 3176,  # mud_pie, chinchompa_captured, chinchompa_big_captured, chinchompa_black
    # seq.abyssal_dagger_block (3295)
    13265: 3295, 13267: 3295, 13269: 3295, 13271: 3295,  # abyssal_dagger, abyssal_dagger_p, abyssal_dagger_p+, abyssal_dagger_p++
    27861: 3295, 27863: 3295, 27865: 3295, 27867: 3295,  # bh_abyssal_dagger_imbue, bh_abyssal_dagger_p_imbue, bh_abyssal_dagger_p+_imbue, bh_abyssal_dagger_p++_imbue
    # seq.human_boxing_block (3679)
    11705: 3679, 11706: 3679,  # beachparty_boxinggloves_yellow, beachparty_boxinggloves_purple
    # seq.anma_human_sack_block (5441)
    10487: 5441,  # anma_chicken_sack_full
    # seq.brain_player_anchor_defend (5866)
    10887: 5866, 27855: 5866,  # brain_anchor, bh_brain_anchor_imbue
    # seq.dh_sword_update_defend (7056)
    11802: 7056, 11804: 7056, 11806: 7056, 11808: 7056,  # ags, bgs, sgs, zgs
    11838: 7056, 12426: 7056, 12808: 7056, 12809: 7056,  # saradomin_sword, trail_fighter_sword, blessed_saradomin_sword, blessed_saradomin_sword_degraded
    20368: 7056, 20370: 7056, 20372: 7056, 20374: 7056,  # agsg, bgsg, sgsg, zgsg
    20593: 7056, 25721: 7056, 25723: 7056, 25724: 7056,  # br_ags, clan_vexillum_black, clan_vexillum_orange, clan_vexillum_blue
    25725: 7056, 25726: 7056, 25727: 7056, 25728: 7056,  # clan_vexillum_red, clan_vexillum_green, clan_vexillum_yellow, clan_vexillum_lightblue
    25729: 7056, 26233: 7056, 27021: 7056, 27184: 7056,  # clan_vexillum_pink, ancient_godsword, giants_foundry_colossal_blade, br_ancient_godsword
    27871: 7056, 28051: 7056, 28537: 7056, 29605: 7056,  # easter23_dagger, bh_dragon_2h_sword_corrupted, deadman_blighted_ags, deadman_ags
    30367: 7056,  # echo_godsword
    # seq.wild_cave_chainmace_defend (7200)
    22542: 7200, 22545: 7200, 27657: 7200, 27660: 7200,  # wild_cave_chainmace_uncharged, wild_cave_chainmace_charged, wild_cave_ursine_uncharged, wild_cave_ursine_charged
    # seq.ballista_defend (7219)
    19478: 7219, 19481: 7219, 23630: 7219, 26712: 7219,  # light_ballista, heavy_ballista, br_heavy_ballista, heavy_ballista_ornament
    27188: 7219,  # br_light_ballista
    # seq.blocking_casket (7276)
    20836: 7276, 23446: 7276, 25314: 7276,  # xmas16_chest, easter19_giant_egg, xmas20_boulder
    # seq.human_dinhs_bulwark_block (7512)
    21015: 7512, 25604: 7512, 28682: 7512,  # dinhs_bulwark, easter21_eastdoor, dinhs_bulwark_ornament
    # seq.human_elder_maul_block (7517)
    21003: 7517, 21205: 7517, 27100: 7517,  # elder_maul, br_elder_maul, elder_maul_ornament
    # seq.ivandis_flail_defend (8017)
    22398: 8017, 24699: 8017,  # ivandis_flail, blisterwood_flail
    # seq.human_banner_league03_block (9271)
    26424: 9271,  # league_3_banner
    # seq.human_ski_defend (9348)
    26649: 9348,  # osb9_reward_skis
}


def resolve_defend_anim(righthand_id, lefthand_id):
    """OpenRune PlayerExtensions.resolveDefendAnim.

    Priority: shield (lefthand) wins if it has a non-default
    defend anim, else weapon (righthand), else unarmed block.
    """
    if lefthand_id is not None:
        anim = DEFEND_ANIMS.get(lefthand_id)
        if anim is not None:
            return anim
    if righthand_id is not None:
        anim = DEFEND_ANIMS.get(righthand_id)
        if anim is not None:
            return anim
    return UNARMED_BLOCK_ANIM
