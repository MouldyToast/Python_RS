from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar


class PlayerAvatar(PathingEntityAvatar):
    __slots__ = ("name",)

    def __init__(self):
        super().__init__(size=1)
        self.name = ""
