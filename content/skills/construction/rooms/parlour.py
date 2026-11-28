"""Parlour room — furniture definitions & hotspot spaces."""

FURNITURE_PARLOUR = {
    "CRUDE_WOODEN_CHAIR": dict(lvl=1, xp=58, locs=(6752,), item=8309, row=5517, mats=((960, 2),), nails=2, ticks=1),  # poh_armchair_1
    "WOODEN_CHAIR": dict(lvl=8, xp=87, locs=(6753,), item=8310, row=5518, mats=((960, 3),), nails=3, ticks=1),  # poh_armchair_2
    "ROCKING_CHAIR": dict(lvl=14, xp=96, locs=(6754,), item=8311, row=5519, mats=((960, 3),), nails=3, ticks=1),  # poh_armchair_3
    "OAK_CHAIR": dict(lvl=19, xp=120, locs=(6755,), item=8312, row=5520, mats=((8778, 2),), ticks=2),  # poh_armchair_4
    "OAK_ARMCHAIR": dict(lvl=26, xp=180, locs=(6756,), item=8313, row=5521, mats=((8778, 3),), ticks=3),  # poh_armchair_5
    "TEAK_ARMCHAIR": dict(lvl=35, xp=180, locs=(6757,), item=8314, row=5522, mats=((8780, 2),), ticks=2),  # poh_armchair_6
    "MAHOGANY_ARMCHAIR": dict(lvl=50, xp=280, locs=(6758,), item=8315, row=5523, mats=((8782, 2),), ticks=2),  # poh_armchair_7
    "BROWN_RUG": dict(lvl=2, xp=30, locs=(6761, 6760, 6759), item=8316, row=5524, mats=((8790, 2),), ticks=1),  # poh_rug_1
    "RUG": dict(lvl=13, xp=60, locs=(6764, 6763, 6762), item=8317, row=5525, mats=((8790, 4),), ticks=1),  # poh_rug_2
    "OPULENT_RUG": dict(lvl=65, xp=360, locs=(6767, 6766, 6765), item=8318, row=5526, mats=((8790, 4), (8784, 1)), ticks=1),  # poh_rug_3
    "TORN_CURTAINS": dict(lvl=2, xp=132, locs=(6774,), item=8322, row=5535, mats=((960, 3), (8790, 3)), nails=3, ticks=2),  # poh_curtains_1
    "CURTAINS": dict(lvl=18, xp=225, locs=(6775,), item=8323, row=5536, mats=((8778, 3), (8790, 3)), ticks=3),  # poh_curtains_2
    "OPULENT_CURTAINS": dict(lvl=40, xp=315, locs=(6776,), item=8324, row=5537, mats=((8780, 3), (8790, 3)), ticks=3),  # poh_curtains_3
    "CLAY_FIREPLACE": dict(lvl=3, xp=30, locs=(6780,), item=8325, row=5532, mats=((1761, 3),), ticks=1),  # poh_fireplace_1
    "STONE_FIREPLACE": dict(lvl=33, xp=40, locs=(6782,), item=8326, row=5533, mats=((3420, 2),), ticks=1),  # poh_fireplace_2
    "MARBLE_FIREPLACE": dict(lvl=63, xp=500, locs=(6784,), item=8327, row=5534, mats=((8786, 1),), ticks=1),  # poh_fireplace_3
    "WOODEN_BOOKCASE": dict(lvl=4, xp=126, locs=(6768,), item=8319, row=5529, mats=((960, 4),), nails=4, ticks=1),  # poh_bookcase_1
    "OAK_BOOKCASE": dict(lvl=29, xp=180, locs=(6769,), item=8320, row=5530, mats=((8778, 3),), ticks=3),  # poh_bookcase_2
    "MAHOGANY_BOOKCASE": dict(lvl=40, xp=420, locs=(6770,), item=8321, row=5531, mats=((8782, 3),), ticks=3),  # poh_bookcase_3
}

SPACES_PARLOUR = {
    "CHAIR_SPACE1": ((4515,),
        ("CRUDE_WOODEN_CHAIR", "WOODEN_CHAIR", "ROCKING_CHAIR", "OAK_CHAIR", "OAK_ARMCHAIR", "TEAK_ARMCHAIR", "MAHOGANY_ARMCHAIR")),  # poh_parlour_1
    "CHAIR_SPACE2": ((4516,),
        ("CRUDE_WOODEN_CHAIR", "WOODEN_CHAIR", "ROCKING_CHAIR", "OAK_CHAIR", "OAK_ARMCHAIR", "TEAK_ARMCHAIR", "MAHOGANY_ARMCHAIR")),  # poh_parlour_2
    "CHAIR_SPACE3": ((4517,),
        ("CRUDE_WOODEN_CHAIR", "WOODEN_CHAIR", "ROCKING_CHAIR", "OAK_CHAIR", "OAK_ARMCHAIR", "TEAK_ARMCHAIR", "MAHOGANY_ARMCHAIR")),  # poh_parlour_3
    "RUG_SPACE": ((4518, 4519, 4520),
        ("BROWN_RUG", "RUG", "OPULENT_RUG")),  # poh_parlour_4_middle
    "CURTAIN_SPACE": ((4524,),
        ("TORN_CURTAINS", "CURTAINS", "OPULENT_CURTAINS")),  # poh_parlour_7
    "FIREPLACE_SPACE": ((4523,),
        ("CLAY_FIREPLACE", "STONE_FIREPLACE", "MARBLE_FIREPLACE")),  # poh_parlour_6
    "BOOKCASE_SPACE": ((4521,),
        ("WOODEN_BOOKCASE", "OAK_BOOKCASE", "MAHOGANY_BOOKCASE")),  # poh_parlour_5
}
