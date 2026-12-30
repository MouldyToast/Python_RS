from net import interface_output
from net import script_codecs as script_packets
import logging
from functools import partial

from engine.game.player_queue import clear_timer, has_action, is_delayed, queue_action, set_timer

from net.protocol import encode_if_open_sub, encode_if_set_events, encode_varp
from net.interface_codecs import pack_combined
from api.config.refs import FRAME_TARGETS, client_scripts, components, interfaces, varbits, varps
from api.player_output.output import _flush_varps, _send as _send_now

logger = logging.getLogger("rsprox.ui")

__all__ = [
    "claim_keyboard", "release_keyboard",
    "InputDialog", "cancel_input_dialog", "resume_input",
    "clear_main_input", "count_dialog", "held_item_reply", "held_count_dialog", "open_input_overlay", "confirm_overlay",
    "mes", "meslayer_close", "run_client_script", "start_buff_timers", "interface_inv_init", "shop_main_init",
    "display_modal_inventories", "hide_modal_inventory",
    "if_open_main_side_pair", "if_open_main_modal", "if_open_main",
    "if_open_side", "if_open_overlay", "if_open_floater", "clear_floater",
    "overlay_at", "if_close_overlay", "if_close_floater", "if_close_sub", "close_modals",
    "if_close", "if_close_modals", "clear_chat_dialog", "has_chat_dialog", "has_modal",
    "if_set_text", "if_set_events", "if_set_hide",
    "MAINMODAL", "SIDEMODAL", "FLOATER", "OVERLAY_ATMOSPHERE",
    "SUB_MODAL", "SUB_OVERLAY",
    "CS2_MAINMODAL_BACKGROUND", "CS2_MAINMODAL_OPEN",
    "translate_target", "current_toplevel", "if_move_gameframe",
]

# IF_OPENSUB sub types (rsmod IfSubType.kt): Modal(0), Overlay(1)
SUB_MODAL = 0
SUB_OVERLAY = 1

# Modal-choreography CS2 ids (cache clientscripts; OpenRune
# ClientScripts.topLevelMainModalBackground / -Open) — used by the
# if_open_main_* helpers below and commands.py (::if).
CS2_MAINMODAL_BACKGROUND = 917   # toplevel_mainmodal_background(colour, trans)
CS2_MAINMODAL_OPEN = 2524        # toplevel_mainmodal_open(colour, trans)

# Canonical (toplevel 161) modal slots — public names for the refs
# declarations so plugins don't spell out the long attribute.
MAINMODAL = components.toplevel_osrs_stretch_mainmodal   # (161, 16)
SIDEMODAL = components.toplevel_osrs_stretch_sidemodal   # (161, 74)
FLOATER = components.toplevel_osrs_stretch_floater       # (161, 18)
OVERLAY_ATMOSPHERE = components.toplevel_osrs_stretch_overlay_atmosphere  # (161, 1)


# ---------------------------------------------------------------------------
# Gameframe target translation
# [rsmod PlayerInterfaceExtensions.translate -> UserInterfaceMap.gameframe]
# ---------------------------------------------------------------------------
# IF_OPENSUB/IF_CLOSESUB address the target as a packed (iface << 16) | child.
# All server code names the CANONICAL (161) slot; this layer rewrites it to the
# frame the player is actually rendering, exactly as rsmod's ui.translate does
# on every sub open/close. Without it a modal opened while the player is on 548
# or 164 is parented to a component of an interface that is not in the render
# tree — the client draws nothing and reports no error.

CANONICAL_TOPLEVEL = 161

# canonical (161) child -> component name, for cross-frame translation
_BY_CHILD_161 = {c: n for n, c in FRAME_TARGETS[161].items()}


def _child_on_frame(toplevel, child):
    """Canonical (161) child -> the same named slot on `toplevel`.

    None when the child is not a named frame target, or the destination
    frame has no such slot. Child ids are not related by any offset —
    chat_container is 96 on 161 and 93 on 164, where 96 is side_container —
    so every frame's ids are written down in refs.FRAME_TARGETS.
    """
    if toplevel == CANONICAL_TOPLEVEL:
        return child
    name = _BY_CHILD_161.get(child)
    if name is None:
        return None
    return FRAME_TARGETS.get(toplevel, {}).get(name)


