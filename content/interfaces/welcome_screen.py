"""Post-login Welcome for native and WebGL players, adapted from TSPS WelcomeScreen.plugin.js."""
from itertools import groupby

from net import interface_output
from net.protocol import encode_if_open_sub
from net.session_codecs import LoginDisplay
from api.config import refs
from api.player_output.interfaces import IF_MODAL, IF_OVERLAY, IfEvent, gameframe_flag_packets, unpack_combined
from api.player_output.ui_api import (
    _open_sub, _send_now, if_close_sub, if_move_gameframe, if_set_events, if_set_text, run_client_script,
)

ROOT = refs.interfaces.welcome_screen
DISPLAY = refs.components.toplevel_display_displaymodal
ESCAPE = refs.components.welcome_screen_esckey.child
PLAY = refs.components.welcome_screen_play.child
BANNER = refs.components.welcome_screen_banner.child
BUTTONS = (PLAY, ESCAPE, BANNER)

# Geographic PvP boundaries from the pinned TSPS world definition.
WILDERNESS = (
    (2944, 3391, 3525, 3968, 0), (3008, 3071, 3600, 3711, 1),
    (2986, 3012, 10338, 10366, 0), (3008, 3071, 10240, 10367, 0),
    (3008, 3071, 10112, 10175, 0), (3008, 3071, 10112, 10175, 3),
    (3072, 3135, 9920, 9999, 0), (3136, 3271, 10036, 10249, 0),
    (3328, 3455, 10048, 10175, 0), (3328, 3391, 10304, 10367, 0),
    (3264, 3327, 10176, 10239, 1), (3392, 3455, 10176, 10239, 2),
    (3328, 3391, 10240, 10303, 0), (1728, 1791, 11520, 11583, 0),
    (1856, 1919, 11520, 11583, 1), (1600, 1663, 11520, 11583, 2),
    (3212, 3262, 10324, 10360, 0),
)


def should_show(session):
    if session.login_is_new or session.login_display in (LoginDisplay.MOBILE, LoginDisplay.PREVIEW):
        return False
    # A resumed fight starts automatically. Never block its inputs behind Play.
    if getattr(session, "fight_cave", None) is not None:
        return False
    x, z, level = session.cur_x, session.cur_z, session.cur_level
    return not any(x0 <= x <= x1 and z0 <= z <= z1 and level == plane
                   for x0, x1, z0, z1, plane in WILDERNESS)


def _open_root(session, root):
    _send_now(session, *interface_output.open_top(root), f"IF_OPENTOP({root})")
    session.ui.set_top_level(root)


def show_welcome_screen(session):
    if awaiting_play(session):
        return
    session.welcome_return_root = session.current_toplevel
    if session.login_display == LoginDisplay.WEB:
        _open_root(session, ROOT)
    else:
        # RuneLite needs a viewport behind the modal. Keep the live mounts.
        if_move_gameframe(session, DISPLAY.iface)
        session.ui.open_modal(ROOT, *DISPLAY)
        _open_sub(session, ROOT, *DISPLAY, IF_MODAL, "Welcome")
    if_set_events(session, (ROOT, PLAY), -1, -1, IfEvent.Op1)
    if_set_text(session, (ROOT, 6), "Welcome to Python_RS!")
    if_set_events(session, (ROOT, BANNER), -1, -1, IfEvent.Op1)
    run_client_script(session, 1207, 781, 1104, "Play", 0, 0)


def awaiting_play(session):
    return (getattr(session, "welcome_return_root", None) is not None
            and (session.ui.top_level == ROOT or native_modal_open(session)))


def native_modal_open(session):
    return (session.ui.top_level == DISPLAY.iface
            and session.ui.get_modal_target(ROOT) == (DISPLAY.iface << 16 | DISPLAY.child))


def play(session, component, op, sub):
    """Consume a valid welcome action once and restore its existing gameframe."""
    if not awaiting_play(session) or component not in BUTTONS or op != 1 or sub != -1:
        return False

    root = session.welcome_return_root
    session.welcome_return_root = None
    if session.ui.top_level == ROOT:
        _restore_browser(session, root)
    else:
        if_close_sub(session, DISPLAY)
        if_move_gameframe(session, root)
    return True


def _restore_browser(session, root):
    _open_root(session, root)
    # The native bootstrap already initialized game state and account varps.
    # Re-send only the mounts and their interface flags after the root changes.
    ui = session.ui
    for mount_type, mounts in ((IF_OVERLAY, ui.overlays), (IF_MODAL, ui.modals)):
        for uid, group in mounts.items():
            parent, child = unpack_combined(uid)
            _send_now(session, *encode_if_open_sub(group, parent, child, mount_type),
                      f"IF_OPENSUB({group} -> {parent}:{child})")

    # TSPS encodeGameframeBootstrap sends encodeGameframeFlags after the mounts.
    for packet, payload, description in gameframe_flag_packets():
        _send_now(session, packet, payload, description)

    for group_events in ui.events.values():
        ordered = sorted(group_events.items())
        ranges = groupby(ordered, key=lambda entry: (entry[0][0], entry[1]))
        for (uid, mask), entries in ranges:
            group, child = unpack_combined(uid)
            start = end = None
            for (_, slot), _ in entries:
                if end is not None and slot != end + 1:
                    if_set_events(session, (group, child), start, end, mask)
                    start = None
                if start is None:
                    start = slot
                end = slot
            if start is not None:
                if_set_events(session, (group, child), start, end, mask)
