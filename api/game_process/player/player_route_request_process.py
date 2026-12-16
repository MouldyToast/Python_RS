# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerRouteRequestProcess.kt
import logging

from api.game_process.player.player_movement_processor import PlayerMovementProcessor
from engine.map.coord_grid import CoordGrid

logger = logging.getLogger(__name__)


class PlayerRouteRequestProcess:
    def __init__(self, movement: PlayerMovementProcessor, logout_process):
        self.movement = movement
        self.logout_process = logout_process

    def process(self, players):
        for player in players:
            if not player.logged_in:
                continue
            try:
                last = player.last_processed_coord
                player.follow_coord = last if last != CoordGrid.NULL else player.coords.translate_x(-1)
                request = player.route_request
                if request is None or not request.client_request:
                    continue
                player.route_request = None
                self.movement.consume_request(player, request)
            except Exception:
                logger.exception("Client route request failed for %s", player.username)
                self.logout_process.queue_logout(player, reason="route_request_error")
