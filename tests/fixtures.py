from contextlib import closing
from functools import cache, cached_property
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest import TestCase

from api.cache.cache_store import CacheStore
from api.cache.db_repository import DbRepository
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.sym_resolve import read_symbol_maps
from api.parsers.entity_defs import EntityDefs, _parse_config_dump
from engine.game.loc_world import LocWorld
from engine.game.obj_type_decoder import decode_all_objs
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


def dump_enums():
    """Independent comparison and cache-free fixture. Quotes delimit symbols only."""
    result = {}
    for line in (DUMPS / "config/dump.enum").read_text(encoding="utf-8").splitlines():
        if line.startswith("// "):
            row = result[int(line[3:])] = {"values": {}, "str_values": {}}
        elif line.startswith("inputtype="):
            numeric = line == "inputtype=int"
        elif line.startswith("outputtype="):
            string = line == "outputtype=string"
        elif line.startswith("val="):
            key, value = line[4:].split(",", 1)
            values = row["values" if numeric else "str_values"]
            values[int(key) if numeric else key.strip('"')] = value if string else value.strip('"')
    return result


def load_dump_settings(loader):
    """Offline settings controls, limited to the four fields used for dispatch."""
    loader.enums = dump_enums()
    loader.enum_names, loader.enum_ids = read_symbol_maps(DUMPS, "enum.sym")
    loader.param_names, loader.param_ids = read_symbol_maps(DUMPS, "param.sym")
    loader.struct_names, loader.struct_ids = read_symbol_maps(DUMPS, "struct.sym")
    result = {}
    for line in (DUMPS / "config/dump.struct").read_text(encoding="utf-8").splitlines():
        if line.startswith("// "):
            row = result[int(line[3:])] = {}
        elif line.startswith("param="):
            name, value = line[6:].split(",", 1)
            if name == "param_745":
                row[loader.param_names[name]] = loader.enum_names[value]
            elif name in ("param_1077", "param_1078"):
                row[loader.param_names[name]] = int(value)
            elif name == "param_1086":
                row[loader.param_names[name]] = value
    loader.structs = result


@cache
def loaded_dumps():
    from tools.cache_diff import read_dump_varbits

    if TEST_CACHE:
        with closing(CacheStore(TEST_CACHE)) as store:
            loader = DumpsLoader(DUMPS).load(cache=store)
    else:
        loader = DumpsLoader(DUMPS).load()
        load_dump_settings(loader)
    loader.varbit_defs = read_dump_varbits(loader)
    return loader


@cache
def entity_definitions():
    definitions = EntityDefs(DUMPS).load()
    for name in ("npcs", "objs", "locs", "objs_by_sym"):
        setattr(definitions, name, MappingProxyType(getattr(definitions, name)))
    return definitions


@cache
def packed_database(path):
    with closing(CacheStore(path)) as store:
        return DbRepository(store)


@cache
def packed_objects(path):
    with closing(CacheStore(path)) as store:
        return MappingProxyType(decode_all_objs(store))


@cache
def packed_scenery(path):
    with closing(CacheStore(path)) as store:
        validate_cache(store)
        selectors = set(), set()
        locs = load_loc_types(store, selectors)
        return MappingProxyType(locs), tuple(map(frozenset, selectors))


class WeaponTestCase(TestCase):
    @cached_property
    def equipment(self):
        return EquipmentDefs(item_definitions())


class MapTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = entity_definitions()
        cls.cache = CacheStore(TEST_CACHE) if TEST_CACHE else None
        if cls.cache:
            cls.addClassCleanup(cls.cache.close)
            cls.loc_types, cls.selectors = packed_scenery(cls.cache.cache_dir)

    def setUp(self):
        if self.cache:
            self.map_loader = GameMapLoader(self.cache)
            self.map_loader._loc_types = self.loc_types
            self.map_loader._scenery_selectors = tuple(map(set, self.selectors))
            self.world = LocWorld(self.map_loader.collision, self.loc_types)
            self.world.loc_angles = self.map_loader.loc_angles
            self.world.static_locs = self.map_loader.static_locs


def offline_music():
    """Independent text control for table 44 and cache-free packet tests."""
    import re
    from api.music.music_defs import MusicTrack

    midi, _ = read_symbol_maps(DUMPS, "midi.sym", required=True)
    rows = {}
    for block in (DUMPS / "config/dump.dbrow").read_text(encoding="utf-8").split("\n\n"):
        header = re.match(r"// (\d+)\n\[([^\]]+)\]\ntable=music\n", block)
        if not header:
            continue
        row_id = int(header[1])
        fields = {k: v.strip('"') for k, v in re.findall(r"^data=([^,]+),(.*)$", block, re.M)}
        index, bit = map(int, fields.get("variable", "-1,-1").split(","))
        rows[row_id] = MusicTrack(
            row_id, header[2], fields["midi"], midi[fields["midi"]], fields["displayname"],
            int(fields["duration"]), fields.get("hidden") == "true", index, bit,
            int(fields.get("area", -1)), "area_default" in fields,
        )
    tracks = tuple(rows[i] for i in sorted(rows))
    return SimpleNamespace(by_dbrow=rows, by_index=tracks, midi_names=midi,
                           jukebox=tuple(track for track in tracks if not track.hidden))
