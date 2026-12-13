"""
content/skills/sailing/sailing_trim.py — Sail trimming mechanic.

Periodic wind gusts offer a "Trim" click on the sail loc (29506 op1)
for a speed boost + Sailing XP.  All numbers read from the data
structs (SailConfig for anims, MastTierDef for XP/duration).

Capture reference: trim_sails.txt ticks 350–376 (wooden raft).

Gust lifecycle:
  1. Timer fires every TRIM_COOLDOWN_TICKS while navigating
  2. Sail loc re-added with opflags_trim (enables op1 "Trim")
  3. Wind VFX + gust sound + "You feel a gust of wind."
  4. Player clicks "Trim" within TRIM_GUST_WINDOW ticks
  5. XP awarded, speed boost begins, VFX switches to speedboost
  6. After boost_ticks: boost ends, normal sailing resumes

Install: content/skills/sailing/sailing_trim.py
"""

import logging

from api.config import refs
from engine.game.player_queue import queue_action
from api.player_output.ui_api import mes, run_client_script
from api.player_output.output import _synth_sound

from content.skills.sailing.sailing_defs import (
    TRIM_COOLDOWN_TICKS, TRIM_GUST_WINDOW,
    TILE_HELM, STAT_SAILING,
    MOVE_MODE_FULL, MOVE_MODE_HALF,
    VB_SIDEPANEL_MOVE_MODE,
)

logger = logging.getLogger("rsprox.sailing.trim")


# ═══════════════════════════════════════════════════════════════════
# MAP_ANIM builder — zone-relative spotanim on a tile
# ═══════════════════════════════════════════════════════════════════

def _build_map_anim(abs_x, abs_z, spotanim_id, height=0, delay=0):
    """MAP_ANIM payload (6 bytes).
    coordInZonePacked = (x & 7) << 4 | (z & 7)."""
    from net.packet_framing import JagBuf
    buf = JagBuf(capacity=6)
    buf.p1(height)
    buf.p2_alt3(spotanim_id)
    buf.p1_alt2(((abs_x & 7) << 4) | (abs_z & 7))
    buf.p2_alt1(delay)
    return buf.to_bytes()


# ═══════════════════════════════════════════════════════════════════
# TRIM STATE — per-session, lives on the session object
# ═══════════════════════════════════════════════════════════════════

def _clear_trim_state(session):
    """Reset all trim state on session."""
    session._trim_gust_active = False
    session._trim_gust_ticks = 0
    session._trim_boosting = False
    session._trim_boost_ticks = 0
    session._trim_cooldown = 0


# ═══════════════════════════════════════════════════════════════════
# GUST — periodic wind event while navigating
# ═══════════════════════════════════════════════════════════════════

