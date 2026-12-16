"""RouteModule, StepValidator and the pinned OpenRune LongRouteTest maze."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from api.combat.combat_scripts.combat_nvp import _npc_chase_step
from api.route.ray_cast_factory import RayCastFactory
from api.route.ray_cast_validator import RayCastValidator
from api.route.route_factory import RouteFactory
from api.route.step_factory import StepFactory
from content.skills.sailing.sailing_shipyard import _shipyard_exit_tile
from content.pets.pet import PetScript, PetState
from content.skills.hunter.hunter import HunterPlugin
from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.movement.move_restrict import collision_strategy
from engine.game.movement.route_request import RouteRequestCoord, RouteRequestLoc, RouteRequestPathingEntity
from engine.game.npc_type_decoder import NpcTypeData
from engine.game.npc_world import NpcWorld
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from engine.routefinder.flag import collision_flag as flags
from engine.routefinder.ray_cast import RayCast
from engine.routefinder.route_coordinates import RouteCoordinates
from engine.routefinder.route_finding import RouteFinding
from engine.routefinder.step_validator import StepValidator
from or_cache.types.move_restrict import MoveRestrict
from tests.test_zone_player_map import world


class RouteValidationTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.map = self.graph.get(CollisionFlagMap)
        self.steps = self.graph.get(StepFactory)
        self.source = CoordGrid.from_coords(3202, 3202, 2)
        self.map.allocate_if_absent(*self.source)

    def test_page_copy_shares_tiles_but_not_allocation_or_reset(self):
        other = CollisionFlagMap()
        other.set(63, 63, 2, flags.LOC)
        other.copy_from(self.map)
        self.assertFalse(other.is_zone_allocated(63, 63, 2))
        self.map.add(*self.source, flags.ROOF)
        self.assertEqual(other.get(*self.source), flags.ROOF)
        for tile in ((3200, 3208, 2), (3208, 3200, 2), (3264, 3200, 2), (3200, 3200, 3)):
            self.map.set(*tile, flags.LOC)
            self.assertEqual(other.get(*tile), -1)
        other.deallocate_if_present(*self.source)
        self.assertEqual(self.map.get(*self.source), flags.ROOF)
        other.allocate_if_absent(*self.source)
        self.map.reset()
        self.assertEqual(other.get(*self.source), 0)
        self.assertEqual(self.map.zone_count, 0)

    def test_strategies_preserve_walls_floor_roof_and_both_projectile_layers(self):
        for tile, allowed in (
            (0, (0, 2, 4, 6, 7)),
            (flags.ROOF, (0, 2, 3, 6, 7)),
            (flags.BLOCK_WALK, (1, 2, 7)),
            (flags.BLOCK_WALK | flags.WALL_WEST, (2, 7)),
            (flags.BLOCK_WALK | flags.GROUND_DECOR, (2, 7)),
            (flags.LOC | flags.LOC_PROJ_BLOCKER, (7,)),
        ):
            for restriction in MoveRestrict:
                strategy = collision_strategy(restriction)
                self.assertEqual(strategy is not None and strategy.can_move(tile, flags.BLOCK_EAST),
                                 restriction.id in allowed, (tile, restriction))
        for bit in range(9):
            for layer in (0, 22):
                mask = 1 << (bit + layer)
                strategies = CollisionStrategy.LineOfSight
                self.assertFalse(strategies.can_move(1 << (bit + 9), mask))
                self.assertTrue(strategies.can_move(mask, mask))

    def test_swept_edges_include_intermediate_tiles_for_every_size(self):
        validator = StepValidator(self.map)
        for size in (1, 2, 3, 5):
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                args = (2, 3202, 3202, dx, dz, size, flags.BLOCK_NPCS)
                self.assertTrue(validator.can_travel(*args))
                edge = set()
                if dx:
                    edge.update((size if dx > 0 else -1, i) for i in range(size) if 0 <= i-dz < size or size == 1)
                if dz:
                    edge.update((i, size if dz > 0 else -1) for i in range(size) if 0 <= i-dx < size or size == 1)
                if dx and dz:
                    edge.add((size if dx > 0 else -1, size if dz > 0 else -1))
                for offset in edge:
                    tile = self.source.translate(*offset)
                    self.map.set(*tile, flags.BLOCK_NPCS)
                    self.assertFalse(validator.can_travel(*args), (size, dx, dz, offset))
                    self.assertTrue(validator.can_travel(*args, CollisionStrategy.NoClip))
                    self.map.set(*tile, 0)
        for delta in ((0, 0), (0, 2), (-1, 2)):
            with self.assertRaises(ValueError):
                validator.can_travel(2, 3202, 3202, *delta)

    def test_layer_selection_and_strategy_propagation(self):
        for size in (1, 2, 4):
            dest = self.source.translate_x(1)
            contact = self.source.translate_x(size)
            avatar = PathingEntityAvatar(size, self.source)
            route_layer = RouteFinding(self.map, use_route_blocker_flags=True)
            factory = self.graph.get(RouteFactory)
            for mask, blocked in ((flags.LOC, False), (flags.LOC_ROUTE_BLOCKER, True),
                                  (flags.BLOCK_WALK, True), (flags.GROUND_DECOR, True)):
                self.map.set(*contact, mask)
                route = route_layer.find_route(2, 3202, 3202, 3203, 3202, src_size=size, move_near=False)
                self.assertEqual(route.failed, blocked)
                ordinary = factory.create(avatar, dest)
                self.assertEqual(ordinary.alternative, mask != flags.LOC_ROUTE_BLOCKER)
                self.assertFalse(factory.create(avatar, dest, CollisionStrategy.NoClip).alternative)
                self.assertEqual(self.steps.create_path(self.source, dest, size, collision=CollisionStrategy.NoClip),
                                 [dest])
            self.map.set(*contact, 0)

    def test_instant_destinations_use_live_geometry_and_packed_level(self):
        avatar = PathingEntityAvatar(1, self.source)
        target = PathingEntityAvatar(2, self.source)
        request = RouteRequestPathingEntity(target)
        for dx, dz, x, z in ((-5, 0, -1, 0), (0, 5, 0, 2), (5, 0, 2, 0), (0, -5, 0, -1)):
            avatar.coords = target.coords.translate(dx, dz)
            self.assertEqual(self.steps.instant_destination(request, avatar),
                             CoordGrid.from_coords(3202+x, 3202+z))
        target.coords = target.coords.translate_z(1)
        self.assertEqual(self.steps.instant_destination(request, avatar), CoordGrid.from_coords(3202, 3202))
        rotated = RouteRequestLoc(self.source, 1, 4, 10, 1, 0)
        avatar.coords = self.source.translate_x(7)
        self.assertEqual(self.steps.instant_destination(rotated, avatar), CoordGrid.from_coords(3206, 3202))
        self.assertEqual(self.steps.instant_destination(RouteRequestCoord(self.source), avatar), self.source)
        self.assertEqual(RouteFinding.naive_destination(0, 4, 2, 2, 0, 4, 1, 1),
                         RouteCoordinates.from_coords(0, 5))

    def test_shared_origin_requires_exclusive_contact(self):
        for size in (1, 2, 3):
            avatar = PathingEntityAvatar(size, self.source)
            route = self.graph.get(RouteFactory).create(avatar, PathingEntityAvatar(1, self.source))
            self.assertTrue(route.success)
            self.assertFalse(route.alternative)
            self.assertEqual(len(route), 1)
            self.assertEqual((route[-1].x, route[-1].z), (3201 if size == 1 else 3203, 3202))

    def test_long_route_limit_and_nearest_alternative(self):
        for x in range(3184, 3264):
            for z in range(3184, 3264):
                self.map.set(x, z, 0, flags.LOC)
        for row in range(17):
            z = 3200 + row * 2
            for x in range(3200, 3207):
                self.map.set(x, z, 0, 0)
            if row < 16:
                self.map.set(3200 if row % 2 else 3206, z+1, 0, 0)
        finder = RouteFinding(self.map)
        args = (0, 3200, 3200, 3206, 3232)
        full = finder.find_route(*args)
        self.assertGreater(len(full), 25)
        self.assertEqual(full[-1], RouteCoordinates.from_coords(3206, 3232))
        self.assertEqual(finder.find_route(*args, max_waypoints=25).waypoints, full[:25])
        self.map.set(3206, 3232, 0, flags.LOC)
        self.assertTrue(finder.find_route(*args, move_near=False).failed)
        near = finder.find_route(*args)
        self.assertTrue(near.success and near.alternative)
        # The 100-step cutoff excludes later rows, even though the full search reached them.
        self.assertEqual(near[-1], RouteCoordinates.from_coords(3203, 3224))

    def test_npc_restrictions_and_chase(self):
        types = {i: NpcTypeData(i, move_restrict=i) for i in range(8)}
        npcs = NpcWorld(self.map, npc_types=types)
        server = SimpleNamespace(npc_world=npcs)
        player = SimpleNamespace(cur_x=3205, cur_z=3202)
        end = self.source.translate_x(1)
        for restriction in MoveRestrict:
            npcs._spawn(restriction.id, *self.source)
            npc = npcs.get(restriction.id+1)
            self.assertIs(npc.move_restrict, restriction)
            self.map.set(*end, flags.BLOCK_NPCS | (flags.BLOCK_WALK if restriction is MoveRestrict.Blocked else 0))
            _npc_chase_step(server, player, npc, 1, self.steps)
            moves = restriction in (MoveRestrict.Blocked, MoveRestrict.PassThru,
                                    MoveRestrict.NoClip, MoveRestrict.BlockedNormal)
            self.assertEqual(npc.coords, end if moves else self.source, restriction)
        self.map.set(*end, flags.LOC)
        npc.move_restrict = MoveRestrict.PassThru
        self.assertEqual(self.steps.validated_npc(npc, self.source, end, npc.collision_strategy), CoordGrid.NULL)

    def test_pet_and_hunter_use_the_world_step_factory_and_the_same_npc_footprint(self):
        npcs = NpcWorld(self.map)
        npcs._spawn(42, *self.source)
        npc = npcs.get(1)
        server = SimpleNamespace(npc_world=npcs)
        pet = self.graph.get(PetScript)
        hunter = self.graph.get(HunterPlugin)
        self.assertIs(pet.steps, self.steps)
        self.assertIs(hunter.steps, self.steps)
        pet.server = hunter.server = server
        player = SimpleNamespace(_pet=PetState(npc_index=1), cur_x=3206, cur_z=3204)
        self.map.set(3203, 3203, 2, flags.LOC)
        pet._on_tick(player)
        self.assertEqual(npc.coords, self.source.translate_x(1))
        self.assertTrue(hunter._step_toward(npc, 3206, 3204))
        self.assertEqual(npc.coords, self.source.translate_x(2))
        npc.move_restrict = MoveRestrict.NoMove
        self.assertFalse(hunter._step_toward(npc, 3206, 3204))
        pet._on_tick(player)
        self.assertEqual(npc.coords, self.source.translate_x(2))

    def test_shipyard_exit_uses_a_single_tile_with_extra_occupancy_mask(self):
        with patch("engine.map.map_loader.ArchiveIndex.parse"):
            loader = GameMapLoader(None, collision=self.map)
        self.map.set(*self.source, flags.LOC)
        self.map.set(*self.source.translate_x(-1), flags.BLOCK_NPCS)
        self.assertFalse(loader.can_travel(2, 3202, 3202, -1, 0, extra_flag=flags.BLOCK_NPCS))
        self.assertEqual(_shipyard_exit_tile(SimpleNamespace(map_loader=loader), tuple(self.source)),
                         (3203, 3202, 2))


class RayCastTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.map = self.graph.get(CollisionFlagMap)
        self.rays = self.graph.get(RayCastFactory)
        self.check = self.graph.get(RayCastValidator)
        self.source = CoordGrid.from_coords(3202, 3202, 2)
        self.map.allocate_if_absent(*self.source)

    def test_world_binding_and_preconditions(self):
        other = world()
        for cls in (RayCastFactory, RayCastValidator):
            self.assertIs(self.graph.get(cls), self.graph.get(cls))
            self.assertIsNot(self.graph.get(cls), other.get(cls))
        end = self.source.translate_x(2)
        self.assertTrue(self.check.has_line_of_walk(self.source, end))
        self.assertFalse(other.get(RayCastValidator).has_line_of_walk(self.source, end))
        for fn in (self.rays.create_line_of_sight, self.rays.create_line_of_walk,
                   self.check.has_line_of_sight, self.check.has_line_of_walk):
            with self.assertRaises(ValueError):
                fn(self.source, end.translate_level(1))
            for dims in (dict(dest_width=-1), dict(dest_length=0)):
                with self.assertRaises(ValueError):
                    fn(self.source, end, **dims)

    def test_overlap_precedes_source_check_and_endpoint_exceptions_only_apply_to_sight(self):
        start, end = self.source, self.source.translate_x(2)
        self.map.add(*start, flags.LOC)
        self.assertIs(self.rays.create_line_of_sight(start, start), RayCast.SUCCESS_NOCOORDS)
        self.assertIs(self.rays.create_line_of_sight(start, end), RayCast.FAILED)
        self.assertTrue(self.check.has_line_of_walk(start, end))
        self.map.set(*start, 0)
        self.map.add(*end, flags.LOC | flags.LOC_PROJ_BLOCKER | flags.BLOCK_PLAYERS)
        self.assertTrue(self.check.has_line_of_sight(start, end, extra_flag=flags.BLOCK_PLAYERS))
        self.assertFalse(self.check.has_line_of_walk(start, end))
        self.map.add(*end, flags.WALL_WEST_PROJ_BLOCKER)
        partial = self.rays.create_line_of_sight(start, end, extra_flag=flags.BLOCK_PLAYERS)
        self.assertTrue(partial.alternative)
        self.assertFalse(partial.success)
        self.assertEqual([tuple(tile) for tile in partial], [(3203, 3202, 2)])
        self.map.set(*start.translate_x(1), flags.BLOCK_PLAYERS)
        self.assertIs(self.rays.create_line_of_sight(start, end, extra_flag=flags.BLOCK_PLAYERS), RayCast.FAILED)
        self.map.set(*end, flags.LOC)
        self.assertIs(self.rays.create_line_of_sight(end, start, src_width=2, dest_width=3),
                      RayCast.SUCCESS_NOCOORDS)

    def test_crossings_and_nearest_edges_in_both_directions(self):
        start = self.source
        dest = start.translate(5, 4)
        forward = self.rays.create_line_of_walk(start, dest, src_width=3, src_length=2)
        self.assertEqual([tuple(c) for c in forward], [
            (3204, 3204, 2), (3205, 3204, 2), (3205, 3205, 2),
            (3206, 3205, 2), (3206, 3206, 2), (3207, 3206, 2),
        ])
        reverse = self.rays.create_line_of_sight(dest, start, dest_width=3, dest_length=2)
        self.assertEqual([tuple(c) for c in reverse], [
            (3207, 3205, 2), (3206, 3205, 2), (3206, 3204, 2),
            (3205, 3204, 2), (3205, 3203, 2), (3204, 3203, 2),
        ])
        self.map.add(3205, 3204, 2, flags.WALL_WEST)
        clipped = self.rays.create_line_of_walk(start, dest, src_width=3, src_length=2)
        self.assertEqual(clipped.coordinates, forward[:1])
        self.assertTrue(clipped.alternative)
        self.assertFalse(self.check.has_line_of_walk(start, dest, src_width=3, src_length=2))

    def test_each_octant_stops_at_the_first_obstacle(self):
        start = CoordGrid.from_coords(3203, 3203, 2)
        for dx, dz in ((3, 1), (1, 3), (-3, 1), (-1, 3), (-3, -1), (-1, -3), (3, -1), (1, -3)):
            end = start.translate(dx, dz)
            for create, validate, mask in (
                (self.rays.create_line_of_walk, self.check.has_line_of_walk, flags.GROUND_DECOR),
                (self.rays.create_line_of_sight, self.check.has_line_of_sight, flags.LOC_PROJ_BLOCKER),
            ):
                ray = create(start, end)
                self.assertEqual(len(ray), 4)
                self.assertEqual(ray[-1].packed, end.packed)
                self.assertTrue(ray.success and not ray.alternative)
                for i, tile in enumerate(ray[:-1]):
                    self.map.add(*tile, mask)
                    blocked = create(start, end)
                    self.assertFalse(validate(start, end))
                    self.assertFalse(blocked.success)
                    self.assertEqual(blocked.coordinates, ray[:i])
                    self.assertEqual(blocked.alternative, i > 0)
                    self.map.remove(*tile, mask)
