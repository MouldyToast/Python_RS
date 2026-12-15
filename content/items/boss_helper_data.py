"""
content/items/boss_helper_data.py — cache-extracted tables for the Boss
helper tool (obj 3667).

GENERATED from osrs-dumps (rev 239). Do not hand-edit; regenerate
with tools/gen_boss_helper_data.py if the cache moves.

Sources:
  BOSS_NPCS       dbtable 81  hiscores_bosses_info  (bossname column)
                  matched to dump.npc `name` by exact, case-insensitive
                  match, plus hand-mapped supplements for the entries
                  whose hiscores label is an activity rather than an NPC
                  (Chambers of Xeric -> Great Olm, and so on).
                  Ids are ALL name matches, ascending. The plugin picks
                  whichever one is actually spawned in npc_world, which
                  is what disambiguates the base NPC from its Leagues /
                  NMZ / DMM clones without any guesswork here.
  SLAYER_TASKS    dbtable 113 slayer_task, rows with id >= 0.
                  (task_id, name_uppercase, (area_ids...))
                  task_id is the value of varp 395 slayer_target.
  SLAYER_BOSS_TASKS  dbtable 116 slayer_task_sublist joined to 113.
                  (task_subtable_id, name, (area_ids...))
                  slayer_target is 98 for these; task_subtable_id is
                  the value of varbit 4723 slayer_target_bossid.
                  Client path: [proc,slayer_taskname] -> script8053.
  SLAYER_AREAS    dbtable 115 slayer_area, area_id -> area_name_in_helper.
                  Value of varp 2096 slayer_area. 0 = no area (the
                  helper hides the row); any other value MUST exist in
                  this table or [proc,slayer_areaname] logs a client
                  error.
"""

__all__ = [
    "BOSS_NPCS", "SLAYER_TASKS", "SLAYER_BOSS_TASKS", "SLAYER_AREAS",
]

# ---------------------------------------------------------------------
# Bosses: display name -> candidate npc type ids
# ---------------------------------------------------------------------

BOSS_NPCS = (
    ('Abyssal Sire', (5886, 5887, 5888, 5889, 5890, 5891, 5908, 11961,)),
    ('Akkha', (
        11789, 11790, 11791, 11792, 11793, 11794, 11795, 11796, 12126
    )),
    ('Alchemical Hydra', (
        8615, 8616, 8617, 8618, 8619, 8620, 8621, 8622, 8634, 11962
    )),
    ('Amoxliatl', (13685, 13686, 13687, 13689,)),
    ('Araxxor', (13668, 13669,)),
    ('Artio', (11992,)),
    ('Ba-Ba', (11778, 11779, 11780, 12127,)),
    ('Brutus', (15626, 15627,)),
    ('Bryophyta', (8195,)),
    ('Callisto', (6503, 6609,)),
    ("Calvar'ion", (11993, 11994, 11995,)),
    ('Cerberus', (5862, 5863, 5866, 13657, 15612,)),
    ('Chambers of Xeric', (7551, 7554,)),
    ('Chaos Elemental', (2054, 6505,)),
    ('Chaos Fanatic', (6619,)),
    ('Commander Zilyana', (2205, 6493, 12445,)),
    ('Corporeal Beast', (319,)),
    ('Crazy Archaeologist', (6618,)),
    ('Dagannoth Prime', (2266, 6497, 12442, 15619,)),
    ('Dagannoth Rex', (2267, 6498, 12439, 15620,)),
    ('Dagannoth Supreme', (2265, 6496, 12441, 15618,)),
    ('Deranged Archaeologist', (7806,)),
    ('Doom of Mokhaiotl', (14707,)),
    ('Duke Sucellus', (
        12166, 12167, 12191, 12192, 12193, 12194, 12195, 12196
    )),
    ('General Graardor', (2215, 6494, 12444,)),
    ('Giant Mole', (5779, 6499,)),
    ('Grotesque Guardians', (
        7849, 7850, 7851, 7852, 7853, 7854, 7855, 7882, 7883, 7884,
        7885, 7886, 7887, 7888, 7889, 15621, 15622, 15623, 15635
    )),
    ('Hespori', (8583, 11192, 15615,)),
    ("K'ril Tsutsaroth", (3129, 6495, 12446,)),
    ('Kalphite Queen', (
        128, 963, 965, 4303, 4304, 6500, 6501, 15616, 15617
    )),
    ('Kephri', (11719, 11720, 11721, 11722, 12125,)),
    ('King Black Dragon', (239, 2642, 6502, 12440,)),
    ('Kraken', (494, 6640, 6656,)),
    ("Kree'Arra", (3162, 6492, 12443, 15697,)),
    ('Mimic', (7979, 8633,)),
    ('Nex', (11278, 11279, 11280, 11281, 11282,)),
    ('Nightmare', (
        378, 9425, 9426, 9427, 9428, 9429, 9430, 9431, 9432, 9433,
        9460, 9461, 9462, 9463, 9464
    )),
    ('Obor', (7416,)),
    ('Phantom Muspah', (12077, 12078, 12079, 12080, 12082, 15549,)),
    ("Phosani's Nightmare", (
        377, 9416, 9417, 9418, 9419, 9420, 9421, 9422, 9423, 9424,
        11153, 11154, 11155
    )),
    ('Sarachnis', (8713,)),
    ('Scorpia', (6615,)),
    ('Scurrius', (7221, 7222, 15548, 15695,)),
    ('Shellbane Gryphon', (14860, 15010,)),
    ('Skotizo', (7286,)),
    ('Sol Heredit', (12821, 12827, 15554, 15696,)),
    ('Spindel', (11998,)),
    ('Tempoross', (6257, 10572, 10574, 10575,)),
    ('The Corrupted Gauntlet', (9035, 9036, 9037, 9038,)),
    ('The Gauntlet', (9021, 9022, 9023, 9024, 12123, 15613, 15614,)),
    ('The Hueycoatl', (14009, 14010, 14011, 14012, 14013,)),
    ('The Leviathan', (12214, 12215, 12219, 12591,)),
    ('The Royal Titans', (12596, 14147, 14148, 14149,)),
    ('The Whisperer', (12204, 12205, 12206, 12207,)),
    ('Theatre of Blood', (
        8250, 8370, 8371, 8372, 8373, 8374, 8375, 10830, 10831, 10832,
        10833, 10834, 10835, 10836, 10848, 10849, 10850, 10851, 10852,
        10853, 11178, 11179, 14795, 14796, 14797, 14798
    )),
    ('Thermonuclear Smoke Devil', (499, 13659, 15611,)),
    ('Tombs of Amascut', (
        11747, 11749, 11756, 11757, 11758, 11760, 11762, 11764, 12130,
        15551
    )),
    ('TzKal-Zuk', (7706,)),
    ('TzTok-Jad', (3127, 6506, 13661, 15574, 15699,)),
    ('Vardorvis', (12223, 12224, 12228, 12425, 12426, 13656,)),
    ('Venenatis', (6504, 6610,)),
    ("Vet'ion", (6611, 6612, 12002,)),
    ('Vorkath', (8026, 8058, 8059, 8060, 8061, 11959,)),
    ('Yama', (124, 14176, 15555, 15645, 15700,)),
    ('Zalcano', (9049, 9050, 12124,)),
    ('Zebak', (10680, 11730, 11732, 11733, 12128,)),
    ('Zulrah', (2042, 2043, 2044,)),
)

