import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from api.config.refs import SKILLMULTI_ITEMS, SKILLMULTI_ITEM_INDEX, client_scripts, components, interfaces, varps
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps, _send
from engine.game.player_queue import is_delayed
from net import interface_output
from net.protocol import register_interface_handler

logger = logging.getLogger("rsprox.dialogs")

CHATMENU_INTERFACE = interfaces.chatmenu
CHATMENU_OPTIONS = components.chatmenu_options
CHAT_MODAL = components.chatbox_chatmodal
CS2_CHATBOX_RESET_BACKGROUND = 2379
CS2_CHATBOX_MULTI_INIT = 58
CS2_MESLAYER_MODE9 = 110
EV_PAUSEBUTTON = IfEvent.PauseButton
VARBIT_CHATMODAL_UNCLAMP = 10670
CS2_CHAT_ONSETUPCHANGE = 924


def _show_chatmodal(session):
    _send(session, *interface_output.set_hide(*CHAT_MODAL, False), "chatmodal")


@dataclass(frozen=True, kw_only=True)
class SkillOption:
    item_id: int
    label: str
    recipe: object = None


@dataclass(frozen=True)
class _SkillMenu:
    options: tuple[SkillOption, ...]
    max_quantity: int
    on_select: Callable


def _bounded_quantity(amount):
    return max(1, min(28, amount))


def make_quantity(session):
    return _bounded_quantity(session.varps.get_varp(varps.makexcrafting))


def init_make_quantity(session):
    session.varps.set_varp(varps.makexcrafting, make_quantity(session))
    _flush_varps(session)


def production_count_dialog(session, title, on_select):
    from api.player_output.ui_api import count_dialog

    count_dialog(session, title, lambda amount: on_select(_bounded_quantity(amount)))


def bind_make_quantity(bus, interface_name):
    from api.script.script_dsl import on_main_button, resolve_sym

    def select(session, quantity):
        session.varps.set_varp(varps.makexcrafting, quantity)

    def prompt(session):
        production_count_dialog(session, "How many would you like to make?", partial(select, session))

    for button, quantity in (("make_1", 1), ("make_5", 5), ("make_10", 10), ("make_all", 28)):
        component = resolve_sym("component_tuple", f"{interface_name}:{button}")
        on_main_button(bus, *component, partial(select, quantity=quantity))
    make_x = resolve_sym("component_tuple", f"{interface_name}:make_x")
    on_main_button(bus, *make_x, prompt)


def skill_menu(session, *, title, mode, options, on_select, max_quantity=28):
    """Call on_select(player, recipe, quantity) once for a displayed option."""
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, run_client_script

    options = tuple(options)[:len(SKILLMULTI_ITEMS)]
    if not options:
        return
    item_ids = [option.item_id for option in options]
    item_ids.extend([-1] * (len(SKILLMULTI_ITEMS) - len(options)))
    labels = "|".join([title] + [option.label for option in options])
    max_quantity = _bounded_quantity(max_quantity)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, interfaces.skillmulti, *CHAT_MODAL, SUB_MODAL, "skillmulti")
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)
    run_client_script(session, client_scripts.skillmulti_setup, mode, labels,
                      max_quantity, *item_ids, max_quantity)
    for button in SKILLMULTI_ITEMS[:len(options)]:
        if_set_events(session, button, start=0, end=max_quantity, mask=EV_PAUSEBUTTON)
    session.pending_skill_menu = _SkillMenu(options, max_quantity, on_select)


def _skill_menu_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    menu = getattr(session, "pending_skill_menu", None)
    if menu is None:
        return
    slot = SKILLMULTI_ITEM_INDEX.get(child)
    if slot is None or slot >= len(menu.options) or not 0 <= sub <= 28:
        return
    _close_sub(session, *CHAT_MODAL, "skillmulti")
    if not is_delayed(session):
        quantity = min(menu.max_quantity, max(1, sub))
        menu.on_select(session, menu.options[slot].recipe, quantity)


def choice_dialog(session, title, options, callback):
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, run_client_script

    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _show_chatmodal(session)
    _open_sub(session, CHATMENU_INTERFACE, *CHAT_MODAL, SUB_MODAL, "chatmenu")
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)
    run_client_script(session, CS2_CHATBOX_MULTI_INIT, title, "|".join(options))
    if_set_events(session, CHATMENU_OPTIONS, start=1, end=len(options), mask=EV_PAUSEBUTTON)
    session.pending_choice_input = (callback, len(options))


def _chatmenu_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_choice_input", None)
    if pending is None or child != CHATMENU_OPTIONS[1]:
        return
    callback, count = pending
    if not 1 <= sub <= count:
        return
    _close_sub(session, *CHAT_MODAL, "chatmenu")
    if not is_delayed(session):
        callback(sub)


