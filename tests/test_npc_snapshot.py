import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.npc.npc_info import NpcInfoState
from engine.game.npc_updates import NpcUpdateSnapshot
from engine.game.npc_world import NpcWorld
from engine.process.world_post_tick_process import WorldPostTickProcess


class NpcSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.world = NpcWorld()
        self.process = WorldPostTickProcess(self.world, Mock())
        self.enterContext(patch("engine.process.world_post_tick_process.get_ground_objs",
                                return_value=None))

    def test_empty_world_view_keeps_global_simulation_and_cleanup(self):
        npc = self.world.spawn(42, 3200, 3200, 0, stationary=True)
        npc.hp, npc.max_hp = 5, 10
        npc.anim_id = 123
        self.world.process_tick()
        snapshot = self.process.process([], 1)
        self.assertIsNone(snapshot.get(npc.index))
        self.assertEqual(npc.hp, 6)
        self.assertIsNone(npc.anim_id)
        self.assertEqual(npc.render_sequence[1], 123)

    def test_overlapping_views_boat_anchor_and_extended_distance(self):
        rider = SimpleNamespace(cur_x=8000, cur_z=8000, cur_level=1,
                                worldentity_ride=(1, 3200, 3200, 0),
                                npc_info_state=NpcInfoState(), logged_in=True)
        guest = SimpleNamespace(cur_x=3201, cur_z=3201, cur_level=0,
                                npc_info_state=NpcInfoState(), logged_in=True)
        distant = SimpleNamespace(cur_x=4000, cur_z=4000, cur_level=2,
                                  npc_info_state=NpcInfoState(124), logged_in=True)
        shared = self.world.spawn(42, 3215, 3215, 0)
        shared.hitsplats.append((1, 5, 0))
        edge = self.world.spawn(43, 3185, 3185, 0)
        far = self.world.spawn(44, 4124, 3876, 2)
        excluded = [self.world.spawn(45, *pos) for pos in
                    [(8000, 8000, 1), (3200, 3200, 1), (5000, 5000, 0)]]
        full = NpcUpdateSnapshot(self.world.npcs, self.world._zone_index)
        with patch.object(shared, "has_extended_info", wraps=shared.has_extended_info) as copy:
            snapshot = self.process.process([rider, guest, distant], 1)
            copy.assert_called_once_with()
        for npc in excluded:
            self.assertIsNone(snapshot.get(npc.index))
        for npc in (shared, edge, far):
            self.assertEqual(snapshot.get(npc.index), full.get(npc.index))
        for player, pos in [(rider, (3200, 3200, 0)), (guest, (3201, 3201, 0)),
                            (distant, (4000, 4000, 2))]:
            state = player.npc_info_state
            self.assertEqual(state.encode_tick(*pos, snapshot, pending=[]),
                             state.encode_tick(*pos, full, pending=[]))

    def test_leaving_view_removes_slot_and_return_does_not_replay_hits(self):
        player = SimpleNamespace(cur_x=3200, cur_z=3200, cur_level=0,
                                 npc_info_state=NpcInfoState(), logged_in=True)
        npc = self.world.spawn(42, 3200, 3200, 0)
        state = player.npc_info_state
        for tick, x in enumerate((3200, 3300, 3200)):
            if tick:
                self.world.telejump(npc, x, 3200)
            if tick == 1:
                npc.hitsplats.append((1, 4, 0))
            full = NpcUpdateSnapshot(self.world.npcs, self.world._zone_index)
            view = self.process.process([player], tick)
            expected = state.encode_tick(3200, 3200, 0, full, pending=[])
            self.assertEqual(state.encode_tick(3200, 3200, 0, view), expected)
            self.assertEqual(state.tracks(npc), tick != 1)
            if tick == 2:
                self.assertEqual(view.get(npc.index).hitsplats, ())
