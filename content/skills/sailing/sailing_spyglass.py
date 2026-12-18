from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import partial

from api.config.gameframe_loader import SIDE_SLOTS, TAB_OVERLAYS
from api.config import refs
from api.sailing.boat_manager import RideContext
from api.sailing.charting_tables import ChartDescriptor, ChartingTables, ChartType, ChartToolSlot, SpyglassView
from api.stats.stats import STAT_SAILING
from api.player_output.ui_api import (
    if_close_sub, if_open_overlay, if_set_events, if_set_hide, run_client_script, mes, overlay_at,
)
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps, _synth_sound
from .sailing_sidepanel import deck_owner, open_sidepanel
from .sailing_defs import IF_COMBAT_INTERFACE, SLOT_SIDE0, SLOT_STONE0, VB_SIDEPANEL_VISIBLE
from net import effect_codecs as effects, interface_output
from net import player_codecs as player_packets
from engine.game.player_queue import queue_action
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _set_varp, _minimap_toggle,
)

logger = logging.getLogger("rsprox.sailing.spyglass")


# Sequences
SEQ_TELESCOPE         = 13301   # human_sailing_charting_telescope01
SEQ_CHARTING_WRITE    = 13302   # human_sailing_charting_writing01

# Fade overlay
IF_FADE_OVERLAY       = refs.interfaces.fade_overlay
COMP_FADE_MSG         = refs.components.fade_overlay_message
COMP_OVERLAY_ATMO     = refs.components.toplevel_osrs_stretch_overlay_atmosphere    # toplevel_osrs_stretch:overlay_atmosphere
CS2_FADE_OVERLAY      = refs.client_scripts.fade_overlay

# Spyglass telescope border overlay
IF_SPYGLASS_BORDER    = refs.interfaces.sailing_spyglass
COMP_SPYGLASS_FADE    = refs.components.sailing_spyglass_fade
CS2_FADE_COMPONENT    = refs.client_scripts.fade_component

# Cutscene varbits
VB_FOV_CLAMP          = refs.varbits.fov_clamp
VB_CUTSCENE_STATUS    = refs.varbits.cutscene_status
VB_MINIMAP_STATE      = refs.varbits.minimap_state
VB_GRAVESTONE_HIDE    = refs.varbits.gravestone_tli_hide
VB_DRAW_DIST_OVERRIDE = refs.varbits.draw_distance_max_override
VB_ROOFTOP_OVERRIDE   = refs.varbits.option_hide_rooftops_override
# Cutscene varps (varp IDs, set via set_varp directly)
VP_AREASOUNDS_OVERRIDE     = refs.varps.areasounds_override
VP_OPT_AREASOUNDS_OVERRIDE = refs.varps.option_areasounds_override

# Busy flag
VB_BUSY               = refs.varbits.busy

# Sounds
SYNTH_CHARTING        = 11166

# CS2 scripts
CS2_HIDE_POPUP        = refs.client_scripts.sailing_log_hide_popup
CS2_SETTINGS_DRAW_DIST = refs.client_scripts.settings_set_draw_distance
CS2_HIGHLIGHTING_OFF   = refs.client_scripts.highlighting_off
CS2_HIGHLIGHTING_ON    = refs.client_scripts.highlighting_on
CS2_CC_DELETEALL       = refs.client_scripts.cc_deleteall

# HP bar HUD
COMP_HPBAR_HP         = refs.components.hpbar_hud_hp    # hpbar_hud:hp
COMP_HPBAR_CONTAINER  = refs.components.hpbar_hud_container    # hpbar_hud:container

COMP_XP_DROPS = refs.components.toplevel_osrs_stretch_xp_drops
CUTSCENE_TABS = (0, 1, 2, 3, 4, 5, 6, 11, 12)
RESTRICTED_TABS = {
    9: IfEvent.Op1 | IfEvent.Op2,
    8: IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4,
    13: IfEvent.Op1,
}
TAB_STONES = (
    SLOT_STONE0,
    refs.components.toplevel_osrs_stretch_stone1,
    refs.components.toplevel_osrs_stretch_stone2,
    refs.components.toplevel_osrs_stretch_stone3,
    refs.components.toplevel_osrs_stretch_stone4,
    refs.components.toplevel_osrs_stretch_stone5,
    refs.components.toplevel_osrs_stretch_stone6,
)


