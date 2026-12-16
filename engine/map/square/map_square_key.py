from dataclasses import dataclass

from engine.map.square.map_square_grid import MapSquareGrid


@dataclass(frozen=True, slots=True)
class MapSquareKey:
    id: int

    X_BIT_COUNT = Z_BIT_COUNT = 8
    Z_BIT_OFFSET = 0
    X_BIT_OFFSET = Z_BIT_COUNT
    X_BIT_MASK = Z_BIT_MASK = (1 << X_BIT_COUNT) - 1

    @classmethod
    def from_coords(cls, x: int, z: int):
        if not (0 <= x <= cls.X_BIT_MASK and 0 <= z <= cls.Z_BIT_MASK):
            raise ValueError(f"Invalid map square ({x}, {z})")
        return cls((x << cls.X_BIT_OFFSET) | z)

    @classmethod
    def from_absolute(cls, x: int, z: int):
        # Kotlin integer division truncates towards zero.
        return cls.from_coords(int(x / MapSquareGrid.LENGTH), int(z / MapSquareGrid.LENGTH))

    @classmethod
    def from_coord_grid(cls, coords):
        return cls.from_absolute(coords.x, coords.z)

    @property
    def x(self):
        return (self.id >> self.X_BIT_OFFSET) & self.X_BIT_MASK

    @property
    def z(self):
        return self.id & self.Z_BIT_MASK

    def to_coords(self, level: int):
        from engine.map.coord_grid import CoordGrid

        return CoordGrid.from_coords(self.x * MapSquareGrid.LENGTH, self.z * MapSquareGrid.LENGTH, level)

    def __iter__(self):
        yield self.x
        yield self.z

    def __str__(self):
        return f"MapSquareKey(id={self.id}, x={self.x}, z={self.z})"
