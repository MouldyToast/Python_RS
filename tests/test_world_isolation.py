import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from api.areas import in_kourend, source_tile
from api.areas.multiway import in_multiway
from api.cheat import bot
from api.instances.instance_manager import InstanceManager, get_instance_manager
from api.instances.instance_region import InstanceRegionManager
from api.player_output.output import _observers_of
from api.sailing import static_ships
from api.sailing.boat_manager import BoatRecord, RideContext, boat_at, register_live_boat
from api.sailing.boat_scene import next_we_index
from engine.game.ground_obj import GroundObjRegistry, get_ground_objs
from engine.game.loc_world import LocWorld
from engine.game.multiway_areas import MultiwayAreaIndex
from engine.game.npc_world import NpcWorld
from engine.game_cycle import GameCycle
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.routefinder.collision_map import CollisionFlagMap
from engine.world import WorldState, current_world, world_scope
from game_server import OsrsServer
from net.player_registry import PlayerRegistry


def make_world():
    world = WorldState()
    with world_scope(world):
        world.map_loader = Mock(collision=CollisionFlagMap(), loc_angles={}, static_locs={})
        world.entity_defs = SimpleNamespace(locs={})
        world.player_registry = PlayerRegistry()
        world.npc_world = NpcWorld(world.map_loader.collision)
        regions = world.instance_regions = InstanceRegionManager(world.map_loader)
        world.instance_manager = InstanceManager(regions, world)
        world.ground_objs = regions.ground_objs = GroundObjRegistry()
        world.loc_world = regions.loc_world = LocWorld(world.map_loader.collision, {})
        world.zone_processor = PlayerZoneUpdateProcessor(world.loc_world)
        world.multiway_areas = MultiwayAreaIndex()
        world.logout_process = PlayerLogoutProcess(world._players, world.player_registry)
        world.cycle = GameCycle(world.npc_world, world.loc_world, world.logout_process,
                                Mock(), Mock(), Mock(process=AsyncMock()), world._players, world=world)
    return world


class WorldIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_controller_landings_expiry_and_output_keep_their_owner(self):
        a, b = make_world(), make_world()
        calls = []
        for world in (a, b):
            world.instance_manager.schedule(0, lambda: calls.append(get_instance_manager()))
            world.ground_objs.schedule_drop(1, "same", 995, 3200, 3200, 0, None)
            world.ground_objs.add(42, 1, 3200, 3200, despawn_ticks=1)
        with world_scope(b):
            await a.cycle.run_cycle()
            self.assertIs(get_ground_objs(), b.ground_objs)
            self.assertEqual(calls, [a.instance_manager])
            self.assertEqual([o.obj_id for o in a.ground_objs.find_at(3200, 3200)], [995])
            self.assertEqual([o.obj_id for o in b.ground_objs.find_at(3200, 3200)], [42])
            self.assertEqual([kind for _, kind, _ in a.zone_updates.pending],
                             ["obj_add", "obj_add", "obj_del"])
            a.zone_processor.clear_pending_zone_updates()
            self.assertFalse(a.zone_updates.pending)
            self.assertEqual(len(b.zone_updates.pending), 1)
        await b.cycle.run_cycle()
        self.assertEqual(calls, [a.instance_manager, b.instance_manager])
        self.assertIsNotNone(b.ground_objs.find(995, 3200, 3200, 0, "same"))

    async def test_same_deck_slot_normalizes_and_releases_only_its_own_copy(self):
        a, b = make_world(), make_world()
        rider = SimpleNamespace(cur_level=0)
        for world, zx in ((a, 150), (b, 400)):
            with world_scope(world):
                region = world.instance_regions.allocate_zoned([(0, 0, 0, zx, 430, 0, 0)], 1, 1)
                rider.cur_x, rider.cur_z = region.base_x, region.base_z
                index = next_we_index()
                record = BoatRecord(index, Mock(), None, region, 1, 1, 1, b"", b"", Mock())
                register_live_boat(record)
                world.static_ships[index] = static_ships.StaticShip(Mock(), record)
                rider.worldentity_ride = (index, 3200, 3200, 0)
                world.loc_world.place_loc(rider.cur_x, rider.cur_z, 0, 42, 10, 0)
        self.assertEqual(list(a.live_boats), list(b.live_boats))
        a.multiway_areas.add_clipped_polygon([(3199, 3199), (3202, 3199), (3202, 3202), (3199, 3202)], [0])
        player = SimpleNamespace(cur_x=3200, cur_z=3200, cur_level=0)
        with world_scope(a):
            self.assertTrue(in_multiway(player))
            self.assertTrue(in_kourend(rider))
            ride = RideContext.capture(rider)
            ship = static_ships.get(index)
            self.assertIs(boat_at(rider.cur_x, rider.cur_z), ship.boat)
            static_ships.dispose(ship)
            self.assertIsNone(source_tile(rider))
            self.assertFalse(a.live_boats or a.static_ships or a.zone_updates.pending)
        with world_scope(b):
            self.assertFalse(ride.matches(rider))
            self.assertFalse(in_multiway(player))
            self.assertFalse(in_kourend(rider))
            self.assertEqual(source_tile(rider), (3200, 3440, 0))
            static_ships.dispose(ship)
            self.assertIsNotNone(static_ships.get(index))
            self.assertEqual(len(b.zone_updates.pending), 1)

    async def test_shutdown_and_restart_do_not_reuse_bots_or_callbacks(self):
        a, b = make_world(), make_world()
        with patch.object(bot, "_init_combat"), patch.object(bot, "equip_bot"):
            first, second = (bot.spawn_bot(w, "same", 3200, 3200) for w in (a, b))
        self.assertEqual(first.player_index, second.player_index)
        stale = Mock()
        a.instance_manager.schedule(0, stale)
        server = OsrsServer.__new__(OsrsServer)
        server.game = a
        a.stop_tick_loop = AsyncMock()
        server.cache = Mock()
        server._server = server._fallback = None
        server._stopping = False
        server._handlers = set()
        with world_scope(b):
            await server.stop()
            self.assertIs(current_world(), b)
        self.assertFalse(first.logged_in or a.bots or a.player_registry.infos)
        self.assertTrue(second.logged_in)
        self.assertIs(b.player_registry.get_info(second.player_index), second.player_info_state)
        restarted = make_world()
        await restarted.cycle.run_cycle()
        stale.assert_not_called()
        self.assertFalse(restarted.bots or restarted.live_boats)
        self.assertEqual(b.bots, [second])

    async def test_overlapping_tasks_restore_the_world_after_failure(self):
        a, b = make_world(), make_world()
        before = current_world()

        async def observe(world):
            with world_scope(world):
                viewer = SimpleNamespace(logged_in=False, fully_ready=True, packet_writer=Mock(), cur_level=0,
                                         build_center_x=3200, build_center_z=3200)
                world._players[1] = viewer
                world.encounters.register(1, Mock(), {}, "same")
                world.xp_modifiers.register_outfit(14, {12013: 0.4})
                await asyncio.sleep(0)
                self.assertEqual(_observers_of(3200, 3200, 0), [viewer])
                with self.assertRaises(ValueError):
                    current_world().encounters.register(1, Mock(), {}, "duplicate")
                with self.assertRaises(ValueError):
                    current_world().xp_modifiers.register_outfit(14, {12013: 0.4})

        await asyncio.gather(observe(a), observe(b))
        a.cycle.post_tick_process.process.side_effect = RuntimeError("output")
        with self.assertRaisesRegex(RuntimeError, "output"):
            await a.cycle.run_cycle()
        self.assertIs(current_world(), before)
