"""Costume Room room — furniture definitions & hotspot spaces."""

FURNITURE_COSTUME_ROOM = {
    "OAK_ARMOUR_CASE": dict(lvl=46, xp=180, locs=(18778,), item=9826, row=5946, mats=((8778, 3),), ticks=3, upg=True),  # poh_cos_room_armour_case_oak
    "TEAK_ARMOUR_CASE": dict(lvl=64, xp=270, locs=(18780,), item=9827, row=5947, mats=((8780, 3),), ticks=3, upg=True),  # poh_cos_room_armour_case_teak
    "MAHOGANY_ARMOUR_CASE": dict(lvl=82, xp=420, locs=(18782,), item=9828, row=5948, mats=((8782, 3),), ticks=3, upg=True),  # poh_cos_room_armour_case_mahogany
    "OAK_CAPE_RACK": dict(lvl=54, xp=240, locs=(18766,), item=9817, row=5924, mats=((8778, 4),), ticks=4, upg=True),  # poh_cos_room_cape_rack_oak
    "TEAK_CAPE_RACK": dict(lvl=63, xp=360, locs=(18767,), item=9818, row=5925, mats=((8780, 4),), ticks=4, upg=True),  # poh_cos_room_cape_rack_teak
    "MAHOGANY_CAPE_RACK": dict(lvl=72, xp=560, locs=(18768,), item=9819, row=5926, mats=((8782, 4),), ticks=4, upg=True),  # poh_cos_room_cape_rack_mahogany
    "GILDED_CAPE_RACK": dict(lvl=81, xp=860, locs=(18769,), item=9820, row=5927, mats=((8782, 4), (8784, 1)), ticks=4, upg=True),  # poh_cos_room_cape_rack_mahogany_gilded
    "MARBLE_CAPE_RACK": dict(lvl=90, xp=500, locs=(18770,), item=9821, row=5928, mats=((8786, 1),), ticks=1, upg=True),  # poh_cos_room_cape_rack_marble
    "MAGICAL_CAPE_RACK": dict(lvl=99, xp=1000, locs=(18771,), item=9822, row=5929, mats=((8788, 1),), ticks=1, upg=True),  # poh_cos_room_cape_rack_magic_stone
    "OAK_COSTUME_BOX": dict(lvl=44, xp=120, locs=(18772,), item=9823, row=5943, mats=((8778, 2),), ticks=2, upg=True),  # poh_cos_room_fancy_dress_box_oak
    "TEAK_COSTUME_BOX": dict(lvl=62, xp=180, locs=(18774,), item=9824, row=5944, mats=((8780, 2),), ticks=2, upg=True),  # poh_cos_room_fancy_dress_box_teak
    "MAHOGANY_COSTUME_BOX": dict(lvl=80, xp=280, locs=(18776,), item=9825, row=5945, mats=((8782, 2),), ticks=2, upg=True),  # poh_cos_room_fancy_dress_box_mahogany
    "OAK_MAGIC_WARDROBE": dict(lvl=42, xp=240, locs=(18784,), item=9829, row=5930, mats=((8778, 4),), ticks=4, upg=True),  # poh_cos_room_magic_wardrobe_oak
    "CARVED_OAK_MAGIC_WARDROBE": dict(lvl=51, xp=360, locs=(18786,), item=9830, row=5931, mats=((8778, 6),), ticks=6, upg=True),  # poh_cos_room_magic_wardrobe_carved_oak
    "TEAK_MAGIC_WARDROBE": dict(lvl=60, xp=360, locs=(18788,), item=9831, row=5932, mats=((8780, 4),), ticks=4, upg=True),  # poh_cos_room_magic_wardrobe_teak
    "CARVED_TEAK_MAGIC_WARDROBE": dict(lvl=69, xp=540, locs=(18790,), item=9832, row=5933, mats=((8780, 6),), ticks=6, upg=True),  # poh_cos_room_magic_wardrobe_teak_carved
    "MAHOGANY_MAGIC_WARDROBE": dict(lvl=78, xp=540, locs=(18792,), item=9833, row=5934, mats=((8782, 4),), ticks=4, upg=True),  # poh_cos_room_magic_wardrobe_mahogany
    "GILDED_MAGIC_WARDROBE": dict(lvl=87, xp=860, locs=(18794,), item=9834, row=5935, mats=((8782, 4), (8784, 1)), ticks=4, upg=True),  # poh_cos_room_magic_wardrobe_mahogany_gilded
    "MARBLE_MAGIC_WARDROBE": dict(lvl=96, xp=500, locs=(18796,), item=9835, row=5936, mats=((8786, 1),), ticks=1, upg=True),  # poh_cos_room_magic_wardrobe_marble
    "OAK_TOY_BOX": dict(lvl=50, xp=120, locs=(18798,), item=9836, row=5937, mats=((8778, 2),), ticks=2),  # poh_cos_room_toy_box_oak
    "TEAK_TOY_BOX": dict(lvl=68, xp=180, locs=(18800,), item=9837, row=5938, mats=((8780, 2),), ticks=2),  # poh_cos_room_toy_box_teak
    "MAHOGANY_TOY_BOX": dict(lvl=86, xp=280, locs=(18802,), item=9838, row=5939, mats=((8782, 2),), ticks=2),  # poh_cos_room_toy_box_mahogany
    "OAK_TREASURE_CHEST": dict(lvl=48, xp=120, locs=(18804,), item=9839, row=5940, mats=((8778, 2),), ticks=2, upg=True),  # poh_cos_room_treasure_chest_oak
    "TEAK_TREASURE_CHEST": dict(lvl=66, xp=180, locs=(18806,), item=9840, row=5941, mats=((8780, 2),), ticks=2, upg=True),  # poh_cos_room_treasure_chest_teak
    "MAHOGANY_TREASURE_CHEST": dict(lvl=84, xp=280, locs=(18808,), item=9841, row=5942, mats=((8782, 2),), ticks=2, upg=True),  # poh_cos_room_treasure_chest_mahogany
}

