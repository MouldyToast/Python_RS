"""Unified interaction + movement processor.

OpenRune PlayerInteractionProcessor.kt — interleaves range-checking
and handler dispatch with movement so there is never a tick where the
player has a target but no walk destination.

Called once per player per tick from PlayerMainProcess, replacing the
old separate  process_movement → deferred-interaction → combat  chain.

Target path:  engine/interact/interaction_processor.py
"""

import logging

from engine.game.movement import process_movement, set_route
from engine.routefinder.collision_flags import BLOCK_PLAYERS
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach_strategy import bounds_collide

logger = logging.getLogger("rsprox.interact")


# ------------------------------------------------------------------
# Public entry point
# ------------------------------------------------------------------

def process_interaction(session, map_loader, bus, tick):
    """Per-tick interaction + movement processing.

    Mirrors OpenRune PlayerInteractionProcessor.process():
      1. pre-movement interaction check
      2. re-route if pathing target moved
      3. movement
      4. post-movement interaction check
      5. clear completed interaction
    """
    interaction = session.interaction

    if interaction is None:
        # No pending interaction — plain movement (map clicks etc.)
        process_movement(session, map_loader)
        return

    # ── Validate target ──
    if not _validate(session, interaction):
        _clear(session)
        process_movement(session, map_loader)
        return

    # ── Reset per-tick flags (rsmod preMovementInteraction) ──
    interaction.interacted = False
    interaction.ap_range_called = False
    interaction.persist = False

    # ── 1. Pre-movement interaction check ──
    step = _early_step(session, interaction)
    if step == "fire_op":
        _fire_op(session, interaction, bus, tick)
    elif step == "fire_ap":
        _fire_ap(session, interaction, bus, tick)

    if step in ("fire_op", "fire_ap"):
        if session.interaction is not interaction:
            # Handler replaced the interaction — it starts clean next
            # cycle (rsmod: newInteractionSet aborts the route and
            # clearFinishedInteraction leaves the new one alone).
            return
        # One-shot (Talk-to, manual cast that stopped combat): done.
        # keep_alive/set_ap_range keep it alive and fall through.
        if interaction.completed:
            _clear(session)
            return

    # ── 2. Re-route if pathing target moved ──
    if interaction.is_pathing and not interaction.interacted:
        _reroute(session, interaction)

    # ── 3. Movement ──
    process_movement(session, map_loader)

    # ── 4. Post-movement interaction check ──
    if not interaction.interacted:
        step = _late_step(session, interaction)
        if step == "fire_op":
            _fire_op(session, interaction, bus, tick)
        elif step == "fire_ap":
            _fire_ap(session, interaction, bus, tick)
        elif step == "unreachable":
            from api.player_output.output import _msg
            _msg(session, "I can't reach that!")
            _clear(session)
            return

    # ── 5. Clear completed interaction ──
    # rsmod clearFinishedInteraction: uses the MOST UP-TO-DATE
    # session.interaction, not the local reference, so an interaction
    # newly set by the handler is never cleared by the old one's
    # completion. (The `live is interaction` guard did the opposite —
    # it left a completed replacement uncleared.)
    live = session.interaction
    if live is not None and live.completed:
        _clear(session)


# ------------------------------------------------------------------
# Step determination — OpenRune Interactions.earlyStep / lateStep
# ------------------------------------------------------------------

def _early_step(session, interaction):
    """Pre-movement check — rsmod Interactions.earlyStep.  Returns
    ``"fire_op"``, ``"fire_ap"``, or ``"continue"``.

    op and ap are now distinct return values because rsmod's
    processInteractionStep treats them differently: TriggerScriptOp sets
    `interacted` unconditionally, TriggerScriptAp un-sets it when the
    script called apRange.
    """
    in_op = _in_op_range(session, interaction)
    in_ap = _in_ap_range(session, interaction)

    if interaction.is_pathing:
        # Pathing (NPC): op triggers fire pre-movement (no hasMoved gate).
        if in_op and interaction.has_op_trigger:
            return "fire_op"
        if in_ap and interaction.has_ap_trigger:
            return "fire_ap"
    else:
        # Static (loc/obj): only ap fires pre-movement; op waits for
        # the post-movement !hasMoved check.
        if in_ap and interaction.has_ap_trigger:
            return "fire_ap"

    return "continue"


