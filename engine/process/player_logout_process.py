import logging

from api.config.refs import varbits
from engine.game.movement import clear_route, release_player_tile
from engine.game.player_queue import clear_actions, clear_timers
from engine.interact.interaction_state import clear_interaction
from engine.process.player_area_processor import exit_player_areas
from net.session_codecs import logout
from net.session_output import send

logger = logging.getLogger("rsprox.logout")
LOGOUT_COMBAT_TICKS = 16


class PlayerLogoutProcess:
    def __init__(self, players, player_registry, saving_service=None, bus=None):
        self._players = players
        self.player_registry = player_registry
        self.bus = bus
        self.saving_service = saving_service
        self._queue = []

    def request_logout(self, session, tick):
        from api.player_output.ui_api import mes

        if not session.logged_in:
            return
        last_combat = session.combat.last_combat
        if last_combat > 0 and tick - last_combat < LOGOUT_COMBAT_TICKS:
            mes(session, "You can't log out until 10 seconds after the end of combat.")
            return
        send(session, *logout(), "LOGOUT")
        self.queue_logout(session, reason="logout")

    def queue_logout(self, session, reason="queued"):
        from api.player_output.ui_api import clear_chat_dialog, clear_floater, clear_main_input
        from api.skills.production_task import cancel_tasks

        if getattr(session, "_logout_reason", None) is not None:
            return
        session._logout_reason = reason
        session.logged_in = False
        exit_player_areas(session)
        release_player_tile(session)
        clear_interaction(session)
        clear_route(session)
        clear_floater(session)
        clear_main_input(session)
        session.open_modal_ifaces = []
        clear_chat_dialog(session)
        if getattr(session, "ui", None) is not None:
            session.ui.clear()
        cancel_tasks(session)
        clear_timers(session)
        pending = getattr(session, "incoming_packets", None)
        if pending is not None:
            pending.clear()
        self._queue.append(session)

    def save_before_relogin(self, session):
        self.queue_logout(session, reason="replaced")
        self._save(session)

    def _save(self, session):
        from api.instances.instance_manager import get_instance_manager

        if getattr(session, "_logout_saved", False):
            return
        instances = get_instance_manager()
        if instances is not None:
            instances.handle_logout(session, getattr(instances._server, "tick", 0))
        if self.saving_service is not None and session.fully_ready:
            session._logout_saved = self.saving_service.save(session)

    def shutdown(self):
        for session in list(self._players.values()):
            self.queue_logout(session, reason="shutdown")
        self.process()

    def process(self):
        for session in self._queue:
            self._save(session)
            if self.bus is not None:
                try:
                    self.bus.publish_unbound("session_logout", session=session,
                                             players=self._players)
                except Exception:
                    logger.exception("Logout handler failed for %s", session.username)
            clear_actions(session)
            # Discarded tablet and sailing callbacks can no longer release busy.
            if getattr(session, "varps", None) is not None:
                session.varps.set_varbit(varbits.busy, 0)
            current = self._players.get(session.player_index)
            if current is session:
                self._players.pop(session.player_index, None)
                self.player_registry.unregister(session.player_index)
            elif current is None:
                self.player_registry.unregister(session.player_index)
            try:
                session.writer.close()
            except Exception:
                pass
            logger.info(
                f"Player '{session.username}' removed (index="
                f"{session.player_index}, reason="
                f"{session._logout_reason}, "
                f"ticks_sent={getattr(session, 'ticks_sent', '?')})"
            )
        self._queue.clear()
