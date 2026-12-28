from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.locs.transport_connections import destination_for, load_transitions
from api.parsers.entity_defs import EntityDef
from api.player_output.dialogs import mesbox
from api.player_output.interfaces import InterfaceState
from content.generic.locs.loc_teleports import LocTeleports
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.loc_world import LocWorld
from engine.game.player_queue import delay
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from net.protocol import MoveGameClick, encode_game_click
from net.protocol_defs_r243 import ClientProt


class LocTransitionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_transitions()
        self.bus = EventBus()
        definitions = {
            36518: SimpleNamespace(ops={1: "Enter"}),
            44010: SimpleNamespace(ops={1: "Enter"}),
            2: SimpleNamespace(ops={1: "Enter"}),
            6481: SimpleNamespace(ops={1: "Enter"}),
            12743: SimpleNamespace(ops={}),
            12744: SimpleNamespace(ops={1: "Open"}),
            1814: SimpleNamespace(ops={1: "Pull"}),
        }
        self.server = SimpleNamespace(
            entity_defs=SimpleNamespace(locs=definitions, loc_pairs=SimpleNamespace(transition_pairs={})),
            dumps_loader=SimpleNamespace(varbit_names={}),
            map_loader=SimpleNamespace(loc_angles={}),
        )
        LocTeleports().startup(self.bus, self.server)

    def _click(self, loc_id, x, z, *, plane=0):
        session = SimpleNamespace(cur_x=x, cur_z=z - 1, cur_level=plane)
        with patch("content.generic.locs.loc_teleports.telejump") as move:
            self.assertTrue(self.bus.publish(
                "loc_transition_op1", loc_id, session=session, dispatcher=object(), interaction=None,
                info={"id": loc_id, "x": x, "z": z},
            ))
        return session, move

    def test_boss_levers_have_no_recorded_or_inferred_shortcut(self):
        from tests.fixtures import entity_definitions

        definitions = entity_definitions()
        for loc_id in (1816, 1817):
            self.assertNotIn(loc_id, definitions.loc_pairs.transition_pairs)
            self.assertNotIn(loc_id, self.catalog.placed_options)
            self.assertNotIn((loc_id, "pull"), self.catalog.recorded)

    def test_approach_only_applies_without_an_exact_handler(self):
        target = {"id": 36518, "x": 2182, "z": 3328, "op": 1}
        player = SimpleNamespace(cur_level=0)
        route = SimpleNamespace(destination=None)
        self.bus.publish_unbound("loc_route", session=player, target=target, route=route)
        self.assertEqual(route.destination, (2181, 3329))
        route.destination = None
        self.bus.subscribe("loc_op1", target["id"], Mock())
        self.bus.publish_unbound("loc_route", session=player, target=target, route=route)
        self.assertIsNone(route.destination)

    def test_recorded_travel_and_unmatched_door(self):
        session, move = self._click(44010, 3300, 9100)
        move.assert_called_once_with(session, 3359, 9129, 0)
        door = Mock()
        self.bus.subscribe("loc_op1_text", hash("open"), door)
        session, move = self._click(12744, 3200, 3200)
        move.assert_not_called()
        door.assert_called_once()
        self.assertIs(door.call_args.kwargs["session"], session)

    def test_recorded_portal_and_lever_landings(self):
        for name, source, destination in (
            ("portal", (6481, 3233, 2888), (3233, 9312, 0)),
            ("lever", (1814, 2561, 3311), (3154, 3924, 0)),
        ):
            with self.subTest(name=name):
                session, move = self._click(*source)
                move.assert_called_once_with(session, *destination)

    def test_tsps_landing_wins_at_the_exact_placement(self):
        session, move = self._click(2, 2622, 3392)
        move.assert_called_once_with(session, 2620, 9797, 0)
        self.assertIsNone(self.catalog.entry_for({"id": 2, "x": 2622, "z": 3392}, 1, 1))

    def test_authored_op_is_registered_without_a_dump_label(self):
        self.assertTrue(self.bus.contains("loc_transition_op1", 12743))

    def test_multiloc_route_uses_the_recorded_cache_state(self):
        self.assertTrue(self.bus.contains("loc_transition_op1", 12744))
        entry = next(row for key, row in self.catalog.placed.items() if key[0] == 12743)
        loc = {"id": 12744, "base_id": 12743, "x": entry["x"], "z": entry["y"]}
        self.assertIs(self.catalog.entry_for(loc, 1, entry["z"]), entry)
        loc["base_id"] += 2
        self.assertIsNone(self.catalog.entry_for(loc, 1, entry["z"]))

    def test_sides_use_the_tsps_nearest_approach_tile(self):
        entry = self.catalog.entry_for({"id": 51, "x": 2662, "z": 3500}, 1, 0)
        self.assertIsNotNone(entry)
        self.assertEqual(destination_for(entry, (2661, 3500, 0)), (2662, 3500, 0))
        self.assertEqual(destination_for(entry, (2662, 3500, 0)), (2661, 3500, 0))


