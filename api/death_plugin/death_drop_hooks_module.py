from api.combat.death.npc_death_hooks import NpcDeathHooks
from api.death.npc_death_drop_hook import NpcDeathDropHook
from api.death.npc_death_kill_hook import NpcDeathKillHook
from api.death.npc_drop_receive_hook import NpcDropReceiveHook
from api.death.player_death_cleanup_hook import PlayerDeathCleanupHook
from engine.plugin.module.plugin_module import PluginModule


class DeathDropHooksModule(PluginModule):
    def bind(self, bindings):
        bindings.new_set_binding(NpcDeathDropHook)
        bindings.new_set_binding(NpcDeathKillHook)
        bindings.new_set_binding(NpcDropReceiveHook)
        bindings.new_set_binding(PlayerDeathCleanupHook)
        bindings.bind(NpcDeathHooks, NpcDeathHooks)
