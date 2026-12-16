"""Exercise world-local registration through the same loader as GameServer."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from api.cheat.commands import CommandScript
from api.net.rsprot.handlers.client_cheat_handler import ClientCheatHandler
from api.script.script_event_extensions import on_command
from api.script_advanced.engine_queue_script_event_extensions import on_engine_queue
from engine.events.event_bus import EventBus
from engine.game.cheat.cheat_command_map import CheatCommandMap
from engine.game.cheat.cheat_handler import CheatHandler
from engine.game.queue.engine_queue_cache import EngineQueueCache
from engine.game.queue.engine_queue_type import EngineQueueType
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.scripts.script_context import ScriptContext
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


def graph():
    return GameServerModule.create_injector(NS(), PluginClasspathScan("api.cheat"))


class ScriptContextTests(TestCase):
    def test_command_and_alias_are_owned_by_world(self):
        first, second = graph(), graph()
        context = first.get(ScriptContext)
        self.assertIs(context.event_bus, first.get(EventBus))
        self.assertIs(context.cheat_command_map, first.get(CheatCommandMap))
        self.assertIs(context.engine_queue_cache, first.get(EngineQueueCache))
        server = NS(cheat_command_map=context.cheat_command_map)
        CommandScript().startup(context, server)
        commands = context.cheat_command_map
        self.assertIs(commands["coords"], commands["pos"])
        self.assertEqual(commands["loc"].name, "loc")
        self.assertIsNone(second.get(CheatCommandMap)["pos"])
        with patch("api.cheat.commands._msg") as msg:
            player = NS(username="probe")
            first.get(ClientCheatHandler).handle(player, NS(command="COMMANDS coords"))
            self.assertIn("::pos", msg.call_args_list[0].args[1])
        with self.assertRaises(ValueError):
            on_command(context, CheatHandler("duplicate", Mock(), self, "other", aliases=("coords",)))
        self.assertIsNone(commands["other"])

    def test_label_default_and_owner_cleanup(self):
        first, second = graph(), graph()
        context = first.get(ScriptContext)
        cache = context.engine_queue_cache
        kind = EngineQueueType.Area
        labelled = lambda **kw: None
        on_engine_queue(context, kind, labelled, label=0)
        on_engine_queue(context, kind, labelled)
        queue = NS(type=kind.value, label=0)
        self.assertTrue(cache.has_label_script(queue))
        self.assertTrue(cache.has_default_script(queue))
        self.assertFalse(cache.has_script(kind, 1))
        self.assertFalse(second.get(EngineQueueCache).has_label_script(queue))
        self.assertFalse(second.get(EngineQueueCache).has_default_script(queue))
        with self.assertRaises(ValueError):
            on_engine_queue(context, kind, labelled, label=0)
        import sys
        self.assertEqual(cache.remove_by_loader(sys.modules[__name__]), 2)
        self.assertFalse(cache.has_script(kind))

    def test_constructor_failure_prevents_all_startups(self):
        started = []

        class First(PluginScript):
            def startup(self, context):
                started.append(context)

        class Broken(First):
            def __init__(self, missing: bytes):
                pass

        scan = NS(implementations=lambda base: (First, Broken))
        with self.assertRaises(LookupError):
            PluginScriptLoader.start(scan, graph(), NS())
        self.assertEqual(started, [])

    def test_context_and_constructor_use_same_bindings(self):
        class Probe(PluginScript):
            def __init__(self, commands: CheatCommandMap):
                self.commands = commands

            def startup(self, context):
                on_command(context, CheatHandler("probe", lambda c: seen.append(c.args), self, "probe"))
                assert self.commands["probe"] is context.cheat_command_map["probe"]

        seen = []
        injector = graph()
        scan = NS(implementations=lambda base: (Probe,))
        PluginScriptLoader.start(scan, injector, NS())
        injector.get(ClientCheatHandler).handle(NS(username="player"), NS(command='probe "Two Words"'))
        self.assertEqual(seen, [["Two Words"]])
