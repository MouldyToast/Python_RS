from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.obj_plugin.obj_take import ObjTakePlugin
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import _get_inv
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction


class GroundObjInteractionTest(unittest.TestCase):
    def setUp(self):
        self.registry = GroundObjRegistry()
        self.dispatcher = InteractionDispatcher(
            SimpleNamespace(objs={}), None, ground_objs=self.registry,
        )
        self.dispatcher.bus = EventBus()
        ObjTakePlugin().startup(
            self.dispatcher.bus, SimpleNamespace(ground_objs=self.registry),
        )
        self.session = SimpleNamespace(
            invs={}, username="observer", cur_x=3200, cur_z=3200, cur_level=0,
            prev_x=3200, prev_z=3200, player_info_state=Mock(_known_face_entity=None), writer=Mock(),
        )

        self.inv = _get_inv(self.session)
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))

    def drop(self, receiver=""):
        return self.registry.add(42, 1, 3201, 3200, receiver=receiver)

    def queue_take(self):
        info = {"id": 42, "x": 3201, "z": 3200, "subop": 0}
        with (
            patch.object(self.dispatcher, "_walk_to_loc"),
            patch("api.player_output.ui_api.clear_pending_action"),
        ):
            self.dispatcher._handle_locobj(self.session, "obj", 3, info)
        return self.session.interaction.bus_kwargs["info"]["ground_obj"]

    def process(self, movement=None):
        with (
            patch("engine.interact.interaction_processor.process_movement",
                  side_effect=movement),
            patch("api.obj_plugin.obj_take.inv_send"),
            patch("api.obj_plugin.obj_take._synth_sound"),
            patch.object(self.registry, "send_obj_del"),
        ):
            process_interaction(self.session, None, self.dispatcher.bus, 1)
        self.assertIsNone(self.session.interaction)

    def test_public_pickup_does_not_switch_to_private_stack_added_during_walk(self):
        public = self.drop()
        self.assertIs(self.queue_take(), public)
        private = self.drop(receiver=self.session.username)

        self.process()
        self.assertEqual(self.inv[0], (42, 1))
        self.assertFalse(self.registry.is_visible(public, 0, self.session.username))
        self.assertIs(self.registry.find_visible(42, 3201, 3200, 0, self.session.username),
                      private)

    def test_private_pickup_cancels_if_stack_disappears_during_movement(self):
        public = self.drop()
        private = self.drop(receiver=self.session.username)
        self.assertIs(self.queue_take(), private)

        self.process(lambda session, loader: self.registry.delete(private))
        self.assertFalse(any(self.inv))
        self.assertIs(self.registry.find_visible(42, 3201, 3200, 0, self.session.username),
                      public)

    def test_other_players_private_stack_is_not_a_target(self):
        self.drop(receiver="other")
        self.assertIsNone(self.queue_take())

    def test_failed_removal_leaves_inventory_untouched(self):
        obj = self.drop()
        self.queue_take()
        with patch.object(self.registry, "delete", return_value=False), patch("api.obj_plugin.obj_take._msg"):
            self.process()
        self.assertFalse(any(self.inv))
        self.assertIs(self.registry.find(42, 3201, 3200), obj)

    def test_delete_removes_exact_duplicate_stack(self):
        first, second = self.drop(), self.drop()
        self.assertTrue(self.registry.delete(second))
        self.assertIs(self.registry.find(42, 3201, 3200), first)
        self.assertFalse(self.registry.is_visible(second, 0, self.session.username))

    def test_missing_pickup_does_not_target_stack_spawned_after_click(self):
        self.assertIsNone(self.queue_take())
        late_stack = self.drop()

        with patch("api.obj_plugin.obj_take._msg") as message:
            self.process()
        self.assertFalse(any(self.inv))

        message.assert_called_once_with(self.session, "Too late - it's gone!")
        self.assertIs(self.registry.find(42, 3201, 3200), late_stack)
