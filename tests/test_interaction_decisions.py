import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.death.player_death import player_death
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from engine.game.movement import set_route, telejump
from engine.game.player_queue import delay
from engine.process.player_main_process import PlayerMainProcess
from engine.routefinder.collision_map import CollisionFlagMap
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

    def test_numbered_ops_prefer_type_then_transition_then_text(self):
        self.dispatcher.defs = SimpleNamespace(locs={}, objs={})
        for kind, op, target, text in (("npc", 1, 42, "talk-to"),
                                       ("loc", 1, 12, "op1"),
                                       ("obj", 3, 12, "take")):
            event = f"{kind}_op{op}"
            handlers = [(event + "_text", hash(text))]
            if kind == "loc":
                handlers.append(("loc_transition_op1", target))
            handlers.append((event, target))
            for name, key in handlers:
                with self.subTest(handler=name):
                    self.bus.subscribe(name, key, Mock())
                    if kind == "npc":
                        self.click()
                    else:
                        self.dispatcher._handle_locobj(
                            self.player, kind, op, dict(id=target, x=3201, z=3200, subop=0))
                    pending = self.player.interaction
                    self.assertEqual((pending.bus_event, pending.bus_key), (name, key))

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

    def test_respawn_cancels_only_the_npc_approach_after_rerouting(self):
        talk = Mock()
        self.bus.subscribe("npc_op1", 42, talk)
        for replace in (False, True):
            with self.subTest(replace=replace), patch("engine.interact.interaction_processor.process_movement"):
                self.click()
                self.npc.cur_x -= 1
                process_interaction(self.player, None, self.bus, 1)
                self.assertEqual(self.player.target_x, self.npc.cur_x)
                if replace:
                    set_route(self.player, self.npc.cur_x, self.npc.cur_z)
                self.npc.spawn_generation += 1
                process_interaction(self.player, None, self.bus, 2)
                self.assertIsNone(self.player.interaction)
                self.assertEqual(self.player.target_x, self.npc.cur_x if replace else -1)
                talk.assert_not_called()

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

    def follow(self):
        self.player.fully_ready = True
        self.player.combat = CombatState()
        self.player.varps = Mock()
        self.player.varps.flush_changed.return_value = []
        self.player.player_info_state._high_res_set = {2}
        target = PlayerSession("leader", 2, None, None, None, Mock(), fully_ready=True,
                               cur_x=3205, cur_z=3200, combat=CombatState())
        self.dispatcher.players = {1: self.player, 2: target}
        self.dispatcher._handle_player(self.player, 3, {"index": 2})
        self.assertIs(self.player.follow_target, target)
        self.main = PlayerMainProcess(self.bus, Mock(), None, Mock(), players=self.dispatcher.players)
        return target

    def follow_tick(self):
        with patch("engine.interact.interaction_processor.process_movement"):
            asyncio.run(self.main.process(self.player, 1))

    def test_follow_cancels_on_reused_slot_even_while_delayed(self):
        target = self.follow()
        self.dispatcher.players[2] = Mock(player_index=2)
        delay(self.player, 3)
        self.follow_tick()
        self.assertTrue(target.logged_in)
        self.assertIsNone(self.player.follow_target)
        self.assertEqual(self.player.target_x, -1)

    def test_follow_rechecks_readiness_plane_and_life(self):
        for cause in ("loading", "plane", "logout", "dead", "dying"):
            with self.subTest(cause=cause):
                target = self.follow()
                if cause == "loading":
                    target.fully_ready = False
                elif cause == "plane":
                    target.cur_level = 1
                elif cause == "dead":
                    target.hp = 0
                elif cause == "dying":
                    target.combat.dying_ticks = 0
                else:
                    target.logged_in = False
                self.follow_tick()
                self.assertIsNone(self.player.follow_target)
                self.assertEqual(self.player.target_x, -1)

    def test_follow_keeps_the_same_live_leader_outside_view(self):
        target = self.follow()
        self.player.player_info_state._high_res_set.clear()
        self.follow_tick()
        self.assertIs(self.player.follow_target, target)
        self.assertEqual(self.player.target_x, 3204)

    def test_follow_waits_then_reroutes_and_stays_idle_at_contact(self):
        target = self.follow()
        self.follow_tick()
        self.assertEqual(self.player.target_x, 3204)
        target.cur_x = 3207
        delay(self.player, 2)
        self.follow_tick()
        self.assertEqual(self.player.target_x, 3204)
        self.follow_tick()
        self.assertEqual(self.player.target_x, 3206)
        collision = CollisionFlagMap()
        collision.set(3200, 3200, 0, 0)
        self.main.map_loader = Mock(collision=collision, find_path=Mock(return_value=[(3206, 3200)]))
        for tick in range(6):
            asyncio.run(self.main.process(self.player, tick))
        self.assertEqual(self.player.cur_x, 3206)
        self.assertEqual(self.player.target_x, -1)
        with patch("api.player_output.output.clear_map_flag") as clear:
            self.follow_tick()
            clear.assert_not_called()
        self.assertIs(self.player.follow_target, target)

    def test_death_and_telejump_end_follow(self):
        for cause in ("death", "jump"):
            with self.subTest(cause=cause):
                self.follow()
                if cause == "death":
                    player_death(self.player, self.player.combat)
                else:
                    telejump(self.player, 3203, 3200)
                self.assertIsNone(self.player.follow_target)
                self.assertEqual(self.player.target_x, -1)

    def test_unbound_walk_does_not_chase_or_dispatch_after_target_moves(self):
        self.click()
        self.npc.cur_x -= 1
        self.dispatcher.npc_world.clear()
        loader = Mock(find_path=Mock(return_value=[]))
        with patch("api.player_output.output._msg") as message:
            process_interaction(self.player, loader, self.bus, 1)
            process_interaction(self.player, loader, self.bus, 2)
        loader.find_path.assert_called_once()
        self.assertEqual(loader.find_path.call_args.args[3:], (3195, 3200))
        message.assert_not_called()
        self.assertIsNone(self.player.interaction)

    def test_unbound_scenery_remains_a_single_walk(self):
        self.dispatcher.defs = SimpleNamespace(locs={})
        self.dispatcher._handle_locobj(self.player, "loc", 1, dict(id=12, x=3204, z=3200, subop=0))
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.target_x, 3204)
        loader = Mock(find_path=Mock(return_value=[]))
        process_interaction(self.player, loader, self.bus, 1)
        self.assertEqual(self.player.target_x, -1)
