from enum import IntEnum


class EngineQueueType(IntEnum):
    ChangeStat = 1
    AdvanceStat = 2
    Mapzone = 3
    MapzoneExit = 4
    Zone = 5
    ZoneExit = 6
    Area = 7
    AreaExit = 8
    AdvanceCombat = 9
