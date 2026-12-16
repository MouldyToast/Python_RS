"""Advance world controllers between NPC and player simulation."""


def process_controllers(tick: int, bus) -> None:
    if bus is not None:
        bus.publish_unbound("controller_main", tick=tick)