def current_toplevel(session):
    return getattr(session, "current_toplevel", None) or CANONICAL_TOPLEVEL


def translate_target(session, dest_if, dest_child):
    if dest_if != CANONICAL_TOPLEVEL:
        return dest_if, dest_child
    top = current_toplevel(session)
    if top == CANONICAL_TOPLEVEL:
        return dest_if, dest_child
    child = _child_on_frame(top, dest_child)
    if child is None:
        logger.warning(
            f"gameframe translate: no {top} slot for 161:{dest_child} — "
            f"sending untranslated, the client will not render it")
        return dest_if, dest_child
    return top, child


def if_move_gameframe(session, dest):
    source = current_toplevel(session)
    _send_now(session, *interface_output.open_top(dest), f"IF_OPENTOP({dest})")
    mounted = getattr(session, "open_modal_ifaces", ()) or ()
    modals = dict(zip(("mainmodal", "sidemodal"), mounted))
    for name, src in FRAME_TARGETS[source].items():
        overlay = pack_combined(source, src) in session.ui.overlays
        if not overlay and modals.get(name) is None:
            continue
        dst = FRAME_TARGETS[dest].get(name)
        if dst is None:
            logger.warning("No frame target for %s moving %s to %s", name, source, dest)
            continue
        if overlay:
            session.ui.move_overlay(source, src, dest, dst)
        _send_now(session, *interface_output.move_sub(source, src, dest, dst),
                  f"IF_MOVESUB({name} {source}:{src}→{dest}:{dst})")
    session.current_toplevel = dest
    session.ui.set_top_level(dest)


def _message(session, text):
    from net.social_codecs import game_message
    _send_now(session, *game_message(text), "MESSAGE_GAME")


def _runclientscript(session, script_id, *args):
    _send_now(session, *script_packets.run_client_script(script_id, *args),
              f"CS2_{script_id}")


# These cache onLoad listeners always call chatdefault_stopinput. Conditional
# menus and searches claim separately when their shortcut mode is enabled.
_KEYBOARD_ON_LOAD = frozenset((
    interfaces.bugreport, interfaces.canoe_map_dougne, interfaces.canoe_map_lum,
    interfaces.fossil_mushtrees, interfaces.number_pad, interfaces.pendant_of_ates,
    interfaces.sailing_menu, interfaces.tutorial_displayname,
))


def _open_sub(session, sub_if, dest_if, dest_child, sub_type, ctx, *, send=None, busy=False):
    if (dest_if, dest_child) == components.chatbox_chatmodal:
        _clear_chat_input(session)
        if busy:
            _claim_busy(session)
        if getattr(session, "ui", None) is not None:
            session.ui.open_modal(sub_if, dest_if, dest_child)
    if (dest_if, dest_child) in (MAINMODAL, FLOATER):
        nexus = sub_if == interfaces.telenexus_teleport and current_toplevel(session) != interfaces.toplevel_osm
        if sub_if in _KEYBOARD_ON_LOAD or nexus:
            claim_keyboard(session, sub_if)
    dest_if, dest_child = translate_target(session, dest_if, dest_child)
    if send is None:
        send = partial(_send_now, session)
    send(*encode_if_open_sub(sub_if, dest_if, dest_child, sub_type),
         f"IF_OPENSUB({ctx} -> {dest_if}:{dest_child})")


MAIN_MODAL_SETUP = "main_modal_setup"


def claim_keyboard(session, interface_id):
    """Pair a cache chatdefault_stopinput with the lifetime of its interface."""
    session.ui.keyboard_owners.add(interface_id)


def release_keyboard(session, interface_id):
    ui = session.ui
    if interface_id not in ui.keyboard_owners:
        return
    ui.keyboard_owners.remove(interface_id)
    if not ui.keyboard_owners:
        _restore_chat_input(session)


