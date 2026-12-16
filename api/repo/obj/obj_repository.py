from engine.game.ground_obj import GroundObjRegistry


class ObjRepository:
    def __init__(self, registry: GroundObjRegistry):
        self.registry = registry

    def visible(self, player, obj):
        return obj is not None and self.registry.is_visible(obj, player.cur_level, player.username)

    def delete(self, obj):
        return self.registry.delete(obj)

    def send_removal(self, player, obj):
        self.registry.send_obj_del(player, obj.obj_id, obj.count, obj.x, obj.z, level=obj.level)
