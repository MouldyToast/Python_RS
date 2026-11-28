"""Skill Hall room — furniture definitions & hotspot spaces."""

FURNITURE_SKILL_HALL = {
    "OAK_STAIRCASE_DS": dict(lvl=27, xp=680, locs=(13498,), item=8249, row=5646, mats=((8778, 10), (2353, 4)), ticks=10),  # poh_stairs_oak_down
    "OAK_STAIRCASE": dict(lvl=27, xp=680, locs=(13497,), item=8249, row=5644, mats=((8778, 10), (2353, 4)), ticks=10),  # poh_stairs_oak
    "TEAK_STAIRCASE_DS": dict(lvl=48, xp=980, locs=(13500,), item=8252, row=5649, mats=((8780, 10), (2353, 4)), ticks=10),  # poh_stairs_teak_down
    "TEAK_STAIRCASE": dict(lvl=48, xp=980, locs=(13499,), item=8252, row=5647, mats=((8780, 10), (2353, 4)), ticks=10),  # poh_stairs_teak
    "SPIRAL_STAIRCASE_DS": dict(lvl=67, xp=1040, locs=(13503,), item=8258, row=5650, mats=((8780, 10), (3420, 7)), ticks=10),  # poh_spiralstairs_limestone
    "SPIRAL_STAIRCASE": dict(lvl=67, xp=1040, locs=(13503,), item=8258, row=5650, mats=((8780, 10), (3420, 7)), ticks=10),  # poh_spiralstairs_limestone
    "MARBLE_STAIRCASE_DS": dict(lvl=82, xp=3200, locs=(13502,), item=8255, row=5653, mats=((8782, 5), (8786, 5)), ticks=5),  # poh_stairs_marble_down
    "MARBLE_STAIRCASE": dict(lvl=82, xp=3200, locs=(13501,), item=8255, row=5651, mats=((8782, 5), (8786, 5)), ticks=5),  # poh_stairs_marble
    "MARBLE_SPIRAL_DS": dict(lvl=97, xp=4400, locs=(13505,), item=8259, row=5654, mats=((8780, 10), (8786, 7)), ticks=10),  # poh_spiralstairs_marble
    "MARBLE_SPIRAL": dict(lvl=97, xp=4400, locs=(13505,), item=8259, row=5654, mats=((8780, 10), (8786, 7)), ticks=10),  # poh_spiralstairs_marble
    "CW_ARMOUR_1": dict(lvl=28, xp=135, locs=(13494,), item=8273, row=5693, mats=((8778, 2), (4069, 1), (4072, 1), (4071, 1)), ticks=2),  # poh_trophy_castlewars_1
    "CW_ARMOUR_2": dict(lvl=28, xp=150, locs=(13495,), item=8274, row=5694, mats=((8778, 2), (4504, 1), (4507, 1), (4506, 1)), ticks=2),  # poh_trophy_castlewars_2
    "CW_ARMOUR_3": dict(lvl=28, xp=165, locs=(13496,), item=8275, row=5695, mats=((8778, 2), (4509, 1), (4512, 1), (4511, 1)), ticks=2),  # poh_trophy_castlewars_3
    "MITHRIL_ARMOUR": dict(lvl=28, xp=135, locs=(13491,), item=8270, row=5690, mats=((8778, 2), (1121, 1), (1085, 1), (1159, 1)), ticks=2, reqs=(('smithing', 68),)),  # poh_trophy_armour_mithril
    "ADAMANT_ARMOUR": dict(lvl=28, xp=150, locs=(13492,), item=8271, row=5691, mats=((8778, 2), (1123, 1), (1091, 1), (1161, 1)), ticks=2, reqs=(('smithing', 88),)),  # poh_trophy_armour_adamant
    "RUNITE_ARMOUR": dict(lvl=28, xp=165, locs=(13493,), item=8272, row=5692, mats=((8778, 2), (1127, 1), (1093, 1), (1163, 1)), ticks=2, reqs=(('smithing', 99),)),  # poh_trophy_armour_rune
    "CRAWLING_HAND": dict(lvl=38, xp=211, locs=(13481,), item=8260, row=5660, mats=((8780, 2), (7982, 1)), ticks=2, hidden=True),  # poh_trophy_crawlinghand
    "COCKATRICE_HEAD": dict(lvl=38, xp=224, locs=(13482,), item=8261, row=5663, mats=((8780, 2), (7983, 1)), ticks=2, hidden=True),  # poh_trophy_cockatrice
    "BASILISK_HEAD": dict(lvl=38, xp=243, locs=(13483,), item=8262, row=5666, mats=((8780, 2), (7984, 1)), ticks=2, hidden=True),  # poh_trophy_basilisk
    "KURASK_HEAD": dict(lvl=58, xp=357, locs=(13484,), item=8263, row=5669, mats=((8782, 2), (7985, 1)), ticks=2, hidden=True),  # poh_trophy_kurask
    "ABYSSAL_HEAD": dict(lvl=58, xp=389, locs=(13485,), item=8264, row=5671, mats=((8782, 2), (7986, 1)), ticks=2, hidden=True),  # poh_trophy_abyssal
    "KBD_HEADS": dict(lvl=78, xp=1103, locs=(13486,), item=8265, row=5673, mats=((8782, 2), (8784, 2), (7987, 1)), ticks=2, hidden=True),  # poh_trophy_kbd
    "KQ_HEAD": dict(lvl=78, xp=1103, locs=(13487,), item=8266, row=5674, mats=((8782, 2), (8784, 2), (7988, 1)), ticks=2, hidden=True),  # poh_trophy_kalphitequeen
    "VORKATH_HEAD": dict(lvl=82, xp=1103, locs=(31977,), item=21912, row=5675, mats=((8782, 2), (21909, 1), (8784, 2)), ticks=2, hidden=True),  # poh_trophy_vorkath
    "MOUNTED_BASS": dict(lvl=36, xp=151, locs=(13488,), item=8267, row=5682, mats=((8778, 2), (7990, 1)), ticks=2, hidden=True),  # poh_trophy_bass
    "MOUNTED_SWORDFISH": dict(lvl=56, xp=230, locs=(13489,), item=8268, row=5685, mats=((8780, 2), (7992, 1)), ticks=2, hidden=True),  # poh_trophy_swordfish
    "MOUNTED_SHARK": dict(lvl=76, xp=350, locs=(13490,), item=8269, row=5687, mats=((8782, 2), (7994, 1)), ticks=2, hidden=True),  # poh_trophy_shark
    "RUNE_CASE_1": dict(lvl=41, xp=190, locs=(13507,), item=8276, row=5696, mats=((8780, 2), (1775, 2), (556, 1), (555, 1), (557, 1), (554, 1)), ticks=2, reqs=(('runecraft', 14),)),  # poh_trophy_runecrafting_1
    "RUNE_CASE_2": dict(lvl=41, xp=212, locs=(13508,), item=8277, row=5697, mats=((8780, 2), (1775, 2), (559, 1), (564, 1), (562, 1), (561, 1)), ticks=2, reqs=(('runecraft', 44),)),  # poh_trophy_runecrafting_2
    "RUNE_CASE_3": dict(lvl=41, xp=212, locs=(13509,), item=8278, row=5698, mats=((8780, 2), (1775, 2), (563, 1), (565, 1), (566, 1), (560, 1)), ticks=2, reqs=(('runecraft', 90),)),  # poh_trophy_runecrafting_3
}

