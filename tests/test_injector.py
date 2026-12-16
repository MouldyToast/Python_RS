"""OpenRune ExtendedModule scopes and lazy dependencies at script construction."""
from collections.abc import Set
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from threading import Event
from types import SimpleNamespace
from typing import Annotated
from unittest import TestCase

from api.random.core_random import CoreRandom
from api.random.game_random import GameRandom
from engine.events.event_bus import EventBus
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList
from engine.module.injector import Injector, Provider, inject, singleton
from engine.plugin.module.plugin_module import PluginModule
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

    def test_discovered_scripts_honor_their_binding_and_world_scope(self):
        @singleton
        class Shared(PluginScript):
            def startup(self, context):
                pass

        class Ordinary(Shared):
            pass

        scan = SimpleNamespace(implementations=lambda base: (Shared, Ordinary))
        first, second = Injector(), Injector()
        shared, ordinary = PluginScriptLoader.load(scan, first, PluginScript)
        self.assertIs(shared, first.get(Shared))
        self.assertIsNot(shared, second.get(Shared))
        self.assertIsNot(ordinary, first.get(Ordinary))
        second.bind_instance(Ordinary, ordinary)
        self.assertIs(PluginScriptLoader.load(scan, second, PluginScript)[1], ordinary)

    def test_invalid_constructor_signatures_fail_during_validation(self):
        def missing(dep):
            pass

        def positional(dep: bytes, /):
            pass

        for factory in (missing, positional):
            graph = Injector()
            graph.bind(str, factory)
            with self.assertRaisesRegex(TypeError, "dep"):
                graph.validate()


