import logging

from api.config.refs import components, interfaces

logger = logging.getLogger("rsprox.gameframe")


SIDE_SLOTS = (
    components.toplevel_osrs_stretch_side0,
    components.toplevel_osrs_stretch_side1,
    components.toplevel_osrs_stretch_side2,
    components.toplevel_osrs_stretch_side3,
    components.toplevel_osrs_stretch_side4,
    components.toplevel_osrs_stretch_side5,
    components.toplevel_osrs_stretch_side6,
    components.toplevel_osrs_stretch_side7,
    components.toplevel_osrs_stretch_side8,
    components.toplevel_osrs_stretch_side9,
    components.toplevel_osrs_stretch_side10,
    components.toplevel_osrs_stretch_side11,
    components.toplevel_osrs_stretch_side12,
    components.toplevel_osrs_stretch_side13,
)


TAB_OVERLAYS = [
    (593, 0,  "combat_interface"),
    (320, 1,  "stats"),
    (629, 2,  "side_journal"),
    (149, 3,  "inventory"),
    (387, 4,  "wornitems"),
    (541, 5,  "prayerbook"),
    (218, 6,  "magic_spellbook"),
    (  7, 7,  "side_channels"),
    (109, 8,  "account"),
    (429, 9,  "friends"),
    (182, 10, "logout"),
    (116, 11, "settings_side"),
    (216, 12, "emote"),
    (239, 13, "music"),
]

HUD_OVERLAYS = [
    (162, 96, "chatbox"),
    (163, 93, "pm_chat"),
    (160, 33, "orbs"),
    (651,  6, "buff_bar"),
    (708,  5, "stat_boosts_hud"),
    (303,  2, "hpbar_hud"),
    (728, 35, "popout"),
    (896, 36, "ehc_worldhop"),
]


class GameframeLoader:
    def __init__(self):
        self.toplevel_id = interfaces.toplevel_osrs_stretch
        self.overlays = [(group, SIDE_SLOTS[index].child, name) for group, index, name in TAB_OVERLAYS]
        self.overlays.extend(HUD_OVERLAYS)

    def log_summary(self):
        logger.info(f"Gameframe: IF_OPENTOP({self.toplevel_id})")
        for sub_if, child, name in self.overlays:
            logger.info(f"  IF_OPENSUB({sub_if:>3d} → {self.toplevel_id}:{child:>2d})  {name}")
