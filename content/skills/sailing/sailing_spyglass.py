"""
content/skills/sailing/sailing_spyglass.py — Spyglass charting cutscene.

Triggered by held_op1 on sailing_charting_spyglass (31803) while aboard
the boat near a spyglass charting loc (59281).

The sequence is a ~30-tick camera cutscene:
  Tick  0: helm release + busy=1
  Tick  1: telescope animation (seq 13301)
  Tick  2: fade to black (fade_overlay 948)
  Tick  4: enter cutscene mode (varbits + close tabs + camera snap)
  Tick  6: spyglass border overlay (IF 936, fade_component 7059)
  Tick  8: camera pan start (slow rates)
  Tick 12: camera pan mid (rise + shift)
  Tick 18: camera pan final (settle)
  Tick 24: spyglass border fade out
  Tick 27: exit cutscene (restore varbits + tabs + camera)
  Tick 29: charting completion (varbit + messages + XP)

Capture evidence: looking_glass_2.txt (ticks 1982–2025).

Install: content/skills/sailing/sailing_spyglass.py
"""

from __future__ import annotations

import logging
import math

from api.player_output.ui_api import (
    run_client_script, _send_now, _open_sub, SUB_OVERLAY, mes,
)
from api.player_output.interfaces import (
    build_if_close_sub, build_if_open_sub, build_if_set_text,
    build_if_set_hide, build_if_set_events_from_mask, IfEvent,
)
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.protocol_defs_r243 import ServerProt as ServerProt243
from engine.game.player_queue import queue_action
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _set_varp, _flush_varps, _minimap_toggle,
)

logger = logging.getLogger("rsprox.sailing.spyglass")


# ═══════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════

# Spyglass item (inventory held_op1 trigger)
OBJ_SPYGLASS          = 31803

# Spyglass charting loc (shared by all 57 spyglass tasks)
LOC_SPYGLASS_MARKER   = 59281

# Sequences
SEQ_TELESCOPE         = 13301   # human_sailing_charting_telescope01
SEQ_CHARTING_WRITE    = 13302   # human_sailing_charting_writing01

# Fade overlay
IF_FADE_OVERLAY       = 174
COMP_FADE_MSG         = (174, 4)
COMP_OVERLAY_ATMO     = (161, 1)    # toplevel_osrs_stretch:overlay_atmosphere
CS2_FADE_OVERLAY      = 948

# Spyglass telescope border overlay
IF_SPYGLASS_BORDER    = 936
COMP_SPYGLASS_FADE    = (936, 4)
CS2_FADE_COMPONENT    = 7059

# Cutscene varbits
VB_FOV_CLAMP          = 4606
VB_CUTSCENE_STATUS    = 542
VB_MINIMAP_STATE      = 6719
VB_GRAVESTONE_HIDE    = 12139
VB_DRAW_DIST_OVERRIDE = 18141
VB_ROOFTOP_OVERRIDE   = 17775
# Cutscene varps (varp IDs, set via set_varp directly)
VP_AREASOUNDS_OVERRIDE     = 5588
VP_OPT_AREASOUNDS_OVERRIDE = 5589

# Busy flag
VB_BUSY               = 12393

# Sounds
SYNTH_CHARTING        = 11166

# CS2 scripts
CS2_HIDE_POPUP        = 8709
CS2_SETTINGS_DRAW_DIST = 6021
CS2_HIGHLIGHTING_OFF   = 5485
CS2_HIGHLIGHTING_ON    = 5487
CS2_CC_DELETEALL       = 2249

# HP bar HUD
COMP_HPBAR_HP         = (303, 5)    # hpbar_hud:hp
COMP_HPBAR_CONTAINER  = (303, 1)    # hpbar_hud:container

# Stat
STAT_SAILING          = 23

# Spyglass XP (capture: 50 raw = 5.0 wiki XP, higher than oddity's 3.5)
SPYGLASS_BASE_XP      = 5.0

