from api.instances.instance_manager import InstanceManager
from engine.game.map_clock import MapClock


class InstanceDeathCleanupHook:
    def __init__(self, manager: InstanceManager, world_clock: MapClock):
        self.manager = manager
        self.world_clock = world_clock

    def on_death(self, player):
        self.manager.handle_death(player, self.world_clock.cycle)
