from types import SimpleNamespace
from typing import Annotated
from unittest import TestCase
from unittest.mock import patch

from api.core.core_module import CoreModule
from api.random.core_random import CoreRandom
from api.random.default_game_random import DefaultGameRandom
from api.random.game_random import GameRandom
from engine.map.coord_grid import CoordGrid
from engine.module.injector import Injector
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.plugin_script import PluginScript
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class GameRandomTests(TestCase):
    def test_world_providers_are_distinct_singletons_even_with_same_seed(self):
        scan = PluginClasspathScan("api.cheat")
        with patch("api.random.random_module.time_ns", return_value=1234567890):
            a, b = [GameServerModule.create_injector(None, scan) for _ in range(2)]
            streams = [world.get(key) for world in (a, b)
                       for key in (GameRandom, Annotated[GameRandom, CoreRandom])]
        self.assertEqual(len(set(streams)), 4)
        self.assertIs(a.get(GameRandom), streams[0])
        self.assertIs(a.get(Annotated[GameRandom, CoreRandom]), streams[1])
        expected = DefaultGameRandom(1234)
        draws = [expected.of(4096) for _ in range(12)]
        for stream in streams:
            self.assertEqual([stream.of(4096) for _ in draws], draws)
        with self.assertRaises(ValueError):
            CoreModule.bind(a)

    def test_qualified_script_input_cannot_fall_back_to_gameplay(self):
        started = []

        class First(PluginScript):
            def startup(self, context):
                started.append("first")

        class Probe(PluginScript):
            def __init__(self, game: GameRandom, core: Annotated[GameRandom, CoreRandom]):
                self.game, self.core = game, core

            def startup(self, context):
                started.append((self.game, self.core))

        scan = SimpleNamespace(implementations=lambda base: (First, Probe))
        missing = Injector()
        missing.bind_instance(GameRandom, DefaultGameRandom(1))
        with self.assertRaisesRegex(LookupError, "CoreRandom"):
            PluginScriptLoader.start(scan, missing, None)
        self.assertEqual(started, [])
        world = GameServerModule.create_injector(None, PluginClasspathScan("api.cheat"))
        PluginScriptLoader.start(scan, world, None)
        self.assertEqual(started, ["first", (world.get(GameRandom),
                                             world.get(Annotated[GameRandom, CoreRandom]))])

    def test_integer_bounds_and_collections(self):
        random = DefaultGameRandom(243)
        self.assertEqual({random.of(-1, 1) for _ in range(50)}, {-1, 0, 1})
        self.assertEqual({random.of(range(100, 151)) for _ in range(1000)}, set(range(100, 151)))
        self.assertTrue(random.random_boolean(1))
        self.assertTrue(0 <= random.random_double() < 1)
        self.assertIsNone(random.pick_or_null([]))
        self.assertEqual(random.pick({42}), 42)
        self.assertEqual({random.pick(*range(5)) for _ in range(100)}, set(range(4)))
        self.assertEqual({random.pick(range(5)) for _ in range(100)}, set(range(5)))
        with self.assertRaises(IndexError):
            random.pick([])
        for args in ((0,), (-1,), (2, 1), (range(0),)):
            with self.assertRaises(ValueError):
                random.of(*args)

    def test_packed_grid_translation_rolls_both_axes_and_preserves_level(self):
        centre = CoordGrid.from_coords(3200, 3210, 3)
        self.assertEqual(centre.packed, 3 << 28 | 3200 << 14 | 3210)
        random = DefaultGameRandom(2796)
        self.assertEqual(random.of(centre, 0), centre)
        self.assertEqual({random.of(centre, 1) for _ in range(200)},
                         {centre.translate(x, z) for x in (-1, 0, 1) for z in (-1, 0, 1)})
        for offset in ((-1, 0), (0, 16384), (0, 0, 4)):
            with self.assertRaises(ValueError):
                CoordGrid.ZERO.translate(*offset)
