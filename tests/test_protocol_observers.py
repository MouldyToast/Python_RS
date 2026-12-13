"""Multi-tick observer vectors captured before the Phase 6 extraction."""
import unittest

from api.npc.npc_info import NpcInfoState
from engine.game.npc_world import Npc, NpcUpdateSnapshot
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry


def snapshot(npc):
    return NpcUpdateSnapshot({42: npc}, {(400, 400, 0): {42}})


class ObserverTests(unittest.TestCase):
    def test_npc_combat_after_world_cleanup(self):
        npc = Npc(42, 2790, None, 3200, 3200, 0, cur_x=3200, cur_z=3200)
        near, far = NpcInfoState(64), NpcInfoState(64)

        def tick():
            updates = snapshot(npc)
            npc.clear_tick_state()
            return [state.encode_tick(x, 3200, 0, updates) for state, x in ((near, 3201), (far, 3250))]

        self.assertEqual(tick(), [(bytes.fromhex("00002a2b9adf80"), (147, -2)),
                                  (bytes.fromhex("00002a2b9ad9c000"), (145, -2))])
        npc.hitsplats, npc.headbar = [(1, 128, 127)], (2, 23)
        # Four flag bytes, raw hit count, then raw bar count.
        block = bytes.fromhex("019fffe0 04202101 010180807f04 0102000017")
        self.assertEqual(tick(), [(block, (147, -2))] * 2)
        self.assertEqual(tick(), [(b"\x01\x00", (147, -2))] * 2)

    def test_player_combat_for_self_and_two_observers(self):
        registry = PlayerRegistry()
        players = [PlayerInfoState(i, "Test", registry) for i in range(1, 4)]
        for i, player in enumerate(players):
            player._cur_x, player._cur_z, player._cur_level = 3200 + i, 3200, 0
            registry.register(player.local_index, player)

        def tick():
            for player in players:
                player.prepare_tick()
            packets = [player.encode_tick() for player in players]
            for player in players:
                player.clear_pending()
            return packets

        tick()
        players[0].pending_hitsplats, players[0].pending_headbar = [(1, 128, 127)], (2, 23)
        # Three flag bytes and transformed counts. Player bars precede hits.
        block = bytes.fromhex("020403 7f02000017 7f0180807f04")
        self.assertEqual(tick(), [bytes.fromhex(prefix) + block for prefix in
                                  ("c0217fec", "00c07fec", "00c07fec")])
        self.assertEqual(tick(), [bytes.fromhex("00217fec")] * 3)

    def test_npc_failed_add_can_retry(self):
        npc = Npc(42, 2790, None, 3200, 3200, 0, cur_x=3200, cur_z=3200)
        observer = NpcInfoState()
        npc.hitsplats = [(1, 32768, 0)]
        with self.assertRaises(ValueError):
            observer.encode_tick(3200, 3200, 0, snapshot(npc))
        self.assertEqual(observer.high_res, [])
        npc.hitsplats = [(1, 20, 0)]
        updates = snapshot(npc)
        self.assertEqual(observer.encode_tick(3200, 3200, 0, updates),
                         NpcInfoState().encode_tick(3200, 3200, 0, updates))
