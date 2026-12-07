"""
bas_anim_data.py - per-weapon base animation set (idle/walk/run).

TSPS stand/walk/run values are verified against the revision-243 dump.
The older OpenRune item table supplies stances when TSPS lacks a custom set.

The server sends these 7 seq IDs in the player appearance block
(pBaseAnimationSet in PlayerAppearanceEncoder.kt).  When the
player equips/unequips a weapon the appearance must be rebuilt
with the new BAS.

OpenRune RspCycle.kt BAS priority:
  1. Explicit BAS override (appearance.bas) — prayer/quest effects
  2. Transmog NPC anims
  3. Righthand weapon params (bas_readyanim etc.)
  4. Default human BAS
"""

from functools import cache
import json
from pathlib import Path


WEAPON_STANCES_PATH = Path(__file__).resolve().parents[3] / "data" / "tsps_weapon_stances.json"

# Default human BAS — seq IDs for unarmed player
# (ready, turn, walk_f, walk_b, walk_l, walk_r, run)
DEFAULT_BAS = (808, 823, 819, 820, 821, 822, 824)
_DEFAULT_STANCE = (808, 819, 824)


@cache
def _tsps_weapon_stances():
    with WEAPON_STANCES_PATH.open(encoding="utf-8") as source:
        return {int(item_id): tuple(stance) for item_id, stance in json.load(source)["stances"].items()}

# Index: BAS param order
# 0=bas_readyanim  1=bas_turnonspot  2=bas_walk_f  3=bas_walk_b
# 4=bas_walk_l     5=bas_walk_r      6=bas_running

