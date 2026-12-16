from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from engine.game.entity.controller_list import ControllerList
from engine.game.entity.entity_list import EntityList
from engine.game.entity.npc_list import NpcList
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.plugin.scripts.plugin_script import PluginScript
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class EntityListTests(TestCase):
    def test_allocation_wraps_only_on_assignment_and_skips_padding(self):
        slots = EntityList(4, slot_padding=1)
        self.assertEqual(slots.next_free_slot(), 1)
        self.assertEqual(slots.next_free_slot(), 1)
        slots[1] = "first"
        slots[3] = "last"
        self.assertEqual(slots.next_free_slot(), 2)
        slots[2] = "second"
        self.assertIsNone(slots.next_free_slot())
        self.assertIsNone(slots.reserve_highest_free())
        slots.remove(1)
        self.assertEqual(slots.next_free_slot(), 1)
        self.assertEqual(list(slots), ["second", "last"])
        unpadded = EntityList(3, initial_last_slot_used=2)
        self.assertEqual(unpadded.next_free_slot(), 0)

    def test_reserving_neither_assigns_nor_releases_on_removal(self):
        slots = EntityList(4)
        slots[2] = object()
        self.assertEqual(slots.reserve_highest_free(), 3)
        self.assertEqual(slots.reserve_highest_free(), 1)
        self.assertEqual(slots.next_free_slot(), 0)
        self.assertEqual(slots.reserve_highest_free(), 0)
        self.assertIsNone(slots.next_free_slot())
        slots.remove(3)
        self.assertTrue(slots.is_reserved(3))
        with self.assertRaises(ValueError):
            slots[3] = object()
        slots.unreserve(3)
        self.assertEqual(slots.next_free_slot(), 3)
        with self.assertRaises(KeyError):
            slots.get_value(3)
        for invalid in (-1, 4):
            self.assertIsNone(slots[invalid])
            self.assertFalse(slots.is_reserved(invalid))
            for operation in (slots.remove, slots.get_value, slots.unreserve):
                with self.assertRaises(IndexError):
                    operation(invalid)
            with self.assertRaises(IndexError):
                slots[invalid] = object()

    def test_script_sees_its_world_lists_and_live_shuffled_view(self):
        seen = []

        class Probe(PluginScript):
            def __init__(self, players: PlayerList, shuffled: ShuffledPlayerList,
                         npcs: NpcList, controllers: ControllerList):
                self.services = players, shuffled, npcs, controllers

            def startup(self, context):
                seen.append(self.services)

        for _ in range(2):
            world = GameServerModule.create_injector(None, PluginClasspathScan("api.cheat"))
            PluginScriptLoader.start(SimpleNamespace(implementations=lambda base: [Probe]), world, None)
            for service in seen[-1]:
                self.assertIs(world.get(type(service)), service)
        for first, second in zip(*seen, strict=True):
            self.assertIsNot(first, second)

        players, shuffled, npcs, controllers = seen[0]
        self.assertEqual((players.capacity, players.slot_padding), (2047, 1))
        self.assertEqual((npcs.capacity, controllers.capacity), (32767, 32767))
        self.assertEqual((npcs.slot_padding, controllers.slot_padding), (0, 0))
        players[1], players[4] = "A", "B"
        self.assertEqual(list(shuffled), ["A", "B"])
        with patch("engine.game.entity.util.shuffled_player_list.shuffle", list.reverse):
            shuffled.shuffle()
        ordered = iter(players)
        reversed_slots = iter(shuffled)
        self.assertEqual(next(ordered), "A")
        self.assertEqual(next(reversed_slots), "B")
        players.remove(1)
        players[2], players[4] = "C", "D"
        self.assertEqual(list(ordered), ["C", "D"])
        self.assertEqual(list(reversed_slots), ["C"])
        self.assertEqual(players.get_value(4), "D")
        self.assertEqual(list(seen[1][1]), [])
