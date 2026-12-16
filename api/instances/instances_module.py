from api.instances.boss_instance_registry import BossInstanceRegistry
from api.instances.instance_manager import InstanceManager
from api.combat.death.npc_death_hooks import NpcDeathKillHook
from api.death.player_death_cleanup_hook import PlayerDeathCleanupHook
from api.instances.hook.instance_boss_death_hook import InstanceBossDeathHook
from api.instances.hook.instance_death_cleanup_hook import InstanceDeathCleanupHook
from api.instances.hook.instance_npc_damage_contributor import InstanceNpcDamageContributor
from api.npc.hit.npc_damage_contributor import NpcDamageContributor
from engine.plugin.module.plugin_module import PluginModule


class InstancesModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(BossInstanceRegistry, BossInstanceRegistry)
        bindings.bind(InstanceManager, InstanceManager)
        bindings.add_set_binding(NpcDeathKillHook, InstanceBossDeathHook)
        bindings.add_set_binding(PlayerDeathCleanupHook, InstanceDeathCleanupHook)
        bindings.add_set_binding(NpcDamageContributor, InstanceNpcDamageContributor)
