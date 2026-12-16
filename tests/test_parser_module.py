from collections.abc import Set
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Annotated, Any
from unittest import TestCase

from api.parsers.jackson.jackson_codec import JacksonCodec
from api.parsers.jackson.jackson_codecs import JacksonCodecs
from api.parsers.jackson.object_mapper import Module, ObjectMapper
from api.parsers.json.json import Json
from api.parsers.toml.toml import Toml
from engine.map.coord_grid import CoordGrid
from engine.module.injector import Provider
from engine.plugin.module.plugin_module import PluginModule
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule


@dataclass(frozen=True)
class Realm:
    spawnCoord: CoordGrid
    respawnCoord: CoordGrid
    loginMessage: str | None


@dataclass(frozen=True)
class Spawn:
    npc: str
    coords: str


@dataclass(frozen=True)
class SpawnFile:
    spawn: list[Spawn]


@dataclass
class Readers:
    json: Annotated[ObjectMapper, Json]
    toml: Annotated[ObjectMapper, Toml]


class ParserModuleTests(TestCase):
    def setUp(self):
        self.scan = PluginClasspathScan("api.cheat")
        self.world = GameServerModule.create_injector(None, self.scan)
        self.readers = self.world.construct(Readers)

    def test_qualified_mappers_are_world_local_with_fresh_codec_modules(self):
        other = GameServerModule.create_injector(None, self.scan).construct(Readers)
        self.assertIsNot(self.readers.json, self.readers.toml)
        self.assertIsNot(self.readers.json, other.json)
        self.assertIsNot(self.readers.toml, other.toml)
        self.assertIs(self.readers.json, self.world.get(Annotated[Provider[ObjectMapper], Json]).get())
        self.assertIs(self.readers.toml, self.world.get(Annotated[ObjectMapper, Toml]))
        with self.assertRaises(LookupError):
            self.world.get(ObjectMapper)
        first, = self.world.get(Set[Module])
        second, = self.world.get(Set[Module])
        self.assertIsInstance(first, JacksonCodecs)
        self.assertIsNot(first, second)

    def test_realm_coordinates_non_null_inclusion_and_typed_collections(self):
        spawn = CoordGrid.from_coords(3221, 3218)
        realm = Realm(spawn, CoordGrid.from_coords(16383, 16383, 3), None)
        json = self.readers.json
        self.assertEqual(json.read_value('"0_50_50_21_18"', CoordGrid), spawn)
        encoded = '{"spawn_coord":"0_50_50_21_18","respawn_coord":"3_255_255_63_63"}'
        self.assertEqual(json.write_value_as_string(realm), encoded)
        self.assertEqual(json.read_value(encoded, Realm), realm)
        self.assertEqual(json.read_value('[' + encoded + ']', list[Realm]), [realm])
        self.assertEqual(json.read_value('{"1":[true,42,null]}', Any), {"1": [True, 42, None]})
        for mapper in (self.readers.toml, self.readers.json):
            data = {255: [realm, realm]}
            text = mapper.write_value_as_string(data)
            self.assertEqual(mapper.read_value(text, dict[int, list[Realm]]), data)

    def test_world_spawns_read_from_toml_leave_entry_validation_to_the_caller(self):
        file = Path(self.enterContext(TemporaryDirectory())) / "spawns.toml"
        file.write_text('''[[spawn]]
npc = "npc.bob"
coords = "0_50_50_21_18"
[[spawn]]
npc = "npc.missing"
coords = "bad"
''', encoding="utf-8")
        parsed = self.readers.toml.read_value(file, SpawnFile)
        self.assertEqual(parsed.spawn, [Spawn("npc.bob", "0_50_50_21_18"), Spawn("npc.missing", "bad")])

    def test_bad_coordinates_and_unknown_fields_rejected(self):
        for coords in ("", "1_2", "1_2_3_4_5_6", "0_50_50_64_0", "0_256_0_0_0",
                       "0_0_0_-1_0", "4_0_0_0_0", "0_1_ 2_3_4"):
            with self.subTest(coords=coords), self.assertRaises(ValueError):
                self.readers.json.read_value(f'"{coords}"', CoordGrid)
        with self.assertRaises(ValueError):
            self.readers.toml.read_value("unknown = 1", SpawnFile)

    def test_discovered_module_extends_both_formats_in_only_its_own_world(self):
        @dataclass
        class Token:
            value: str

        class TokenCodec(JacksonCodec[Token]):
            def serialize(self, value):
                return value.value

            def deserialize(self, value):
                return Token(value)

        class TokenModule(Module):
            def __init__(self):
                super().__init__()
                self.register_codec(TokenCodec(Token))

        class Extension(PluginModule):
            def bind(self, bindings):
                bindings.add_set_binding(Module, TokenModule, singleton=False)

        scan = SimpleNamespace(implementations=lambda base: [Extension])
        readers = GameServerModule.create_injector(None, scan).construct(Readers)
        for mapper in (readers.json, readers.toml):
            text = mapper.write_value_as_string({"key": Token("test")})
            self.assertEqual(mapper.read_value(text, dict[str, Token]), {"key": Token("test")})
            self.assertEqual(mapper.read_value(text, dict), {"key": "test"})
        self.assertEqual(self.readers.json.write_value_as_string(Token("test")), '{"value":"test"}')
