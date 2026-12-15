"""
content/skills/sailing/sailing_charting.py — Captain's log + sea chart tasks.

Captain's Log (IF 935):
  - Open via iop3 ("View-charts") or iop4 ("View-tasks") on sailing_log (31986)
  - Two tabs: charting (tab=0) and tasks (tab=1), switched by 935:7 clicks
  - Task slot selection via 935:16 clicks → varbit 19135
  - All rendering is client-side CS2 — server only opens the interface,
    sets tab/slot varbits, and enables click events.

Sea Chart Tasks (358 collectibles):
  - Spyglass, sealed crate, current duck, oddity locs + mermaid/weather NPCs
  - On interaction: match by loc/NPC ID + world coordinate → find the task
  - Check sailing level, set completion varbit, award XP, game message

Capture evidence:
  - captains_log.txt: full open/tab/slot click sequence (ticks 1102–1175)
  - CS2 8664 (sailing_log_redraw), 8702 (charting list), 8706 (info panel),
    8707 (task list), 8709 (hide popup) — all client-side rendering

Install: content/skills/sailing/sailing_charting.py
"""

from __future__ import annotations

import logging

logger = logging.getLogger("rsprox.sailing.charting")


# ── Data imports ──────────────────────────────────────────────────

from api.config import refs
from api.sailing.boat_manager import RideContext
from api.sailing.charting_tables import ChartDescriptor, ChartingTables, ChartType, ChartToolSlot

# Bound once from the configured cache at plugin registration, including
# the shared completion path used by the spyglass's deferred callback.
_charting_tables: ChartingTables | None = None
MIDI_JINGLE_SEA_COMPLETE = 830
VP_SEA_COMPLETE = 5028
VP_SEA_EVER_COMPLETE = 5029
# Compatibility with the existing reward policy: these three groups were
# eligible for the old size-based bonus. The packed table does not specify
# XP or bonus eligibility, so don't extend it to newly tracked groups.
_LEGACY_BONUS_GROUPS = frozenset((78, 79, 80))


# ── Constants ─────────────────────────────────────────────────────

# Captain's log item + interface
IF_SAILING_LOG      = refs.interfaces.sailing_log

# Tab buttons: 935:7 (sailing_menu_frame)
COMP_MENU_FRAME     = refs.components.sailing_log_sailing_menu_frame
# Tab indices from capture: sub=10 → charting, sub=12 → tasks
TAB_SUB_CHARTING    = 10
TAB_SUB_TASKS       = 12
TAB_EVENTS_START    = 10
TAB_EVENTS_END      = 12

# Task slot clicks: 935:16 (tasks_click)
COMP_TASKS_CLICK    = refs.components.sailing_log_tasks_click
TASKS_EVENTS_START  = 0
TASKS_EVENTS_END    = 12

# Varbits written by the server on tab/slot clicks
VB_LOG_TAB_OPENED   = refs.varbits.sailing_log_tab_opened   # sailing_log_tab_opened: 0=charting, 1=tasks
VB_TASK_OPENED_SLOT = refs.varbits.sailing_port_task_opened_slot   # sailing_port_task_opened_slot

# CS2 run on open to hide the detail popup
CS2_HIDE_POPUP      = refs.client_scripts.sailing_log_hide_popup    # sailing_log_hide_popup

# Stat
STAT_SAILING        = 23

# Charting hints toggle (settings varbit — set to 1 to show hint text)
VB_SHOW_HINTS       = refs.varbits.sailing_show_charting_hints   # sailing_show_charting_hints

# Sailing intro gate — client hides the log button if < 46
VB_SAILING_INTRO    = refs.varbits.sailing_intro

# ── Charting completion FX (capture-confirmed) ────────────────────
SEQ_CHARTING_WRITE  = 13302   # human_sailing_charting_writing01
SYNTH_CHARTING      = 11166   # charting completion sound

