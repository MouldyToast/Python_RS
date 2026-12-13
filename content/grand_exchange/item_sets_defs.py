"""
content/grand_exchange/item_sets_defs.py — Item Sets constants.

PURE DATA. No logic, no engine imports. Same contract as ge_defs.py /
crafting_defs.py / herblore_defs.py: every line is reviewable against the
cache without reading any code.

SOURCES  (all rev-239 osrs-dumps, machine-verified)
    symbols/interface.sym ...... 451 itemsets, 430 itemsets_side
    symbols/component.sym ...... 451:2 itemlist, 451:7 filter_button,
                                 430:0 items
    config/dump.enum ........... enum_1033 (int→enum, UI display order),
                                 enum_1034 (obj→enum, runtime lookup),
                                 sub-enums 1004–5729 (component items)
    symbols/obj.sym ............ all set + component obj IDs

CS2 CONTRACT
    451:2 onload → itemsets_init (cs2 822):
      - iterates enum_1033 → cc_creates one child per set
      - each child gets cc_setobject_nonum(set_obj, 1) + ops
      - proc itemsets_draw sets op1 to "Pack" or "Contents"
    430:0 onload → itemsets_side_init (cs2 825):
      - creates 28 inventory slot children
      - proc itemsets_side_draw sets op1 "Unpack" on set items
    Server responsibilities:
      1. Open 451+430 main/side pair
      2. IF_SETEVENTS on 451:2 (0–130, Op1+Op10)
      3. IF_SETEVENTS on 430:0 (0–27, Op1+Op10)
      4. Send backpack inv
      5. Handle button clicks (pack/unpack/contents/examine)
"""

from api.config import refs

# ── interfaces (interface.sym) ────────────────────────────────────
IFACE_ITEM_SETS      = refs.interfaces.itemsets   # itemsets        (main modal)
IFACE_ITEM_SETS_SIDE = refs.interfaces.itemsets_side   # itemsets_side   (side panel)

# ── components (component.sym) ────────────────────────────────────
#    451:0  universe
#    451:1  frame          — onload: steelborder("Item Sets")
#    451:2  itemlist       — scrollable set grid, onload: itemsets_init
#    451:3  scrollbar
#    451:4  itemlist_no_items — "You do not have any items..."
#    451:7  filter_button  — "Show craftable/all sets", events=2 baked
#    451:8  com_8          — info text, onload: itemsets_info_init
#    430:0  items          — inventory grid, onload: itemsets_side_init
CMP_ITEMLIST    = refs.components.itemsets_itemlist
CMP_SIDE_ITEMS  = refs.components.itemsets_side_items

# ── enum_1033 size (for IF_SETEVENTS range) ───────────────────────
ENUM_1033_SIZE = 131   # indices 0–130

