from api.game_process.game_lifecycle import GameLifecycle
from api.instances.instance_manager import InstanceManager
from api.script.script_event_extensions import on_event
from engine.game.map_clock import MapClock
from engine.plugin.scripts.plugin_script import PluginScript


class InstanceTickScript(PluginScript):
    def __init__(self, world_clock: MapClock, manager: InstanceManager):
        self.world_clock = world_clock
        self.manager = manager

    def startup(self, context):
        context.event_bus.subscribe_unbound("controller_main", self.manager.process_controllers)
        on_event(context, GameLifecycle.LateCycle, self.on_late_cycle)

    def on_late_cycle(self, event):
        self.manager.tick_reclaim(self.world_clock.cycle)
