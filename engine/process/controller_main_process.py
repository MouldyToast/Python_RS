"""Advance instance controllers after NPC simulation and before player main."""

from api.instances.instance_manager import get_instance_manager


def process_controllers(tick: int) -> None:
    """Run due encounter callbacks and reconcile instance lifecycles."""
    manager = get_instance_manager()
    if manager is not None:
        manager.tick_reclaim(tick)
