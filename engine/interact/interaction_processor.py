"""Process movement and queued interactions during the player tick."""

from api.player.actions import cancel_approach, stop_follow
from engine.game.movement import process_movement, set_route
from engine.game.player_queue import is_delayed
from engine.interact.interaction_ops import INVENTORY_COMPONENT, in_op_reach, player_target_present
from engine.routefinder.collision_flags import BLOCK_PLAYERS, BLOCK_TILE
from engine.routefinder.line_validator import has_line_of_sight
from engine.routefinder.reach_strategy import bounds_collide, footprint_distance


def process_follow(session, players):
    """A live Follow can outlast the observer view, but never a leader teleport."""
    target = getattr(session, "follow_target", None)
    if target is None:
        return
    if (target.teleport_serial != session.followed_teleport_serial
            or not player_target_present(session, players, target.player_index, target, require_visible=False)):
        stop_follow(session)
        return
    session.player_info_state.set_face_player(target.player_index)
    if is_delayed(session):
        return

    snapshot = getattr(target, "follow_snapshot", None)
    x, z, trail, moving = snapshot or (target.cur_x, target.cur_z, None, False)
    here = session.cur_x, session.cur_z
    if not moving and footprint_distance(*here, x, z, 1, 1) == 1:
        return

    if trail is not None and footprint_distance(*trail, x, z, 1, 1) == 1:
        destination = trail
    else:
        # TSPS breaks equal Chebyshev distances south, north, west, east.
        collision = getattr(session, "_collision_ref", None)
        sides = ((x, z - 1), (x, z + 1), (x - 1, z), (x + 1, z))
        free = (tile for tile in sides
                if collision is None or not collision.get(*tile, session.cur_level) & BLOCK_TILE)
        destination = min(free, key=lambda tile: footprint_distance(*here, *tile, 1, 1), default=None)
    if destination is not None and destination != here:
        set_route(session, *destination, run_override=session.ctrl_run)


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

    if _dispatch_in_range(session, interaction, bus, tick, before_movement=True):
        if session.interaction is not interaction:
            # A replacement interaction starts on the next tick.
            return
        if interaction.completed:
            _clear(session)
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
        fired = _dispatch_in_range(session, interaction, bus, tick, before_movement=False)
        if not fired and not _has_moved(session) and _route_empty(session):
            from api.player_output.output import _msg
            _msg(session, "I can't reach that!")
            _abort(session, interaction)
            return

    if session.interaction is interaction and interaction.completed:
        _clear(session)


def _dispatch_in_range(session, interaction, bus, tick, *, before_movement):
    """Prefer operations. Static targets require a stationary post-movement check."""
    can_operate = interaction.pathing_target is not None or (
        not before_movement and not _has_moved(session)
    )
    operate = interaction.has_op_trigger and can_operate and _in_op_range(session, interaction)
    if not operate and not (interaction.has_ap_trigger and _in_ap_range(session, interaction)):
        return False

    # Only the current handler can request another approach. An early request
    # must not keep a completed late operation alive.
    interaction.ap_range_called = False
    _publish(session, interaction, bus, tick)
    interaction.interacted = operate or not interaction.ap_range_called
    return True


def _in_op_range(session, interaction):
    """Check reach for an operation against the target footprint."""
    x, z = interaction.target_x, interaction.target_z
    width, length = interaction.target_w, interaction.target_l
    if interaction.kind == "npc":
        from engine.interact.distanced_npcs import DISTANCED_NPCS
        npc = interaction.pathing_target
        if bounds_collide(session.cur_x, session.cur_z, x, z, 1, 1, width, length):
            return False
        # Counter NPCs ignore the wall between the player and the target.
        if getattr(npc, "type_id", getattr(npc, "id", -1)) in DISTANCED_NPCS:
            return footprint_distance(session.cur_x, session.cur_z, x, z, width, length) <= 1
        return in_op_reach(session, x, z, width, length, -2)

    if interaction.exact_goal is not None:
        return (session.cur_x, session.cur_z) == tuple(interaction.exact_goal)

    from api.instances.instance_region import in_instance_area
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None and in_instance_area(session.cur_x) and not in_instance_area(x):
        # The root and eight-tile radius cover the boat footprint and dock.
        return footprint_distance(ride[1], ride[2], x, z, width, length) <= 8
    return in_op_reach(session, x, z, width, length, interaction.loc_shape,
                       interaction.loc_angle, interaction.block_access_flags)


def _in_ap_range(session, interaction):
    """Check approach distance and line of sight to the target footprint."""
    if interaction.ap_range < 0:
        return False  # A negative approach range waits for the op trigger.
    target_x, target_z = interaction.target_x, interaction.target_z
    target_width, target_length = interaction.target_w, interaction.target_l
    if interaction.kind == "npc" and bounds_collide(
            session.cur_x, session.cur_z, target_x, target_z, 1, 1, target_width, target_length):
        return False

    if footprint_distance(session.cur_x, session.cur_z, target_x, target_z,
                          target_width, target_length) > interaction.ap_range:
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
                  interaction.target_w, interaction.target_l, shape=-2, run_override=session.ctrl_run)
        interaction.route_generation = session.route_generation


def _publish(session, interaction, bus, tick):
    kwargs = dict(interaction.bus_kwargs)
    kwargs["session"] = session
    kwargs["tick"] = tick
    kwargs["interaction"] = interaction

    handled = bus.publish(interaction.bus_event, interaction.bus_key, **kwargs)
    if handled or interaction.bus_event != "loc_t":
        return

    # Only inventory targets passed the slot checks before and after movement.
    info = kwargs["info"]
    if info["component"] == INVENTORY_COMPONENT:
        if bus.publish("loc_u", interaction.bus_key, **kwargs):
            return
        if bus.publish("loc_u_obj", info["obj"], **kwargs):
            return
    kwargs["dispatcher"].send_message(session, "Nothing interesting happens.")


def _abort(session, interaction):
    if interaction.kind == "npc":
        from api.player.actions import cancel_npc_target

        cancel_npc_target(session, interaction.pathing_target)
        return
    cancel_approach(session)


def _validate(session, interaction):
    if interaction.target_is_present is not None and not interaction.target_is_present():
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
