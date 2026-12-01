"""Resolve world entity durations before player protocol preparation."""

from engine.game.ground_obj import get_ground_objs


class WorldPostTickProcess:
    def __init__(self, loc_world):
        self.loc_world = loc_world

    def process(self, active, tick):
        self.loc_world.process_reverts(tick, active)
        ground_objs = get_ground_objs()
        if ground_objs is not None:
            ground_objs.tick(tick)