def _cam_moveto_v3(session, x, z, height, rate, rate2,
                   height_relative=False):
    _pkt(session, *effects.camera_move(x, z, height, rate, rate2, height_relative),
         f"CAM_MOVETO_V3({x},{z} h={height} rate={rate},{rate2})")


def _cam_lookat_v3(session, x, z, height, rate, rate2,
                   height_relative=False):
    _pkt(session, *effects.camera_look(x, z, height, rate, rate2, height_relative),
         f"CAM_LOOKAT_V3({x},{z} h={height} rate={rate},{rate2})")


def _cam_shake_reset(session):
    """Clear camera shake on each axis."""
    for axis in range(5):  # axes 0..4
        _pkt(session, *effects.camera_shake_reset(axis),
             f"CAM_SHAKE_RESET(axis={axis})")


def _cam_reset(session):
    """Reset the camera."""
    _pkt(session, *effects.camera_reset(), "CAM_RESET")


def _cam_unlock(session, unlock=False):
    """Update the camera unlock flag."""
    _pkt(session, *effects.camera_unlock(unlock),
         f"CAM_UNLOCK({unlock})")


def _hide_ops(session, hide=True):
    """Send HIDENPCOPS + HIDELOCOPS + HIDEOBJOPS."""
    for packet, payload, name in player_packets.operation_visibility(hide):
        _pkt(session, packet, payload, f"{name}({hide})")


def _close_cutscene_tabs(session):
    for index in CUTSCENE_TABS:
        if_close_sub(session, SIDE_SLOTS[index])
    for stone in TAB_STONES:
        if_set_events(session, stone, -1, -1, 0)
    for index, mask in RESTRICTED_TABS.items():
        if_set_events(session, SIDE_SLOTS[index], 0, 0, mask)
    if_close_sub(session, COMP_XP_DROPS)
    run_client_script(session, refs.client_scripts.music_now_playing_text)
    run_client_script(session, CS2_HIGHLIGHTING_OFF)
    run_client_script(session, CS2_SETTINGS_DRAW_DIST)


def _reopen_all_tabs(session):
    owner = deck_owner(session)
    if owner is not None and session.varps.get_varbit(VB_SIDEPANEL_VISIBLE):
        open_sidepanel(session, owner)
    else:
        if_open_overlay(session, IF_COMBAT_INTERFACE, SLOT_SIDE0)
        if_set_events(session, SLOT_STONE0, -1, -1, IfEvent.Op1)

    for group, index, _ in TAB_OVERLAYS:
        if index != 0 and index in CUTSCENE_TABS:
            if_open_overlay(session, group, SIDE_SLOTS[index])
    for index in RESTRICTED_TABS:
        if_set_events(session, SIDE_SLOTS[index], 0, 0, 0)
    for index, stone in enumerate(TAB_STONES[1:], 1):
        mask = IfEvent.Op1 | IfEvent.Op2 if index in (5, 6) else IfEvent.Op1
        if_set_events(session, stone, -1, -1, mask)
    if session.varps.get_varbit(refs.varbits.xpdrops_enabled):
        if_open_overlay(session, refs.interfaces.xp_drops, COMP_XP_DROPS)

    run_client_script(session, CS2_SETTINGS_DRAW_DIST)
    run_client_script(session, CS2_HIGHLIGHTING_ON)
    _minimap_toggle(session, 0)


def release_helm_for_charting(session):
    """Charting releases the helm and marks the player busy on the same tick."""
    from content.skills.sailing.sailing_helm import _stop_navigating

    _stop_navigating(session, {}, charting=True)