# 49 distinct BAS combinations
_BAS_SETS = [
    (-1, -1, 1660, 1660, 1660, 1660, 1661),  # 0: -1 (7 items)
    (244, -1, 247, 247, 247, 247, 248),  # 1: wild_cave_chainmace_ready (4 items)
    (809, -1, -1, -1, -1, -1, -1),  # 2: human_ds_ready (25 items)
    (813, -1, 1146, -1, -1, -1, -1),  # 3: human_staffready (1 items)
    (813, 1205, 1205, 1206, 1207, 1208, 1210),  # 4: human_staffready (6 items)
    (813, 1209, 1205, 1206, 1207, 1208, 1210),  # 5: human_staffready (252 items)
    (813, 1209, 1205, 1206, 1207, 1208, 2563),  # 6: human_staffready (1 items)
    (847, -1, -1, -1, -1, -1, -1),  # 7: human_ready_scythe (1 items)
    (1421, 1426, 1422, 1423, 1424, 1425, 1427),  # 8: human_bannerready (44 items)
    (1652, -1, 3293, 3293, 3293, 3293, 2847),  # 9: abyssal_bludgeon_ready (1 items)
    (1662, -1, 1663, 1663, 1663, 1663, 1664),  # 10: slayer_granite_maul_ready (6 items)
    (1713, 1702, 1703, 1704, 1706, 1705, 1707),  # 11: human_zamorakspear_ready (3 items)
    (1832, -1, 1830, 1830, -1, -1, -1),  # 12: human_rubber_chicken_ready (2 items)
    (1837, -1, 1836, 1836, 1836, 1836, 1836),  # 13: human_skipping_ready (1 items)
    (2061, -1, 2060, 2060, 2060, 2060, -1),  # 14: barrow_guthan_ready (5 items)
    (2065, -1, 2064, 2064, 2064, 2064, -1),  # 15: barrow_dharok_ready (10 items)
    (2074, -1, 2076, 2076, 2076, 2076, 2077),  # 16: barrows_repeating_crossbow_ready (5 items)
    (2316, 2321, 2317, 2318, 2319, 2320, 2322),  # 17: human_toadcannon_ready (2 items)
    (2561, -1, 2562, 2562, 2562, 2562, 2563),  # 18: human_dh_weapon_ready (15 items)
    (2911, -1, 7327, 7327, -1, -1, 2322),  # 19: elid_choc_ice_seller_ready (1 items)
    (3040, -1, 3039, -1, -1, -1, -1),  # 20: drunk_holditem_ready (2 items)
    (3175, 3177, 3177, 3177, 3177, 3177, 3178),  # 21: human_chinchompa_ready (4 items)
    (3296, -1, -1, -1, -1, -1, -1),  # 22: abyssal_dagger_idle (8 items)
    (3677, -1, 3680, 3680, 3680, 3680, -1),  # 23: human_boxing_ready (2 items)
    (4193, 4194, 4194, 4194, 4194, 4194, 7274),  # 24: dttd_carrying_crate_ready (12 items)
    (4504, 1209, 1205, 1206, 1207, 1208, 1210),  # 25: human_nightmare_staff_ready (5 items)
    (4591, -1, 4226, 4227, -1, -1, 4228),  # 26: xbows_human_ready (23 items)
    (5160, 5161, 5164, 5165, 5166, 5167, 5168),  # 27: human_falconer_ready (4 items)
    (5246, -1, 5245, 5245, 5245, 5245, -1),  # 28: human_ready_salamander (5 items)
    (5254, 5252, 5250, 5251, 1207, 1208, 5253),  # 29: hunting_noose_ready (1 items)
    (5363, -1, 5364, 5438, -1, -1, -1),  # 30: anma_human_ready_sack (1 items)
    (5869, -1, 5867, 5867, 5867, 5867, 5868),  # 31: brain_player_anchor_ready (2 items)
    (6604, 6611, 6607, 6608, 6610, 6609, 6603),  # 32: ii_human_net_ready (1 items)
    (6657, 6661, 6658, 6659, 6662, 6663, 6660),  # 33: petrock_human_ready (1 items)
    (6936, 6936, 6936, 6936, 6936, 6936, 6936),  # 34: carpet_flying (1 items)
    (7053, 7044, 7052, 7052, 7048, 7047, 7043),  # 35: dh_sword_update_ready (14 items)
    (7220, -1, 7223, 7223, 7223, 7223, 7221),  # 36: ballista_ready (5 items)
    (7508, -1, 7510, 7510, 7510, 7510, 7509),  # 37: human_dinhs_bulwark_ready (2 items)
    (7518, -1, 7520, 7520, 7520, 7520, 7519),  # 38: human_elder_maul_ready (3 items)
    (7538, -1, 7539, 7539, -1, -1, 7540),  # 39: bday17_balloon_idle (1 items)
    (8009, 8015, 8011, 8012, 8013, 8014, 8016),  # 40: ivandis_flail_ready (2 items)
    (8057, -1, -1, -1, -1, -1, -1),  # 41: scythe_of_vitur_ready (6 items)
    (8521, 8492, 8492, 8492, 8492, 8492, 8492),  # 42: hw19_spooky_idle (1 items)
    (9018, 7044, 9017, 9017, 9021, 9020, 9019),  # 43: dh_vex_ready (8 items)
    (9263, 9268, 9264, 9265, 9266, 9267, 9269),  # 44: human_banner_league03_idle (1 items)
    (9341, 9343, 9342, 9345, 9343, 9344, 9346),  # 45: human_ski_idle (1 items)
    (9494, 1702, 1703, 1704, 1706, 1705, 1707),  # 46: toa_sot_ready (2 items)
    (9857, 9863, 9859, 9859, 9861, 9862, 9860),  # 47: human_weapon_bow_venator01_ready (2 items)
    (10169, -1, 10170, 10170, 10170, 10170, -1),  # 48: ancient_axe_idle (1 items)
]

