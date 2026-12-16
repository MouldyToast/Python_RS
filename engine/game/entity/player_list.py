from engine.game.entity.entity_list import EntityList


class PlayerList(EntityList):
    def __init__(self):
        super().__init__(capacity=2047, slot_padding=1)