# ── Side tab slots on toplevel 161 ────────────────────────────────
# These are the children of toplevel_osrs_stretch that host side tabs.
SIDE_SLOTS = {
    0:  76,   # side0  (combat / sailing_sidepanel)
    1:  77,   # side1  (stats)
    2:  78,   # side2  (side_journal)
    3:  79,   # side3  (inventory)
    4:  80,   # side4  (wornitems)
    5:  81,   # side5  (prayerbook)
    6:  82,   # side6  (magic_spellbook)
    7:  83,   # side7  (side_channels)
    8:  84,   # side8  (account)
    9:  85,   # side9  (friends)
    10: 86,   # side10 (logout)
    11: 87,   # side11 (settings_side)
    12: 88,   # side12 (emote)
    13: 89,   # side13 (music)
}

# Stone indices for if_setevents (disable tab buttons)
# Stones 59–65 = side0–side6 in the stone strip
STONE_SIDE0 = 59
STONE_SIDE6 = 65

# XP drops + orbs children
COMP_XP_DROPS = (161, 9)
COMP_ORBS     = (161, 33)


def _flush(session):
    _flush_varps(session)


def _synth_sound(session, synth_id):
    from api.player_output.output import _synth_sound as _ss
    _ss(session, synth_id)


# ── Camera packets ───────────────────────────────────────────────

def _cam_moveto_v3(session, x, z, height, rate, rate2,
                   height_relative=False):
    """CAM_MOVETO_V3 (147, 9) — rsprot wire:
    p2(z) p1(heightRelative) p1(rate) p2Alt2(height) p2Alt1(x) p1Alt1(rate2)
    """
    buf = JagBuf(capacity=9)
    buf.p2(z)
    buf.p1(1 if height_relative else 0)
    buf.p1(rate)
    buf.p2_alt2(height)
    buf.p2_alt1(x)
    buf.p1_alt1(rate2)
    _pkt(session, ServerProt.CAM_MOVETO_V3, buf.to_bytes(),
         f"CAM_MOVETO_V3({x},{z} h={height} rate={rate},{rate2})")


def _cam_lookat_v3(session, x, z, height, rate, rate2,
                   height_relative=False):
    """CAM_LOOKAT_V3 (144, 9) — rsprot wire:
    p1Alt3(heightRelative) p1Alt2(rate) p2(height) p2Alt3(z) p2(x) p1Alt3(rate2)
    """
    buf = JagBuf(capacity=9)
    buf.p1_alt3(1 if height_relative else 0)
    buf.p1_alt2(rate)
    buf.p2(height)
    buf.p2_alt3(z)
    buf.p2(x)
    buf.p1_alt3(rate2)
    _pkt(session, ServerProt.CAM_LOOKAT_V3, buf.to_bytes(),
         f"CAM_LOOKAT_V3({x},{z} h={height} rate={rate},{rate2})")


def _cam_shake_reset(session):
    """CAM_SHAKE (103, 4) with all zeros = reset shake."""
    buf = JagBuf(capacity=4)
    buf.p1(0)  # axis
    buf.p1(0)  # random
    buf.p1(0)  # amplitude
    buf.p1(0)  # rate
    for axis in range(5):  # axes 0..4
        b = JagBuf(capacity=4)
        b.p1(axis)
        b.p1(0)
        b.p1(0)
        b.p1(0)
        _pkt(session, ServerProt.CAM_SHAKE, b.to_bytes(),
             f"CAM_SHAKE_RESET(axis={axis})")


def _cam_reset(session):
    """CAM_RESET (3, 0) — no payload."""
    _pkt(session, ServerProt.CAM_RESET, b"", "CAM_RESET")


def _cam_unlock(session, unlock=False):
    """CAM_UNLOCK (131, 1) — pboolean."""
    buf = JagBuf(capacity=1)
    buf.pboolean(unlock)
    _pkt(session, ServerProt.CAM_UNLOCK, buf.to_bytes(),
         f"CAM_UNLOCK({unlock})")


def _minimap_toggle(session, state):
    """MINIMAP_TOGGLE (43, 1) — p1(state). 0=normal, 2=disabled."""
    buf = JagBuf(capacity=1)
    buf.p1(state)
    _pkt(session, ServerProt.MINIMAP_TOGGLE, buf.to_bytes(),
         f"MINIMAP_TOGGLE({state})")


