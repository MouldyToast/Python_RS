from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_grid import ZoneGrid
from net.zone_codecs import ZoneProt, build_loc_add_change


def loc_add_change_packet(coords: CoordGrid, id: int, shape: int, angle: int) -> ZoneProt:
    zone = ZoneGrid.from_coords(coords)
    return ZoneProt(*build_loc_add_change(id, zone.x, zone.z, shape, angle))
