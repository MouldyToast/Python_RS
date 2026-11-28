"""engine/interact/interaction_ops.py — programmatic interaction entry
points.

rsmod equivalent: the PlayerExtensions opNpc*/combat helper layer —
the player-API surface that BOTH the net handler
(interaction_dispatcher._handle_npc) and content code (auto-retaliate
today; NPC aggro and boss scripts next) call into. The dispatcher owns
packet → interaction; this module owns script → interaction.

resolve_npc_op_event is THE single op→bus-event resolution — specific
``npc_op{n}`` by type_id first, then generic ``npc_op{n}_text`` by
lowercased op-text hash. The dispatcher and every programmatic caller
share it, so the two paths cannot drift.
"""

import logging

logger = logging.getLogger("rsprox.interact")


def resolve_npc_op_event(bus, npc_type_id, op, op_text):
    """(bus_event, bus_key) for an NPC op, or (None, None) if no
    handler is registered. Specific-before-generic, matching
    _handle_npc's dispatch order."""
    if bus is None:
        return None, None
    ev = f"npc_op{op}"
    if bus.contains(ev, npc_type_id):
        return ev, npc_type_id
    ev_text = f"npc_op{op}_text"
    text_key = hash(op_text.lower())
    if bus.contains(ev_text, text_key):
        return ev_text, text_key
    return None, None


def start_npc_attack(session, npc, bus):
    """Programmatic Attack interaction — OpenRune
    PlayerExtensions.combatRetaliate's ``player.opNpc2(npc)``:
    auto-retaliate, NPC aggro, and scripted boss aggression create the
    SAME interaction a manual Attack click creates, and the
    interaction processor fires handle_attack_click — which owns
    targeting, validation, mode/range, and swinging. Returns True if
    an interaction was stored (an Attack op with a registered handler
    exists), False otherwise."""
    from engine.interact.interaction_state import InteractionState
    from engine.game.movement import set_route

    ops = npc.defn.ops if npc.defn else {}
    op = next((o for o, t in ops.items()
               if t and t.lower() == "attack"), None)
    if op is None:
        return False
    bus_event, bus_key = resolve_npc_op_event(bus, npc.type_id, op, ops[op])
    if bus_event is None:
        return False

    info = {"index": npc.index, "subop": 0, "npc": npc}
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
        has_ap_trigger=True,
    )
    # Route to the NPC — the same exclusive-rectangle request the
    # dispatcher NPC block and the processor's _reroute make (rsmod
    # opNpc issues a RouteRequestPathingEntity, never a pre-picked
    # tile). Replaces the dead _adjacent_dest write (audit v4 §56 /
    # move #23): that target-only write carried no route_* strategy
    # fields — a stale-field trap of the walk-click class, clobbered
    # same-tick by _reroute today, live the day _reroute's guard
    # changed.
    set_route(session, npc.cur_x, npc.cur_z, npc.size, npc.size,
              shape=-2)
    return True
