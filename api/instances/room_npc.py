class RoomNpc:
    """Bind a room interaction to one life of a managed NPC in one allocation."""

    def __init__(self, instance, npcs, type_id, tile, *, on_spawn=None):
        self.instance = instance
        self.region = instance.region
        self.npcs = npcs
        self.spawns = ((type_id, *tile),)
        self.on_spawn = on_spawn
        self.life_id = None

    @property
    def npc(self):
        if self.instance.region is not self.region:
            return None
        actor = self.npcs.find(self.instance.id, self.life_id)
        if self.npcs.is_live(self.instance, actor):
            return actor
        return None

    def ensure(self, *, replace=False):
        if self.instance.region is not self.region:
            return False
        actors = self.npcs.ensure_group(
            self.instance, self.spawns, replace=replace)
        if actors is None:
            return False
        actor, = actors
        if actor.life_id != self.life_id:
            self.life_id = actor.life_id
            if self.on_spawn is not None:
                self.on_spawn(actor)
        return True