def _find_nearby_spyglass_task(session, tables: ChartingTables):
    """Find an uncompleted spyglass task within interaction range of
    the player's current position. Returns (task_id, task_data) or
    (None, None)."""
    from content.skills.sailing.sailing_charting import match_chart_task

    # Aboard, the ride carries the root-world position (rather than the
    # player's instance-space tile).
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        px, pz = ride[1], ride[2]
    else:
        px = getattr(session, "x", 0)
        pz = getattr(session, "z", 0)
    candidates = tuple(sorted(tables.charts_by_type.get(ChartType.SPYGLASS, ())))
    chart = match_chart_task(candidates, px, pz, session, tables=tables, tolerance=SPYGLASS_TOLERANCE)
    if chart is not None:
        return chart.unique_id, chart
    return None, None

SPYGLASS_TOLERANCE = 20
_OVERRIDE_BITS = (VB_FOV_CLAMP, VB_CUTSCENE_STATUS, VB_MINIMAP_STATE,
                  VB_GRAVESTONE_HIDE, VB_DRAW_DIST_OVERRIDE, VB_ROOFTOP_OVERRIDE)
_OVERRIDE_VARPS = (VP_OPT_AREASOUNDS_OVERRIDE, VP_AREASOUNDS_OVERRIDE)


@dataclass
class SpyglassSequence:
    context: RideContext
    task_id: int
    task: ChartDescriptor
    view: SpyglassView
    tables: ChartingTables
    varbits: dict
    varps: dict
    faded: bool = False
    entered: bool = False
    view_tick: int = 0

    def matches(self, session):
        if not self.context.matches(session):
            return False
        _, px, pz, _ = session.worldentity_ride
        tx, tz = self.task.interaction.location
        return max(abs(px - tx), abs(pz - tz)) <= SPYGLASS_TOLERANCE

    def restore_overrides(self, session):
        for key, value in self.varbits.items():
            _set_varbit(session, key, value)
        for key, value in self.varps.items():
            _set_varp(session, key, value)


def _leave_cutscene(session, sequence, *, saving=False):
    sequence.restore_overrides(session)
    sequence.entered = False
    if saving:
        return
    _flush_varps(session)
    _hide_ops(session, False)
    _cam_unlock(session, False)
    _cam_reset(session)
    _reopen_all_tabs(session)


def _finish_spyglass(session, sequence, *, saving=False):
    if getattr(session, "_spyglass_sequence", None) is not sequence:
        return
    session._spyglass_sequence = None
    if sequence.entered:
        _leave_cutscene(session, sequence, saving=saving)
    _set_varbit(session, VB_BUSY, 0)
    if not saving:
        _flush_varps(session)
        if sequence.faded and overlay_at(session, COMP_OVERLAY_ATMO) in (IF_FADE_OVERLAY, IF_SPYGLASS_BORDER):
            if_close_sub(session, COMP_OVERLAY_ATMO)


def cancel_spyglass_for_save(session):
    """Restore transient overrides before character varps are serialized."""
    sequence = getattr(session, "_spyglass_sequence", None)
    if sequence is not None:
        _finish_spyglass(session, sequence, saving=True)


def _queue_spyglass(session, ticks, callback):
    sequence = session._spyglass_sequence

    def advance(s):
        if getattr(s, "_spyglass_sequence", None) is not sequence:
            return
        if not getattr(s, "logged_in", True):
            _finish_spyglass(s, sequence, saving=True)
            return
        if not sequence.matches(s):
            _finish_spyglass(s, sequence)
            return
        try:
            callback(s)
        except Exception:
            _finish_spyglass(s, sequence)
            raise

    queue_action(session, ticks, advance)


