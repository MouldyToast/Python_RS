import logging

from abc import abstractmethod
from engine.events.event_bus import PluginScript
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
    def startup(self, bus, server):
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
    @abstractmethod
    def on_enter_object(self, player):
        """Content owns the admission rules and any transition."""

    def on_exit_object(self, player):
        self.default_leave_flow(player)

    def enter_transition(self, player, done):
        """Call done when the player is ready to jump."""
        done()

    # ------------------------------------------------------------------
    # Flows (OpenRune ProtectedAccess extensions)
    # ------------------------------------------------------------------
    def default_instance_entry(self, session, interaction=None, **_):
        from api.instances.instance_menus import instance_entry

        instance_entry(self, session, interaction)

    def default_leave_flow(self, player):
        mgr = self.manager
        session = mgr.session_for_player(player)
        if session is None:
            return
        mgr.exit(player, session)

    def complete_instance_entry(self, player, result):
        mgr = self.manager
        if result[0] == "failed":
            mgr._mes(player, result[1])
            return
        _, session, (x, z, level) = result

        if player.private_area is session and not session.destroyed:
            mgr._telejump(player, x, z, level)

    def peek_public_room(self, player):
        mgr = self.manager
        boundary = get_settings(self.key).boundary
        count = sum(p.logged_in and p.private_area is None and boundary(p.cur_x, p.cur_z, p.cur_level)
                    for p in self.server._players.values())
        if count == 0:
            mgr._mes(player, "The lair is currently empty.")
        else:
            plural = "" if count == 1 else "s"
            verb = "is" if count == 1 else "are"
            mgr._mes(player, f"There {verb} {count} player{plural} in the lair.")

    # ------------------------------------------------------------------
    def _tick(self):
        return getattr(self.server, "tick", 0)
