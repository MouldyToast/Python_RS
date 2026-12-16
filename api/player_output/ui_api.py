"""Revision-243 player output and UI helpers for existing content."""
from api.player.ui.player_interface_extensions import (
    close_subs, current_toplevel, if_close_modals, open_sub, translate_target,
)
from net import interface_output
from net import script_codecs as script_packets

from net.protocol import encode_if_set_events
from net.interface_codecs import pack_combined
from api.config.refs import client_scripts, components, interfaces, varbits
from api.player_output.interfaces import IfEvent
from engine.game.entity.pathing_entity import cancel_active_coroutine
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
# _send_now is output._send under its click-handler-context name — the
# tab_content duplicate body was retired onto the canonical (move #3).
from api.player_output.output import _send as _send_now

__all__ = [
    "mes", "run_client_script",
    "if_open_main_side_pair", "if_open_main_modal", "if_open_main",
    "if_open_side", "if_open_overlay", "if_open_floating_modal", "if_close_floating_modal",
    "if_choice", "if_mesbox", "if_objbox", "if_doubleobjbox", "if_confirm_destroy",
    "if_chat_player", "if_chat_npc_specific",
    "if_open_chat", "if_close_chat", "if_close_sub", "close_modals",
    "if_close", "if_close_modals", "clear_pending_action",
    "if_set_text", "if_set_events",
    "MAINMODAL", "SIDEMODAL", "FLOATER", "OVERLAY_ATMOSPHERE",
    "SUB_MODAL", "SUB_OVERLAY",
    "CS2_MAINMODAL_BACKGROUND", "CS2_MAINMODAL_OPEN",
    "translate_target", "current_toplevel",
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


def _message(session, text):
    from net.social_codecs import game_message
    _send_now(session, *game_message(text), "MESSAGE_GAME")


def _runclientscript(session, script_id, *args):
    _send_now(session, *script_packets.run_client_script(script_id, *args),
              f"CS2_{script_id}")


def if_open_chat(session, interface_id, width_and_height_mode):
    """Mount a protected chat modal in the frame-independent chatbox slot."""
    from api.player_output.output import _flush_varps

    session.varps.set_varbit(varbits.chatmodal_unclamp, width_and_height_mode)
    _flush_varps(session)
    run_client_script(session, client_scripts.toplevel_chatbox_resetbackground)
    target = components.chatbox_chatmodal
    _open_sub(session, interface_id, *target, SUB_MODAL, "chatmodal")


def _if_set_pause_text(session, component):
    if_set_events(session, component, -1, -1, IfEvent.PauseButton)
    if_set_text(session, component, "Click here to continue")


def _if_set_text_align(session, component, line_height):
    run_client_script(session, client_scripts.if_settextalign, 1, 1, line_height, pack_combined(*component))


def if_choice(session, title, options):
    if_open_chat(session, interfaces.chatmenu, 1)
    _send_now(session, *interface_output.set_hide(*components.chatbox_chatmodal, False), "chatmodal")
    # The login path does not yet install the chatbox on-sub-change hook.
    run_client_script(session, client_scripts.chat_onsetupchange)
    run_client_script(session, client_scripts.chatbox_multi_init, title, "|".join(options))
    if_set_events(session, components.chatmenu_options, 1, len(options), IfEvent.PauseButton)


def if_mesbox(session, text, line_height=31):
    if_open_chat(session, interfaces.messagebox, 0)
    _send_now(session, *interface_output.set_hide(*components.chatbox_chatmodal, False), "chatmodal")
    if_set_text(session, components.messagebox_text, text)
    _if_set_text_align(session, components.messagebox_text, line_height)
    _if_set_pause_text(session, components.messagebox_continue)
    run_client_script(session, client_scripts.mesbox_considerinvisibility, "0")


def if_objbox(session, item_id, text, zoom=400):
    if_open_chat(session, interfaces.objectbox, 0)
    _send_now(session, *interface_output.set_hide(*components.chatbox_chatmodal, False), "chatmodal")
    run_client_script(session, client_scripts.objbox_setbuttons, "Click here to continue")
    if_set_events(session, components.objectbox_universe, 0, 1, IfEvent.PauseButton)
    _send_now(session, *interface_output.set_object(*components.objectbox_item, item_id, zoom), "objectbox item")
    if_set_text(session, components.objectbox_text, text)


def if_doubleobjbox(session, first, second, text, zoom=400):
    if_open_chat(session, interfaces.objectbox_double, 0)
    _send_now(session, *interface_output.set_hide(*components.chatbox_chatmodal, False), "chatmodal")
    _if_set_pause_text(session, components.objectbox_double_pausebutton)
    for component, obj in ((components.objectbox_double_model1, first),
                           (components.objectbox_double_model2, second)):
        _send_now(session, *interface_output.set_object(*component, obj, zoom), "objectbox model")
    if_set_text(session, components.objectbox_double_text, text)


def if_confirm_destroy(session, header, text, obj, count):
    if_open_chat(session, interfaces.confirmdestroy, 0)
    run_client_script(session, client_scripts.chat_onsetupchange)
    run_client_script(session, client_scripts.confirmdestroy_init, obj, count, header, text)
    if_set_events(session, components.confirmdestroy_universe, 0, 1, IfEvent.PauseButton)


def _chat_head(session, head, packet, name_component, text_component, button,
               title, text, expression, line_height):
    if_open_chat(session, head[0], 1)
    _send_now(session, *packet, "dialogue head")
    _send_now(session, *interface_output.set_anim(*head, expression), "dialogue expression")
    if_set_text(session, name_component, title)
    if_set_text(session, text_component, text)
    _if_set_text_align(session, text_component, line_height)
    _if_set_pause_text(session, button)


def if_chat_player(session, text, expression, line_height=16):
    head = components.chat_right_head
    _chat_head(session, head, interface_output.set_player_head(*head), components.chat_right_name,
               components.chat_right_text, components.chat_right_continue,
               session.username, text, expression, line_height)


def if_chat_npc_specific(session, npc_id, title, text, expression, line_height=16):
    head = components.chat_left_head
    _chat_head(session, head, interface_output.set_npc_head(*head, npc_id), components.chat_left_name,
               components.chat_left_text, components.chat_left_continue,
               title, text, expression, line_height)


def if_close_chat(session):
    target = components.chatbox_chatmodal
    ui = getattr(session, "ui", None)
    if ui is not None and pack_combined(*target) in ui.modals:
        _close_sub(session, *target, "chatmodal")


def _cancel_pause_dialog(session):
    active = getattr(session, "active_coroutine", None)
    if active is not None and active.is_awaiting(ResumePauseButtonInput):
        cancel_active_coroutine(session)


def _open_sub(session, sub_if, dest_if, dest_child, sub_type, ctx, *, bus=None):
    target = pack_combined(dest_if, dest_child)
    if sub_type == SUB_MODAL:
        if (dest_if, dest_child) in (tuple(MAINMODAL), tuple(SIDEMODAL)):
            if_close_chat(session)
        _cancel_pause_dialog(session)
    open_sub(session, sub_if, target, sub_type, ctx, bus)


def _close_sub(session, dest_if, dest_child, ctx):
    target = pack_combined(dest_if, dest_child)
    close_subs(session, target, ctx=ctx)
    if (dest_if, dest_child) == tuple(components.chatbox_chatmodal):
        _cancel_pause_dialog(session)


def _set_text(session, comp, text):
    _send_now(session, *interface_output.set_text(comp[0], comp[1], text),
              f"IF_SETTEXT({comp[0]}:{comp[1]})")


def close_modals(session, bus=None):
    _cancel_pause_dialog(session)
    if_close_modals(session, bus)


# ── output ─────────────────────────────────────────────────────────

def mes(session, text):
    """Chatbox game message. OpenRune: Player.mes(text)."""
    _message(session, text)


def run_client_script(session, script_id, *args):
    """RUNCLIENTSCRIPT. OpenRune: Player.runClientScript(id, *args)."""
    _runclientscript(session, script_id, *args)


# ── modal opens ────────────────────────────────────────────────────

def if_open_main_side_pair(session, main_if, side_if,
                           colour=-1, transparency=-1):
    """CS2 917 background + main-modal + side-modal (both Modal subs).
    OpenRune: Player.ifOpenMainSidePair(main, side, colour,
    transparency, eventBus)."""
    _runclientscript(session, CS2_MAINMODAL_BACKGROUND,
                     colour, transparency)
    _open_sub(session, main_if, MAINMODAL[0], MAINMODAL[1], SUB_MODAL,
              f"{main_if}→mainmodal")
    _open_sub(session, side_if, SIDEMODAL[0], SIDEMODAL[1], SUB_MODAL,
              f"{side_if}→sidemodal")


def if_open_main_modal(session, interface_id, colour=-1, transparency=-1,
                       defer_background=False):
    """CS2 2524 open + main-modal sub.
    OpenRune: Player.ifOpenMainModal(interf, eventBus, colour,
    transparency) = topLevelMainModalOpen + ifOpenMain.

    defer_background skips CS2 2524, leaving the modal dim undrawn. For a
    host whose own onload draws content the caller is about to replace:
    open the sub with the interface root hidden, dress it a tick later,
    then send CS2 2524 and unhide together so the dim and the finished
    window appear on the same frame. Without it the dim lands a tick early,
    over an empty screen.

    The caller owns the deferred CS2 2524 in that case —
    CS2_MAINMODAL_OPEN (this module). The modal slot is registered here
    either way, so close_modals and on_if_close keep working.
    """
    if not defer_background:
        _runclientscript(session, CS2_MAINMODAL_OPEN, colour, transparency)
    if_open_main(session, interface_id)


def if_open_main(session, interface_id, *, bus=None):
    """Main-modal sub only (no CS2).
    OpenRune: Player.ifOpenMain(interf, eventBus)."""
    _open_sub(session, interface_id, MAINMODAL[0], MAINMODAL[1],
              SUB_MODAL, f"{interface_id}→mainmodal", bus=bus)


def if_open_floating_modal(session, interface_id, *, bus=None):
    """Mount a modal in the viewport-sized floater slot."""
    _open_sub(session, interface_id, *FLOATER, SUB_MODAL, f"{interface_id}→floater", bus=bus)


def if_close_floating_modal(session, bus=None):
    target = pack_combined(*FLOATER)
    if target in session.ui.modals:
        close_subs(session, target, bus)


def if_open_side(session, interface_id):
    """Side-modal Modal sub.
    OpenRune: Player.ifOpenSide(interf, eventBus)."""
    _open_sub(session, interface_id, SIDEMODAL[0], SIDEMODAL[1],
              SUB_MODAL, f"{interface_id}→sidemodal")


def if_open_overlay(session, interface_id, target=None):
    """Overlay sub on a (toplevel, child) target; default = floater —
    same default as OpenRune's single-arg overload.
    OpenRune: Player.ifOpenOverlay(interf[, target], eventBus)."""
    t = target or FLOATER
    _open_sub(session, interface_id, t[0], t[1], SUB_OVERLAY,
              f"{interface_id}→{t[0]}:{t[1]}")


# ── closes ─────────────────────────────────────────────────────────

def if_close_sub(session, target, ctx=""):
    """Close whatever occupies the (toplevel, child) slot.
    OpenRune: Player.ifCloseSub(interf, eventBus) — see module note
    on slot- vs interface-addressing."""
    _close_sub(session, target[0], target[1], ctx or f"{target[0]}:{target[1]}")


# ── component state ────────────────────────────────────────────────

def if_set_text(session, comp, text):
    """IF_SETTEXT on a (iface, child) component.
    OpenRune: Player.ifSetText(internal, text)."""
    _set_text(session, comp, text)


def count_dialog(session, title, callback):
    """Numeric-entry chatbox dialog (OpenRune ProtectedAccess.
    countDialog): RUNCLIENTSCRIPT 108 (meslayer_mode7) opens the
    client's count input; the reply arrives as RESUME_P_COUNTDIALOG
    and game_server invokes `callback(abs(count))`. No coroutines —
    one pending callback per session; a new dialog replaces it."""
    session.pending_count_input = callback
    _runclientscript(session, 108, title)


# [rsmod ProtectedAccess.confirmOverlay -> ifConfirmOverlay]
# interfaces.popupoverlay; symbols/interface.sym gives 289.
POPUPOVERLAY = 289
# ClientScripts.kt:244-251 —
#   runClientScript(4212, "$title|$text|$cancel|$confirm", target.packed)
# Rev-239 [clientscript,script4212] takes (string, component), which
# confirms the argument order and the single pipe-joined string.
CS2_CONFIRM_OVERLAY = 4212


def confirm_overlay(session, target, title, text, cancel, confirm,
                    callback):
    """Popup confirmation over a (iface, child) target.

    The reply arrives on RESUME_P_COUNTDIALOG — the same packet
    count_dialog uses.  rsmod pauses on ResumePCountDialogInput and
    reads `input.count != 0` as the answer (ProtectedAccess.kt:2818).
    So this borrows session.pending_count_input; opening a confirm
    while a count dialog is pending replaces it, exactly as a second
    count dialog would.

    rsmod closes the overlay after capturing the answer and before
    the caller acts on it (ifConfirmOverlayClose, ProtectedAccess.kt:
    2820) — same order here.

    callback(True) on confirm, callback(False) on cancel.
    """

    def _resume(count, _s=session, _t=target, _cb=callback):
        if_close_sub(_s, _t, "confirm_overlay")
        _cb(count != 0)

    session.pending_count_input = _resume
    if_open_overlay(session, POPUPOVERLAY, target)
    run_client_script(session, CS2_CONFIRM_OVERLAY,
                      f"{title}|{text}|{cancel}|{confirm}",
                      pack_combined(*target))


def if_set_events(session, comp, start, end, mask):
    """IF_SETEVENTS_V2 on a sub range — immediate send (click-handler
    context). For LOGIN-time authorization use COMPONENT_EVENTS instead
    (send_login_packets iterates it).
    OpenRune: Player.ifSetEvents(internal, range, *events)."""
    session.ui.events.add(*comp, start, end, mask)
    target = translate_target(session, *comp)
    _send_now(session, *encode_if_set_events(*target, start, end, mask),
              f"IF_SETEVENTS({target[0]}:{target[1]})")


# ── clearPendingAction / ifClose (OpenRune PlayerInterfaceExtensions) ──
#
# Call chain on every MoveGameClick and new OpNpc/OpLoc/OpObj:
#   clearPendingAction → ifClose → cancelActiveDialog
#                                → weakQueueList.clear
#                                → ifCloseModals
#                      → clearInteraction

# Legacy non-coroutine inputs still cancelled on movement.
_PENDING_DIALOG_ATTRS = (
    # dialogs.py
    "pending_string_input",
    "pending_name_input",
    # ui_api.py (count_dialog / confirm_overlay)
    "pending_count_input",
    # crafting jewellery interface
    "pending_craft_jewellery",
    # construction build menu
    "poh_pending_build",
    "poh_pending_create",
    # alchemy cast-in-progress
    "alchemy_pending",
    # teleother accept/decline
    "pending_teleother",
)


def _cancel_active_dialog(session):
    """OpenRune: cancelActiveDialog — null every pending callback so
    stale handlers cannot fire after their interface has been closed."""
    for attr in _PENDING_DIALOG_ATTRS:
        if getattr(session, attr, None) is not None:
            setattr(session, attr, None)


def if_close(session, bus=None):
    """OpenRune: Player.ifClose(eventBus) — cancel active dialogs,
    clear weak queues, and close all modals.

    Only input suspensions are interrupted. Delayed actions retain their schedule."""
    if bus is not None:
        bus.publish_unbound("dialog_close", session=session)
    _cancel_pause_dialog(session)
    _cancel_active_dialog(session)
    session.weak_queue_list.clear()
    # Existing production callbacks still require cancellation until they migrate.
    from api.skills.production_task import cancel_others
    cancel_others(session)
    if_close_modals(session, bus)


def clear_pending_action(session, bus=None, *, close_interfaces=True):
    """OpenRune: Player.clearPendingAction(eventBus) — called on walk
    clicks and at the start of every new interaction.

    Closes modals, cancels dialogs, and clears the interaction."""
    if close_interfaces:
        if_close(session, bus)
    session.interaction = None
    session.follow_target = None
