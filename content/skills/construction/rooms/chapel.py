"""Chapel room — furniture definitions & hotspot spaces."""

FURNITURE_CHAPEL = {
    "STEEL_TORCHES": dict(lvl=45, xp=80, locs=(13202,), item=8070, row=5733, mats=((2353, 2),), ticks=1),  # poh_torches_steel
    "WOODEN_TORCHES": dict(lvl=49, xp=58, locs=(13200,), item=8069, row=5734, mats=((960, 2),), nails=2, ticks=1),  # poh_torches_wooden
    "STEEL_CANDLESTICKS": dict(lvl=53, xp=124, locs=(13204,), item=8071, row=5735, mats=((2353, 6), (36, 6)), ticks=4),  # poh_candlesticks_steel
    "GOLD_CANDLESTICKS": dict(lvl=57, xp=46, locs=(13206,), item=8072, row=5736, mats=((2357, 6), (36, 6)), ticks=4),  # poh_candlesticks_gilt
    "INCENSE_BURNERS": dict(lvl=61, xp=280, locs=(13208,), item=8073, row=5737, mats=((8778, 4), (2353, 2)), ticks=4),  # poh_incense_burner_oak
    "MAHOGANY_BURNERS": dict(lvl=65, xp=600, locs=(13210,), item=8074, row=5738, mats=((8782, 4), (2353, 2)), ticks=4),  # poh_incense_burner_mahogany
    "MARBLE_BURNERS": dict(lvl=69, xp=1600, locs=(13212,), item=8075, row=5739, mats=((8786, 2), (2353, 2)), ticks=1),  # poh_incense_burner_marble
    "OAK_ALTAR": dict(lvl=45, xp=240, locs=(13179,), item=8062, row=5726, mats=((8778, 4),), ticks=4),  # poh_altar_oak
    "TEAK_ALTAR": dict(lvl=50, xp=360, locs=(13182,), item=8063, row=5727, mats=((8780, 4),), ticks=4),  # poh_altar_teak
    "CLOTH_COVERED_ALTAR": dict(lvl=56, xp=390, locs=(13185,), item=8064, row=5728, mats=((8780, 4), (8790, 2)), ticks=4),  # poh_altar_teak_cloth
    "MAHOGANY_ALTAR": dict(lvl=60, xp=590, locs=(13188,), item=8065, row=5729, mats=((8782, 4), (8790, 2)), ticks=4),  # poh_altar_mahogany
    "LIMESTONE_ALTAR": dict(lvl=64, xp=910, locs=(13191,), item=8066, row=5730, mats=((8782, 6), (3420, 2), (8790, 2)), ticks=6),  # poh_altar_limestone
    "MARBLE_ALTAR": dict(lvl=70, xp=1030, locs=(13194,), item=8067, row=5731, mats=((8786, 2), (8790, 2)), ticks=1),  # poh_altar_marble
    "GILDED_ALTAR": dict(lvl=75, xp=2230, locs=(13197,), item=8068, row=5732, mats=((8786, 2), (8784, 4), (8790, 2)), ticks=2),  # poh_altar_marble_gilt
    "SARADOMIN_SYMBOL": dict(lvl=48, xp=120, locs=(13172,), item=8055, row=5718, mats=((8778, 2),), ticks=2, refresh=1),  # poh_symbol_saradomin
    "ZAMORAK_SYMBOL": dict(lvl=48, xp=120, locs=(13173,), item=8056, row=5719, mats=((8778, 2),), ticks=2, refresh=1),  # poh_symbol_zamorak
    "GUTHIX_SYMBOL": dict(lvl=48, xp=120, locs=(13174,), item=8057, row=5720, mats=((8778, 2),), ticks=2, refresh=1),  # poh_symbol_guthix
    "SARADOMIN_ICON": dict(lvl=59, xp=960, locs=(13175,), item=8058, row=5721, mats=((8780, 4), (8784, 2)), ticks=4, refresh=1),  # poh_icon_saradomin
    "GUTHIX_ICON": dict(lvl=59, xp=960, locs=(13177,), item=8060, row=5723, mats=((8780, 4), (8784, 2)), ticks=4, refresh=1),  # poh_icon_guthix
    "ZAMORAK_ICON": dict(lvl=59, xp=960, locs=(13176,), item=8059, row=5722, mats=((8780, 4), (8784, 2)), ticks=4, refresh=1),  # poh_icon_zamorak
    "ICON_OF_BOB": dict(lvl=71, xp=1160, locs=(13178,), item=8061, row=5724, mats=((8782, 4), (8784, 2)), ticks=4, refresh=1),  # poh_icon_bob
    "SMALL_STATUES": dict(lvl=49, xp=40, locs=(13271, 13274, 13277, 13280), item=8082, row=5743, mats=((3420, 2),), ticks=1, dyn=True, refresh=1),  # poh_statue_saint
    "MEDIUM_STATUES": dict(lvl=69, xp=500, locs=(13272, 13275, 13278, 13281), item=8083, row=5744, mats=((8786, 1),), ticks=1, dyn=True, refresh=1),  # poh_statue_angel
    "LARGE_STATUES": dict(lvl=89, xp=1500, locs=(13273, 13276, 13279, 13282), item=8084, row=5745, mats=((8786, 3),), ticks=1, dyn=True, refresh=1),  # poh_statue_god
    "WINDCHIMES": dict(lvl=49, xp=323, locs=(13214,), item=8079, row=5746, mats=((8778, 4), (2353, 4)), nails=4, ticks=4),  # poh_windchimes
    "BELLS": dict(lvl=58, xp=480, locs=(13215,), item=8080, row=5747, mats=((8780, 4), (2353, 6)), ticks=4),  # poh_bells
    "ORGAN": dict(lvl=69, xp=680, locs=(13216,), item=8081, row=5748, mats=((8782, 4), (2353, 6)), ticks=4),  # poh_organ
    "SHUTTERED_WINDOW": dict(lvl=49, xp=228, locs=(13253, 13226, 13235, 13244, 13217, 13262, 27073), item=8076, row=5740, mats=((960, 8),), nails=8, ticks=2, dyn=True, refresh=1),  # poh_chapel_window_shutters
    "DECORATIVE_WINDOW": dict(lvl=69, xp=4, locs=(13254, 13227, 13236, 13245, 13218, 13263, 27074, 13256, 13229, 13238, 13247, 13220, 13265, 27076), item=8077, row=5741, mats=((1775, 8),), ticks=2, dyn=True, refresh=1),  # poh_chapel_window_decorative
    "STAINED_GLASS": dict(lvl=89, xp=5, locs=(13255, 13228, 13237, 13246, 13219, 13264, 27075, 13257, 13230, 13239, 13248, 13221, 13266, 27077), item=8078, row=5742, mats=((1775, 16),), ticks=5, dyn=True, refresh=1),  # poh_chapel_window_stainedglass
}

