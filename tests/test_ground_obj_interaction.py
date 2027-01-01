from engine.world import current_world
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.obj_plugin.obj_take import ObjTakePlugin
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.inv import _get_inv
from engine.game.movement import set_route
from engine.game.npc_world import Npc
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from net import client_encoders
from net.player_info import PlayerInfoState


class GroundObjInteractionTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(current_world(), "zone_updates"))
        self.registry = GroundObjRegistry()
        self.dispatcher = InteractionDispatcher(
            SimpleNamespace(objs={}), None, ground_objs=self.registry,
        )
        self.dispatcher.bus = EventBus()
        ObjTakePlugin().startup(
            self.dispatcher.bus, SimpleNamespace(ground_objs=self.registry),
        )
        self.session = SimpleNamespace(
            invs={}, ui=InterfaceState(), packet_writer=Mock(), writer=Mock(),
            username="observer", cur_x=3200, cur_z=3200, cur_level=0,
            prev_x=3200, prev_z=3200, player_info_state=PlayerInfoState(1),
        )

        self.inv = _get_inv(self.session)
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))

    def drop(self, receiver=""):
        return self.registry.add(42, 1, 3201, 3200, receiver=receiver)

    def click(self, packet, payload):
        self.assertTrue(self.dispatcher.handle(self.session, packet[0], payload))

    def queue_take(self):
        self.click(*client_encoders.opobj(3, 42, 3201, 3200))
        return self.session.interaction.bus_kwargs["info"]["ground_obj"]

    def process(self, movement=None):
        with (
            patch("engine.interact.interaction_processor.process_movement",
                  side_effect=movement),
            patch("api.obj_plugin.obj_take.inv_send"),
            patch("api.obj_plugin.obj_take._synth_sound"),
        ):
            process_interaction(self.session, None, self.dispatcher.bus, 1)
        self.assertIsNone(self.session.interaction)

    def test_missing_target_then_pickup_interrupt_different_actions(self):
        player = self.session
        combat = player.combat = CombatState()
        combat.target_index = 7
        combat.queue_retaliation(Npc(7, 10, None, 3201, 3200, 0), 0)
        queued = combat.player_retaliate_queue.copy()
        hit = object()
        combat.pending_hits.append(hit)
        player.interaction = player.follow_target = object()
        player.target_x = 3210
        component = 218 << 16
        self.dispatcher.bus.subscribe("obj_t", component, Mock())
        self.click(*client_encoders.opobjt(component, -1, -1, 42, 3201, 3200))
        self.assertIsNone(player.interaction)
        self.assertIsNone(player.follow_target)
        self.assertEqual(player.target_x, -1)
        self.assertEqual(combat.target_index, 7)
        self.assertEqual(combat.player_retaliate_queue, queued)

        player.cur_x = 3195
        player.follow_target = object()
        self.assertIs(self.drop(), self.queue_take())
        self.assertIsNone(player.follow_target)
        self.assertIsNone(combat.target_index)
        self.assertEqual(combat.player_retaliate_queue, [])
        self.assertEqual(combat.pending_hits, [hit])
        self.assertTrue(player.client_route_requested)
        self.assertEqual((player.target_x, player.target_z), (3201, 3200))

    def test_pickup_replaces_follow_and_npc_facing_in_one_input_phase(self):
        player = self.session
        player.hp, player.combat = 10, CombatState()
        target = SimpleNamespace(username="other", logged_in=True, fully_ready=True,
                                 hp=10, combat=CombatState(), teleport_serial=0,
                                 cur_x=3205, cur_z=3200, cur_level=0)
        player.interaction = None
        player.player_info_state._high_res_set.add(2)
        self.dispatcher.players = {2: target}
        self.click(*client_encoders.opplayer(3, 2))
        self.assertIs(player.follow_target, target)
        self.assertEqual(player.target_x, -1)  # Follow routes in player main.
        self.assertFalse(player.client_route_requested)

        npc = Npc(7, 10, None, 3204, 3200, 0)
        self.dispatcher.npc_world = {7: npc}
        self.dispatcher.bus.subscribe("npc_op1", 10, Mock())
        self.click(*client_encoders.opnpc(1, 7))
        self.assertIsNone(player.follow_target)
        self.assertIs(player.interaction.pathing_target, npc)
        self.assertEqual(player.player_info_state.pending_face_entity, 7)

        self.assertIs(self.drop(), self.queue_take())
        self.assertEqual(player.player_info_state.pending_face_entity, -1)
        info = player.player_info_state
        self.assertEqual(info.pending_face_square[:2], (3201, 3200))
        info._cur_x, info._cur_z = player.cur_x, player.cur_z
        info.prepare_tick()
        self.assertIsNone(info.active_face_entity)
        info.clear_pending()
        info.prepare_tick()
        self.assertEqual(info.active_face_angle, info._movement_angle(2, 0))

    def test_public_pickup_does_not_switch_to_private_stack_added_during_walk(self):
        public = self.drop()
        self.assertIs(self.queue_take(), public)
        private = self.drop(receiver=self.session.username)

        self.process()
        self.assertEqual(self.inv[0], (42, 1))
        self.assertFalse(self.registry.is_visible(public, 0, self.session.username))
        self.assertIs(self.registry.find_visible(42, 3201, 3200, 0, self.session.username),
                      private)

    def test_missing_stack_preserves_a_new_walk_even_after_an_adjacent_click(self):
        obj = self.drop()
        self.assertIs(self.queue_take(), obj)
        set_route(self.session, 3201, 3200)
        self.registry.delete(obj)
        self.process()
        self.assertEqual((self.session.target_x, self.session.target_z), (3201, 3200))
        self.assertFalse(any(self.inv))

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