def _restore_chat_input(session):
    ui = session.ui
    ui.chat_restore_pending = getattr(session, "pending_input", None) is not None
    if not ui.chat_restore_pending and not ui.keyboard_owners and getattr(session, "logged_in", True):
        _runclientscript(session, client_scripts.chatdefault_restoreinput)


def clear_main_input(session):
    cancel_input_dialog(session)
    ui = getattr(session, "ui", None)
    if ui is not None:
        for interface in getattr(session, "open_modal_ifaces", ()) or ():
            ui.close_children(interface)
            ui.clear_events(interface)
    _release_busy(session, MAINMODAL)
    clear_timer(session, MAIN_MODAL_SETUP)
    session.main_modal_data = None
    session.main_modal_read_only = False
    for inv_id in tuple(getattr(session, "main_modal_inventories", ())):
        hide_modal_inventory(session, inv_id)
    cleanup = getattr(session, "main_modal_cleanup", None)
    mounted = getattr(session, "open_modal_ifaces", None)
    try:
        if cleanup is not None:
            session.main_modal_cleanup = None
            cleanup(session)
    finally:
        if mounted and ui is not None and getattr(ui, "keyboard_owners", None):
            for interface in mounted:
                release_keyboard(session, interface)


def _close_sub(session, dest_if, dest_child, ctx):
    target = (dest_if, dest_child)
    if target == MAINMODAL:
        clear_main_input(session)
        session.open_modal_ifaces = []
    elif target == SIDEMODAL:
        mounted = getattr(session, "open_modal_ifaces", ())
        if len(mounted) == 2:
            clear_main_input(session)
            session.open_modal_ifaces = [mounted[0]] if mounted[0] is not None else []
    if target == components.chatbox_chatmodal:
        _clear_chat_input(session)
    dest_if, dest_child = translate_target(session, dest_if, dest_child)
    ui = getattr(session, "ui", None)
    closed = ui.close_at_target(pack_combined(dest_if, dest_child)) if ui is not None else None
    _cancel_overlay_reply(session, target)
    _send_now(session, *interface_output.close_sub(dest_if, dest_child),
              f"IF_CLOSESUB({ctx} -> {dest_if}:{dest_child})")

    if target == FLOATER:
        clear_floater(session)
        if closed is not None:
            release_keyboard(session, closed)


def _set_text(session, comp, text):
    _send_now(session, *interface_output.set_text(comp[0], comp[1], text),
              f"IF_SETTEXT({comp[0]}:{comp[1]})")


def close_modals(session):
    if_close_floater(session, modal_only=True)
    _close_main_side(session)


def _close_main_side(session):
    _close_sub(session, *MAINMODAL, "mainmodal")
    _close_sub(session, *SIDEMODAL, "sidemodal")


def mes(session, text):
    _message(session, text)


def run_client_script(session, script_id, *args):
    _runclientscript(session, script_id, *args)


def meslayer_close(session, mode):
    if getattr(session, "logged_in", True):
        run_client_script(session, client_scripts.meslayer_close, mode)


def interface_inv_init(session, component, inventory_id, *, columns, rows, options, drag_type=0):
    if len(options) > 5:
        raise ValueError("interface_inv_init accepts at most five options")
    labels = tuple(options) + ("",) * (5 - len(options))
    run_client_script(session, client_scripts.interface_inv_init, pack_combined(*component),
                      inventory_id, columns, rows, drag_type, -1, *labels)


def shop_main_init(session, inventory_id, title, *, enable_buy_50=True):
    run_client_script(session, client_scripts.shop_main_init, inventory_id, title, -1, 0, int(enable_buy_50))


def start_buff_timers(session, tick, active, cooldown=None, *, duration=None, duration_adjustment=0):
    clock = max(tick, 1, 1 - duration_adjustment)
    _flush_varps(session)
    _send_now(session, *encode_varp(varps.map_clock, clock, "map_clock"))
    value = clock + duration_adjustment if duration is None else duration
    run_client_script(session, client_scripts.buff_bar_start, active, value)
    if cooldown is not None:
        run_client_script(session, client_scripts.buff_bar_start, cooldown, clock)