# Notification popup (IF 660 on toplevel 161:13)
IF_NOTIFICATION     = refs.interfaces.notification_display     # notification_display
COMP_NOTIFICATIONS  = refs.components.toplevel_osrs_stretch_notifications  # toplevel_osrs_stretch:notifications
CS2_NOTIFICATION    = refs.client_scripts.notification_display_init    # notification_display_init(title, msg, item_id)


# ═══════════════════════════════════════════════════════════════════
# CAPTAIN'S LOG — OPEN
#
# Capture-confirmed protocol (captains_log.txt ticks 1102, 1170):
#   if_opensub 161:18 → 935, overlay
#   if_setevents_v2 935:7 [10-12] OP1      (tab buttons)
#   if_setevents_v2 935:16 [0-12] OP1       (task slot clicks)
#   runclientscript 8709                     (hide detail popup)
#
# iop3 = "View-charts" → set tab varbit to 0 (charting)
# iop4 = "View-tasks"  → set tab varbit to 1 (tasks)
# ═══════════════════════════════════════════════════════════════════

def _open_captains_log(session, tab: int, **_):
    """Open the captain's log interface on the given tab."""
    from api.player_output.ui_api import (
        if_open_overlay, run_client_script, if_set_events,
    )
    from api.player_output.interfaces import IfEvent
    from api.player_output.output import _flush_varps

    # Set the tab varbit so the client CS2 shows the correct tab
    session.varps.set_varbit(VB_LOG_TAB_OPENED, tab)
    _flush_varps(session)

    # Open as overlay on the floater slot (161:18)
    if_open_overlay(session, IF_SAILING_LOG)

    # Enable tab buttons (935:7 sub 10–12)
    if_set_events(session, COMP_MENU_FRAME,
                  TAB_EVENTS_START, TAB_EVENTS_END, IfEvent.Op1)

    # Enable task slot clicks (935:16 sub 0–12)
    if_set_events(session, COMP_TASKS_CLICK,
                  TASKS_EVENTS_START, TASKS_EVENTS_END, IfEvent.Op1)

    # Enable close button (935:8)
    if_set_events(session, COMP_CLOSE_BUTTON, 0, 0, IfEvent.Op1)

    # Hide the detail popup (CS2 8709)
    run_client_script(session, CS2_HIDE_POPUP)

    logger.debug(f"[{session.username}] Captain's log opened, tab={tab}")


def _on_log_iop3(session, slot=-1, obj_id=-1, op=-1, **_):
    """held_op3 on sailing_log → 'View-charts' (tab 0)."""
    _open_captains_log(session, tab=0)


def _on_log_iop4(session, slot=-1, obj_id=-1, op=-1, **_):
    """held_op4 on sailing_log → 'View-tasks' (tab 1)."""
    _open_captains_log(session, tab=1)


# ═══════════════════════════════════════════════════════════════════
# CAPTAIN'S LOG — TAB SWITCHING
#
# Capture: if_buttonx 935:7, sub=10 → charting, sub=12 → tasks.
# Server writes varbit 18572.
# ═══════════════════════════════════════════════════════════════════

def _on_tab_click(session, op=1, sub=-1, **_):
    """Tab button click on 935:7 — switch between charting and tasks."""
    from api.player_output.output import _flush_varps

    if sub == TAB_SUB_CHARTING:
        session.varps.set_varbit(VB_LOG_TAB_OPENED, 0)
    elif sub == TAB_SUB_TASKS:
        session.varps.set_varbit(VB_LOG_TAB_OPENED, 1)
    else:
        return

    _flush_varps(session)
    logger.debug(f"[{session.username}] Log tab → sub={sub}")


# ═══════════════════════════════════════════════════════════════════
# CAPTAIN'S LOG — TASK SLOT SELECTION
#
# Capture: if_buttonx 935:16, sub=N → varbit 19135 = N+1.
# The client CS2 uses this to highlight the selected task entry
# and show its details in the info panel.
# ═══════════════════════════════════════════════════════════════════

def _on_task_slot_click(session, op=1, sub=-1, **_):
    """Task list entry click on 935:16 — select a task slot."""
    from api.player_output.output import _flush_varps

    if sub < TASKS_EVENTS_START or sub > TASKS_EVENTS_END:
        return

    session.varps.set_varbit(VB_TASK_OPENED_SLOT, sub + 1)
    _flush_varps(session)
    logger.debug(f"[{session.username}] Log task slot → sub={sub}")


