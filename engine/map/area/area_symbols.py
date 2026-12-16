"""Server area symbols backed by Python_RS definitions."""
from types import MappingProxyType

# OpenRune .data/gamevals/area.rscm and raw-cache/map/area/multiway.toml.
# The client dump.area placeholders use a separate ID space.
AREA_IDS = MappingProxyType({"area.multiway": 32766})


def area_id(symbol: str) -> int:
    if not symbol.startswith("area."):
        raise ValueError(f"Expected an area symbol, got {symbol!r}")
    return AREA_IDS[symbol]
