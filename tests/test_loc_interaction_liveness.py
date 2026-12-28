from functools import partial
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.instances.instance_region import INSTANCE_AREA_MIN_X
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.game.movement import set_route
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.map.map_loader import GameMapLoader
from engine.process.player_route_request_process import PlayerRouteRequestProcess
from engine.routefinder.collision_map import CollisionFlagMap
from net import client_encoders
from net.protocol_defs_r243 import ClientProt


class LocInteractionLivenessTest(unittest.TestCase):
    def setUp(self):
        self.x, self.z, self.level = 3201, 3200, 0
        self.world = LocWorld(Mock(), {})
        self.dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        self.dispatcher.loc_world = self.world
        self.dispatcher.bus = Mock()
        self.session = SimpleNamespace(
            username="observer", cur_x=3200, cur_z=3200, cur_level=0,
            ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
            prev_x=3200, prev_z=3200, player_info_state=Mock(active_face_entity=None),
            varps=Mock(),
        )

    def start_walk(self, *, use=False, variant=42, exact=False):
        self.x = 3207
        player = self.session
        player.cur_x = player.prev_x = 3204
        player.running = False
        player.logged_in = True
        player.varps.flush_changed.return_value = []
        collision = player._collision_ref = CollisionFlagMap()
        collision.set(3204, self.z, 0, 0)
        self.loader = SimpleNamespace(collision=collision)
        self.loader.find_path = partial(GameMapLoader.find_path, self.loader)
        self.world.loc_angles[self.x, self.z, 0, 42] = (10, 0)
        bus = self.dispatcher.bus = EventBus()
        self.handler = Mock()
        bus.subscribe("loc_u" if use else "loc_op1", variant, self.handler)
        if exact:
            def override(route, **kwargs):
                route.destination = (3204, 3203)
            bus.subscribe_unbound("loc_route", override)
        if use:
            player.invs = {93: [(946, 1), None]}
            packet, payload = client_encoders.oploct(149 << 16, 0, 946, 42, self.x, self.z)
        else:
            packet, payload = client_encoders.oploc(1, 42, self.x, self.z)
        self.assertTrue(self.dispatcher.handle(player, packet[0], payload))
        self.assertIsNotNone(player.interaction)
        PlayerRouteRequestProcess(self.loader, Mock()).process([player])
        self.assertTrue(player._route)
        self.reset_flag = self.enterContext(patch("api.player_output.output.clear_map_flag"))
        return player

    def replace_loc(self):
        self.world._changes[self.x, self.z, 0, 2] = {"id": 45, "shape": 10, "angle": 0}

    def assert_stopped(self, x):
        player = self.session
        process_interaction(player, self.loader, self.dispatcher.bus, 1)
        self.assertIsNone(player.interaction)
        self.assertEqual((player.cur_x, player.cur_z), (x, self.z))
        self.assertEqual((player.target_x, player.target_z), (-1, -1))
        self.assertIsNone(player._route)
        self.reset_flag.assert_called_once_with(player)
        self.handler.assert_not_called()

    def test_replaced_loc_stops_resolved_walk_before_first_step(self):
        self.start_walk()
        self.replace_loc()
        self.assert_stopped(3204)

    def test_replacement_during_item_approach_discards_remaining_steps(self):
        player = self.start_walk(use=True)
        player.player_info_state.set_walk.side_effect = lambda dx, dz: self.replace_loc()
        self.assert_stopped(3205)

    def test_changed_source_slot_stops_item_approach(self):
        player = self.start_walk(use=True)
        player.invs[93].reverse()
        self.assert_stopped(3204)

    def test_changed_variant_cancels_custom_destination(self):
        self.dispatcher._multiloc_table[42] = ("varbit", 1, {0: 43, 1: 44}, None)
        self.session.varps.get_varbit.return_value = 0
        player = self.start_walk(variant=43, exact=True)
        self.assertEqual((player.target_x, player.target_z), (3204, 3203))
        player.varps.get_varbit.return_value = 1
        self.assert_stopped(3204)

    def test_replacement_preserves_new_walk_even_to_same_tile(self):
        player = self.start_walk()
        set_route(player, self.x, self.z, shape=10)
        self.replace_loc()
        process_interaction(player, self.loader, self.dispatcher.bus, 1)
        self.assertIsNone(player.interaction)
        self.assertEqual((player.cur_x, player.target_x), (3205, 3207))
        self.reset_flag.assert_not_called()
        self.handler.assert_not_called()

    def queue_loc(self, loc_id):
        info = {"id": loc_id, "x": self.x, "z": self.z, "subop": 0}
        with patch("engine.interact.interaction_dispatcher.walk_to"):
            self.dispatcher._handle_locobj(self.session, "loc", 1, info)
        self.assertIsNotNone(self.session.interaction)

    def process(self, movement=None):
        with patch("engine.interact.interaction_processor.process_movement",
                   side_effect=movement):
            process_interaction(self.session, None, self.dispatcher.bus, 1)
        self.assertIsNone(self.session.interaction)

    def test_identical_replacement_during_approach_cancels_the_original_click(self):
        self.start_walk()
        self.world.loc_add(self.x, self.z, self.level, 42, 10, 0)
        self.assert_stopped(3204)

    def test_identical_dynamic_replacement_during_movement_cancels_dispatch(self):
        key = (self.x, self.z, self.level, 2)
        self.world._changes[key] = {"id": 42, "shape": 10, "angle": 0}
        self.queue_loc(42)
        self.process(lambda *_: self.world.loc_add(self.x, self.z, self.level, 42, 10, 0))
        self.dispatcher.bus.publish.assert_not_called()

    def test_unindexed_loc_cannot_follow_player_to_another_floor(self):
        self.queue_loc(42)
        self.session.cur_level += 1
        self.process()
        self.dispatcher.bus.publish.assert_not_called()

    def test_replaced_static_loc_cancels_before_dispatch(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.queue_loc(42)
        self.world._changes[self.x, self.z, self.level, 2] = {
            "id": 43, "shape": 10, "angle": 0,
        }

        self.process()
        self.dispatcher.bus.publish.assert_not_called()

    def queue_use(self, component=149 << 16):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.session.invs = {93: [(946, 1), None]}
        (opcode, _), payload = client_encoders.oploct(component, 0, 946, 42, self.x, self.z)
        with patch("engine.interact.interaction_dispatcher.walk_to"):
            self.assertTrue(self.dispatcher.handle(self.session, opcode, payload))
        self.assertIsNotNone(self.session.interaction)

    def test_unhandled_use_replies_only_at_valid_arrival_without_registering(self):
        bus = self.dispatcher.bus = EventBus()
        message = self.dispatcher.send_message = Mock()
        self.queue_use()
        message.assert_not_called()
        self.process(lambda player, loader: player.invs[93].reverse())
        message.assert_not_called()
        self.queue_use()
        self.process()
        message.assert_called_once_with(self.session, "Nothing interesting happens.")
        self.assertEqual(bus.stats(), (0, 0))

    def test_other_components_cannot_invoke_inventory_handlers(self):
        bus = self.dispatcher.bus = EventBus()
        handler = Mock()
        bus.subscribe("loc_u", 42, handler)
        bus.subscribe("loc_u_obj", 946, handler)
        self.queue_use(218 << 16)
        self.process()
        handler.assert_not_called()

    def test_v2_requires_the_selected_slot_at_click_and_arrival(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.session.invs = {93: [None, (946, 1)]}
        self.session.interaction = None
        # Inventory slot 0, knife on loc 42 at (3201, 3200).
        payload = bytes.fromhex("b203810c0c00aa0000000095000080")
        opcode = ClientProt.OPLOCT_V2[0]
        with patch("engine.interact.interaction_dispatcher.walk_to") as walk:
            self.dispatcher.handle(self.session, opcode, payload)
            walk.assert_not_called()
            self.assertIsNone(self.session.interaction)
            self.session.invs[93].reverse()
            self.dispatcher.handle(self.session, opcode, payload)
            self.assertIsNotNone(self.session.interaction)
        self.session.invs[93].reverse()
        self.process()
        self.dispatcher.bus.publish.assert_not_called()

    def test_dynamic_loc_removed_during_movement_cancels_late_dispatch(self):
        key = (self.x, self.z, self.level, 2)
        self.world._changes[key] = {"id": 42, "shape": 10, "angle": 0}
        self.queue_loc(42)

        self.process(lambda session, loader: self.world._changes.pop(key))
        self.dispatcher.bus.publish.assert_not_called()

    def test_multiloc_dispatch_uses_the_visible_variant_of_the_live_base(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.dispatcher._multiloc_table[42] = ("varbit", 1, {0: 43, 1: 44}, None)
        self.session.varps.get_varbit.return_value = 0
        self.queue_loc(42)

        self.process()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_op1", 43))

        self.dispatcher.bus.publish.reset_mock()
        self.queue_loc(42)
        self.session.varps.get_varbit.return_value = 1
        self.process()
        self.dispatcher.bus.publish.assert_not_called()

    def test_directly_placed_variant_uses_its_own_placement(self):
        self.dispatcher._multiloc_table[42] = ("varbit", 1, {0: 43, 1: 44}, None)
        self.session.varps.get_varbit.return_value = 1
        self.world._changes[self.x, self.z, self.level, 2] = {
            "id": 43, "shape": 10, "angle": 0,
        }
        self.queue_loc(43)

        self.process()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_op1", 43))

    def test_shared_variant_uses_placed_parent_not_last_mapping(self):
        self.dispatcher._multiloc_table.update({
            42: ("varbit", 1, {0: 43, 1: 44}, None),
            45: ("varbit", 1, {0: 43, 1: 44}, None),
        })
        self.session.varps.get_varbit.return_value = 0
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.queue_loc(43)
        self.process()
        self.assertEqual(self.dispatcher.bus.publish.call_args.kwargs["info"]["base_id"], 42)

    def test_shared_variant_without_matching_placement_is_refused(self):
        self.dispatcher._multiloc_table.update({
            42: ("varbit", 1, {0: 43, 1: 44}, None),
            45: ("varbit", 1, {0: 43, 1: 44}, None),
        })
        self.session.interaction = None
        self.session.varps.get_varbit.return_value = 1
        for placed in (None, 42):
            with self.subTest(placed=placed):
                if placed is not None:
                    self.world.loc_angles[self.x, self.z, self.level, placed] = (10, 0)
                self.dispatcher._handle_locobj(
                    self.session, "loc", 1, {"id": 43, "x": self.x, "z": self.z, "subop": 0})
                self.assertIsNone(self.session.interaction)
                self.dispatcher.bus.publish.assert_not_called()

    def test_unindexed_client_loc_keeps_its_handler(self):
        self.queue_loc(42)

        self.process()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_op1", 42))

    def test_aboard_dock_interaction_uses_root_level(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.session.worldentity_ride = (1, 3200, 3200, self.level)
        self.session.cur_x = self.session.prev_x = INSTANCE_AREA_MIN_X
        self.session.cur_level = 1
        self.queue_loc(42)
        self.assertIsNotNone(self.session.interaction.target_is_present)

        self.process()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_op1", 42))