def _hide_ops(session, hide=True):
    """Send HIDENPCOPS + HIDELOCOPS + HIDEOBJOPS."""
    for prot, name in ((ServerProt.HIDENPCOPS, "NPC"),
                       (ServerProt.HIDELOCOPS, "LOC"),
                       (ServerProt.HIDEOBJOPS, "OBJ")):
        buf = JagBuf(capacity=1)
        buf.pboolean(hide)
        _pkt(session, prot, buf.to_bytes(), f"HIDE{name}OPS({hide})")


def _if_set_hide(session, comp, hidden):
    """Send IF_SETHIDE for a component."""
    _pkt(session, ServerProt243.IF_SETHIDE,
         build_if_set_hide(comp[0], comp[1], hidden),
         f"IF_SETHIDE({comp[0]}:{comp[1]}={hidden})")


def _if_close(session, parent_child):
    """Close a sub-interface at toplevel_child."""
    _pkt(session, ServerProt243.IF_CLOSESUB,
         build_if_close_sub(161, parent_child),
         f"IF_CLOSESUB(161:{parent_child})")


def _if_open(session, sub_if, parent_child, sub_type=0):
    """Open a sub-interface on toplevel slot.
    sub_type: 0=normal, 1=overlay."""
    _pkt(session, ServerProt243.IF_OPENSUB,
         build_if_open_sub(sub_if, 161, parent_child, sub_type),
         f"IF_OPENSUB({sub_if}→161:{parent_child})")


# ═══════════════════════════════════════════════════════════════════
# CAMERA POSITION DERIVATION
#
# Per-task camera data extracted from rev-239 cache dbrow hint text.
# Heights, distances, and pan rates calibrated from packet captures
# (Wizards' Tower uid=2, Lumbridge Mine uid=19).
# ═══════════════════════════════════════════════════════════════════

from content.skills.sailing.sailing_spyglass_camera_defs import (
    get_spyglass_camera,
)


# ═══════════════════════════════════════════════════════════════════
# CUTSCENE TAB MANAGEMENT
# ═══════════════════════════════════════════════════════════════════

# Tabs to close during cutscene (side indices)
_TABS_TO_CLOSE = [0, 1, 2, 3, 4, 5, 6, 11, 12]

# Tabs to keep open with restricted events
_TABS_KEEP = {
    # side_index: (interface_id, events_mask)
    9:  (429, IfEvent.Op1 | IfEvent.Op2),         # friends
    8:  (109, IfEvent.Op1 | IfEvent.Op2 |
              IfEvent.Op3 | IfEvent.Op4),          # account
    13: (239, IfEvent.Op1),                        # music
}


def _close_cutscene_tabs(session):
    """Close tabs and disable stone events for cutscene mode.
    Capture tick 4 (1986)."""
    from api.player_output.interfaces import build_if_set_events_from_mask

    # Close the tabs that get fully removed
    for side_idx in _TABS_TO_CLOSE:
        child = SIDE_SLOTS.get(side_idx)
        if child is not None:
            _if_close(session, child)

    # Disable stone tab buttons (stones 59–65 = side0–side6)
    for stone in range(STONE_SIDE0, STONE_SIDE6 + 1):
        # set_events with start=-1, end=-1, events=0 = disabled
        _pkt(session, ServerProt243.IF_SETEVENTS_V2,
             build_if_set_events_from_mask(161, stone, -1, -1, 0),
             f"STONE_DISABLE({stone})")

    # Restricted-event tabs: close + reopen with limited events
    for side_idx, (sub_if, events) in _TABS_KEEP.items():
        child = SIDE_SLOTS.get(side_idx)
        if child is not None:
            _if_open(session, sub_if, child)
            _pkt(session, ServerProt243.IF_SETEVENTS_V2,
                 build_if_set_events_from_mask(
                     161, child, 0, 0, events),
                 f"STONE_RESTRICT({side_idx})")

    # Close XP drops
    _if_close(session, COMP_XP_DROPS[1])

    # CS2s
    run_client_script(session, 3932)
    run_client_script(session, CS2_HIGHLIGHTING_OFF)
    run_client_script(session, CS2_SETTINGS_DRAW_DIST)


