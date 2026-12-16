# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/PlayerExtensions.kt
from api.player_output.output import clear_map_flag


def clear_interaction_route(player) -> None:
    player.interaction = None
    clear_route(player)


def clear_route(player) -> None:
    player.abort_route()
    if getattr(player, "packet_writer", None) is not None:
        clear_map_flag(player)
