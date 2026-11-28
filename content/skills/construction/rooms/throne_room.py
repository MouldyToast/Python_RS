"""Throne Room room — furniture definitions & hotspot spaces."""

FURNITURE_THRONE_ROOM = {
    "OAK_THRONE": dict(lvl=60, xp=800, locs=(13665,), item=8357, row=5808, mats=((8778, 5), (8786, 1)), ticks=5),  # poh_throne_1
    "TEAK_THRONE": dict(lvl=67, xp=1450, locs=(13666,), item=8358, row=5809, mats=((8780, 5), (8786, 2)), ticks=5),  # poh_throne_2
    "MAHOGANY_THRONE": dict(lvl=74, xp=2200, locs=(13667,), item=8359, row=5810, mats=((8782, 5), (8786, 3)), ticks=5),  # poh_throne_3
    "GILDED_THRONE": dict(lvl=81, xp=1700, locs=(13668,), item=8360, row=5811, mats=((8782, 5), (8786, 2), (8784, 3)), ticks=5),  # poh_throne_4
    "SKELETON_THRONE": dict(lvl=88, xp=7003, locs=(13669,), item=8361, row=5812, mats=((8788, 5), (8786, 4), (526, 5), (964, 2)), ticks=5),  # poh_throne_5
    "CRYSTAL_THRONE": dict(lvl=95, xp=15000, locs=(13670,), item=8362, row=5813, mats=((8788, 15),), ticks=5),  # poh_throne_6
    "DEMONIC_THRONE": dict(lvl=99, xp=25000, locs=(13671,), item=8363, row=5814, mats=((8788, 25),), ticks=8),  # poh_throne_7
    "ROUND_SHIELD": dict(lvl=66, xp=120, locs=(13737,), item=8105, row=5820, mats=((8778, 2),), ticks=2),  # poh_wall_crest_4
    "SQUARE_SHIELD": dict(lvl=76, xp=360, locs=(13769,), item=8106, row=5821, mats=((8780, 4),), ticks=4),  # poh_wall_crest_5
    "KITE_SHIELD": dict(lvl=86, xp=420, locs=(13753,), item=8107, row=5822, mats=((8782, 3),), ticks=3),  # poh_wall_crest_6
    "FLOOR_DECORATION": dict(lvl=61, xp=700, locs=(13686,), item=8370, row=5815, mats=((8782, 5),), ticks=5),  # poh_throne_room_cage_1
    "THRONE_STEEL_CAGE": dict(lvl=68, xp=1100, locs=(13681,), item=8371, row=5816, mats=((8782, 5), (2353, 20)), ticks=5),  # poh_throne_room_cage_2
    "LESSER_MAGIC_CAGE": dict(lvl=82, xp=2700, locs=(13682,), item=8373, row=5818, mats=((8782, 5), (8788, 2)), ticks=5),  # poh_throne_room_cage_4
    "GREATER_MAGIC_CAGE": dict(lvl=89, xp=4700, locs=(13683,), item=8374, row=5819, mats=((8782, 5), (8788, 4)), ticks=5),  # poh_throne_room_cage_5
    "OAK_LEVER": dict(lvl=78, xp=300, locs=(13672,), item=8365, row=5825, mats=((8780, 5),), ticks=5),  # poh_lever_teak
    "TEAK_LEVER": dict(lvl=68, xp=450, locs=(13674,), item=8364, row=5824, mats=((8778, 5),), ticks=5),  # poh_lever_oak
    "MAHOGANY_LEVER": dict(lvl=88, xp=700, locs=(13673,), item=8366, row=5826, mats=((8782, 5),), ticks=5),  # poh_lever_mag
    "OAK_TRAPDOOR": dict(lvl=68, xp=300, locs=(13675,), item=8367, row=5827, mats=((8778, 5),), ticks=5),  # poh_trapdoor_oak
    "TEAK_TRAPDOOR": dict(lvl=78, xp=450, locs=(13676,), item=8368, row=5828, mats=((8780, 5),), ticks=5),  # poh_trapdoor_teak
    "MAHOGANY_TRAPDOOR": dict(lvl=88, xp=700, locs=(13677,), item=8369, row=5829, mats=((8782, 5),), ticks=5),  # poh_trapdoor_mag
}

SPACES_THRONE_ROOM = {
    "THRONE_SPACE": ((15426,),
        ("OAK_THRONE", "TEAK_THRONE", "MAHOGANY_THRONE", "GILDED_THRONE", "SKELETON_THRONE", "CRYSTAL_THRONE", "DEMONIC_THRONE")),  # poh_throne_room_1
    "THRONE_DECORATION": ((15434,),
        ("OAK_DECORATION", "TEAK_DECORATION", "GILDED_DECORATION", "ROUND_SHIELD", "SQUARE_SHIELD", "KITE_SHIELD")),  # poh_throne_room_3_q
    "THRONE_FLOOR": ((15427,),
        ("FLOOR_DECORATION", "THRONE_STEEL_CAGE", "LESSER_MAGIC_CAGE", "GREATER_MAGIC_CAGE")),  # poh_throne_room_3_rimmington
    "LEVER": ((15435,),
        ("OAK_LEVER", "TEAK_LEVER", "MAHOGANY_LEVER")),  # poh_throne_room_4
    "THRONE_SEATING": ((15436,),
        ("CARVED_TEAK_BENCH", "MAHOGANY_BENCH", "GILDED_BENCH")),  # poh_throne_room_5
    "THRONE_SEATING2": ((15437,),
        ("CARVED_TEAK_BENCH", "MAHOGANY_BENCH", "GILDED_BENCH")),  # poh_throne_room_6
    "TRAPDOOR": ((15438,),
        ("OAK_TRAPDOOR", "TEAK_TRAPDOOR", "MAHOGANY_TRAPDOOR")),  # poh_throne_room_7
}
