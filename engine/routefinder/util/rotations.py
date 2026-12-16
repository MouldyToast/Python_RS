from engine.routefinder.flag.block_access_flag import BlockAccessFlag


class Rotations:
    @staticmethod
    def rotate(angle: int, dimension_a: int, dimension_b: int | None = None) -> int:
        if dimension_b is not None:
            return dimension_b if angle & 1 else dimension_a
        flags = dimension_a & BlockAccessFlag.DIRECTIONS
        if angle == 0:
            return flags
        return ((flags << angle) & BlockAccessFlag.DIRECTIONS) | (flags >> (4 - angle))
