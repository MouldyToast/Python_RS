from api.instances.instance_manager import InstanceManager
from engine.module.injector import singleton


@singleton
class InstanceNpcDamageContributor:
    def __init__(self, manager: InstanceManager):
        self.manager = manager

    def on_player_damage_npc(self, npc, player, damage):
        self.manager.record_damage(npc, player, damage)
