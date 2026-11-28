"""Combat Room room — furniture definitions & hotspot spaces."""

FURNITURE_COMBAT_ROOM = {
    "OAK_DECORATION": dict(lvl=16, xp=120, locs=(6778,), item=8102, row=5587, mats=((8778, 2),), ticks=2),  # poh_wall_crest_1
    "TEAK_DECORATION": dict(lvl=36, xp=180, locs=(6779,), item=8103, row=5588, mats=((8780, 2),), ticks=2),  # poh_wall_crest_2
    "GILDED_DECORATION": dict(lvl=56, xp=1020, locs=(13782,), item=8104, row=5589, mats=((8782, 3), (8784, 2)), ticks=3),  # poh_wall_crest_3
    "BOXING_RING": dict(lvl=32, xp=420, locs=(13129, 13130, 13130, 13129, 13130, 13130, 13129, 13130, 13129, 13130, 13126, 13127, 13128, 13128, 13126, 13126, 13128, 13126), item=8023, row=5633, mats=((8778, 6), (8790, 4)), ticks=6),  # poh_combat_ring_1
    "FENCING_RING": dict(lvl=41, xp=570, locs=(13133, 13133, 13133, 13133, 13133, 13133, 13133, 13133, 13133, 13133, 13135, 13136, 13134, 13134, 13135, 13135, 13134, 13135), item=8024, row=5634, mats=((8778, 8), (8790, 6)), ticks=8),  # poh_combat_ring_2
    "COMBAT_RING": dict(lvl=51, xp=630, locs=(13137, 13137, 13137, 13137, 13137, 13137, 13137, 13137, 13137, 13137, 13138, 13140, 13139, 13139, 13138, 13138, 13139, 13138), item=8025, row=5635, mats=((8780, 6), (8790, 6)), ticks=6),  # poh_combat_ring_3
    "RANGING_PEDESTALS": dict(lvl=71, xp=720, locs=(0, 0, 13145, 0, 0, 0, 0, 13145, 0, 0, 0, 0, 0, 0, 13147, 0, 0, 13147), item=8026, row=5636, mats=((8780, 8),), ticks=8),  # poh_combat_ring_4
    "BALANCE_BEAM": dict(lvl=81, xp=1000, locs=(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 13144, 0, 0, 13142, 13143, 0, 0, 0), item=8027, row=5637, mats=((8780, 10), (2353, 5)), ticks=10),  # poh_combat_ring_5
    "GLOVE_RACK": dict(lvl=34, xp=120, locs=(13381,), item=8028, row=5638, mats=((8778, 2),), ticks=2),  # poh_weapon_rack_1
    "WEAPONS_RACK": dict(lvl=44, xp=180, locs=(13382,), item=8029, row=5639, mats=((8780, 2),), ticks=2),  # poh_weapon_rack_2
    "EXTRA_WEAPONS_RACK": dict(lvl=54, xp=440, locs=(13383,), item=8030, row=5640, mats=((8780, 4), (2353, 4)), ticks=4),  # poh_weapon_rack_3
    "COMBAT_DUMMY": dict(lvl=48, xp=660, locs=(29336,), item=20745, row=5641, mats=((8780, 5), (8790, 4), (1783, 5)), ticks=5, upg=True),  # poh_combat_dummy
    "UNDEAD_COMBAT_DUMMY": dict(lvl=53, xp=220, locs=(29337,), item=20746, row=5642, mats=((8921, 1), (4286, 4)), ticks=1, upg=True),  # poh_combat_dummy_undeadslayer
}

SPACES_COMBAT_ROOM = {
    "COMBAT_RING_SPACE": ((15282, 15286, 15280, 15281, 15282, 15277, 15279, 15287, 15278, 15286, 15289, 15292, 15291, 15288, 15290, 15294, 15293, 15295),
        ("BOXING_RING", "FENCING_RING", "COMBAT_RING", "RANGING_PEDESTALS", "BALANCE_BEAM")),  # poh_gr_1_wall_combat_agility_corner
    "STORAGE_SPACE": ((15296,),
        ("GLOVE_RACK", "WEAPONS_RACK", "EXTRA_WEAPONS_RACK")),  # poh_combat_room_4
    "COMBAT_DECORATION_SPACE": ((15297,),
        ("OAK_DECORATION", "TEAK_DECORATION", "GILDED_DECORATION")),  # poh_combat_room_5
    "COMBAT_DUMMY_SPACE": ((29335,),
        ("COMBAT_DUMMY", "UNDEAD_COMBAT_DUMMY")),  # poh_combat_room_6
}
