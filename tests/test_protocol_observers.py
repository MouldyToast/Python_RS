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


class BoatObserverTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from net import worldentity_info as worlds

        self.worlds = worlds
        self.boat = SimpleNamespace(fine_x=3200 << 7, fine_z=3200 << 7, level=0, angle=0)
        record = SimpleNamespace(we_index=42, state=self.boat, type_id=7, size_x=2, size_z=3,
                                 rider_session=None, events_ready=[], rebuild_payload=b"deck",
                                 npc_payload=None, deck_loc_builder=lambda sails: [], sails_up=False)
        self.enterContext(patch.object(worlds, "_live_boats", {42: record}))
        self.observers = [SimpleNamespace(player_info_state=SimpleNamespace(),
                                          build_center_x=x, build_center_z=3200)
                          for x in (3200, 3248)]

    def test_movement_removal_and_reentry(self):
        from net.worldentity_codecs import tracked_world_views

        def tick(player, views):
            self.worlds.select_boats(player)
            packet, payload, _ = self.worlds.build_worldentity_packets(player)[0]
            self.assertEqual(packet, (144, -2))
            return payload, tracked_world_views(payload, views)

        first, second = self.observers
        _, a = tick(first, {})
        _, b = tick(second, {})
        self.assertEqual(a, {42: (7, 2, 3)})
        self.assertEqual(a, b)
        self.boat.fine_x -= 128
        motion, a = tick(first, a)
        removal, b = tick(second, b)
        self.assertEqual(motion, bytes.fromhex("01 02 01 80 00"))
        self.assertEqual(removal, b"\x01\x00")
        self.assertEqual(b, {})
        self.assertEqual(first.we_tracker.order, [42])
        self.assertEqual(second.we_tracker.order, [])
        self.boat.fine_x += 128
        _, b = tick(second, b)
        self.assertEqual(a, b)
        self.assertEqual(second.we_tracker.order, [42])

    def test_failed_world_update_preserves_pending_add_and_pose(self):
        from unittest.mock import patch
        player = self.observers[0]
        self.worlds.select_boats(player)
        tracker = player.we_tracker
        for step in range(2):
            before = (tracker.order.copy(), tracker.last.copy(), tracker.rebuilt.copy(),
                      tracker.pending_adds.copy(), tracker.pending_removals.copy())
            with patch.object(self.worlds, "encode_worldentity_info", side_effect=ValueError):
                with self.assertRaises(ValueError):
                    self.worlds.build_worldentity_packets(player)
            self.assertEqual((tracker.order, tracker.last, tracker.rebuilt,
                              tracker.pending_adds, tracker.pending_removals), before)
            payload = self.worlds.build_worldentity_packets(player)[0][1]
            self.assertEqual(payload[0], step)
            self.assertEqual(tracker.order, [42])
            self.boat.fine_x += 128
