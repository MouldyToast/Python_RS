"""Dungeon (Corridor / Junction / Stairs) room — furniture definitions & hotspot spaces."""

FURNITURE_DUNGEON = {
    "SPIKE_TRAP": dict(lvl=72, xp=223, locs=(13356,), item=8143, row=5855, mats=((995, 50000),), ticks=10),  # poh_spike_trap
    "MAN_TRAP": dict(lvl=76, xp=273, locs=(13357,), item=8144, row=5856, mats=((995, 75000),), ticks=10),  # poh_man_trap
    "TANGLE_VINE": dict(lvl=80, xp=316, locs=(13358,), item=8145, row=5857, mats=((995, 100000),), ticks=10),  # poh_vine_trap
    "MARBLE_TRAP": dict(lvl=84, xp=387, locs=(13359,), item=8146, row=5858, mats=((995, 150000),), ticks=10),  # poh_marble_trap
    "TELEPORT_TRAP": dict(lvl=88, xp=447, locs=(13360,), item=8147, row=5859, mats=((995, 200000),), ticks=10),  # poh_teleport_trap
    "SKELETON_GUARD": dict(lvl=70, xp=223, locs=(13366,), item=8131, row=5839, mats=((995, 50000),), ticks=10),  # poh_skeleton_guard
    "GUARD_DOG": dict(lvl=74, xp=273, locs=(13367,), item=8132, row=5840, mats=((995, 75000),), ticks=10),  # poh_guard_dog
    "HOBGOBLIN_GUARD": dict(lvl=78, xp=316, locs=(13368,), item=8133, row=5841, mats=((995, 100000),), ticks=10),  # poh_hobgoblin
    "BABY_RED_DRAGON": dict(lvl=82, xp=387, locs=(13372,), item=8134, row=5842, mats=((995, 150000),), ticks=10),  # poh_dragon
    "HUGE_SPIDER": dict(lvl=86, xp=447, locs=(13370,), item=8135, row=5843, mats=((995, 200000),), ticks=10),  # poh_spider
    "TROLL_GUARD": dict(lvl=90, xp=1000, locs=(13369,), item=8136, row=5844, mats=((995, 1000000),), ticks=10),  # poh_troll
    "HELLHOUND": dict(lvl=94, xp=2236, locs=(2715,), item=8137, row=5845, mats=((995, 5000000),), ticks=10),  # poh_hellhound
    "OAK_DOOR": dict(lvl=74, xp=600, locs=(13344, 13345), item=8122, row=5860, mats=((8778, 10),), ticks=10),  # poh_dungeon_door_oak
    "STEEL_PLATED_DOOR": dict(lvl=84, xp=800, locs=(13346, 13347), item=8123, row=5861, mats=((8778, 10), (2353, 10)), ticks=10),  # poh_dungeon_door_steel
    "MARBLE_DOOR": dict(lvl=94, xp=2000, locs=(13348, 13349), item=8124, row=5862, mats=((8786, 4),), ticks=1),  # poh_dungeon_door_marble
    "DECORATIVE_BLOOD": dict(lvl=72, xp=4, locs=(13312,), item=8125, row=5852, mats=((1763, 4),), ticks=1),  # poh_dungeon_bloodstain
    "DECORATIVE_PIPE": dict(lvl=83, xp=120, locs=(13311,), item=8126, row=5853, mats=((2353, 6),), ticks=2),  # poh_dungeon_pipe
    "HANGING_SKELETON": dict(lvl=94, xp=3, locs=(13310,), item=8127, row=5854, mats=((964, 2), (526, 6)), ticks=2),  # poh_dungeon_skeleton_decorative
    "CANDLES": dict(lvl=72, xp=243, locs=(13342,), item=8128, row=5846, mats=((8778, 4), (33, 4)), ticks=4),  # poh_dungeon_candle
    "TORCHES": dict(lvl=84, xp=244, locs=(13341,), item=8129, row=5847, mats=((8778, 4), (594, 4)), ticks=4),  # poh_dungeon_torch
    "SKULL_TORCHES": dict(lvl=94, xp=246, locs=(13343,), item=8130, row=5848, mats=((8778, 4), (594, 4), (964, 4)), ticks=4),  # poh_dungeon_skulltorch
}

SPACES_DUNGEON = {
    "TRAP_SPACE": ((15324,),
        ("SPIKE_TRAP", "MAN_TRAP", "TANGLE_VINE", "MARBLE_TRAP", "TELEPORT_TRAP")),  # poh_dungeon_2
    "TRAP_SPACE2": ((15325,),
        ("SPIKE_TRAP", "MAN_TRAP", "TANGLE_VINE", "MARBLE_TRAP", "TELEPORT_TRAP")),  # poh_dungeon_3
    "GUARD_SPACE1": ((15323,),
        ("SKELETON_GUARD", "GUARD_DOG", "HOBGOBLIN_GUARD", "BABY_RED_DRAGON", "HUGE_SPIDER", "TROLL_GUARD", "HELLHOUND")),  # poh_dungeon_1
    "GUARD_SPACE3": ((15337,),
        ("SKELETON_GUARD", "GUARD_DOG", "HOBGOBLIN_GUARD", "BABY_RED_DRAGON", "HUGE_SPIDER", "TROLL_GUARD", "HELLHOUND")),  # poh_dungeon_stairs_3
    "GUARD_SPACE4": ((15336,),
        ("SKELETON_GUARD", "GUARD_DOG", "HOBGOBLIN_GUARD", "BABY_RED_DRAGON", "HUGE_SPIDER", "TROLL_GUARD", "HELLHOUND")),  # poh_dungeon_stairs_2
    "DOOR_SPACE": ((15326, 15327),
        ("OAK_DOOR", "STEEL_PLATED_DOOR", "MARBLE_DOOR")),  # poh_dungeon_4l
    "DOOR_SPACE2": ((15328, 15329),
        ("OAK_DOOR", "STEEL_PLATED_DOOR", "MARBLE_DOOR")),  # poh_dungeon_5l
    "DECORATION_SPACE": ((15331,),
        ("DECORATIVE_BLOOD", "DECORATIVE_PIPE", "HANGING_SKELETON")),  # poh_dungeon_7
    "LIGHTING_SPACE": ((15330,),
        ("CANDLES", "TORCHES", "SKULL_TORCHES")),  # poh_dungeon_6
}
