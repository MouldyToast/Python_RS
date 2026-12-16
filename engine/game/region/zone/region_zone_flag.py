from enum import Enum


class RegionZoneFlag(Enum):
    Flag1 = 0
    Flag2 = 1
    Flag3 = 2
    Flag4 = 3
    Flag5 = 4
    Flag6 = 5
    Flag7 = 6
    Flag8 = 7

    @property
    def bitmask(self) -> int:
        return 1 << self.value
