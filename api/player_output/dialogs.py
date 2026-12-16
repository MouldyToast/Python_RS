"""
api/player_output/dialogs.py — chatbox choice menus + string input.

Ports rsmod's ifChoice (PlayerInterfaceExtensions.kt) and stringDialog
(ProtectedAccess.kt → ClientScripts.mesLayerMode9) to the pending-
callback pattern already used by ui_api.count_dialog — no coroutines,
one pending dialog of each kind per session; a new dialog replaces it.

Choice menu wire (rsmod ifChoice, verified against rev-239 symbols):
  1. RUNCLIENTSCRIPT 2379            — topLevelChatboxResetBackground
  2. IF_OPENSUB 219 → (162,568)      — chatmenu into chatbox:chatmodal,
                                       Modal
  3. RUNCLIENTSCRIPT 58              — chatboxMultiInit(title, "a|b|c")
  4. IF_SETEVENTS 219:1 subs 1..N    — PauseButton (bit 0)
  5. reply RESUME_PAUSEBUTTON (12)   — g4Alt1 combinedId + g2Alt3 sub
                                       (sub = 1-based pick)
  6. close (162,568), invoke callback(sub)

String input wire (rsmod stringDialog):
  1. RUNCLIENTSCRIPT 110             — mesLayerMode9(title, 0)
  2. reply RESUME_P_STRINGDIALOG (11)— gjstr
  (the meslayer closes itself client-side on submit)

The dialogues plugin registers both reply handlers on their 243 opcodes.
"""
from api.net.rsprot.handlers.resume_pause_button_handler import ResumePauseButtonHandler
from net import interface_output
import logging

from api.config.refs import components, interfaces
from net.protocol import register_interface_handler

logger = logging.getLogger("rsprox.dialogs")

CHATMENU_INTERFACE = interfaces.chatmenu
CHATMENU_OPTIONS = components.chatmenu_options
CHAT_MODAL = components.chatbox_chatmodal
CS2_CHATBOX_RESET_BACKGROUND = 2379
CS2_CHATBOX_MULTI_INIT = 58
CS2_MESLAYER_MODE9 = 110
EV_PAUSEBUTTON = 1 << 0             # IfEvent.PauseButton
VARBIT_CHATMODAL_UNCLAMP = 10670    # varbit.sym: chatmodal_unclamp
CS2_CHAT_ONSETUPCHANGE = 924        # wrapper: ~chat_onsetupchange


# _flush_varps: canonical body lives in api/player_output/output.py
# (batch 1, move #3b).
from api.player_output.output import _flush_varps


# ----------------------------------------------------------------------
# Openers
# ----------------------------------------------------------------------

def _show_chatmodal(session):
    from api.player_output.output import _send

    _send(session, *interface_output.set_hide(*CHAT_MODAL, False), "chatmodal")


def choice_dialog(session, title, options, callback):
    """Chatbox choice menu.  callback(pick) with pick 1-based, matching
    the client's sub index (and OpenRune's choiceN return values)."""
    from api.player_output.ui_api import _open_sub, SUB_MODAL
    from api.player_output.ui_api import run_client_script, if_set_events

    # Unclamp the chat modal slot (rsmod ifOpenChat:
    # chatModalUnclamp = modal_infinitewidthandheight). Varbit 10670;
    # client proc chat_onsetupchange resizes 162:568 from the clamped
    # 479x96 to the full chatbox, so the menu centers and 5 options
    # fit. Without it the menu renders low/right and overflows.
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 1)
    _flush_varps(session)

    run_client_script(session, CS2_CHATBOX_RESET_BACKGROUND)
    _show_chatmodal(session)
    _open_sub(session, CHATMENU_INTERFACE, CHAT_MODAL[0], CHAT_MODAL[1],
              SUB_MODAL, "chatmenu")
    # Force the chat-layout proc (cs2 924 = ~chat_onsetupchange). On
    # live this fires via chatbox_init's onsubchange hook; our login
    # sequence never runs chatbox_init (cs2 925), so the hook is never
    # installed and the modal slot stays at its .if3 default (479x96,
    # centre-anchored) — the unclamp varbit was set but never read.
    # Must run AFTER the open: the proc gates the unclamped resize on
    # if_hassub(chatbox:chatmodal).
    run_client_script(session, CS2_CHAT_ONSETUPCHANGE)
    run_client_script(session, CS2_CHATBOX_MULTI_INIT,
                      title, "|".join(options))
    if_set_events(session, CHATMENU_OPTIONS,
                  start=1, end=len(options), mask=EV_PAUSEBUTTON)
    session.pending_choice_input = (callback, len(options))
    logger.info(f"[{session.username}] choice_dialog '{title}' "
                f"({len(options)} options)")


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
    from api.player_output.output import _send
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
    session.pending_head_dialogue = None
    _close_sub(session, *CHAT_MODAL, "head_dialogue")
    _, callback = pending
    if callback is not None:
        try:
            callback()
        except Exception:
            logger.exception("[%s] head dialogue callback failed", session.username)


