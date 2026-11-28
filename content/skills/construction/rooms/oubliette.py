"""Oubliette room — furniture definitions & hotspot spaces."""

FURNITURE_OUBLIETTE = {
    "SPIKES": dict(lvl=65, xp=623, locs=(13334, 13334), item=8302, row=5830, mats=((2353, 20), (995, 50000)), ticks=10),  # poh_oubliette_spikes
    "TENTACLE_POOL": dict(lvl=71, xp=326, locs=(13331, 13331), item=8303, row=5831, mats=((1929, 20), (995, 100000)), ticks=10),  # poh_oubliette_pool
    "FLAME_PIT": dict(lvl=77, xp=357, locs=(13337, 13337), item=8304, row=5832, mats=((590, 20), (995, 125000)), ticks=10),  # poh_oubliette_fire
    "ROCNAR": dict(lvl=83, xp=387, locs=(13373,), item=8305, row=5833, mats=((995, 150000),), ticks=10),  # poh_oub_monster1
    "OAK_CAGE": dict(lvl=65, xp=640, locs=(13313, 13313), item=8297, row=5834, mats=((8778, 10), (2353, 2)), ticks=10),  # poh_cage_dungeon_oak
    "OAK_AND_STEEL_CAGE": dict(lvl=70, xp=800, locs=(13316, 13316), item=8298, row=5835, mats=((8778, 10), (2353, 10)), ticks=10),  # poh_cage_dungeon_oak_steel
    "STEEL_CAGE": dict(lvl=75, xp=400, locs=(13319, 13319), item=8299, row=5836, mats=((2353, 20),), ticks=6),  # poh_cage_dungeon_steel
    "SPIKED_CAGE": dict(lvl=80, xp=500, locs=(13322, 13322), item=8300, row=5837, mats=((2353, 25),), ticks=8),  # poh_cage_dungeon_steel_spikes
    "BONE_CAGE": dict(lvl=85, xp=603, locs=(13325, 13325), item=8301, row=5838, mats=((8778, 10), (526, 10)), ticks=10),  # poh_cage_dungeon_bones
    "OAK_LADDER": dict(lvl=68, xp=300, locs=(13328,), item=8306, row=5849, mats=((8778, 5),), ticks=5),  # poh_dungeon_ladder_oak
    "TEAK_LADDER": dict(lvl=78, xp=450, locs=(13329,), item=8307, row=5850, mats=((8780, 5),), ticks=5),  # poh_dungeon_ladder_teak
    "MAHOGANY_LADDER": dict(lvl=88, xp=700, locs=(13330,), item=8308, row=5851, mats=((8782, 5),), ticks=5),  # poh_dungeon_ladder_mag
}

SPACES_OUBLIETTE = {
    "GUARD_SPACE2": ((15354,),
        ("SKELETON_GUARD", "GUARD_DOG", "HOBGOBLIN_GUARD", "BABY_RED_DRAGON", "HUGE_SPIDER", "TROLL_GUARD", "HELLHOUND")),  # poh_oubliette_3
    "LIGHTING_SPACE2": ((15355,),
        ("CANDLES", "TORCHES", "SKULL_TORCHES")),  # poh_oubliette_4
    "FLOOR_SPACE": ((15350, 15351),
        ("SPIKES", "TENTACLE_POOL", "FLAME_PIT")),  # poh_oubliette_1_type8
    "FLOOR_SPACE_MID": ((15347,),
        ("ROCNAR",)),  # poh_oubliette_1
    "PRISON_SPACE": ((15352, 15353),
        ("OAK_CAGE", "OAK_AND_STEEL_CAGE", "STEEL_CAGE", "SPIKED_CAGE", "BONE_CAGE")),  # poh_oubliette_2_front
    "LADDER": ((15356,),
        ("OAK_LADDER", "TEAK_LADDER", "MAHOGANY_LADDER")),  # poh_oubliette_5
}
