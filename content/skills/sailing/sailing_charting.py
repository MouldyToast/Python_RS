from __future__ import annotations

import logging
from functools import partial

from api.config import refs
from api.player_output import output, ui_api
from api.player_output.interfaces import IfEvent
from api.sailing.boat_manager import RideContext
from api.sailing.charting_tables import ChartDescriptor, ChartingTables, ChartType, ChartToolSlot
from api.script.script_dsl import on_overlay_button
from api.stats.stats import STAT_SAILING
from engine.game.player_queue import cancel_action, has_action, queue_action

logger = logging.getLogger("rsprox.sailing.charting")

_CHART_COMPLETION = "chart_completion"
MIDI_JINGLE_SEA_COMPLETE = 830
VP_SEA_COMPLETE = 5028
VP_SEA_EVER_COMPLETE = 5029
# Compatibility with the existing reward policy: these three groups were
# eligible for the old size-based bonus. The packed table does not specify
# XP or bonus eligibility, so don't extend it to newly tracked groups.
_LEGACY_BONUS_GROUPS = frozenset((78, 79, 80))


IF_SAILING_LOG = refs.interfaces.sailing_log
COMP_MENU_FRAME = refs.components.sailing_log_sailing_menu_frame
COMP_TASKS_CLICK = refs.components.sailing_log_tasks_click
COMP_CLOSE_BUTTON = refs.components.sailing_log_close_button
VB_LOG_TAB_OPENED = refs.varbits.sailing_log_tab_opened
VB_TASK_OPENED_SLOT = refs.varbits.sailing_port_task_opened_slot
CS2_HIDE_POPUP = refs.client_scripts.sailing_log_hide_popup
CHARTING = 0
TASKS = 1
LOG_TABS = {10: CHARTING, 12: TASKS}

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


def _open_captains_log(session, tab, **_):
    session.varps.set_varbit(VB_LOG_TAB_OPENED, tab)
    output._flush_varps(session)
    ui_api.if_open_overlay(session, IF_SAILING_LOG)
    for child in LOG_TABS:
        ui_api.if_set_events(session, COMP_MENU_FRAME, child, child, IfEvent.Op1)
    ui_api.if_set_events(session, COMP_TASKS_CLICK, 0, 4, IfEvent.Op1)
    ui_api.run_client_script(session, CS2_HIDE_POPUP)


def _on_tab_click(session, sub):
    session.varps.set_varbit(VB_LOG_TAB_OPENED, LOG_TABS[sub])


def _on_task_slot_click(session, sub):
    if session.varps.get_varbit(VB_LOG_TAB_OPENED) == TASKS:
        session.varps.set_varbit(VB_TASK_OPENED_SLOT, sub + 1)


_COORD_TOLERANCE = 3


def match_chart_task(task_ids: tuple[int, ...], px: int, pz: int, session, *,
                     tables: ChartingTables, tolerance: int = _COORD_TOLERANCE) -> ChartDescriptor | None:
    """Find the nearest uncompleted chart task, retaining the ID tie break."""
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


def _sea_completion_count(session, task_ids: tuple[int, ...], tables: ChartingTables) -> int:
    """Count the packed primary members using the existing saved task bits."""
    return sum(tables.by_id[uid].is_charted(session.varps) for uid in task_ids)


def _sea_completion_flag(uid: int, *, ever: bool = False) -> tuple[int, int]:
    """Sea IDs select a bit in the interleaved completion varp words."""
    base = VP_SEA_EVER_COMPLETE if ever else VP_SEA_COMPLETE
    return base + 2 * (uid >> 5), 1 << (uid & 31)


def _complete_chart_task(session, task_id: int, *, tables: ChartingTables, loc_x: int = 0, loc_z: int = 0):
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
    from api.player_output.output import _synth_sound
    from api.skills.skill_xp import stat_advance
    from content.pets.pet import try_skilling_pet
    from engine.world import current_world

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
    output._flush_varps(session)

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
    sea_done = _sea_completion_count(session, members, tables)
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
            output._flush_varps(session)
        session.varps.set_varp(complete_varp, session.varps.get_varp(complete_varp) | complete_mask)
        output._flush_varps(session)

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
    try_skilling_pet(session, current_world(), STAT_SAILING, "sea_charting")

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

def _on_chart_loc_click(session, dispatcher=None, info=None, *, tables: ChartingTables, **_):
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

    candidates = tables.charts_by_loc.get(loc_id, ())
    if not candidates:
        logger.debug(f"[{session.username}] Chart loc {loc_id} at "
                     f"({px},{pz}): no matching tasks")
        return

    chart = match_chart_task(candidates, px, pz, session, tables=tables)
    if chart is None:
        from api.player_output.ui_api import mes
        # All tasks at this location are already completed
        mes(session, "You have already charted this.")
        return

    _start_chart_completion(session, chart.unique_id, px, pz, tables)


