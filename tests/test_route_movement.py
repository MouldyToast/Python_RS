"""Route and waypoint regressions from PlayerRouteRequestTest, PlayerMovementProcessorTest and ForcedWalkTest."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.game_process.player.player_movement_processor import PlayerMovementProcessor
from api.game_process.player.player_route_request_process import PlayerRouteRequestProcess
from api.player.player import Player
from api.player.protect.forced_walk import forced_walk, start_forced_walk
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.interfaces import InterfaceState
from engine.game.entity.pathing_entity import advance_active_coroutine, cancel_active_coroutine
from api.player.vars.player_common_var_extensions import ctrl_move_speed
from api.route.bound_validator import BoundValidator
from api.route.route_factory import RouteFactory
from api.route.step_factory import StepFactory
from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.loc.loc_info import LocInfo
from engine.game.map.collision.collision_flag_map_extensions import add_loc
from engine.game.movement.move_speed import MoveSpeed
from engine.game.movement.route_destination import RouteDestination
from engine.game.movement.route_request import RouteRequestCoord, RouteRequestLoc, RouteRequestPathingEntity
from engine.game.npc_world import Npc
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_processor import process_interaction
from engine.interact.interaction_state import InteractionState
from engine.map.coord_grid import CoordGrid
from engine.routefinder.flag.collision_flag import BLOCK_PLAYERS, LOC
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from game_server import PlayerSession
from or_cache.types.object_server_type import ObjectServerType
from tests.test_zone_player_map import world


class MovementTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.flags = self.graph.get(CollisionFlagMap)
        self.movement = self.graph.get(PlayerMovementProcessor)
        self.start = CoordGrid.from_coords(3200, 3200, 2)
        self.flags.allocate_if_absent(*self.start)
        self.player = Player()
        self.player.coords = self.start
        self.player.current_map_clock = self.player.processed_map_clock = 0

    def tick(self):
        self.player.previous_coords = self.player.coords
        self.player.processed_map_clock = self.player.current_map_clock
        self.movement.process(self.player)
        self.player.current_map_clock += 1

    def test_speeds_and_waypoint_order(self):
        self.assertEqual([(s.name, s.steps, s.process_route_destination) for s in MoveSpeed], [
            ("Stationary", 127, False), ("Crawl", 0, True), ("Walk", 1, True), ("Run", 2, True),
        ])
        route = RouteDestination()
        self.assertTrue(route.is_empty())
        self.assertIsNone(route.peek_first())
        self.assertIsNone(route.poll_first())
        self.assertIsNone(route.peek_last())
        self.assertIsNone(route.last_or_null())
        route += self.start
        route += (self.start.translate_x(i) for i in (1, 2))
        self.assertEqual(route.size, 3)
        self.assertTrue(route.is_not_empty())
        self.assertEqual(route.last_or_null(), self.start.translate_x(2))
        snapshot = route.to_list()
        self.assertEqual(route.poll_first(), self.start)
        self.assertEqual(route.peek_first(), self.start.translate_x(1))
        route.clear()
        self.assertEqual(len(snapshot), 3)
        self.assertTrue(route.is_empty())

    def test_walk_replaces_waypoints_only_abort_cancels_request_and_bypass(self):
        p = self.player
        original = p.route_destination
        self.assertIs(p.move_speed, MoveSpeed.Stationary)
        self.assertIs(p.cached_move_speed, MoveSpeed.Stationary)
        request = RouteRequestCoord(self.start.translate_x(2), True)
        p.route_request = request
        p.forced_route = True
        p.temp_move_speed = p.cached_move_speed = MoveSpeed.Run
        original.add(self.start.translate_z(2))
        p.walk(self.start)
        self.assertTrue(original.is_empty())
        self.assertFalse(p.is_busy2)
        self.assertIsNone(p.temp_move_speed)
        self.assertIs(p.move_speed, MoveSpeed.Walk)
        self.assertIs(p.cached_move_speed, MoveSpeed.Run)
        self.assertTrue(p.forced_route)
        self.assertIs(p.route_request, request)
        p.walk(self.start.translate_level(1))
        self.assertEqual(original.to_list(), [self.start.translate_level(1)])
        p.walk(self.start.translate_z(1))
        self.assertTrue(p.is_busy2)
        self.assertIs(p.route_destination, original)
        self.assertEqual(original.to_list(), [self.start.translate_z(1)])
        p.temp_move_speed = MoveSpeed.Walk
        p.abort_route()
        self.assertIsNone(p.route_request)
        self.assertIsNone(p.temp_move_speed)
        self.assertFalse(p.forced_route)
        self.assertTrue(original.is_empty())
        self.assertIs(p.move_speed, MoveSpeed.Walk)
        self.assertIs(p.cached_move_speed, MoveSpeed.Run)

    def test_session_player_and_npc_state_is_transient_and_isolated(self):
        s = PlayerSession("runner", 1, None, None, None, Mock(), player_info_state=Mock())
        npc = Npc(2, 42, SimpleNamespace(size=2), 3200, 3200, 0)
        saved = json.dumps(s.player.to_save_dict())
        s.walk(s.coords.translate_x(2))
        s.route_request = RouteRequestPathingEntity(npc.avatar)
        s.temp_move_speed = MoveSpeed.Crawl
        s.forced_route = True
        s.follow_coord = s.coords
        self.assertNotIn("route_request", vars(s))
        self.assertIs(s.route_request, s.player.route_request)
        self.assertIs(s.route_destination, s.player.route_destination)
        self.assertTrue(npc.route_destination.is_empty())
        npc.route_destination.add(npc.coords)
        npc.abort_route()
        self.assertTrue(s.player.route_destination.is_not_empty())
        self.assertEqual(json.dumps(s.player.to_save_dict()), saved)
        telejump(s, 3210, 3220, 1)
        self.assertEqual(s.coords, CoordGrid.from_coords(3210, 3220, 1))
        self.assertIsNone(s.player.route_request)
        self.assertIsNone(s.temp_move_speed)
        self.assertIs(s.move_speed, MoveSpeed.Stationary)
        self.assertFalse(s.forced_route)
        self.assertTrue(s.route_destination.is_empty())
        s.player_info_state.set_temp_move_speed.assert_called_once_with(127)

    def test_live_avatar_request_and_temporary_walk_until_final_step(self):
        target = PathingEntityAvatar(1, self.start.translate_z(1))
        p = self.player
        p.running = True
        p.route_request = RouteRequestPathingEntity(target)
        target.coords = self.start.translate_z(7)
        p.temp_move_speed = MoveSpeed.Walk
        for i in range(1, 7):
            self.tick()
            self.assertEqual(p.coords, self.start.translate_z(i))
            self.assertIsNone(p.route_request)
            self.assertIs(p.cached_move_speed, MoveSpeed.Walk)
            if i < 6:
                self.assertIs(p.temp_move_speed, MoveSpeed.Walk)
                self.assertEqual(p.route_destination.peek_last(), target.coords.translate_z(-1))
        self.assertIsNone(p.temp_move_speed)
        self.assertTrue(p.route_destination.is_empty())
        self.assertTrue(p.running)

    def test_odd_run_caches_intermediate_tile_and_downgrades_last_step(self):
        p = self.player
        p.route_request = RouteRequestCoord(self.start.translate_x(3))
        p.temp_move_speed = MoveSpeed.Run
        p.logged_in = True
        phase = PlayerRouteRequestProcess(self.movement, Mock())
        phase.process([p])
        self.assertIsNotNone(p.route_request)
        self.tick()
        self.assertEqual((p.pending_step_count, p.last_processed_coord), (2, self.start.translate_x(1)))
        phase.process([p])
        self.assertEqual(p.follow_coord, self.start.translate_x(1))
        self.tick()
        self.assertEqual((p.pending_step_count, p.move_speed), (1, MoveSpeed.Walk))
        self.assertIs(p.cached_move_speed, MoveSpeed.Run)
        self.assertIsNone(p.temp_move_speed)
        self.assertFalse(p.running)

    def test_empty_resolved_route_is_not_retried(self):
        p = self.player
        p.logged_in = True
        p.walk(self.start.translate_x(3))
        p.route_request = RouteRequestCoord(self.start, True)
        p.temp_move_speed = MoveSpeed.Run
        factory = self.movement.route_factory
        with patch.object(factory, "create", wraps=factory.create) as create:
            PlayerRouteRequestProcess(self.movement, Mock()).process([p])
            self.assertIsNone(p.route_request)
            self.assertTrue(p.route_destination.is_empty())
            self.assertIs(p.temp_move_speed, MoveSpeed.Run)
            self.tick()
            self.tick()
            self.assertIsNone(p.temp_move_speed)
            create.assert_called_once()

    def test_rotated_loc_uses_raw_dimensions_and_approach_bits(self):
        info = LocInfo.from_parts(self.start.translate(3, 5), 42, 10, 1)
        definition = ObjectServerType(42, width=2, length=3, force_approach_flags=0x11)
        add_loc(self.flags, info, definition)
        for req in (RouteRequestLoc.from_type(info, definition), RouteRequestLoc.from_info(info, 2, 3, 0x11)):
            self.assertEqual((req.destination, req.width, req.length, req.shape, req.angle,
                              req.force_approach_flags, req.client_request),
                             (info.coords, 2, 3, 10, 1, 0x11, False))
        self.player.route_request = req
        for _ in range(12):
            self.tick()
        validator = self.graph.get(BoundValidator)
        self.assertTrue(validator.touches(self.player.avatar, info, definition))
        self.assertFalse(validator.collides(self.player.avatar, info, definition))
        self.assertTrue(self.player.route_destination.is_empty())

    def test_nearest_alternative_measures_distance_to_rotated_rectangle(self):
        # Only the north row is open. The closest equally valid tile is the east end.
        for x in range(3200, 3208):
            for z in range(3200, 3207):
                self.flags.add(x, z, 2, LOC)
        self.player.coords = self.start.translate(7, 7)
        req = RouteRequestLoc(self.start.translate(1, 2), 1, 5, 10, 1, 0)
        route = self.movement.route_factory.create(self.player.avatar, req)
        self.assertTrue(route.alternative)
        self.assertTrue(route.success)
        self.assertEqual(route[-1].packed, self.start.translate(5, 7).packed)

    def test_forced_crossing_and_world_isolation(self):
        p = self.player
        other = world()
        for cls in (StepFactory, RouteFactory):
            self.assertIs(self.graph.get(cls), self.graph.get(cls))
            self.assertIsNot(self.graph.get(cls), other.get(cls))
        p.running = True
        corner = self.start.translate_x(1)
        end = corner.translate_z(2)
        self.flags.add(*corner, BLOCK_PLAYERS)
        p.walk(corner)
        self.tick()
        self.assertEqual(p.coords, self.start)
        other.get(PlayerMovementProcessor).process(p)
        self.assertEqual(p.coords, self.start)
        other.get(CollisionFlagMap).allocate_if_absent(*self.start)
        other.get(PlayerMovementProcessor).process(p)
        self.assertEqual(p.coords, corner)
        p.coords = self.start
        p.route_request = RouteRequestCoord(self.start.translate_z(1))
        start_forced_walk(p, [corner, end])
        self.assertIsNone(p.route_request)
        for tile in (corner, corner.translate_z(1), end):
            self.tick()
            self.assertEqual(p.coords, tile)
        self.assertTrue(p.running)
        self.assertFalse(p.forced_route)
        self.assertIsNone(p.temp_move_speed)
        p.walk(corner)
        with self.assertRaises(ValueError):
            start_forced_walk(p, [corner.translate_level(-1)])
        self.assertEqual(p.route_destination.peek_first(), corner)

    def test_crawl_timing_and_run_energy_units(self):
        p = self.player
        p.run_energy = 0.99
        self.assertIs(ctrl_move_speed(p), MoveSpeed.Walk)
        p.run_energy = 1
        self.assertIs(ctrl_move_speed(p), MoveSpeed.Run)
        p.varps = PlayerVarps(VarbitStore())
        p.varps.set_varp(173, 2)
        p.route_request = RouteRequestCoord(self.start.translate_z(3))
        for expected in (1, 1, 2, 2, 3):
            self.tick()
            self.assertEqual(p.coords, self.start.translate_z(expected))
            self.assertIs(p.move_speed, MoveSpeed.Crawl)

    def test_protected_walk_delay_and_short_run(self):
        p = self.player
        p.ui = InterfaceState()
        launcher = ProtectedAccessLauncher()
        launcher.launch(p, lambda access: access.player_run(self.start.translate_x(3)))
        self.assertIsNone(p.active_coroutine)
        self.assertIs(p.move_speed, MoveSpeed.Run)
        launcher.launch(p, lambda access: access.player_walk(self.start.translate(3, 2)))
        self.assertEqual(p.delay, 2)
        self.assertIs(p.move_speed, MoveSpeed.Walk)
        p.processed_map_clock = p.current_map_clock = 2
        advance_active_coroutine(p)
        self.assertIsNone(p.active_coroutine)
        launcher.launch(p, lambda access: access.player_run_with_min_delay(p.coords))
        self.assertEqual(p.delay, 3)
        self.assertTrue(p.route_destination.is_empty())

    def test_protected_crossing_cleanup_on_cancel_and_timeout(self):
        p = self.player
        p.ui, p.player_info_state = InterfaceState(), Mock()
        dest = self.start.translate_x(5)
        launcher = ProtectedAccessLauncher()
        launcher.launch(p, lambda access: forced_walk(access, dest, 5))
        self.tick()
        self.assertTrue(p.forced_route)
        cancel_active_coroutine(p)
        self.assertFalse(p.forced_route)
        self.assertTrue(p.route_destination.is_empty())
        self.assertIsNone(p.temp_move_speed)
        self.assertEqual(p.coords, self.start.translate_x(1))
        p.player_info_state.set_teleport.assert_not_called()
        p.processed_map_clock = p.current_map_clock = 1
        launcher.launch(p, lambda access: forced_walk(access, [dest], 1))
        for cycle in (2, 3, 4):
            p.processed_map_clock = p.current_map_clock = cycle
            advance_active_coroutine(p)
        self.assertEqual(p.coords, dest)
        self.assertFalse(p.forced_route)
        self.assertIsNone(p.active_coroutine)
        p.player_info_state.set_teleport.assert_called_once_with(4, 0, 0)

    def test_approach_suspends_route_then_restores_only_for_continuation(self):
        p = self.player
        dest = self.start.translate_x(3)
        for replace in (False, True):
            p.walk(dest)
            p.temp_move_speed = MoveSpeed.Walk
            intent = InteractionState("loc", 1, "op", 42, target_x=dest.x, target_z=dest.z,
                                      has_ap_trigger=True, ap_range=5, approach_event="approach")
            p.interaction = intent
            replacement = InteractionState("loc", 2, "op", 43)

            def approach(event, key, **kwargs):
                self.assertEqual((event, key), ("approach", 42))
                self.assertTrue(p.route_destination.is_empty())
                self.assertIsNone(p.temp_move_speed)
                if replace:
                    p.interaction = replacement
                    p.walk(dest)
                else:
                    intent.set_ap_range(-1)

            movement = Mock()
            process_interaction(p, movement, Mock(publish=approach), 1)
            if replace:
                self.assertIs(p.interaction, replacement)
                self.assertTrue(p.route_destination.is_empty())
                movement.process.assert_not_called()
            else:
                self.assertIs(p.interaction, intent)
                self.assertIs(p.temp_move_speed, MoveSpeed.Walk)
                self.assertEqual(p.route_destination.peek_last(), dest)
                movement.process.assert_called_once_with(p)

    def test_walk_only_and_frozen_hold_the_same_route(self):
        p = self.player
        p.running = True
        p.varps = PlayerVarps(VarbitStore())
        p.varps.set_server_varp(65516, 1 << 9)
        p.combat = SimpleNamespace(frozen_until=1)
        p.route_request = RouteRequestCoord(self.start.translate_x(3))
        self.tick()
        self.assertEqual(p.coords, self.start)
        self.assertTrue(p.route_destination.is_not_empty())
        self.tick()
        self.assertEqual(p.coords, self.start.translate_x(1))
        self.assertIs(p.move_speed, MoveSpeed.Walk)
        self.assertIs(p.cached_move_speed, MoveSpeed.Run)
