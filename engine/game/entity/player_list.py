from engine.game.entity.entity_list import EntityList


class PlayerList(EntityList):
    CAPACITY = 2047

    def __init__(self):
        super().__init__(capacity=self.CAPACITY, slot_padding=1)