def _on_spyglass_use(session, slot=-1, obj_id=-1, op=-1, *, tables: ChartingTables, **_):
    """held_op1 on sailing_charting_spyglass (31803).
    Tick 0: validate + helm release + queue the sequence."""
    # Must be aboard
    if getattr(session, "worldentity_ride", None) is None:
        mes(session, "You need to be on your boat to use the spyglass.")
        return

    context = RideContext.capture(session)
    if context is None or getattr(session, "_spyglass_sequence", None) is not None:
        return

    # Must be near a spyglass charting loc
    task_id, task_data = _find_nearby_spyglass_task(session, tables)
    if task_data is None:
        mes(session, "There's nothing interesting to chart from here.")
        return

    # Level check
    level = task_data.interaction.required_level
    if session.stats[STAT_SAILING][0] < level:
        mes(session, f"You need a Sailing level of {level} to chart this.")
        return

    # Already busy?
    if session.varps.get_varbit(VB_BUSY) != 0:
        return

    view = task_data.view
    if view is None:
        raise RuntimeError(f"Chart {task_id} missing resolved spyglass view")
    session._spyglass_sequence = SpyglassSequence(
        context, task_id, task_data, view, tables,
        {key: session.varps.get_varbit(key) for key in _OVERRIDE_BITS},
        {key: session.varps.get_varp(key) for key in _OVERRIDE_VARPS},
    )

    # ── Tick 0: Helm release ─────────────────────────────────────
    from content.skills.sailing.sailing_defs import VB_BOAT_FACILITY_LOCKEDIN
    was_navigating = (session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) != 0)

    if was_navigating:
        release_helm_for_charting(session)
    else:
        # Even if not navigating, set busy
        _set_varbit(session, VB_BUSY, 1)
        _flush_varps(session)
        _synth_sound(session, 10793)

    logger.info(f"[{session.username}] Spyglass: task {task_id}")

    # Queue tick 1
    _queue_spyglass(session, 1, _spyglass_tick1)


def _spyglass_tick1(session):
    """Tick 1: Telescope animation."""
    session.player_info_state.set_sequence(SEQ_TELESCOPE)
    _queue_spyglass(session, 1, _spyglass_tick2)


def _spyglass_tick2(session):
    """Tick 2: Fade to black."""
    session._spyglass_sequence.faded = True
    # Clear fade text
    _pkt(session, *interface_output.set_text(COMP_FADE_MSG[0], COMP_FADE_MSG[1], ""),
         "FADE_TEXT_CLEAR")

    # Open fade overlay on atmosphere slot
    if_open_overlay(session, IF_FADE_OVERLAY, COMP_OVERLAY_ATMO)

    # Fade: transparent → opaque (alpha 255→0 in OSRS convention)
    run_client_script(session, CS2_FADE_OVERLAY, 0, 255, 0, 0, 50)

    # Hide HP bar
    if_set_hide(session, COMP_HPBAR_HP, True)
    # CC_DELETEALL on hpbar container
    run_client_script(session, CS2_CC_DELETEALL,
                      (COMP_HPBAR_CONTAINER[0] << 16 |
                       COMP_HPBAR_CONTAINER[1]))

    _queue_spyglass(session, 2, _spyglass_tick4)


def _spyglass_tick4(session):
    """Tick 4: Enter cutscene mode — varbits, hide ops, close tabs,
    initial camera snap."""
    session._spyglass_sequence.entered = True
    # Cutscene varbits
    _set_varbit(session, VB_FOV_CLAMP, 3)
    _set_varbit(session, VB_CUTSCENE_STATUS, 1)
    _set_varbit(session, VB_MINIMAP_STATE, 2)
    _set_varbit(session, VB_GRAVESTONE_HIDE, 1)
    _set_varbit(session, VB_DRAW_DIST_OVERRIDE, 1)
    _set_varbit(session, VB_ROOFTOP_OVERRIDE, 1)
    _flush_varps(session)

    # Area sounds override (these are varps, not varbits)
    _set_varp(session, VP_OPT_AREASOUNDS_OVERRIDE, 100)
    _set_varp(session, VP_AREASOUNDS_OVERRIDE, 1)
    _flush_varps(session)

    # Hide entity ops
    _hide_ops(session, True)

    # Reset camera shake
    _cam_shake_reset(session)

    # Close side tabs
    _close_cutscene_tabs(session)

    # The reference sends actual captured packets in order, including
    # views whose first shot has no look-at packet.
    _shoot_view(session, 0)
    _minimap_toggle(session, 2)
    _queue_next_view_event(session)


