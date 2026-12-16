from api.instances.instance_manager import InstanceManager


class InstanceBossDeathHook:
    priority = 0

    def __init__(self, manager: InstanceManager):
        self.manager = manager

    def on_kill(self, context):
        self.manager.handle_boss_kill(context.npc, self.manager._tick())
