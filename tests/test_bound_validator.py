from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from api.game_process.player.player_input_process import PlayerInputProcess
from api.player.player import Player
from api.route.bound_validator import BoundValidator
from engine.game.entity.npc_avatar import NpcAvatar
from engine.game.entity.player_avatar import PlayerAvatar
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.loc.loc_info import LocInfo
from engine.game.map_clock import MapClock
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.npc_world import NpcWorld
from engine.game.obj.obj import Obj
from engine.game.obj.obj_entity import ObjEntity
from engine.game.obj.obj_scope import ObjScope
from engine.map.coord_grid import CoordGrid
from or_cache.codec.osrs.impl.object_server_codec import ObjectServerCodec
from engine.map.util.bounds import Bounds
from engine.routefinder.flag.collision_flag import LOC, WALL_EAST, WALL_WEST
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.util.rotations import Rotations
from game_server import PlayerSession
from tests.test_zone_player_map import world


class AvatarTests(TestCase):
    def test_input_snapshot_and_teleport_keep_the_plane_and_session_in_sync(self):
        session = PlayerSession("alice", 2, None, None, None, None, player_info_state=Mock())
        player = session.player
        self.assertIsInstance(player.avatar, PlayerAvatar)
        self.assertEqual(player.previous_coords, CoordGrid.ZERO)
        player.display_name = "Alice"
        self.assertEqual((player.avatar.name, session.username), ("Alice", "alice"))
        player.coords = start = CoordGrid.from_coords(3201, 3200, 2)
        PlayerInputProcess(MapClock(7), None, None, None, None, None).process(session)
        self.assertEqual(player.previous_coords, start)
        telejump(session, 3210, 3211, 3)
        self.assertEqual(tuple(player.avatar.coords), (3210, 3211, 3))
        self.assertEqual((session.prev_x, session.prev_z), (3201, 3200))
        self.assertEqual(player.previous_coords, start)
        session.player_info_state.set_teleport.assert_called_once_with(9, 11, 1)
        player.x = 3212
        session.cur_z = 3213
        self.assertEqual((session.cur_x, player.z), (3212, 3213))
        self.assertTrue({"cur_x", "cur_z", "cur_level", "prev_x", "prev_z"}.isdisjoint(vars(player)))
        self.assertTrue({"avatar", "coords", "previous_coords"}.isdisjoint(player.to_save_dict()))

    def test_npc_movement_size_and_distance(self):
        npcs = NpcWorld()
        npcs._spawn(42, 3200, 3200, 1, stationary=True)
        npc = npcs.get(1)
        player = Player(cur_x=3204, cur_z=3201, cur_level=1)
        self.assertIsInstance(npc.avatar, NpcAvatar)
        self.assertEqual(player.distance_to(npc), 4)
        npcs.pre_tick(6)
        npcs.process_tick()
        npcs.step_npc(npc, 1, 0)
        npc.defn = SimpleNamespace(size=3)
        self.assertEqual(npc.bounds(), Bounds.from_coords(3201, 3200, 1, 3))
        self.assertTrue(player.is_within_distance(npc, 1))
        self.assertEqual(player.distance_to(npc.coords, 3, 3), 1)
        npcs.telejump(npc, 3222, 3218)
        self.assertEqual(tuple(npc.coords), (3222, 3218, 1))
        self.assertEqual(tuple(npc.previous_coords), (3200, 3200, 1))
        npc.level = 2
        self.assertFalse(player.is_within_distance(npc, 99))
        with self.assertRaises(ValueError):
            player.distance_to(npc)


class BoundValidatorTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.flags = self.graph.get(CollisionFlagMap)
        self.validator = self.graph.get(BoundValidator)
        self.base = CoordGrid.from_coords(3203, 3203, 1)
        self.flags.allocate_if_absent(*self.base)
        self.source = PlayerAvatar()
        self.source.coords = self.base.translate_x(-1)

    def test_world_local_collision_and_exclusive_touch(self):
        other = world()
        other.get(CollisionFlagMap).allocate_if_absent(*self.base)
        self.assertIs(self.validator, self.graph.get(BoundValidator))
        self.assertIsNot(self.validator, other.get(BoundValidator))
        target = NpcAvatar(2, self.base)
        self.assertFalse(self.validator.collides(self.source, target))
        self.assertTrue(self.validator.touches(self.source, target))
        self.flags.add(*self.source.coords, WALL_EAST)
        self.assertFalse(self.validator.touches(self.source, target))
        self.assertTrue(other.get(BoundValidator).touches(self.source, target))
        self.source.coords = self.base.translate(1, 1)
        self.assertTrue(self.validator.collides(self.source, target))
        self.assertFalse(self.validator.touches(self.source, target))
        self.source.coords = self.base.translate(-1, -1)
        self.assertFalse(self.validator.touches(self.source, target))
        target.level = 2
        for check in (self.validator.touches, self.validator.collides):
            with self.assertRaises(ValueError):
                check(self.source, target)

    def test_large_actor_checks_the_entire_shared_edge(self):
        source = NpcAvatar(3, self.base.translate(-3, -1))
        target = NpcAvatar(2, self.base)
        self.flags.add(*self.base, WALL_WEST)
        self.assertTrue(self.validator.touches(source, target))
        self.flags.add(*self.base.translate_z(1), WALL_WEST)
        self.assertFalse(self.validator.touches(source, target))
        source.x += 1
        self.assertTrue(self.validator.collides(source, target))
        self.assertFalse(self.validator.touches(source, target))

    def test_loc_type_rotations_and_blocked_sides(self):
        # Loc width, length, clip mask and end opcodes from the 243 decoder.
        loc_type = ObjectServerCodec().decode(1571, bytes([14, 2, 15, 3, 69, 1, 0]))
        for angle in range(4):
            info = LocInfo.from_parts(self.base, 1571, 10, angle)
            loc = BoundLocInfo.from_type(info, loc_type)
            w, h = ((2, 3), (3, 2))[angle % 2]
            self.assertEqual(loc.bounds(), Bounds.from_coord_grid(self.base, w, h))
            self.assertEqual(loc.adjusted_centre, self.base.translate(w // 2, h // 2))
            self.assertEqual(Rotations.rotate(angle, 0x11), 1 << angle)
            for side, offset in enumerate(((0, h), (w, 0), (0, -1), (-1, 0))):
                self.source.coords = self.base.translate(*offset)
                self.assertEqual(self.validator.touches(self.source, loc), side != angle)
                self.assertEqual(self.validator.touches(self.source, info, loc_type), side != angle)
                self.assertFalse(self.validator.collides(self.source, info, loc_type))
            self.source.coords = self.base.translate(w - 1, h - 1)
            self.assertTrue(self.validator.collides(self.source, loc))
            self.assertTrue(self.validator.touches(self.source, loc))
            self.assertEqual(Player(cur_x=self.source.x, cur_z=self.source.z, cur_level=1).distance_to(loc), 0)
        self.source.level = 0
        with self.assertRaises(ValueError):
            self.validator.collides(self.source, loc)

    def test_wall_masks_and_wall_decoration(self):
        def wall(shape):
            return BoundLocInfo.from_info(LocInfo.from_parts(self.base, 1571, shape, 0), 1, 1, 5)

        self.source.coords = self.base.translate_z(1)
        self.assertTrue(self.validator.touches(self.source, wall(0)))
        self.flags.add(*self.source.coords, LOC)
        self.assertFalse(self.validator.touches(self.source, wall(0)))
        self.assertTrue(self.validator.touches(self.source, wall(2)))
        self.assertTrue(self.validator.touches(self.source, wall(9)))
        self.assertTrue(self.validator.touches(self.source, wall(7)))
        self.assertFalse(self.validator.touches(self.source, wall(6)))
        large = NpcAvatar(2, self.source.coords)
        self.assertFalse(self.validator.touches(large, wall(9)))

    def test_ground_item_uses_one_inclusive_tile(self):
        obj = Obj.from_server(MapClock(21), self.base, (995, 2))
        self.assertTrue(self.validator.touches(self.source, obj))
        self.flags.set(*self.source.coords, WALL_EAST)
        self.assertFalse(self.validator.touches(self.source, obj))
        self.source.coords = self.base
        self.assertTrue(self.validator.touches(self.source, obj))
        self.source.level = 0
        with self.assertRaises(ValueError):
            self.validator.touches(self.source, obj)


class ObjTests(TestCase):
    def test_packed_item_and_limits(self):
        entity = ObjEntity.from_parts(65535, 2147483647, 2)
        self.assertEqual(entity.packed, 65535 | 2147483647 << 16 | 2 << 48)
        self.assertEqual(tuple(entity), (65535, 2147483647, 2))
        for args in ((65536, 1, 0), (0, 0, 0), (1, 1 << 31, 0), (1, 1, 4)):
            with self.assertRaises(ValueError):
                ObjEntity.from_parts(*args)

    def test_observers_reveal_and_timers(self):
        a, b = Player(), Player(cur_x=3100)
        with self.assertRaises(RuntimeError):
            Obj.from_owner(a, a.coords, (995, 1))
        a.observer_uuid, b.observer_uuid = 11, 22
        a.current_map_clock = 7
        item = Obj.from_pvp(a, b, (995, 5))
        self.assertEqual((item.coords, item.creation_cycle, item.type), (b.coords, 7, 995))
        self.assertTrue(item.is_visible_to(a))
        self.assertFalse(item.is_visible_to(22))
        self.assertTrue(item.is_original_owner(b))
        item.set_timers(7, Obj.NO_TIMER, 10)
        self.assertTrue(item.never_becomes_public)
        item.set_timers(7, 9, 100000)
        self.assertEqual((item.time_until_public(8), item.time_until_despawn(8)), (1, 65535))
        copy = Obj.from_pvn(a, SimpleNamespace(coords=b.coords), 995, 1)
        self.assertTrue(copy.is_original_owner(11))
        copy.copy_timers(item)
        self.assertEqual(copy.time_until_public(9), 0)
        self.assertEqual(copy.time_until_despawn(100001), 0)
        item.change(7)
        item.reveal()
        self.assertEqual((item.scope, item.count, item.time_until_public(7)), (ObjScope.Temp, 7, 0))
        self.assertTrue(item.is_visible_to(b))
        self.assertTrue(item.is_original_owner(22))
        self.assertTrue(copy.is_private)