def _reopen_all_tabs(session):
    """Reopen all side tabs with full events after cutscene.
    Mirrors the login gameframe setup from player_login_process.
    Capture tick 27 (2009)."""
    from api.player_output.interfaces import build_if_set_events_from_mask

    # Side tab interface IDs in order
    _TAB_IFS = {
        0:  937,   # sailing_sidepanel (aboard) or 593 (combat)
        1:  320,   # stats
        2:  629,   # side_journal
        3:  149,   # inventory
        4:  387,   # wornitems
        5:  541,   # prayerbook
        6:  218,   # magic_spellbook
        8:  109,   # account
        9:  429,   # friends
        10: 182,   # logout
        11: 116,   # settings_side
        12: 216,   # emote
        13: 239,   # music
    }

    # Determine side0 interface (sailing_sidepanel if aboard, else combat)
    aboard = getattr(session, "worldentity_ride", None) is not None
    if aboard:
        _TAB_IFS[0] = 937  # sailing_sidepanel

    for side_idx, sub_if in _TAB_IFS.items():
        child = SIDE_SLOTS.get(side_idx)
        if child is not None:
            _if_open(session, sub_if, child)

    # Reopen XP drops + orbs
    _if_open(session, 122, COMP_XP_DROPS[1])
    _if_open(session, 160, COMP_ORBS[1])

    # Inventory events: the login process uses a gameframe_loader
    # call that sets full events. Replicate the exact mask from
    # player_login_process.py's _set_varps_and_tabs rather than
    # constructing it manually here.
    try:
        from api.config.gameframe_loader import GameframeLoader
        # Trigger a tab-events refresh through the normal login path
        # by calling the same if_set_events for inventory that login does.
        from api.player_output.ui_api import if_set_events
        if_set_events(session, (149, 0), 0, 27,
                      IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 |
                      IfEvent.Op4 | IfEvent.Op5 | IfEvent.Op10 |
                      IfEvent.DragTarget | IfEvent.Depth2 |
                      IfEvent.Target | IfEvent.TgtObj |
                      IfEvent.TgtNpc | IfEvent.TgtLoc |
                      IfEvent.TgtPlayer | IfEvent.TgtInv |
                      IfEvent.TgtCom)
    except Exception:
        pass  # worst case: inventory works but drag/drop may need a relog

    # CS2s
    run_client_script(session, CS2_SETTINGS_DRAW_DIST)
    run_client_script(session, CS2_HIGHLIGHTING_ON)

    # Minimap toggle back to normal
    _minimap_toggle(session, 0)


# ═══════════════════════════════════════════════════════════════════
# HELM RELEASE FOR CHARTING (shared with oddity locs)
# ═══════════════════════════════════════════════════════════════════

