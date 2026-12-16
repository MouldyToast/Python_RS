"""Exercise inventory overlays through the same module and scan as GameServer."""
import unittest
from types import SimpleNamespace
from api.player.player import Player
from unittest.mock import Mock, patch

from api.inv_plugin.worn_op_script import WornOpScript
from api.player.interact.held_interactions import HeldInteractions
from api.player.interact.worn_interactions import WornInteractions
from engine.events.event_bus import EventBus
from engine.game.entity.pathing_entity import delay
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class InventoryScriptsTest(unittest.TestCase):
    def setUp(self):
        self.scan = PluginClasspathScan("api.inv_plugin")
        self.close = self.enterContext(patch("api.player_output.ui_api.if_close"))
        self.resend = self.enterContext(patch("api.player_output.output._send_inv"))
        self.player = Player(
            username="test", invs={93: [(1323, 1), None]}, worn=[None] * 3 + [(1323, 1)],
            varps=Mock(flush_changed=lambda: ()), interaction=object(),
        )
        self.player.follow_target = object()
        self.world = self.make_world()
        self.bus = self.world.get(EventBus)
        self.inputs = PlayerInputProcess(MapClock(), None, None, self.bus, None, None)

    def make_world(self):
        definitions = SimpleNamespace(enums={2775: {"values": {3: "weapon"}}},
                                      component_ids={"weapon": (387, 18)})
        combat = SimpleNamespace(equip_ctx=object(), equipment=Mock())
        server = SimpleNamespace(dumps_loader=definitions, combat_system=combat)
        world = GameServerModule.create_injector(server, self.scan)
        self.assertEqual(PluginScriptLoader.start(self.scan, world, None), 2)
        return world

    def test_each_world_dispatches_to_its_own_item_handlers(self):
        other = self.make_world()
        for service in (HeldInteractions, WornInteractions):
            self.assertIsNot(self.world.get(service), other.get(service))
        handler, foreign = Mock(), Mock()
        self.bus.subscribe_keyed("held_op2", 1323, handler)
        other.get(EventBus).subscribe_keyed("held_op2", 1323, foreign)
        self.inputs._handle_if_button(self.player, 149, 0, 3, 0)
        handler.assert_called_once_with(session=self.player, slot=0, obj_id=1323, op=2)
        foreign.assert_not_called()
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(self.player.follow_target)
        self.close.assert_called_once_with(self.player, self.bus)
        self.world.get(HeldInteractions).equipment.iops.assert_not_called()

    def test_delayed_actions_resend_both_inventories_without_mutation(self):
        delay(self.player, 2)
        handler = Mock()
        self.bus.subscribe_keyed("held_op1", 1323, handler)
        self.bus.subscribe_keyed("worn_op1", 1323, handler)
        self.inputs._handle_if_button(self.player, 149, 0, 2, 0)
        self.inputs._handle_if_button(self.player, 387, 18, 1)
        self.inputs._handle_if_buttond(self.player, dict(
            sel_interface=149, sel_component=0, sel_sub=0, sel_obj=1323,
            tgt_interface=149, tgt_component=0, tgt_sub=1, tgt_obj=-1))
        handler.assert_not_called()
        self.assertEqual([c.args[1] for c in self.resend.call_args_list], [93, 94, 93])
        self.assertEqual(self.player.invs[93], [(1323, 1), None])

    def test_examine_does_not_interrupt_actions(self):
        with patch.object(HeldInteractions, "examine") as held, patch.object(WornInteractions, "examine") as worn:
            self.inputs._handle_if_button(self.player, 149, 0, 10, 0)
            self.inputs._handle_if_button(self.player, 387, 18, 10)
            held.assert_called_once_with(self.player, self.player.invs[93], 0)
            worn.assert_called_once_with(self.player, self.player.worn, 3)
        self.close.assert_not_called()
        self.assertIsNotNone(self.player.interaction)

    def test_worn_submenu_uses_live_slot_and_zero_based_index(self):
        handler = Mock()
        self.bus.subscribe_keyed("worn_subop", 1323, handler)
        info = dict(interface_id=387, component_id=18, sub=-1, obj=1323, op=2, subop=0)
        self.inputs._handle_if_subop(self.player, dict(info, obj=995))
        self.resend.assert_called_once_with(self.player, 94, self.player.worn)
        handler.assert_not_called()
        self.close.assert_not_called()
        self.inputs._handle_if_subop(self.player, info)
        handler.assert_called_once_with(session=self.player, wearpos=3, obj_id=1323, op=2, subop=0)

    def test_invalid_equipment_mappings_fail_before_registration(self):
        script = self.world.construct(WornOpScript)
        for values in ({}, {14: "weapon"}, {3: "unknown"}, {1: "weapon", 3: "weapon"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                script.definitions.enums[2775]["values"] = values
                script.mapped_components()
