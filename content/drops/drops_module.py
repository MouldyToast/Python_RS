from api.combat.death.npc_death_hooks import NpcDeathKillHook, NpcKillExtraDrops
from api.npc.drop_roll import DropTableRegistry
from content.drops.loot_delivery import LootDelivery
from content.drops.npc_drop_table_kill_hook import NpcDropTableKillHook
from content.drops.shared_tables import TABLES
from content.pets.pet_rewards import PetRewards
from engine.plugin.module.plugin_module import PluginModule


def _registry():
    registry = DropTableRegistry()
    registry.shared_definitions.update(TABLES)
    return registry


class DropsModule(PluginModule):
    def bind(self, bindings):
        bindings.bind(DropTableRegistry, _registry)
        bindings.bind(PetRewards, PetRewards)
        bindings.bind(LootDelivery, LootDelivery)
        bindings.new_set_binding(NpcKillExtraDrops)
        bindings.add_set_binding(NpcDeathKillHook, NpcDropTableKillHook)