# ── INDEX_TO_SET — enum_1033 display order ────────────────────────
# Maps cc_create sub index (== IF_BUTTONX sub field) to set obj_id.
# CS2 script8020 iterates enum_1033 sequentially, creating one child
# per entry. The sub index in the button click maps directly to the
# enum index.
# Indices 77/129 and 85/130 are duplicate refs to the same set.
INDEX_TO_SET = {
    0: 12863,    # set_cannon
    1: 12865,    # set_dhide_green
    2: 12867,    # set_dhide_blue
    3: 12869,    # set_dhide_red
    4: 12871,    # set_dhide_black
    5: 12881,    # set_barrows_ahrim
    6: 12877,    # set_barrows_dharok
    7: 12873,    # set_barrows_guthan
    8: 12883,    # set_barrows_karil
    9: 12879,    # set_barrows_torag
    10: 12875,   # set_barrows_verac
    11: 13064,   # set_combat_potion
    12: 13066,   # set_supercombat_potion
    13: 12960,   # set_bronze_legs
    14: 12962,   # set_bronze_skirt
    15: 12972,   # set_iron_legs
    16: 12974,   # set_iron_skirt
    17: 12984,   # set_steel_legs
    18: 12986,   # set_steel_skirt
    19: 12988,   # set_black_legs
    20: 12990,   # set_black_skirt
    21: 13000,   # set_mithril_legs
    22: 13002,   # set_mithril_skirt
    23: 13012,   # set_adamant_legs
    24: 13014,   # set_adamant_skirt
    25: 13024,   # set_rune_legs
    26: 13026,   # set_rune_skirt
    27: 21882,   # set_dragon_legs
    28: 21885,   # set_dragon_skirt
    29: 12964,   # set_bronze_legs_trim
    30: 12966,   # set_bronze_skirt_trim
    31: 12968,   # set_bronze_legs_gold
    32: 12970,   # set_bronze_skirt_gold
    33: 12976,   # set_iron_legs_trim
    34: 12978,   # set_iron_skirt_trim
    35: 12980,   # set_iron_legs_gold
    36: 12982,   # set_iron_skirt_gold
    37: 20376,   # set_steel_legs_trim
    38: 20379,   # set_steel_skirt_trim
    39: 20382,   # set_steel_legs_gold
    40: 20385,   # set_steel_skirt_gold
    41: 12992,   # set_black_legs_trim
    42: 12994,   # set_black_skirt_trim
    43: 12996,   # set_black_legs_gold
    44: 12998,   # set_black_skirt_gold
    45: 13004,   # set_mithril_legs_trim
    46: 13006,   # set_mithril_skirt_trim
    47: 13008,   # set_mithril_legs_gold
    48: 13010,   # set_mithril_skirt_gold
    49: 13016,   # set_adamant_legs_trim
    50: 13018,   # set_adamant_skirt_trim
    51: 13020,   # set_adamant_legs_gold
    52: 13022,   # set_adamant_skirt_gold
    53: 13028,   # set_rune_legs_trim
    54: 13030,   # set_rune_skirt_trim
    55: 13032,   # set_rune_legs_gold
    56: 13034,   # set_rune_skirt_gold
    57: 13040,   # set_rune_legs_saradomin
    58: 13042,   # set_rune_skirt_saradomin
    59: 13044,   # set_rune_legs_zamorak
    60: 13046,   # set_rune_skirt_zamorak
    61: 13048,   # set_rune_legs_guthix
    62: 13050,   # set_rune_skirt_guthix
    63: 13052,   # set_rune_legs_armadyl
    64: 13054,   # set_rune_skirt_armadyl
    65: 13056,   # set_rune_legs_bandos
    66: 13058,   # set_rune_skirt_bandos
    67: 13060,   # set_rune_legs_ancient
    68: 13062,   # set_rune_skirt_ancient
    69: 13036,   # set_rune_legs_goldplate
    70: 13038,   # set_rune_skirt_goldplate
    71: 13149,   # set_holy_book
    72: 13151,   # set_unholy_book
    73: 13153,   # set_book_balance
    74: 13155,   # set_book_war
    75: 13157,   # set_book_law
    76: 13159,   # set_book_darkness
    77: 31166,   # set_mixed_hide_armour
    78: 23124,   # set_dhide_gilded
    79: 13163,   # set_dhide_saradomin
    80: 13161,   # set_dhide_zamorak
    81: 13165,   # set_dhide_guthix
    82: 13167,   # set_dhide_bandos
    83: 13169,   # set_dhide_armadyl
    84: 13171,   # set_dhide_ancient
    85: 31169,   # set_huey_armour
    86: 13173,   # set_partyhat
    87: 13175,   # set_halloween_mask
    88: 21049,   # set_ancestral_robes
    89: 21279,   # set_obsidian_armour
    90: 22438,   # set_justiciar_armour
    91: 23110,   # set_mystic_light
    92: 23113,   # set_mystic_blue
    93: 23116,   # set_mystic_dark
    94: 23119,   # set_mystic_dusk
    95: 23667,   # set_dragonstone_armour
    96: 24333,   # set_dagonhai_robes
    97: 24488,   # set_inquisitors_armour
    98: 27355,   # set_masori_fortified
    99: 24469,   # set_twisted_relichunter_t1
    100: 24472,  # set_twisted_relichunter_t2
    101: 24475,  # set_twisted_relichunter_t3
    102: 25380,  # set_trailblazer_relichunter_t1
    103: 25383,  # set_trailblazer_relichunter_t2
    104: 25386,  # set_trailblazer_relichunter_t3
    105: 26554,  # set_league_3_relichunter_t1
    106: 26557,  # set_league_3_relichunter_t2
    107: 26560,  # set_league_3_relichunter_t3
    108: 28777,  # set_league_4_relichunter_t1
    109: 28780,  # set_league_4_relichunter_t2
    110: 28783,  # set_league_4_relichunter_t3
    111: 30331,  # set_league_5_relichunter_t1
    112: 30334,  # set_league_5_relichunter_t2
    113: 30337,  # set_league_5_relichunter_t3
    114: 33451,  # set_league_6_relichunter_t1
    115: 33454,  # set_league_6_relichunter_t2
    116: 33457,  # set_league_6_relichunter_t3
    117: 29424,  # set_sunfire_fanatic
    118: 30744,  # set_oathplate_armour
    119: 31136,  # set_blood_moon_armour
    120: 31139,  # set_blue_moon_armour
    121: 31142,  # set_eclipse_moon_armour
    122: 31145,  # set_torva_armour
    123: 31148,  # set_virtus_armour
    124: 31151,  # set_dagganoth_melee_armour
    125: 31154,  # set_dagganoth_mage_armour
    126: 31157,  # set_dagganoth_range_armour
    127: 31160,  # set_swampbark_armour
    128: 31163,  # set_bloodbark_armour
    129: 31166,  # set_mixed_hide_armour  (dup of 77)
    130: 31169,  # set_huey_armour        (dup of 85)
}

