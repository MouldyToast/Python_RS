"""Garden room — furniture definitions & hotspot spaces."""

FURNITURE_GARDEN = {
    "PLANT": dict(lvl=1, xp=31, locs=(5134,), item=8180, row=5893, mats=((8431, 1),), ticks=1, water=True),  # poh_plantsmall1a
    "SMALL_FERN": dict(lvl=6, xp=70, locs=(5135,), item=8181, row=5894, mats=((8433, 1),), ticks=1, water=True),  # poh_plantsmall1b
    "FERN": dict(lvl=12, xp=100, locs=(5136,), item=8182, row=5895, mats=((8435, 1),), ticks=1, water=True),  # poh_plantsmall1c
    "DOCK_LEAF": dict(lvl=1, xp=31, locs=(5137,), item=8183, row=5896, mats=((8431, 1),), ticks=1, water=True),  # poh_plantsmall2a
    "THISTLE": dict(lvl=6, xp=70, locs=(5138,), item=8184, row=5897, mats=((8433, 1),), ticks=1, water=True),  # poh_plantsmall2b
    "REEDS": dict(lvl=12, xp=100, locs=(5139,), item=8185, row=5898, mats=((8435, 1),), ticks=1, water=True),  # poh_plantsmall2c
    "BUSH": dict(lvl=6, xp=70, locs=(5129,), item=8187, row=5888, mats=((8433, 1),), ticks=1, water=True),  # poh_plantbig1b
    "TALL_PLANT": dict(lvl=12, xp=70, locs=(5130,), item=8188, row=5889, mats=((8435, 1),), ticks=1, water=True),  # poh_plantbig1c
    "SHORT_PLANT": dict(lvl=1, xp=31, locs=(5131,), item=8189, row=5890, mats=((8431, 1),), ticks=1, water=True),  # poh_plantbig2a
    "LARGE_LEAF_BUSH": dict(lvl=6, xp=70, locs=(5132,), item=8190, row=5891, mats=((8433, 1),), ticks=1, water=True),  # poh_plantbig2b
    "HUGE_PLANT": dict(lvl=12, xp=100, locs=(5133,), item=8191, row=5892, mats=((8435, 1),), ticks=1, water=True),  # poh_plantbig2c
    "DEAD_TREE": dict(lvl=5, xp=31, locs=(4531,), item=8173, row=5880, mats=((8417, 1),), ticks=1, water=True),  # poh_tree_1
    "NICE_TREE": dict(lvl=10, xp=44, locs=(4532,), item=8174, row=5881, mats=((8419, 1),), ticks=1, water=True),  # poh_tree_2
    "OAK_TREE": dict(lvl=15, xp=70, locs=(4533,), item=8175, row=5882, mats=((8421, 1),), ticks=1, water=True),  # poh_tree_3
    "WILLOW_TREE": dict(lvl=30, xp=100, locs=(4534,), item=8176, row=5883, mats=((8423, 1),), ticks=1, water=True),  # poh_tree_4
    "MAPLE_TREE": dict(lvl=45, xp=122, locs=(5126,), item=8177, row=5884, mats=((8425, 1),), ticks=1, water=True),  # poh_tree_5
    "YEW_TREE": dict(lvl=60, xp=141, locs=(5121,), item=8178, row=5885, mats=((8427, 1),), ticks=1, water=True),  # poh_tree_6
    "MAGIC_TREE": dict(lvl=75, xp=223, locs=(5127,), item=8179, row=5886, mats=((8429, 1),), ticks=1, water=True),  # poh_tree_7
    "BIG_DEAD_TREE": dict(lvl=5, xp=31, locs=(4538,), item=8173, row=5880, mats=((8417, 1),), ticks=1, water=True),  # poh_tree_1
    "BIG_NICE_TREE": dict(lvl=10, xp=44, locs=(4539,), item=8174, row=5881, mats=((8419, 1),), ticks=1, water=True),  # poh_tree_2
    "BIG_OAK_TREE": dict(lvl=15, xp=70, locs=(4540,), item=8175, row=5882, mats=((8421, 1),), ticks=1, water=True),  # poh_tree_3
    "BIG_WILLOW_TREE": dict(lvl=30, xp=100, locs=(4541,), item=8176, row=5883, mats=((8423, 1),), ticks=1, water=True),  # poh_tree_4
    "BIG_MAPLE_TREE": dict(lvl=45, xp=122, locs=(4535,), item=8177, row=5884, mats=((8425, 1),), ticks=1, water=True),  # poh_tree_5
    "BIG_YEW_TREE": dict(lvl=60, xp=141, locs=(4536,), item=8178, row=5885, mats=((8427, 1),), ticks=1, water=True),  # poh_tree_6
    "BIG_MAGIC_TREE": dict(lvl=75, xp=223, locs=(4537,), item=8179, row=5886, mats=((8429, 1),), ticks=1, water=True),  # poh_tree_7
    "EXIT_PORTAL": dict(lvl=1, xp=100, locs=(4525,), item=8168, row=5874, mats=((2351, 10),), ticks=3),  # poh_garden_centrepiece_1
    "DECORATIVE_ROCK": dict(lvl=5, xp=100, locs=(4526,), item=8169, row=5875, mats=((3420, 5),), ticks=1),  # poh_garden_centrepiece_2
    "POND": dict(lvl=10, xp=100, locs=(4527,), item=8170, row=5876, mats=((1761, 10),), ticks=3),  # poh_garden_centrepiece_3
    "IMP_STATUE": dict(lvl=15, xp=150, locs=(4528,), item=8171, row=5877, mats=((3420, 5), (1761, 5)), ticks=3),  # poh_garden_centrepiece_4
    "DUNGEON_ENTRANCE": dict(lvl=70, xp=500, locs=(4529,), item=8172, row=5878, mats=((8786, 1),), ticks=1),  # poh_garden_centrepiece_5
    "TIP_JAR": dict(lvl=40, xp=651, locs=(29146,), item=20634, row=5899, mats=((8782, 2), (1775, 1), (8784, 1), (13204, 5)), ticks=2),  # poh_tipjar
}

