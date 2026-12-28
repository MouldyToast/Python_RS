from typing import NamedTuple

from content.bosses.toa.toa_scaling import ROOM_TO_PATH


class PathDoor(NamedTuple):
    x: int
    z: int
    opened: int
    unselected: int
    closed: int


PATH_DOORS = {
    "scabaras": PathDoor(3559, 5155, 46155, 46156, 46157),
    "apmeken": PathDoor(3562, 5146, 46158, 46159, 46160),
    "crondis": PathDoor(3541, 5155, 46161, 46162, 46163),
    "het": PathDoor(3539, 5146, 46164, 46165, 46166),
}
WARDENS_TILE = (3548, 5134)
WARDENS_CLOSED = 46167
WARDENS_OPEN = 46168
WARDENS_DOOR_DELAY = 3


def build_nexus(instance, manager):
    raid = instance.toa_raid
    hall = raid.room

    def swap(tile, original, replacement):
        if instance.toa_raid is raid and raid.room is hall:
            instance.loc_world.swap_if_live(*tile, 0, original, replacement)

    for room, door in PATH_DOORS.items():
        if ROOM_TO_PATH[room] in raid.paths_cleared:
            swap((door.x, door.z), door.opened, door.closed)
    if raid.all_paths_cleared():
        manager.schedule(WARDENS_DOOR_DELAY, lambda: swap(WARDENS_TILE, WARDENS_CLOSED, WARDENS_OPEN),
                         session=instance)
