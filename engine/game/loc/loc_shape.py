from enum import IntEnum

from engine.routefinder.loc.loc_shape_constants import LocShapeConstants


class LocShape(IntEnum):
    WallStraight = LocShapeConstants.WALL_STRAIGHT
    WallDiagonalCorner = LocShapeConstants.WALL_DIAGONAL_CORNER
    WallL = LocShapeConstants.WALL_L
    WallSquareCorner = LocShapeConstants.WALL_SQUARE_CORNER
    WallDecorStraightNoOffset = LocShapeConstants.WALLDECOR_STRAIGHT_NOOFFSET
    WallDecorStraightOffset = LocShapeConstants.WALLDECOR_STRAIGHT_OFFSET
    WallDecorDiagonalOffset = LocShapeConstants.WALLDECOR_DIAGONAL_OFFSET
    WallDecorDiagonalNoOffset = LocShapeConstants.WALLDECOR_DIAGONAL_NOOFFSET
    WallDecorDiagonalBoth = LocShapeConstants.WALLDECOR_DIAGONAL_BOTH
    WallDiagonal = LocShapeConstants.WALL_DIAGONAL
    CentrepieceStraight = LocShapeConstants.CENTREPIECE_STRAIGHT
    CentrepieceDiagonal = LocShapeConstants.CENTREPIECE_DIAGONAL
    RoofStraight = LocShapeConstants.ROOF_STRAIGHT
    RoofDiagonalWithRoofEdge = LocShapeConstants.ROOF_DIAGONAL_WITH_ROOFEDGE
    RoofDiagonal = LocShapeConstants.ROOF_DIAGONAL
    RoofLConcave = LocShapeConstants.ROOF_L_CONCAVE
    RoofLConvex = LocShapeConstants.ROOF_L_CONVEX
    RoofFlat = LocShapeConstants.ROOF_FLAT
    RoofEdgeStraight = LocShapeConstants.ROOFEDGE_STRAIGHT
    RoofEdgeDiagonalCorner = LocShapeConstants.ROOFEDGE_DIAGONAL_CORNER
    RoofEdgeL = LocShapeConstants.ROOFEDGE_L
    RoofEdgeSquareCorner = LocShapeConstants.ROOFEDGE_SQUARE_CORNER
    GroundDecor = LocShapeConstants.GROUND_DECOR

    @property
    def id(self) -> int:
        return self.value