def npc_dialogue(session, npc_id, name, text, callback=None, *, expression=567):
    """Show a line with an NPC chathead and a continuation."""
    head = components.chat_left_head
    _head_dialogue(session, interfaces.chat_left, head, components.chat_left_name,
                   components.chat_left_text, components.chat_left_continue,
                   interface_output.set_npc_head(*head, npc_id), name, text, callback, expression)


def player_dialogue(session, text, callback=None, *, expression=567):
    """Show the player's side of a dialogue."""
    head = components.chat_right_head
    _head_dialogue(session, interfaces.chat_right, head, components.chat_right_name,
                   components.chat_right_text, components.chat_right_continue,
                   interface_output.set_player_head(*head), session.username, text, callback, expression)


def _head_dialogue(session, iface, head, name_component, text_component, continue_component,
                   head_packet, name, text, callback, expression):
    from api.player_output.ui_api import _open_sub, SUB_MODAL, if_set_events, if_set_text, run_client_script

    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)
    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _open_sub(session, iface, *CHAT_MODAL, SUB_MODAL, "head_dialogue")
    _send(session, *head_packet, "dialogue_head")
    _send(session, *interface_output.set_anim(*head, expression), "dialogue_expression")
    if_set_text(session, name_component, name)
    if_set_text(session, text_component, text)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 16, (text_component[0] << 16) | text_component[1])
    if_set_events(session, continue_component, -1, -1, EV_PAUSEBUTTON)
    if_set_text(session, continue_component, "Click here to continue")
    session.pending_head_dialogue = (continue_component, callback)


def _head_dialogue_continue(session, iface, child):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_head_dialogue", None)
    if pending is None or pending[0] != (iface, child):
        return
    _close_sub(session, *CHAT_MODAL, "head_dialogue")
    _, callback = pending
    if callback is not None:
        try:
            callback()
        except Exception:
            logger.exception("[%s] head dialogue callback failed", session.username)


MESSAGEBOX_INTERFACE = 229
MESSAGEBOX_TEXT = (229, 3)
MESSAGEBOX_CONTINUE = (229, 4)
CS2_IF_SETTEXTALIGN = 600


def mesbox(session, text, callback):
    from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                          if_set_text, if_set_events,
                                          run_client_script)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, MESSAGEBOX_INTERFACE, *CHAT_MODAL, SUB_MODAL, "messagebox")
    if_set_text(session, MESSAGEBOX_TEXT, text)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 31, (229 << 16) | 3)
    if_set_events(session, MESSAGEBOX_CONTINUE,
                  start=-1, end=-1, mask=EV_PAUSEBUTTON)
    if_set_text(session, MESSAGEBOX_CONTINUE, "Click here to continue")
    run_client_script(session, 1508, "0")
    session.pending_mesbox_callback = (callback,)


def _mesbox_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub
    pending = getattr(session, "pending_mesbox_callback", None)
    if pending is None:
        return
    (cb,) = pending
    _close_sub(session, *CHAT_MODAL, "messagebox")
    if cb is not None:
        try:
            cb()
        except Exception:
            logger.exception(f"[{session.username}] mesbox callback failed")


OBJECTBOX_INTERFACE = 193
OBJECTBOX_UNIVERSE = (OBJECTBOX_INTERFACE, 0)
OBJECTBOX_ITEM = (OBJECTBOX_INTERFACE, 1)
OBJECTBOX_TEXT = (OBJECTBOX_INTERFACE, 2)
CS2_OBJBOX_SETBUTTONS = 2868
ITEM_STATEMENT_ZOOM = 400


def item_statement(session, item_id, text, callback=None, *, announce=True):
    """Open TSPS ItemStatementDialogue's revision-243 item and text box."""
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, if_set_text, mes, run_client_script

    if announce:
        mes(session, text)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, OBJECTBOX_INTERFACE, *CHAT_MODAL, SUB_MODAL, "objectbox")
    run_client_script(session, CS2_OBJBOX_SETBUTTONS, "Click here to continue")
    if_set_events(session, OBJECTBOX_UNIVERSE, 0, 1, EV_PAUSEBUTTON)
    _send(session, *interface_output.set_object(*OBJECTBOX_ITEM, item_id, ITEM_STATEMENT_ZOOM), "objectbox item")
    if_set_text(session, OBJECTBOX_TEXT, text)
    session.pending_item_statement = (callback,)


def double_item_statement(session, first, second, text, callback=None):
    """Revision-243 objectbox_double (11), from the shared TSPS dialogue."""
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, if_set_text, mes

    mes(session, text)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, 11, *CHAT_MODAL, SUB_MODAL, "objectbox_double")
    if_set_events(session, (11, 4), -1, -1, EV_PAUSEBUTTON)
    if_set_text(session, (11, 4), "Click here to continue")
    _send(session, *interface_output.set_object(11, 1, first, ITEM_STATEMENT_ZOOM), "objectbox first")
    _send(session, *interface_output.set_object(11, 3, second, ITEM_STATEMENT_ZOOM), "objectbox second")
    if_set_text(session, (11, 2), text)
    session.pending_item_statement = (callback, 11)