# ---------------------------------------------------------------------
# Slayer assignments
# ---------------------------------------------------------------------

# (task_id, name, (area_ids, ...))  — varp 395 slayer_target = task_id
SLAYER_TASKS = (
    (41, 'Aberrant Spectres', (5, 4, 20)),
    (42, 'Abyssal Demons', (23, 5, 20, 1)),
    (108, 'Adamant Dragons', (1,)),
    (79, 'Ankou', (1, 11, 20)),
    (129, 'Aquanites', (22,)),
    (124, 'Araxytes', (5,)),
    (94, 'Aviansies', (3, 11)),
    (102, 'Bandits', (11, 6)),
    (38, 'Banshees', (5, 20)),
    (43, 'Basilisks', (8,)),
    (8, 'Bats', (2, 4)),
    (13, 'Bears', (11, 4, 1, 20, 8)),
    (5, 'Birds', (1, 21)),
    (30, 'Black Demons', (11, 4, 20, 3)),
    (27, 'Black Dragons', (11, 3, 4, 1, 20)),
    (119, 'Black Knights', (11, 3, 1)),
    (48, 'Bloodveld', (20, 3, 5, 7, 11, 4)),
    (25, 'Blue Dragons', (1, 11, 4, 3, 20)),
    (98, 'Boss', (23,)),
    (84, 'Brine Rats', (8,)),
    (58, 'Bronze Dragons', (2, 20)),
    (117, 'Brutal Black Dragons', (20,)),
    (78, 'Catablepon', (1,)),
    (63, 'Cave Bugs', (1,)),
    (37, 'Cave Crawlers', (1, 21)),
    (80, 'Cave Horrors', (5,)),
    (92, 'Cave Kraken', (4,)),
    (62, 'Cave Slimes', (1,)),
    (110, 'Chaos Druids', (11,)),
    (44, 'Cockatrice', (8, 21)),
    (6, 'Cows', (1, 5, 21)),
    (125, 'Crabs', (20, 1, 21, 5, 8)),
    (39, 'Crawling Hands', (5,)),
    (65, 'Crocodiles', (6,)),
    (126, 'Custodian Stalkers', (21,)),
    (35, 'Dagannoth', (8, 20)),
    (66, 'Dark Beasts', (7,)),
    (103, 'Dark Warriors', (11, 20)),
    (22, 'Dogs', (2, 6, 20)),
    (112, 'Drakes', (20,)),
    (49, 'Dust Devils', (20, 6, 11)),
    (57, 'Dwarves', (1, 8, 3, 11)),
    (54, 'Earth Warriors', (1,)),
    (56, 'Elves', (7,)),
    (101, 'Ents', (11, 20)),
    (69, 'Fever Spiders', (5,)),
    (16, 'Fire Giants', (20, 4, 2, 6, 11, 3)),
    (77, 'Fleshcrawlers', (1,)),
    (106, 'Fossil Island Wyverns', (1,)),
    (130, 'Frost Dragons', (22,)),
    (46, 'Gargoyles', (5,)),
    (12, 'Ghosts', (11, 4, 1, 20, 5)),
    (23, 'Ghouls', (5,)),
    (2, 'Goblins', (1, 3)),
    (29, 'Greater Demons', (11, 2, 1, 20, 5)),
    (24, 'Green Dragons', (11, 4)),
    (128, 'Gryphons', (22,)),
    (70, 'Harpie Bug Swarms', (2, 21)),
    (31, 'Hellhounds', (11, 4, 20, 3)),
    (14, 'Hill Giants', (1, 20, 4, 11, 3, 6, 21)),
    (21, 'Hobgoblins', (1, 3, 21)),
    (113, 'Hydras', (20,)),
    (15, 'Ice Giants', (20, 21, 11, 3)),
    (19, 'Ice Warriors', (11, 3, 21)),
    (75, 'Icefiends', (3, 11, 21)),
    (40, 'Infernal Mages', (5,)),
    (59, 'Iron Dragons', (2, 20, 1)),
    (50, 'Jellies', (20, 21, 11, 8)),
    (81, 'Jungle Horrors', (5,)),
    (53, 'Kalphites', (6,)),
    (73, 'Killerwatts', (1,)),
    (45, 'Kurask', (8, 7)),
    (104, 'Lava Dragons', (11,)),
    (28, 'Lesser Demons', (11, 3, 4, 1, 2, 20, 5)),
    (123, 'Lesser Nagua', (21,)),
    (90, 'Lizardmen', (20,)),
    (68, 'Lizards', (6,)),
    (91, 'Magic Axes', (20, 3, 11)),
    (99, 'Mammoths', (11,)),
    (127, 'Metal Dragons', (1, 2, 4, 20)),
    (76, 'Minotaurs', (1,)),
    (93, 'Mithril Dragons', (4,)),
    (67, 'Mogres', (7,)),
    (87, 'Molanisks', (1,)),
    (1, 'Monkeys', (1, 4, 5, 2)),
    (17, 'Moss Giants', (1, 7, 2, 20, 11, 4, 21)),
    (74, 'Mutated Zygomites', (1,)),
    (52, 'Nechryael', (20, 7, 5, 11)),
    (20, 'Ogres', (4, 3)),
    (55, 'Otherworldly Beings', (11,)),
    (120, 'Pirates', (11, 3, 1, 2, 20)),
    (47, 'Pyrefiends', (8, 3, 1, 5, 6, 11)),
    (3, 'Rats', (1, 8, 5)),
    (26, 'Red Dragons', (2, 4, 20)),
    (107, 'Revenants', (11,)),
    (51, 'Rockslugs', (1, 8)),
    (100, 'Rogues', (11,)),
    (109, 'Rune Dragons', (1,)),
    (118, 'Sand Crabs', (20, 1, 21)),
    (85, 'Scabarites', (6,)),
    (7, 'Scorpions', (6, 11, 21, 2, 1)),
    (71, 'Sea Snakes', (8,)),
    (64, 'Shades', (20, 5)),
    (32, 'Shadow warriors', (4,)),
    (72, 'Skeletal Wyverns', (3,)),
    (11, 'Skeletons', (3, 11, 4, 1, 20, 5)),
    (95, 'Smoke Devils', (4,)),
    (121, 'Sourhogs', (1,)),
    (4, 'Spiders', (1, 5, 20, 11)),
    (89, 'Spiritual Creatures', (3, 11)),
    (60, 'Steel Dragons', (2, 20)),
    (116, 'Sulphur Lizards', (20,)),
    (83, 'Suqahs', (8,)),
    (114, 'Temple Spiders', (20,)),
    (86, 'Terror Dogs', (5,)),
    (18, 'Trolls', (3, 20, 8)),
    (36, 'Turoth', (8,)),
    (96, 'Tzhaar', (2,)),
    (105, 'TzKal-Zuk', (2,)),
    (97, 'TzTok-Jad', (2,)),
    (115, 'Undead Druids', (20,)),
    (34, 'Vampyres', (5,)),
    (61, 'Wall Beasts', (1,)),
    (122, 'Warped Creatures', (4,)),
    (88, 'Waterfiends', (4, 7)),
    (33, 'Werewolves', (4, 3)),
    (9, 'Wolves', (3, 7, 2, 4, 8, 1, 20, 6, 21)),
    (111, 'Wyrms', (20, 21, 22)),
    (10, 'Zombies', (3, 2, 4, 1, 20, 5)),
)

