"""Bedroom room — furniture definitions & hotspot spaces."""

FURNITURE_BEDROOM = {
    "WOODEN_BED": dict(lvl=20, xp=117, locs=(13148,), item=8031, row=5593, mats=((960, 3), (8790, 2)), nails=3, ticks=1),  # poh_bed_1
    "OAK_BED": dict(lvl=30, xp=210, locs=(13149,), item=8032, row=5594, mats=((8778, 3), (8790, 2)), ticks=3),  # poh_bed_2
    "LARGE_OAK_BED": dict(lvl=34, xp=330, locs=(13150,), item=8033, row=5595, mats=((8778, 5), (8790, 2)), ticks=5),  # poh_bed_3
    "TEAK_BED": dict(lvl=40, xp=300, locs=(13151,), item=8034, row=5596, mats=((8780, 3), (8790, 2)), ticks=3),  # poh_bed_4
    "LARGE_TEAK_BED": dict(lvl=45, xp=480, locs=(13152,), item=8035, row=5597, mats=((8780, 5), (8790, 2)), ticks=5),  # poh_bed_5
    "REGULAR_4_POSTER": dict(lvl=53, xp=450, locs=(13153,), item=8036, row=5598, mats=((8782, 3), (8790, 2)), ticks=3),  # poh_bed_6
    "GILDED_4_POSTER": dict(lvl=60, xp=1330, locs=(13154,), item=8037, row=5599, mats=((8782, 5), (8790, 2), (8784, 2)), ticks=5),  # poh_bed_7
    "SHOE_BOX": dict(lvl=20, xp=58, locs=(13155,), item=8038, row=5600, mats=((960, 2),), nails=2, ticks=1),  # poh_wardrobe_1
    "OAK_DRAWERS": dict(lvl=27, xp=120, locs=(13156,), item=8039, row=5601, mats=((8778, 2),), ticks=2),  # poh_wardrobe_2
    "OAK_WARDROBE": dict(lvl=39, xp=180, locs=(13157,), item=8040, row=5602, mats=((8778, 3),), ticks=3),  # poh_wardrobe_3
    "TEAK_DRAWERS": dict(lvl=51, xp=180, locs=(13158,), item=8041, row=5603, mats=((8780, 2),), ticks=2),  # poh_wardrobe_4
    "TEAK_WARDROBE": dict(lvl=63, xp=270, locs=(13159,), item=8042, row=5604, mats=((8780, 3),), ticks=3),  # poh_wardrobe_5
    "MAHOGANY_WARDROBE": dict(lvl=75, xp=420, locs=(13160,), item=8043, row=5605, mats=((8782, 3),), ticks=3),  # poh_wardrobe_6
    "GILDED_WARDROBE": dict(lvl=87, xp=720, locs=(13161,), item=8044, row=5606, mats=((8782, 3), (8784, 1)), ticks=3),  # poh_wardrobe_7
    "SHAVING_STAND": dict(lvl=21, xp=30, locs=(13162,), item=8045, row=5607, mats=((960, 1), (1775, 1)), nails=1, ticks=1),  # poh_mirror_1
    "OAK_SHAVING_STAND": dict(lvl=29, xp=61, locs=(13163,), item=8046, row=5608, mats=((8778, 1), (1775, 1)), ticks=1),  # poh_mirror_2
    "OAK_DRESSER": dict(lvl=37, xp=121, locs=(13164,), item=8047, row=5609, mats=((8778, 2), (1775, 1)), ticks=2),  # poh_mirror_3
    "TEAK_DRESSER": dict(lvl=46, xp=181, locs=(13165,), item=8048, row=5610, mats=((8780, 2), (1775, 1)), ticks=2),  # poh_mirror_4
    "FANCY_TEAK_DRESSER": dict(lvl=56, xp=182, locs=(13166,), item=8049, row=5611, mats=((8780, 2), (1775, 2)), ticks=2),  # poh_mirror_5
    "MAHOGANY_DRESSER": dict(lvl=64, xp=281, locs=(13167,), item=8050, row=5612, mats=((8782, 2), (1775, 1)), ticks=2),  # poh_mirror_6
    "GILDED_DRESSER": dict(lvl=74, xp=582, locs=(13168,), item=8051, row=5613, mats=((8782, 2), (1775, 2), (8784, 1)), ticks=2),  # poh_mirror_7
    "OAK_CLOCK": dict(lvl=25, xp=142, locs=(13169,), item=8052, row=5614, mats=((8778, 2), (8792, 1)), ticks=2),  # poh_clock_1
    "TEAK_CLOCK": dict(lvl=55, xp=202, locs=(13170,), item=8053, row=5615, mats=((8780, 2), (8792, 1)), ticks=2),  # poh_clock_2
    "SERVANTS_MONEYBAG": dict(lvl=58, xp=595, locs=(28859,), item=21213, row=5617, mats=((8782, 2), (8790, 1), (8784, 1)), ticks=2),  # poh_servant_moneybag
    "GILDED_CLOCK": dict(lvl=85, xp=602, locs=(13171,), item=8054, row=5616, mats=((8782, 2), (8792, 1), (8784, 1)), ticks=2),  # poh_clock_3
}

SPACES_BEDROOM = {
    "BED_SPACE": ((15260,),
        ("WOODEN_BED", "OAK_BED", "LARGE_OAK_BED", "TEAK_BED", "LARGE_TEAK_BED", "REGULAR_4_POSTER", "GILDED_4_POSTER")),  # poh_bedroom_1_doublebed
    "WARDROBE_SPACE": ((15261,),
        ("SHOE_BOX", "OAK_DRAWERS", "OAK_WARDROBE", "TEAK_DRAWERS", "TEAK_WARDROBE", "MAHOGANY_WARDROBE", "GILDED_WARDROBE")),  # poh_bedroom_2
    "DRESSER_SPACE": ((15262,),
        ("SHAVING_STAND", "OAK_SHAVING_STAND", "OAK_DRESSER", "TEAK_DRESSER", "FANCY_TEAK_DRESSER", "MAHOGANY_DRESSER", "GILDED_DRESSER")),  # poh_bedroom_3
    "BEDROOM_CURTAIN_SPACE": ((15263,),
        ("TORN_CURTAINS", "CURTAINS", "OPULENT_CURTAINS")),  # poh_bedroom_4
    "BEDROOM_FIREPLACE_SPACE": ((15267,),
        ("CLAY_FIREPLACE", "STONE_FIREPLACE", "MARBLE_FIREPLACE")),  # poh_bedroom_6
    "BEDROOM_RUG_SPACE": ((15264, 15265, 15266),
        ("BROWN_RUG", "RUG", "OPULENT_RUG")),  # poh_bedroom_5_middle
    "CORNER_SPACE": ((15268,),
        ("OAK_CLOCK", "TEAK_CLOCK", "SERVANTS_MONEYBAG", "GILDED_CLOCK")),  # poh_bedroom_7
}
