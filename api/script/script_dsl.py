from api.parsers import sym_resolve
from engine.events.event_bus import EventBus
from engine.game.inv import BLANK_OBJECT, InventorySelection
from engine.game.player_queue import is_delayed

__all__ = [
    # NPC ops
    "on_op_npc", "on_npc_dialogue", "on_op_npc_generic",
    "on_op_npc_t", "on_op_npc_t_specific", "on_op_npc_u", "on_op_npc_u_specific",
    # Loc ops
    "on_op_loc", "on_op_loc_generic",
    # Obj (ground item) ops
    "on_op_obj", "on_op_obj_generic",
    # Held (inventory item) ops
    "on_op_held", "on_op_held_subop",
    # Worn item ops
    "on_op_worn", "on_op_worn_subop",
    # Interface events
    "on_if_button", "on_if_button_id", "on_main_button", "on_configured_button",
    "modal_open", "on_modal_button", "on_overlay_button", "on_if_script_trigger", "on_inventory_button",
    "on_if_open",
    "on_if_button_t", "on_modal_drag", "on_inventory_drag", "on_if_drag_id",
    # Player lifecycle
    "on_player_login", "on_player_logout", "on_player_init",
    "on_game_startup",
    # Equipment
    "on_wearpos_change",
    # Timers
    "on_npc_timer", "on_npc_timer_specific",
    # Hits
    "on_modify_npc_hit", "on_npc_hit",
    # Commands
    "on_command",
]


def on_op_npc(bus, op, npc_id, handler):
    bus.subscribe(f"npc_op{op}", sym_resolve.resolve_sym("npc", npc_id), handler)


def on_npc_dialogue(bus, op, npc_id, npc_world, script, *args, max_distance=None):
    from engine.game.movement import action_position
    from api.player_output.dialogs import Dialogue
    from engine.interact.interaction_state import NpcTarget

    npc_id = sym_resolve.resolve_sym("npc", npc_id)

    def speak(session, npc, **_):
        if npc.type_id != npc_id:
            return
        target = NpcTarget(npc)
        origin = action_position(session)

        def valid():
            if not target.is_present(npc_world, session.cur_level):
                return False
            if max_distance is None:
                return action_position(session) == origin
            return max(abs(npc.cur_x - session.cur_x), abs(npc.cur_z - session.cur_z)) <= max_distance

        Dialogue(session, npc_id, npc.name, valid=valid).start(script, *args)

    on_op_npc(bus, op, npc_id, speak)


def on_op_npc_generic(bus, op, op_text, handler):
    bus.subscribe(f"npc_op{op}_text", hash(op_text.lower()), handler)


def on_op_npc_t(bus, component_name, handler):
    key = sym_resolve.resolve_sym("component", component_name)
    bus.subscribe("npc_t", key, handler)


def on_op_npc_t_specific(bus, npc_id, component_name, handler):
    comp = sym_resolve.resolve_sym("component", component_name)
    bus.subscribe("npc_t_specific",
                  EventBus.compose_key(npc_id, comp), handler)


def on_op_loc(bus, op, loc_id, handler):
    bus.subscribe(f"loc_op{op}", sym_resolve.resolve_sym("loc", loc_id), handler)


def on_op_loc_generic(bus, op, op_text, handler):
    bus.subscribe(f"loc_op{op}_text", hash(op_text.lower()), handler)


def on_op_obj(bus, op, obj_id, handler):
    bus.subscribe(f"obj_op{op}", obj_id, handler)


def on_op_obj_generic(bus, op, op_text, handler):
    bus.subscribe(f"obj_op{op}_text", hash(op_text.lower()), handler)


def on_op_held(bus, op, obj_id, handler):
    bus.subscribe(f"held_op{op}", sym_resolve.resolve_sym("obj", obj_id), handler)


def on_op_held_subop(bus, op, obj_id, handler):
    bus.subscribe(f"held_subop{op}", obj_id, handler)


def on_op_worn(bus, op, obj_id, handler):
    bus.subscribe(f"worn_op{op}", obj_id, handler)


def on_op_worn_subop(bus, op, obj_id, handler):
    bus.subscribe(f"worn_subop{op}", obj_id, handler)


def on_if_button(bus, component_name, handler):
    key = sym_resolve.resolve_sym("component", component_name)
    bus.subscribe("if_button", key, handler)


def on_if_button_id(bus, iface, child, handler):
    bus.subscribe("if_button", (iface << 16) | child, handler)


def _modal_writable(session):
    return (getattr(session, "logged_in", True)
            and not getattr(session, "main_modal_read_only", False))


def modal_open(session, modal):
    return (_modal_writable(session)
            and tuple(getattr(session, "open_modal_ifaces", ()) or ()) == modal)


