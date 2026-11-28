"""Kitchen room — furniture definitions & hotspot spaces."""

FURNITURE_KITCHEN = {
    "WOOD_KITCHEN_TABLE": dict(lvl=12, xp=87, locs=(13577,), item=8246, row=5569, mats=((960, 3),), nails=3, ticks=1),  # poh_kitchentable_1
    "OAK_KITCHEN_TABLE": dict(lvl=32, xp=180, locs=(13578,), item=8247, row=5570, mats=((8778, 3),), ticks=3),  # poh_kitchentable_2
    "TEAK_KITCHEN_TABLE": dict(lvl=52, xp=270, locs=(13579,), item=8248, row=5571, mats=((8780, 3),), ticks=3),  # poh_kitchentable_3
    "WOODEN_LARDER": dict(lvl=9, xp=228, locs=(13565,), item=8233, row=5562, mats=((960, 8),), nails=8, ticks=2),  # poh_larder_1
    "OAK_LARDER": dict(lvl=33, xp=480, locs=(13566,), item=8234, row=5563, mats=((8778, 8),), ticks=8),  # poh_larder_2
    "TEAK_LARDER": dict(lvl=43, xp=750, locs=(13567,), item=8235, row=5564, mats=((8780, 8), (8790, 2)), ticks=8),  # poh_larder_3
    "PUMP_AND_DRAIN": dict(lvl=7, xp=100, locs=(13559,), item=8230, row=5565, mats=((2353, 5),), ticks=1),  # poh_sink_1
    "PUMP_AND_TUB": dict(lvl=27, xp=200, locs=(13561,), item=8231, row=5566, mats=((2353, 10),), ticks=3),  # poh_sink_2
    "SINK": dict(lvl=47, xp=300, locs=(13563,), item=8232, row=5567, mats=((2353, 15),), ticks=5),  # poh_sink_3
    "WOODEN_SHELVES_1": dict(lvl=6, xp=87, locs=(13545,), item=8223, row=5546, mats=((960, 3),), nails=3, ticks=1),  # poh_kitchen_shelves_1
    "WOODEN_SHELVES_2": dict(lvl=12, xp=147, locs=(13546,), item=8224, row=5547, mats=((960, 3), (1761, 6)), nails=3, ticks=3),  # poh_kitchen_shelves_2
    "WOODEN_SHELVES_3": dict(lvl=23, xp=147, locs=(13554,), item=8225, row=5548, mats=((960, 3), (1761, 6)), nails=3, ticks=3),  # poh_kitchen_shelves_3
    "OAK_SHELVES_1": dict(lvl=34, xp=240, locs=(13548,), item=8226, row=5549, mats=((8778, 3), (1761, 6)), ticks=3),  # poh_kitchen_shelves_4
    "OAK_SHELVES_2": dict(lvl=45, xp=240, locs=(13556,), item=8227, row=5550, mats=((8778, 3), (1761, 6)), ticks=3),  # poh_kitchen_shelves_5
    "TEAK_SHELVES_1": dict(lvl=56, xp=330, locs=(13557,), item=8228, row=5551, mats=((8780, 3), (1761, 6)), ticks=3),  # poh_kitchen_shelves_6
    "TEAK_SHELVES_2": dict(lvl=67, xp=930, locs=(13558,), item=8229, row=5552, mats=((8780, 3), (1761, 6), (8784, 2)), ticks=3),  # poh_kitchen_shelves_7
    "FIREPIT": dict(lvl=5, xp=40, locs=(13528,), item=8216, row=5539, mats=((2353, 1), (1761, 2)), ticks=1),  # poh_stove_1
    "FIREPIT_WITH_HOOK": dict(lvl=11, xp=60, locs=(13529,), item=8217, row=5540, mats=((2353, 2), (1761, 2)), ticks=1),  # poh_stove_2
    "FIREPIT_WITH_POT": dict(lvl=17, xp=80, locs=(13531,), item=8218, row=5541, mats=((2353, 3), (1761, 2)), ticks=1),  # poh_stove_3
    "SMALL_OVEN": dict(lvl=24, xp=80, locs=(13533,), item=8219, row=5542, mats=((2353, 4),), ticks=1),  # poh_stove_4
    "LARGE_OVEN": dict(lvl=29, xp=100, locs=(13536,), item=8220, row=5543, mats=((2353, 5),), ticks=1),  # poh_stove_5
    "STEEL_RANGE": dict(lvl=34, xp=120, locs=(13539,), item=8221, row=5544, mats=((2353, 6),), ticks=2),  # poh_stove_6
    "FANCY_RANGE": dict(lvl=42, xp=160, locs=(13542,), item=8222, row=5545, mats=((2353, 8),), ticks=2),  # poh_stove_7
    "BEER_BARREL": dict(lvl=7, xp=87, locs=(13568,), item=8239, row=5553, mats=((960, 3),), nails=3, ticks=1, reqs=(('cooking', 5),)),  # poh_barrel_1
    "CIDER_BARREL": dict(lvl=12, xp=91, locs=(13569,), item=8240, row=5554, mats=((960, 3), (5763, 8)), nails=3, ticks=3, reqs=(('cooking', 14),)),  # poh_barrel_2
    "ASGARNIAN_ALE": dict(lvl=18, xp=184, locs=(13570,), item=8241, row=5555, mats=((8778, 3), (1905, 8)), ticks=3, reqs=(('cooking', 24),)),  # poh_barrel_3
    "GREENMANS_ALE": dict(lvl=26, xp=184, locs=(13571,), item=8242, row=5556, mats=((8778, 3), (1909, 8)), ticks=3, reqs=(('cooking', 29),)),  # poh_barrel_4
    "DRAGON_BITTER": dict(lvl=36, xp=224, locs=(13572,), item=8243, row=5557, mats=((8778, 3), (2353, 2), (1911, 8)), ticks=3, reqs=(('cooking', 39),)),  # poh_barrel_5
    "CHEFS_DELIGHT": dict(lvl=48, xp=224, locs=(13573,), item=8244, row=5558, mats=((8778, 3), (2353, 2), (5755, 8)), ticks=3, reqs=(('cooking', 44),)),  # poh_barrel_6
    "CAT_BLANKET": dict(lvl=5, xp=15, locs=(13574,), item=8236, row=5559, mats=((8790, 1),), ticks=1),  # poh_cat_basket_1
    "CAT_BASKET": dict(lvl=19, xp=58, locs=(13575,), item=8237, row=5560, mats=((960, 2),), nails=2, ticks=1),  # poh_cat_basket_2
    "CUSHIONED_BASKET": dict(lvl=33, xp=58, locs=(13576,), item=8238, row=5561, mats=((960, 2), (1737, 2)), nails=2, ticks=1),  # poh_cat_basket_3
}