def display_modal_inventories(session, *inventories):
    from engine.game.inv import inv_send

    for inventory in inventories:
        session.main_modal_inventories[inventory.inv_id] = inventory
        inv_send(session, inventory, force_full=True)


def hide_modal_inventory(session, inv_id):
    from engine.game.inv import inv_send_stop

    inventory = session.main_modal_inventories.pop(inv_id, None)
    if inventory is not None:
        inv_send_stop(session, inventory, notify=getattr(session, "logged_in", True))


def _open_modals(session, main, side=None, *, data=None, on_close=None, inventory=None):
    if has_chat_dialog(session):
        clear_chat_dialog(session)
    mounted = [main] if side is None else [main, side]
    previous = getattr(session, "open_modal_ifaces", None)
    if previous and previous != mounted:
        _close_main_side(session)
    else:
        clear_main_input(session)
    session.open_modal_ifaces = mounted
    session.main_modal_data = inventory if data is None else data
    session.main_modal_cleanup = on_close
    session.main_modal_inventories = {}
    if inventory is not None:
        display_modal_inventories(session, inventory)
    if main is not None:
        _open_sub(session, main, *MAINMODAL, SUB_MODAL, f"{main}→mainmodal")
    if side is not None:
        _open_sub(session, side, *SIDEMODAL, SUB_MODAL, f"{side}→sidemodal")


def if_open_main_side_pair(session, main_if, side_if,
                           colour=-1, transparency=-1, *, data=None, on_close=None, inventory=None,
                           read_only=False):
    _runclientscript(session, CS2_MAINMODAL_BACKGROUND,
                     colour, transparency)
    _open_modals(session, main_if, side_if, data=data, on_close=on_close, inventory=inventory)
    session.main_modal_read_only = read_only


def if_open_main_modal(session, interface_id, colour=-1, transparency=-1,
                       defer_background=False, *, data=None, configure=None, on_close=None,
                       busy=False, deferred_busy_if=None, inventory=None, keyboard=False):
    if not defer_background:
        _runclientscript(session, CS2_MAINMODAL_OPEN, colour, transparency)
    _open_modals(session, interface_id, data=data, on_close=on_close, inventory=inventory)
    opened = session.open_modal_ifaces
    if keyboard:
        claim_keyboard(session, interface_id)
    if busy:
        _claim_busy(session, MAINMODAL)
    elif deferred_busy_if is not None:
        _defer_busy(session, MAINMODAL,
                    lambda player: player.open_modal_ifaces is opened and deferred_busy_if(player))

    if configure is None:
        return

    def setup(player):
        if player.open_modal_ifaces is opened and getattr(player, "logged_in", True):
            player.main_modal_data = configure(player)

    set_timer(session, MAIN_MODAL_SETUP, 2, setup)


def if_open_main(session, interface_id, *, data=None, on_close=None):
    _open_modals(session, interface_id, data=data, on_close=on_close)


def if_close_floater(session, *, modal_only=False):
    ui = session.ui
    target = pack_combined(*translate_target(session, *FLOATER))
    if target in ui.modals or (not modal_only and target in ui.overlays):
        if_close_sub(session, FLOATER)


def clear_floater(session):
    cleanup = getattr(session, "floater_cleanup", None)
    if cleanup is not None:
        session.floater_cleanup = None
        cleanup(session)


def if_open_floater(session, interface_id, *, modal=False, on_close=None, data=None, send=None):
    if_close_floater(session)
    if modal and getattr(session, "open_modal_ifaces", None) == [interface_id]:
        if_close_sub(session, MAINMODAL)
    session.floater_cleanup = on_close
    if modal:
        session.ui.open_modal(interface_id, *translate_target(session, *FLOATER))
        _open_sub(session, interface_id, *FLOATER, SUB_MODAL, f"{interface_id}→floater")
    else:
        _open_overlay(session, interface_id, FLOATER, data, send)


def if_open_side(session, interface_id):
    _open_modals(session, None, interface_id)


