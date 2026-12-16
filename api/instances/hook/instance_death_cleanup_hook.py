from api.instances.instance_manager import InstanceManager


class InstanceDeathCleanupHook:
    def __init__(self, manager: InstanceManager):
        self.manager = manager

    def on_death(self, player):
        self.manager.handle_death(player, self.manager._tick())
