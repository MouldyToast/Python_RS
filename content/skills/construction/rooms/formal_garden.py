"""Formal Garden room — furniture definitions & hotspot spaces."""

FURNITURE_FORMAL_GARDEN = {
    "GAZEBO": dict(lvl=65, xp=1200, locs=(6748,), item=8192, row=5900, mats=((8782, 8), (2353, 4)), ticks=8),  # poh_formal_garden_centrepiece_2
    "SMALL_FOUNTAIN": dict(lvl=71, xp=500, locs=(6749,), item=8193, row=5901, mats=((8786, 1),), ticks=1),  # poh_formal_garden_centrepiece_3
    "LARGE_FOUNTAIN": dict(lvl=75, xp=1000, locs=(6750,), item=8194, row=5902, mats=((8786, 2),), ticks=1),  # poh_formal_garden_centrepiece_4
    "POSH_FOUNTAIN": dict(lvl=81, xp=1500, locs=(6751,), item=8195, row=5903, mats=((8786, 3),), ticks=1),  # poh_formal_garden_centrepiece_5
    "SMALL_SUNFLOWER": dict(lvl=66, xp=70, locs=(5149,), item=8213, row=5918, mats=((8457, 1),), ticks=1, water=True),  # poh_flowera1
    "SMALL_MARIGOLDS": dict(lvl=71, xp=100, locs=(5150,), item=8214, row=5919, mats=((8459, 1),), ticks=1, water=True),  # poh_flowera2
    "SMALL_ROSES": dict(lvl=76, xp=122, locs=(5151,), item=8215, row=5920, mats=((8461, 1),), ticks=1, water=True),  # poh_flowera3
    "SUNFLOWER": dict(lvl=66, xp=70, locs=(5146,), item=8213, row=5918, mats=((8457, 1),), ticks=1, water=True),  # poh_flowera1
    "MARIGOLDS": dict(lvl=71, xp=100, locs=(5147,), item=8214, row=5919, mats=((8459, 1),), ticks=1, water=True),  # poh_flowera2
    "ROSES": dict(lvl=76, xp=122, locs=(5148,), item=8215, row=5920, mats=((8461, 1),), ticks=1, water=True),  # poh_flowera3
    "SMALL_ROSEMARY": dict(lvl=66, xp=70, locs=(5143,), item=8210, row=5921, mats=((8451, 1),), ticks=1, water=True),  # poh_flowerb1
    "SMALL_DAFFODILS": dict(lvl=71, xp=100, locs=(5144,), item=8211, row=5922, mats=((8453, 1),), ticks=1, water=True),  # poh_flowerb2
    "SMALL_BLUEBELLS": dict(lvl=76, xp=122, locs=(5145,), item=8212, row=5923, mats=((8455, 1),), ticks=1, water=True),  # poh_flowerb3
    "ROSEMARY": dict(lvl=66, xp=70, locs=(5140,), item=8210, row=5921, mats=((8451, 1),), ticks=1, water=True),  # poh_flowerb1
    "DAFFODILS": dict(lvl=71, xp=100, locs=(5141,), item=8211, row=5922, mats=((8453, 1),), ticks=1, water=True),  # poh_flowerb2
    "BLUEBELLS": dict(lvl=76, xp=122, locs=(5142,), item=8212, row=5923, mats=((8455, 1),), ticks=1, water=True),  # poh_flowerb3
    "THORNY_HEDGE": dict(lvl=56, xp=70, locs=(6727, 6729, 6728), item=8203, row=5911, mats=((8437, 1),), ticks=1, water=True),  # poh_hedge1
    "NICE_HEDGE": dict(lvl=60, xp=100, locs=(6730,), item=8204, row=5912, mats=((8439, 1),), ticks=1, water=True),  # poh_hedge2
    "SMALL_BOX_HEDGE": dict(lvl=64, xp=122, locs=(6733, 6735, 6734), item=8205, row=5913, mats=((8441, 1),), ticks=1, water=True),  # poh_hedge3
    "TOPIARY_HEDGE": dict(lvl=68, xp=141, locs=(6736, 6738, 6737), item=8206, row=5914, mats=((8443, 1),), ticks=1, water=True),  # poh_hedge4
    "FANCY_HEDGE": dict(lvl=72, xp=158, locs=(6739, 6741, 6740), item=8207, row=5915, mats=((8445, 1),), ticks=1, water=True),  # poh_hedge5
    "TALL_FANCY_HEDGE": dict(lvl=76, xp=223, locs=(6742, 6744, 6743), item=8208, row=5916, mats=((8447, 1),), ticks=1, water=True),  # poh_hedge6
    "TALL_BOX_HEDGE": dict(lvl=80, xp=316, locs=(6745, 6747, 6746), item=8209, row=5917, mats=((8449, 1),), ticks=1, water=True),  # poh_hedge7
    "BOUNDARY_STONES": dict(lvl=55, xp=100, locs=(5152,), item=8196, row=5904, mats=((1761, 10),), ticks=3),  # poh_fencing1
    "WOODEN_FENCE": dict(lvl=59, xp=280, locs=(5153,), item=8197, row=5905, mats=((960, 10),), ticks=3),  # poh_fencing2
    "STONE_WALL": dict(lvl=63, xp=200, locs=(5154,), item=8198, row=5906, mats=((3420, 10),), ticks=3),  # poh_fencing3
    "IRON_RAILINGS": dict(lvl=67, xp=220, locs=(5155,), item=8199, row=5907, mats=((2351, 10), (3420, 6)), ticks=5),  # poh_fencing4
    "PICKET_FENCE": dict(lvl=71, xp=640, locs=(5631,), item=8200, row=5908, mats=((8778, 10), (2353, 2)), ticks=10),  # poh_fencing5
    "GARDEN_FENCE": dict(lvl=75, xp=940, locs=(5632,), item=8201, row=5909, mats=((8780, 10), (2353, 2)), ticks=10),  # poh_fencing6
    "MARBLE_WALL": dict(lvl=79, xp=4000, locs=(5907,), item=8202, row=5910, mats=((8786, 8),), ticks=2),  # poh_fencing7
}

