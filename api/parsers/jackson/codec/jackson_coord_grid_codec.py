import re

from api.parsers.jackson.jackson_codec import JacksonCodec
from engine.map.coord_grid import CoordGrid
from engine.map.square.map_square_grid import MapSquareGrid
from engine.map.square.map_square_key import MapSquareKey


class JacksonCoordGridCodec(JacksonCodec[CoordGrid]):
    def __init__(self):
        super().__init__(CoordGrid)

    def serialize(self, value: CoordGrid) -> str:
        local = MapSquareGrid.from_coord_grid(value)
        square = MapSquareKey.from_coord_grid(value)
        return f"{value.level}_{square.x}_{square.z}_{local.x}_{local.z}"

    def deserialize(self, value: str) -> CoordGrid:
        if not isinstance(value, str) or not re.fullmatch(r"[+-]?\d+(?:_[+-]?\d+){4}", value):
            raise ValueError("CoordGrid must contain 5 integers separated by '_' (example 0_50_50_0_0)")
        return CoordGrid.from_map_square(*map(int, value.split("_")))
