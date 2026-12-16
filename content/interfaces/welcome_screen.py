"""Browser welcome root, ported from TSPS WelcomeScreen.plugin.js."""
from net import interface_output
from api.player.ui.player_interface_extensions import translate_target
from net.protocol import encode_if_open_sub, encode_if_set_events
from api.config import refs
from api.player_output.interfaces import IF_MODAL, IF_OVERLAY, IfEvent, unpack_combined
from api.player_output.ui_api import _send_now, _set_text, if_set_events, run_client_script

ROOT = refs.interfaces.welcome_screen
ESCAPE = refs.components.welcome_screen_esckey.child
PLAY = refs.components.welcome_screen_play.child
BANNER = refs.components.welcome_screen_banner.child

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


def should_show(session, position, mobile):
    if session is None or mobile or getattr(session, "login_is_new", True):
        return False
    x, z, level = (position[key] for key in ("x", "z", "level"))
    return not any(x0 <= x <= x1 and z0 <= z <= z1 and level == plane
                   for x0, x1, z0, z1, plane in WILDERNESS)


def _open_root(session, root):
    _send_now(session, *interface_output.open_top(root), f"IF_OPENTOP({root})")
    session.ui.top_level = root


def show_welcome_screen(session):
    session.browser_welcome_pending = False
    session.browser_welcome_root = session.current_toplevel
    _open_root(session, ROOT)
    if_set_events(session, (ROOT, PLAY), -1, -1, IfEvent.Op1)
    _set_text(session, (ROOT, 6), "Welcome to Python_RS!")
    if_set_events(session, (ROOT, BANNER), -1, -1, IfEvent.Op1)
    # Cache 2777's default banner runs the same script as TSPS's custom banner.
    run_client_script(session, 1207, 781, 1104, "Play", 0, 0)


def awaiting_play(session):
    return (getattr(session, "browser_welcome_pending", False) or
            getattr(session, "browser_welcome_root", None) is not None)


def play(session, component, op, sub):
    """Consume a valid welcome action once and restore its existing gameframe."""
    root = getattr(session, "browser_welcome_root", None)
    if (root is None or session.ui.top_level != ROOT or
            component not in (PLAY, ESCAPE, BANNER) or op != 1 or sub != -1):
        return False

    session.browser_welcome_root = None
    _open_root(session, root)
    # The native bootstrap already initialized game state and account varps.
    # Re-send only the mounts and their interface flags after the root changes.
    ui = session.ui
    for mount_type, mounts in ((IF_OVERLAY, ui.overlays), (IF_MODAL, ui.modals)):
        for uid, group in mounts.items():
            parent, child = translate_target(session, *unpack_combined(uid))
            _send_now(session, *encode_if_open_sub(group, parent, child, mount_type),
                      f"IF_OPENSUB({group} -> {parent}:{child})")

    # Replay the surviving login and script grants without registering them twice.
    ui.events.clear(ROOT)
    for group, events in ui.events.interfaces.items():
        for event in events:
            target = translate_target(session, group, event.component)
            end = -1 if event.end == (1 << 31) - 1 else event.end
            _send_now(session, *encode_if_set_events(*target, event.start, end, event.events),
                      f"IF_SETEVENTS({group}:{event.component})")
    return True
