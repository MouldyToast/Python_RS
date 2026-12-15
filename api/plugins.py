"""Explicit list of shared API plugin modules started before content."""

from engine.events.event_bus import load_plugin_modules


API_PLUGIN_MODULES = (
    "api.combat.combat_scripts.pvn_combat_script",
    "api.inv_plugin.held_op_script",
    "api.inv_plugin.worn_op_script",
    "api.obj_plugin.obj_take",
    "api.player_output.dialogs_plugin",
    "api.social.social",
    "api.cheat.bot",
)


def load_api_plugins(bus, server):
    return load_plugin_modules(API_PLUGIN_MODULES, bus, server)
