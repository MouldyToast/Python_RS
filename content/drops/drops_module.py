from api.death.npc_death_kill_hook import NpcDeathKillHook
from api.drop_table_plugin.npc_kill_extra_drops import NpcKillExtraDrops
from api.npc.drop_roll import DropTableRegistry
from content.drops.npc_drop_table_kill_hook import NpcDropTableKillHook
from content.drops.shared_tables import TABLES
from engine.plugin.module.plugin_module import PluginModule


def _registry():
    registry = DropTableRegistry()
    registry.shared_definitions.update(TABLES)
    return registry


class DropsModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(DropTableRegistry, _registry)
        bindings.new_set_binding(NpcKillExtraDrops)
        bindings.add_set_binding(NpcDeathKillHook, NpcDropTableKillHook)
