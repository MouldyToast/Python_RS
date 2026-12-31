import logging
from collections import deque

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
        self._queue = deque()

    def request_logout(self, session, tick):
        from api.player_output.ui_api import mes

        if not session.logged_in:
            return
        last_combat = session.combat.last_combat
        area = getattr(session, "private_area", None)
        if area is not None and area.allow_logout is not None:
            if not area.allow_logout(session):
                return
        elif last_combat > 0 and tick - last_combat < LOGOUT_COMBAT_TICKS:
            mes(session, "You can't log out until 10 seconds after the end of combat.")
            return
        try:
            send(session, *logout(), "LOGOUT")
        except Exception:
            logger.exception("Logout packet failed for %s", session.username)
        self.queue_logout(session, reason="logout")

    def queue_logout(self, session, reason="queued"):
        from api.player_output.ui_api import (
            cancel_input_dialog, clear_chat_dialog, clear_floater, clear_main_input,
        )
        from api.skills.production_task import interrupt

        if getattr(session, "_logout_reason", None) is not None:
            return
        session._logout_reason = reason
        session.logged_in = False
        session.welcome_return_root = None
        # Cancellation can call back into logout or raise. Reserve removal first.
        self._queue.append(session)
        for cleanup in (
            exit_player_areas, release_player_tile, clear_interaction, clear_route,
            clear_floater, cancel_input_dialog, clear_main_input, clear_chat_dialog,
            interrupt, clear_timers,
        ):
            try:
                cleanup(session)
            except Exception:
                logger.exception("Logout cleanup %r failed for %s", cleanup, session.username)
        session.open_modal_ifaces = []
        for state in (getattr(session, "ui", None), getattr(session, "incoming_packets", None)):
            if state is not None:
                try:
                    state.clear()
                except Exception:
                    logger.exception("Logout failed clearing %s for %s", type(state).__name__, session.username)

    def save_before_relogin(self, session):
        self.queue_logout(session, reason="replaced")
        self._save(session)

    def _save(self, session):
        from api.instances.instance_manager import get_instance_manager

        if getattr(session, "_logout_saved", False):
            return
        instances = get_instance_manager()
        if instances is not None:
            instances.handle_logout(session)
        if getattr(session, "_debug_instance", None) is not None:
            from api.instances.instance_region import get_region_manager
            get_region_manager().release_debug_copy(session)
        if self.saving_service is not None and session.fully_ready:
            session._logout_saved = self.saving_service.save(session)

    def shutdown(self):
        for session in list(self._players.values()):
            self.queue_logout(session, reason="shutdown")
        self.process()

    def process(self):
        while self._queue:
            session = self._queue.popleft()
            # Instance exit determines the saved tile. Followers and boats still
            # belong to the session until its snapshot has been taken.
            try:
                self._save(session)
            except Exception:
                logger.exception("Logout save failed for %s", session.username)
            try:
                if self.bus is not None:
                    self.bus.publish_unbound("session_logout", _error_logger=logger,
                                             session=session, players=self._players)
            except Exception:
                logger.exception("Logout dispatch failed for %s", session.username)
            try:
                clear_actions(session)
            except Exception:
                logger.exception("Logout action cleanup failed for %s", session.username)
            try:
                if getattr(session, "varps", None) is not None:
                    session.varps.set_varbit(varbits.busy, 0)
            except Exception:
                logger.exception("Logout busy reset failed for %s", session.username)

            index = session.player_index
            current = self._players.get(index)
            if current is session:
                del self._players[index]
            # Failed admission already unregisters before observer preparation.
            if current is session or current is None:
                try:
                    info = self.player_registry.get_info(index)
                    owns_slot = current is session or info is getattr(session, "player_info_state", None)
                    if info is not None and owns_slot:
                        self.player_registry.unregister(index)
                except Exception:
                    logger.exception("Logout unregister failed for %s", session.username)
            try:
                if session.writer.is_closing() is not True:
                    session.writer.close()
            except Exception:
                logger.exception("Logout close failed for %s", session.username)
            logger.info(
                f"Player '{session.username}' removed (index="
                f"{session.player_index}, reason="
                f"{session._logout_reason}, "
                f"ticks_sent={getattr(session, 'ticks_sent', '?')})"
            )
