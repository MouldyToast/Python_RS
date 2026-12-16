"""Roll NPC loot using this world's resolved tables and hook contributions."""
import logging
import random
from collections.abc import Set

from api.death.npc_death_drop_hook import NpcDeathDropHook
from api.death.npc_death_kill_hook import NpcDeathKillHook
from api.drop_table_plugin.npc_kill_extra_drops import NpcKillExtraDrops
from api.npc.drop_roll import DropTableRegistry
from content.drops.loot_delivery import LootDelivery
from engine.module.injector import singleton

logger = logging.getLogger("rsprox.combat")


@singleton
class NpcDropTableKillHook(NpcDeathKillHook):
    def __init__(self, registry: DropTableRegistry, death_drop_hooks: Set[NpcDeathDropHook],
                 extra_drops: Set[NpcKillExtraDrops], loot: LootDelivery):
        self.registry = registry
        self.death_drop_hooks = death_drop_hooks
        self.extra_drops = extra_drops
        self.loot = loot

    def on_kill(self, context):
        if getattr(context.npc, "drops_loot", True):
            self.give_drops(context)

    def give_drops(self, context):
        if any(h.suppresses_drop_table(context) for h in self.death_drop_hooks):
            return
        npc = context.npc
        drops = self.registry.roll(npc.type_id)
        if drops is None:
            drops = list(_legacy_drops(context.defs))
        for provider in self.extra_drops:
            drops.extend(provider.drops(context.hero, npc))
        self.loot.give(context, drops)
        if drops:
            logger.info("[%s] %s drops: %s", context.hero.username, npc.name, drops)


def _legacy_drops(defs):
    """Older wiki rows and param 46 only apply when no table exists."""
    if defs.drops_always is None and defs.drops_weighted is None:
        if defs.drop_obj is not None:
            yield defs.drop_obj, 1
        return
    for oid, low, high in defs.drops_always or ():
        yield oid, low if low == high else random.randint(low, high)
    if defs.drops_weighted:
        roll = random.random()
        cumulative = 0.0
        for oid, low, high, rarity in defs.drops_weighted:
            cumulative += rarity
            if roll < cumulative:
                yield oid, low if low == high else random.randint(low, high)
                break
