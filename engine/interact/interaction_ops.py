from engine.game.movement import set_route
from engine.interact.interaction_state import InteractionState


def start_player_approach(session, target, info, players, bus):
    from api.combat.combat_commons import cancel
    from api.player_output.ui_api import clear_pending_action

    index = info["index"]
    level = session.cur_level

    def active(player):
        return (player.logged_in and player.fully_ready and player.cur_level == level
                and player.hp > 0 and player.combat.dying_ticks < 0)

    def target_is_present():
        return (players.get(index) is target and index in session.player_info_state._high_res_set
                and players.get(session.player_index) is session and active(session) and active(target))

    clear_pending_action(session, bus)
    cancel(session)
    session.interaction = InteractionState(
        kind="player", op="t", bus_event="player_ap_t", bus_key=info["component"],
        bus_kwargs={"target": target, "info": info},
        pathing_target=target, target_x=target.cur_x, target_z=target.cur_z,
        has_op_trigger=False, has_ap_trigger=True, target_is_present=target_is_present,
    )
    set_route(session, target.cur_x, target.cur_z, shape=-2, client_request=True)
    if info["ctrl"]:
        session.ctrl_run = not session.running


def resolve_npc_op_event(bus, npc_type_id, op, op_text):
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
        pathing_target=npc,
        target_x=npc.cur_x,
        target_z=npc.cur_z,
        target_w=npc.size,
        target_l=npc.size,
        has_op_trigger=True,
        has_ap_trigger=True,
    )
    set_route(session, npc.cur_x, npc.cur_z, npc.size, npc.size, shape=-2)
    return True
