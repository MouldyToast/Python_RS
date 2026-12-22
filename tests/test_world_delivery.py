from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from content.skills.firemaking.fires import place_fire
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.game.zone_updates import ZoneUpdateQueue
from engine.game_cycle import GameCycle
from engine.process.player_post_tick_process import PlayerPostTickProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from net.protocol_defs_r243 import ServerProt


def observer(name):
    writer = Mock()
    writer.transport.get_write_buffer_size.return_value = 0
    return SimpleNamespace(
        username=name, logged_in=True, fully_ready=True, writer=writer,
        packet_writer=Mock(), player_info_state=Mock(), npc_info_state=None,
        cur_x=3200, cur_z=3200, cur_level=0, build_center_x=3200, build_center_z=3200,
        last_processed_zone=(400, 400, 0), visible_zone_keys={(400, 400, 0)},
    )


class WorldDeliveryTest(unittest.IsolatedAsyncioTestCase):
    def test_failed_observer_does_not_block_later_recipients(self):
        failed, healthy = observer("failed"), observer("healthy")
        failed.writer.write.side_effect = BrokenPipeError()
        failed.writer.close.side_effect = OSError()
        viewers = [failed, healthy]
        ground = GroundObjRegistry()
        with self.assertLogs("net.session_output", "ERROR"):
            obj = ground.spawn_and_send(viewers, 995, 5, 3200, 3200)
            self.assertTrue(ground.remove_and_send(viewers, obj))
            LocWorld.play_loc_sound(3200, 3200, 0, 1, viewers)
        self.assertFalse(ground.remove_and_send(viewers, obj))
        self.assertFalse(ground.find_at(3200, 3200))
        self.assertEqual(healthy.writer.write.call_count, 3)
        healthy.writer.close.assert_not_called()

    async def test_failed_expiry_and_landing_do_not_interrupt_world_or_replay_work(self):
        world = LocWorld(Mock(), {})
        ground = GroundObjRegistry()
        zones = ZoneUpdateQueue()
        failed, healthy = observer("archer"), observer("other")
        players = {1: failed, 2: healthy}
        post = PlayerPostTickProcess(PlayerZoneUpdateProcessor(world), Mock(), Mock(), Mock())
        post.update_protocol_info = Mock()
        post._encode_player = AsyncMock()
        cycle = GameCycle(Mock(), world, Mock(), Mock(), Mock(process=AsyncMock()), post, players)
        bad_revert = Mock(side_effect=ValueError("expiry"))
        world.schedule_revert("bad", bad_revert, 1, tiles=())
        ground.add(995, 1, 3200, 3200, despawn_ticks=1)
        ground.schedule_drop(1, "archer", 882, 3200, 3200, 0, None, count=2)
        ground.schedule_drop(1, "other", 884, 3200, 3200, 0, None)
        ground.schedule_drop(2, "other", 886, 3200, 3200, 0, None)
        # Ashes arrive before the private ammunition landing.
        failed.writer.write.side_effect = [None, BrokenPipeError(), BrokenPipeError()]
        with (
            patch("engine.game.ground_obj._registry", ground),
            patch("engine.game.loc_world._zone_queue", zones),
        ):
            place_fire(cycle, 3200, 3200, 0, 5249, 10, 0, 1, 592)
            zones.clear_pending()
            with (
                self.assertLogs("rsprox.locworld", "ERROR"),
                self.assertLogs("net.session_output", "ERROR"),
                self.assertLogs("rsprox.posttick", "ERROR"),
            ):
                await cycle.run_cycle()
            self.assertEqual(cycle.tick, 1)
            self.assertFalse(zones.pending)
            failed.writer.close.assert_called_once()
            post.logout_process.queue_logout.assert_called_once_with(failed, reason="tick_output_error")
            self.assertEqual(ground.find(592, 3200, 3200).despawn_tick, 201)
            self.assertEqual([(o.obj_id, o.count) for o in ground.find_at(3200, 3200)],
                             [(592, 1), (882, 2), (884, 1)])
            del players[1]
            await cycle.run_cycle()
        bad_revert.assert_called_once()
        self.assertEqual(cycle.tick, 2)
        self.assertEqual([o.obj_id for o in ground.find_at(3200, 3200)], [592, 882, 884, 886])
        output = [c.args[0] for c in healthy.packet_writer.send_raw.call_args_list]
        self.assertEqual(output.count(ServerProt.OBJ_ADD_SPECIFIC), 3)
        self.assertEqual(output.count(ServerProt.SERVER_TICK_END), 2)
        self.assertEqual(output.count(ServerProt.LOC_DEL), 1)
        self.assertEqual(post.player_registry.post_update.call_count, 2)
