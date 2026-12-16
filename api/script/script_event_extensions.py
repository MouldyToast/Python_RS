from inspect import isfunction

from api.cheat.cheat_handler_builder import CheatHandlerBuilder


def on_command(context, handler):
    commands = context.cheat_command_map
    names = (handler.name, *handler.aliases)
    if len(set(names)) != len(names) or any(commands[key] is not None for key in names):
        raise ValueError(f"Duplicate command or alias in {names!r}")
    for name in names:
        commands[name] = handler


def register_commands(context, server, namespace):
    """Bind only declarations owned by this script's module."""
    for fn in namespace.values():
        if not isfunction(fn) or fn.__module__ != namespace["__name__"]:
            continue
        builder = getattr(fn, "cheat_builder", None)
        if isinstance(builder, CheatHandlerBuilder):
            on_command(context, builder.build(fn, server))


def on_protected_event(context, event_type, key, action):
    context.event_bus.subscribe_suspend(event_type, key, action)


def on_event(context, event_type, action, *, key=None):
    if key is None:
        context.event_bus.subscribe_unbound(event_type, action)
    else:
        context.event_bus.subscribe_keyed(event_type, key, action)
