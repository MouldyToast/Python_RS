from engine.game.entity.entity_list import EntityList


class NpcList(EntityList):
    def __init__(self):
        super().__init__(capacity=32767)
