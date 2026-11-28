"""
Gameframe loader — builds the overlay table opened at login.

The toplevel interface (161) and its 14 side slots are DECLARED in
api/config/refs.py and read from there; refs.verify() checks them against
osrs-dumps at boot. Cross-frame translation resolves through the declared
refs.FRAME_TARGETS table (what translate_target reads) — the cache-redirect
machinery that used to live here was superseded by it and deleted
(batch 1, move #1e), which also removed this loader's cache dependency
entirely.

The sub-interface IDs (what to open ON each slot) come from the DB rows
in the cache. Until we have a DB row reader, those are specified here
and validated against the tab slot count.

Usage:
    loader = GameframeLoader()
    overlays = loader.overlays          # [(sub_if, child_on_toplevel, name)]
    toplevel = loader.toplevel_id       # 161

Architecture:
    refs.interfaces / refs.components -> toplevel id + side0..13 children
    -> combine with the sub-interface table -> overlay list
"""

import logging

from api.config.refs import components, interfaces

logger = logging.getLogger("rsprox.gameframe")


# ---------------------------------------------------------------------------
# Side-tab slots (declared)
# ---------------------------------------------------------------------------
# The 14 slots an overlay can be opened on, indexed by side number. These
# were resolved at boot from enum 1137 with a `76 + i` fallback; they are
# written down now. Listed one per line rather than computed from an
# offset — the sibling stone ranges on 161 are NOT contiguous
# (stone0-6 = 59-65, stone7-13 = 43-49), so an offset is not a property
# of this interface, just a coincidence of side0..13.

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


# ---------------------------------------------------------------------------
# Sub-interface table
# ---------------------------------------------------------------------------
# The sub-interface IDs (what opens IN each slot) come from rsmod's
# StandardOverlays.kt. These are interface group IDs in archive 3.
# They could also be read from DB rows (archive 2, group 39), but that
# requires a DB schema reader we don't have yet.
#
# This table is ordered by rsmod's StandardOverlays.open ordering.
# The "target_name" is the rsmod component name — we resolve the actual
# child IDs from the cache enums at runtime.

# Tab overlays: (sub_interface_id, side_index, description)
# side_index 0-13 maps to Enum 1137's key→component mapping
TAB_OVERLAYS = [
    (593, 0,  "combat_interface"),   # side0
    (320, 1,  "stats"),              # side1
    (629, 2,  "side_journal"),       # side2 — journal SHELL (header tabs);
                                     # questlist (399) / summary (712) /
                                     # tasks (259) open nested INSIDE it at
                                     # 629:43 tab_container (rsmod
                                     # StandardOverlays + journal-tab)
    (149, 3,  "inventory"),          # side3
    (387, 4,  "wornitems"),          # side4 (equipment)
    (541, 5,  "prayerbook"),         # side5
    (218, 6,  "magic_spellbook"),    # side6
    (  7, 7,  "side_channels"),      # side7 (clan/chat channel)
    (109, 8,  "account"),            # side8
    (429, 9,  "friends"),            # side9
    (182, 10, "logout"),             # side10
    (116, 11, "settings_side"),      # side11
    (216, 12, "emote"),              # side12
    (239, 13, "music"),              # side13
]

# HUD overlays: (sub_interface_id, target_child_on_161, description)
# Non-tab overlays. Children confirmed or estimated from:
#   - Enum 1129 (161→548 redirect): child→548_child→position
#   - Live client widget inspector (session 3)
#   - rsmod StandardOverlays.kt ordering
#
# Children 1-8 on 161 = viewport HUD slots (under parent 92)
#   161:1 → 548:27,  161:2 → 548:28,  161:3 → 548:29,  161:4 → 548:30
#   161:5 → 548:31,  161:6 → 548:32,  161:7 → -1 (resizable only)
#   161:8 → 548:33,  161:9 → 548:34,  161:10 → 548:35
# Child 33 (211×197) = minimap extras under parent 95 → confirmed orbs area
# Child 96 = chatbox container (161:96 → 548:11, 519×165 at y=338) — CONFIRMED
HUD_OVERLAYS = [
    (162, 96, "chatbox"),             # 161:96 → 548:11 (CONFIRMED from redirect analysis)
    (163, 93, "pm_chat"),             # 161:93 pm_container (164:90, 548:36)
    (160, 33, "orbs"),                # 161:33 → 548:25 minimap extras (try 31 or 95 if wrong)
    (122,  9, "xp_drops"),            # opened at login; toggle close/reopen handled by xp_orb.py
    (651,  6, "buff_bar"),            # 161:6 buff bar overlay (login capture)
    (708,  5, "stat_boosts_hud"),     # 161:5 stat boost HUD (login capture)
    (303,  2, "hpbar_hud"),           # 161:2 HP bar HUD overlay (login capture)
    (728, 35, "popout"),              # 161:35 popout container (login capture)
    (896, 36, "ehc_worldhop"),        # 161:36 tli_listener — world-hop listener (login capture)
]


# ---------------------------------------------------------------------------
# GameframeLoader
# ---------------------------------------------------------------------------

class GameframeLoader:
    """Gameframe configuration.

      - toplevel_id: the resizable gameframe interface (refs)
      - tab_slots: {side_index: child_id} (refs)
      - overlays: complete [(sub_if, child, name)] list for IF_OPENSUB
    """

    def __init__(self):
        self.toplevel_id = interfaces.toplevel_osrs_stretch
        self.tab_slots = {i: comp.child          # {side_index: child}
                          for i, comp in enumerate(SIDE_SLOTS)}
        self.overlays = []        # [(sub_interface_id, child_on_toplevel, name)]

        logger.info(
            f"Gameframe loader: toplevel {self.toplevel_id}, tab slots "
            f"side0={self.tab_slots[0]} .. side13={self.tab_slots[13]} "
            f"(declared in refs)"
        )

        self._build_overlays()

    def _build_overlays(self):
        """The IF_OPENSUB table sent at login: each tab interface on its
        declared side slot, then the HUD overlays."""
        # Tab overlays: resolved from tab_slots
        for sub_if, side_idx, name in TAB_OVERLAYS:
            child = self.tab_slots.get(side_idx)
            if child is not None:
                self.overlays.append((sub_if, child, name))
            else:
                logger.warning(f"Gameframe loader: no tab slot for side{side_idx} ({name})")

        # HUD overlays: from HUD_OVERLAYS table
        for sub_if, child, name in HUD_OVERLAYS:
            self.overlays.append((sub_if, child, name))

        logger.info(f"Gameframe loader: {len(self.overlays)} overlays ready")

    def log_summary(self):
        """Log the complete overlay table for debugging."""
        logger.info(f"Gameframe: IF_OPENTOP({self.toplevel_id})")
        for sub_if, child, name in self.overlays:
            logger.info(f"  IF_OPENSUB({sub_if:>3d} → {self.toplevel_id}:{child:>2d})  {name}")
