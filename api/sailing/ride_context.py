"""An optimistic guard for delayed actions on a live deck allocation."""

from dataclasses import dataclass

from api.sailing.boat_manager import get_live_boat


@dataclass(frozen=True)
class RideContext:
    index: int
    allocation: object
    level: int

    @classmethod
    def capture(cls, session):
        ride = getattr(session, "worldentity_ride", None)
        if ride is None:
            return None
        record = get_live_boat(ride[0])
        if record is None:
            return None
        return cls(ride[0], record.allocation, ride[3])

    def matches(self, session):
        ride = getattr(session, "worldentity_ride", None)
        if ride is None or ride[0] != self.index or ride[3] != self.level:
            return False
        record = get_live_boat(self.index)
        return record is not None and record.allocation is self.allocation