def release_helm_for_charting(session):
    """Immediate single-tick helm release used by all charting
    interactions (oddity locs, spyglass, sealed crate clicks while
    aboard).

    Combines _stop_navigating + _stop_t1 into one tick.
    Capture evidence: chart_corpse.txt tick 1020.
    """
    from content.skills.sailing.sailing_helm import (
        _send_reset_interaction_mode,
        _send_set_interaction_mode,
        _we_sail_block, _play_sail_anims,
        _instance_coord, _flush_varps as _helm_flush,
        _synth_sound as _helm_synth,
    )
    from content.skills.sailing.sailing_defs import (
        VB_BOAT_FACILITY_LOCKEDIN, VB_SIDEPANEL_MOVE_MODE,
        VB_SIDEPANEL_PLAYER_AT_HELM, VB_SIDEPANEL_HELM_STATUS,
        VB_SIDEPANEL_SAIL_BUTTON, CS2_SCRIPT8778,
        INTERACTION_WORLD_DEFAULT, TILE_MODE_WALK, ENTITY_MODE_ALL,
        MOVE_MODE_FULL, MOVE_MODE_HALF,
    )
    from content.skills.sailing.sailing_trim import cancel_trim
    from net.worldentity_info import get_live_boat

    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or region is None:
        return

    cancel_trim(session)

    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)

    # Interaction mode reset
    we_ride = getattr(session, "worldentity_ride", None)
    if we_ride is not None:
        _send_reset_interaction_mode(session, we_ride[0])
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_WALK, ENTITY_MODE_ALL)
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_WALK, ENTITY_MODE_ALL)

    # All varbits in one tick (immediate mode)
    session.varps.set_varbit(VB_BOAT_FACILITY_LOCKEDIN, 0)
    session.varps.set_varbit(VB_BUSY, 1)
    session.varps.set_varbit(VB_SIDEPANEL_MOVE_MODE, 0)
    session.varps.set_varbit(VB_SIDEPANEL_PLAYER_AT_HELM, 0)
    session.varps.set_varbit(VB_SIDEPANEL_HELM_STATUS, 1)
    session.varps.set_varbit(VB_SIDEPANEL_SAIL_BUTTON, 0)
    _helm_flush(session)

    # Appearance refresh + seq reset
    session.player_info_state.set_sequence(-1)

    # Sail teardown based on current speed
    boat_type = session.sailing_boat_type
    sail = boat_type.sail
    helm = boat_type.helm

    if mode == MOVE_MODE_FULL:
        ftd_offset, ftd_plain = sail.anim_full_to_down
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", sail.linen_tile, ftd_offset),
            ("anim", sail.wood_tile, ftd_plain),
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
        _helm_synth(session, sail.synth_sails_down)
    elif mode == MOVE_MODE_HALF:
        htd_offset, htd_plain = sail.anim_half_to_down
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", sail.linen_tile, htd_offset),
            ("anim", sail.wood_tile, htd_plain),
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
        _helm_synth(session, sail.synth_stop)
    else:
        _we_sail_block(session, region, [
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])

    _helm_synth(session, helm.synth_release)

    # Update boat state
    boat.at_helm = False
    boat.target_speed = 0
    boat.reverse = False

    # SL6a registry update
    _rec = get_live_boat(boat.we_index)
    if _rec is not None:
        _rec.sails_up = False

    run_client_script(session, CS2_SCRIPT8778, "", 0, "", 1)

    logger.debug(f"[{session.username}] Helm released for charting "
                 f"(was mode {mode})")


# ═══════════════════════════════════════════════════════════════════
# SPYGLASS PROXIMITY CHECK
# ═══════════════════════════════════════════════════════════════════

def _find_nearby_spyglass_task(session):
    """Find an uncompleted spyglass task within interaction range of
    the player's current position. Returns (task_id, task_data) or
    (None, None)."""
    from content.skills.sailing.sailing_charting_defs import (
        tasks_by_loc, get_task,
    )

    # session.x/z are instance-space (~15939,7492) when aboard.
    # The boat's root-world position is in worldentity_ride.
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        px, pz = ride[1], ride[2]
    else:
        px = getattr(session, "x", 0)
        pz = getattr(session, "z", 0)
    candidates = tasks_by_loc(LOC_SPYGLASS_MARKER)
    if not candidates:
        return None, None

    # Use a wider tolerance since the player is aboard the boat,
    # and the loc is in the world (not on the boat deck).
    # The boat can be up to ~10 tiles from the loc.
    tolerance = 20
    best_id = None
    best_dist = 999999

    for tid in candidates:
        task = get_task(tid)
        if task is None:
            continue
        varbit = task[0]
        tx, tz = task[4]
        dx = abs(px - tx)
        dz = abs(pz - tz)
        if dx > tolerance or dz > tolerance:
            continue
        # Already completed?
        if session.varps.get_varbit(varbit) != 0:
            continue
        dist = dx + dz
        if dist < best_dist:
            best_dist = dist
            best = task
            best_id = tid

    if best_id is not None:
        return best_id, get_task(best_id)
    return None, None


# ═══════════════════════════════════════════════════════════════════
# SPYGLASS CUTSCENE — TICK SEQUENCE
# ═══════════════════════════════════════════════════════════════════

