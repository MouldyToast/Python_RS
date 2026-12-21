import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from net.player_session import PlayerSession


class InteractionDecisionsTest(unittest.TestCase):
    def setUp(self):
        self.player = PlayerSession("walker", 1, None, None, None, Mock(),
                                    player_info_state=Mock(), packet_writer=Mock())
        self.player.ui = InterfaceState()
        self.player.cur_x = self.player.prev_x = 3200
        self.player.cur_z = self.player.prev_z = 3200
        self.player.cur_level = 0
        self.npc = SimpleNamespace(
            index=2, type_id=42, spawn_generation=0, name="Guard", size=2,
            dead=False, level=0, cur_x=3195, cur_z=3200,
            defn=SimpleNamespace(ops={1: "Talk-to"}),
        )
        self.bus = EventBus()
        self.dispatcher = InteractionDispatcher(None, {2: self.npc})
        self.dispatcher.bus = self.bus

    def click(self):
        self.dispatcher._handle_npc(self.player, 1, {"npc": self.npc, "subop": 0})

    def test_unbound_option_walks_to_full_footprint_only(self):
        self.click()
        self.assertIsNone(self.player.interaction)
        self.assertEqual((self.player.route_dest_width, self.player.route_dest_length), (2, 2))
        self.npc.cur_x = 3198
        self.click()
        self.assertEqual(self.player.target_x, -1)

    def test_target_moves_into_reach_during_movement(self):
        talk = Mock()
        self.bus.subscribe("npc_op1", 42, talk)
        self.click()
        with patch("engine.interact.interaction_processor.process_movement",
                   side_effect=lambda *_: setattr(self.npc, "cur_x", 3198)):
            process_interaction(self.player, None, self.bus, 1)
        talk.assert_called_once()
        self.assertIsNone(self.player.interaction)

    def test_unreachable_target_aborts_once_after_rerouting(self):
        talk = Mock()
        self.bus.subscribe("npc_op1", 42, talk)
        self.click()
        self.npc.cur_x -= 1
        loader = Mock(find_path=Mock(return_value=[]))
        with patch("api.player_output.output._msg") as message:
            process_interaction(self.player, loader, self.bus, 1)
            process_interaction(self.player, loader, self.bus, 2)
        self.assertEqual(loader.find_path.call_args.args[3:], (3194, 3200))
        message.assert_called_once_with(self.player, "I can't reach that!")
        talk.assert_not_called()
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.target_x, -1)
        self.player.player_info_state.set_face_entity.assert_called_with(-1)

    def test_approach_can_wait_for_operation_on_the_same_tick(self):
        self.npc.defn.ops[1] = "Attack"
        calls = []

        def attack(interaction, session, **_):
            calls.append(session.cur_x)
            if len(calls) == 1:
                interaction.set_ap_range(-1)

        def arrive(session, loader):
            session.cur_x = 3197

        self.bus.subscribe("npc_op1", 42, attack)
        self.click()
        with patch("engine.interact.interaction_processor.process_movement", arrive):
            process_interaction(self.player, None, self.bus, 1)
        self.assertEqual(calls, [3200, 3197])
        self.assertIsNone(self.player.interaction)