def _fire_gust(session):
    """Server-initiated wind gust: enable the Trim op, play VFX."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    boat_type = getattr(session, "sailing_boat_type", None)
    if boat is None or region is None or boat_type is None:
        return
    if not boat.at_helm:
        return

    sail = boat_type.sail
    session._trim_gust_active = True
    session._trim_gust_ticks = 0

    # 1. Game message
    mes(session, "You feel a gust of wind.")

    # 2. Re-add sail loc with Trim enabled
    from content.skills.sailing.sailing_helm import (
        _we_sail_block, _instance_coord,
    )
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_trim),
        ("anim", sail.linen_tile, sail.anim_full_loop[0]),
        ("mapanim", sail.linen_tile, sail.vfx_wind),
        ("anim", sail.wood_tile, sail.anim_full_loop[1]),
    ])

    # 3. Sound
    _synth_sound(session, sail.synth_gust)

    # 4. CS2 stat boost HUD timers
    #    Real game sends these ~5 ticks BEFORE the gust, with value 25.
    #    Sending at gust time with the correct value for now.
    run_client_script(session, refs.client_scripts.stat_boosts_hud_update_restore_up_timer, 0, 100, 25)
    run_client_script(session, refs.client_scripts.stat_boosts_hud_update_restore_down_timer, 100, 100)

    logger.info(f"[{session.username}] TRIM: gust fired, Trim op enabled")


def _expire_gust(session):
    """Gust window expired without a trim click — restore normal ops."""
    boat_type = getattr(session, "sailing_boat_type", None)
    region = getattr(session, "sailing_region", None)
    if boat_type is None or region is None:
        return

    sail = boat_type.sail
    session._trim_gust_active = False

    # Restore normal opflags (Un-set only)
    from content.skills.sailing.sailing_helm import _we_sail_block
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
        ("anim", sail.linen_tile, sail.anim_full_loop[0]),
        ("anim", sail.wood_tile, sail.anim_full_loop[1]),
    ])

    logger.info(f"[{session.username}] TRIM: gust expired (not trimmed)")


def _tick_wind_vfx(session):
    """Repeat the wind VFX map_anim on each tick during the gust
    window or speed boost.  The capture shows map_anim sent every
    tick (3529 during gust, 3530 during boost)."""
    boat_type = getattr(session, "sailing_boat_type", None)
    region = getattr(session, "sailing_region", None)
    if boat_type is None or region is None:
        return

    sail = boat_type.sail
    if getattr(session, "_trim_boosting", False):
        spotanim = sail.vfx_speedboost
    elif getattr(session, "_trim_gust_active", False):
        spotanim = sail.vfx_wind
    else:
        return

    from content.skills.sailing.sailing_helm import _we_sail_block
    _we_sail_block(session, region, [
        ("mapanim", sail.linen_tile, spotanim),
    ])


# ═══════════════════════════════════════════════════════════════════
# TRIM CLICK — player clicks op1 "Trim" on sail loc
# ═══════════════════════════════════════════════════════════════════

def handle_trim(session, info, server):
    """OPLOC1 "Trim" handler on the linen sail loc (29506)."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    boat_type = getattr(session, "sailing_boat_type", None)
    tier = getattr(session, "sailing_mast_tier", None)

    if boat is None or region is None or boat_type is None:
        return
    if not boat.at_helm:
        return
    if not getattr(session, "_trim_gust_active", False):
        return  # no gust active — op shouldn't be available

    sail = boat_type.sail
    session._trim_gust_active = False

    # 1. Message + XP
    # Real game sends this as type=spam (5), not gamemessage (0)
    from api.player_output.output import _build_message_game, _send
    from net.protocol_defs_r243 import ServerProt
    _send(session, ServerProt.MESSAGE_GAME,
          _build_message_game("You trim the sails, catching the wind for a burst of speed!", msg_type=5),
          "MESSAGE_GAME")
    if tier is not None:
        from api.skills.skill_xp import stat_advance
        stat_advance(session, STAT_SAILING, tier.trim_xp)

    # 2. Player anim + restore helm face south (the OPLOC dispatcher
    #    set face_square toward the sail loc — snap back, same as
    #    handle_sail_set / handle_sail_unset)
    pis = session.player_info_state
    pis.set_sequence(sail.trim_start_player)
    from content.skills.sailing.sailing_helm import _instance_coord
    helm_x, helm_z = boat_type.helm_tile
    hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
    pis.set_face_square(hx, hz - 3)

    # 3. Entity context: wind VFX transition → trim ops → speedboost VFX
    #    Real game sends map_anim(wind) first, then loc ops, then map_anim(speedboost)
    from content.skills.sailing.sailing_helm import _we_sail_block
    _we_sail_block(session, region, [
        ("mapanim", sail.linen_tile, sail.vfx_wind),
        ("anim", sail.wood_tile, sail.anim_full_loop[0]),
        ("anim", session.sailing_boat_type.helm_tile, sail.trim_start_loc),
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
        ("anim", sail.linen_tile, sail.anim_full_loop[0]),
        ("mapanim", sail.linen_tile, sail.vfx_speedboost),
        ("anim", sail.wood_tile, sail.anim_full_loop[1]),
    ])

    # 4. Sounds
    _synth_sound(session, sail.synth_trim_1)
    _synth_sound(session, sail.synth_trim_2)

    # 5. Start boost
    boost_dur = 20  # default
    if tier is not None:
        boost_dur = tier.boost_ticks.get(boat_type.key, 20)
    session._trim_boosting = True
    session._trim_boost_ticks = 0
    session._trim_boost_duration = boost_dur

    # 6. Trim loop anim after ~4 ticks (capture: tick 360 = trim+4)
    def _start_trim_loop(s):
        if not getattr(s, "_trim_boosting", False):
            return
        pis = s.player_info_state
        pis.set_sequence(sail.trim_loop_player)
        from content.skills.sailing.sailing_helm import _we_sail_block
        _reg = getattr(s, "sailing_region", None)
        if _reg is not None:
            _we_sail_block(s, _reg, [
                ("anim", s.sailing_boat_type.helm_tile, sail.trim_loop_loc),
            ])
    queue_action(session, 4, _start_trim_loop)

    logger.info(f"[{session.username}] TRIM: sails trimmed, "
                f"boost {boost_dur} ticks, xp={tier.trim_xp if tier else '?'}")


