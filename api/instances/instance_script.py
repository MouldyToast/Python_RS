"""
api/instances/instance_script.py — base class for per-boss instance
content scripts (Wave 3, Layer 5).

Port of OpenRune's InstanceScript.kt, minus the dialog-driven
create/join menu (defaultInstanceEntry's choice dialog) — rsprox-py has
no chatbox choice-dialog system yet, so the menu-driven flows land in
Wave 5 alongside the rest of the multiplayer UX.  What ships now:

  - enter_public_room():   join (create-on-first-use) the server-owned
                           public room — OpenRune enterPublicRoom.
                           This is KBD's op1 lever path, dialog-free
                           in OpenRune too.
  - default_instance_entry(): dialog-free reduction of OpenRune's
                           flow — rejoin your owned instance if you
                           have one, otherwise create a private one.
  - default_leave_flow():  leave + telejump to the exit coord.
  - complete_instance_entry(): apply a create/join result — run the
                           enter transition hook, telejump, then
                           finalize_entry (AFTER the jump, supporting
                           enter cinematics — design decision #3).
  - peek_public_room():    occupant-count message (KBD op2 lever).

Their InstanceObjectHookRegistry is DI plumbing for routing dialog
actions per-key; with the bus's keyed subscription doing that job
already, it's folded away — enter/exit locs from the settings row are
subscribed directly in startup().

Subclass contract:
    class KbdInstanceScript(InstanceScript):
        key = "kbd"
        def on_enter_object(self, player):   # default: public room
        def on_exit_object(self, player):    # default: leave flow
        def enter_transition(self, player, done):  # default: done()
"""
import logging

from abc import abstractmethod
from engine.plugin.scripts.plugin_script import PluginScript
from api.instances.instance_settings import get_settings
from api.instances.instance_manager import get_instance_manager

logger = logging.getLogger("rsprox.instances.script")


class InstanceScript(PluginScript):
    @property
    @abstractmethod
    def key(self):
        """Concrete plugins declare key as a class attribute."""

    # ------------------------------------------------------------------
    # Plugin lifecycle
    # ------------------------------------------------------------------
    def startup(self, context, server):
        bus = context.event_bus
        if not self.key:
            raise ValueError(f"{type(self).__name__}: missing instance key")
        self.server = server
        self.manager = get_instance_manager()
        if self.manager is None:
            logger.warning(f"{type(self).__name__}: instance manager not "
                           f"initialised — script inactive")
            return
        spec = get_settings(self.key)
        if spec is None:
            logger.warning(f"{type(self).__name__}: no settings row "
                           f"'{self.key}' — script inactive")
            return
        for loc in spec.enter_objects:
            bus.subscribe_if_absent("loc_op1", loc, self._enter_handler)
        for loc in spec.exit_objects:
            bus.subscribe_if_absent("loc_op1", loc, self._exit_handler)
        self.configure(bus, server)
        logger.info(f"{type(self).__name__}: registered "
                    f"enter={spec.enter_objects} exit={spec.exit_objects}")

    def configure(self, bus, server):
        """Extra subscriptions (op2 peek, custom locs) — override."""

    # ------------------------------------------------------------------
    # Bus adapters
    # ------------------------------------------------------------------
    def _enter_handler(self, session, info, **_):
        self.on_enter_object(session)

    def _exit_handler(self, session, info, **_):
        self.on_exit_object(session)

    # Overridable defaults ------------------------------------------------
    def on_enter_object(self, player):
        self.enter_public_room(player)

    def on_exit_object(self, player):
        self.default_leave_flow(player)

    def enter_transition(self, player, done):
        """Enter cinematic hook — call done() when ready to jump.
        Default: immediate.  (Fade-to-black support arrives with the
        cs2 transition work.)"""
        done()

    # ------------------------------------------------------------------
    # Flows (OpenRune ProtectedAccess extensions)
    # ------------------------------------------------------------------
    def enter_public_room(self, player):
        """Join the server-owned public room, creating it on first use."""
        mgr = self.manager
        if mgr.session_for_player(player) is not None:
            mgr._mes(player, "You are already inside an instance.")
            return
        session = next((s for s in mgr.sessions_for_key(self.key)
                        if s.is_server_owned), None)
        if session is None:
            session = mgr.create_server_owned(self.key)
            if session is None:
                mgr._mes(player, "No instance available.")
                return
        result = mgr.join(player, session, self._tick(), force_access=True)
        self.complete_instance_entry(player, result)

    def default_instance_entry(self, player):
        """Dialog-driven create/join/edit menu (Wave 5) — OpenRune
        defaultInstanceEntry via InstanceCreateScript flows."""
        from api.instances.instance_menus import instance_entry
        instance_entry(self, player)

    def default_leave_flow(self, player):
        mgr = self.manager
        session = mgr.session_for_player(player)
        if session is None:
            return
        x, z, level = mgr.leave(player, session, self._tick())
        mgr._telejump(player, x, z, level)

    def complete_instance_entry(self, player, result):
        """Apply a create/join result: transition → telejump → finalize.
        finalize_entry runs AFTER the jump (design decision #3)."""
        mgr = self.manager
        if result[0] == "failed":
            mgr._mes(player, result[1])
            return
        _, session, (x, z, level) = result

        def _enter():
            mgr._telejump(player, x, z, level)
            mgr.finalize_entry(player, session)

        # Rejoining your own instance skips the cinematic (OpenRune
        # runPreludeWhen default).
        if result[0] == "joined" and session.owner == mgr._pid(player):
            _enter()
        else:
            self.enter_transition(player, _enter)

    def peek_public_room(self, player):
        mgr = self.manager
        session = next((s for s in mgr.sessions_for_key(self.key)
                        if s.is_server_owned), None)
        count = len(session.occupants) if session else 0
        if count == 0:
            mgr._mes(player, "The lair is currently empty.")
        else:
            plural = "" if count == 1 else "s"
            verb = "is" if count == 1 else "are"
            mgr._mes(player, f"There {verb} {count} player{plural} in the lair.")

    # ------------------------------------------------------------------
    def _tick(self):
        return getattr(self.server, "tick", 0)