SPACES_FORMAL_GARDEN = {
    "FORMAL_CENTERPIECE": ((15368,),
        ("EXIT_PORTAL", "GAZEBO", "DUNGEON_ENTRANCE", "SMALL_FOUNTAIN", "LARGE_FOUNTAIN", "POSH_FOUNTAIN")),  # poh_posh_garden_1
    "FORMAL_PLANT_1": ((15375,),
        ("SMALL_SUNFLOWER", "SMALL_MARIGOLDS", "SMALL_ROSES")),  # poh_posh_garden_6
    "FORMAL_PLANT_2": ((15376,),
        ("SMALL_ROSEMARY", "SMALL_DAFFODILS", "SMALL_BLUEBELLS")),  # poh_posh_garden_7
    "FORMAL_BIG_PLANT": ((15373,),
        ("SUNFLOWER", "MARIGOLDS", "ROSES")),  # poh_posh_garden_2
    "FORMAL_BIG_PLANT_2": ((15374,),
        ("ROSEMARY", "DAFFODILS", "BLUEBELLS")),  # poh_posh_garden_3
    "FORMAL_HEDGE": ((15370, 15371, 15372),
        ("THORNY_HEDGE", "NICE_HEDGE", "SMALL_BOX_HEDGE", "TOPIARY_HEDGE", "FANCY_HEDGE", "TALL_FANCY_HEDGE", "TALL_BOX_HEDGE")),  # poh_posh_garden_5end
    "FORMAL_FENCING": ((15369,),
        ("BOUNDARY_STONES", "WOODEN_FENCE", "STONE_WALL", "IRON_RAILINGS", "PICKET_FENCE", "GARDEN_FENCE", "MARBLE_WALL")),  # poh_posh_garden_4
}