def _on_spyglass_use(session, slot=-1, obj_id=-1, op=-1, **_):
    """held_op1 on sailing_charting_spyglass (31803).
    Tick 0: validate + helm release + queue the sequence."""
    # Must be aboard
    if getattr(session, "worldentity_ride", None) is None:
        mes(session, "You need to be on your boat to use the spyglass.")
        return

    # Must be near a spyglass charting loc
    task_id, task_data = _find_nearby_spyglass_task(session)
    if task_data is None:
        mes(session, "There's nothing interesting to chart from here.")
        return

    # Level check
    level = task_data[6]
    if session.stats[STAT_SAILING][0] < level:
        mes(session, f"You need a Sailing level of {level} to chart this.")
        return

    # Already busy?
    if session.varps.get_varbit(VB_BUSY) != 0:
        return

    # ── Tick 0: Helm release ─────────────────────────────────────
    from content.skills.sailing.sailing_defs import VB_BOAT_FACILITY_LOCKEDIN
    was_navigating = (session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) != 0)

    if was_navigating:
        release_helm_for_charting(session)
    else:
        # Even if not navigating, set busy
        _set_varbit(session, VB_BUSY, 1)
        _flush(session)

    _synth_sound(session, 10793)  # helm release sound

    # Store task data on session for the sequence
    session._spyglass_task_id = task_id
    session._spyglass_task_data = task_data

    # Camera positions from per-task cache data + capture calibration
    cam_x, cam_z, cam_h, look_x, look_z, look_h = \
        get_spyglass_camera(task_id, task_data[4])
    session._spyglass_cam = (cam_x, cam_z, cam_h,
                              look_x, look_z, look_h)

    logger.info(f"[{session.username}] Spyglass: task {task_id}, "
                f"cam=({cam_x},{cam_z},h={cam_h})")

    # Queue tick 1
    queue_action(session, 1, _spyglass_tick1)


def _spyglass_tick1(session):
    """Tick 1: Telescope animation."""
    session.player_info_state.set_sequence(SEQ_TELESCOPE)
    queue_action(session, 1, _spyglass_tick2)


def _spyglass_tick2(session):
    """Tick 2: Fade to black."""
    # Clear fade text
    from api.player_output.interfaces import build_if_set_text
    _pkt(session, ServerProt243.IF_SETTEXT,
         build_if_set_text(COMP_FADE_MSG[0], COMP_FADE_MSG[1], ""),
         "FADE_TEXT_CLEAR")

    # Open fade overlay on atmosphere slot
    _open_sub(session, IF_FADE_OVERLAY,
              COMP_OVERLAY_ATMO[0], COMP_OVERLAY_ATMO[1],
              SUB_OVERLAY, "fade_to_black")

    # Fade: transparent → opaque (alpha 255→0 in OSRS convention)
    run_client_script(session, CS2_FADE_OVERLAY, 0, 255, 0, 0, 50)

    # Hide HP bar
    _if_set_hide(session, COMP_HPBAR_HP, True)
    # CC_DELETEALL on hpbar container
    run_client_script(session, CS2_CC_DELETEALL,
                      (COMP_HPBAR_CONTAINER[0] << 16 |
                       COMP_HPBAR_CONTAINER[1]))

    queue_action(session, 2, _spyglass_tick4)


def _spyglass_tick4(session):
    """Tick 4: Enter cutscene mode — varbits, hide ops, close tabs,
    initial camera snap."""
    # Cutscene varbits
    _set_varbit(session, VB_FOV_CLAMP, 3)
    _set_varbit(session, VB_CUTSCENE_STATUS, 1)
    _set_varbit(session, VB_MINIMAP_STATE, 2)
    _set_varbit(session, VB_GRAVESTONE_HIDE, 1)
    _set_varbit(session, VB_DRAW_DIST_OVERRIDE, 1)
    _set_varbit(session, VB_ROOFTOP_OVERRIDE, 1)
    _flush(session)

    # Area sounds override (these are varps, not varbits)
    _set_varp(session, VP_OPT_AREASOUNDS_OVERRIDE, 100)
    _set_varp(session, VP_AREASOUNDS_OVERRIDE, 1)
    _flush(session)

    # Hide entity ops
    _hide_ops(session, True)

    # Reset camera shake
    _cam_shake_reset(session)

    # Close side tabs
    _close_cutscene_tabs(session)

    # Camera snap (rate 232 = near-instant)
    cam = session._spyglass_cam
    cam_x, cam_z, cam_h, look_x, look_z, look_h = cam
    _cam_moveto_v3(session, cam_x, cam_z, cam_h, 232, 100)
    _cam_lookat_v3(session, look_x, look_z, look_h, 232, 100)

    # Disable minimap
    _minimap_toggle(session, 2)

    queue_action(session, 2, _spyglass_tick6)