def _end_boost(session):
    """Speed boost expired — return to normal sailing anims."""
    boat_type = getattr(session, "sailing_boat_type", None)
    region = getattr(session, "sailing_region", None)
    if boat_type is None or region is None:
        return

    sail = boat_type.sail
    session._trim_boosting = False

    # 1. Message
    mes(session, "The wind dies down and your sails with it.")

    # 2. Player return-to-helm anim
    pis = session.player_info_state
    pis.set_sequence(sail.trim_end_player)

    # 3. Entity context: end-trim anims, normal sail loops
    from content.skills.sailing.sailing_helm import _we_sail_block
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
        ("anim", sail.linen_tile, sail.anim_full_loop[0]),
        ("anim", sail.wood_tile, sail.anim_full_loop[1]),
        ("anim", session.sailing_boat_type.helm_tile, sail.trim_end_loc),
    ])

    # 4. Restart cooldown
    session._trim_cooldown = TRIM_COOLDOWN_TICKS

    logger.info(f"[{session.username}] TRIM: boost ended")


# ═══════════════════════════════════════════════════════════════════
# TICK INTEGRATION — called from the sailing tick loop
# ═══════════════════════════════════════════════════════════════════

def trim_tick(session):
    """Per-tick trim state machine. Call from the sailing navigation
    tick (sailing_boat.py integrate or the helm keepalive loop)."""
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm:
        return

    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    navigating = mode in (MOVE_MODE_FULL, MOVE_MODE_HALF)

    # ── Active boost tick ────────────────────────────────────────
    if getattr(session, "_trim_boosting", False):
        _tick_wind_vfx(session)
        session._trim_boost_ticks += 1
        # Re-send trim loop anim every ~4 ticks (capture pattern)
        if session._trim_boost_ticks % 4 == 0:
            sail = session.sailing_boat_type.sail
            pis = session.player_info_state
            pis.set_sequence(sail.trim_loop_player)
        if session._trim_boost_ticks > getattr(
                session, "_trim_boost_duration", 20):
            _end_boost(session)
        return

    # ── Active gust window tick ──────────────────────────────────
    if getattr(session, "_trim_gust_active", False):
        session._trim_gust_ticks += 1
        _tick_wind_vfx(session)
        if session._trim_gust_ticks >= TRIM_GUST_WINDOW:
            _expire_gust(session)
        return

    # ── Cooldown countdown ───────────────────────────────────────
    if not navigating:
        return  # only count down while sailing

    cd = getattr(session, "_trim_cooldown", -1)
    if cd == -1:
        # First gust after boarding: randomize within the cooldown
        # window so it doesn't fire immediately or at a fixed delay.
        # The live game appears to use a global wind cycle — the
        # player joins mid-cycle, so the first gust varies (capture:
        # 57 ticks from navigate start to first gust).
        import random
        session._trim_cooldown = random.randint(
            TRIM_COOLDOWN_TICKS // 2, TRIM_COOLDOWN_TICKS)
        return
    if cd > 0:
        session._trim_cooldown = cd - 1
        return

    # ── Fire gust ────────────────────────────────────────────────
    _fire_gust(session)


def cancel_trim(session):
    """Cancel any active gust or boost (called on lower sails,
    disembark, stop-navigating). Silent — no messages."""
    session._trim_gust_active = False
    session._trim_boosting = False
    session._trim_cooldown = TRIM_COOLDOWN_TICKS


# ═══════════════════════════════════════════════════════════════════
# REGISTRATION
# ═══════════════════════════════════════════════════════════════════

def register_trim_timer(bus, server):
    """Wire the trim tick into the sailing loop. The gust timer
    runs as part of the per-tick sailing integration, not as a
    separate event bus subscription — trim_tick() is called by
    the helm keepalive or boat integrate loop."""
    # No bus subscription needed — trim_tick is called explicitly.
    # This function exists as a hook point for future wiring.
    logger.info("Sailing trim: registered (tick-driven, no bus sub)")