# (bossid, name, (area_ids, ...)) — varp 395 = 98, varbit 4723 = bossid
SLAYER_BOSS_TASKS = (
    (31, 'Araxxor', (5,)),
    (17, 'Barrows brothers', (5,)),
    (9, 'Callisto', (11,)),
    (20, 'Cerberus', (3,)),
    (2, 'Commander Zilyana', (3,)),
    (14, 'Crazy Archaeologists', (11,)),
    (5, 'Dagannoth Kings', (8,)),
    (28, 'Duke Sucellus', (8,)),
    (3, 'General Graardor', (3,)),
    (4, "K'ril Tsutsaroth", (3,)),
    (1, "Kree'arra", (3,)),
    (25, 'Sarachnis', (10,)),
    (15, 'Scorpia', (11,)),
    (21, 'The Abyssal Sire', (1,)),
    (24, 'The Alchemical Hydra', (9,)),
    (18, 'The Cave Kraken boss', (4,)),
    (12, 'The Chaos Elemental', (11,)),
    (13, 'The Chaos Fanatic', (11,)),
    (6, 'The Giant Mole', (3,)),
    (22, 'The Grotesque Guardians', (5,)),
    (7, 'The Kalphite Queen', (6,)),
    (8, 'The King Black Dragon', (11,)),
    (30, 'The Leviathan', (6,)),
    (33, 'The Maggot King', (1,)),
    (26, 'The Phantom Muspah', (8,)),
    (32, 'The Shellbane Gryphon', (1,)),
    (19, 'The Thermonuclear Smoke Devil', (4,)),
    (29, 'The Whisperer', (3,)),
    (27, 'Vardorvis', (21,)),
    (10, 'Venenatis', (11,)),
    (11, "Vet'ion", (11,)),
    (23, 'Vorkath', (8,)),
    (16, 'Zulrah', (7,)),
)

