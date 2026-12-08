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
import logging

from api.config.refs import components, interfaces
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt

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
    from api.player_output.interfaces import build_if_set_hide
    from api.player_output.output import _send
    from net.protocol_defs_r243 import ServerProt

    _send(session, ServerProt.IF_SETHIDE, build_if_set_hide(*CHAT_MODAL, False), "chatmodal")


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
    from api.player_output.interfaces import build_if_set_object
    from api.player_output.output import _send
    from api.player_output.ui_api import SUB_MODAL, _open_sub, if_set_events, if_set_text, mes, run_client_script
    from net.protocol_defs_r243 import ServerProt

    if announce:
        mes(session, text)
    session.varps.set_varbit(VARBIT_CHATMODAL_UNCLAMP, 0)
    _flush_varps(session)
    _show_chatmodal(session)
    _open_sub(session, OBJECTBOX_INTERFACE, *CHAT_MODAL, SUB_MODAL, "objectbox")
    run_client_script(session, CS2_OBJBOX_SETBUTTONS, "Click here to continue")
    if_set_events(session, OBJECTBOX_UNIVERSE, 0, 1, EV_PAUSEBUTTON)
    _send(session, ServerProt.IF_SETOBJECT,
          build_if_set_object(*OBJECTBOX_ITEM, item_id, ITEM_STATEMENT_ZOOM), "objectbox item")
    if_set_text(session, OBJECTBOX_TEXT, text)
    session.pending_item_statement = (callback,)


def _item_statement_continue(session, child, sub):
    from api.player_output.ui_api import _close_sub

    pending = getattr(session, "pending_item_statement", None)
    if child != OBJECTBOX_UNIVERSE[1] or pending is None:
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

# Non-chatmenu pausebutton interfaces (e.g. ToA partylist 772 /
# partydetails 774) register a handler here instead of extending the
# if-chain below.  handler(session, child, sub).
PAUSEBUTTON_HANDLERS = {}
PAUSEBUTTON_HANDLERS[MESSAGEBOX_INTERFACE] = _mesbox_continue
PAUSEBUTTON_HANDLERS[OBJECTBOX_INTERFACE] = _item_statement_continue


def register_pausebutton_handler(iface_id, handler):
    PAUSEBUTTON_HANDLERS[iface_id] = handler


def handle_resume_pausebutton(session, payload, players):
    """Decode the revision 243 pause button and dispatch by interface."""
    from api.player_output.ui_api import _close_sub

    buf = JagBuf(data=payload)
    combined = buf.g4_alt1()
    sub = buf.g2_alt3()
    iface = (combined >> 16) & 0xFFFF
    logger.info(f"[{session.username}] RESUME_PAUSEBUTTON "
                f"{iface}:{combined & 0xFFFF} sub={sub}")

    if iface != CHATMENU_INTERFACE:
        handler = PAUSEBUTTON_HANDLERS.get(iface)
        if handler is not None:
            try:
                handler(session, combined & 0xFFFF, sub)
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


def handle_resume_stringdialog(session, payload, players):
    """RESUME_P_STRINGDIALOG (11, VAR_BYTE): gjstr.
    Source: rsprot ResumePStringDialogDecoder.kt (@Consistent)."""
    text = JagBuf(data=payload).gjstr()
    logger.info(f"[{session.username}] RESUME_P_STRINGDIALOG '{text}'")
    callback = getattr(session, "pending_string_input", None)
    session.pending_string_input = None
    if callback is None:
        return
    try:
        callback(text)
    except Exception:
        logger.exception(f"[{session.username}] string callback failed")


def register_dialog_packets(server):
    reg = server.packet_registry
    reg.register(ClientProt.RESUME_PAUSEBUTTON[0], handle_resume_pausebutton)
    reg.register(ClientProt.RESUME_P_STRINGDIALOG[0], handle_resume_stringdialog)
    logger.info("dialog packets registered (RESUME_PAUSEBUTTON, "
                "RESUME_P_STRINGDIALOG)")
