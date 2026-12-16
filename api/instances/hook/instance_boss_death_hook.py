from api.instances.instance_manager import InstanceManager
from engine.game.map_clock import MapClock


class InstanceBossDeathHook:
    priority = 0

    def __init__(self, manager: InstanceManager, world_clock: MapClock):
        self.manager = manager
        self.world_clock = world_clock

    def on_kill(self, context):
        self.manager.handle_boss_kill(context.npc, self.world_clock.cycle)
