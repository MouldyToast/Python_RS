# OpenRune-Server: api/script/src/main/kotlin/org/rsmod/api/script/InterfaceScriptEventExtensions.kt
from functools import wraps

from api.player.ui.interface_events import IfOpenSub, IfCloseSub, PlayerInterfaceEvents
from api.script.script_event_extensions import on_event
from engine.plugin.scripts.script_context import ScriptContext


def on_if_open(context: ScriptContext, interface: int, action) -> None:
    on_event(context, IfOpenSub, action, key=interface)


def on_if_close(context: ScriptContext, interface: int, action) -> None:
    on_event(context, IfCloseSub, action, key=interface)


def _for_interface(interface, action):
    @wraps(action)
    def observe(event):
        if event.interf == interface:
            action(event)
    return observe


def on_player_if_opened(context: ScriptContext, interface: int, action) -> None:
    on_event(context, PlayerInterfaceEvents.Opened, _for_interface(interface, action))


def on_player_if_closed(context: ScriptContext, interface: int, action) -> None:
    on_event(context, PlayerInterfaceEvents.Closed, _for_interface(interface, action))