# ═══════════════════════════════════════════════════════════════════
# CAPTAIN'S LOG — CLOSE
# ═══════════════════════════════════════════════════════════════════

COMP_CLOSE_BUTTON = refs.components.sailing_log_close_button
FLOATER = (161, 18)

def _on_close_click(session, op=1, sub=-1, **_):
    """Close button (935:8) — close the overlay."""
    from api.player_output.ui_api import if_close_sub
    if_close_sub(session, FLOATER, "sailing_log_close")


# ═══════════════════════════════════════════════════════════════════
# SEA CHART TASK COMPLETION
#
# When the player interacts with a charting object (spyglass, crate,
# duck, oddity loc, mermaid NPC, weather troll NPC), the server:
#   1. Matches the interaction target + world coordinate to a task
#   2. Checks sailing level
#   3. Checks if already completed
#   4. Sets the completion varbit to 1
#   5. Awards sailing XP
#   6. Sends a game message
#
# Coordinates are matched with a tolerance of ±3 tiles to account
# for player interaction distance and loc size differences.
# ═══════════════════════════════════════════════════════════════════

_COORD_TOLERANCE = 3


# ═══════════════════════════════════════════════════════════════════
# OCEAN LOC REGISTRATION
#
# The charting hint marker locs (59281 spyglass beam, 59282 duck,
# 59283 crate, 59284+ oddities) are static cache locs in the ocean
# mapsquares. The client can't decrypt these mapsquares because the
# server supplies build-236 xtea keys that don't match the ocean
# archives.
#
# Fix: register every loc-based charting marker in LocWorld._changes
# at startup. The zone replay processor (player_zone_update_processor)
# includes _changes entries in UPDATE_ZONE_FULL_FOLLOWS, so markers
# survive zone rebuilds, logout/login, and observer fan-out —
# identical to doors, depleted rocks, and every other persistent loc.
#
# Shape 10 (centrepiece) → layer 2 via LocWorld._shape_to_layer.
# Angle 0 for all markers (confirmed by cache loc definitions).
# Collision: ocean tiles are not pathfound, so block_walk is harmless.
# ═══════════════════════════════════════════════════════════════════

def register_ocean_charting_locs(loc_world, tables: ChartingTables, xtea_store=None):
    """Register charting marker locs in LocWorld for mapsquares the
    client cannot decrypt.

    Mapsquares with valid xtea keys are skipped — the client loads
    those locs natively from cache with the correct angle/rotation.
    Our registration uses angle=0 which is wrong for directional locs
    like notice boards (60287) and salvaging stations (60462).

    Called from SailingGangplankScript.startup() after loc_world is
    initialized.
    """
    count = 0
    skipped = 0
    for uid in sorted(tables.by_id):
        interaction = tables.by_id[uid].interaction
        if interaction is None or interaction.loc_id is None:
            continue
        obj_id = interaction.loc_id
        tx, tz = interaction.location

        # Skip locs on mapsquares the client CAN decrypt — those
        # load from cache with the correct angle. Our angle=0
        # registration would override them.
        if xtea_store is not None:
            region_x = tx >> 6
            region_z = tz >> 6
            keys = xtea_store.get(region_x, region_z)
            if keys != (0, 0, 0, 0):
                skipped += 1
                continue

        loc_world.loc_add(tx, tz, 0, obj_id, 10, 0)
        count += 1
    logger.info(f"Sailing charting: {count} ocean marker locs "
                f"registered in LocWorld ({skipped} skipped — "
                f"client has xtea keys)")


def charting_tables() -> ChartingTables:
    """The single packed-backed catalog bound at plugin registration."""
    if _charting_tables is None:
        raise RuntimeError("Sailing charting tables have not been registered")
    return _charting_tables


