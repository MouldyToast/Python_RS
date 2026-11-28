"""Treasure Room room — furniture definitions & hotspot spaces."""

FURNITURE_TREASURE_ROOM = {
    "DEMON": dict(lvl=75, xp=707, locs=(13378,), item=8138, row=5868, mats=((995, 500000),), ticks=10),  # poh_demon
    "KALPHITE_SOLDIER": dict(lvl=80, xp=866, locs=(13374,), item=8139, row=5869, mats=((995, 750000),), ticks=10),  # poh_kalphite_soldier
    "TOK_XIL": dict(lvl=85, xp=2236, locs=(13377,), item=8140, row=5871, mats=((995, 5000000),), ticks=10),  # poh_tok_xil
    "DAGANNOTH": dict(lvl=90, xp=2738, locs=(13376,), item=8141, row=5870, mats=((995, 7500000),), ticks=10),  # poh_dagannoth
    "STEEL_DRAGON": dict(lvl=95, xp=3162, locs=(13375,), item=8142, row=5872, mats=((995, 10000000),), ticks=10),  # poh_steel_dragon
    "RUNE_DRAGON": dict(lvl=99, xp=5000, locs=(31984,), item=21911, row=5873, mats=((995, 25000000),), ticks=10),  # poh_rune_dragon
    "WOODEN_CRATE": dict(lvl=75, xp=143, locs=(13283,), item=8148, row=5863, mats=((960, 5),), nails=5, ticks=1),  # poh_treasure_wood
    "OAK_CHEST": dict(lvl=79, xp=340, locs=(13285,), item=8149, row=5864, mats=((8778, 5), (2353, 2)), ticks=5),  # poh_treasure_oak
    "TEAK_CHEST": dict(lvl=83, xp=530, locs=(13287,), item=8150, row=5865, mats=((8780, 5), (2353, 4)), ticks=5),  # poh_treasure_teak
    "MAHOGANY_CHEST": dict(lvl=87, xp=1000, locs=(13289,), item=8151, row=5866, mats=((8782, 5), (8784, 1)), ticks=5),  # poh_treasure_mahogany
    "MAGIC_CHEST": dict(lvl=91, xp=1000, locs=(13291,), item=8152, row=5867, mats=((8788, 1),), ticks=1),  # poh_treasure_magic
}

SPACES_TREASURE_ROOM = {
    "MONSTER_SPACE": ((15257,),
        ("DEMON", "KALPHITE_SOLDIER", "TOK_XIL", "DAGANNOTH", "STEEL_DRAGON", "RUNE_DRAGON")),  # poh_dungeon_treasure_2
    "TREASURE_SPACE": ((15256,),
        ("WOODEN_CRATE", "OAK_CHEST", "TEAK_CHEST", "MAHOGANY_CHEST", "MAGIC_CHEST")),  # poh_dungeon_treasure_1
    "TREASURE_DECORATION_SPACE": ((15259,),
        ("ROUND_SHIELD", "SQUARE_SHIELD", "KITE_SHIELD")),  # poh_dungeon_treasure_5
}