SPACES_CHAPEL = {
    "LAMP_SPACE": ((15271,),
        ("STEEL_TORCHES", "WOODEN_TORCHES", "STEEL_CANDLESTICKS", "GOLD_CANDLESTICKS", "INCENSE_BURNERS", "MAHOGANY_BURNERS", "MARBLE_BURNERS")),  # poh_chapel_3
    "ALTAR_SPACE": ((15270,),
        ("OAK_ALTAR", "TEAK_ALTAR", "CLOTH_COVERED_ALTAR", "MAHOGANY_ALTAR", "LIMESTONE_ALTAR", "MARBLE_ALTAR", "GILDED_ALTAR")),  # poh_chapel_2
    "ICON_SPACE": ((15269,),
        ("SARADOMIN_SYMBOL", "ZAMORAK_SYMBOL", "GUTHIX_SYMBOL", "SARADOMIN_ICON", "GUTHIX_ICON", "ZAMORAK_ICON", "ICON_OF_BOB")),  # poh_chapel_1
    "STATUES_SPACE": ((15275,),
        ("SMALL_STATUES", "MEDIUM_STATUES", "LARGE_STATUES")),  # poh_chapel_6
    "MUSICAL_SPACE": ((15276,),
        ("WINDCHIMES", "BELLS", "ORGAN")),  # poh_chapel_7
    "CHAPEL_WINDOW_SPACE": ((13730, 13731, 13732, 13733),
        ("SHUTTERED_WINDOW", "DECORATIVE_WINDOW", "STAINED_GLASS")),  # poh_chapelwindow_hotspot_rimmington
    "CHAPEL_RUG_SPACE": ((-1, 15273, 15274),
        ("BROWN_RUG", "RUG", "OPULENT_RUG")),  # poh_chapel_5_side
}