def _dispatch_modal(session, handler, *args, selection=None, **kwargs):
    from api.player_output.ui_api import InputDialog, cancel_input_dialog

    if is_delayed(session):
        return
    previous = getattr(session, "pending_input", None)
    handled = handler(session, *args, **kwargs)
    if handled is False:
        return
    prompt = getattr(session, "pending_input", None)
    if isinstance(prompt, InputDialog) and prompt.cancel_on_action:
        if prompt is previous:
            cancel_input_dialog(session)
        elif selection is not None:
            prompt.selection = selection


def _button_enabled(session, component, op, sub, dynamic):
    from api.player_output.interfaces import IfEvent

    if not 1 <= op <= 32:
        return False
    if not dynamic:
        return sub == -1
    return sub >= 0 and session.ui.has_event(*component, sub, IfEvent.Op1 << (op - 1))


def on_modal_button(bus, component, modal, handler, *, ops=(1,), dynamic=False, guard=None,
                    with_data=False, itemless=False, item_ids=None):
    def handle(session, op=1, sub=-1):
        if op not in ops or not getattr(session, "logged_in", True):
            return
        if not modal_open(session, modal):
            if modal != (component[0],) or not session.ui.contains_modal(component[0]):
                return
        if not _button_enabled(session, component, op, sub, dynamic):
            return
        if guard is not None and not guard(session):
            return
        args = ()
        if with_data:
            view = getattr(session, "main_modal_data", None)
            if view is None:
                return
            args = (view,)
        if dynamic:
            _dispatch_modal(session, handler, *args, op=op, sub=sub)
        else:
            _dispatch_modal(session, handler, *args, op)

    if item_ids is not None:
        def select(session, op, sub, obj):
            if item_ids.get(sub) == obj:
                handle(session, op, sub)
            return True

        on_if_buttonx_id(bus, *component, select)
        return select
    if with_data or itemless:
        on_if_buttonx_id(bus, *component, lambda session, op, sub, obj: obj != -1)
    on_if_button_id(bus, *component, handle)
    return handle


def on_overlay_button(bus, component, handler, *, dynamic=False, with_data=False):
    actions = handler if isinstance(handler, dict) else {1: handler}

    def handle(session, op=1, sub=-1):
        if op not in actions or not getattr(session, "logged_in", True):
            return
        if not session.ui.contains_overlay(component[0]):
            return
        if not _button_enabled(session, component, op, sub, dynamic):
            return
        args = (session, sub) if dynamic else (session,)
        if with_data:
            data = session.ui.overlay_data.get(component[0])
            if data is None:
                return
            args += (data,)
        actions[op](*args)

    on_if_button_id(bus, *component, handle)


def on_if_script_trigger(bus, component, script, handler, *, arguments, modal=False):
    from api.player_output.interfaces import IfEvent

    group, child = component

    def handle(session, sub, crc, args):
        if crc != script or len(args) != arguments or not session.logged_in:
            return
        if modal:
            if not (modal_open(session, (group,)) or session.ui.contains_modal(group)):
                return
        elif not session.ui.contains_overlay(group):
            return
        if session.ui.has_event(group, child, sub, IfEvent.IfScriptTrigger):
            handler(session, sub, *args)

    bus.subscribe("if_script_trigger", group << 16 | child, handle)


def on_side_button(bus, component, action):
    def handle(session, op):
        action(session)

    on_modal_button(bus, component, (None, component[0]), handle)


def on_main_button(bus, interface, child, action):
    def handle(session, op):
        action(session)

    on_modal_button(bus, (interface, child), (interface,), handle)


def on_inventory_button(bus, component, modal, inventory, handler, *,
                        empty_slot=None, resync=None, slot_offset=0, ops=None):
    def handle(session, op, sub, obj):
        if (ops is not None and op not in ops) or not modal_open(session, modal):
            return True
        if not _button_enabled(session, component, op, sub, dynamic=True):
            return True
        sub -= slot_offset
        source = inventory(session)
        if source is None:
            return True
        if not source.matches(sub, obj):
            if (empty_slot and obj == BLANK_OBJECT and 0 <= sub < source.size
                    and source[sub] is None and not is_delayed(session)):
                if empty_slot(session, op, sub):
                    return True
            if resync:
                resync(session, source, op, sub)
            return True
        selection = InventorySelection(source, source[sub], sub)
        _dispatch_modal(session, handler, op=op, sub=sub, selection=selection)
        return True

    on_if_buttonx_id(bus, *component, handle)


def on_configured_button(bus, component, handler, *, dynamic=False):
    """A standalone modal owns its clicks even while its view is loading."""
    interface, child = component

    def handle(session, op, sub, obj):
        # The paired shipyard shop uses the same component as the item picker.
        if getattr(session, "open_modal_ifaces", None) != [interface]:
            return False
        view = getattr(session, "main_modal_data", None)
        if (view is not None and _modal_writable(session)
                and _button_enabled(session, component, op, sub, dynamic)):
            _dispatch_modal(session, handler, view, op, sub, obj)
        return True

    bus.subscribe("configured_button", (interface << 16) | child, handle)