# ── ITEM_SETS — set obj_id → component obj_ids ───────────────────
# Source: enum_1034 (obj→enum) cross-referenced with each sub-enum's
# key -1 (set item) and keys 0..N (component items).
# All obj IDs resolved against rev-239 obj.sym.
ITEM_SETS = {
    12863: (6, 8, 10, 12,),                            # set_cannon
    12865: (1135, 1099, 1065,),                         # set_dhide_green
    12867: (2499, 2493, 2487,),                         # set_dhide_blue
    12869: (2501, 2495, 2489,),                         # set_dhide_red
    12871: (2503, 2497, 2491,),                         # set_dhide_black
    12873: (4724, 4728, 4730, 4726,),                   # set_barrows_guthan
    12875: (4753, 4757, 4759, 4755,),                   # set_barrows_verac
    12877: (4716, 4720, 4722, 4718,),                   # set_barrows_dharok
    12879: (4745, 4749, 4751, 4747,),                   # set_barrows_torag
    12881: (4708, 4712, 4714, 4710,),                   # set_barrows_ahrim
    12883: (4732, 4736, 4738, 4734,),                   # set_barrows_karil
    12960: (1155, 1117, 1075, 1189,),                   # set_bronze_legs
    12962: (1155, 1117, 1087, 1189,),                   # set_bronze_skirt
    12964: (12221, 12215, 12217, 12223,),               # set_bronze_legs_trim
    12966: (12221, 12215, 12219, 12223,),               # set_bronze_skirt_trim
    12968: (12211, 12205, 12207, 12213,),               # set_bronze_legs_gold
    12970: (12211, 12205, 12209, 12213,),               # set_bronze_skirt_gold
    12972: (1153, 1115, 1067, 1191,),                   # set_iron_legs
    12974: (1153, 1115, 1081, 1191,),                   # set_iron_skirt
    12976: (12231, 12225, 12227, 12233,),               # set_iron_legs_trim
    12978: (12231, 12225, 12229, 12233,),               # set_iron_skirt_trim
    12980: (12241, 12235, 12237, 12243,),               # set_iron_legs_gold
    12982: (12241, 12235, 12239, 12243,),               # set_iron_skirt_gold
    12984: (1157, 1119, 1069, 1193,),                   # set_steel_legs
    12986: (1157, 1119, 1083, 1193,),                   # set_steel_skirt
    12988: (1165, 1125, 1077, 1195,),                   # set_black_legs
    12990: (1165, 1125, 1089, 1195,),                   # set_black_skirt
    12992: (2587, 2583, 2585, 2589,),                   # set_black_legs_trim
    12994: (2587, 2583, 3472, 2589,),                   # set_black_skirt_trim
    12996: (2595, 2591, 2593, 2597,),                   # set_black_legs_gold
    12998: (2595, 2591, 3473, 2597,),                   # set_black_skirt_gold
    13000: (1159, 1121, 1071, 1197,),                   # set_mithril_legs
    13002: (1159, 1121, 1085, 1197,),                   # set_mithril_skirt
    13004: (12293, 12287, 12289, 12291,),               # set_mithril_legs_trim
    13006: (12293, 12287, 12295, 12291,),               # set_mithril_skirt_trim
    13008: (12283, 12277, 12279, 12281,),               # set_mithril_legs_gold
    13010: (12283, 12277, 12285, 12281,),               # set_mithril_skirt_gold
    13012: (1161, 1123, 1073, 1199,),                   # set_adamant_legs
    13014: (1161, 1123, 1091, 1199,),                   # set_adamant_skirt
    13016: (2605, 2599, 2601, 2603,),                   # set_adamant_legs_trim
    13018: (2605, 2599, 3474, 2603,),                   # set_adamant_skirt_trim
    13020: (2613, 2607, 2609, 2611,),                   # set_adamant_legs_gold
    13022: (2613, 2607, 3475, 2611,),                   # set_adamant_skirt_gold
    13024: (1163, 1127, 1079, 1201,),                   # set_rune_legs
    13026: (1163, 1127, 1093, 1201,),                   # set_rune_skirt
    13028: (2627, 2623, 2625, 2629,),                   # set_rune_legs_trim
    13030: (2627, 2623, 3477, 2629,),                   # set_rune_skirt_trim
    13032: (2619, 2615, 2617, 2621,),                   # set_rune_legs_gold
    13034: (2619, 2615, 3476, 2621,),                   # set_rune_skirt_gold
    13036: (3486, 3481, 3483, 3488,),                   # set_rune_legs_goldplate
    13038: (3486, 3481, 3485, 3488,),                   # set_rune_skirt_goldplate
    13040: (2665, 2661, 2663, 2667,),                   # set_rune_legs_saradomin
    13042: (2665, 2661, 3479, 2667,),                   # set_rune_skirt_saradomin
    13044: (2657, 2653, 2655, 2659,),                   # set_rune_legs_zamorak
    13046: (2657, 2653, 3478, 2659,),                   # set_rune_skirt_zamorak
    13048: (2673, 2669, 2671, 2675,),                   # set_rune_legs_guthix
    13050: (2673, 2669, 3480, 2675,),                   # set_rune_skirt_guthix
    13052: (12476, 12470, 12472, 12478,),               # set_rune_legs_armadyl
    13054: (12476, 12470, 12474, 12478,),               # set_rune_skirt_armadyl
    13056: (12486, 12480, 12482, 12488,),               # set_rune_legs_bandos
    13058: (12486, 12480, 12484, 12488,),               # set_rune_skirt_bandos
    13060: (12466, 12460, 12462, 12468,),               # set_rune_legs_ancient
    13062: (12466, 12460, 12464, 12468,),               # set_rune_skirt_ancient
    13064: (2428, 2432, 113,),                           # set_combat_potion
    13066: (2436, 2442, 2440,),                          # set_supercombat_potion
    13149: (3827, 3828, 3829, 3830,),                   # set_holy_book
    13151: (3831, 3832, 3833, 3834,),                   # set_unholy_book
    13153: (3835, 3836, 3837, 3838,),                   # set_book_balance
    13155: (12613, 12614, 12615, 12616,),               # set_book_war
    13157: (12617, 12618, 12619, 12620,),               # set_book_law
    13159: (12621, 12622, 12623, 12624,),               # set_book_darkness
    13161: (10374, 10370, 10372, 10368,),               # set_dhide_zamorak
    13163: (10390, 10386, 10388, 10384,),               # set_dhide_saradomin
    13165: (10382, 10378, 10380, 10376,),               # set_dhide_guthix
    13167: (12504, 12500, 12502, 12498,),               # set_dhide_bandos
    13169: (12512, 12508, 12510, 12506,),               # set_dhide_armadyl
    13171: (12496, 12492, 12494, 12490,),               # set_dhide_ancient
    13173: (1038, 1040, 1042, 1044, 1046, 1048,),       # set_partyhat
    13175: (1053, 1055, 1057,),                          # set_halloween_mask
    20376: (20193, 20184, 20187, 20196,),               # set_steel_legs_trim
    20379: (20193, 20184, 20190, 20196,),               # set_steel_skirt_trim
    20382: (20178, 20169, 20172, 20181,),               # set_steel_legs_gold
    20385: (20178, 20169, 20175, 20181,),               # set_steel_skirt_gold
    21049: (21018, 21021, 21024,),                       # set_ancestral_robes
    21279: (21298, 21301, 21304,),                       # set_obsidian_armour
    21882: (11335, 21892, 4087, 21895,),                # set_dragon_legs
    21885: (11335, 21892, 4585, 21895,),                # set_dragon_skirt
    22438: (22326, 22327, 22328,),                       # set_justiciar_armour
    23110: (4109, 4111, 4113, 4115, 4117,),             # set_mystic_light
    23113: (4089, 4091, 4093, 4095, 4097,),             # set_mystic_blue
    23116: (4099, 4101, 4103, 4105, 4107,),             # set_mystic_dark
    23119: (23047, 23050, 23053, 23056, 23059,),        # set_mystic_dusk
    23124: (23264, 23267, 23261,),                       # set_dhide_gilded
    23667: (24034, 24037, 24040, 24043, 24046,),        # set_dragonstone_armour
    24333: (24288, 24291, 24294,),                       # set_dagonhai_robes
    24469: (24411, 24405, 24409, 24407,),               # set_twisted_relichunter_t1
    24472: (24403, 24397, 24401, 24399,),               # set_twisted_relichunter_t2
    24475: (24393, 24387, 24391, 24389,),               # set_twisted_relichunter_t3
    24488: (24419, 24420, 24421,),                       # set_inquisitors_armour
    25380: (25037, 25028, 25034, 25031,),               # set_trailblazer_relichunter_t1
    25383: (25025, 25016, 25022, 25019,),               # set_trailblazer_relichunter_t2
    25386: (25010, 25001, 25007, 25004,),               # set_trailblazer_relichunter_t3
    26554: (26436, 26427, 26433, 26430,),               # set_league_3_relichunter_t1
    26557: (26448, 26439, 26445, 26442,),               # set_league_3_relichunter_t2
    26560: (26460, 26451, 26457, 26454,),               # set_league_3_relichunter_t3
    27355: (27238, 27241, 27235,),                       # set_masori_fortified
    28777: (28721, 28712, 28718, 28715,),               # set_league_4_relichunter_t1
    28780: (28733, 28724, 28730, 28727,),               # set_league_4_relichunter_t2
    28783: (28745, 28736, 28742, 28739,),               # set_league_4_relichunter_t3
    29424: (28933, 28936, 28939,),                       # set_sunfire_fanatic
    30331: (30410, 30404, 30408, 30406,),               # set_league_5_relichunter_t1
    30334: (30418, 30412, 30416, 30414,),               # set_league_5_relichunter_t2
    30337: (30426, 30420, 30424, 30422,),               # set_league_5_relichunter_t3
    30744: (30750, 30753, 30756,),                       # set_oathplate_armour
    31136: (29022, 29028, 29025, 28997,),               # set_blood_moon_armour
    31139: (29013, 29016, 29019, 28988,),               # set_blue_moon_armour
    31142: (29010, 29007, 29004, 29000,),               # set_eclipse_moon_armour
    31145: (26382, 26384, 26386,),                       # set_torva_armour
    31148: (26241, 26243, 26245,),                       # set_virtus_armour
    31151: (6128, 6129, 6130, 6145, 6151,),             # set_dagganoth_melee_armour
    31154: (6137, 6139, 6141, 6147, 6153,),             # set_dagganoth_mage_armour
    31157: (6131, 6133, 6135, 6143, 6149,),             # set_dagganoth_range_armour
    31160: (25398, 25389, 25401, 25395, 25392,),        # set_swampbark_armour
    31163: (25413, 25404, 25416, 25410, 25407,),        # set_bloodbark_armour
    31166: (29280, 29283, 29286, 29289,),               # set_mixed_hide_armour
    31169: (30073, 30076, 30079, 30082,),               # set_huey_armour
    33451: (33269, 33260, 33266, 33263,),               # set_league_6_relichunter_t1
    33454: (33281, 33272, 33278, 33275,),               # set_league_6_relichunter_t2
    33457: (33293, 33284, 33290, 33287,),               # set_league_6_relichunter_t3
}
