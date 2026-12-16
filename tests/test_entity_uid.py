"""OpenRune NpcUid and PlayerUid packing, lifetime and world lookup."""
from unittest import TestCase

from api.player.player import Player
from engine.game.entity.npc.npc_uid import NpcUid
from engine.game.entity.npc_list import NpcList
from engine.game.entity.pathing_entity import PathingEntity
from engine.game.entity.player.player_uid import PlayerUid
from engine.game.entity.player_list import PlayerList
from engine.game.npc_world import Npc, NpcWorld
from game_server import PlayerSession
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule


class EntityUidTests(TestCase):
    def test_only_the_unassigned_sentinel_is_invalid(self):
        self.assertEqual(PathingEntity.INVALID_SLOT, -1)
        for entity in (PathingEntity(), Player(), Npc(-1, 42, None, 3200, 3200, 0)):
            self.assertFalse(entity.is_slot_assigned)
            for slot in (0, 1, 2047):
                entity.slot_id = slot
                self.assertTrue(entity.is_slot_assigned)
            entity.slot_id = PathingEntity.INVALID_SLOT
            self.assertFalse(entity.is_slot_assigned)

    def test_entity_constructors_keep_positional_field_order(self):
        player = Player("guest", 7, 3100, 3101)
        npc = Npc(8, 42, None, 3102, 3103, 0)
        self.assertEqual((player.username, player.slot_id, player.spawn_x, player.spawn_z),
                         ("guest", 7, 3100, 3101))
        self.assertEqual((npc.slot_id, npc.type_id, npc.spawn_x, npc.spawn_z),
                         (8, 42, 3102, 3103))

    def test_session_delegates_one_transient_slot_to_its_player(self):
        session = PlayerSession("guest", 7, None, None, None, None)
        self.assertEqual((session.player.username, session.player.slot_id), ("guest", 7))
        session.slot_id = 8
        self.assertEqual(session.player.slot_id, 8)
        session.player.slot_id = 9
        self.assertEqual(session.slot_id, 9)
        self.assertNotIn("slot_id", vars(session))
        self.assertNotIn("slot_id", session.player.to_save_dict())
        self.assertFalse(hasattr(session.player, "player_index"))
        self.assertFalse(hasattr(session, "player_index"))

    def test_npc_snapshot_freezes_protocol_index_before_slot_changes(self):
        world = NpcWorld()
        world._spawn(42, 3200, 3200, 0)
        world._spawn(43, 3199, 3200, 0)
        first, second = world.npcs_in_range(3200, 3200, 0)
        self.assertEqual((first.slot_id, second.slot_id), (1, 2))
        self.assertFalse(hasattr(first, "index"))
        updates = world.prepare_updates()
        first.slot_id = PathingEntity.INVALID_SLOT
        self.assertEqual([n.index for n in updates.npcs_in_range(3200, 3200, 0, 15)], [1, 2])
        self.assertEqual(updates.get(1).type_id, 42)

    def test_packed_signed_values_and_masks(self):
        npc = NpcUid.from_slot(42, 0x8000)
        self.assertEqual(npc.packed, -(1 << 31) + 42)
        self.assertEqual((npc.slot_id, npc.type), (42, 0x8000))
        player = PlayerUid.from_slot(37, (1 << 52) | 0x100001)
        self.assertEqual(player.packed, -(1 << 31) + 2048 + 37)
        self.assertEqual((player.slot_id, player.uuid), (37, 0x100001))
        self.assertEqual(NpcUid.from_slot(65535, 65535), NpcUid.NULL)
        self.assertEqual(PlayerUid.from_slot(2047, -1), PlayerUid.NULL)
        self.assertIsNone(PlayerUid.NULL.resolve(PlayerList()))
        self.assertIsNone(NpcUid.NULL.resolve(NpcList()))
        for slot, npc_type in ((-1, 0), (65536, 0), (0, -1), (0, 65536)):
            with self.assertRaises(ValueError):
                NpcUid.from_slot(slot, npc_type)
        for slot in (-1, 2048):
            with self.assertRaises(ValueError):
                PlayerUid.from_slot(slot, 0)

    def test_assignment_requires_slot_and_real_player_identity(self):
        npc = Npc(-1, 42, None, 3200, 3200, 0)
        player = Player()
        for entity in (npc, player):
            with self.assertRaisesRegex(RuntimeError, "slot"):
                entity.assign_uid()
        player.slot_id = 1
        with self.assertRaisesRegex(RuntimeError, "uuid"):
            player.assign_uid()
        self.assertEqual(player.uid, PlayerUid.NULL)
        player.uuid = 123
        player.assign_uid()
        self.assertEqual(player.uid, PlayerUid.from_slot(1, 123))
        self.assertTrue({"uid", "_uid", "uuid"}.isdisjoint(player.to_save_dict()))
        player.clear_uid()
        self.assertEqual(player.uuid, 123)
        self.assertEqual(player.uid, PlayerUid.NULL)

    def test_resolve_uses_current_occupant_and_only_the_supplied_list(self):
        scan = PluginClasspathScan("api.cheat")
        worlds = [GameServerModule.create_injector(None, scan) for _ in range(2)]
        for kind, factory in (
            (NpcList, lambda n: Npc(1, n, None, 3200, 3200, 0)),
            (PlayerList, self.player),
        ):
            first, other = (world.get(kind) for world in worlds)
            original = first[1] = factory(15)
            original.assign_uid()
            uid = original.uid
            self.assertIs(uid.resolve(first), original)
            self.assertIsNone(uid.resolve(other))
            second = other[1] = factory(15)
            second.assign_uid()
            self.assertIs(uid.resolve(other), second)
            first.remove(1)
            original.clear_uid()
            self.assertIsNone(uid.resolve(first))
            replacement = first[1] = factory(16)
            replacement.assign_uid()
            self.assertIsNone(uid.resolve(first))
            self.assertIs(replacement.uid.resolve(first), replacement)
            self.assertIs(uid.resolve(other), second)

    @staticmethod
    def player(uuid):
        player = Player(slot_id=1)
        player.uuid = uuid
        return player
