"""Shared door state lifecycle and operation entry points.

Content subclasses DoorState to choose which locs may open and which
sound to use. The API owns live loc lookup, snapshots and restoration;
LocWorld continues to own collision, packets and revert scheduling.
"""

from typing import NamedTuple


class Loc(NamedTuple):
    id: int
    x: int
    z: int
    level: int
    shape: int
    angle: int

    def moved(self, loc_id, offset, angle):
        dx, dz = offset
        return Loc(loc_id, self.x + dx, self.z + dz, self.level, self.shape, angle)


class OpenDoor(NamedTuple):
    closed: tuple[Loc, ...]
    opened: tuple[Loc, ...]
    closed_id: int
    wooden: bool


class DoorState:
    """Live open-door snapshots and world swaps shared by door policies."""

    def __init__(self, world):
        self.world = world
        self.open_doors = {}

    def _default_sound(self, loc_id, opening):
        """Resolve the default sound from the content policy."""
        raise NotImplementedError

    def _live_loc(self, loc_id, x, z, level):
        shape, angle = self.world.live_loc_is(x, z, level, loc_id)
        return Loc(loc_id, x, z, level, shape, angle) if shape is not None else None

    def _swap(self, outgoing, incoming):
        for loc in outgoing:
            self.world.remove_loc(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle)
        for loc in incoming:
            self.world.place_loc(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle)

    def _remember(self, closed, opened, closed_id, *, ticks=None, pass_through=False, wooden=False):
        state = OpenDoor(tuple(closed), tuple(opened), closed_id, wooden)
        for loc in state.opened:
            self.open_doors[loc] = state

        def revert(viewers):
            if self._restore(state) and not pass_through:
                sample = state.closed[0]
                sound = self._default_sound(closed_id, False)
                self.world.play_loc_sound(sample.x, sample.z, sample.level, sound, viewers)

        self.world.schedule_revert(state.closed, revert, ticks)

    def _restore(self, state):
        self.world.cancel_revert(state.closed)
        for loc in state.opened:
            if self.open_doors.get(loc) is state:
                self.open_doors.pop(loc)
        if any(self._live_loc(loc.id, loc.x, loc.z, loc.level) != loc for loc in state.opened):
            return False
        self._swap(state.opened, state.closed)
        return True

    def _partner(self, clicked, candidates, offsets, *, same_wall=False):
        for dx, dz in offsets:
            for loc_id in candidates:
                partner = self._live_loc(loc_id, clicked.x + dx, clicked.z + dz, clicked.level)
                if partner is not None and (not same_wall or
                        (partner.shape, partner.angle) == (clicked.shape, clicked.angle)):
                    return partner
        return None


def handle_door_open(session, dispatcher, target):
    handle_door_operation(session, dispatcher, target, "open")


def handle_door_close(session, dispatcher, target):
    handle_door_operation(session, dispatcher, target, "close")


def handle_door_operation(session, dispatcher, target, option):
    doors = getattr(dispatcher, "door_mechanics", None)
    if doors is None:
        dispatcher.send_message(session, "Nothing interesting happens.")
    elif not doors.operate(session, dispatcher, target, option):
        dispatcher.send_message(session, "The door doesn't budge.")
