"""Shared NPC operation resolution for clicks and programmatic interactions."""


def resolve_npc_op_event(bus, npc_type_id, op, op_text):
    """(bus_event, bus_key) for an NPC op, or (None, None) if no
    handler is registered. Specific-before-generic, matching
    _handle_npc's dispatch order."""
    if bus is None:
        return None, None
    ev = f"npc_op{op}"
    if bus.keyed.contains(ev, npc_type_id):
        return ev, npc_type_id
    ev_text = f"npc_op{op}_text"
    text_key = hash(op_text.lower())
    if bus.keyed.contains(ev_text, text_key):
        return ev_text, text_key
    if op_text.lower() == "attack" and bus.keyed.contains("npc_op2_default", -1):
        return "npc_op2_default", -1
    return None, None


def npc_approach_event(bus, op_event):
    if op_event == "npc_op2_default" and bus.keyed.contains("npc_ap2_default", -1):
        return "npc_ap2_default"
    return None


def start_npc_attack(session, npc, bus):
    """Programmatic Attack interaction — OpenRune
    PlayerExtensions.combatRetaliate's ``player.opNpc2(npc)``:
    auto-retaliate, NPC aggro, and scripted boss aggression create the
    SAME interaction a manual Attack click creates, and the
    interaction processor fires the selected trigger — which owns
    targeting, validation, mode/range, and swinging. Returns True if
    an interaction was stored (an Attack op with a registered handler
    exists), False otherwise."""
    from engine.interact.interaction_state import InteractionState
    from engine.interact.interaction_state import request_route
    from engine.game.movement.route_request import RouteRequestPathingEntity

    ops = npc.defn.ops if npc.defn else {}
    op = next((o for o, t in ops.items()
               if t and t.lower() == "attack"), None)
    if op is None:
        return False
    bus_event, bus_key = resolve_npc_op_event(bus, npc.type_id, op, ops[op])
    if bus_event is None:
        return False

    info = {"index": npc.slot_id, "subop": 0, "npc": npc}
    approach = npc_approach_event(bus, bus_event)
    session.interaction = InteractionState(
        kind="npc",
        op=op,
        bus_event=bus_event,
        bus_key=bus_key,
        bus_kwargs={"npc": npc, "info": info},
        is_pathing=True,
        target_npc=npc,
        target_x=npc.cur_x,
        target_z=npc.cur_z,
        target_w=npc.size,
        target_l=npc.size,
        has_op_trigger=True,
        has_ap_trigger=approach is not None,
        approach_event=approach,
    )
    request_route(session, RouteRequestPathingEntity(npc.avatar))
    return True
