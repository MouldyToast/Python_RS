from unittest import TestCase

from api.account.character.character_data import CharacterAccountLoginSegment
from api.account.character.main.character_account_applier import CharacterAccountApplier
from api.player.player import Player
from api.registry.player.player_registry import PlayerRegistry
from api.registry.player.player_registry_result import PlayerRegistryResult as Result, is_success
from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from api.repo.player.player_repository import PlayerRepository
from engine.events.event_bus import EventBus
from engine.game.entity.pathing_entity import launch
from engine.game.entity.player.player_event import PlayerEvent
from engine.game.entity.player.player_uid import PlayerUid
from engine.game.entity.player.session_state_event import SessionStateEvent
from engine.game.entity.player_list import PlayerList
from engine.game.entity.util.shuffled_player_list import ShuffledPlayerList
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.flag.collision_flag import BLOCK_NPCS, ROOF
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from tests.test_zone_player_map import world


class PlayerRegistryTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.registry = self.graph.get(PlayerRegistry)
        self.repo = self.graph.get(PlayerRepository)
        self.bus = self.graph.get(EventBus)
        self.slots = self.graph.get(PlayerList)
        self.bits = self.graph.get(ZonePlayerActivityBitSet)
        self.collision = self.graph.get(CollisionFlagMap)
        self.player = Player(cur_x=2807, cur_z=2807, cur_level=3)
        self.graph.get(CharacterAccountApplier).apply(
            self.player, CharacterAccountLoginSegment("Guest", 456))
        self.zone = ZoneKey.from_coords(self.player.coords)

    def test_initialize_zone_hide_reveal_delete_and_destroy_order(self):
        player = self.player
        zone = self.zone
        tile = (player.cur_x, player.cur_z, player.cur_level)
        self.collision.set(*tile, ROOF)
        trace = []

        def observe(phase):
            trace.append((phase, player.slot_id, player.uid,
                          player.uid.resolve(self.slots) is player,
                          self.bits.is_flagged(zone, zone, 3), self.collision.get(*tile)))

        def record(event):
            self.assertIsInstance(event, PlayerEvent)
            self.assertIs(event.player, player)
            observe(type(event).__name__)

        def script(coroutine):
            try:
                yield from coroutine.pause(int)
            finally:
                observe("destroy")

        self.bus.subscribe_unbound(SessionStateEvent.Initialize, record)
        self.bus.subscribe_unbound(SessionStateEvent.Delete, record)
        slot = player.slot_id = self.registry.next_free_slot()
        uid = PlayerUid.from_slot(slot, player.uuid)
        self.assertIs(self.registry.add(player), Result.Add.Success)
        self.assertEqual(self.registry.count(), 0)
        self.assertIs(self.registry.player_list, self.slots)
        self.assertIs(next(iter(self.graph.get(ShuffledPlayerList))), player)
        self.registry.change(player, ZoneKey.NULL, zone)
        active = launch(player, script)
        self.repo.reveal(player)
        self.assertEqual(self.collision.get(*tile), ROOF | BLOCK_NPCS)
        self.repo.hide(player)
        self.assertTrue(player.hidden)
        self.assertEqual(self.collision.get(*tile), ROOF)
        self.assertIs(next(self.registry.find_all(zone)), player)
        self.assertTrue(self.bits.is_flagged(zone, zone, 3))
        self.assertIs(uid.resolve(self.slots), player)
        self.assertTrue(active.is_suspended)
        self.repo.reveal(player)
        self.assertFalse(player.hidden)
        self.assertIs(self.registry.delete(player), Result.Delete.Success)
        self.assertEqual(trace, [
            ("Initialize", slot, uid, True, False, ROOF),
            ("Delete", slot, uid, False, True, ROOF | BLOCK_NPCS),
            ("destroy", -1, PlayerUid.NULL, False, False, ROOF),
        ])
        self.assertIsNone(player.active_coroutine)
        self.assertEqual(self.registry.count(), 0)
        self.assertIs(self.registry.delete(player), Result.Delete.UnexpectedSlot)

    def test_repository_exact_tile_and_radius_preserve_zone_and_arrival_order(self):
        center = self.zone
        nearby = self.repo.find_all(center, zone_radius=1)
        for name, dx, dz, level, offset in (
            ("out", 2, 0, 0, 0), ("below", 0, 0, -1, 0),
            ("east", 1, -1, 0, 0), ("south", 0, -1, 0, 0), ("west", -1, 1, 0, 0),
            ("first", 0, 0, 0, 0), ("second", 0, 0, 0, 1), ("third", 0, 0, 0, 0),
        ):
            zone = center.translate(dx, dz, level)
            tile = zone.to_coords().translate(offset, 0)
            player = Player(name, cur_x=tile.x, cur_z=tile.z, cur_level=tile.level)
            player.hidden = name == "third"
            self.registry.change(player, ZoneKey.NULL, zone)
        self.assertEqual([p.username for p in nearby],
                         ["west", "south", "first", "second", "third", "east"])
        self.assertEqual([p.username for p in self.repo.find_all(center)],
                         ["first", "second", "third"])
        self.assertEqual([p.username for p in self.repo.find_all(center.to_coords())],
                         ["first", "third"])

    def test_missing_and_reused_slots_are_identity_checked(self):
        player = self.player
        self.assertIs(self.registry.add(player), Result.Add.NoAvailableSlot)
        player.slot_id = 1
        self.assertIsNone(self.registry.delete(player).occupied_by)
        self.assertTrue(is_success(self.registry.add(player)))
        self.assertTrue(is_success(self.registry.delete(player)))
        replacement = Player("Guest", 1, cur_x=2807, cur_z=2807, cur_level=3)
        replacement.uuid = player.uuid
        self.registry.add(replacement)
        self.registry.change(replacement, ZoneKey.NULL, self.zone)
        player.slot_id = 1
        for operation, expected in ((self.registry.add, Result.Add.ListSlotMismatch),
                                    (self.registry.delete, Result.Delete.ListSlotMismatch)):
            failure = operation(player)
            self.assertIsInstance(failure, expected)
            self.assertIs(failure.occupied_by, replacement)
            self.assertFalse(is_success(failure))
        self.assertIs(self.slots[1], replacement)
        self.assertIs(next(self.registry.find_all(self.zone)), replacement)

    def test_lookup_and_iteration_use_only_the_injected_list(self):
        other = world().get(PlayerRegistry)
        self.assertIs(self.graph.get(PlayerRegistry), self.registry)
        self.assertIsNot(self.registry, other)
        self.slots.reserve_highest_free()
        self.player.slot_id = self.registry.next_free_slot()
        self.registry.add(self.player)
        self.assertTrue(self.registry.is_online(456))
        self.assertFalse(other.is_online(456))
        self.assertIsNone(other.find_online_by_character_id(456))
        self.assertIsNone(self.registry.find_online_by_character_id(0))
        self.assertIs(self.registry.find_online_by_character_id(456), self.player)
        seen = []
        self.registry.for_each_online(seen.append)
        self.assertEqual(len(seen), 1)
        self.assertIs(seen[0], self.player)
        self.registry.delete(self.player)
        self.assertFalse(self.registry.is_online(456))

    def test_session_events_preserve_unbound_and_keyed_dispatch(self):
        seen = []
        for event in (SessionStateEvent.PrepareLogin, SessionStateEvent.Initialize,
                      SessionStateEvent.Login, SessionStateEvent.Logout, SessionStateEvent.Delete):
            self.bus.subscribe_unbound(event, seen.append)
            self.assertTrue(self.bus.publish(event(self.player)))
        self.bus.subscribe_keyed(SessionStateEvent.EngineLogin, 0, seen.append)
        self.assertFalse(self.bus.publish(SessionStateEvent.EngineLogin(self.player, 1)))
        self.assertTrue(self.bus.publish(SessionStateEvent.EngineLogin(self.player)))
        self.assertEqual(len(seen), 6)
        self.assertTrue(all(isinstance(e, PlayerEvent) and e.player is self.player for e in seen))

    def test_collision_footprint_crosses_zone_boundaries_on_one_plane(self):
        player = self.player
        player.avatar.size = 2
        player.add_block_walk_collision(self.collision, player.coords)
        for x in (2807, 2808):
            for z in (2807, 2808):
                self.assertEqual(self.collision.get(x, z, 3), BLOCK_NPCS)
                self.assertFalse(self.collision.is_zone_allocated(x, z, 0))
        player.remove_block_walk_collision(self.collision, player.coords)
        self.assertEqual(self.collision.get(2808, 2808, 3), 0)
        player.block_walk_collision_flag = None
        player.add_block_walk_collision(self.collision, player.coords)
        self.assertEqual(self.collision.get(2807, 2807, 3), 0)
