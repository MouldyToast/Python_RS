from engine.game.entity.entity_list import EntityList


class ControllerList(EntityList):
    def __init__(self):
        super().__init__(capacity=32767)
