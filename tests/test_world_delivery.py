from engine.world import current_world
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.obj_plugin.obj_take import take_ground_obj
from content.drops.loot_delivery import give
from content.skills.firemaking.fires import place_fire
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.game.zone_updates import ZoneUpdateQueue
from engine.game_cycle import GameCycle
from engine.process.player_build_area_processor import reset_visible_zones
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_post_tick_process import PlayerPostTickProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from net.browser_server import visible_ground_items
from net.player_session import PlayerSession
from net.protocol_defs_r243 import ServerProt


def observer(name, index):
    player = PlayerSession(name, index, None, None, Mock(), Mock(), fully_ready=True,
                           packet_writer=Mock(), player_info_state=Mock())
    player.writer.transport.get_write_buffer_size.return_value = 0
    player.cur_x = player.cur_z = player.build_center_x = player.build_center_z = 3200
    player.last_processed_zone = (400, 400, 0)
    player.visible_zone_keys = {player.last_processed_zone}
    return player


def packets(player):
    return [c.args[0] for c in player.packet_writer.send_raw.call_args_list]


class WorldDeliveryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.world = LocWorld(Mock(), {})
        self.ground = self.enterContext(patch.object(current_world(), "ground_objs", GroundObjRegistry()))
        self.zones = self.enterContext(patch.object(current_world(), "zone_updates", ZoneUpdateQueue()))
        self.enterContext(patch("api.instances.instance_manager.get_instance_manager", return_value=None))
        self.owner, self.other = observer("archer", 1), observer("other", 2)
        self.players = {1: self.owner, 2: self.other}
        self.logout = PlayerLogoutProcess(self.players, Mock(), Mock())
        self.post = PlayerPostTickProcess(PlayerZoneUpdateProcessor(self.world), Mock(), self.logout, Mock())
        self.post.update_protocol_info = Mock()
        self.post._encode_player = AsyncMock()
        self.server = SimpleNamespace(ground_objs=self.ground, entity_defs=SimpleNamespace(objs={}))

    async def flush(self, tick):
        await self.post.process(list(self.players.values()), tick, None)

    async def test_pickup_queues_one_public_delete_after_inventory_before_tick_end(self):
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))
        obj = self.ground.add(42, 1, 3200, 3200)
        self.assertTrue(take_ground_obj(self.server, self.owner, obj, play_sound=False))
        self.assertFalse(self.ground.delete(obj))
        self.assertFalse(self.ground.find_at(3200, 3200))
        self.assertEqual(packets(self.owner), [ServerProt.UPDATE_INV_FULL])
        reset_visible_zones(self.other)
        await self.flush(1)
        self.assertEqual(packets(self.owner), [
            ServerProt.UPDATE_INV_FULL, ServerProt.OBJ_ADD_SPECIFIC,
            ServerProt.OBJ_DEL_SPECIFIC, ServerProt.SERVER_TICK_END])
        self.assertNotIn(ServerProt.OBJ_ADD_SPECIFIC, packets(self.other))
        self.assertNotIn(ServerProt.OBJ_DEL_SPECIFIC, packets(self.other))

    async def test_private_entry_rebuild_expiry_and_transient_sound(self):
        self.ground.add(882, 2, 3200, 3200, receiver="archer", tick=5, despawn_ticks=4)
        self.other.cur_x += 16
        self.other.last_processed_zone = (402, 400, 0)
        self.world.play_loc_sound(3200, 3200, 0, 1, self.players.values(), 10)
        reset_visible_zones(self.owner)
        await self.flush(5)
        self.assertEqual(packets(self.owner).count(ServerProt.OBJ_ADD_SPECIFIC), 1)
        self.assertNotIn(ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED_V2, packets(self.owner))
        self.assertNotIn(ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED_V2, packets(self.other))
        reset_visible_zones(self.owner)
        await self.flush(8)
        adds = [c.args[1] for c in self.owner.packet_writer.send_raw.call_args_list
                if c.args[0] == ServerProt.OBJ_ADD_SPECIFIC]
        self.assertEqual([int.from_bytes(p[2:4], "big") for p in adds], [4, 1])
        self.ground.tick(9)
        await self.flush(9)
        await self.flush(10)
        self.assertEqual(packets(self.owner).count(ServerProt.OBJ_DEL_SPECIFIC), 1)
        self.assertEqual(packets(self.other), [ServerProt.SERVER_TICK_END] * 4)
        self.assertFalse(list(self.ground.in_zone((400, 400, 0))))

    async def test_targeted_loot_replay_and_silent_supplies(self):
        self.server.npc_death_hooks = SimpleNamespace(drop_hooks=[])
        context = SimpleNamespace(hero=self.owner, npc=SimpleNamespace(name="rat", level=0),
                                  drop_coords=(3200, 3200))
        give(self.server, context, [(526, 1)])
        self.assertIsNotNone(self.ground.find(526, 3200, 3200, receiver=""))
        supply = self.ground.add(27295, 1, 3200, 3200, recipients=frozenset({"other"}))
        self.ground.delete(supply, notify=False)
        await self.flush(1)
        for player in self.players.values():
            reset_visible_zones(player)
        await self.flush(2)
        self.assertEqual(packets(self.owner).count(ServerProt.OBJ_ADD_SPECIFIC), 2)
        self.assertNotIn(ServerProt.OBJ_ADD_SPECIFIC, packets(self.other))
        self.assertNotIn(ServerProt.OBJ_DEL_SPECIFIC, packets(self.other))
        self.assertEqual([o["itemId"] for o in visible_ground_items(self.server, self.owner)], [526])
        self.assertFalse(list(visible_ground_items(self.server, self.other)))

    async def test_public_loot_reveals_once_and_expires_without_restarting(self):
        self.server.npc_death_hooks = SimpleNamespace(drop_hooks=[])
        context = SimpleNamespace(hero=self.owner, npc=SimpleNamespace(name="King Black Dragon", level=0),
                                  drop_coords=(3200, 3200))
        self.server.tick = 7
        give(self.server, context, [(536, 1)])
        item, = self.ground.find_at(3200, 3200)
        await self.flush(7)
        self.ground.tick(106)
        self.assertTrue(item.visible_to(self.owner.username))
        self.assertFalse(item.visible_to(self.other.username))
        self.ground.tick(107)
        await self.flush(107)
        self.assertTrue(item.visible_to(self.other.username))
        self.assertEqual(packets(self.owner).count(ServerProt.OBJ_DEL_SPECIFIC), 1)
        self.assertEqual(packets(self.owner).count(ServerProt.OBJ_ADD_SPECIFIC), 2)
        self.assertEqual(packets(self.other).count(ServerProt.OBJ_ADD_SPECIFIC), 1)
        self.assertEqual([o["itemId"] for o in visible_ground_items(self.server, self.other)], [536])
        self.assertFalse(self.ground.tick(206))
        self.assertEqual(self.ground.tick(207), [item])
        await self.flush(207)
        self.assertEqual(packets(self.other).count(ServerProt.OBJ_DEL_SPECIFIC), 1)
        self.assertFalse(self.ground.find_at(3200, 3200))

    async def test_sound_failure_isolated_at_flush_and_not_replayed(self):
        self.owner.writer.write.side_effect = BrokenPipeError()
        self.world.play_loc_sound(3200, 3200, 0, 1, self.players.values())
        self.owner.writer.write.assert_not_called()
        with self.assertLogs("rsprox.posttick", "ERROR"):
            await self.flush(1)
        self.assertEqual(self.owner._logout_reason, "tick_output_error")
        await self.flush(2)
        self.assertEqual(packets(self.other), [ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED_V2,
                                               ServerProt.SERVER_TICK_END, ServerProt.SERVER_TICK_END])
        self.other.writer.close.assert_not_called()

    async def test_failed_expiry_and_landing_do_not_interrupt_world_or_replay_work(self):
        world, ground, zones = self.world, self.ground, self.zones
        failed, healthy = self.owner, self.other
        cycle = GameCycle(Mock(), world, self.logout, Mock(), Mock(process=AsyncMock()),
                          self.post, self.players)
        bad_revert = Mock(side_effect=ValueError("expiry"))
        world.schedule_revert("bad", bad_revert, 1, tiles=())
        ground.add(995, 1, 3200, 3200, despawn_ticks=1)
        ground.schedule_drop(1, "archer", 882, 3200, 3200, 0, None, count=2)
        ground.schedule_drop(1, "other", 884, 3200, 3200, 0, None)
        ground.schedule_drop(2, "other", 886, 3200, 3200, 0, None)

        def fail_landing(packet):
            if packet == ServerProt.OBJ_ADD_SPECIFIC and packets(failed).count(packet) == 2:
                raise BrokenPipeError()

        failed.packet_writer.send_raw.side_effect = lambda prot, *args, **kwargs: prot
        failed.writer.write.side_effect = fail_landing
        place_fire(cycle, 3200, 3200, 0, 5249, 10, 0, 1, 592)
        zones.clear_pending()
        with self.assertLogs("rsprox.locworld", "ERROR"), self.assertLogs("rsprox.posttick", "ERROR"):
            await cycle.run_cycle()
        self.assertEqual(cycle.tick, 1)
        self.assertFalse(zones.pending)
        failed.writer.close.assert_not_called()
        self.assertEqual(failed._logout_reason, "tick_output_error")
        self.assertEqual(ground.find(592, 3200, 3200).despawn_tick, 201)
        self.assertEqual([(o.obj_id, o.count) for o in ground.find_at(3200, 3200)],
                         [(592, 1), (882, 2), (884, 1)])
        self.logout.queue_logout(failed, "disconnect")
        await cycle.run_cycle()
        failed.writer.close.assert_called_once()
        self.logout.saving_service.save.assert_called_once_with(failed)
        self.logout.player_registry.unregister.assert_called_once_with(1)
        self.assertNotIn(1, self.players)
        bad_revert.assert_called_once()
        self.assertEqual(cycle.tick, 2)
        self.assertEqual([o.obj_id for o in ground.find_at(3200, 3200)], [592, 882, 884, 886])
        output = packets(healthy)
        self.assertEqual(output.count(ServerProt.OBJ_ADD_SPECIFIC), 3)
        self.assertEqual(output.count(ServerProt.SERVER_TICK_END), 2)
        self.assertEqual(output.count(ServerProt.LOC_DEL), 1)
        self.assertEqual(self.post.player_registry.post_update.call_count, 2)
