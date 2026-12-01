"""Consume client routes between player input and NPC main."""

import logging

from engine.game.movement import resolve_route

logger = logging.getLogger(__name__)


class PlayerRouteRequestProcess:
    def __init__(self, map_loader, logout_process):
        self.map_loader = map_loader
        self.logout_process = logout_process

    def process(self, players):
        for session in players:
            if not session.logged_in or not getattr(session, "client_route_requested", False):
                continue
            session.client_route_requested = False
            combat = getattr(session, "combat", None)
            if getattr(combat, "dying_ticks", -1) >= 0:
                continue
            if (session.route_loc_shape == -1
                    and (session.cur_x, session.cur_z) == (session.target_x, session.target_z)):
                continue
            try:
                resolve_route(session, self.map_loader)
            except Exception:
                logger.exception("Client route request failed for %s", session.username)
                self.logout_process.queue_logout(session, reason="route_request_error")