# Messagebox (229) — text + "Click here to continue" button.
# The continue click arrives as RESUME_PAUSEBUTTON for interface 229;
# the handler below fires the per-session callback stored by mesbox().
MESSAGEBOX_INTERFACE = 229
MESSAGEBOX_TEXT = (229, 3)
MESSAGEBOX_CONTINUE = (229, 4)
CS2_IF_SETTEXTALIGN = 600

def mesbox(session, text, callback):
    """Messagebox with continue button.  callback() fires when the
    player clicks continue.  Used by construction for the
    ClimbEmptyStaircaseD mesbox → choice flow."""
    from api.player_output.ui_api import (_open_sub, SUB_MODAL,
                                          if_set_text, if_set_events,
                                          run_client_script)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, MESSAGEBOX_INTERFACE,
              CHAT_MODAL[0], CHAT_MODAL[1], SUB_MODAL, "messagebox")
    if_set_text(session, MESSAGEBOX_TEXT, text)
    run_client_script(session, CS2_IF_SETTEXTALIGN,
                      1, 1, 31, (229 << 16) | 3)
    if_set_events(session, MESSAGEBOX_CONTINUE,
                  start=-1, end=-1, mask=EV_PAUSEBUTTON)
    if_set_text(session, MESSAGEBOX_CONTINUE, "Click here to continue")
    run_client_script(session, 1508, "0")
    session.pending_mesbox_callback = callback


def _mesbox_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "messagebox")
    cb = getattr(session, "pending_mesbox_callback", None)
    session.pending_mesbox_callback = None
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
    from api.player_output.output import _send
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
    from api.player_output.output import _send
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
    session.pending_item_statement = None
    _close_sub(session, *CHAT_MODAL, "objectbox_double")
    if pending[0] is not None:
        pending[0]()


def _item_statement_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_item_statement", None)
    if child != OBJECTBOX_UNIVERSE[1] or pending is None or len(pending) != 1:
        return
    session.pending_item_statement = None
    _close_sub(session, *CHAT_MODAL, "objectbox")
    (callback,) = pending
    if callback is not None:
        callback()


def string_dialog(session, title, callback):
    """Chatbox text-entry.  callback(text)."""
    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_MESLAYER_MODE9, title, 0)
    session.pending_string_input = callback
    logger.info(f"[{session.username}] string_dialog '{title}'")


# ----------------------------------------------------------------------
# RESUME handlers (packet_registry fallback signatures)
# ----------------------------------------------------------------------

# Legacy handlers for interfaces still awaiting protected access migration.
PAUSEBUTTON_HANDLERS = {}
PAUSEBUTTON_HANDLERS[MESSAGEBOX_INTERFACE] = _mesbox_continue
PAUSEBUTTON_HANDLERS[OBJECTBOX_INTERFACE] = _item_statement_continue
PAUSEBUTTON_HANDLERS[11] = _double_item_statement_continue
PAUSEBUTTON_HANDLERS[interfaces.chat_left] = lambda session, child, sub: _head_dialogue_continue(
    session, interfaces.chat_left, child)
PAUSEBUTTON_HANDLERS[interfaces.chat_right] = lambda session, child, sub: _head_dialogue_continue(
    session, interfaces.chat_right, child)


def register_pausebutton_handler(iface_id, handler):
    PAUSEBUTTON_HANDLERS[iface_id] = handler


def handle_resume_pausebutton(session, message, players):
    """Dispatch the pause button by interface."""
    from api.player_output.ui_api import _close_sub

    iface, component, sub = message
    logger.info(f"[{session.username}] RESUME_PAUSEBUTTON "
                f"{iface}:{component} sub={sub}")

    if ResumePauseButtonHandler.handle(session, message, players):
        return
    if iface != CHATMENU_INTERFACE:
        handler = PAUSEBUTTON_HANDLERS.get(iface)
        if handler is not None:
            try:
                handler(session, component, sub)
            except Exception:
                logger.exception(f"[{session.username}] pausebutton "
                                 f"handler failed iface={iface}")
        return

    pending = getattr(session, "pending_choice_input", None)
    if pending is None:
        return
    session.pending_choice_input = None
    _close_sub(session, CHAT_MODAL[0], CHAT_MODAL[1], "chatmenu")
    callback, count = pending
    if not (1 <= sub <= count):
        return
    try:
        callback(sub)
    except Exception:
        logger.exception(f"[{session.username}] choice callback failed")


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


def register_dialog_packets(reg):
    register_interface_handler(reg, "RESUME_PAUSEBUTTON", handle_resume_pausebutton)
    register_interface_handler(reg, "RESUME_P_STRINGDIALOG", handle_resume_stringdialog)
    register_interface_handler(reg, "RESUME_P_NAMEDIALOG", handle_resume_namedialog)
    logger.info("dialog packets registered (RESUME_PAUSEBUTTON, "
                "RESUME_P_STRINGDIALOG)")
