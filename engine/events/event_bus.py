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

Wire-up (in GameServer.__init__, after all data loading):
    from engine.events.event_bus import EventBus, load_plugins
    self.bus = EventBus()
    load_plugins("content", self.bus, self)
"""

import importlib
import logging
import pkgutil

logger = logging.getLogger("rsprox.events")

__all__ = ["EventBus", "PluginScript", "load_plugins", "load_plugin_modules"]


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

class PluginScript:
    """Base class for self-registering API and content scripts.

    Subclass, implement startup(bus, server). The server starts explicitly
    selected API modules and auto-discovers subclasses under content/.

    OpenRune source: engine/plugin/.../PluginScript.kt
    OpenRune lifecycle: GameServer.loadScripts → PluginScriptLoader.load
      → startupPluginScript(script, context) → with(script) { context.startup() }

    Python equivalent: load_plugins("content", bus, server) →
      for each PluginScript subclass found, instantiate and call startup(bus, server).
    """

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

def load_plugins(package_name, bus, server, *, plugin_type=PluginScript):
    """Discover and start plugin subclasses, optionally restricted to one plugin family.

    Call during server boot:
        load_plugins("content", bus, server)

    Scans content/ and all sub-packages.  Any module that defines a
    PluginScript subclass gets that class instantiated and startup()
    called with the shared bus and server.

    OpenRune equivalent:
      PluginScriptLoader.load(PluginScript::class.java, injector)
      scripts.forEach { startupPluginScript(it, scriptContext) }

    Returns the number of scripts started.
    """
    try:
        pkg = importlib.import_module(package_name)
    except ImportError:
        logger.warning(f"Plugin package {package_name!r} not found — "
                       f"no content scripts loaded")
        return 0

    modules = (modname for _, modname, _ in pkgutil.walk_packages(
        pkg.__path__, prefix=pkg.__name__ + "."))
    return _start_plugin_modules(modules, bus, server, package_name, plugin_type)


def load_plugin_modules(module_names, bus, server):
    """Start plugins defined in the explicitly named API modules.

    Uses the same import and startup failure handling as content discovery,
    without scanning unrelated API modules or instantiating their base classes.
    """
    return _start_plugin_modules(module_names, bus, server, "API")


def _start_plugin_modules(module_names, bus, server, group, plugin_type=PluginScript):
    count = 0
    for modname in module_names:
        try:
            mod = importlib.import_module(modname)
        except Exception as e:
            logger.error(f"Failed to import plugin {modname}: {e}")
            continue
        for attr_name in dir(mod):
            attr = getattr(mod, attr_name)
            if (isinstance(attr, type)
                    and issubclass(attr, plugin_type)
                    and attr is not PluginScript
                    # Only instantiate classes DEFINED in this module —
                    # imported base classes (e.g. InstanceScript) and
                    # re-imported plugin classes are the defining
                    # module's job, not every importer's.
                    and attr.__module__ == modname):
                try:
                    instance = attr()
                    instance.startup(bus, server)
                    count += 1
                    logger.info(f"  plugin: {modname}.{attr_name}")
                except Exception as e:
                    if getattr(attr, "fail_on_startup_error", False):
                        raise
                    logger.error(
                        f"Plugin {modname}.{attr_name} startup "
                        f"failed: {e}", exc_info=True)

    ub, kd = bus.stats()
    logger.info(f"Loaded {count} plugin script(s) from "
                f"{group!r} — bus: {ub} unbound, {kd} keyed")
    return count
