"""Discover modules and scripts once per server boot, in registration order."""

import importlib
import inspect
import logging
from abc import ABC, abstractmethod
from pathlib import Path

from engine.events.event_bus import PluginScript

logger = logging.getLogger("rsprox.events")


class PluginModule(ABC):
    """Bind server-owned services before data resolution and script startup."""

    @abstractmethod
    def bind(self, server):
        """Contribute implementations to this server's registries."""


class PluginScan:
    """One boot-local index for scripts, data modules and hook implementations.

    OpenRune PluginClasspathScan + PluginScriptLoader. Include namespace
    directories so adding a script does not depend on an __init__.py.
    """

    def __init__(self, packages=("api", "content")):
        if isinstance(packages, str):
            packages = (packages,)
        names = {}
        for name in packages:
            package = importlib.import_module(name)
            names[name] = None
            for root in package.__path__:
                for path in sorted(Path(root).rglob("*.py")):
                    parts = path.relative_to(root).with_suffix("").parts
                    if "integration" in parts or not all(p.isidentifier() for p in parts):
                        continue
                    if parts[-1] == "__init__":
                        parts = parts[:-1]
                    names[".".join((name, *parts))] = None
        self.names = tuple(names)
        self._types = None

    def modules(self, packages=None):
        prefixes = tuple(p + "." for p in packages) if packages else None
        for name in self.names:
            if prefixes is None or name.startswith(prefixes):
                yield importlib.import_module(name)

    def _classes(self):
        seen = set()
        for mod in self.modules():
            for name in sorted(vars(mod)):
                cls = vars(mod)[name]
                if (isinstance(cls, type) and cls.__module__ == mod.__name__
                        and issubclass(cls, (PluginScript, PluginModule))
                        and not inspect.isabstract(cls) and cls not in seen):
                    seen.add(cls)
                    yield cls

    def implementations(self, base):
        if self._types is None:
            self._types = tuple(self._classes())
        return (cls for cls in self._types if cls is not base and issubclass(cls, base))

    def bind(self, server):
        for cls in self.implementations(PluginModule):
            cls().bind(server)

    def start(self, bus, server, plugin_type=PluginScript):
        # Resolve all scripts before starting any. Broken imports, constructors
        # and duplicate bindings must stop boot rather than leave missing actions.
        scripts = [cls() for cls in self.implementations(plugin_type)]
        for script in scripts:
            script.startup(bus, server)
        logger.info("Loaded %d scripts, bus: %d unbound, %d keyed",
                    len(scripts), *bus.stats())
        return len(scripts)