def _double_item_statement_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_item_statement", None)
    if child != 4 or pending is None or len(pending) != 2 or pending[1] != 11:
        return
    _close_sub(session, *CHAT_MODAL, "objectbox_double")
    if pending[0] is not None:
        pending[0]()


def _item_statement_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_item_statement", None)
    if child != OBJECTBOX_UNIVERSE[1] or pending is None or len(pending) != 1:
        return
    _close_sub(session, *CHAT_MODAL, "objectbox")
    (callback,) = pending
    if callback is not None:
        callback()


def string_dialog(session, title, callback):
    """Chatbox text-entry.  callback(text)."""
    from api.player_output.ui_api import clear_chat_dialog, run_client_script

    clear_chat_dialog(session)
    run_client_script(session, CS2_MESLAYER_MODE9, title, 0)
    session.pending_string_input = callback
    logger.info(f"[{session.username}] string_dialog '{title}'")


PAUSEBUTTON_HANDLERS = {
    interfaces.skillmulti: _skill_menu_continue,
    CHATMENU_INTERFACE: _chatmenu_continue,
    MESSAGEBOX_INTERFACE: _mesbox_continue,
    OBJECTBOX_INTERFACE: _item_statement_continue,
    11: _double_item_statement_continue,
    interfaces.chat_left: lambda session, child, sub: _head_dialogue_continue(session, interfaces.chat_left, child),
    interfaces.chat_right: lambda session, child, sub: _head_dialogue_continue(session, interfaces.chat_right, child),
}


def register_pausebutton_handler(iface_id, handler):
    PAUSEBUTTON_HANDLERS[iface_id] = handler


def register_modal_pausebutton(interface, handler):
    from api.script.script_dsl import modal_open

    def resume(session, child, sub):
        if not modal_open(session, (interface,)) or is_delayed(session):
            return
        if session.ui.has_event(interface, child, sub, IfEvent.PauseButton):
            handler(session, child, sub)

    register_pausebutton_handler(interface, resume)


def register_modal_selection(component, handler):
    from api.player_output.ui_api import close_modals

    def select(session, child, sub):
        data = session.main_modal_data
        if child != component[1] or data is None:
            return
        close_modals(session)
        handler(session, data, sub)

    register_modal_pausebutton(component[0], select)


def register_modal_confirmation(bus, accept, decline, on_accept):
    from api.player_output.ui_api import MAINMODAL, if_close_sub
    from api.script.script_dsl import modal_open, on_modal_button

    modal = (accept[0],)

    def answer(session, op, *, accepted):
        if not modal_open(session, modal) or is_delayed(session):
            return False
        offer = session.main_modal_data
        if offer is None:
            return False
        if_close_sub(session, MAINMODAL)
        if accepted:
            on_accept(session, offer)

    buttons = {
        component[1]: on_modal_button(bus, component, modal, partial(answer, accepted=accepted))
        for component, accepted in ((accept, True), (decline, False))
    }

    def resume(session, child, sub):
        button = buttons.get(child)
        if button is not None:
            button(session, sub=sub)

    register_pausebutton_handler(accept[0], resume)


def handle_resume_pausebutton(session, message, players):
    iface, component, sub = message
    handler = PAUSEBUTTON_HANDLERS.get(iface)
    if handler is None:
        return
    try:
        handler(session, component, sub)
    except Exception:
        logger.exception("[%s] pausebutton handler failed iface=%s", session.username, iface)


def handle_resume_stringdialog(session, text, players):
    logger.info(f"[{session.username}] RESUME_P_STRINGDIALOG '{text}'")
    callback = getattr(session, "pending_string_input", None)
    session.pending_string_input = None
    if callback is None:
        return
    try:
        callback(text)
    except Exception:
        logger.exception(f"[{session.username}] string callback failed")


def name_dialog(session, title, callback):
    from api.player_output.ui_api import clear_chat_dialog, run_client_script

    clear_chat_dialog(session)
    session.pending_name_input = callback
    run_client_script(session, 109, title)


def handle_resume_namedialog(session, text, players):
    callback = getattr(session, "pending_name_input", None)
    session.pending_name_input = None
    if callback is not None:
        callback(text)


def register_dialog_packets(server):
    reg = server.packet_registry
    register_interface_handler(reg, "RESUME_PAUSEBUTTON", handle_resume_pausebutton)
    register_interface_handler(reg, "RESUME_P_STRINGDIALOG", handle_resume_stringdialog)
    register_interface_handler(reg, "RESUME_P_NAMEDIALOG", handle_resume_namedialog)
    logger.info("dialog packets registered (RESUME_PAUSEBUTTON, "
                "RESUME_P_STRINGDIALOG)")
