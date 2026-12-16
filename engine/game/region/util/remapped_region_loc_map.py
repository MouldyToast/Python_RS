from engine.map.coord_grid import CoordGrid


class RemappedRegionLocMap:
    def __init__(self):
        self.backing: dict[int, int] = {}

    def __getitem__(self, region_coords: CoordGrid) -> CoordGrid:
        return CoordGrid(self.backing.get(region_coords.packed, CoordGrid.NULL.packed))

    def __setitem__(self, region_coords: CoordGrid, normal_coords: CoordGrid):
        self.backing[region_coords.packed] = normal_coords.packed
