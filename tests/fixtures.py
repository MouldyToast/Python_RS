from functools import cache, cached_property
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest import TestCase

from api.cache.cache_store import CacheStore
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import EntityDefs, _parse_config_dump
from engine.game.loc_world import LocWorld
from engine.map.map_loader import GameMapLoader, load_loc_types
from tools.browser_test_config import TEST_CACHE
from web.cache_transport import validate_cache

DUMPS = Path(__file__).resolve().parents[1] / "data/osrs-dumps"


@cache
def item_definitions():
    objs = _parse_config_dump(DUMPS / "config/dump.obj")
    return SimpleNamespace(
        objs=MappingProxyType(objs),
        objs_by_sym=MappingProxyType({obj.sym_name: obj for obj in objs.values() if obj.sym_name}),
    )


@cache
def loaded_dumps():
    return DumpsLoader(DUMPS).load()


class WeaponTestCase(TestCase):
    @cached_property
    def equipment(self):
        return EquipmentDefs(item_definitions())


class MapTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = EntityDefs(DUMPS).load()
        cls.cache = CacheStore(TEST_CACHE) if TEST_CACHE else None
        if cls.cache:
            cls.addClassCleanup(cls.cache.close)
            validate_cache(cls.cache)
            cls.selectors = set(), set()
            cls.loc_types = MappingProxyType(load_loc_types(cls.cache, cls.selectors))

    def setUp(self):
        if self.cache:
            self.map_loader = GameMapLoader(self.cache)
            self.map_loader._loc_types = self.loc_types
            self.map_loader._scenery_selectors = tuple(group.copy() for group in self.selectors)
            self.world = LocWorld(self.map_loader.collision, self.loc_types)
            self.world.loc_angles = self.map_loader.loc_angles
            self.world.static_locs = self.map_loader.static_locs
