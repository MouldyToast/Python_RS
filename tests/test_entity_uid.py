"""OpenRune NpcUid and PlayerUid packing, lifetime and world lookup."""
from unittest import TestCase

from api.player.player import Player
from engine.game.entity.npc.npc_uid import NpcUid
from engine.game.entity.npc_list import NpcList
from engine.game.entity.player.player_uid import PlayerUid
from engine.game.entity.player_list import PlayerList
from engine.game.npc_world import Npc
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule


class EntityUidTests(TestCase):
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
        player.player_index = 1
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
        player = Player(player_index=1)
        player.uuid = uuid
        return player
