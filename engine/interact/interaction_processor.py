"""Process movement and queued interactions during the player tick."""

import logging

from api.player.player_extensions import clear_interaction_route
from engine.game.movement.route_request import RouteRequestPathingEntity
from engine.routefinder.collision_flags import BLOCK_PLAYERS
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach.rectangular_bounds import collides as bounds_collide

logger = logging.getLogger("rsprox.interact")


def process_interaction(session, movement, bus, tick):
    interaction = session.interaction

    if interaction is None:
        movement.process(session)
        return

    if not _validate(session, interaction):
        clear_interaction_route(session)
        return

    interaction.interacted = False
    interaction.ap_range_called = False
    interaction.persist = False

    interaction_step = _early_step(session, interaction)
    if interaction_step == "fire_op":
        _fire_op(session, interaction, bus, tick)
    elif interaction_step == "fire_ap":
        _fire_ap(session, interaction, bus, tick)

    if interaction_step in ("fire_op", "fire_ap"):
        if session.interaction is not interaction:
            # A replacement interaction starts on the next tick.
            return
        if interaction.completed:
            _clear(session)
            return
    elif interaction.action_state is not None:
        _clear(session)
        movement.process(session)
        return

    if interaction.is_pathing and not interaction.interacted and session.route_destination.size <= 1:
        _reroute(session, interaction)

    movement.process(session)

    if session.interaction is not interaction:
        return

    if not interaction.interacted:
        if not _validate(session, interaction):
            clear_interaction_route(session)
            return
        interaction_step = _late_step(session, interaction)
        if interaction_step == "fire_op":
            _fire_op(session, interaction, bus, tick)
        elif interaction_step == "fire_ap":
            _fire_ap(session, interaction, bus, tick)
        elif interaction_step == "unreachable":
            from api.player_output.output import _msg
            _msg(session, "I can't reach that!")
            _clear(session)
            return

    current_interaction = session.interaction
    if current_interaction is not None and current_interaction.completed:
        _clear(session)


def _early_step(session, interaction):
    """Check triggers before movement. Static target ops wait for the late step."""
    in_operation_range = _in_op_range(session, interaction)
    in_approach_range = _in_ap_range(session, interaction)

    # A suspended static operation can resume only while its target remains in reach.
    if (not interaction.is_pathing and interaction.action_state is not None
            and interaction.has_op_trigger and in_operation_range):
        return "fire_op"

    if interaction.is_pathing:
        if in_operation_range and interaction.has_op_trigger:
            return "fire_op"
        if in_approach_range and interaction.has_ap_trigger:
            return "fire_ap"
    else:
        if in_approach_range and interaction.has_ap_trigger:
            return "fire_ap"

    return "continue"


def _late_step(session, interaction):
    """Check triggers after movement and report exhausted routes."""
    in_operation_range = _in_op_range(session, interaction)
    in_approach_range = _in_ap_range(session, interaction)
    player_moved = _has_moved(session)

    if interaction.is_pathing:
        if in_operation_range and interaction.has_op_trigger:
            return "fire_op"
        if in_approach_range and interaction.has_ap_trigger:
            return "fire_ap"
    else:
        if in_operation_range and interaction.has_op_trigger and not player_moved:
            return "fire_op"
        if in_approach_range and interaction.has_ap_trigger:
            return "fire_ap"

    if not player_moved and _route_empty(session):
        return "unreachable"

    return "continue"