def _late_step(session, interaction):
    """Post-movement check — rsmod Interactions.lateStep.  Returns
    ``"fire_op"``, ``"fire_ap"``, ``"unreachable"``, or ``"continue"``."""
    in_op = _in_op_range(session, interaction)
    in_ap = _in_ap_range(session, interaction)
    moved = _has_moved(session)

    if interaction.is_pathing:
        # Pathing (NPC): fires regardless of hasMoved.
        if in_op and interaction.has_op_trigger:
            return "fire_op"
        if in_ap and interaction.has_ap_trigger:
            return "fire_ap"
    else:
        # Static (loc/obj): op fires only when player did NOT move.
        if in_op and interaction.has_op_trigger and not moved:
            return "fire_op"
        if in_ap and interaction.has_ap_trigger:
            return "fire_ap"

    # Unreachable: route exhausted and still not in range.
    if not moved and _route_empty(session):
        return "unreachable"

    return "continue"


# ------------------------------------------------------------------
# Range checks
# ------------------------------------------------------------------

def _in_op_range(session, interaction):
    """Adjacent / touching the target — uses ReachStrategy for wall-aware checks."""
    from engine.routefinder.reach_strategy import reached as _reached
    collision = getattr(session, '_collision_ref', None)

    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None:
            return False
        size = npc.size
        if bounds_collide(session.cur_x, session.cur_z,
                          npc.cur_x, npc.cur_z, 1, 1, size, size):
            return False          # standing INSIDE the footprint
        # Distanced NPCs (behind counters): Chebyshev ≤ 1, ignore walls.
        # Matches Zenyte DistancedEntityStrategy(npc, 1).
        from engine.interact.distanced_npcs import DISTANCED_NPCS
        npc_id = getattr(npc, 'type_id', getattr(npc, 'id', -1))
        if npc_id not in DISTANCED_NPCS and collision is not None:
            return _reached(collision, session.cur_level,
                            session.cur_x, session.cur_z,
                            npc.cur_x, npc.cur_z,
                            size, size, src_size=1,
                            loc_shape=-2)
        # Chebyshev distance ≤ 1 to the NPC footprint.
        nx = max(npc.cur_x, min(session.cur_x, npc.cur_x + size - 1))
        nz = max(npc.cur_z, min(session.cur_z, npc.cur_z + size - 1))
        return max(abs(session.cur_x - nx), abs(session.cur_z - nz)) <= 1
    else:
        goal = getattr(interaction, "exact_goal", None)
        if goal is not None:
            # Custom approach goal (loc_route_goals): reached means
            # standing on the goal tile, nothing else — the Reach
            # Strategy cannot approach these locs at all (stepping
            # stones in water etc.).
            return (session.cur_x, session.cur_z) == tuple(goal)
        tx, tz = interaction.target_x, interaction.target_z
        tw, tl = interaction.target_w, interaction.target_l
        # ── World entity ride: cross-world reach ──
        # A root-world loc cannot be pathed to from instance coords —
        # evaluate reach from the player's ROOT position instead.
        # Capture (disembark.txt ticks 32-33): oploc1 on the gangplank
        # at (3051,3193) fires the disembark with NO movement while the
        # player stands at the helm, root-mapped (3053,3193) — distance
        # 2 from the target. Cross-world, so the wall-aware
        # ReachStrategy and the level check don't apply; bounded
        # chebyshev against the target footprint from the ride root.
        # Bound 8 covers the 8x8 boat footprint + adjacent dock tiles
        # without letting far-pier locs fire from the deck.
        from api.instances.instance_region import in_instance_area
        we_ride = getattr(session, "worldentity_ride", None)
        if we_ride is not None and in_instance_area(session.cur_x) \
                and not in_instance_area(tx):
            rx, rz = we_ride[1], we_ride[2]
            nx = max(tx, min(rx, tx + tw - 1))
            nz = max(tz, min(rz, tz + tl - 1))
            return max(abs(rx - nx), abs(rz - nz)) <= 8
        shape = interaction.loc_shape
        angle = interaction.loc_angle
        access = interaction.block_access_flags
        if collision is not None:
            return _reached(collision, session.cur_level,
                            session.cur_x, session.cur_z,
                            tx, tz, tw, tl, src_size=1,
                            loc_angle=angle, loc_shape=shape,
                            block_access_flags=access)
        # Boot-edge only (§60): see the pathing branch above.
        nx = max(tx, min(session.cur_x, tx + tw - 1))
        nz = max(tz, min(session.cur_z, tz + tl - 1))
        return max(abs(session.cur_x - nx), abs(session.cur_z - nz)) <= 1


