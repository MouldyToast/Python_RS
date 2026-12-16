from api.instances.instance_manager import InstanceManager
from engine.plugin.scripts.plugin_script import PluginScript


class InstanceTickScript(PluginScript):
    def __init__(self, manager: InstanceManager):
        self.manager = manager

    def startup(self, context):
        context.event_bus.subscribe_unbound("controller_main", self.manager.process_controllers)
        context.event_bus.subscribe_unbound("late_cycle", self.on_late_cycle)

    def on_late_cycle(self, tick):
        self.manager.tick_reclaim(tick)
