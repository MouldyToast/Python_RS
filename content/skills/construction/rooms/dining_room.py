"""Dining Room room — furniture definitions & hotspot spaces."""

FURNITURE_DINING_ROOM = {
    "WOOD_DINING_TABLE": dict(lvl=10, xp=115, locs=(13293,), item=8115, row=5573, mats=((960, 4),), nails=4, ticks=1),  # poh_dining_table_1
    "OAK_DINING_TABLE": dict(lvl=22, xp=240, locs=(13293,), item=8116, row=5574, mats=((8778, 4),), ticks=4),  # poh_dining_table_2
    "CARVED_OAK_TABLE": dict(lvl=31, xp=360, locs=(13295,), item=8117, row=5575, mats=((8778, 6),), ticks=6),  # poh_dining_table_3
    "TEAK_TABLE": dict(lvl=38, xp=360, locs=(13296,), item=8118, row=5576, mats=((8780, 4),), ticks=4),  # poh_dining_table_4
    "CARVED_TEAK_TABLE": dict(lvl=45, xp=600, locs=(13297,), item=8119, row=5577, mats=((8780, 6), (8790, 4)), ticks=6),  # poh_dining_table_5
    "MAHOGANY_TABLE": dict(lvl=52, xp=840, locs=(13298,), item=8120, row=5578, mats=((8782, 6),), ticks=6),  # poh_dining_table_6
    "OPULENT_TABLE": dict(lvl=72, xp=3100, locs=(13299,), item=8121, row=5579, mats=((8782, 6), (8790, 4), (8784, 4), (8786, 2)), ticks=6),  # poh_dining_table_7
    "WOODEN_BENCH": dict(lvl=10, xp=115, locs=(13300,), item=8108, row=5580, mats=((960, 4),), nails=4, ticks=1),  # poh_dining_chairs_1
    "OAK_BENCH": dict(lvl=22, xp=240, locs=(13301,), item=8109, row=5581, mats=((8778, 4),), ticks=4),  # poh_dining_chairs_2
    "CARVED_OAK_BENCH": dict(lvl=31, xp=240, locs=(13302,), item=8110, row=5582, mats=((8778, 4),), ticks=4),  # poh_dining_chairs_3
    "TEAK_DINING_BENCH": dict(lvl=38, xp=360, locs=(13303,), item=8111, row=5583, mats=((8780, 4),), ticks=4),  # poh_dining_chairs_4
    "CARVED_TEAK_BENCH": dict(lvl=44, xp=360, locs=(13304,), item=8112, row=5584, mats=((8780, 4),), ticks=4),  # poh_dining_chairs_5
    "MAHOGANY_BENCH": dict(lvl=52, xp=560, locs=(13305,), item=8113, row=5585, mats=((8782, 4),), ticks=4),  # poh_dining_chairs_6
    "GILDED_BENCH": dict(lvl=61, xp=1760, locs=(13306,), item=8114, row=5586, mats=((8782, 4), (8784, 4)), ticks=4),  # poh_dining_chairs_7
    "ROPE_BELL_PULL": dict(lvl=26, xp=64, locs=(13307,), item=8099, row=5590, mats=((8778, 1), (954, 1)), ticks=1),  # poh_bellpull_1
    "BELL_PULL": dict(lvl=37, xp=120, locs=(13308,), item=8100, row=5591, mats=((8780, 1), (8790, 2)), ticks=1),  # poh_bellpull_2
    "POSH_BELL_PULL": dict(lvl=60, xp=420, locs=(13309,), item=8101, row=5592, mats=((8780, 1), (8790, 2), (8784, 1)), ticks=1),  # poh_bellpull_3
}

SPACES_DINING_ROOM = {
    "DINING_TABLE_SPACE": ((15298,),
        ("WOOD_DINING_TABLE", "OAK_DINING_TABLE", "CARVED_OAK_TABLE", "TEAK_TABLE", "CARVED_TEAK_TABLE", "MAHOGANY_TABLE", "OPULENT_TABLE")),  # poh_dining_room_1
    "DINING_DECORATION_SPACE": ((15303,),
        ("OAK_DECORATION", "TEAK_DECORATION", "GILDED_DECORATION")),  # poh_dining_room_6
    "SEATING_SPACE": ((15299,),
        ("WOODEN_BENCH", "OAK_BENCH", "CARVED_OAK_BENCH", "TEAK_DINING_BENCH", "CARVED_TEAK_BENCH", "MAHOGANY_BENCH", "GILDED_BENCH")),  # poh_dining_room_2
    "SEATING_SPACE2": ((15300,),
        ("WOODEN_BENCH", "OAK_BENCH", "CARVED_OAK_BENCH", "TEAK_DINING_BENCH", "CARVED_TEAK_BENCH", "MAHOGANY_BENCH", "GILDED_BENCH")),  # poh_dining_room_3
    "DINING_FIREPLACE_SPACE": ((15301,),
        ("CLAY_FIREPLACE", "STONE_FIREPLACE", "MARBLE_FIREPLACE")),  # poh_dining_room_4
    "DINING_CURTAIN_SPACE": ((15302,),
        ("TORN_CURTAINS", "CURTAINS", "OPULENT_CURTAINS")),  # poh_dining_room_5
    "BELL_PULL_SPACE": ((15304,),
        ("ROPE_BELL_PULL", "BELL_PULL", "POSH_BELL_PULL")),  # poh_dining_room_7
}
