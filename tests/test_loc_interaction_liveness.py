from types import SimpleNamespace
import unittest
from tests.movement_fixture import session_player
from unittest.mock import Mock, patch

from api.instances.instance_region import INSTANCE_AREA_MIN_X
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc_world import LocWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction


class LocInteractionLivenessTest(unittest.TestCase):
    def setUp(self):
        self.x, self.z, self.level = 3201, 3200, 0
        self.world = LocWorld(Mock(), {}, updates=ZoneUpdateMap())
        self.dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        self.dispatcher.loc_world = self.world
        self.dispatcher.bus = Mock()
        self.session = session_player(
            username="observer", cur_x=3200, cur_z=3200, cur_level=0,
            prev_x=3200, prev_z=3200, player_info_state=Mock(_known_face_entity=None),
            varps=Mock(),
        )

    def queue_loc(self, loc_id):
        info = {"id": loc_id, "x": self.x, "z": self.z, "subop": 0}
        with (
            patch.object(self.dispatcher, "_walk_to_loc"),
            patch("api.player_output.ui_api.clear_pending_action"),
        ):
            self.dispatcher._handle_locobj(self.session, "loc", 1, info)
        self.assertIsNotNone(self.session.interaction)
        self.dispatcher.bus.publish.assert_called_once()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_route_goal", info["id"]))
        self.dispatcher.bus.publish.reset_mock()

    def process(self, movement=None):
        process_interaction(self.session, Mock(process=Mock(side_effect=movement)), self.dispatcher.bus, 1)
        self.assertIsNone(self.session.interaction)

    def test_replaced_static_loc_cancels_before_dispatch(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.queue_loc(42)
        self.world.loc_add(self.x, self.z, self.level, 43, 10, 0)

        self.session.walk(self.session.coords.translate_x(2))
        self.process(lambda _: self.fail("a stale target must abort before movement"))
        self.assertTrue(self.session.route_destination.is_empty())
        self.dispatcher.bus.publish.assert_not_called()

    def test_inventory_item_moved_during_walk_cancels_item_on_loc(self):
        self.world.loc_angles[self.x, self.z, self.level, 42] = (10, 0)
        self.session.invs = {93: [(946, 1), None]}
        info = {"id": 42, "x": self.x, "z": self.z, "subop": 0,
                "component": 149 << 16, "sub": 0, "obj": 946}
        with (
            patch.object(self.dispatcher, "_walk_to_loc"),
            patch("api.player_output.ui_api.clear_pending_action"),
        ):
            self.dispatcher._handle_locobj(self.session, "loc", "t", info)
        self.assertIsNotNone(self.session.interaction)
        self.dispatcher.bus.publish.assert_called_once()
        self.assertEqual(self.dispatcher.bus.publish.call_args.args, ("loc_route_goal", info["id"]))
        self.dispatcher.bus.publish.reset_mock()
        self.session.invs[93][:] = [None, (946, 1)]

        self.process()
        self.dispatcher.bus.publish.assert_not_called()

    def test_dynamic_loc_removed_during_movement_cancels_late_dispatch(self):
        self.world.loc_add(self.x, self.z, self.level, 42, 10, 0)
        self.queue_loc(42)

        self.process(lambda session: self.world.loc_del(self.x, self.z, self.level, 42, 10, 0))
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
        self.world.loc_add(self.x, self.z, self.level, 43, 10, 0)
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