class CaveWarningTests(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        cave = EntityDef(3650, "harmless_cave_entrance_left", {"op1": "Enter", "op2": "Toggle-warning"})
        definitions = SimpleNamespace(locs={3650: cave}, objs={}, loc_pairs=SimpleNamespace(transition_pairs={}))
        self.world = LocWorld(Mock(), {})
        self.world.loc_angles[3748, 2973, 0, 3650] = (10, 3)
        self.symbols = {"cave_horror_warning": 4331}
        server = SimpleNamespace(entity_defs=definitions, map_loader=None, packet_registry=PacketHandlerRegistry(),
                                 dumps_loader=SimpleNamespace(varbit_names=self.symbols))
        LocTeleports().startup(self.bus, server)
        PluginScan("api.player_output").start(self.bus, server)
        dispatcher = InteractionDispatcher(definitions, None)
        dispatcher.loc_world = self.world
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess({}, dispatcher, self.bus, None, Mock(), packet_registry=server.packet_registry)
        store = VarbitStore()
        store.defs = {4331: (622, 29, 29), 10670: (1021, 28, 28)}
        self.player = SimpleNamespace(
            username="player", ui=InterfaceState(), logged_in=True, incoming_packets=deque(),
            cur_x=3749, cur_z=2973, cur_level=0,
            player_info_state=Mock(active_face_entity=None), varps=PlayerVarps(store), running=False,
            target_x=-1, target_z=-1, interaction=None, writer=Mock(), packet_writer=Mock(),
        )

    def send(self, *packets):
        for prot, data in packets:
            self.player.incoming_packets.append((prot[0], data))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def open_warning(self):
        self.send(client_encoders.oploc(2, 3650, 3748, 2973))
        process_interaction(self.player, None, self.bus, 1)
        self.assertIsNone(self.player.interaction)
        self.assertTrue(self.player.ui.contains_modal(219))

    def reply(self, slot, component=1):
        return client_encoders.resume_pause_button(219 << 16 | component, slot)

    def test_yes_no_and_replay_preserve_position_and_other_bits(self):
        self.symbols.clear()
        self.player.varps.set_varp(622, 7)
        for slot, expected in ((2, 7), (1, 7 | 1 << 29), (1, 7)):
            self.open_warning()
            self.send(self.reply(slot), self.reply(1))
            self.assertFalse(self.player.ui.contains_modal(219))
            self.assertEqual(self.player.varps.get_varp(622), expected)
            self.assertEqual((self.player.cur_x, self.player.cur_z, self.player.cur_level), (3749, 2973, 0))

    def test_invalid_replies_leave_valid_options_open(self):
        self.open_warning()
        self.send(self.reply(1, 0), self.reply(0), self.reply(3))
        self.assertEqual(self.player.varps.get_varbit(4331), 0)
        self.send(self.reply(1))
        self.assertEqual(self.player.varps.get_varbit(4331), 1)

    def test_close_and_walk_cancel_before_reply(self):
        for packet in ((ClientProt.CLOSE_MODAL, b""), encode_game_click(MoveGameClick(3750, 2973, 0))):
            self.open_warning()
            self.send(packet, self.reply(1))
            self.assertFalse(self.player.ui.contains_modal(219))
            self.assertEqual(self.player.varps.get_varbit(4331), 0)

    def test_replaced_modal_cancels_choice(self):
        self.open_warning()
        mesbox(self.player, "Another message", Mock())
        self.send(self.reply(1))
        self.assertEqual(self.player.varps.get_varbit(4331), 0)

    def test_delayed_player_loses_the_choice(self):
        self.open_warning()
        delay(self.player, 1)
        self.send(self.reply(1))
        delay(self.player, 0)
        self.send(self.reply(1))
        self.assertEqual(self.player.varps.get_varbit(4331), 0)

    def test_logout_discards_queued_reply(self):
        self.open_warning()
        prot, data = self.reply(1)
        self.player.incoming_packets.append((prot[0], data))
        PlayerLogoutProcess({}, Mock()).queue_logout(self.player)
        self.inputs.process(self.player)
        self.assertFalse(self.player.incoming_packets)
        self.assertEqual(self.player.varps.get_varbit(4331), 0)

    def test_relocation_cancels_without_a_walk_packet(self):
        self.open_warning()
        self.player.cur_level = 1
        self.send(self.reply(1))
        self.assertEqual(self.player.varps.get_varbit(4331), 0)

    def test_removed_entrance_cannot_toggle(self):
        self.open_warning()
        self.world.loc_angles.clear()
        self.send(self.reply(1))
        self.assertEqual(self.player.varps.get_varbit(4331), 0)