def on_if_buttonx_id(bus, iface, child, handler):
    bus.subscribe("if_buttonx", (iface << 16) | child, handler)


def on_if_open(bus, interface, handler):
    bus.subscribe("if_open", sym_resolve.resolve_sym("interface", interface), handler)


def on_if_button_t(bus, sel_comp, tgt_comp, handler):
    sel = sym_resolve.resolve_sym("component", sel_comp)
    tgt = sym_resolve.resolve_sym("component", tgt_comp)
    bus.subscribe("if_button_t", EventBus.compose_key(sel, tgt), handler)


def on_modal_drag(bus, source, target, modal, handler, *, guard=None):
    from api.player_output.interfaces import IfEvent, pack_combined

    def handle(session, sel_sub, tgt_sub, sel_obj, tgt_obj, **_):
        if not modal_open(session, modal) or (source == target and sel_sub == tgt_sub):
            return
        if not session.ui.has_event(*source, sel_sub, IfEvent.DragTarget):
            return
        if not session.ui.has_event(*target, tgt_sub, IfEvent.DragTarget):
            return
        if guard is not None and not guard(session):
            return
        _dispatch_modal(session, handler, sel_sub, tgt_sub, sel_obj, tgt_obj)

    on_if_drag_id(bus, pack_combined(*source), pack_combined(*target), handle)


def on_inventory_drag(bus, component, modal, inventory, handler, *,
                      insert_varbit=None, resync=None, extended=None):
    from engine.game.inv import inv_send

    def drag(session, source, target, source_obj, target_obj):
        items = inventory(session)
        if (extended and target >= items.size and target_obj in (-1, BLANK_OBJECT)
                and items.matches(source, source_obj)):
            return extended(session, items, source, target)
        insert = insert_varbit is not None and bool(session.varps.get_varbit(insert_varbit))
        if items.matches_drag(source, target, source_obj, target_obj, insert=insert):
            return handler(session, items, source, target, insert=insert)
        if resync:
            resync(session)
        else:
            inv_send(session, items, force_full=True)
        return False

    on_modal_drag(bus, component, component, modal, drag)


def on_if_drag_id(bus, sel_packed, tgt_packed, handler):
    bus.subscribe(
        "if_drag", EventBus.compose_key(sel_packed, tgt_packed), handler)


def on_player_login(bus, handler):
    bus.subscribe_unbound("player_login", handler)


def on_player_logout(bus, handler):
    bus.subscribe_unbound("session_logout", handler)


def on_player_init(bus, handler):
    bus.subscribe_unbound("player_init", handler)


def on_game_startup(bus, handler):
    bus.subscribe_unbound("game_startup", handler)


def on_wearpos_change(bus, handler):
    bus.subscribe_unbound("wearpos_change", handler)


def on_npc_timer(bus, timer_name, handler):
    bus.subscribe("npc_timer", hash(timer_name), handler)


def on_npc_timer_specific(bus, npc_id, timer_name, handler):
    bus.subscribe("npc_timer_type",
                  EventBus.compose_key(npc_id, hash(timer_name)),
                  handler)


def on_modify_npc_hit(bus, npc_id, handler):
    bus.subscribe("npc_hit_modify", npc_id, handler)


def on_npc_hit(bus, npc_id, handler):
    bus.subscribe("npc_hit_impact", npc_id, handler)


def on_player_queue(bus, queue_name, handler):
    bus.subscribe("player_queue", hash(queue_name), handler)


def on_player_queue_with_args(bus, queue_name, handler):
    bus.subscribe("player_queue", hash(queue_name), handler)


def on_npc_queue(bus, queue_name, handler):
    bus.subscribe("npc_queue", hash(queue_name), handler)


def on_command(bus, name, handler):
    bus.subscribe("command", hash(name.lower()), handler)


def on_op_held_u(bus, obj1_id, obj2_id, handler):
    bus.subscribe("held_u",
                  EventBus.compose_key(obj1_id, obj2_id), handler)


def on_op_loc_u(bus, loc_id, handler):
    bus.subscribe("loc_u", loc_id, handler)


def on_op_loc_u_obj(bus, obj_id, handler):
    bus.subscribe("loc_u_obj", obj_id, handler)


def on_op_npc_u(bus, npc_id, handler):
    bus.subscribe("npc_u", sym_resolve.resolve_sym("npc", npc_id), handler)


def on_op_npc_u_specific(bus, npc_id, obj_id, handler):
    npc_id = sym_resolve.resolve_sym("npc", npc_id)
    obj_id = sym_resolve.resolve_sym("obj", obj_id)
    bus.subscribe("npc_u_specific",
                  EventBus.compose_key(npc_id, obj_id), handler)
