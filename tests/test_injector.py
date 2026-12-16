"""OpenRune ExtendedModule scopes and lazy dependencies at script construction."""
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Annotated
from unittest import TestCase

from api.random.core_random import CoreRandom
from api.random.game_random import GameRandom
from engine.events.event_bus import EventBus
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList
from engine.module.injector import Injector, Provider
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.plugin_script import PluginScript
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class ProviderTests(TestCase):
    def test_singleton_provider_can_supply_unscoped_results(self):
        class Config:
            pass

        class ConfigProvider(Provider[Config]):
            calls = 0

            def get(self):
                self.calls += 1
                return Config()

        @dataclass
        class Client:
            config: Provider[Config]

        graph = Injector()
        graph.bind(ConfigProvider, ConfigProvider)
        graph.bind_provider(Config, ConfigProvider, singleton=False)
        client = graph.construct(Client)
        source = graph.get(ConfigProvider)
        self.assertEqual(source.calls, 0)
        self.assertIsNot(client.config.get(), graph.get(Config))
        self.assertEqual(source.calls, 2)

    def test_linked_base_and_implementation_share_a_world_singleton_in_either_order(self):
        class Database:
            pass

        class GameDatabase(Database):
            pass

        worlds = Injector(), Injector()
        for graph, key in zip(worlds, (Database, GameDatabase)):
            graph.bind_base_and_impl(Database, GameDatabase)
            first = graph.get(key)
            self.assertIs(graph.get(Provider[Database]).get(), first)
            self.assertIs(graph.get(GameDatabase), first)
            with self.assertRaises(ValueError):
                graph.bind(Database, GameDatabase)
        self.assertIsNot(worlds[0].get(Database), worlds[1].get(Database))

    def test_deferred_cycle_can_resolve_after_construction(self):
        class Consumer:
            def __init__(self, service):
                self.service = service

        def consumer(service: Provider[bytes]):
            return Consumer(service)

        def service(owner: Consumer):
            self.assertIs(owner, graph.get(Consumer))
            return b"ready"

        graph = Injector()
        graph.bind(Consumer, consumer)
        graph.bind(bytes, service)
        self.assertEqual(graph.get(Consumer).service.get(), b"ready")
        broken = Injector()
        broken.bind(Consumer, lambda: broken.get(Provider[Consumer]).get())
        with self.assertRaisesRegex(ValueError, "Circular binding"):
            broken.get(Consumer)
        broken.bind(str, lambda: "unrelated")
        self.assertEqual(broken.get(str), "unrelated")

    def test_invalid_lazy_dependency_prevents_any_script_startup(self):
        started = []

        class First(PluginScript):
            def startup(self, context):
                started.append(self)

        class Second(First):
            def __init__(self, factory: Provider[bytes]):
                self.factory = factory

        scan = SimpleNamespace(implementations=lambda base: (First, Second))
        graph = Injector()

        def data(config: str):
            return config.encode()

        def config(value: bytes):
            return value.decode()

        graph.bind(bytes, data)
        with self.assertRaisesRegex(LookupError, "str"):
            PluginScriptLoader.start(scan, graph, None)
        graph.bind(str, config)
        with self.assertRaisesRegex(ValueError, "Circular binding"):
            PluginScriptLoader.start(scan, graph, None)
        self.assertEqual(started, [])

    def test_script_providers_retain_qualifiers_and_world_ownership(self):
        seen = []

        class Probe(PluginScript):
            def __init__(self, bus: Provider[EventBus],
                         core: Annotated[Provider[GameRandom], CoreRandom],
                         players: Provider[ShuffledPlayerList]):
                self.bus, self.core, self.players = bus, core, players

            def startup(self, context):
                seen.append((context.event_bus, self.bus.get(), self.core.get(), self.players.get()))

        for _ in range(2):
            graph = GameServerModule.create_injector(None, PluginClasspathScan("api.cheat"))
            PluginScriptLoader.start(SimpleNamespace(implementations=lambda base: (Probe,)), graph, None)
            bus, lazy_bus, core, players = seen[-1]
            self.assertIs(bus, lazy_bus)
            self.assertIs(core, graph.get(Provider[Annotated[GameRandom, CoreRandom]]).get())
            self.assertIsNot(core, graph.get(GameRandom))
            graph.get(PlayerList)[1] = "guest"
            self.assertEqual(list(players), ["guest"])
        for a, b in zip(*seen):
            self.assertIsNot(a, b)
