"""OpenRune DropsModule and NpcDropTableKillHook."""

import logging
import random

from api.combat.death.npc_death_hooks import NpcDeathKillHook
from content.drops import loot_delivery
from content.drops.shared_tables import TABLES
from engine.events.plugin_scan import PluginModule

logger = logging.getLogger("rsprox.combat")


class DropsModule(PluginModule):
    def bind(self, server):
        server.drop_table_registry.shared_definitions.update(TABLES)
        server.npc_death_hooks.add_kill_hook(NpcDropTableKillHook(server))


class NpcDropTableKillHook(NpcDeathKillHook):
    def __init__(self, server):
        self.server = server

    def on_kill(self, context):
        if getattr(context.npc, "drops_loot", True):
            give_drops(self.server, context)


def give_drops(server, context):
    hooks = server.npc_death_hooks
    if any(h.suppresses_drop_table(context) for h in hooks.drop_hooks):
        return
    npc = context.npc
    drops = server.drop_table_registry.roll(npc.type_id)
    if drops is None:
        drops = list(_legacy_drops(context.defs))
    for provider in hooks.extra_drops:
        drops.extend(provider.drops(context.hero, npc))
    loot_delivery.give(server, context, drops)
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