def _in_ap_range(session, interaction):
    """Within approach distance of the target footprint AND with line
    of sight to it.

    rsmod PlayerInteractionProcessor.isValidApRange: Chebyshev distance
    to the footprint first, then hasLineOfSight with
    extraFlag=BLOCK_PLAYERS — for every interaction kind, not just
    combat. This is what stops ranged and magic firing through walls,
    fences and windows: the ap trigger simply does not fire without a
    clear ray, so `interacted` stays False, step 2 re-routes and the
    player closes until the ray opens. The combat scripts hold no
    raycast of their own (rsmod PvNCombatScript gates on distance
    only) — §58's "LOS belongs in the combat gate" was wrong about
    rsmod and would have deadlocked behind walls.
    """
    if interaction.ap_range < 0:
        return False              # ap_range(-1) = no ap, wait for op
    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None:
            return False
        tx, tz = npc.cur_x, npc.cur_z
        tw = tl = npc.size
        if bounds_collide(session.cur_x, session.cur_z,
                          tx, tz, 1, 1, tw, tl):
            return False          # inside footprint
    else:
        tx, tz = interaction.target_x, interaction.target_z
        tw, tl = interaction.target_w, interaction.target_l

    nx = max(tx, min(session.cur_x, tx + tw - 1))
    nz = max(tz, min(session.cur_z, tz + tl - 1))
    if max(abs(session.cur_x - nx),
           abs(session.cur_z - nz)) > interaction.ap_range:
        return False

    collision = getattr(session, '_collision_ref', None)
    if collision is None:
        return True               # boot-edge only (§60): no map yet
    return has_line_of_sight(collision, session.cur_level,
                             session.cur_x, session.cur_z, tx, tz,
                             1, 1, tw, tl, extra_flag=BLOCK_PLAYERS)


# ------------------------------------------------------------------
# Movement / re-routing
# ------------------------------------------------------------------

def _reroute(session, interaction):
    """NPC moved — update walk target so the player tracks it."""
    npc = interaction.target_npc
    if npc is None:
        return
    interaction.target_x = npc.cur_x
    interaction.target_z = npc.cur_z
    interaction.target_w = npc.size
    interaction.target_l = npc.size

    # Route to the NPC's SW corner — the BFS uses ReachStrategy
    # (exclusive rectangle) to find the right approach tile.
    if (session.target_x, session.target_z) != (npc.cur_x, npc.cur_z):
        # Guard is load-bearing: set_route nulls the in-progress route
        # (forcing a BFS recompute); only re-route when the NPC moved.
        set_route(session, npc.cur_x, npc.cur_z, npc.size, npc.size,
                  shape=-2)


# ------------------------------------------------------------------
# Handler dispatch
# ------------------------------------------------------------------

def _publish(session, interaction, bus, tick):
    """Publish the bus event, passing the interaction for ap_range."""
    kwargs = dict(interaction.bus_kwargs)
    kwargs["session"] = session
    kwargs["tick"] = tick
    kwargs["interaction"] = interaction

    bus.publish(interaction.bus_event, interaction.bus_key, **kwargs)


def _fire_op(session, interaction, bus, tick):
    """rsmod InteractionStep.TriggerScriptOp — `interacted` is set
    unconditionally; an op fire never requests further approach."""
    _publish(session, interaction, bus, tick)
    interaction.interacted = True


def _fire_ap(session, interaction, bus, tick):
    """rsmod InteractionStep.TriggerScriptAp.

    The handler decides, per fire, whether it acted or is still
    approaching:

      * acted / holding at the attack-delay gate → keep_alive(): the
        cycle stays `interacted`, so no re-route and no post-movement
        re-fire. The player holds position between swings.
      * declined, still approaching → set_ap_range(d): `interacted` is
        un-set so step 2 (re-route, which tracks a moving target) and
        step 4 (post-movement fire, which swings the instant the player
        enters weapon range) both still run this cycle.

    Deviation from rsmod: rsmod caches routeDestination, aborts it
    around the trigger, and restores it in the apRangeCalled branch so
    the script observes an empty route. rsprox-py handlers never read
    the route, so only the `interacted` half of the contract is ported.
    """
    interaction.ap_range_called = False
    _publish(session, interaction, bus, tick)
    interaction.interacted = True

    if session.interaction is not interaction:
        # Handler re-engaged (spec attack, weapon impl, ...) — the new
        # interaction owns routing from here (rsmod newInteractionSet).
        return
    if interaction.ap_range_called:
        interaction.interacted = False


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _validate(session, interaction):
    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None or getattr(npc, "dead", False):
            return False
        if npc.level != session.cur_level:
            return False
        return True
    # locs/objs: treat as always valid for now
    return True


def _has_moved(session):
    return (session.cur_x != session.prev_x or
            session.cur_z != session.prev_z)


def _route_empty(session):
    return (session.target_x < 0 and
            (session._route is None or len(session._route) == 0))


def _clear(session):
    """Clear the interaction.  Does NOT clear movement — a map-click
    walk that was active before the interaction may still be valid."""
    session.interaction = None
