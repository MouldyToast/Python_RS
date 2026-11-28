"""Quest Hall room — furniture definitions & hotspot spaces."""

FURNITURE_QUEST_HALL = {
    "ANTI_DRAGON_SHIELD": dict(lvl=47, xp=280, locs=(13522,), item=8282, row=5708, mats=((8780, 3), (1540, 1)), ticks=3),  # poh_trophy_antidragonbreath
    "AMULET_OF_GLORY": dict(lvl=47, xp=290, locs=(13523,), item=8283, row=5709, mats=((8780, 3), (1704, 1)), ticks=3),  # poh_trophy_amuletofglory
    "CAPE_OF_LEGENDS": dict(lvl=47, xp=300, locs=(13524,), item=8284, row=5710, mats=((8780, 3), (1052, 1)), ticks=3),  # poh_trophy_legendscape
    "MYTHICAL_CAPE": dict(lvl=47, xp=370, locs=(31986,), item=21913, row=5711, mats=((8780, 3), (22114, 1)), ticks=3),  # poh_trophy_mythical_cape
    "SMALL_MAP": dict(lvl=38, xp=211, locs=(13525,), item=8294, row=5715, mats=((8780, 2), (8004, 1)), ticks=2),  # poh_map_1
    "MEDIUM_MAP": dict(lvl=58, xp=451, locs=(13526,), item=8295, row=5716, mats=((8782, 3), (8005, 1)), ticks=3),  # poh_map_2
    "LARGE_MAP": dict(lvl=78, xp=591, locs=(13527,), item=8296, row=5717, mats=((8782, 4), (8006, 1)), ticks=4),  # poh_map_3
    "KING_ARTHUR": dict(lvl=35, xp=211, locs=(13510,), item=8285, row=5699, mats=((8780, 2), (7995, 1)), ticks=2),  # poh_portrait_1
    "ELENA": dict(lvl=35, xp=211, locs=(13511,), item=8286, row=5700, mats=((8780, 2), (7996, 1)), ticks=2),  # poh_portrait_2
    "GIANT_DWARF": dict(lvl=35, xp=211, locs=(13512,), item=8287, row=5701, mats=((8780, 2), (7997, 1)), ticks=2),  # poh_portrait_3
    "MISCELLANIANS": dict(lvl=55, xp=311, locs=(13513,), item=8288, row=5702, mats=((8782, 2), (7998, 1)), ticks=2),  # poh_portrait_4
    "LUMBRIDGE": dict(lvl=44, xp=314, locs=(13517,), item=8289, row=5703, mats=((8780, 3), (8002, 1)), ticks=3),  # poh_landscape_1
    "THE_DESERT": dict(lvl=44, xp=314, locs=(13514,), item=8290, row=5704, mats=((8780, 3), (7999, 1)), ticks=3),  # poh_landscape_2
    "MORYTANIA": dict(lvl=44, xp=314, locs=(13518,), item=8291, row=5705, mats=((8780, 3), (8003, 1)), ticks=3),  # poh_landscape_3
    "KARAMJA": dict(lvl=65, xp=464, locs=(13516,), item=8292, row=5706, mats=((8782, 3), (8001, 1)), ticks=3),  # poh_landscape_4
    "ISAFDAR": dict(lvl=65, xp=464, locs=(13515,), item=8293, row=5707, mats=((8782, 3), (8000, 1)), ticks=3),  # poh_landscape_5
    "SILVERLIGHT": dict(lvl=42, xp=187, locs=(13519,), item=8279, row=5712, mats=((8780, 2), (2402, 1)), ticks=2),  # poh_trophy_silverlight
    "EXCALIBUR": dict(lvl=42, xp=194, locs=(13521,), item=8280, row=5713, mats=((8780, 2), (35, 1)), ticks=2),  # poh_trophy_excalibur
    "DARKLIGHT": dict(lvl=42, xp=202, locs=(13520,), item=8281, row=5714, mats=((8780, 2), (6746, 1)), ticks=2),  # poh_trophy_darklight
}

SPACES_QUEST_HALL = {
    "GUILD_TROPHY_SPACE": ((15394,),
        ("ANTI_DRAGON_SHIELD", "AMULET_OF_GLORY", "CAPE_OF_LEGENDS", "MYTHICAL_CAPE")),  # poh_hall2_4
    "MAP_SPACE": ((15396,),
        ("SMALL_MAP", "MEDIUM_MAP", "LARGE_MAP")),  # poh_hall2_6
    "PORTRAIT_SPACE": ((15392,),
        ("KING_ARTHUR", "ELENA", "GIANT_DWARF", "MISCELLANIANS")),  # poh_hall2_2
    "LANDSCAPE_SPACE": ((15393,),
        ("LUMBRIDGE", "THE_DESERT", "MORYTANIA", "KARAMJA", "ISAFDAR")),  # poh_hall2_3
    "SWORD_SPACE": ((15395,),
        ("SILVERLIGHT", "EXCALIBUR", "DARKLIGHT")),  # poh_hall2_5
    "QUEST_RUG_SPACE": ((15387, 15388, -1),
        ("RUG", "OPULENT_RUG")),  # poh_hall2_1_middle
    "QUEST_BOOKCASE_SPACE": ((15397,),
        ("WOODEN_BOOKCASE", "OAK_BOOKCASE", "MAHOGANY_BOOKCASE")),  # poh_hall2_7
    "QUEST_HALL_STAIRCASE": ((15390,),
        ("OAK_STAIRCASE", "TEAK_STAIRCASE", "SPIRAL_STAIRCASE", "MARBLE_STAIRCASE", "MARBLE_SPIRAL")),  # poh_hall2_1_stairs_up
    "QUEST_HALL_STAIRCASE_DS": ((15391,),
        ("OAK_STAIRCASE_DS", "TEAK_STAIRCASE_DS", "SPIRAL_STAIRCASE_DS", "MARBLE_STAIRCASE_DS", "MARBLE_SPIRAL_DS")),  # poh_hall2_1_stairs_top
}
