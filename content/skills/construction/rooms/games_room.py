"""Games Room room — furniture definitions & hotspot spaces."""

FURNITURE_GAMES_ROOM = {
    "CLAY_ATTACK_STONE": dict(lvl=39, xp=100, locs=(13392,), item=8153, row=5624, mats=((1761, 10),), ticks=3),  # poh_attack_stone_1
    "ATTACK_STONE": dict(lvl=59, xp=200, locs=(13393,), item=8154, row=5625, mats=((3420, 10),), ticks=3),  # poh_attack_stone_2
    "MARBLE_ATTACK_STONE": dict(lvl=79, xp=2000, locs=(13394,), item=8155, row=5626, mats=((8786, 4),), ticks=1),  # poh_attack_stone_3
    "MAGICAL_BALANCE_1": dict(lvl=37, xp=176, locs=(13395,), item=8156, row=5627, mats=((556, 500), (555, 500), (557, 500), (554, 500)), ticks=10),  # poh_elemental_balance_1
    "MAGICAL_BALANCE_2": dict(lvl=57, xp=252, locs=(13396,), item=8157, row=5628, mats=((556, 1000), (555, 1000), (557, 1000), (554, 1000)), ticks=10),  # poh_elemental_balance_2
    "MAGICAL_BALANCE_3": dict(lvl=77, xp=356, locs=(13397,), item=8158, row=5629, mats=((556, 2000), (555, 2000), (557, 2000), (554, 2000)), ticks=10),  # poh_elemental_balance_3
    "HOOP_AND_STICK": dict(lvl=30, xp=120, locs=(13398,), item=8162, row=5630, mats=((8778, 2),), ticks=2),  # poh_ranging_game_1
    "DARTBOARD": dict(lvl=54, xp=290, locs=(13400,), item=8163, row=5631, mats=((8780, 3), (2353, 1)), ticks=3),  # poh_ranging_game_2
    "ARCHERY_TARGET": dict(lvl=81, xp=600, locs=(13402,), item=8164, row=5632, mats=((8780, 6), (2353, 3)), ticks=6),  # poh_ranging_game_3
    "JESTER": dict(lvl=39, xp=360, locs=(13390,), item=8159, row=5618, mats=((8780, 4),), ticks=4),  # poh_party_game_1
    "TREASURE_HUNT": dict(lvl=49, xp=800, locs=(13379,), item=8160, row=5619, mats=((8780, 8), (2353, 4)), ticks=8),  # poh_party_game_2
    "HANGMAN": dict(lvl=59, xp=1200, locs=(13404,), item=8161, row=5620, mats=((8780, 12), (2353, 6)), ticks=10),  # poh_party_game_3
    "OAK_PRIZE_CHEST": dict(lvl=34, xp=240, locs=(13385,), item=8165, row=5621, mats=((8778, 4),), ticks=4),  # poh_prize_chest_1
    "TEAK_PRIZE_CHEST": dict(lvl=44, xp=660, locs=(13387,), item=8166, row=5622, mats=((8780, 4), (8784, 1)), ticks=4),  # poh_prize_chest_2
    "MAHOGANY_PRIZE_CHEST": dict(lvl=54, xp=860, locs=(13389,), item=8167, row=5623, mats=((8782, 4), (8784, 1)), ticks=4),  # poh_prize_chest_3
}

SPACES_GAMES_ROOM = {
    "STONE_SPACE": ((15344,),
        ("CLAY_ATTACK_STONE", "ATTACK_STONE", "MARBLE_ATTACK_STONE")),  # poh_games_room_5
    "ELEMENTAL_BALANCE_SPACE": ((15345,),
        ("MAGICAL_BALANCE_1", "MAGICAL_BALANCE_2", "MAGICAL_BALANCE_3")),  # poh_games_room_6
    "RANGING_GAME_SPACE": ((15346,),
        ("HOOP_AND_STICK", "DARTBOARD", "ARCHERY_TARGET")),  # poh_games_room_7
    "GAME_SPACE": ((15342,),
        ("JESTER", "TREASURE_HUNT", "HANGMAN")),  # poh_games_room_2
    "PRIZE_CHEST_SPACE": ((15343,),
        ("OAK_PRIZE_CHEST", "TEAK_PRIZE_CHEST", "MAHOGANY_PRIZE_CHEST")),  # poh_games_room_4
}
