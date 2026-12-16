import inspect
import logging

from engine.events.event_bus import EventBus
from engine.module.injector import Injector, inject
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.scripts.script_context import ScriptContext, script_context


@inject
class PluginScriptLoader:
    @staticmethod
    def load(scan, injector, plugin_type):
        return [injector.construct(cls) for cls in scan.implementations(plugin_type)]

    @classmethod
    def start(cls, scan, injector, server, plugin_type=PluginScript):
        scripts = cls.load(scan, injector, plugin_type)
        return cls.start_scripts(scripts, injector.get(ScriptContext), server)

    @staticmethod
    def start_scripts(scripts, context, server):
        for script in scripts:
            # Temporary until each remaining script has constructor dependencies.
            if "server" in inspect.signature(script.startup).parameters:
                script.startup(context, server=server)
            else:
                script.startup(context)
        logging.getLogger("rsprox.events").info(
            "Loaded %d scripts, bus: %d unbound, %d keyed", len(scripts), *context.event_bus.stats())
        return len(scripts)


def load_plugins(package_name, bus, server, *, plugin_type=PluginScript, injector=None):
    """Scoped discovery for standalone tools and tests."""
    injector = injector or Injector()
    injector.bind_instance(EventBus, bus)
    injector.bind_instance(ScriptContext, script_context(bus))
    return PluginScriptLoader.start(PluginClasspathScan(package_name), injector, server, plugin_type)
