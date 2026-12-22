"""TSPS sailing vectors through the revision-243 map loader and boat step."""

from functools import partial
from struct import pack
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from api.sailing.boat_collision import BoatHull, hull_tiles
from api.sailing.boat import BoatState
from api.sailing.boat_manager import BoatRecord, integrate_boats, is_sailable
from api.sailing.boat_movement import angle_to_fine_delta, tick_boat
from api.cache.world_entity_repository import WorldEntityType
from engine.map.map_loader import GameMapLoader
from engine.routefinder.collision_flags import LOC


def terrain_group(mx, mz, tiles):
    """Make a rev243 terrain file containing the supplied water/clipping fixture."""
    data = bytearray()
    for level in range(4):
        for x in range(mx * 64, mx * 64 + 64):
            for z in range(mz * 64, mz * 64 + 64):
                overlay, blocked = tiles.get((x, z, level), (6 if level == 0 else 0, False))
                if overlay:
                    data.extend(pack(">HH", 2, overlay))
                if blocked:
                    data.extend(pack(">H", 50))
                data.extend(b"\x00\x00")
    return b"\x00" + pack(">I", len(data)) + data


def load_map(tiles, *squares):
    groups = {(mx << 8) | mz: terrain_group(mx, mz, tiles) for mx, mz in squares}
    cache = Mock()
    cache.read_group.side_effect = lambda _archive, group: groups.get(group)
    with patch("engine.map.map_loader.ArchiveIndex.parse",
               return_value=SimpleNamespace(group_file_ids={}, name_to_group={})):
        loader = GameMapLoader(cache)
    for mx, mz in squares:
        loader.load_square(mx, mz)
    return loader


def boat_at(x, z, angle, hull=BoatHull(128, 384), speed=192):
    boat = BoatState(1, round(x * 128), round(z * 128), 0, angle, speed, 64, hull)
    boat.speed = boat.target_speed = speed
    return boat


class SailingMovementTests(TestCase):
    def test_sailability_uses_overlay_plane_and_clipping(self):
        loader = load_map({
            (3046, 3201, 0): (6, True),
            (3051, 3203, 0): (444, True),
            (3046, 3205, 0): (196, False),  # Ice
            (3047, 3203, 0): (443, False),
            (3053, 3203, 0): (625, False),
            (3056, 3203, 1): (6, False),
        }, (47, 50))
        loader.collision.add(3054, 3203, 0, LOC)
        for x, z in ((3046, 3201), (3051, 3203), (3046, 3205), (3047, 3203), (3054, 3203)):
            self.assertFalse(is_sailable(loader, x, z, 0), (x, z))
        self.assertTrue(is_sailable(loader, 3053, 3203, 0))
        self.assertTrue(is_sailable(loader, 3055, 3203, 0))
        self.assertFalse(is_sailable(loader, 3056, 3203, 1))
        self.assertFalse(is_sailable(loader, 3020, 3199, 0))

    def test_port_sarim_raft_stops_before_jetty_fixture(self):
        # TSPS sailing.test.cjs starts this run at 3047,3199 with the jetty edge at 3201.
        loader = load_map({(x, 3201, 0): (6, True) for x in range(3045, 3049)},
                          (47, 49), (47, 50))
        raft = boat_at(3047, 3199, 1024)
        for _ in range(10):
            tick_boat(raft, partial(is_sailable, loader))
        self.assertLess(max(z for _, z in hull_tiles(raft.hull, raft.fine_x, raft.fine_z, raft.angle)), 3201)
        self.assertEqual(raft.speed, 0)

    def test_wizards_tower_raft_cannot_cross_bridge_fixture(self):
        loader = load_map({(3111, z, 0): (6, True) for z in range(3183, 3200)},
                          (48, 49))
        raft = boat_at(3100.4296875, 3193.6640625, 1536)
        for _ in range(20):
            tick_boat(raft, partial(is_sailable, loader))
        self.assertLess(max(x for x, _ in hull_tiles(raft.hull, raft.fine_x, raft.fine_z, raft.angle)), 3111)
        self.assertEqual(raft.speed, 0)

    def test_wizards_tower_skiff_keeps_full_north_component(self):
        # rsprox 00983 via TSPS. Start before the west railing at x=3111.
        loader = load_map({(3111, z, 0): (6, True) for z in range(3183, 3200)},
                          (48, 49))
        skiff = boat_at(3108.25, 3186.5, 1408, BoatHull(256, 640), speed=320)
        start = skiff.fine_x, skiff.fine_z
        rider = SimpleNamespace(
            sailing_boat=skiff, worldentity_ride=(1, 3108, 3186, 0),
            build_center_x=3108, build_center_z=3186, varps=Mock(), username="Skiff",
        )
        with patch("api.sailing.boat_manager._flush_varps"):
            for tick in range(1, 6):
                integrate_boats([rider], tick, map_loader=loader)
                self.assertEqual((skiff.fine_x, skiff.fine_z), (start[0], start[1] + tick * 122))
                self.assertEqual(skiff.speed, 320)
        self.assertEqual(rider.worldentity_ride, (1, 3108, 3191, 0))

    def test_north_south_slide_wins_when_both_axes_are_clear(self):
        boat = boat_at(100.5, 100.5, 1280)
        boat.hull = BoatHull(64, 64)
        tick_boat(boat, lambda x, z, _level: (x, z) != (101, 101))
        self.assertEqual((boat.fine_x, boat.fine_z), (12864, 13000))
        self.assertEqual(boat.speed, 192)

    def test_turn_checks_newly_covered_tiles(self):
        boat = boat_at(100.5, 100.5, 0, speed=0)
        boat.target_angle = 1024
        tick_boat(boat, lambda x, z, _level: (x, z) != (101, 101))
        self.assertEqual(boat.angle, 0)
        tick_boat(boat, lambda _x, _z, _level: True)
        self.assertEqual(boat.angle, 128)

    def test_reverse_backs_off_an_overlap_without_moving_bow(self):
        boat = boat_at(100.5, 100.5, 1024, speed=64)
        boat.reverse = True
        boat.speed = 0
        tick_boat(boat, lambda _x, z, _level: z < 101)
        self.assertEqual((boat.fine_z, boat.angle), (12800, 1024))

    def test_cache_hulls_and_open_water_vectors(self):
        self.assertEqual(BoatHull.from_world_entity(WorldEntityType(3, bounds_width=384, bounds_height=1280, bounds_y=-256)),
                         BoatHull(384, 1280, offset_z=-256))
        self.assertEqual(angle_to_fine_delta(1408, 320), (296, 122))
        self.assertEqual(angle_to_fine_delta(1664, 192), (177, -73))