class SetBindingTests(TestCase):
    def test_empty_set_and_binding_conflicts(self):
        class Service:
            pass

        graph = Injector()
        graph.new_set_binding(Service)
        graph.new_set_binding(Service)
        self.assertEqual(graph.get(Set[Service]), set())
        with self.assertRaises(LookupError):
            graph.get(list[Service])
        with self.assertRaisesRegex(ValueError, "Already resolved"):
            graph.add_set_binding(Service, Service)
        with self.assertRaisesRegex(ValueError, "Duplicate binding"):
            graph.bind_instance(Set[Service], frozenset())
        other = Injector()
        other.bind_instance(Set[Service], frozenset())
        with self.assertRaisesRegex(ValueError, "Duplicate binding"):
            other.new_set_binding(Service)

    def test_each_contribution_has_its_own_scope_and_insertion_order(self):
        class Service:
            pass

        class Listener:
            pass

        class First(Service, Listener):
            pass

        @singleton
        class Second(Service, Listener):
            pass

        previous = None
        for _ in range(2):
            graph = Injector()
            for base in (Service, Listener):
                graph.add_set_binding(base, Second)
                graph.add_set_binding(base, First)
            services = graph.get(Set[Service])
            self.assertIsInstance(services, Set)
            self.assertFalse(hasattr(services, "add"))
            self.assertFalse(hasattr(services, "remove"))
            self.assertEqual(list(map(type, services)), [Second, First])
            scoped, plain = services
            listener, other = graph.get(Set[Listener])
            self.assertIs(listener, scoped)
            self.assertIs(graph.get(Second), scoped)
            self.assertIsNot(other, plain)
            self.assertIsNot(graph.get(First), plain)
            self.assertIsNot(previous, scoped)
            previous = scoped
            again = graph.get(Provider[Set[Service]]).get()
            self.assertEqual(tuple(services), tuple(again))

    def test_mixed_set_scopes_in_qualified_singleton_providers(self):
        class Handler:
            pass

        class Transient(Handler):
            pass

        class Hook(Handler):
            pass

        @singleton
        class Shared(Handler):
            pass

        class HookProvider:
            def __init__(self, handlers: Set[Handler]):
                self.handlers = handlers

            def get(self):
                return tuple(self.handlers)

        @inject
        class FirstProvider(HookProvider):
            pass

        @inject
        class SecondProvider(HookProvider):
            pass

        first_key = Annotated[tuple, "first"]
        second_key = Annotated[tuple, "second"]

        class Hooks(PluginModule):
            def bind(self, bindings):
                bindings.add_set_binding(Handler, Transient, singleton=False)
                bindings.add_set_binding(Handler, Hook)
                bindings.add_set_binding(Handler, Shared, singleton=False)
                bindings.bind_provider(first_key, FirstProvider)
                bindings.bind_provider(second_key, SecondProvider)

        scan = SimpleNamespace(implementations=lambda base: [Hooks])
        previous = None
        for _ in range(2):
            graph = GameServerModule.create_injector(None, scan)
            first = graph.get(first_key)
            second = graph.get(second_key)
            self.assertIs(first, graph.get(first_key))
            self.assertIs(second, graph.get(second_key))
            self.assertEqual(list(map(type, first)), [Transient, Hook, Shared])
            self.assertIsNot(first[0], second[0])
            self.assertIs(first[1], second[1])
            self.assertIsNot(first[1], graph.get(Hook))
            self.assertIs(first[2], second[2])
            self.assertIs(first[2], graph.get(Shared))
            lazy = graph.get(Provider[Set[Handler]])
            self.assertIsNot(next(iter(lazy.get())), next(iter(lazy.get())))
            with self.assertRaisesRegex(ValueError, "Already resolved"):
                graph.add_set_binding(Handler, Handler, singleton=False)
            if previous:
                for old, new in zip(previous, first):
                    self.assertIsNot(old, new)
            previous = first

    def test_duplicate_types_and_equal_or_null_results_fail(self):
        class Service:
            pass

        class First(Service):
            pass

        class Second(Service):
            pass

        for value in (First(), None):
            graph = Injector()
            graph.add_set_binding(Service, First)
            with self.assertRaisesRegex(ValueError, "Duplicate contribution"):
                graph.add_set_binding(Service, First)
            graph.add_set_binding(Service, Second)
            graph.bind_instance(First, value)
            graph.bind_instance(Second, value)
            with self.assertRaisesRegex(ValueError, "duplicate contribution"):
                graph.get(Set[Service])

    def test_provider_checks_transitive_bindings_without_constructing_a_member(self):
        seen = []

        class Service:
            pass

        class Member(Service):
            def __init__(self, value: bytes):
                seen.append(value)

        class Probe(PluginScript):
            def __init__(self, services: Provider[Set[Service]]):
                self.services = services

            def startup(self, context):
                seen.append(self.services)

        graph = GameServerModule.create_injector(None, PluginClasspathScan("api.cheat"))
        graph.add_set_binding(Service, Member)
        scan = SimpleNamespace(implementations=lambda base: [Probe])
        with self.assertRaisesRegex(LookupError, "bytes"):
            PluginScriptLoader.start(scan, graph, None)
        self.assertFalse(seen)
        graph.bind_instance(bytes, b"ready")
        PluginScriptLoader.start(scan, graph, None)
        self.assertEqual(len(seen), 1)
        seen[0].get()
        seen[0].get()
        self.assertEqual(seen[1:], [b"ready"])

    def test_direct_cycle_fails_even_for_lazily_requested_set(self):
        class Service:
            pass

        class Member(Service):
            def __init__(self, peers: Set[Service]):
                pass

        graph = Injector()
        graph.add_set_binding(Service, Member)
        for key in (Set[Service], Provider[Set[Service]]):
            with self.assertRaisesRegex(ValueError, "Circular binding"):
                graph.get(key)

    def test_discovered_unrequested_contribution_fails_at_injector_creation(self):
        calls = []

        class Service:
            pass

        class Member(Service):
            def __init__(self, missing: bytes):
                calls.append(missing)

        class Services(PluginModule):
            def bind(self, bindings):
                bindings.add_set_binding(Service, Member)

        scan = SimpleNamespace(implementations=lambda base: [Services])
        with self.assertRaisesRegex(LookupError, "bytes"):
            GameServerModule.create_injector(None, scan)
        self.assertFalse(calls)

    def test_simultaneous_service_threads_share_one_lazy_contribution(self):
        entered, requested, release = Event(), Event(), Event()

        class Service:
            pass

        class Member(Service):
            def __init__(self):
                entered.set()
                if not release.wait(2):
                    raise TimeoutError

        graph = Injector()
        graph.add_set_binding(Service, Member)
        services = graph.get(Provider[Set[Service]])

        def request_again():
            requested.set()
            return services.get()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(services.get)
            self.assertTrue(entered.wait(2))
            second = executor.submit(request_again)
            self.assertTrue(requested.wait(2))
            release.set()
            self.assertIs(next(iter(first.result())), next(iter(second.result())))

    def test_lazy_edge_cannot_mask_a_direct_cycle_between_the_same_services(self):
        @inject
        class Child:
            def __init__(self, root: bytes):
                pass

        def root(deferred: Provider[Child], child: Child):
            return b""

        graph = Injector()
        graph.bind(bytes, root)
        with self.assertRaisesRegex(ValueError, "Circular binding"):
            graph.validate()
        with self.assertRaisesRegex(ValueError, "Circular binding"):
            graph.get(Provider[bytes])
