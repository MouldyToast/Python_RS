"""Deliver NPC loot once, in pet, receive, consume and ground order."""

from collections.abc import Set

from api.death.npc_death_drop_hook import NpcDeathDropContext, NpcDeathDropHook
from api.death.npc_death_kill_hook import NpcDeathKillContext
from api.death.npc_drop_receive_hook import NpcDropReceiveHook
from content.pets.pet_rewards import PetRewards
from engine.game.ground_obj import GroundObjRegistry
from engine.game.obj_type_decoder import ObjTypeData
from engine.module.injector import Provider, singleton


@singleton
class LootDelivery:
    def __init__(self, ground: GroundObjRegistry, pets: PetRewards,
                 death_drop_hooks: Provider[Set[NpcDeathDropHook]],
                 receive_hooks: Provider[Set[NpcDropReceiveHook]], obj_types: dict[int, ObjTypeData]):
        self.obj_types = obj_types
        self.ground = ground
        self.pets = pets
        self.death_drop_hooks = death_drop_hooks
        self.receive_hooks = receive_hooks

    def give(self, context: NpcDeathKillContext, drops):
        coords = context.drop_coords
        for obj, count in drops:
            if count <= 0 or self.pets.give(context.hero, obj):
                continue
            if self.taken_by_hook(context, obj, count):
                continue
            self.ground.spawn_and_send(context.hero, obj, count, coords.x, coords.z, coords.level)

    def taken_by_hook(self, context: NpcDeathKillContext, obj: int, count: int) -> bool:
        if any(hook.try_receive(context.hero, obj, count) for hook in self.receive_hooks.get()):
            return True
        if count != 1:
            return False
        drop_type = self.obj_types.get(obj)
        if drop_type is None:
            return False
        drop = NpcDeathDropContext(context.hero, drop_type, context.drop_coords)
        return any(hook.try_consume(drop) for hook in self.death_drop_hooks.get())
