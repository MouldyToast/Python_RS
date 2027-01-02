"""World ownership for gameplay callbacks that have no server argument."""

from contextlib import contextmanager
from contextvars import ContextVar

from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.skills.skill_xp import InvisibleLevels, XpModifiers
from engine.game.zone_updates import ZoneUpdateQueue


def same_area(first, second):
    """Deck actors share root visibility. Only ordinary private areas separate actors."""
    return getattr(first, "private_area", None) is getattr(second, "private_area", None)


class WorldState:
    def __init__(self):
        self._players = {}
        self.settings_catalog = None
        self.instance_regions = None
        self.instance_manager = None
        self.ground_objs = None
        self.multiway_areas = None
        self.zone_updates = ZoneUpdateQueue()
        self.encounters = EncounterRegistry()
        self.live_boats = {}
        self.static_ships = {}
        self.next_we_index = None
        self.bots = []
        self.teleport_validators = []
        self.invisible_levels = InvisibleLevels()
        self.xp_modifiers = XpModifiers()


_current = ContextVar("world", default=None)


def current_world() -> WorldState:
    world = _current.get()
    if world is None:
        # Standalone processors and tools have no server. Never adopt the
        # last server constructed in this thread.
        world = WorldState()
        _current.set(world)
    return world


@contextmanager
def world_scope(world):
    """Tasks inherit their caller's world. Restore it on return or cancellation."""
    token = _current.set(world)
    try:
        yield
    finally:
        _current.reset(token)
