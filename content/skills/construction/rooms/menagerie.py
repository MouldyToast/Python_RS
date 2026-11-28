"""Menagerie room — furniture definitions & hotspot spaces."""

FURNITURE_MENAGERIE = {
    "OAK_SCRATCHING_POST": dict(lvl=39, xp=124, locs=(26858,), item=12715, row=5955, mats=((8778, 2), (954, 1)), ticks=2),  # poh_menagerie_scratchingpost_1
    "TEAK_SCRATCHING_POST": dict(lvl=49, xp=204, locs=(26859,), item=12716, row=5956, mats=((8780, 2), (954, 1), (3420, 1)), ticks=2),  # poh_menagerie_scratchingpost_2
    "MAHOGANY_SCRATCHING_POST": dict(lvl=59, xp=304, locs=(26860,), item=12717, row=5957, mats=((8782, 2), (954, 1), (3420, 1)), ticks=2),  # poh_menagerie_scratchingpost_3
    "OAK_FEEDER": dict(lvl=37, xp=182, locs=(26870,), item=12722, row=5962, mats=((8778, 3), (1927, 1)), ticks=3),  # poh_menagerie_petfeeder_1
    "TEAK_FEEDER": dict(lvl=48, xp=272, locs=(26871,), item=12723, row=5963, mats=((8780, 3), (1927, 1)), ticks=3),  # poh_menagerie_petfeeder_2
    "MAHOGANY_FEEDER": dict(lvl=59, xp=862, locs=(26872,), item=12724, row=5964, mats=((8782, 4), (1927, 1), (8784, 1)), ticks=4),  # poh_menagerie_petfeeder_3
    "OAK_HOUSE": dict(lvl=37, xp=240, locs=(26297,), item=12704, row=5949, mats=((8778, 4),), ticks=4, upg=True),  # poh_menagerie_pethouse_1
    "TEAK_HOUSE": dict(lvl=48, xp=360, locs=(26298,), item=12705, row=5950, mats=((8780, 4),), ticks=4, upg=True),  # poh_menagerie_pethouse_2
    "MAHOGANY_HOUSE": dict(lvl=59, xp=560, locs=(26299,), item=12706, row=5951, mats=((8782, 4),), ticks=4, upg=True),  # poh_menagerie_pethouse_3
    "CONSECRATED_HOUSE": dict(lvl=70, xp=1560, locs=(26830,), item=12707, row=5952, mats=((8782, 4), (8788, 1)), ticks=4, upg=True),  # poh_menagerie_pethouse_4
    "DESECRATED_HOUSE": dict(lvl=81, xp=160, locs=(26831,), item=12708, row=5953, mats=((8782, 1), (3420, 1)), ticks=1, upg=True),  # poh_menagerie_pethouse_5
    "NATURE_HOUSE": dict(lvl=92, xp=158, locs=(26832,), item=12709, row=5954, mats=((8782, 1), (1929, 2), (6034, 3)), ticks=1, upg=True),  # poh_menagerie_pethouse_6
    "GRASSLAND_HABITAT": dict(lvl=37, xp=37, locs=(26834, 26840, 26846, 26852), item=12710, row=5965, mats=((8417, 1), (6032, 2)), ticks=1, water=True),  # poh_menagerie_habitat_1
    "FOREST_HABITAT": dict(lvl=47, xp=51, locs=(26835, 26841, 26847, 26853), item=12711, row=5966, mats=((8419, 1), (6032, 3)), ticks=1, water=True),  # poh_menagerie_habitat_2
    "DESERT_HABITAT": dict(lvl=57, xp=34, locs=(26836, 26842, 26848, 26854), item=12712, row=5967, mats=((8431, 1), (1783, 5)), ticks=2, water=True),  # poh_menagerie_habitat_3
    "POLAR_HABITAT": dict(lvl=67, xp=271, locs=(26837, 26843, 26849, 26855), item=12713, row=5968, mats=((8778, 3), (555, 2000), (6696, 5)), ticks=3),  # poh_menagerie_habitat_4
    "VOLCANIC_HABITAT": dict(lvl=77, xp=46, locs=(26838, 26844, 26850, 26856), item=12714, row=5969, mats=((6983, 5), (4699, 100)), ticks=10),  # poh_menagerie_habitat_5
    "SIMPLE_ARENA": dict(lvl=63, xp=139, locs=(26862, 26865), item=12718, row=5958, mats=((8778, 2), (8790, 1), (954, 1)), ticks=2),  # poh_menagerie_combatring_1
    "ADVANCED_ARENA": dict(lvl=73, xp=199, locs=(26863, 26865), item=12719, row=5959, mats=((8780, 2), (8790, 1), (954, 1)), ticks=2),  # poh_menagerie_combatring_2
    "GLORIOUS_ARENA": dict(lvl=83, xp=299, locs=(26864, 26865), item=12720, row=5960, mats=((8782, 2), (8790, 1), (954, 1)), ticks=2),  # poh_menagerie_combatring_3
    "PET_LIST": dict(lvl=38, xp=198, locs=(26868,), item=12721, row=5961, mats=((8778, 3), (8790, 1), (970, 1)), ticks=3),  # poh_menagerie_petlist_1
}

SPACES_MENAGERIE = {
    "SCRATCHING_POST_SPACE": ((26857,),
        ("OAK_SCRATCHING_POST", "TEAK_SCRATCHING_POST", "MAHOGANY_SCRATCHING_POST")),  # poh_menagerie_scratchingpost_hotspot
    "PET_FEEDER_SPACE": ((26869,),
        ("OAK_FEEDER", "TEAK_FEEDER", "MAHOGANY_FEEDER")),  # poh_menagerie_petfeeder_hotspot
    "PET_HOUSE_SPACE": ((26296,),
        ("OAK_HOUSE", "TEAK_HOUSE", "MAHOGANY_HOUSE", "CONSECRATED_HOUSE", "DESECRATED_HOUSE", "NATURE_HOUSE")),  # poh_menagerie_pethouse_hotspot
    "HABITAT_SPACE": ((26833, 26839, 26845, 26851),
        ("GRASSLAND_HABITAT", "FOREST_HABITAT", "DESERT_HABITAT", "POLAR_HABITAT", "VOLCANIC_HABITAT")),  # poh_menagerie_habitat_feature
    "ARENA_SPACE": ((26861, 26866),
        ("SIMPLE_ARENA", "ADVANCED_ARENA", "GLORIOUS_ARENA")),  # poh_menagerie_combatring_hotspot
    "PET_LIST_SPACE": ((26867,),
        ("PET_LIST",)),  # poh_menagerie_petlist_hotspot
}