SPACES_GARDEN = {
    "SMALL_PLANT_SPACE_1": ((15366,),
        ("PLANT", "SMALL_FERN", "FERN")),  # poh_crude_garden_6
    "SMALL_PLANT_SPACE_2": ((15367,),
        ("DOCK_LEAF", "THISTLE", "REEDS")),  # poh_crude_garden_7
    "BIG_PLANT_SPACE_1": ((15364,),
        ("FERN", "BUSH", "TALL_PLANT")),  # poh_crude_garden_4
    "BIG_PLANT_SPACE_2": ((15365,),
        ("SHORT_PLANT", "LARGE_LEAF_BUSH", "HUGE_PLANT")),  # poh_crude_garden_5
    "TREE_SPACE": ((15363,),
        ("DEAD_TREE", "NICE_TREE", "OAK_TREE", "WILLOW_TREE", "MAPLE_TREE", "YEW_TREE", "MAGIC_TREE")),  # poh_crude_garden_3
    "BIG_TREE_SPACE": ((15362,),
        ("BIG_DEAD_TREE", "BIG_NICE_TREE", "BIG_OAK_TREE", "BIG_WILLOW_TREE", "BIG_MAPLE_TREE", "BIG_YEW_TREE", "BIG_MAGIC_TREE")),  # poh_crude_garden_2
    "CENTREPIECE_SPACE": ((15361,),
        ("EXIT_PORTAL", "DECORATIVE_ROCK", "POND", "IMP_STATUE", "DUNGEON_ENTRANCE")),  # poh_crude_garden_1
    "TIP_JAR_SPACE": ((29119,),
        ("TIP_JAR",)),  # poh_garden_8
}
