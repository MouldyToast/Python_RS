from engine.plugin.scripts.script_context import script_context
from tests.movement_fixture import session_player
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.invtx.player_inv_changed_event import InvChangeInterceptor
from api.player.hook.ground_item_hooks import PlayerObjTakeValidator
from api.repo.obj.obj_repository import ObjRepository
from engine.game.inv import _get_inv
from engine.game.item import item_meta
from engine.game.obj_type_decoder import ObjTypeData
from engine.interact.interaction_state import cancel_interaction_action

from api.obj_plugin.obj_take import ObjTakePlugin
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction


class GroundObjInteractionTest(unittest.TestCase):
    def setUp(self):
        self.registry = GroundObjRegistry()
        self.dispatcher = InteractionDispatcher(
            SimpleNamespace(objs={}), None, ground_objs=self.registry,
        )
        self.dispatcher.bus = EventBus()
        self.hooks = [Mock(), Mock()]
        for hook in self.hooks:
            hook.validate_take.return_value = None
        self.obj_type = ObjTypeData(42, stackable=True)
        self.interceptor = InvChangeInterceptor()
        self.interceptor.event_bus = self.dispatcher.bus
        self.plugin = ObjTakePlugin(ObjRepository(self.registry),
                                    PlayerObjTakeValidator(dict.fromkeys(self.hooks).keys()), {42: self.obj_type}, self.interceptor)
        self.plugin.startup(script_context(self.dispatcher.bus))
        self.send = self.enterContext(patch("api.obj_plugin.obj_take.inv_send"))
        self.remove = self.enterContext(patch.object(self.registry, "send_obj_del"))
        self.sound = self.enterContext(patch("api.obj_plugin.obj_take._synth_sound"))
        self.message = self.enterContext(patch("api.obj_plugin.obj_take._msg"))
        self.session = session_player(
            username="observer", invs={}, interaction=None, cur_x=3200, cur_z=3200, cur_level=0,
            prev_x=3200, prev_z=3200, player_info_state=Mock(_known_face_entity=None), writer=Mock(),
        )

    def drop(self, receiver=""):
        return self.registry.add(42, 1, 3201, 3200, receiver=receiver)

    def queue_take(self, op=3):
        info = {"id": 42, "x": 3201, "z": 3200, "subop": 0}
        with patch("api.player_output.ui_api.clear_pending_action"):
            self.dispatcher._handle_locobj(self.session, "obj", op, info)
        if self.session.interaction is None:
            return None
        return self.session.interaction.bus_kwargs["info"]["ground_obj"]

    def process(self, movement=None, tick=1):
        process_interaction(self.session, Mock(process=Mock(side_effect=movement)), self.dispatcher.bus, tick)

    def test_public_pickup_does_not_switch_to_private_stack_added_during_walk(self):
        public = self.drop()
        self.assertIs(self.queue_take(), public)
        private = self.drop(receiver=self.session.username)

        self.process()
        self.send.assert_not_called()
        self.process(tick=2)
        self.assertIsNone(self.session.interaction)
        self.send.assert_called_once_with(self.session, _get_inv(self.session))
        self.assertEqual(_get_inv(self.session)[0], (42, 1))
        self.assertFalse(self.registry.is_visible(public, 0, self.session.username))
        self.assertIs(self.registry.find_visible(42, 3201, 3200, 0, self.session.username),
                      private)

    def test_private_pickup_cancels_if_stack_disappears_during_movement(self):
        public = self.drop()
        private = self.drop(receiver=self.session.username)
        self.assertIs(self.queue_take(), private)

        self.process(lambda session: self.registry.delete(private))
        self.send.assert_not_called()
        self.assertIsNone(self.session.interaction)
        self.assertIs(self.registry.find_visible(42, 3201, 3200, 0, self.session.username),
                      public)

    def test_other_players_private_stack_is_not_a_target(self):
        self.drop(receiver="other")
        self.assertIsNone(self.queue_take())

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
            self.send.assert_not_called()

        message.assert_called_once_with(self.session, "Too late - it's gone!")
        self.assertIs(self.registry.find(42, 3201, 3200), late_stack)

    def test_close_pickup_merges_exact_count_and_resyncs(self):
        self.session.cur_x = self.session.prev_x = 3201
        inv = _get_inv(self.session)
        inv[0] = (42, 3)
        self.registry.add(42, 7, 3201, 3200)
        self.queue_take()
        self.process()
        self.assertEqual(inv[0], (42, 10))
        self.session.player_info_state.set_sequence.assert_called_once_with(-1)
        self.sound.assert_called_once_with(self.session, 2582)
        self.remove.assert_called_once_with(self.session, 42, 7, 3201, 3200, level=0)
        self.send.assert_called_once_with(self.session, inv)
        self.assertIsNone(self.session.interaction)

    def test_far_pickup_preserves_metadata_and_waits_one_tick(self):
        obj = self.registry.add(42, 1, 3201, 3200, meta={"charges": 7})
        self.queue_take()
        self.process()
        self.sound.assert_not_called()
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
        self.process(tick=2)
        self.assertEqual(self.session.player_info_state.set_sequence.call_args_list,
                         [call(-1), call(832)])
        self.assertEqual(item_meta(_get_inv(self.session)[0]), obj.meta)
        self.sound.assert_called_once_with(self.session, 2582)

    def test_cancel_during_delay(self):
        obj = self.drop()
        self.queue_take()
        self.process()
        cancel_interaction_action(self.session)
        self.process(tick=2)
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
        self.send.assert_not_called()
        self.sound.assert_not_called()

    def test_inventory_fills_during_delay(self):
        obj = self.drop()
        self.queue_take()
        self.process()
        inv = _get_inv(self.session)
        inv[:] = [(33, 1)] * inv.size
        self.process(tick=2)
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
        self.assertEqual(inv.slots, [(33, 1)] * inv.size)
        self.send.assert_not_called()
        self.message.assert_called_once()

    def test_nonstackable_partial_placement_rolls_back(self):
        self.obj_type.stackable = False
        obj = self.registry.add(42, 29, 3201, 3200)
        self.queue_take()
        self.process()
        inv = _get_inv(self.session)
        self.assertTrue(inv.is_empty())
        self.assertFalse(inv.modified)
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
        self.assertIsNone(self.session.interaction)

    def test_overflow_keeps_both_stacks(self):
        inv = _get_inv(self.session)
        inv[0] = (42, 2_147_483_647)
        obj = self.drop()
        self.queue_take()
        self.process()
        self.assertEqual(inv[0], (42, 2_147_483_647))
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
        self.message.assert_called_once()

    def test_first_denial_stops_validation_before_space_check(self):
        self.hooks[0].validate_take.return_value = "Denied"
        obj = self.drop()
        self.queue_take()
        self.process()
        self.hooks[0].validate_take.assert_called_once_with(self.session, obj, self.obj_type)
        self.hooks[1].validate_take.assert_not_called()
        self.message.assert_called_once_with(self.session, "Denied")
        self.assertFalse(self.session.invs)
        self.session.player_info_state.set_sequence.assert_not_called()

    def test_failed_removal_cannot_commit(self):
        self.session.cur_x = self.session.prev_x = 3201
        self.drop()
        self.queue_take()
        with patch.object(self.registry, "delete", return_value=False):
            self.process()
        self.assertTrue(_get_inv(self.session).is_empty())
        self.remove.assert_not_called()
        self.send.assert_not_called()

    def test_two_players_one_commit(self):
        self.drop()
        first = self.session
        self.queue_take()
        self.process()
        self.session = session_player(cur_x=first.cur_x, cur_z=first.cur_z, prev_x=first.prev_x,
                                      prev_z=first.prev_z, player_info_state=Mock(), writer=Mock())
        self.session.username = "other"
        self.session.invs = {}
        self.session.interaction = None
        self.queue_take()
        self.process()
        self.process(tick=2)
        self.assertEqual(_get_inv(self.session)[0], (42, 1))
        self.session = first
        self.process(tick=2)
        self.assertTrue(_get_inv(first).is_empty())
        self.remove.assert_called_once()
        self.send.assert_called_once()

    def test_specific_event_precedes_nonstandard_take_and_bury_never_picks_up(self):
        self.dispatcher.defs.objs[42] = SimpleNamespace(
            name="Giant bones", get_int=lambda _, default: default,
            ops={3: "Bury", 4: "Take"})
        obj = self.drop()
        self.assertIsNone(self.queue_take())
        self.assertIsNone(self.session.interaction)
        self.assertIs(self.queue_take(4), obj)
        self.assertEqual(self.session.interaction.bus_event, "obj_op3_default")
        specific = Mock()
        self.dispatcher.bus.subscribe_keyed("obj_op4", 42, specific)
        self.queue_take(4)
        self.process()
        specific.assert_called_once()
        self.assertTrue(self.registry.is_visible(obj, 0, "observer"))