class SailingCycleTests(IsolatedAsyncioTestCase):
    async def test_boat_update_runs_between_player_main_and_logout(self):
        for guest_first in (False, True):
            with self.subTest(guest_first=guest_first):
                await self.check_boat_update(guest_first)

    async def check_boat_update(self, guest_first):
        from game_server import GameServer

        boat = boat_at(3039, 3200, 1536, speed=128)
        boat.speed = boat.target_speed = 0
        boat.at_helm = True
        boat.helm_ticks = 9
        rider = SimpleNamespace(
            username="rider", logged_in=True, fully_ready=True, sailing_boat=boat,
            worldentity_ride=(1, 3039, 3200, 0), build_center_x=3008,
            build_center_z=3200, varps=Mock(),
        )
        guest = Mock(spec=["username", "logged_in", "fully_ready", "worldentity_ride",
                           "build_center_x", "build_center_z"])
        guest.configure_mock(username="guest", logged_in=True, fully_ready=True,
                             worldentity_ride=rider.worldentity_ride,
                             build_center_x=3008, build_center_z=3200)
        record = BoatRecord(1, boat, rider, None, 0, 1, 1, b"", b"", Mock())
        record.guests.add(guest)

        async def player_main(session, tick):
            if session is rider:
                boat.target_speed = 128
                boat.acceleration = 128
                record.events_pending.append("deck change")

        def logout():
            self.assertEqual(rider.worldentity_ride, (1, 3040, 3200, 0))
            self.assertEqual(guest.worldentity_ride, rider.worldentity_ride)
            self.assertEqual(record.events_ready, ["deck change"])
            self.assertEqual(record.events_pending, ["helm animation"])

        map_loader = Mock(is_water=Mock(return_value=True))
        map_loader.collision.get.return_value = 0
        server = SimpleNamespace(
            instance_manager=None, ground_objs=None, live_boats={1: record},
            game_cycle=None, map_loader=map_loader, npc_world=Mock(), loc_world=Mock(),
            logout_process=Mock(process=logout), input_process=Mock(),
            main_process=Mock(process=player_main), post_tick_process=Mock(process=AsyncMock()),
            _players={1: rider, 2: guest}, login_process=None, bus=None, combat_system=None,
        )

        with (patch("engine.game_cycle.GameCycle.start", new_callable=AsyncMock),
              patch("api.sailing.boat_manager._flush_varps") as flush,
              patch("content.skills.sailing.sailing_helm._helm_keepalive",
                    side_effect=lambda _: record.events_pending.append("helm animation")),
              patch("content.skills.sailing.sailing_trim.trim_tick") as trim):
            await GameServer.start_tick_loop(server)
            with patch.object(server.game_cycle.player_shuffle._random, "shuffle",
                              side_effect=list.reverse if guest_first else None):
                await server.game_cycle.run_cycle()

        self.assertEqual(rider.pending_root_rebuild, (3040, 3200))
        self.assertEqual(guest.pending_root_rebuild, rider.pending_root_rebuild)
        self.assertEqual(map_loader.load_area.call_count, 2)
        self.assertEqual(boat.helm_ticks, 0)
        flush.assert_called_once_with(rider)
        trim.assert_called_once_with(rider)
        server.post_tick_process.process.assert_awaited_once_with(
            [guest, rider] if guest_first else [rider, guest], 1,
            server.npc_world.prepare_updates.return_value)