SPACES_KITCHEN = {
    "TABLE_SPACE": ((15405,),
        ("WOOD_KITCHEN_TABLE", "OAK_KITCHEN_TABLE", "TEAK_KITCHEN_TABLE")),  # poh_kitchen_7
    "LARDER_SPACE": ((15403,),
        ("WOODEN_LARDER", "OAK_LARDER", "TEAK_LARDER")),  # poh_kitchen_5
    "SINK_SPACE": ((15404,),
        ("PUMP_AND_DRAIN", "PUMP_AND_TUB", "SINK")),  # poh_kitchen_6
    "SHELF_SPACE": ((15399,),
        ("WOODEN_SHELVES_1", "WOODEN_SHELVES_2", "WOODEN_SHELVES_3", "OAK_SHELVES_1", "OAK_SHELVES_2", "TEAK_SHELVES_1", "TEAK_SHELVES_2")),  # poh_kitchen_2
    "SHELF_SPACE2": ((15400,),
        ("WOODEN_SHELVES_1", "WOODEN_SHELVES_2", "WOODEN_SHELVES_3", "OAK_SHELVES_1", "OAK_SHELVES_2", "TEAK_SHELVES_1", "TEAK_SHELVES_2")),  # poh_kitchen_2_crockery
    "STOVE_SPACE": ((15398,),
        ("FIREPIT", "FIREPIT_WITH_HOOK", "FIREPIT_WITH_POT", "SMALL_OVEN", "LARGE_OVEN", "STEEL_RANGE", "FANCY_RANGE")),  # poh_kitchen_1
    "BARREL_SPACE": ((15401,),
        ("BEER_BARREL", "CIDER_BARREL", "ASGARNIAN_ALE", "GREENMANS_ALE", "DRAGON_BITTER", "CHEFS_DELIGHT")),  # poh_kitchen_3
    "CAT_BASKET_SPACE": ((15402,),
        ("CAT_BLANKET", "CAT_BASKET", "CUSHIONED_BASKET")),  # poh_kitchen_4
}
