from engine.routefinder.loc.loc_shape_constants import LocShapeConstants as Shapes


class LocLayerConstants:
    WALL = 0
    WALL_DECOR = 1
    GROUND = 2
    GROUND_DECOR = 3

    @classmethod
    def of(cls, shape: int) -> int:
        if Shapes.WALL_STRAIGHT <= shape <= Shapes.WALL_SQUARE_CORNER:
            return cls.WALL
        if Shapes.WALLDECOR_STRAIGHT_NOOFFSET <= shape <= Shapes.WALLDECOR_DIAGONAL_BOTH:
            return cls.WALL_DECOR
        if Shapes.WALL_DIAGONAL <= shape <= Shapes.ROOFEDGE_SQUARE_CORNER:
            return cls.GROUND
        if shape == Shapes.GROUND_DECOR:
            return cls.GROUND_DECOR
        raise NotImplementedError(f"Conversion for loc shape not implemented: {shape}")
