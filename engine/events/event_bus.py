"""
event_bus.py — keyed event dispatch table + plugin script loader.

Python port of OpenRune's three-layer architecture:
  EventBus.kt      → EventBus class (this file)
  PluginScript.kt  → PluginScript base class (this file)
  ScriptContext.kt  → server ref passed to startup() (no separate class)

Source (OpenRune): engine/events/src/main/kotlin/org/rsmod/events/EventBus.kt
Source (OpenRune): engine/plugin/src/main/kotlin/org/rsmod/plugin/scripts/PluginScript.kt
Source (OpenRune): server/app/src/main/kotlin/org/rsmod/server/app/GameServer.kt (loadScripts)

The EventBus stores two parallel maps:
  _unbound: event_type → [handler, ...]   (broadcast, all fire)
  _keyed:   (event_type, int_key) → handler (one handler per key)

OpenRune has three maps (Unbound, Keyed, Suspend) but the Keyed/Suspend
split only exists because Kotlin coroutines need a different type
signature.  In Python, sync and async callables are both first-class,
so we collapse to two maps.

Event types are short string tags ("npc_op1", "if_button", etc.)
instead of Java class identity.  The (string, int) pair is globally
unique by construction, same as OpenRune's (Class, Long) pair.

GameServer creates a shared PluginScan, binds modules before NPC data
resolution and calls scan.start(self.bus, self) after services are ready.
"""

import importlib
import inspect
import logging
from abc import ABC, abstractmethod
from functools import partial
from pathlib import Path

logger = logging.getLogger("rsprox.events")

__all__ = ["EventBus", "PluginScript", "load_plugins", "PluginScan", "PluginModule"]


class EventBus:
    """Keyed event dispatch table.

    Two dispatch modes:
      publish_unbound(event_type, **kw)  — fires ALL subscribers
      publish(event_type, key, **kw)     — fires the ONE keyed handler

    OpenRune source: engine/events/src/main/kotlin/org/rsmod/events/EventBus.kt
    """

    __slots__ = ("_unbound", "_keyed")

    def __init__(self):
        # {event_type_str: [handler, ...]}
        self._unbound = {}
        # {(event_type_str, int_key): handler}
        self._keyed = {}

    # ── unbound (broadcast, all subscribers fire) ──────────────

    def subscribe_unbound(self, event_type, handler):
        """Register a handler that fires for ALL events of this type.
        OpenRune: eventBus.subscribeUnbound(T::class.java, action)"""
        self._unbound.setdefault(event_type, []).append(handler)

    def publish_unbound(self, event_type, **kwargs):
        """Fire all unbound handlers for this event type.
        OpenRune: eventBus.publish(event: UnboundEvent)
        Returns True if at least one handler fired."""
        handlers = self._unbound.get(event_type)
        if not handlers:
            return False
        for h in handlers:
            h(**kwargs)
        return True

    # ── keyed (single handler per key) ─────────────────────────

    def subscribe(self, event_type, key, handler):
        """Register the single handler for (event_type, key).
        OpenRune: eventBus.subscribeKeyed(T::class.java, id, action)
        Raises ValueError on duplicate — matches OpenRune's error()."""
        slot = (event_type, int(key))
        if slot in self._keyed:
            raise ValueError(
                f"Event already registered: type={event_type!r}, "
                f"key={key}")
        self._keyed[slot] = handler

    def subscribe_if_absent(self, event_type, key, handler):
        """Register only if the slot is empty (setdefault semantics).
        Used by auto-generated handlers — manual entries win."""
        slot = (event_type, int(key))
        if slot not in self._keyed:
            self._keyed[slot] = handler
            return True
        return False

    def wrap(self, event_type, key, handler):
        slot = (event_type, int(key))
        wrapped = partial(handler, self._keyed.get(slot))
        self._keyed[slot] = wrapped
        return wrapped

    def publish(self, event_type, key, **kwargs):
        """Fire the keyed handler for (event_type, key).
        OpenRune: eventBus.publish(event: KeyedEvent)
        Returns True if a handler was found and called."""
        handler = self._keyed.get((event_type, int(key)))
        if handler is None:
            return False
        handler(**kwargs)
        return True

    def publish_claimable(self, event_type, key, **kwargs):
        """Dispatch an opt-in handler that explicitly claims this input."""
        handler = self._keyed.get((event_type, int(key)))
        return bool(handler(**kwargs)) if handler is not None else False

    def contains(self, event_type, key):
        """Check if a handler is registered for (event_type, key).
        OpenRune: eventBus.contains(T::class.java, key)"""
        return (event_type, int(key)) in self._keyed

    # ── composite keys ─────────────────────────────────────────

    @staticmethod
    def compose_key(high, low):
        """Pack two 32-bit IDs into a single 64-bit key.
        OpenRune: EventBus.composeLongKey(high: Int, low: Int): Long
        Used for compound event keys like (npc_type, component)."""
        return (int(high) << 32) | (int(low) & 0xFFFFFFFF)

    # ── diagnostics ────────────────────────────────────────────

    def stats(self):
        """Return (unbound_count, keyed_count) for logging."""
        ub = sum(len(v) for v in self._unbound.values())
        return ub, len(self._keyed)

    def keyed_types(self):
        """Return set of event_type strings that have keyed handlers."""
        return {et for et, _ in self._keyed}


# ───────────────────────────────────────────────────────────────
# PluginScript — base class for content scripts
# ───────────────────────────────────────────────────────────────

class PluginScript(ABC):
    """Base class for self-registering API and content scripts.

    Subclass, implement startup(bus, server). The server discovers concrete
    subclasses under both api/ and content/.

    OpenRune source: engine/plugin/.../PluginScript.kt
    OpenRune lifecycle: GameServer.loadScripts → PluginScriptLoader.load
      → startupPluginScript(script, context) → with(script) { context.startup() }

    Python equivalent: scan.start(bus, server) →
      for each PluginScript subclass found, instantiate and call startup(bus, server).
    """

    @abstractmethod
    def startup(self, bus, server):
        """Override this to register event handlers.

        bus:    the EventBus (call script_dsl functions with this)
        server: the GameServer (access entity_defs, npc_world,
                combat_system, dumps_loader, etc.)

        This is our equivalent of OpenRune's ScriptContext.startup()
        combined with @Inject constructor parameters — the server ref
        replaces Guice DI.
        """
        raise NotImplementedError


# ───────────────────────────────────────────────────────────────
# Plugin discovery + startup
# ───────────────────────────────────────────────────────────────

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


def load_plugins(package_name, bus, server, *, plugin_type=PluginScript):
    """Scoped discovery for standalone tools and tests."""
    return PluginScan(package_name).start(bus, server, plugin_type)
