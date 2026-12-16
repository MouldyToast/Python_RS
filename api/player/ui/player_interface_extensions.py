# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/ui/PlayerInterfaceExtensions.kt
"""Canonical attachment points are translated only for client output."""
import logging

from api.config.refs import FRAME_TARGETS
from api.player_output import output
from api.player.ui.interface_events import IfOpenSub, IfCloseSub, PlayerInterfaceEvents
from net import interface_output
from net.interface_codecs import pack_combined, unpack_combined
from net.protocol import encode_if_open_sub

logger = logging.getLogger("rsprox.ui")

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
    """The gameframe this session is currently rendering.

    Set at login and maintained by _switch_gameframe. The fallback only
    fires for a session that predates the login assignment.
    """
    return getattr(session, "current_toplevel", None) or CANONICAL_TOPLEVEL


def translate_target(session, dest_if, dest_child):
    """(dest_if, dest_child) -> the pair to put on the wire.

    Only canonical-161 parents are rewritten. Anything else is already
    frame-independent (side_journal:tab_container, chatbox:chatmodal) or
    was resolved for a specific frame by the caller (_switch_gameframe's
    orbs re-open passes dest/orbs_child directly), so it passes through
    untouched and cannot be double-translated.
    """
    if dest_if != CANONICAL_TOPLEVEL:
        return dest_if, dest_child
    translated = session.ui.gameframe.get(pack_combined(dest_if, dest_child))
    if translated is not None:
        return unpack_combined(translated)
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


def set_gameframe(session, top: int) -> None:
    ui = session.ui
    ui.top_level = top
    session.current_toplevel = top
    ui.gameframe.clear()
    ui.gameframe_sources.clear()
    if top != CANONICAL_TOPLEVEL:
        for child, name in _BY_CHILD_161.items():
            dest = FRAME_TARGETS.get(top, {}).get(name)
            if dest is not None:
                key = pack_combined(CANONICAL_TOPLEVEL, child)
                translated = pack_combined(top, dest)
                ui.gameframe[key] = translated
                ui.gameframe_sources[translated] = key


def open_sub(player, interface, target, sub_type, ctx, bus=None):
    ui = player.ui
    target = ui.gameframe_sources.get(target, target)
    _remove_sub(player, target, bus, send=False)
    ui.mount(target, interface, overlay=bool(sub_type))
    parent, child = translate_target(player, *unpack_combined(target))
    output._send(player, *encode_if_open_sub(interface, parent, child, sub_type),
                 f"IF_OPENSUB({ctx} -> {parent}:{child})")
    if bus is not None:
        bus.publish(IfOpenSub(player, interface, target, sub_type))
        bus.publish_if_heard(PlayerInterfaceEvents.Opened,
                             lambda: PlayerInterfaceEvents.Opened(player, interface, target, sub_type))


def _remove_sub(player, target, bus, *, send, ctx="close"):
    ui = player.ui
    group = ui.remove(target)
    if group is None:
        return
    if send:
        parent, child = translate_target(player, *unpack_combined(target))
        output._send(player, *interface_output.close_sub(parent, child),
                     f"IF_CLOSESUB({ctx} -> {parent}:{child})")
    if bus is not None:
        bus.publish(IfCloseSub(player, group, target))
        bus.publish_if_heard(PlayerInterfaceEvents.Closed,
                             lambda: PlayerInterfaceEvents.Closed(player, group, target))
    for key in tuple(ui.overlays):
        if key >> 16 == group:
            _remove_sub(player, key, bus, send=send)


def close_subs(player, target, bus=None, *, ctx="close"):
    target = player.ui.gameframe_sources.get(target, target)
    _remove_sub(player, target, bus, send=True, ctx=ctx)


def if_close_modals(player, bus=None):
    ui = player.ui
    for target, group in tuple(ui.modals.items()):
        if ui.modals.get(target) == group:
            close_subs(player, target, bus)
    if ui.modals:
        raise RuntimeError(f"Could not close all modals for player (modals={ui.modals})")
