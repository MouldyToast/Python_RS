import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.combat_scripts.pvn_combat_script import PvNCombatScript
from api.instances.instance_manager import InstanceManager
from api.player_output.ui_api import InputDialog
from api.skills import production_task
from api.social.social import SocialPlugin, get_social
from content.skills.hunter.hunter import HunterPlugin, _Trap
from content.skills.sailing.sailing_shipyard import _logout_shipyard
from engine.events.event_bus import EventBus
from engine.game.movement import ForcedWalk, run_movement
from engine.game.player_queue import set_timer
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_registry import PlayerRegistry
from net.player_session import PlayerSession


class LogoutFailures(unittest.TestCase):
    def setUp(self):
        self.players = {}
        self.registry = PlayerRegistry()
        self.bus = EventBus()
        self.saver = Mock()
        self.saver.save.return_value = True
        self.logout = PlayerLogoutProcess(self.players, self.registry, self.saver, self.bus)
        self.enterContext(patch("api.instances.instance_manager.get_instance_manager", return_value=None))
        self.leaving = self.admit(1)

    def admit(self, index):
        session = PlayerSession(str(index), index, None, None, Mock(), Mock(is_closing=lambda: False),
                                fully_ready=True, player_info_state=object(), packet_writer=Mock())
        self.players[index] = session
        self.registry.register(index, session.player_info_state)
        return session

    def test_throwing_cancellations_cannot_strand_or_repeat_logout(self):
        player = self.leaving

        def interrupt(actor, arrived):
            self.logout.queue_logout(actor, "nested")
            raise ValueError("movement")

        end = Mock(side_effect=interrupt)
        run_movement(player, 2, lambda _: None, end)
        player.target_x = 123
        player.pending_input = InputDialog(player, "count", Mock())
        player.pending_input.on_cancel = Mock(side_effect=ValueError("input"))
        player.main_modal_cleanup = Mock(side_effect=ValueError("modal"))
        player.pending_chat = Mock()
        player.pending_chat.close.side_effect = ValueError("chat")
        player.floater_cleanup = Mock(side_effect=ValueError("floater"))
        player.incoming_packets = [1]
        production_task.start(player, "_production", step=self.fail, cycle=1)
        set_timer(player, "timer", 1, Mock())
        with self.assertLogs("rsprox.logout", "ERROR"):
            self.logout.queue_logout(player, "disconnect")
        self.assertFalse(player.logged_in)
        self.assertEqual(player._logout_reason, "disconnect")
        end.assert_called_once_with(player, False)
        self.assertEqual(player.target_x, -1)
        for attr in ("_movement_script", "pending_input", "main_modal_cleanup", "pending_chat",
                     "floater_cleanup", "_production"):
            self.assertIsNone(getattr(player, attr))
        self.assertFalse(player._timers)
        self.assertFalse(player.incoming_packets)
        self.logout.save_before_relogin(player)
        self.logout.shutdown()
        self.logout.shutdown()
        self.assertFalse(player._action_queue)
        self.saver.save.assert_called_once_with(player)
        player.writer.close.assert_called_once()
        self.assertFalse(self.players)
        self.assertFalse(self.registry.infos)

    def test_logout_callbacks_cannot_start_or_pay_tasks(self):
        step = Mock()

        def restart(session, **_):
            production_task.start(session, "craft", step=step, cycle=1, immediate=True)
            production_task.start_stationary(session, "lay", (3222, 3218, 0), 1, step)

        self.bus.subscribe_unbound("session_logout", restart)
        self.logout.queue_logout(self.leaving)
        self.logout.process()
        self.assertIsNone(getattr(self.leaving, "craft", None))
        self.assertIsNone(getattr(self.leaving, "lay", None))
        step.assert_not_called()

    def test_broken_logout_packet_still_retires_once(self):
        player = self.leaving
        player.combat = CombatState()
        player.writer.write.side_effect = BrokenPipeError()
        with self.assertLogs("rsprox.logout", "ERROR"):
            self.logout.request_logout(player, 20)
        self.logout.request_logout(player, 21)
        self.logout.queue_logout(player, "reader")
        with patch.object(self.registry, "unregister", wraps=self.registry.unregister) as unregister:
            self.logout.process()
            self.logout.process()
            unregister.assert_called_once_with(1)
        player.writer.write.assert_called_once()
        player.writer.close.assert_called_once()
        self.saver.save.assert_called_once_with(player)

    def test_already_closed_and_unregistered_session_does_not_touch_reused_slot(self):
        player = self.leaving
        self.logout.queue_logout(player)
        player.writer.is_closing = lambda: True
        self.players.clear()
        self.registry.unregister(1)
        replacement = object()
        self.registry.register(1, replacement)
        self.logout.process()
        self.assertIs(self.registry.get_info(1), replacement)
        player.writer.close.assert_not_called()

    def test_failed_friend_and_listener_leave_other_recipients_and_gameplay_intact(self):
        player, broken, healthy = self.leaving, self.admit(2), self.admit(3)
        server = SimpleNamespace(logout_process=self.logout, packet_registry=PacketHandlerRegistry(),
                                 persistence_registry=Mock(), combat_system=Mock(), npc_world=Mock(),
                                 magic_spell_registry=Mock(combat_spells=lambda: []))
        SocialPlugin().startup(self.bus, server)
        for friend in (broken, healthy):
            get_social(friend).friends[player.username] = True
        broken.writer.write.side_effect = BrokenPipeError()
        self.bus.subscribe_unbound("session_logout", Mock(side_effect=ValueError("listener")))
        player.combat = CombatState()
        player.combat.npc_contacts[4] = 1
        server.npc_world.get.return_value = None
        PvNCombatScript().startup(self.bus, server)
        hunter = HunterPlugin()
        trap = _Trap(player.username, "pitfall", None, 1, 2, 0, 10, 0, [], ())
        hunter._by_owner[player.username] = [trap]
        hunter._pits[1, 2, 0, player.username] = trap
        self.bus.subscribe_unbound("session_logout", hunter._on_logout)
        player._shipyard_return_coords = (1, 2, 0)
        self.bus.subscribe_unbound("session_logout", _logout_shipyard)
        self.logout.queue_logout(player)
        with self.assertLogs("rsprox.social", "ERROR"), self.assertLogs("rsprox.logout", "ERROR"):
            self.logout.process()
        self.assertEqual(self.players, {3: healthy})
        self.assertEqual(broken._logout_reason, "friend_presence_error")
        broken.writer.close.assert_called_once()
        healthy.writer.write.assert_called_once()
        self.assertFalse(player.combat.npc_contacts)
        self.assertEqual(trap.state, "removed")
        self.assertFalse(hunter._pits)
        self.assertIsNone(player._shipyard_return_coords)

    def test_shutdown_survives_save_walk_busy_and_close_failures_and_slot_reuse(self):
        player, other = self.leaving, self.admit(2)
        player._forced_walk = ForcedWalk((1, 1, 0), on_end=Mock(side_effect=ValueError("walk")))
        player.writer.close.side_effect = OSError()
        player.varps = Mock()
        player.varps.set_varbit.side_effect = ValueError("busy")
        self.saver.save.side_effect = [OSError(), True, True]
        with self.assertLogs("rsprox.logout", "ERROR"):
            self.logout.queue_logout(player)
            replacement = self.admit(1)
            self.logout.process()
            self.assertIs(self.registry.get_info(1), replacement.player_info_state)
            self.logout.shutdown()
        self.assertIsNone(player._forced_walk)
        for session in (player, replacement, other):
            session.writer.close.assert_called_once()
        self.assertFalse(self.players)
        self.assertFalse(self.registry.infos)

    def test_only_teardown_continues_past_a_failed_listener(self):
        manager = InstanceManager(Mock(), SimpleNamespace(bus=self.bus, npc_world=Mock()))
        room = Mock()
        later = Mock()
        for event in ("instance_player_leave", "session_engine_login"):
            self.bus.subscribe_unbound(event, Mock(side_effect=ValueError("first")))
            self.bus.subscribe_unbound(event, later)
        with self.assertRaises(ValueError):
            self.bus.publish_unbound("session_engine_login", session=self.leaving, players=self.players)
        later.assert_not_called()
        with self.assertLogs(level="ERROR"):
            manager._notify_leave(self.leaving, room, logout=True)
        later.assert_called_once()