SPACES_SKILL_HALL = {
    "CW_ARMOUR_SPACE": ((15385,),
        ("CW_ARMOUR_1", "CW_ARMOUR_2", "CW_ARMOUR_3")),  # poh_hall1_6
    "ARMOUR_SPACE": ((15384,),
        ("MITHRIL_ARMOUR", "ADAMANT_ARMOUR", "RUNITE_ARMOUR")),  # poh_hall1_5
    "HEAD_TROPHY_SPACE": ((15382,),
        ("CRAWLING_HAND", "COCKATRICE_HEAD", "BASILISK_HEAD", "KURASK_HEAD", "ABYSSAL_HEAD", "KBD_HEADS", "KQ_HEAD", "VORKATH_HEAD")),  # poh_hall1_2
    "FISHING_TROPHY_SPACE": ((15383,),
        ("MOUNTED_BASS", "MOUNTED_SWORDFISH", "MOUNTED_SHARK")),  # poh_hall1_4
    "SKILL_RUG_SPACE": ((15377, 15378, 15379),
        ("RUG", "OPULENT_RUG")),  # poh_hall1_1_middle
    "RUNE_CASE_SPACE": ((15386,),
        ("RUNE_CASE_1", "RUNE_CASE_2", "RUNE_CASE_3")),  # poh_hall1_7
    "SKILL_HALL_STAIRCASE": ((15380,),
        ("OAK_STAIRCASE", "TEAK_STAIRCASE", "SPIRAL_STAIRCASE", "MARBLE_STAIRCASE", "MARBLE_SPIRAL")),  # poh_hall1_1_stairs_up
    "SKILL_HALL_STAIRCASE_DS": ((15381,),
        ("OAK_STAIRCASE_DS", "TEAK_STAIRCASE_DS", "SPIRAL_STAIRCASE_DS", "MARBLE_STAIRCASE_DS", "MARBLE_SPIRAL_DS")),  # poh_hall1_1_stairs_top
}