# {obj_id: _BAS_SETS index} — 513 items
_WEAPON_BAS = {
    # [0] -1
    4151: 0, 12006: 0, 12773: 0, 12774: 0, 20405: 0, 26482: 0, 26484: 0,
    # [1] wild_cave_chainmace_ready
    22542: 1, 22545: 1, 27657: 1, 27660: 1,
    # [2] human_ds_ready
    667: 2, 1305: 2, 22324: 2, 22613: 2, 23528: 2, 23615: 2, 23628: 2, 23995: 2,
    23997: 2, 24537: 2, 24539: 2, 24551: 2, 24617: 2, 25734: 2, 25870: 2, 25872: 2,
    25874: 2, 25876: 2, 25878: 2, 25880: 2, 25882: 2, 26219: 2, 27246: 2, 27859: 2,
    27904: 2,
    # [3] human_staffready
    26517: 3,
    # [4] human_staffready
    22552: 4, 22555: 4, 27662: 4, 27665: 4, 27679: 4, 27788: 4,
    # [5] human_staffready
    772: 5, 1237: 5, 1239: 5, 1241: 5, 1243: 5, 1245: 5, 1247: 5, 1249: 5,
    1251: 5, 1253: 5, 1255: 5, 1257: 5, 1259: 5, 1261: 5, 1263: 5, 1379: 5,
    1381: 5, 1383: 5, 1385: 5, 1387: 5, 1389: 5, 1391: 5, 1393: 5, 1395: 5,
    1397: 5, 1399: 5, 1401: 5, 1403: 5, 1405: 5, 1407: 5, 1409: 5, 3053: 5,
    3054: 5, 3170: 5, 3171: 5, 3172: 5, 3173: 5, 3174: 5, 3175: 5, 3176: 5,
    3190: 5, 3192: 5, 3194: 5, 3196: 5, 3198: 5, 3200: 5, 3202: 5, 3204: 5,
    4158: 5, 4170: 5, 4580: 5, 4582: 5, 4584: 5, 4675: 5, 4710: 5, 4726: 5,
    4862: 5, 4863: 5, 4864: 5, 4865: 5, 4910: 5, 4911: 5, 4912: 5, 4913: 5,
    5016: 5, 5704: 5, 5706: 5, 5708: 5, 5710: 5, 5712: 5, 5714: 5, 5716: 5,
    5718: 5, 5720: 5, 5722: 5, 5724: 5, 5726: 5, 5728: 5, 5730: 5, 5734: 5,
    5736: 5, 6526: 5, 6562: 5, 6563: 5, 6599: 5, 6603: 5, 6760: 5, 6762: 5,
    6764: 5, 6908: 5, 6910: 5, 6912: 5, 6914: 5, 7639: 5, 7640: 5, 7641: 5,
    7642: 5, 7643: 5, 7644: 5, 7645: 5, 7646: 5, 7647: 5, 7648: 5, 9013: 5,
    9044: 5, 9046: 5, 9048: 5, 9050: 5, 9084: 5, 9091: 5, 9092: 5, 9093: 5,
    10010: 5, 10280: 5, 10282: 5, 10284: 5, 10440: 5, 10442: 5, 10444: 5, 11367: 5,
    11369: 5, 11371: 5, 11373: 5, 11375: 5, 11377: 5, 11379: 5, 11381: 5, 11382: 5,
    11384: 5, 11386: 5, 11388: 5, 11389: 5, 11391: 5, 11393: 5, 11395: 5, 11396: 5,
    11398: 5, 11400: 5, 11402: 5, 11403: 5, 11405: 5, 11407: 5, 11409: 5, 11410: 5,
    11412: 5, 11414: 5, 11416: 5, 11417: 5, 11419: 5, 11709: 5, 11787: 5, 11789: 5,
    11791: 5, 11889: 5, 11905: 5, 11907: 5, 11908: 5, 11998: 5, 12000: 5, 12199: 5,
    12263: 5, 12275: 5, 12373: 5, 12422: 5, 12439: 5, 12658: 5, 12795: 5, 12796: 5,
    12899: 5, 12900: 5, 12902: 5, 12904: 5, 12926: 5, 13074: 5, 13075: 5, 13076: 5,
    13077: 5, 13078: 5, 13080: 5, 13081: 5, 13082: 5, 13083: 5, 13084: 5, 13085: 5,
    13086: 5, 13087: 5, 13088: 5, 13089: 5, 13090: 5, 20158: 5, 20161: 5, 20397: 5,
    20431: 5, 20553: 5, 20556: 5, 20560: 5, 20730: 5, 20733: 5, 20736: 5, 20739: 5,
    21006: 5, 21198: 5, 21200: 5, 21255: 5, 21276: 5, 22288: 5, 22290: 5, 22292: 5,
    22294: 5, 22296: 5, 22323: 5, 22335: 5, 22368: 5, 22370: 5, 22481: 5, 22516: 5,
    22731: 5, 22734: 5, 22737: 5, 22740: 5, 22743: 5, 23342: 5, 23613: 5, 23626: 5,
    23653: 5, 23849: 5, 23850: 5, 23851: 5, 23852: 5, 23853: 5, 23854: 5, 23895: 5,
    23896: 5, 23897: 5, 23898: 5, 23899: 5, 23900: 5, 23987: 5, 23989: 5, 24125: 5,
    24144: 5, 25731: 5, 25733: 5, 25987: 5, 25989: 5, 26945: 5, 26948: 5, 26950: 5,
    28688: 5, 29000: 5, 29796: 5, 29851: 5,
    # [6] human_staffready
    22978: 6,
    # [7] human_ready_scythe
    1419: 7,
    # [8] human_bannerready
    4037: 8, 4039: 8, 6773: 8, 6774: 8, 6775: 8, 6776: 8, 6777: 8, 6778: 8,
    6779: 8, 8650: 8, 8652: 8, 8654: 8, 8656: 8, 8658: 8, 8660: 8, 8662: 8,
    8664: 8, 8666: 8, 8668: 8, 8670: 8, 8672: 8, 8674: 8, 8676: 8, 8678: 8,
    8680: 8, 8966: 8, 8967: 8, 8968: 8, 8969: 8, 8970: 8, 8971: 8, 11891: 8,
    11892: 8, 13141: 8, 13142: 8, 13143: 8, 13144: 8, 13328: 8, 20251: 8, 20254: 8,
    20257: 8, 20260: 8, 20263: 8, 24413: 8,
    # [9] abyssal_bludgeon_ready
    13263: 9,
    # [10] slayer_granite_maul_ready
    4153: 10, 7668: 10, 12848: 10, 20557: 10, 24225: 10, 24227: 10,
    # [11] human_zamorakspear_ready
    11824: 11, 28988: 11, 29849: 11,
    # [12] human_rubber_chicken_ready
    4566: 12, 20590: 12,
    # [13] human_skipping_ready
    4565: 13,
    # [14] barrow_guthan_ready
    4755: 14, 4982: 14, 4983: 14, 4984: 14, 4985: 14,
    # [15] barrow_dharok_ready
    4718: 15, 4886: 15, 4887: 15, 4888: 15, 4889: 15, 6528: 15, 7449: 15, 20756: 15,
    23235: 15, 25516: 15,
    # [16] barrows_repeating_crossbow_ready
    4734: 16, 4934: 16, 4935: 16, 4936: 16, 4937: 16,
    # [17] human_toadcannon_ready
    6082: 17, 12727: 17,
    # [18] human_dh_weapon_ready
    1307: 18, 1309: 18, 1311: 18, 1313: 18, 1315: 18, 1317: 18, 1319: 18, 6609: 18,
    7158: 18, 7439: 18, 10858: 18, 20155: 18, 20555: 18, 20559: 18, 23282: 18,
    # [19] elid_choc_ice_seller_ready
    20779: 19,
    # [20] drunk_holditem_ready
    20056: 20, 24000: 20,
    # [21] human_chinchompa_ready
    7170: 21, 10033: 21, 10034: 21, 11959: 21,
    # [22] abyssal_dagger_idle
    13265: 22, 13267: 22, 13269: 22, 13271: 22, 27861: 22, 27863: 22, 27865: 22, 27867: 22,
    # [23] human_boxing_ready
    11705: 23, 11706: 23,
    # [24] dttd_carrying_crate_ready
    20836: 24, 23446: 24, 24372: 24, 24374: 24, 24376: 24, 25042: 24, 25044: 24, 25046: 24,
    25314: 24, 26511: 24, 26513: 24, 26515: 24,
    # [25] human_nightmare_staff_ready
    24422: 25, 24423: 25, 24424: 25, 24425: 25, 25517: 25,
    # [26] xbows_human_ready
    767: 26, 837: 26, 8880: 26, 9174: 26, 9176: 26, 9177: 26, 9179: 26, 9181: 26,
    9183: 26, 9185: 26, 10156: 26, 11165: 26, 11167: 26, 11785: 26, 21012: 26, 21902: 26,
    23601: 26, 23611: 26, 25916: 26, 25918: 26, 26374: 26, 26486: 26, 27186: 26,
    # [27] human_falconer_ready
    10023: 27, 10024: 27, 22816: 27, 22817: 27,
    # [28] human_ready_salamander
    10146: 28, 10147: 28, 10148: 28, 10149: 28, 28834: 28,
    # [29] hunting_noose_ready
    10150: 29,
    # [30] anma_human_ready_sack
    10487: 30,
    # [31] brain_player_anchor_ready
    10887: 31, 27855: 31,
    # [32] ii_human_net_ready
    11259: 32,
    # [33] petrock_human_ready
    3695: 33,
    # [34] carpet_flying
    5614: 34,
    # [35] dh_sword_update_ready
    11802: 35, 11804: 35, 11806: 35, 11808: 35, 11838: 35, 12808: 35, 12809: 35, 20368: 35,
    20370: 35, 20372: 35, 20374: 35, 20593: 35, 26233: 35, 27184: 35,
    # [36] ballista_ready
    19478: 36, 19481: 36, 23630: 36, 26712: 36, 27188: 36,
    # [37] human_dinhs_bulwark_ready
    21015: 37, 25604: 37,
    # [38] human_elder_maul_ready
    21003: 38, 21205: 38, 27100: 38,
    # [39] bday17_balloon_idle
    21209: 39,
    # [40] ivandis_flail_ready
    22398: 40, 24699: 40,
    # [41] scythe_of_vitur_ready
    22325: 41, 22486: 41, 25736: 41, 25738: 41, 25739: 41, 25741: 41,
    # [42] hw19_spooky_idle
    24327: 42,
    # [43] dh_vex_ready
    25721: 43, 25723: 43, 25724: 43, 25725: 43, 25726: 43, 25727: 43, 25728: 43, 25729: 43,
    # [44] human_banner_league03_idle
    26424: 44,
    # [45] human_ski_idle
    26649: 45,
    # [46] toa_sot_ready
    27275: 46, 27277: 46,
    # [47] human_weapon_bow_venator01_ready
    27610: 47, 27612: 47,
    # [48] ancient_axe_idle
    28338: 48,
}


def resolve_bas(righthand_id):
    """Return the seven appearance sequences for the equipped item."""
    if righthand_id is None:
        return DEFAULT_BAS
    stance = _tsps_weapon_stances().get(righthand_id)
    if stance is not None and stance != _DEFAULT_STANCE:
        stand, walk, run = stance
        # TSPS PlayerSession.createPlayerView uses the human turn sequences.
        return (stand, DEFAULT_BAS[1], walk, *DEFAULT_BAS[3:6], run)

    # Keep existing custom stances for held props and other legacy items when
    # the TSPS export supplies only the default human stand/walk/run.
    idx = _WEAPON_BAS.get(righthand_id)
    if idx is None:
        return DEFAULT_BAS
    bas = _BAS_SETS[idx]
    # Fill -1 gaps from defaults
    return tuple(b if b != -1 else d for b, d in zip(bas, DEFAULT_BAS))