def match_chart_task(task_ids: tuple[int, ...], px: int, pz: int, session, *,
                     tolerance: int = _COORD_TOLERANCE) -> ChartDescriptor | None:
    """Find the nearest uncompleted chart task, retaining the ID tie break."""
    tables = charting_tables()
    best = None
    best_dist = 999999
    for uid in task_ids:
        chart = tables.by_id[uid]
        interaction = chart.interaction
        if interaction is None:
            continue
        tx, tz = interaction.location
        dx, dz = abs(px - tx), abs(pz - tz)
        if dx > tolerance or dz > tolerance or chart.is_charted(session.varps):
            continue
        dist = dx + dz
        if dist < best_dist:
            best_dist, best = dist, chart
    return best


# ── Description messages by task type ─────────────────────────────
# Existing supplemental messages; the shipped typed rows have only core links.
_CHART_DESCRIPTIONS = {
    ChartType.GENERIC: "You note the position of the landmark in your charts.",
    ChartType.SPYGLASS: "You peer through the spyglass and note the position in your charts.",
    ChartType.DRINK_CRATE: "You pry open the sealed crate and note the position in your charts.",
    ChartType.CURRENT_DUCK: "You release the current duck and note the position in your charts.",
    ChartType.MERMAID_GUIDE: "You dive down and note the position in your charts.",
    ChartType.WEATHER_TROLL: "You observe the weather patterns and note them in your charts.",
}


_CHART_TYPE_NAMES = {
    ChartType.GENERIC: "Oddity",
    ChartType.SPYGLASS: "Spyglass",
    ChartType.DRINK_CRATE: "Sealed crate",
    ChartType.CURRENT_DUCK: "Current duck",
    ChartType.MERMAID_GUIDE: "Diving",
    ChartType.WEATHER_TROLL: "Weather",
}


def _sea_completion_count(session, task_ids: tuple[int, ...]) -> int:
    """Count the packed primary members using the existing saved task bits."""
    tables = charting_tables()
    return sum(tables.by_id[uid].is_charted(session.varps) for uid in task_ids)


def _sea_completion_flag(uid: int, *, ever: bool = False) -> tuple[int, int]:
    """Sea IDs select a bit in the interleaved completion varp words."""
    base = VP_SEA_EVER_COMPLETE if ever else VP_SEA_COMPLETE
    return base + 2 * (uid >> 5), 1 << (uid & 31)


