"""ServerConfigModule, ServerConfigLoader and WorldType at the world boundary."""
from contextlib import chdir
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from third_party import yaml

from api.server_config.server_config import (
    GAME_CACHE, OpenRuneCentralGameConfig, PostgresDbYaml, ServerConfig,
)
from api.server_config.server_config_loader import ServerConfigLoader
from engine.game.world.world_type import WorldType
from engine.game.world.world_type_gate import WorldTypeGate
from engine.module.injector import Provider
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from game_server import GameServer, OsrsServer
from server.app.game_server_module import GameServerModule


class ServerConfigTests(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.file = Path("game.yml")
        self.loader = ServerConfigLoader()
        self.scan = PluginClasspathScan("api.cheat")

    def graph(self):
        return GameServerModule.create_injector(None, self.scan)

    def settings(self, **extra):
        return {"name": "Test", "game-port": 43595, "revision": 243,
                "environment": "LIVE", "world": 1, **extra}

    def write(self, values):
        self.file.write_text(yaml.safe_dump(values), encoding="utf-8")

    def test_game_server_loads_yaml_without_a_system_package(self):
        # Use a fresh interpreter so an earlier import cannot hide a dependency.
        root = Path(__file__).resolve().parents[1]
        check = """
import sys
from pathlib import Path
sys.modules["yaml"] = None
sys.path.insert(0, sys.argv[1])
from game_server import OsrsServer
from api.server_config.server_config_loader import ServerConfigLoader
loader = ServerConfigLoader()
path = Path("game.yml")
created = loader.load_or_create(path)
assert loader.load(path) == created
assert loader.load(Path("game.example.yml")).revision == 243
"""
        self.file.with_name("game.example.yml").write_bytes((root / "game.example.yml").read_bytes())
        subprocess.run([sys.executable, "-c", check, str(root)], check=True)

    def test_creation_is_lazy_and_configuration_belongs_to_one_world(self):
        first = self.graph()
        lazy = first.get(Provider[ServerConfig])
        self.assertFalse(self.file.exists())
        default = GameServer.load_config(first)
        self.assertIs(default, lazy.get())
        self.assertEqual((default.revision, GAME_CACHE["cache"]), (243, 2796))
        self.assertEqual((default.game_port, default.world), (43594, 255))
        self.assertEqual(default, self.loader.load(self.file))
        with self.assertRaises(FileExistsError):
            self.loader.create(self.file)
        self.write(self.settings(world=42))
        second = self.graph()
        self.assertEqual(GameServer.load_config(second).world, 42)
        self.assertIsNot(first.get(ServerConfigLoader), second.get(ServerConfigLoader))
        self.assertIs(GameServer.load_config(first), default)

    def test_nested_settings_preserve_typed_defaults_and_secret_redaction(self):
        self.write(self.settings(
            gameplay={"quest-requirements": {"virtual-lines": ["a", "a", "b"]},
                      "drop-rates": {"multiplier": 2}, "idle-logout": False},
            database={"postgres": {"password": "game-secret",
                                   "jdbc-url": "jdbc:postgresql://db/game?PASSWORD=url-secret&ssl=false"}},
            central={"world-key": "world-secret", "postgres": {"password": "central-secret"}}))
        with self.assertLogs("rsprox", level="INFO") as logs:
            config = GameServer.load_config(self.graph())
        self.assertEqual(config.gameplay.quest_requirements.virtual_lines, {"a", "b"})
        self.assertFalse(config.gameplay.idle_logout)
        self.assertEqual(config.gameplay.drop_rates.multiplier, 2.0)
        self.assertEqual(config.central.postgres.pool_size, 10)
        self.assertEqual(config.database.postgres.password, "game-secret")
        line = " ".join(logs.output)
        self.assertNotIn("secret", line)
        self.assertIn("PASSWORD=***&ssl=false", line)
        self.assertIn("world_key=***", line)
        self.assertIn("password=***", line)
        self.assertIn("world_key=,", repr(OpenRuneCentralGameConfig()))
        self.assertNotIn("secret", repr(PostgresDbYaml("jdbc:postgresql://user:secret@host/db")))

    def test_legacy_world_migration_requires_same_instance_and_valid_example(self):
        values = self.settings(central={"same-instance": True, "postgres": {}}, extension=9)
        self.write(values)
        example = Path("game.example.yml")
        example.write_text("world: 40")
        self.assertEqual(self.loader.load(self.file).world, 1)
        example.write_text(yaml.safe_dump(self.settings(world=255)))
        self.assertEqual(self.loader.load(self.file).world, 255)
        self.assertEqual(yaml.safe_load(self.file.read_text()), dict(values, world=255))
        self.write(self.settings(central={"same-instance": False}))
        self.assertEqual(self.loader.load(self.file).world, 1)

    def test_bad_config_fails_before_cache_consumers_or_scripts(self):
        for raw, message in (
            (self.settings(central={"same-instance": True}), "central.postgres"),
            (self.settings(revision=242), "243"),
            (self.settings(world=False), "world"),
            (self.settings(**{"world-types": "main"}), "world-types"),
            ({"world": 255}, "Missing"),
        ):
            self.write(raw)
            with (self.subTest(message=message),
                  patch("api.cache.world_entity_repository.WorldEntityRepository") as worlds,
                  patch("game_server.GameServer.load_scripts") as scripts,
                  self.assertRaisesRegex(ValueError, message)):
                GameServer(object())
            worlds.assert_not_called()
            scripts.assert_not_called()
        self.file.write_text("password: [never-log-me")
        with self.assertRaisesRegex(ValueError, "Invalid YAML") as error:
            self.loader.load(self.file)
        self.assertNotIn("never-log-me", str(error.exception))

    def test_transport_uses_world_port_unless_explicitly_overridden(self):
        self.write(self.settings())
        config = GameServer.load_config(self.graph())
        with (patch("game_server.CacheStore"), patch("game_server.GameServer") as game,
              patch("game_server.load_or_generate_rsa_key"), patch("game_server.get_modulus_hex")):
            game.return_value.server_config = config
            self.assertEqual(OsrsServer(Path(".")).port, 43595)
            self.assertEqual(OsrsServer(Path("."), port=0).port, 0)

    def test_modes_keep_served_order_without_implying_main(self):
        self.assertEqual(WorldType.supported_from([" "]), [WorldType.MAIN])
        self.assertEqual(WorldType.supported_from([" GRIDMASTER ", "twisted_league", "gridmaster"]),
                         [WorldType.GRIDMASTER, WorldType.TWISTED_LEAGUE])
        self.assertFalse(WorldType.GRIDMASTER.is_league)
        self.assertTrue(WorldType.GRIDMASTER.is_seasonal_event)
        self.assertTrue(WorldType.TWISTED_LEAGUE.is_league)
        self.assertEqual(WorldType.label_of("unknown"), "unknown")
        self.assertEqual(WorldType.label_of("Main"), "Main")
        with self.assertRaisesRegex(ValueError, "bad_mode"):
            WorldType.supported_from(["main", "bad_mode"])

    def test_scripts_construct_before_world_resolution_and_only_served_modes_start(self):
        events = []

        class All(PluginScript):
            def __init__(self):
                events.append(("constructed", type(self)))

            def startup(self, context):
                events.append(("started", type(self)))

        class Seasonal(All):
            world_types = (WorldType.GRIDMASTER, WorldType.TWISTED_LEAGUE)

        scan = SimpleNamespace(implementations=lambda base: [All, Seasonal])
        for key in ("invalid", "main", "gridmaster"):
            with self.subTest(mode=key):
                events.clear()
                self.write(self.settings(**{"world-types": [key]}))
                graph = self.graph()
                server = SimpleNamespace(server_config=GameServer.load_config(graph))
                expected = [("constructed", All), ("constructed", Seasonal)]
                if key == "invalid":
                    with self.assertRaisesRegex(ValueError, "invalid"):
                        GameServer.load_scripts(server, scan, graph)
                else:
                    GameServer.load_scripts(server, scan, graph)
                    expected.append(("started", All))
                    if key == "gridmaster":
                        expected.append(("started", Seasonal))
                self.assertEqual(events, expected)
        self.assertTrue(WorldTypeGate(()).allows(WorldType.MAIN))
        self.assertFalse(WorldTypeGate(Seasonal.world_types).allows(WorldType.MAIN))
        self.assertTrue(WorldTypeGate(Seasonal.world_types).allows(WorldType.GRIDMASTER))
