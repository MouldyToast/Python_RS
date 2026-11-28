"""League Hall room — furniture definitions & hotspot spaces."""

FURNITURE_LEAGUE_HALL = {
    "TROPHY_PEDESTAL": dict(lvl=27, xp=200, locs=(41035,), item=25351, row=6008, mats=((3420, 4), (954, 1), (4151, 1)), ticks=4),  # poh_leaguehall_trophy_pedestal_simple
    "ORNATE_TROPHY_PEDESTAL": dict(lvl=64, xp=1800, locs=(41050,), item=25352, row=6009, mats=((8786, 3), (8784, 1), (954, 1), (4151, 1)), ticks=1),  # poh_leaguehall_trophy_pedestal_decorative
    "LEAGUE_RUG": dict(lvl=28, xp=200, locs=(41125,), item=25362, row=6010, mats=((8790, 4),), ticks=4),  # poh_leaguehall_rug_simple -> rug_middle_1
    "OPULENT_LEAGUE_RUG": dict(lvl=65, xp=500, locs=(41126,), item=25363, row=6011, mats=((8790, 4), (8784, 1)), ticks=1),  # poh_leaguehall_rug_decorative -> rug_middle_2
    "TRAILBLAZER_RUG": dict(lvl=28, xp=200, locs=(41131,), item=25364, row=6012, mats=((8790, 4), (25096, 1)), ticks=4),  # poh_leaguehall_rug_trailblazer
    "OAK_TROPHY_CASE": dict(lvl=36, xp=360, locs=(41155,), item=25353, row=6013, mats=((8778, 6),), ticks=6),  # poh_leaguehall_trophycase_oak
    "MAHOGANY_TROPHY_CASE": dict(lvl=78, xp=1440, locs=(41157,), item=25354, row=6014, mats=((8782, 6), (8784, 2)), ticks=6),  # poh_leaguehall_trophycase_mahogany
    "BANNER_STAND": dict(lvl=30, xp=100, locs=(41159,), item=25355, row=6015, mats=((3420, 2),), ticks=2),  # poh_leaguehall_bannerstand_simple
    "ORNATE_BANNER_STAND": dict(lvl=66, xp=1300, locs=(41162,), item=25356, row=6016, mats=((8786, 2), (8784, 1)), ticks=1),  # poh_leaguehall_bannerstand_decorative
    "OAK_OUTFIT_STAND": dict(lvl=34, xp=240, locs=(41165,), item=25357, row=6017, mats=((8778, 4),), ticks=4),  # poh_leaguehall_outfitstand_oak
    "MAHOGANY_OUTFIT_STAND": dict(lvl=74, xp=860, locs=(41172,), item=25358, row=6018, mats=((8782, 4), (8784, 1)), ticks=4),  # poh_leaguehall_outfitstand_mahogany
    "LEAGUE_STATUE": dict(lvl=32, xp=300, locs=(41179,), item=25359, row=6019, mats=((3420, 6),), ticks=6),  # poh_leaguehall_statue_simple
    "ORNATE_LEAGUE_STATUE": dict(lvl=68, xp=3300, locs=(41180,), item=25360, row=6020, mats=((8786, 6), (8784, 1)), ticks=1),  # poh_leaguehall_statue_decorative
    "TRAILBLAZER_GLOBE": dict(lvl=32, xp=120, locs=(41181,), item=25361, row=6021, mats=((8778, 2), (25093, 1)), ticks=2),  # poh_leaguehall_statue_trailblazer
    "LEAGUE_ACCOMPLISHMENT_SCROLL": dict(lvl=48, xp=800, locs=(41182,), item=25365, row=6022, mats=((970, 10), (8784, 1)), ticks=1),  # poh_leaguehall_accomplishment_scroll
}

SPACES_LEAGUE_HALL = {
    "LEAGUE_PEDESTAL_SPACE1": ((41024,),
        ("TROPHY_PEDESTAL", "ORNATE_TROPHY_PEDESTAL")),  # poh_leaguehall_pedestal_hotspot_1
    "LEAGUE_PEDESTAL_SPACE2": ((41025,),
        ("TROPHY_PEDESTAL", "ORNATE_TROPHY_PEDESTAL")),  # poh_leaguehall_pedestal_hotspot_2
    "LEAGUE_PEDESTAL_SPACE3": ((41026,),
        ("TROPHY_PEDESTAL", "ORNATE_TROPHY_PEDESTAL")),  # poh_leaguehall_pedestal_hotspot_3
    "LEAGUE_RUG_SPACE": ((41031, 41032, 41033),
        ("LEAGUE_RUG", "OPULENT_LEAGUE_RUG", "TRAILBLAZER_RUG")),  # middle / side / corner
    "LEAGUE_TROPHY_SPACE": ((41027,),
        ("OAK_TROPHY_CASE", "MAHOGANY_TROPHY_CASE")),  # poh_leaguehall_trophycase_hotspot
    "BANNER_STAND_SPACE": ((41028,),
        ("BANNER_STAND", "ORNATE_BANNER_STAND")),  # poh_leaguehall_bannerstand_hotspot
    "OUTFIT_STAND_SPACE": ((41029,),
        ("OAK_OUTFIT_STAND", "MAHOGANY_OUTFIT_STAND")),  # poh_leaguehall_outfitstand_hotspot
    "LEAGUE_STATUE_SPACE": ((41030,),
        ("LEAGUE_STATUE", "ORNATE_LEAGUE_STATUE", "TRAILBLAZER_GLOBE")),  # poh_leaguehall_statue_hotspot
    "LEAGUE_ACCOMPLISHMENT_SPACE": ((41034,),
        ("LEAGUE_ACCOMPLISHMENT_SCROLL",)),  # poh_leaguehall_accomplishment_scroll_hotspot
}