def _complete_chart_task(session, task_id: int, loc_x: int = 0, loc_z: int = 0):
    """Complete a sea chart task — capture-confirmed protocol.

    Tick sequence (all same tick as the oploc1/opnpc1):
      1. Description message
      2. Set completion varbit
      3. "Charting complete: <col=0090bc>{hint}</col>"
      4. Sea completion counter message
      5. [if sea complete] bonus messages + varbits + XP + jingle
      6. Face loc + seq 13302 + synth 11166
      7. Notification popup (IF 660, CS2 3343)
      8. XP award via stat_advance
    """
    from api.player_output.ui_api import (
        mes, run_client_script,
    )
    from api.player_output.output import _flush_varps, _synth_sound
    from api.skills.skill_xp import stat_advance

    tables = charting_tables()
    chart = tables.by_id.get(task_id)
    if chart is None or chart.interaction is None:
        return

    type_table = chart.type_table
    level = chart.interaction.required_level

    # Level check
    if session.stats[STAT_SAILING][0] < level:
        mes(session, f"You need a Sailing level of {level} to chart this.")
        return

    # Already done?
    if chart.is_charted(session.varps):
        mes(session, "You have already charted this.")
        return

    # ── 1. Description message ────────────────────────────────────
    desc = _CHART_DESCRIPTIONS.get(type_table,
               "You note the position in your charts.")
    mes(session, desc)

    # ── 2. Set completion varbit ──────────────────────────────────
    chart.mark_charted(session.varps)
    _flush_varps(session)

    # ── 3. "Charting complete" with hint text ─────────────────────
    hint = chart.hint
    if hint:
        mes(session, f"Charting complete: <col=0090bc>{hint}</col>")
    else:
        type_name = _CHART_TYPE_NAMES.get(type_table, "Oddity")
        mes(session, f"Charting complete: <col=0090bc>{type_name} "
                     f"task {task_id} charted.</col>")

    # ── 4. Sea completion counter ─────────────────────────────────
    sea = tables.seas_by_row[chart.sea_row]
    sea_name = sea.name
    members = tables.charts_by_sea[sea.row_id]
    sea_total = len(members)
    sea_done = _sea_completion_count(session, members)
    sea_just_completed = False
    mes(session, f"{sea_name} charting completion: "
                 f"<col=0090bc>{sea_done}/{sea_total}</col>")

    # Keep the existing bonus calculation. The packed cache does not
    # contain the rapid-presence flag or a bonus XP table.
    if sea_done >= sea_total:
        complete_varp, complete_mask = _sea_completion_flag(sea.unique_id)
        ever_varp, ever_mask = _sea_completion_flag(sea.unique_id, ever=True)
        first_completion = not (session.varps.get_varp(ever_varp) & ever_mask)
        if first_completion:
            session.varps.set_varp(ever_varp, session.varps.get_varp(ever_varp) | ever_mask)
        if first_completion and (sea.kind == 0 or sea.unique_id in _LEGACY_BONUS_GROUPS):
            sea_just_completed = True
            mes(session, f"You have completed charting a sea: "
                         f"<col=0090bc>{sea_name}</col>")
            bonus_xp = _sea_bonus_xp(sea_total)
            mes(session, f"You are awarded an additional "
                         f"<col=0090bc>{int(bonus_xp)}</col> Sailing XP.")
            stat_advance(session, STAT_SAILING, bonus_xp)
            _flush_varps(session)
        session.varps.set_varp(complete_varp, session.varps.get_varp(complete_varp) | complete_mask)
        _flush_varps(session)

    # ── 6. Writing animation + sound ──────────────────────────────
    # Skip face_square when aboard — root-world coords don't translate
    # to instance space. The writing anim plays fine without re-facing.
    pis = session.player_info_state
    if loc_x and loc_z and getattr(session, "worldentity_ride", None) is None:
        pis.set_face_square(loc_x, loc_z)
    pis.set_sequence(SEQ_CHARTING_WRITE)
    _synth_sound(session, SYNTH_CHARTING)

    # ── 7. Notification popup ─────────────────────────────────────
    from api.player_output.ui_api import _open_sub, SUB_OVERLAY
    _open_sub(session, IF_NOTIFICATION,
              COMP_NOTIFICATIONS[0], COMP_NOTIFICATIONS[1],
              SUB_OVERLAY, "charting_notification")
    notif_text = hint or f"Task {task_id} charted."
    run_client_script(session, CS2_NOTIFICATION,
                      "Charting Complete!", notif_text, -1)

    # ── 8. XP award ───────────────────────────────────────────────
    xp = _chart_task_xp(type_table, level)
    if xp > 0:
        stat_advance(session, STAT_SAILING, xp)

    # ── 9. Sea completion jingle (fires after main notification) ──
    if sea_just_completed:
        from api.player_output.output import _send
        from net.effect_codecs import midi_jingle
        _open_sub(session, IF_NOTIFICATION,
                  COMP_NOTIFICATIONS[0], COMP_NOTIFICATIONS[1],
                  SUB_OVERLAY, "sea_complete_notification")
        run_client_script(session, CS2_NOTIFICATION,
                          "Charting Complete!",
                          f"{sea_name} fully charted!", -1)
        _send(session, *midi_jingle(MIDI_JINGLE_SEA_COMPLETE, 3994),
              "MIDI_JINGLE(charting_complete)")

    logger.info(f"[{session.username}] Chart task {task_id} complete "
                f"(completion={chart.completion_flag}, type={type_table}, xp={xp}, "
                f"sea={sea_name} {sea_done}/{sea_total}"
                f"{' SEA COMPLETE!' if sea_just_completed else ''})")


