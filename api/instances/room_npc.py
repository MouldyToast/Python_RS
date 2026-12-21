class RoomNpc:
    def __init__(self, instance, npcs, type_id, tile, *, on_spawn=None):
        self.instance = instance
        self.region = instance.region
        self.npcs = npcs
        self.type_id = type_id
        self.tile = tile
        self.on_spawn = on_spawn
        self.life_id = None

    @property
    def npc(self):
        if self.instance.region is not self.region:
            return None
        actor = self.npcs.find(self.instance.id, self.life_id)
        if actor is not None and self.npcs.live_group(self.instance, (actor,)):
            return actor
        return None

    def ensure(self, *, replace=False):
        if self.instance.region is not self.region:
            return False
        previous = self.npcs.find(self.instance.id, self.life_id)
        if previous is not None:
            if not replace and self.npcs.live_group(self.instance, (previous,)):
                return True
            self.npcs.remove(self.instance, previous)
        actor = self.npcs.spawn(self.instance, self.type_id, *self.tile)
        if actor is None:
            return False
        actor.movement_locked = True
        self.life_id = actor.life_id
        if self.on_spawn is not None:
            self.on_spawn(actor)
        return True
