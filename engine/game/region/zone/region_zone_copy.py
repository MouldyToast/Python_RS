from dataclasses import dataclass
from typing import ClassVar

from engine.game.region.zone.region_zone_flag import RegionZoneFlag
from engine.map.zone.zone_key import ZoneKey


@dataclass(frozen=True, slots=True)
class RegionZoneCopy:
    packed: int
    NULL: ClassVar["RegionZoneCopy"]

    ROTATION_BIT_OFFSET = 1
    Z_BIT_OFFSET = 3
    X_BIT_OFFSET = 14
    LEVEL_BIT_OFFSET = 24
    UNIQUE_FLAG_BIT_OFFSET = 26
    ROTATION_BIT_MASK = LEVEL_BIT_MASK = 3
    X_BIT_MASK = 1023
    Z_BIT_MASK = 2047
    UNIQUE_FLAG_BIT_MASK = 7

    @classmethod
    def from_zone(cls, normal_key: ZoneKey, rotation: int, flag: RegionZoneFlag | None = None) -> "RegionZoneCopy":
        mask = flag.bitmask if flag is not None else 0
        if not 0 <= rotation <= cls.ROTATION_BIT_MASK or not 0 <= mask <= cls.UNIQUE_FLAG_BIT_MASK:
            raise ValueError("Invalid zone rotation or unique flag")
        if normal_key == ZoneKey.NULL or normal_key.x > cls.X_BIT_MASK:
            raise ValueError("Source zone x exceeds ten bits")
        return cls((rotation << cls.ROTATION_BIT_OFFSET) | (normal_key.z << cls.Z_BIT_OFFSET)
                   | (normal_key.x << cls.X_BIT_OFFSET) | (normal_key.level << cls.LEVEL_BIT_OFFSET)
                   | (mask << cls.UNIQUE_FLAG_BIT_OFFSET))

    @property
    def normal_x(self) -> int:
        return self.packed >> self.X_BIT_OFFSET & self.X_BIT_MASK

    @property
    def normal_z(self) -> int:
        return self.packed >> self.Z_BIT_OFFSET & self.Z_BIT_MASK

    @property
    def normal_level(self) -> int:
        return self.packed >> self.LEVEL_BIT_OFFSET & self.LEVEL_BIT_MASK

    @property
    def rotation(self) -> int:
        return self.packed >> self.ROTATION_BIT_OFFSET & self.ROTATION_BIT_MASK

    @property
    def inverse_rotation(self) -> int:
        return -self.rotation & self.ROTATION_BIT_MASK

    @property
    def unique_flag(self) -> int:
        return self.packed >> self.UNIQUE_FLAG_BIT_OFFSET & self.UNIQUE_FLAG_BIT_MASK

    def normal_zone(self) -> ZoneKey:
        return ZoneKey.from_zone(self.normal_x, self.normal_z, self.normal_level)


RegionZoneCopy.NULL = RegionZoneCopy(-1)
