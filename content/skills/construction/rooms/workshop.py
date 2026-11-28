"""Workshop room — furniture definitions & hotspot spaces."""

FURNITURE_WORKSHOP = {
    "WOODEN_WORKBENCH": dict(lvl=17, xp=143, locs=(6791,), item=8375, row=5749, mats=((960, 5),), nails=5, ticks=1),  # poh_workbench_1
    "OAK_WORKBENCH": dict(lvl=32, xp=300, locs=(6792,), item=8376, row=5750, mats=((8778, 5),), ticks=5),  # poh_workbench_2
    "STEEL_FRAMED_BENCH": dict(lvl=46, xp=440, locs=(6793,), item=8377, row=5751, mats=((8778, 6), (2353, 4)), ticks=6),  # poh_workbench_3
    "BENCH_WITH_VICE": dict(lvl=62, xp=140, locs=(6794,), item=8378, row=5752, mats=((8778, 2), (2353, 1)), ticks=2, upg=True),  # poh_workbench_4
    "BENCH_WITH_LATHE": dict(lvl=77, xp=140, locs=(6795,), item=8379, row=5753, mats=((8778, 2), (2353, 1)), ticks=2, upg=True),  # poh_workbench_5
    "PLUMING_STAND": dict(lvl=16, xp=120, locs=(6803,), item=8392, row=5766, mats=((8778, 2),), ticks=2),  # poh_heraldry_bench_1
    "SHIELD_EASEL": dict(lvl=41, xp=240, locs=(6804,), item=8393, row=5767, mats=((8778, 4),), ticks=4),  # poh_heraldry_bench_2
    "BANNER_EASEL": dict(lvl=66, xp=510, locs=(6805,), item=8394, row=5768, mats=((8778, 8), (8790, 2)), ticks=8),  # poh_heraldry_bench_3
    "REPAIR_BENCH": dict(lvl=15, xp=120, locs=(6800,), item=8389, row=5763, mats=((8778, 2),), ticks=2),  # poh_repair_bench_1
    "WHETSTONE": dict(lvl=35, xp=260, locs=(6801,), item=8390, row=5764, mats=((8778, 4), (3420, 1)), ticks=4),  # poh_repair_bench_2
    "ARMOUR_STAND": dict(lvl=55, xp=500, locs=(6802,), item=8391, row=5765, mats=((8778, 8), (3420, 1)), ticks=8),  # poh_repair_bench_3
    "TOOL_STORE_1": dict(lvl=15, xp=120, locs=(6786,), item=8384, row=5758, mats=((8778, 2),), ticks=2, upg=True),  # poh_tool_store_1
    "TOOL_STORE_2": dict(lvl=25, xp=120, locs=(6787,), item=8385, row=5759, mats=((8778, 2),), ticks=2, upg=True),  # poh_tool_store_2
    "TOOL_STORE_3": dict(lvl=35, xp=120, locs=(6788,), item=8386, row=5760, mats=((8778, 2),), ticks=2, upg=True),  # poh_tool_store_3
    "TOOL_STORE_4": dict(lvl=44, xp=120, locs=(6789,), item=8387, row=5761, mats=((8778, 2),), ticks=2, upg=True),  # poh_tool_store_4
    "TOOL_STORE_5": dict(lvl=55, xp=120, locs=(6790,), item=8388, row=5762, mats=((8778, 2),), ticks=2, upg=True),  # poh_tool_store_5
    "CRAFTING_TABLE_1": dict(lvl=16, xp=240, locs=(6796,), item=8380, row=5754, mats=((8778, 4),), ticks=4, upg=True),  # poh_crafting_table_1
    "CRAFTING_TABLE_2": dict(lvl=25, xp=1, locs=(6797,), item=8381, row=5755, mats=((1775, 1),), ticks=1, upg=True),  # poh_crafting_table_2
    "CRAFTING_TABLE_3": dict(lvl=34, xp=2, locs=(6798,), item=8382, row=5756, mats=((1775, 2),), ticks=1, upg=True),  # poh_crafting_table_3
    "CRAFTING_TABLE_4": dict(lvl=42, xp=120, locs=(6799,), item=8383, row=5757, mats=((8778, 2),), ticks=2, upg=True),  # poh_crafting_table_4
}

SPACES_WORKSHOP = {
    "WORKBENCH_SPACE": ((15439,),
        ("WOODEN_WORKBENCH", "OAK_WORKBENCH", "STEEL_FRAMED_BENCH", "BENCH_WITH_VICE", "BENCH_WITH_LATHE")),  # poh_workshop_1
    "HERALDRY_SPACE": ((15450,),
        ("PLUMING_STAND", "SHIELD_EASEL", "BANNER_EASEL")),  # poh_workshop_5
    "REPAIR_SPACE": ((15448,),
        ("REPAIR_BENCH", "WHETSTONE", "ARMOUR_STAND")),  # poh_workshop_4
    "TOOL_SPACE1": ((15444,),
        ("TOOL_STORE_1", "TOOL_STORE_2", "TOOL_STORE_3", "TOOL_STORE_4", "TOOL_STORE_5")),  # poh_workshop_3b
    "TOOL_SPACE2": ((15446,),
        ("TOOL_STORE_1", "TOOL_STORE_2", "TOOL_STORE_3", "TOOL_STORE_4", "TOOL_STORE_5")),  # poh_workshop_3d
    "TOOL_SPACE3": ((15443,),
        ("TOOL_STORE_1", "TOOL_STORE_2", "TOOL_STORE_3", "TOOL_STORE_4", "TOOL_STORE_5")),  # poh_workshop_3a
    "TOOL_SPACE4": ((15445,),
        ("TOOL_STORE_1", "TOOL_STORE_2", "TOOL_STORE_3", "TOOL_STORE_4", "TOOL_STORE_5")),  # poh_workshop_3c
    "TOOL_SPACE5": ((15447,),
        ("TOOL_STORE_1", "TOOL_STORE_2", "TOOL_STORE_3", "TOOL_STORE_4", "TOOL_STORE_5")),  # poh_workshop_3e
    "CLOCKMAKING_SPACE": ((15441,),
        ("CRAFTING_TABLE_1", "CRAFTING_TABLE_2", "CRAFTING_TABLE_3", "CRAFTING_TABLE_4")),  # poh_workshop_2
}
