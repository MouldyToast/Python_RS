from engine.world import same_area
from api.player.actions import replace_action
from engine.game.inv import INV_INVENTORY
from engine.game.movement import clear_route, set_route
from engine.interact.interaction_state import InteractionState, NpcTarget
from engine.routefinder.reach_strategy import footprint_distance, reached

INVENTORY_COMPONENT = 149 << 16


def visible_player(session, players, index):
    target = players.get(index) if players is not None else None
    if (target is not None and target is not session and same_area(session, target) and target.logged_in and target.fully_ready
            and target.cur_level == session.cur_level and index in session.player_info_state._high_res_set):
        return target
    return None


def player_target_present(session, players, index, target):
    return (visible_player(session, players, index) is target
            and target.hp > 0 and target.combat.dying_ticks < 0)


def in_op_reach(session, x, z, width, length, shape, angle=0, access=0):
    collision = getattr(session, "_collision_ref", None)
    if collision is None:
        # Startup can precede attachment of the collision map.
        return footprint_distance(session.cur_x, session.cur_z, x, z, width, length) <= 1
    return reached(collision, session.cur_level, session.cur_x, session.cur_z, x, z,
                   width, length, src_size=1, loc_angle=angle, loc_shape=shape,
                   block_access_flags=access)


def walk_to(session, x, z, width=1, length=1, shape=-2, angle=0, access=0, *, client_request=True):
    if in_op_reach(session, x, z, width, length, shape, angle, access):
        if client_request or session.target_x >= 0:
            clear_route(session)
        return
    set_route(session, x, z, width, length, shape=shape, angle=angle, access=access,
              client_request=client_request)


def start_player_approach(session, target, info, players, bus):
    index = info["index"]
    level = session.cur_level

    def target_is_present():
        return (player_target_present(session, players, index, target)
                and players.get(session.player_index) is session
                and session.logged_in and session.fully_ready and session.cur_level == level
                and session.hp > 0 and session.combat.dying_ticks < 0)

    replace_action(session, bus)
    session.interaction = InteractionState(
        kind="player", op="t", bus_event="player_ap_t", bus_key=info["component"],
        bus_kwargs={"target": target, "info": info},
        pathing_target=target, target_x=target.cur_x, target_z=target.cur_z,
        has_op_trigger=False, has_ap_trigger=True, target_is_present=target_is_present,
    )
    set_route(session, target.cur_x, target.cur_z, shape=-2, client_request=True)
    session.interaction.route_generation = session.route_generation
    if info["ctrl"]:
        session.ctrl_run = not session.running


def resolve_op(bus, kind, op, type_id, op_text):
    """Select the event now. The interaction processor publishes it after validation."""
    if bus is None:
        return None, None
    event = f"{kind}_op{op}"
    if bus.contains(event, type_id):
        return event, type_id
    if kind == "loc":
        transition = f"loc_transition_op{op}"
        if bus.contains(transition, type_id):
            return transition, type_id
    generic = f"{event}_text"
    key = hash(op_text.lower())
    if bus.contains(generic, key):
        return generic, key
    return None, None


def start_npc_op(session, npc, world, bus, op, op_text, info, *, client_request=False):
    if not same_area(session, npc):
        return False
    event, key = resolve_op(bus, "npc", op, npc.type_id, op_text)
    if event is None:
        return False

    _queue_npc_op(session, npc, world, op, event, key, info,
                  attack=op_text.lower() == "attack", client_request=client_request)
    return True


def inventory_source_matches(session, info):
    inventory = session.invs.get(INV_INVENTORY)
    slot = info["sub"]
    item = inventory[slot] if inventory is not None and 0 <= slot < len(inventory) else None
    return item is not None and item[0] == info["obj"]


def start_npc_use(session, npc, world, bus, info):
    if not same_area(session, npc):
        return False
    event, key = "npc_u_specific", bus.compose_key(npc.type_id, info["obj"])
    if not bus.contains(event, key):
        event, key = "npc_u", npc.type_id
        if not bus.contains(event, key):
            return False

    replace_action(session, bus)
    _queue_npc_op(session, npc, world, "t", event, key, info, attack=False, client_request=True)
    session.player_info_state.set_face_entity(npc.index)
    if info["ctrl"]:
        session.ctrl_run = not session.running
    return True


def _queue_npc_op(session, npc, world, op, event, key, info, *, attack, client_request):
    target = NpcTarget(npc)

    def present():
        return (same_area(session, npc) and target.is_present(world, session.cur_level)
                and (op != "t" or inventory_source_matches(session, info)))

    session.follow_target = None
    session.interaction = InteractionState(
        kind="npc", op=op, bus_event=event, bus_key=key,
        bus_kwargs={"npc": npc, "info": info},
        pathing_target=npc, target_x=npc.cur_x, target_z=npc.cur_z,
        target_w=npc.size, target_l=npc.size,
        has_ap_trigger=attack, target_is_present=present,
    )
    set_route(session, npc.cur_x, npc.cur_z, npc.size, npc.size, shape=-2,
              client_request=client_request)
    session.interaction.route_generation = session.route_generation


def start_npc_attack(session, npc, world, bus):
    ops = npc.defn.ops if npc.defn else {}
    for op, text in ops.items():
        if text and text.lower() == "attack":
            info = {"index": npc.index, "subop": 0, "npc": npc}
            return start_npc_op(session, npc, world, bus, op, text, info)
    return False
