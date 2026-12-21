from api.player.actions import replace_action
from engine.game.inv import INV_INVENTORY
from engine.game.movement import set_route
from engine.interact.interaction_state import InteractionState, NpcTarget


def start_player_approach(session, target, info, players, bus):
    index = info["index"]
    level = session.cur_level

    def active(player):
        return (player.logged_in and player.fully_ready and player.cur_level == level
                and player.hp > 0 and player.combat.dying_ticks < 0)

    def target_is_present():
        return (players.get(index) is target and index in session.player_info_state._high_res_set
                and players.get(session.player_index) is session and active(session) and active(target))

    replace_action(session, bus)
    session.interaction = InteractionState(
        kind="player", op="t", bus_event="player_ap_t", bus_key=info["component"],
        bus_kwargs={"target": target, "info": info},
        pathing_target=target, target_x=target.cur_x, target_z=target.cur_z,
        has_op_trigger=False, has_ap_trigger=True, target_is_present=target_is_present,
    )
    set_route(session, target.cur_x, target.cur_z, shape=-2, client_request=True)
    if info["ctrl"]:
        session.ctrl_run = not session.running


def start_npc_op(session, npc, world, bus, op, op_text, info, *, client_request=False):
    if bus is None:
        return False
    event, key = f"npc_op{op}", npc.type_id
    if not bus.contains(event, key):
        event, key = f"{event}_text", hash(op_text.lower())
        if not bus.contains(event, key):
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
        return (target.is_present(world, session.cur_level)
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


def start_npc_attack(session, npc, world, bus):
    ops = npc.defn.ops if npc.defn else {}
    for op, text in ops.items():
        if text and text.lower() == "attack":
            info = {"index": npc.index, "subop": 0, "npc": npc}
            return start_npc_op(session, npc, world, bus, op, text, info)
    return False