SPACES_COSTUME_ROOM = {
    "ARMOUR_CASE_SPACE": ((18815,),
        ("OAK_ARMOUR_CASE", "TEAK_ARMOUR_CASE", "MAHOGANY_ARMOUR_CASE")),  # poh_cos_room_armour_case_hotspot
    "CAPE_RACK_SPACE": ((18810,),
        ("OAK_CAPE_RACK", "TEAK_CAPE_RACK", "MAHOGANY_CAPE_RACK", "GILDED_CAPE_RACK", "MARBLE_CAPE_RACK", "MAGICAL_CAPE_RACK")),  # poh_cos_room_cape_rack_hotspot
    "COSTUME_BOX_SPACE": ((18814,),
        ("OAK_COSTUME_BOX", "TEAK_COSTUME_BOX", "MAHOGANY_COSTUME_BOX")),  # poh_cos_room_fancy_dress_box_hotspot
    "MAGICAL_WARDROBE_SPACE": ((18811,),
        ("OAK_MAGIC_WARDROBE", "CARVED_OAK_MAGIC_WARDROBE", "TEAK_MAGIC_WARDROBE", "CARVED_TEAK_MAGIC_WARDROBE", "MAHOGANY_MAGIC_WARDROBE", "GILDED_MAGIC_WARDROBE", "MARBLE_MAGIC_WARDROBE")),  # poh_cos_room_magic_wardrobe_hotspot
    "TOY_BOX_SPACE": ((18812,),
        ("OAK_TOY_BOX", "TEAK_TOY_BOX", "MAHOGANY_TOY_BOX")),  # poh_cos_room_toy_box_hotspot
    "TREASURE_CHEST_SPACE": ((18813,),
        ("OAK_TREASURE_CHEST", "TEAK_TREASURE_CHEST", "MAHOGANY_TREASURE_CHEST")),  # poh_cos_room_tresure_chest_hotspot
}