def _chart_task_xp(type_table: int, level: int) -> float:
    """Return the XP for completing a chart task.

    Capture evidence:
      - Oddity (type G, level 1): update_stat_v2 experience=35 (3.5 wiki XP)
      - Spyglass (type S, level 1): update_stat_v2 experience=50 (5.0 wiki XP)

    The client computes XP via CS2 script8999 which reads from a
    cache DB table. Until extracted, use type-based base rates and
    scale linearly by level.
    """
    if type_table == ChartType.SPYGLASS:
        return 5.0 * max(1, level)
    return 3.5 * max(1, level)


def _sea_bonus_xp(sea_size: int) -> float:
    """Return bonus XP for completing a sea.

    Capture: Bay of Sarim (5 tasks) = 190 XP bonus.
    Placeholder: scale linearly by sea size (38 XP per task).
    """
    return 38.0 * sea_size


# ── Loc interaction handlers ──────────────────────────────────────

def _on_chart_loc_click(session, dispatcher=None, info=None, **_):
    """oploc1 on a charting loc (spyglass, crate, duck, oddity).

    info contains 'id' (loc id), 'x', 'z' from the interaction.

    Spyglass locs (59281) are NOT handled here — they route through
    the spyglass held_op1 handler in sailing_spyglass.py which triggers
    the full camera cutscene.

    All other types do an immediate completion but must first release
    the helm when aboard (capture evidence: chart_corpse.txt tick 1020).
    Oddity completion fires on the NEXT tick when aboard (tick N: helm
    release, tick N+1: charting complete + busy=0).
    """
    if info is None:
        return

    loc_id = info.get("id", -1)
    px = info.get("x", 0)
    pz = info.get("z", 0)

    candidates = charting_tables().charts_by_loc.get(loc_id, ())
    if not candidates:
        logger.debug(f"[{session.username}] Chart loc {loc_id} at "
                     f"({px},{pz}): no matching tasks")
        return

    chart = match_chart_task(candidates, px, pz, session)
    if chart is None:
        from api.player_output.ui_api import mes
        # All tasks at this location are already completed
        mes(session, "You have already charted this.")
        return

    _start_chart_completion(session, chart.unique_id, px, pz)


def _start_chart_completion(session, task_id, px, pz):
    from api.player_output.output import _flush_varps
    from content.skills.sailing.sailing_defs import VB_BOAT_FACILITY_LOCKEDIN
    from content.skills.sailing.sailing_spyglass import release_helm_for_charting
    from engine.game.player_queue import queue_action

    if session.varps.get_varbit(refs.varbits.busy):
        return
    if getattr(session, "worldentity_ride", None) is None:
        _complete_chart_task(session, task_id, loc_x=px, loc_z=pz)
        return

    context = RideContext.capture(session)
    if context is None or getattr(session, "_chart_completion", None) is not None:
        return
    session._chart_completion = token = object()

    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN):
        release_helm_for_charting(session)
    else:
        session.varps.set_varbit(refs.varbits.busy, 1)
        _flush_varps(session)

    def complete(s):
        if getattr(s, "_chart_completion", None) is not token:
            return
        s._chart_completion = None
        try:
            if context.matches(s):
                _complete_chart_task(s, task_id, loc_x=px, loc_z=pz)
        finally:
            s.varps.set_varbit(refs.varbits.busy, 0)
            _flush_varps(s)

    queue_action(session, 1, complete)


def cancel_charting_for_save(session):
    """Discard an uncommitted one-tick action without persisting its busy flag."""
    if getattr(session, "_chart_completion", None) is not None:
        session._chart_completion = None
        session.varps.set_varbit(refs.varbits.busy, 0)


# ── NPC interaction handlers ─────────────────────────────────────

def _on_chart_npc_click(session, dispatcher=None, info=None, **_):
    """opnpc1 on a charting NPC (mermaid guide or weather troll).

    info contains 'id' (npc type id), and the NPC's world position
    from the npc_world lookup.

    Same aboard-aware logic as _on_chart_loc_click: helm release +
    1-tick delay when aboard the boat."""
    if info is None:
        return

    npc_id = info.get("id", -1)
    px = info.get("x", getattr(session, "x", 0))
    pz = info.get("z", getattr(session, "z", 0))

    candidates = charting_tables().charts_by_npc.get(npc_id, ())
    if not candidates:
        logger.debug(f"[{session.username}] Chart NPC {npc_id}: "
                     f"no matching tasks")
        return

    chart = match_chart_task(candidates, px, pz, session)
    if chart is None:
        from api.player_output.ui_api import mes
        mes(session, "You have already charted this.")
        return

    _start_chart_completion(session, chart.unique_id, px, pz)