def _start_chart_completion(session, task_id, px, pz, tables: ChartingTables):
    from content.skills.sailing.sailing_defs import VB_BOAT_FACILITY_LOCKEDIN
    from content.skills.sailing.sailing_spyglass import release_helm_for_charting

    if session.varps.get_varbit(refs.varbits.busy):
        return
    if getattr(session, "worldentity_ride", None) is None:
        _complete_chart_task(session, task_id, tables=tables, loc_x=px, loc_z=pz)
        return

    context = RideContext.capture(session)
    if context is None or has_action(session, _CHART_COMPLETION):
        return

    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN):
        release_helm_for_charting(session)
    else:
        session.varps.set_varbit(refs.varbits.busy, 1)
        output._flush_varps(session)

    def complete(s):
        try:
            if context.matches(s):
                _complete_chart_task(s, task_id, tables=tables, loc_x=px, loc_z=pz)
        finally:
            s.varps.set_varbit(refs.varbits.busy, 0)
            output._flush_varps(s)

    queue_action(session, 1, complete, key=_CHART_COMPLETION)


def cancel_charting_for_save(session):
    """Discard an uncommitted one-tick action without persisting its busy flag."""
    if cancel_action(session, _CHART_COMPLETION):
        session.varps.set_varbit(refs.varbits.busy, 0)


# ── NPC interaction handlers ─────────────────────────────────────

def _on_chart_npc_click(session, dispatcher=None, info=None, *, tables: ChartingTables, **_):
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

    candidates = tables.charts_by_npc.get(npc_id, ())
    if not candidates:
        logger.debug(f"[{session.username}] Chart NPC {npc_id}: "
                     f"no matching tasks")
        return

    chart = match_chart_task(candidates, px, pz, session, tables=tables)
    if chart is None:
        from api.player_output.ui_api import mes
        mes(session, "You have already charted this.")
        return

    _start_chart_completion(session, chart.unique_id, px, pz, tables)


def register_charting(bus, server):
    tables = server.sailing_content.charting
    if any(chart.interaction is None for chart in tables.by_id.values()):
        raise ValueError("Packed chart catalog has no supplemental interactions")
    if any(chart.view is None for chart in tables.by_id.values()
           if chart.type_table == ChartType.SPYGLASS):
        raise ValueError("Packed chart catalog has no supplemental spyglass views")
    if set(tables.tools_by_slot) != set(ChartToolSlot):
        raise ValueError("Packed chart catalog has incomplete tool slots")

    # TSPS Charting.Sailing.register -> Markers.Charting / DrinkCrate.Charting startup.
    # LocWorld already exists; the runtime adds are replayed by normal zone output.
    from content.skills.sailing.charting.markers import place_markers
    from content.skills.sailing.charting.drink_crate import place_crates

    place_markers(server.loc_world, tables)
    place_crates(server.loc_world, tables)

    log, = tables.tools_by_slot[ChartToolSlot.LOG].items
    bus.subscribe("held_op3", log, partial(_open_captains_log, tab=CHARTING))
    bus.subscribe("held_op4", log, partial(_open_captains_log, tab=TASKS))
    on_overlay_button(bus, COMP_MENU_FRAME, _on_tab_click, dynamic=True)
    on_overlay_button(bus, COMP_TASKS_CLICK, _on_task_slot_click, dynamic=True)
    on_overlay_button(bus, COMP_CLOSE_BUTTON, lambda player: ui_api.if_close_overlay(player, IF_SAILING_LOG))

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
    loc_handler = partial(_on_chart_loc_click, tables=tables)
    skipped = 0
    for loc_id, ids in tables.charts_by_loc.items():
        # Spyglass locs handled by sailing_spyglass.py held_op1
        if all(tables.by_id[uid].type_table == ChartType.SPYGLASS for uid in ids):
            skipped += 1
            continue
        if not bus.subscribe_if_absent("loc_op1", loc_id, loc_handler):
            skipped += 1

    # ── Sea chart NPC interactions ────────────────────────────────
    # Register opnpc1 for mermaid guides (15155–15159) and
    # weather troll (15154).
    npc_handler = partial(_on_chart_npc_click, tables=tables)
    for npc_id in tables.charts_by_npc:
        bus.subscribe("npc_op1", npc_id, npc_handler)

    loc_count = len(tables.charts_by_loc) - skipped
    npc_count = len(tables.charts_by_npc)
    logger.info(f"Sailing charting: {loc_count} loc handlers + "
                f"{npc_count} NPC handlers + captain's log "
                f"(held_op3/4 + tab + slot) registered "
                f"({len(tables.by_id)} total tasks"
                f"{f', {skipped} loc skipped (conflict)' if skipped else ''})")