def _spyglass_tick6(session):
    """Tick 6: Open spyglass border overlay (IF 936) and fade it in."""
    # Open spyglass border on atmosphere slot (replaces fade_overlay)
    _open_sub(session, IF_SPYGLASS_BORDER,
              COMP_OVERLAY_ATMO[0], COMP_OVERLAY_ATMO[1],
              SUB_OVERLAY, "spyglass_border")

    # Fade the border in: 0→255 on the fade component
    run_client_script(session, CS2_FADE_COMPONENT,
                      0, 255, 50,
                      (COMP_SPYGLASS_FADE[0] << 16 |
                       COMP_SPYGLASS_FADE[1]))

    queue_action(session, 2, _spyglass_tick8)


def _spyglass_tick8(session):
    """Tick 8: Camera pan start — slow approach."""
    cam = session._spyglass_cam
    cam_x, cam_z, cam_h, look_x, look_z, look_h = cam
    _cam_moveto_v3(session, cam_x, cam_z, cam_h, 10, 20)
    _cam_lookat_v3(session, look_x, look_z, look_h, 1, 20)
    queue_action(session, 4, _spyglass_tick12)


def _spyglass_tick12(session):
    """Tick 12: Camera pan mid — rise + eastward shift."""
    cam = session._spyglass_cam
    cam_x, cam_z, cam_h, look_x, look_z, look_h = cam
    # Rise 500 units, shift lookat east by 5 and up by 400
    _cam_moveto_v3(session, cam_x, cam_z, cam_h + 500, 10, 20)
    _cam_lookat_v3(session, look_x + 5, look_z, look_h + 400, 1, 20)
    queue_action(session, 6, _spyglass_tick18)


def _spyglass_tick18(session):
    """Tick 18: Camera pan final — settle back."""
    cam = session._spyglass_cam
    cam_x, cam_z, cam_h, look_x, look_z, look_h = cam
    # Settle to base height, continue east shift
    _cam_moveto_v3(session, cam_x, cam_z, cam_h, 10, 20)
    _cam_lookat_v3(session, look_x + 10, look_z, look_h, 1, 20)
    queue_action(session, 6, _spyglass_tick24)


def _spyglass_tick24(session):
    """Tick 24: Fade out the spyglass border overlay."""
    run_client_script(session, CS2_FADE_COMPONENT,
                      255, 0, 50,
                      (COMP_SPYGLASS_FADE[0] << 16 |
                       COMP_SPYGLASS_FADE[1]))
    queue_action(session, 3, _spyglass_tick27)


def _spyglass_tick27(session):
    """Tick 27: Exit cutscene mode — restore varbits, tabs, camera."""
    # Restore cutscene varbits
    _set_varbit(session, VB_ROOFTOP_OVERRIDE, 0)
    _set_varbit(session, VB_MINIMAP_STATE, 0)
    _set_varbit(session, VB_FOV_CLAMP, 0)
    _set_varbit(session, VB_CUTSCENE_STATUS, 0)
    _set_varbit(session, VB_GRAVESTONE_HIDE, 0)
    _set_varbit(session, VB_DRAW_DIST_OVERRIDE, 0)
    _flush(session)

    # Restore area sounds
    _set_varp(session, VP_OPT_AREASOUNDS_OVERRIDE, 0)
    _set_varp(session, VP_AREASOUNDS_OVERRIDE, 0)
    _flush(session)

    # Unhide entity ops
    _hide_ops(session, False)

    # Camera restore
    _cam_unlock(session, False)
    _cam_reset(session)

    # Reopen all tabs
    _reopen_all_tabs(session)

    # Fade from black
    from api.player_output.interfaces import build_if_set_text
    _pkt(session, ServerProt243.IF_SETTEXT,
         build_if_set_text(COMP_FADE_MSG[0], COMP_FADE_MSG[1], ""),
         "FADE_TEXT_CLEAR_EXIT")
    _open_sub(session, IF_FADE_OVERLAY,
              COMP_OVERLAY_ATMO[0], COMP_OVERLAY_ATMO[1],
              SUB_OVERLAY, "fade_from_black")
    # Fade: opaque → transparent
    run_client_script(session, CS2_FADE_OVERLAY, 0, 0, 0, 255, 50)

    queue_action(session, 2, _spyglass_tick29)