def _in_op_range(session, interaction):
    """Check reach for an operation against the target footprint."""
    from engine.routefinder.reach_strategy import reached
    collision = getattr(session, '_collision_ref', None)

    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None:
            return False
        size = npc.size
        if bounds_collide(session.cur_x, session.cur_z,
                          npc.cur_x, npc.cur_z, 1, 1, size, size):
            return False
        # NPCs behind counters use distance alone so the counter does not block interaction.
        from engine.interact.distanced_npcs import DISTANCED_NPCS
        npc_id = getattr(npc, 'type_id', getattr(npc, 'id', -1))
        if npc_id not in DISTANCED_NPCS and collision is not None:
            return reached(
                collision, session.cur_level, session.cur_x, session.cur_z,
                npc.cur_x, npc.cur_z, size, size, src_size=1, loc_shape=-2,
            )
        nearest_x = max(npc.cur_x, min(session.cur_x, npc.cur_x + size - 1))
        nearest_z = max(npc.cur_z, min(session.cur_z, npc.cur_z + size - 1))
        return max(abs(session.cur_x - nearest_x), abs(session.cur_z - nearest_z)) <= 1
    else:
        exact_goal = getattr(interaction, "exact_goal", None)
        if exact_goal is not None:
            return (session.cur_x, session.cur_z) == tuple(exact_goal)
        target_x, target_z = interaction.target_x, interaction.target_z
        target_width, target_length = interaction.target_w, interaction.target_l
        # Check dock interactions from the ride’s root coordinates while aboard.
        # Eight tiles cover the boat footprint and adjacent dock tiles.
        from api.instances.instance_region import in_instance_area
        worldentity_ride = getattr(session, "worldentity_ride", None)
        if worldentity_ride is not None and in_instance_area(session.cur_x) \
                and not in_instance_area(target_x):
            root_x, root_z = worldentity_ride[1], worldentity_ride[2]
            nearest_x = max(target_x, min(root_x, target_x + target_width - 1))
            nearest_z = max(target_z, min(root_z, target_z + target_length - 1))
            return max(abs(root_x - nearest_x), abs(root_z - nearest_z)) <= 8
        shape = interaction.loc_shape
        angle = interaction.loc_angle
        block_access_flags = interaction.block_access_flags
        if collision is not None:
            return reached(
                collision, session.cur_level, session.cur_x, session.cur_z,
                target_x, target_z, target_width, target_length, src_size=1,
                loc_angle=angle, loc_shape=shape, block_access_flags=block_access_flags,
            )
        # Startup can reach this fallback before the collision map is attached.
        nearest_x = max(target_x, min(session.cur_x, target_x + target_width - 1))
        nearest_z = max(target_z, min(session.cur_z, target_z + target_length - 1))
        return max(abs(session.cur_x - nearest_x), abs(session.cur_z - nearest_z)) <= 1


def _in_ap_range(session, interaction):
    """Check approach distance and line of sight to the target footprint."""
    if interaction.ap_range < 0:
        return False  # A negative approach range waits for the op trigger.
    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None:
            return False
        target_x, target_z = npc.cur_x, npc.cur_z
        target_width = target_length = npc.size
        if bounds_collide(session.cur_x, session.cur_z,
                          target_x, target_z, 1, 1, target_width, target_length):
            return False
    else:
        target_x, target_z = interaction.target_x, interaction.target_z
        target_width, target_length = interaction.target_w, interaction.target_l

    nearest_x = max(target_x, min(session.cur_x, target_x + target_width - 1))
    nearest_z = max(target_z, min(session.cur_z, target_z + target_length - 1))
    if max(abs(session.cur_x - nearest_x),
           abs(session.cur_z - nearest_z)) > interaction.ap_range:
        return False

    collision = getattr(session, '_collision_ref', None)
    if collision is None:
        return True
    return has_line_of_sight(collision, session.cur_level,
                             session.cur_x, session.cur_z, target_x, target_z,
                             1, 1, target_width, target_length, extra_flag=BLOCK_PLAYERS)


def _reroute(session, interaction):
    npc = interaction.target_npc
    if npc is None:
        return
    interaction.target_x = npc.cur_x
    interaction.target_z = npc.cur_z
    interaction.target_w = npc.size
    interaction.target_l = npc.size

    if not _in_op_range(session, interaction):
        session.route_request = RouteRequestPathingEntity(npc.avatar)


def _publish(session, interaction, bus, tick, event=None):
    kwargs = dict(interaction.bus_kwargs)
    kwargs["session"] = session
    kwargs["tick"] = tick
    kwargs["interaction"] = interaction

    bus.publish(event or interaction.bus_event, interaction.bus_key, **kwargs)


def _fire_op(session, interaction, bus, tick):
    _publish(session, interaction, bus, tick)
    interaction.interacted = True


def _fire_ap(session, interaction, bus, tick):
    """Let an approach handler request continued movement via set_ap_range."""
    waypoints = session.route_destination.to_list()
    speed = session.temp_move_speed
    session.abort_route()
    interaction.ap_range_called = False
    _publish(session, interaction, bus, tick, interaction.approach_event)
    interaction.interacted = True

    if session.interaction is not interaction:
        session.abort_route()
    elif interaction.ap_range_called:
        session.route_destination.add_all(waypoints)
        session.temp_move_speed = speed
        interaction.interacted = False


def _validate(session, interaction):
    if interaction.target_is_present is not None and not interaction.target_is_present():
        return False
    if interaction.is_pathing:
        npc = interaction.target_npc
        if npc is None or getattr(npc, "dead", False):
            return False
        if npc.level != session.cur_level:
            return False
        return True
    return True


def _has_moved(session):
    return (session.cur_x != session.prev_x or
            session.cur_z != session.prev_z)


def _route_empty(session):
    return session.route_request is None and session.route_destination.is_empty()


def _clear(session):
    """Clear a queued interaction while preserving the current walk route."""
    session.interaction = None
