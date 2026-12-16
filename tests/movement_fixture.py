"""Movement fixtures using the same entity state and route services as the game cycle."""
from api.game_process.player.player_movement_processor import PlayerMovementProcessor
from api.player.player import Player
from api.route.route_factory import RouteFactory
from api.route.step_factory import StepFactory
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap


def movement_processor(collision=None):
    flags = collision if collision is not None else CollisionFlagMap()
    return PlayerMovementProcessor(RouteFactory(flags), StepFactory(flags))


def session_player(**fields):
    player = Player()
    for name, value in fields.items():
        setattr(player, name, value)
    return player