# area_id -> area_name_in_helper (varp 2096 slayer_area)
SLAYER_AREAS = {
    1: 'Catacombs of Kourend',
    2: 'Stronghold Slayer Dungeon',
    3: 'Karuulm Slayer Dungeon',
    4: 'Chasm of Fire',
    5: 'Brimhaven Dungeon',
    6: 'Taverley Dungeon',
    7: 'Witchaven Dungeon',
    8: 'Waterfall Dungeon',
    9: 'Slayer Tower',
    10: 'God Wars Dungeon',
    11: 'Kalphite Lair',
    12: 'task-only Kalphite Cave',
    13: 'Kraken Cove',
    14: 'in the Lighthouse',
    15: 'Waterbirth Island',
    16: 'Lizardman Canyon',
    17: 'Molch',
    18: 'Lizardman Settlement',
    19: 'Smoke Devil Dungeon',
    20: 'Smoke Dungeon',
    21: 'Death Plateau',
    22: 'Troll Stronghold',
    23: 'Keldagrim',
    24: 'South of Mount Quidamortem',
    25: 'Fremennik Isles',
    26: 'Fremennik Slayer Dungeon',
    27: "Myths' Guild Dungeon",
    28: 'Mourner Tunnels',
    29: 'Lithkren Vault',
    30: 'Ancient Cavern',
    31: 'Stronghold of Security',
    32: 'Fossil Island',
    33: 'Asgarnian Ice Dungeon',
    34: 'Ogre Enclave',
    35: 'Brine Rat Cavern',
    36: 'Zanaris',
    37: "Evil Chicken's Lair",
    38: 'The Abyss',
    39: 'Kebos Swamp',
    40: 'The Battlefront',
    41: 'Forthos Dungeon',
    42: 'Iorwerth Dungeon',
    43: "Jormungand's Prison",
    44: 'Darkmeyer',
    45: 'Slepe',
    46: 'Meiyerditch Laboratories',
    47: 'Isle of Souls',
    48: "Giants' Den",
    49: 'Poison Waste Dungeon',
    50: 'Neypotzli',
    51: 'Tapoyauik',
    52: 'Crypt of Tonali',
    53: 'Great Conch',
    54: 'Charred Dungeon',
    55: 'Vampyrium',
}