# ═══════════════════════════════════════════════════════════════════
# REGISTRATION
# ═══════════════════════════════════════════════════════════════════

def register_charting(bus, server):
    """Wire all captain's log + charting handlers onto the event bus."""
    from api.script.script_dsl import on_if_button_id

    global _charting_tables
    tables = server.sailing_charting_tables
    if any(chart.interaction is None for chart in tables.by_id.values()):
        raise ValueError("Packed chart catalog has no supplemental interactions")
    if any(chart.view is None for chart in tables.by_id.values()
           if chart.type_table == ChartType.SPYGLASS):
        raise ValueError("Packed chart catalog has no supplemental spyglass views")
    if set(tables.tools_by_slot) != set(ChartToolSlot):
        raise ValueError("Packed chart catalog has incomplete tool slots")
    _charting_tables = tables

    # ── Captain's log item clicks (inventory held ops) ────────────
    # held_op3 (iop3 = "View-charts") on sailing_log
    log, = tables.tools_by_slot[ChartToolSlot.LOG].items
    bus.subscribe("held_op3", log, _on_log_iop3)
    # held_op4 (iop4 = "View-tasks") on sailing_log
    bus.subscribe("held_op4", log, _on_log_iop4)

    # ── Captain's log tab switching (935:7) ───────────────────────
    on_if_button_id(bus, IF_SAILING_LOG, COMP_MENU_FRAME[1],
                    _on_tab_click)

    # ── Captain's log task slot selection (935:16) ────────────────
    on_if_button_id(bus, IF_SAILING_LOG, COMP_TASKS_CLICK[1],
                    _on_task_slot_click)

    # ── Close button (935:8) ─────────────────────────────────────
    on_if_button_id(bus, IF_SAILING_LOG, COMP_CLOSE_BUTTON[1],
                    _on_close_click)

    # ── Sea chart loc interactions ────────────────────────────────
    # Register oploc1 for every loc used by at least one chart task.
    # This covers:
    #   - 59281 (spyglass) × 57 tasks
    #   - 59282 (current duck) × 54 tasks
    #   - 59283 (sealed crate) × 65 tasks
    #   - 59284–59375, 60287, 60462 (unique oddities) × 1 each
    #
    # 60287 is also Port Sarim's noticeboard (registered by
    # sailing_tasks), so use subscribe_if_absent to avoid collision.
    # That one oddity task will need the noticeboard handler to
    # delegate to us, or the player just uses the noticeboard normally.
    skipped = 0
    for loc_id, ids in tables.charts_by_loc.items():
        # Spyglass locs handled by sailing_spyglass.py held_op1
        if all(tables.by_id[uid].type_table == ChartType.SPYGLASS for uid in ids):
            skipped += 1
            continue
        if not bus.subscribe_if_absent("loc_op1", loc_id,
                                       _on_chart_loc_click):
            skipped += 1

    # ── Sea chart NPC interactions ────────────────────────────────
    # Register opnpc1 for mermaid guides (15155–15159) and
    # weather troll (15154).
    for npc_id in tables.charts_by_npc:
        bus.subscribe("npc_op1", npc_id, _on_chart_npc_click)

    loc_count = len(tables.charts_by_loc) - skipped
    npc_count = len(tables.charts_by_npc)
    logger.info(f"Sailing charting: {loc_count} loc handlers + "
                f"{npc_count} NPC handlers + captain's log "
                f"(held_op3/4 + tab + slot) registered "
                f"({len(tables.by_id)} total tasks"
                f"{f', {skipped} loc skipped (conflict)' if skipped else ''})")