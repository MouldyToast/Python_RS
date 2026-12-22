"""Advance instance controllers after NPC simulation and before player main."""


def process_controllers(manager, tick: int) -> None:
    """Run due encounter callbacks and reconcile instance lifecycles."""
    if manager is not None:
        manager.tick_reclaim(tick)