def _cancel_overlay_reply(session, target):
    prompt = getattr(session, "pending_input", None)
    if isinstance(prompt, InputDialog) and prompt.target == target:
        session.pending_input = None


def if_open_overlay(session, interface_id, target=FLOATER, *, data=None, send=None):
    if target == FLOATER:
        return if_open_floater(session, interface_id, data=data, send=send)
    _cancel_overlay_reply(session, target)
    _open_overlay(session, interface_id, target, data, send)


def _open_overlay(session, interface_id, target, data, send):
    session.ui.open_overlay(interface_id, *translate_target(session, *target), data=data)
    _open_sub(session, interface_id, *target, SUB_OVERLAY, f"{interface_id}→{target}", send=send)
    if session.ui.bus is not None:
        session.ui.bus.publish("if_open", interface_id, session=session, send=send)


def overlay_at(session, target):
    return session.ui.overlays.get(pack_combined(*translate_target(session, *target)))


def if_close_overlay(session, interface_id, target=FLOATER):
    if overlay_at(session, target) != interface_id:
        return False
    if_close_sub(session, target)
    return True


def if_close_sub(session, target, ctx=""):
    _close_sub(session, target[0], target[1], ctx or f"{target[0]}:{target[1]}")


# ── component state ────────────────────────────────────────────────

def if_set_hide(session, component, hidden):
    _send_now(session, *interface_output.set_hide(*component, hidden),
              f"IF_SETHIDE({component[0]}:{component[1]})")


def if_set_text(session, comp, text):
    """IF_SETTEXT on a (iface, child) component.
    OpenRune: Player.ifSetText(internal, text)."""
    _set_text(session, comp, text)


def _claim_busy(session, target=components.chatbox_chatmodal, *, flush=True):
    if not session.varps.get_varbit(varbits.busy):
        session.busy_modal = target
        session.varps.set_varbit(varbits.busy, 1)
        if flush:
            _flush_varps(session)


def _defer_busy(session, target, eligible):
    def claim(player):
        if getattr(player, "logged_in", True) and eligible(player):
            _claim_busy(player, target)

    queue_action(session, 1, claim)


def _release_busy(session, target=components.chatbox_chatmodal, *, flush=True):
    if getattr(session, "busy_modal", None) == target:
        session.busy_modal = None
        session.varps.set_varbit(varbits.busy, 0)
        if flush and getattr(session, "logged_in", True):
            _flush_varps(session)


class InputDialog:
    def __init__(self, session, kind, callback, target=None, *, cancel_on_action=True):
        self.session = session
        self.kind = kind
        self.target = target
        self.cancel_on_action = cancel_on_action
        self.modal = getattr(session, "open_modal_ifaces", None)
        self.callback = callback
        self.selection = None
        self.on_cancel = None

    def finish(self, *, cancelled):
        session = self.session
        if session.pending_input is not self:
            return False
        session.pending_input = None
        _release_busy(session)
        logged_in = getattr(session, "logged_in", True)
        if (cancelled or not logged_in) and self.on_cancel is not None:
            self.on_cancel()
        if not logged_in:
            return False
        if self.target is not None:
            if_close_sub(session, self.target)
        elif cancelled:
            _send_now(session, *interface_output.trigger_on_dialog_abort(), "abort input dialog")
        ui = getattr(session, "ui", None)
        if getattr(ui, "chat_restore_pending", False):
            _restore_chat_input(session)
        return True

    def __call__(self, value):
        if not self.finish(cancelled=False):
            return
        session = self.session
        if (is_delayed(session) or self.modal is not getattr(session, "open_modal_ifaces", None)
                or (self.selection is not None
                    and self.selection.current_slot(session, allow_count_change=self.kind == "count") is None)):
            if self.on_cancel is not None:
                self.on_cancel()
            return
        if self.callback is not None:
            self.callback(value)


def cancel_input_dialog(session):
    prompt = getattr(session, "pending_input", None)
    if prompt is not None:
        prompt.finish(cancelled=True)


def resume_input(session, kind, value):
    prompt = getattr(session, "pending_input", None)
    if prompt is None or prompt.kind != kind:
        return
    try:
        prompt(value)
    except Exception:
        logger.exception("[%s] %s dialog callback failed", session.username, kind)


