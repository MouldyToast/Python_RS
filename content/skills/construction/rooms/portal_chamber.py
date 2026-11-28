"""Portal Chamber room — furniture definitions & hotspot spaces."""

FURNITURE_PORTAL_CHAMBER = {
    "TELEPORT_FOCUS": dict(lvl=50, xp=40, locs=(13640,), item=8331, row=5798, mats=((3420, 2),), ticks=1),  # poh_teleport_centrepiece_1
    "GREATER_FOCUS": dict(lvl=65, xp=500, locs=(13641,), item=8332, row=5799, mats=((8786, 1),), ticks=1),  # poh_teleport_centrepiece_2
    "SCRYING_POOL": dict(lvl=80, xp=2000, locs=(13639,), item=8333, row=5800, mats=((8786, 4),), ticks=1),  # poh_teleport_centrepiece_3
    "TEAK_PORTAL": dict(lvl=50, xp=270, locs=(13636,), item=8328, row=5794, mats=((8780, 3),), ticks=3),  # poh_portal_frame_1
    "MAHOGANY_PORTAL": dict(lvl=65, xp=420, locs=(13637,), item=8329, row=5795, mats=((8782, 3),), ticks=3),  # poh_portal_frame_2
    "MARBLE_PORTAL": dict(lvl=80, xp=1500, locs=(13638,), item=8330, row=5796, mats=((8786, 3),), ticks=1),  # poh_portal_frame_3
}

SPACES_PORTAL_CHAMBER = {
    "CENTERPIECE_SPACE": ((15409,),
        ("TELEPORT_FOCUS", "GREATER_FOCUS", "SCRYING_POOL")),  # poh_teleroom_7
    "PORTAL_SPACE1": ((15406,),
        ("TEAK_PORTAL", "MAHOGANY_PORTAL", "MARBLE_PORTAL")),  # poh_teleroom_1
    "PORTAL_SPACE2": ((15407,),
        ("TEAK_PORTAL", "MAHOGANY_PORTAL", "MARBLE_PORTAL")),  # poh_teleroom_2
    "PORTAL_SPACE3": ((15408,),
        ("TEAK_PORTAL", "MAHOGANY_PORTAL", "MARBLE_PORTAL")),  # poh_teleroom_3
}
