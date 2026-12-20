"""Process movement and queued interactions during the player tick."""

from engine.game.movement import clear_route, process_movement, set_route
from engine.game.player_queue import is_delayed
from engine.routefinder.collision_flags import BLOCK_PLAYERS
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach_strategy import bounds_collide


def process_interaction(session, map_loader, bus, tick):
    interaction = session.interaction

    if interaction is None or is_delayed(session):
        process_movement(session, map_loader)
        return

    if not _validate(session, interaction):
        _abort(session, interaction)
        process_movement(session, map_loader)
        return

    interaction.interacted = False
    interaction.ap_range_called = False
    interaction.persist = False

    interaction_step = _step(session, interaction, before_movement=True)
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
        _abort(session, interaction)
        process_movement(session, map_loader)
        return

    if interaction.pathing_target is not None and not interaction.interacted:
        _reroute(session, interaction)

    process_movement(session, map_loader)

    if session.interaction is not interaction or is_delayed(session):
        return

    if not interaction.interacted:
        if not _validate(session, interaction):
            _abort(session, interaction)
            return
        interaction_step = _step(session, interaction, before_movement=False)
        if interaction_step == "fire_op":
            _fire_op(session, interaction, bus, tick)
        elif interaction_step == "fire_ap":
            _fire_ap(session, interaction, bus, tick)
        elif interaction_step == "unreachable":
            from api.player_output.output import _msg
            _msg(session, "I can't reach that!")
            _abort(session, interaction)
            return

    if session.interaction is interaction and interaction.completed:
        _clear(session)


def _step(session, interaction, *, before_movement):
    stationary = not before_movement and not _has_moved(session)
    can_operate = interaction.pathing_target is not None or stationary
    if interaction.has_op_trigger and can_operate and _in_op_range(session, interaction):
        return "fire_op"
    if interaction.has_ap_trigger and _in_ap_range(session, interaction):
        return "fire_ap"
    if stationary and _route_empty(session):
        return "unreachable"
    return "continue"


def _in_op_range(session, interaction):
    """Check reach for an operation against the target footprint."""
    from engine.routefinder.reach_strategy import reached
    collision = getattr(session, '_collision_ref', None)

    if interaction.kind == "npc":
        npc = interaction.pathing_target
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
    target_x, target_z = interaction.target_x, interaction.target_z
    target_width, target_length = interaction.target_w, interaction.target_l
    if interaction.kind == "npc" and bounds_collide(
            session.cur_x, session.cur_z, target_x, target_z, 1, 1, target_width, target_length):
        return False

    nearest_x = max(target_x, min(session.cur_x, target_x + target_width - 1))
    nearest_z = max(target_z, min(session.cur_z, target_z + target_length - 1))
    if max(abs(session.cur_x - nearest_x),
           abs(session.cur_z - nearest_z)) > interaction.ap_range:
        return False

    collision = getattr(session, '_collision_ref', None)
    if collision is None:
        return True
    if not has_line_of_sight(collision, session.cur_level, session.cur_x, session.cur_z,
                             target_x, target_z, 1, 1, target_width, target_length, extra_flag=BLOCK_PLAYERS):
        return False
    return interaction.kind != "player" or has_line_of_sight(
        collision, session.cur_level, target_x, target_z, session.cur_x, session.cur_z, extra_flag=BLOCK_PLAYERS)


def _reroute(session, interaction):
    if (session.target_x, session.target_z) != (interaction.target_x, interaction.target_z):
        set_route(session, interaction.target_x, interaction.target_z,
                  interaction.target_w, interaction.target_l, shape=-2)


def _publish(session, interaction, bus, tick):
    kwargs = dict(interaction.bus_kwargs)
    kwargs["session"] = session
    kwargs["tick"] = tick
    kwargs["interaction"] = interaction

    bus.publish(interaction.bus_event, interaction.bus_key, **kwargs)


def _fire_op(session, interaction, bus, tick):
    _publish(session, interaction, bus, tick)
    interaction.interacted = True


def _fire_ap(session, interaction, bus, tick):
    """Let an approach handler request continued movement via set_ap_range."""
    interaction.ap_range_called = False
    _publish(session, interaction, bus, tick)
    interaction.interacted = True

    if session.interaction is not interaction:
        # The replacement interaction owns routing after re-engagement.
        return
    if interaction.ap_range_called:
        interaction.interacted = False


def _abort(session, interaction):
    if interaction.kind == "npc":
        from api.player.actions import cancel_npc_target

        cancel_npc_target(session, interaction.pathing_target)
        return
    _clear(session)


def _validate(session, interaction):
    if interaction.target_is_present is not None and not interaction.target_is_present():
        if interaction.kind in ("obj", "player"):
            clear_route(session)
        return False
    target = interaction.pathing_target
    if interaction.kind == "npc":
        interaction.target_w = interaction.target_l = target.size
    if target is not None:
        interaction.target_x, interaction.target_z = target.cur_x, target.cur_z
    return True


def _has_moved(session):
    return (session.cur_x != session.prev_x or
            session.cur_z != session.prev_z)


def _route_empty(session):
    return (session.target_x < 0 and
            (session._route is None or len(session._route) == 0))


def _clear(session):
    """Clear a queued interaction while preserving the current walk route."""
    session.interaction = None
