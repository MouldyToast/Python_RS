"""Protected chatbox continuations and revision-243 dialog input."""
import logging
from functools import partial

from api.net.rsprot.handlers.resume_pause_button_handler import ResumePauseButtonHandler
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output import ui_api
from net.protocol import register_interface_handler

logger = logging.getLogger("rsprox.dialogs")

CS2_MESLAYER_MODE9 = 110


def _chat_dialog(player, prompt, callback, on_close=None):
    """Run a protected prompt for content that still supplies a continuation."""
    def action(access):
        try:
            result = yield from prompt(access)
        finally:
            if on_close is not None:
                on_close()
        if callback is not None:
            if result is None:
                callback()
            else:
                callback(result)

    ui_api.if_close_chat(player)
    return ProtectedAccessLauncher.with_protected_access(player, action)


def choice_dialog(session, title, options, callback, *, on_close=None):
    """The option number is one-based, matching the chatmenu script."""
    return _chat_dialog(session, lambda access: access.choice(title, options), callback, on_close)


def npc_dialogue(session, npc_id, name, text, callback=None, *, expression=567):
    return _chat_dialog(session, lambda access: access.chat_npc(npc_id, name, text, expression), callback)


def player_dialogue(session, text, callback=None, *, expression=567):
    return _chat_dialog(session, lambda access: access.chat_player(text, expression), callback)


def mesbox(session, text, callback=None):
    return _chat_dialog(session, lambda access: access.mesbox(text), callback)


def item_statement(session, item_id, text, callback=None, *, announce=True, on_close=None):
    return _chat_dialog(session, lambda access: access.objbox(item_id, text, announce), callback, on_close)


def double_item_statement(session, first, second, text, callback=None):
    return _chat_dialog(session, lambda access: access.doubleobjbox(first, second, text), callback)


def confirm_destroy(session, obj, count, title, note, callback):
    return _chat_dialog(session, lambda access: access.confirm_destroy(obj, count, title, note), callback)


def string_dialog(session, title, callback):
    """Chatbox text-entry.  callback(text)."""
    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_MESLAYER_MODE9, title, 0)
    session.pending_string_input = callback
    logger.info(f"[{session.username}] string_dialog '{title}'")


# Interfaces outside the chat slot still awaiting protected access migration.
PAUSEBUTTON_HANDLERS = {}


def register_pausebutton_handler(iface_id, handler):
    PAUSEBUTTON_HANDLERS[iface_id] = handler


def handle_resume_pausebutton(session, message, players, *, dumps=None):
    if ResumePauseButtonHandler.handle(session, message, players, dumps):
        return
    iface, component, sub = message
    handler = PAUSEBUTTON_HANDLERS.get(iface)
    if handler is not None:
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
    from api.player_output.ui_api import run_client_script
    session.pending_name_input = callback
    run_client_script(session, 109, title)


def handle_resume_namedialog(session, text, players):
    callback = getattr(session, "pending_name_input", None)
    session.pending_name_input = None
    if callback is not None:
        callback(text)


def register_dialog_packets(reg, dumps):
    register_interface_handler(reg, "RESUME_PAUSEBUTTON", partial(handle_resume_pausebutton, dumps=dumps))
    register_interface_handler(reg, "RESUME_P_STRINGDIALOG", handle_resume_stringdialog)
    register_interface_handler(reg, "RESUME_P_NAMEDIALOG", handle_resume_namedialog)
    logger.info("dialog packets registered (RESUME_PAUSEBUTTON, "
                "RESUME_P_STRINGDIALOG)")
