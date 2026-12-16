import logging

from engine.events.event_bus import PluginScript
from engine.module.injector import Injector
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan


class PluginScriptLoader:
    @staticmethod
    def load(scan, injector, plugin_type):
        return [injector.construct(cls) for cls in scan.implementations(plugin_type)]

    @classmethod
    def start(cls, scan, injector, bus, server, plugin_type=PluginScript):
        scripts = cls.load(scan, injector, plugin_type)
        for script in scripts:
            script.startup(bus, server)
        logging.getLogger("rsprox.events").info(
            "Loaded %d scripts, bus: %d unbound, %d keyed", len(scripts), *bus.stats())
        return len(scripts)


def load_plugins(package_name, bus, server, *, plugin_type=PluginScript, injector=None):
    """Scoped discovery for standalone tools and tests."""
    return PluginScriptLoader.start(PluginClasspathScan(package_name), injector or Injector(),
                                    bus, server, plugin_type)
