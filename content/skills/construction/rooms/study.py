"""Study room — furniture definitions & hotspot spaces."""

FURNITURE_STUDY = {
    "GLOBE": dict(lvl=41, xp=180, locs=(13649,), item=8341, row=5777, mats=((8778, 3),), ticks=3),  # poh_globe_1
    "ORNAMENTAL_GLOBE": dict(lvl=50, xp=270, locs=(13650,), item=8342, row=5778, mats=((8780, 3),), ticks=3),  # poh_globe_2
    "LUNAR_GLOBE": dict(lvl=59, xp=570, locs=(13651,), item=8343, row=5779, mats=((8780, 3), (8784, 1)), ticks=3),  # poh_globe_3
    "CELESTIAL_GLOBE": dict(lvl=68, xp=570, locs=(13652,), item=8344, row=5780, mats=((8780, 3), (8784, 1)), ticks=3),  # poh_globe_4
    "ARMILLARY_SPHERE": dict(lvl=77, xp=960, locs=(13653,), item=8345, row=5781, mats=((8782, 2), (8784, 2), (2353, 4)), ticks=2),  # poh_globe_5
    "SMALL_ORRERY": dict(lvl=86, xp=1320, locs=(13654,), item=8346, row=5782, mats=((8782, 3), (8784, 3)), ticks=3),  # poh_globe_6
    "LARGE_ORRERY": dict(lvl=95, xp=1420, locs=(13655,), item=8347, row=5783, mats=((8782, 3), (8784, 5)), ticks=3),  # poh_globe_7
    "OAK_LECTERN": dict(lvl=40, xp=60, locs=(13642,), item=8334, row=5769, mats=((8778, 1),), ticks=1),  # poh_lectern_1
    "EAGLE_LECTERN": dict(lvl=47, xp=120, locs=(13643,), item=8335, row=5770, mats=((8778, 2),), ticks=2),  # poh_lectern_2
    "DEMON_LECTERN": dict(lvl=47, xp=120, locs=(13644,), item=8336, row=5771, mats=((8778, 2),), ticks=2),  # poh_lectern_3
    "TEAK_EAGLE_LECTERN": dict(lvl=57, xp=180, locs=(13645,), item=8337, row=5772, mats=((8780, 2),), ticks=2),  # poh_lectern_4
    "TEAK_DEMON_LECTERN": dict(lvl=57, xp=180, locs=(13646,), item=8338, row=5773, mats=((8780, 2),), ticks=2),  # poh_lectern_5
    "MAHOGANY_EAGLE_LECTERN": dict(lvl=67, xp=580, locs=(13647,), item=8339, row=5774, mats=((8782, 2), (8784, 1)), ticks=2),  # poh_lectern_6
    "MAHOGANY_DEMON_LECTERN": dict(lvl=67, xp=580, locs=(13648,), item=8340, row=5775, mats=((8782, 2), (8784, 1)), ticks=2),  # poh_lectern_7
    "CRYSTAL_BALL": dict(lvl=42, xp=280, locs=(13659,), item=8351, row=5784, mats=((8780, 3), (567, 1)), ticks=3),  # poh_crystalball_1
    "ELEMENTAL_SPHERE": dict(lvl=54, xp=580, locs=(13660,), item=8352, row=5785, mats=((8780, 3), (567, 1), (8784, 1)), ticks=3),  # poh_crystalball_2
    "CRYSTAL_OF_POWER": dict(lvl=66, xp=890, locs=(13661,), item=8353, row=5786, mats=((8782, 2), (567, 1), (8784, 2)), ticks=2),  # poh_crystalball_3
    "WOODEN_TELESCOPE": dict(lvl=44, xp=121, locs=(13656,), item=8348, row=5791, mats=((8778, 2), (1775, 1)), ticks=2),  # poh_telescope_1
    "TEAK_TELESCOPE": dict(lvl=64, xp=181, locs=(13657,), item=8349, row=5792, mats=((8780, 2), (1775, 1)), ticks=2),  # poh_telescope_2
    "MAHOGANY_TELESCOPE": dict(lvl=84, xp=281, locs=(13658,), item=8350, row=5793, mats=((8782, 2), (1775, 1)), ticks=2),  # poh_telescope_3
    "ALCHEMICAL_CHART": dict(lvl=43, xp=30, locs=(13662,), item=8354, row=5787, mats=((8790, 2),), ticks=1),  # poh_wallchart_1
    "ASTRONOMICAL_CHART": dict(lvl=63, xp=45, locs=(13663,), item=8355, row=5788, mats=((8790, 3),), ticks=1),  # poh_wallchart_2
    "INFERNAL_CHART": dict(lvl=83, xp=60, locs=(13664,), item=8356, row=5789, mats=((8790, 4),), ticks=1),  # poh_wallchart_3
}

SPACES_STUDY = {
    "GLOBE_SPACE": ((15421,),
        ("GLOBE", "ORNAMENTAL_GLOBE", "LUNAR_GLOBE", "CELESTIAL_GLOBE", "ARMILLARY_SPHERE", "SMALL_ORRERY", "LARGE_ORRERY")),  # poh_study_2
    "LECTERN_SPACE": ((15420,),
        ("OAK_LECTERN", "EAGLE_LECTERN", "DEMON_LECTERN", "TEAK_EAGLE_LECTERN", "TEAK_DEMON_LECTERN", "MAHOGANY_EAGLE_LECTERN", "MAHOGANY_DEMON_LECTERN")),  # poh_study_1
    "CRYSTAL_BALL_SPACE": ((15422,),
        ("CRYSTAL_BALL", "ELEMENTAL_SPHERE", "CRYSTAL_OF_POWER")),  # poh_study_4
    "TELESCOPE_SPACE": ((15424,),
        ("WOODEN_TELESCOPE", "TEAK_TELESCOPE", "MAHOGANY_TELESCOPE")),  # poh_study_6
    "WALL_CHART_SPACE": ((15423,),
        ("ALCHEMICAL_CHART", "ASTRONOMICAL_CHART", "INFERNAL_CHART")),  # poh_study_5
    "STUDY_BOOKCASE_SPACE": ((15425,),
        ("WOODEN_BOOKCASE", "OAK_BOOKCASE", "MAHOGANY_BOOKCASE")),  # poh_study_7
}