def _shoot_view(session, tick):
    for shot in session._spyglass_sequence.view.shots:
        if shot.tick == tick:
            send = _cam_moveto_v3 if shot.kind == "moveto" else _cam_lookat_v3
            send(session, shot.x, shot.z, shot.height, shot.rate, shot.rate2)


def _queue_next_view_event(session):
    sequence = session._spyglass_sequence
    events = {2, sequence.view.fade_out, *(shot.tick for shot in sequence.view.shots)}
    next_tick = min(tick for tick in events if tick > sequence.view_tick)

    def advance(s):
        sequence.view_tick = next_tick
        _shoot_view(s, next_tick)
        if next_tick == 2:
            if_open_overlay(s, IF_SPYGLASS_BORDER, COMP_OVERLAY_ATMO)
            run_client_script(s, CS2_FADE_COMPONENT, 0, 255, 50,
                              (COMP_SPYGLASS_FADE[0] << 16 | COMP_SPYGLASS_FADE[1]))
        if next_tick == sequence.view.fade_out:
            run_client_script(s, CS2_FADE_COMPONENT, 255, 0, 50,
                              (COMP_SPYGLASS_FADE[0] << 16 | COMP_SPYGLASS_FADE[1]))
            _queue_spyglass(s, 3, _restore_spyglass)
        else:
            _queue_next_view_event(s)

    _queue_spyglass(session, next_tick - sequence.view_tick, advance)


def _restore_spyglass(session):
    _leave_cutscene(session, session._spyglass_sequence)
    _pkt(session, *interface_output.set_text(COMP_FADE_MSG[0], COMP_FADE_MSG[1], ""),
         "FADE_TEXT_CLEAR_EXIT")
    if_open_overlay(session, IF_FADE_OVERLAY, COMP_OVERLAY_ATMO)
    # Fade: opaque → transparent
    run_client_script(session, CS2_FADE_OVERLAY, 0, 0, 0, 255, 50)

    _queue_spyglass(session, 2, _complete_spyglass)


def _complete_spyglass(session):
    """Charting completion after the view has been restored."""
    sequence = session._spyglass_sequence
    from content.skills.sailing.sailing_charting import _complete_chart_task

    _, px, pz, _ = session.worldentity_ride
    try:
        _complete_chart_task(session, sequence.task_id, tables=sequence.tables, loc_x=px, loc_z=pz)
        logger.info(f"[{session.username}] Spyglass: task {sequence.task_id} complete")
    finally:
        _finish_spyglass(session, sequence)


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


def _on_spyglass_examine(session, slot=-1, obj_id=-1, op=-1, *, spyglass: int, **_):
    """held_op3 on spyglass → description objectbox."""
    from api.player_output.dialogs import item_statement

    _set_varbit(session, VB_BUSY, 1)
    _flush_varps(session)

    def finish():
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)

    item_statement(session, spyglass, _SPYGLASS_DESC, finish, announce=False)


def register_spyglass(bus, server):
    """Wire spyglass handlers onto the event bus.

    Client op=2 → held_op1 (BUTTON_OP_TO_HELD_OP subtracts 1)
    Client op=3 → held_op2
    """
    tables = server.sailing_content.charting
    spyglass, = tables.tools_by_slot[ChartToolSlot.SPYGLASS].items
    # held_op1 = "Look-through" → spyglass cutscene
    bus.subscribe("held_op1", spyglass, partial(_on_spyglass_use, tables=tables))
    # held_op2 = "Read" → description objectbox
    bus.subscribe("held_op2", spyglass, partial(_on_spyglass_examine, spyglass=spyglass))
    logger.info("Sailing spyglass: held_op1 + held_op2 registered "
                f"(obj {spyglass})")