def _spyglass_tick29(session):
    """Tick 29: Charting completion — varbit, messages, XP, notification."""
    task_id = getattr(session, "_spyglass_task_id", None)
    task_data = getattr(session, "_spyglass_task_data", None)
    if task_id is None or task_data is None:
        _set_varbit(session, VB_BUSY, 0)
        _flush(session)
        return

    # Delegate to the standard charting completion (root-world coords)
    from content.skills.sailing.sailing_charting import _complete_chart_task
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        px, pz = ride[1], ride[2]
    else:
        px = getattr(session, "x", 0)
        pz = getattr(session, "z", 0)
    _complete_chart_task(session, task_id, loc_x=px, loc_z=pz)

    # Clear busy
    _set_varbit(session, VB_BUSY, 0)
    _flush(session)

    # Close fade overlay
    _if_close(session, COMP_OVERLAY_ATMO[1])

    # Cleanup session state
    session._spyglass_task_id = None
    session._spyglass_task_data = None
    session._spyglass_cam = None

    logger.info(f"[{session.username}] Spyglass: task {task_id} complete")


# ═══════════════════════════════════════════════════════════════════
# SPYGLASS EXAMINE (held_op3) — description objectbox
#
# Capture: looking_glass.txt tick 1596:
#   if_buttonx inventory:items (149:0) sub=13 obj=31803 op=3
#   busy=1
#   objectbox with description text
#   resume_pausebutton → busy=0
# ═══════════════════════════════════════════════════════════════════

_SPYGLASS_DESC = (
    "This spyglass can be used to observe specific points of<br>"
    "interest throughout the seas. These observations will<br>"
    "then be added to your sea charts."
)


def _on_spyglass_examine(session, slot=-1, obj_id=-1, op=-1, **_):
    """held_op3 on spyglass → description objectbox."""
    from api.player_output.ui_api import (
        _open_sub, if_set_events, SUB_MODAL,
    )
    from api.player_output.interfaces import (
        build_if_set_text, build_if_set_object,
        build_if_set_events_from_mask, IfEvent,
    )

    # Set busy while the objectbox is showing
    _set_varbit(session, VB_BUSY, 1)
    _flush(session)

    # Open objectbox on chatmodal
    run_client_script(session, 2379)  # toplevel_chatbox_resetbackground
    _open_sub(session, 193, 162, 567, SUB_MODAL, "spyglass_objectbox")

    # Configure objectbox
    run_client_script(session, 2868, "Click here to continue")
    _pkt(session, ServerProt243.IF_SETEVENTS_V2,
         build_if_set_events_from_mask(193, 0, 0, 1, IfEvent.PauseButton),
         "OBJECTBOX_EVENTS")
    _pkt(session, ServerProt243.IF_SETOBJECT,
         build_if_set_object(193, 1, OBJ_SPYGLASS, 400),
         "OBJECTBOX_ITEM")
    _pkt(session, ServerProt243.IF_SETTEXT,
         build_if_set_text(193, 2, _SPYGLASS_DESC),
         "OBJECTBOX_TEXT")

    # The resume_pausebutton handler needs to clear busy.
    # Store a flag so the generic pausebutton handler knows.
    session._spyglass_objectbox_pending = True


# ═══════════════════════════════════════════════════════════════════
# REGISTRATION
# ═══════════════════════════════════════════════════════════════════

def register_spyglass(bus, server):
    """Wire spyglass handlers onto the event bus.

    Client op=2 → held_op1 (BUTTON_OP_TO_HELD_OP subtracts 1)
    Client op=3 → held_op2
    """
    # held_op1 = "Look-through" → spyglass cutscene
    bus.subscribe("held_op1", OBJ_SPYGLASS, _on_spyglass_use)
    # held_op2 = "Read" → description objectbox
    bus.subscribe("held_op2", OBJ_SPYGLASS, _on_spyglass_examine)
    logger.info("Sailing spyglass: held_op1 + held_op2 registered "
                f"(obj {OBJ_SPYGLASS})")
