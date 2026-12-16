from api.combat.death.npc_death_hooks import NpcDeathDropHook, NpcDeathKillHook, NpcDeathHooks
from engine.plugin.module.plugin_module import PluginModule


class DeathDropHooksModule(PluginModule):
    def bind(self, bindings):
        bindings.new_set_binding(NpcDeathKillHook)
        bindings.new_set_binding(NpcDeathDropHook)
        bindings.bind(NpcDeathHooks, NpcDeathHooks)
