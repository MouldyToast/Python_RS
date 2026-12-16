"""Invocation bits, exclusive categories and level modifiers."""
INVOCATIONS = [
    (1,  3,  5,  "Try Again"),        (2,  3, 10, "Persistence"),
    (3,  3, 15,  "Softcore Run"),     (4,  3, 25, "Hardcore Run"),
    (5,  4, 10,  "Walk for It"),      (6,  4, 15, "Jog for It"),
    (7,  4, 20,  "Run for It"),       (8,  4, 25, "Sprint for It"),
    (9,  5, 15,  "Need Some Help?"),  (10, 5, 25, "Need Less Help?"),
    (11, 5, 40,  "No Help Needed"),   (12, 9, 50, "Walk the Path"),
    (13, 6, 15,  "Pathseeker"),       (14, 6, 40, "Pathfinder"),
    (15, 6, 50,  "Pathmaster"),       (16, 7, 20, "Quiet Prayers"),
    (17, 7, 20,  "Deadly Prayers"),   (18, 8, 15, "On a Diet"),
    (19, 8, 30,  "Dehydration"),      (20, 8, 15, "Overly Draining"),
    (21, 11, 5,  "Lively Larvae"),    (22, 11, 15, "More Overlords"),
    (23, 11, 10, "Blowing Mud"),      (24, 11, 15, "Medic!"),
    (25, 11, 10, "Aerial Assault"),   (26, 12, 15, "Not Just a Head"),
    (27, 12, 10, "Arterial Spray"),   (28, 12, 5,  "Blood Thinners"),
    (29, 12, 15, "Upset Stomach"),    (30, 10, 20, "Double Trouble"),
    (31, 10, 10, "Keep Back"),        (32, 10, 15, "Stay Vigilant"),
    (33, 10, 20, "Feeling Special?"), (34, 13, 10, "Mind the Gap!"),
    (35, 13, 10, "Gotta Have Faith"), (36, 13, 5,  "Jungle Japes"),
    (37, 13, 10, "Shaking Things Up"),(38, 13, 10, "Boulderdash"),
    (39, 14, 10, "Ancient Haste"),    (40, 14, 10, "Acceleration"),
    (41, 14, 10, "Penetration"),      (42, 14, 10, "Overclocked"),
    (43, 14, 10, "Overclocked 2"),    (44, 14, 50, "Insanity"),
    (45, 15, 200, "Blazing Tombs I"), (46, 15, 200, "Blazing Tombs II"),
]

# Pick-one tier ladders (wiki-confirmed): attempt limit, time limit,
# helper reduction, path level.  Other groups stack.  Group 15 is
# leagues-only — the client hides it (6749 param_1161=15 skip), the
# server refuses it too.
EXCLUSIVE_GROUPS = {3, 4, 5, 6}
LEAGUES_GROUP = 15
