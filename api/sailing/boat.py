"""Live boat model, following TSPS Boat.ts (affd3aa)."""

from api.sailing.boat_movement import ANGLE_UNITS


class BoatState:
    """Live boat pose and movement targets, seeded from the embark packet."""
    __slots__ = ("we_index", "fine_x", "fine_z", "level", "angle",
                 "speed", "target_speed", "target_angle",
                 "max_speed", "acceleration",
                 "hull",
                 "at_helm", "helm_ticks",
                 "reverse")

    def __init__(self, we_index, fine_x, fine_z, level, angle,
                 max_speed, acceleration, hull):
        self.we_index = we_index
        self.fine_x = fine_x          # world position, fine units
        self.fine_z = fine_z
        self.level = level            # root plane (0 at sea)
        self.angle = angle & (ANGLE_UNITS - 1)
        self.speed = 0                # signed fine units / tick
        self.target_speed = 0
        self.target_angle = self.angle
        self.max_speed = max_speed
        self.acceleration = acceleration
        self.hull = hull
        # SL2 helm toggle state — set by _navigate/_stop_navigating.
        # helm_ticks starts at -1 on the grab tick so the grab tick's
        # own integrate brings it to 0 and the first keepalive lands
        # exactly grab+10 (T427→T437).
        self.at_helm = False
        self.helm_ticks = 0
        self.reverse = False
