from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.instances.instance_region import INSTANCE_AREA_MIN_X
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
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