def count_dialog(session, title, callback, *, busy=False):
    clear_chat_dialog(session)
    session.pending_input = InputDialog(session, "count", lambda value: callback(abs(value)))
    if busy:
        _claim_busy(session)
    _runclientscript(session, client_scripts.meslayer_mode7, title)


def held_item_reply(session, item, callback, *, slot=None):
    from engine.game.inv import InventorySelection, _get_inv

    selection = InventorySelection(_get_inv(session), item, slot)
    if selection.current_slot(session) is None:
        return

    def submit(*args):
        current = selection.current_slot(session)
        if current is not None:
            callback(current, *args)

    return submit


def held_count_dialog(session, item, title, callback, *, slot=None, busy=False):
    submit = held_item_reply(session, item, callback, slot=slot)
    if submit is not None:
        count_dialog(session, title, submit, busy=busy)


POPUPOVERLAY = 289
CS2_CONFIRM_OVERLAY = 4212


def open_input_overlay(session, interface_id, target, callback=None):
    clear_chat_dialog(session)
    if_open_overlay(session, interface_id, target)
    session.pending_input = InputDialog(session, "count", callback, target,
                                        cancel_on_action=interface_id == POPUPOVERLAY)


def confirm_overlay(session, target, title, text, cancel, confirm, on_confirm):
    def reply(choice):
        if choice == 1:
            on_confirm()

    open_input_overlay(session, POPUPOVERLAY, target, reply)
    run_client_script(session, CS2_CONFIRM_OVERLAY,
                      f"{title}|{text}|{cancel}|{confirm}",
                      pack_combined(*translate_target(session, *target)))
    if target == FLOATER:
        if_set_hide(session, (POPUPOVERLAY, 2), True)


def if_set_events(session, comp, start, end, mask, *, send=None):
    if comp[0] == CANONICAL_TOPLEVEL:
        comp = translate_target(session, *comp)
    ui = getattr(session, "ui", None)
    if ui is not None and (comp[0] in (getattr(session, "open_modal_ifaces", ()) or ())
                           or ui.contains_overlay(comp[0]) or ui.contains_modal(comp[0])):
        ui.set_events(*comp, start, end, mask)
    if send is None:
        send = partial(_send_now, session)
    send(*encode_if_set_events(*comp, start, end, mask), f"IF_SETEVENTS({comp[0]}:{comp[1]})")


def clear_chat_dialog(session):
    ui = getattr(session, "ui", None)
    target = components.chatbox_chatmodal
    if ui is not None and pack_combined(*target) in ui.modals and getattr(session, "logged_in", True):
        if_close_sub(session, target)
    else:
        _clear_chat_input(session)


def _clear_chat_input(session):
    if getattr(session, "pending_input", None) is not None:
        cancel_input_dialog(session)
    else:
        _release_busy(session)
    session.pending_skill_menu = None
    prompt = getattr(session, "pending_chat", None)
    if prompt is not None:
        session.pending_chat = None
        prompt.close(session)


def has_chat_dialog(session):
    return (getattr(session, "pending_input", None) is not None
            or getattr(session, "pending_chat", None) is not None
            or getattr(session, "pending_skill_menu", None) is not None)


def has_modal(session):
    from api.skills.production_task import ALCHEMY_QUEUE

    return (bool(getattr(session, "open_modal_ifaces", None) or session.ui.modals)
            or has_action(session, ALCHEMY_QUEUE)
            or has_chat_dialog(session))


def if_close_modals(session):
    _close_sub(session, *components.chatbox_chatmodal, "ifClose")
    close_modals(session)


def if_close(session, bus=None, *, from_overlay=False):
    from api.skills.production_task import interrupt

    try:
        if bus is not None:
            bus.publish_unbound("dialog_close", session=session)
        # A queued cast counts as a modal until interruption removes it.
        close = not from_overlay or has_modal(session)
    finally:
        interrupt(session, keep_weak=from_overlay)
    if close:
        if_close_modals(session)
