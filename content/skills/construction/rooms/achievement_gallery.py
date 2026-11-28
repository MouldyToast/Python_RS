"""Achievement Gallery room — furniture definitions & hotspot spaces."""

FURNITURE_ACHIEVEMENT_GALLERY = {
    "ANCIENT_ALTAR": dict(lvl=80, xp=1490, locs=(29147,), item=20617, row=5991, mats=((3420, 10), (8788, 1), (20611, 1), (26945, 1)), ticks=4),  # poh_achievementgallery_altar_ancient
    "LUNAR_ALTAR": dict(lvl=80, xp=1957, locs=(29148,), item=20618, row=5992, mats=((3420, 10), (8788, 1), (20613, 1), (9075, 10000)), ticks=10),  # poh_achievementgallery_altar_lunar
    "DARK_ALTAR": dict(lvl=80, xp=3888, locs=(29149,), item=20619, row=5993, mats=((3420, 10), (8788, 1), (20615, 1), (565, 5000), (566, 5000)), ticks=10),  # poh_achievementgallery_altar_arceuus
    "OCCULT_ALTAR_ANCIENT": dict(lvl=90, xp=3445, locs=(29150,), item=20620, row=5994, mats=((20613, 1), (9075, 10000), (20615, 1), (565, 5000), (566, 5000)), ticks=10, hidden=True),  # poh_achievementgallery_altar_ecumenical_fromancient
    "MAHOGANY_ADVENTURE_LOG": dict(lvl=83, xp=504, locs=(29151,), item=20623, row=5997, mats=((8782, 3), (970, 2), (4155, 1)), ticks=3),  # poh_achievementgallery_adventurelog_1
    "GILDED_ADVENTURE_LOG": dict(lvl=88, xp=1100, locs=(29152,), item=20624, row=5998, mats=((8782, 3), (8784, 2), (4155, 1)), ticks=3),  # poh_achievementgallery_adventurelog_2
    "MARBLE_ADVENTURE_LOG": dict(lvl=93, xp=1160, locs=(29153,), item=20625, row=5999, mats=((8786, 2), (3420, 4), (4155, 1)), ticks=2),  # poh_achievementgallery_adventurelog_3
    "BASIC_JEWELLERY_BOX": dict(lvl=81, xp=605, locs=(29154,), item=20626, row=6000, mats=((8790, 1), (2353, 1), (3853, 3), (2552, 3)), ticks=2),  # poh_achievementgallery_jewellerybox_1
    "FANCY_JEWELLERY_BOX": dict(lvl=86, xp=1350, locs=(29155,), item=20627, row=6001, mats=((8784, 1), (11118, 5), (11105, 5)), ticks=3, upg=True),  # poh_achievementgallery_jewellerybox_2
    "ORNATE_JEWELLERY_BOX": dict(lvl=91, xp=2680, locs=(29156,), item=20628, row=6002, mats=((8784, 2), (1712, 8), (11980, 8)), ticks=6, upg=True),  # poh_achievementgallery_jewellerybox_3
    "BOSS_LAIR_DISPLAY": dict(lvl=87, xp=1483, locs=(29157,), item=20629, row=6003, mats=((2353, 4), (1775, 5), (8782, 10)), ticks=10),  # poh_achievementgallery_bosslair_blank
    "MOUNTED_EMBLEM": dict(lvl=80, xp=5300, locs=(29164,), item=20630, row=6004, mats=((8786, 1), (8784, 1), (24583, 1)), ticks=1),  # poh_achievementgallery_mounteddisplay_emblem
    "MOUNTED_COINS": dict(lvl=80, xp=800, locs=(29165,), item=20631, row=6005, mats=((8786, 1), (8784, 1), (995, 100000000)), ticks=10),  # poh_achievementgallery_mounteddisplay_coins
    "CAPE_HANGER": dict(lvl=80, xp=800, locs=(29166,), item=20632, row=6006, mats=((8786, 1), (8784, 1)), ticks=1),  # poh_achievementgallery_mounteddisplay_capestand
    "QUEST_LIST": dict(lvl=80, xp=310, locs=(29226,), item=20633, row=6007, mats=((970, 10), (8784, 1)), ticks=3),  # poh_achievementgallery_questlist
}

SPACES_ACHIEVEMENT_GALLERY = {
    "ACHIEVEMENT_ALTAR_SPACE": ((29140,),
        ("ANCIENT_ALTAR", "LUNAR_ALTAR", "DARK_ALTAR", "OCCULT_ALTAR_ANCIENT")),  # poh_achievement_hotspot_altar
    "ADVENTURE_LOG_SPACE": ((29141,),
        ("MAHOGANY_ADVENTURE_LOG", "GILDED_ADVENTURE_LOG", "MARBLE_ADVENTURE_LOG")),  # poh_achievement_hotspot_log
    "JEWELLERY_BOX": ((29142,),
        ("BASIC_JEWELLERY_BOX", "FANCY_JEWELLERY_BOX", "ORNATE_JEWELLERY_BOX")),  # poh_achievement_hotspot_jewellerybox
    "BOSS_LAIR_SPACE": ((29143,),
        ("BOSS_LAIR_DISPLAY",)),  # poh_achievement_hotspot_lair
    "DISPLAY_SPACE": ((29144,),
        ("MOUNTED_EMBLEM", "MOUNTED_COINS", "CAPE_HANGER")),  # poh_achievement_hotspot_display
    "QUEST_LIST_SPACE": ((29145,),
        ("QUEST_LIST",)),  # poh_achievement_hotspot_questlist
}
