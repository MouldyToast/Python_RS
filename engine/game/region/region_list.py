from engine.game.entity.entity_list import EntityList
from engine.game.region.region import Region


class RegionListSmall(EntityList[Region]):
    def __init__(self):
        super().__init__(capacity=1700, initial_last_slot_used=-1)


class RegionListLarge(EntityList[Region]):
    def __init__(self):
        super().__init__(capacity=420, initial_last_slot_used=-1)


class RegionListWorldEntity(EntityList[Region]):
    def __init__(self):
        super().__init__(capacity=9216, initial_last_slot_used=-1)
