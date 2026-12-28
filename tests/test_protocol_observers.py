"""Multi-tick observer vectors captured before the Phase 6 extraction."""
from engine.world import current_world
import unittest

from api.npc.npc_info import NpcInfoState
from engine.game.npc_updates import NpcUpdateSnapshot
from engine.game.npc_world import Npc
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

    def test_replacement_requires_a_fresh_add_per_delivered_observer(self):
        from net.npc_codecs import encode_updates

        for change in ("different type", "same type", "respawn", "transform"):
            with self.subTest(change=change):
                npc = Npc(42, 2790, None, 3200, 3200, 0)
                npc.target_index = 9
                first, second = NpcInfoState(), NpcInfoState()
                before = snapshot(npc)
                for observer in (first, second):
                    observer.encode_tick(3200, 3200, 0, before)
                if change == "respawn":
                    npc.spawn_generation += 1
                elif change == "transform":
                    npc.type_id = 3105
                else:
                    npc = Npc(42, 3105 if change == "different type" else 2790, None, 3200, 3200, 0)
                npc.target_index = 9
                npc.say_text = "New"
                after = snapshot(npc)
                npc.clear_tick_state()
                expected = encode_updates(3200, 3200, [None], [(after.get(42), 9)])
                pending = []
                self.assertEqual(first.encode_tick(3200, 3200, 0, after, pending=pending), expected)
                pending.clear()
                self.assertEqual(second.encode_tick(3200, 3200, 0, after), expected)
                self.assertEqual(first.encode_tick(3200, 3200, 0, after, pending=pending), expected)
                pending.pop()()
                for observer in (first, second):
                    self.assertEqual(observer.encode_tick(3200, 3200, 0, snapshot(npc))[0], b"\x01\x00")
                    observer.reset()
                    self.assertEqual(observer.encode_tick(3200, 3200, 0, after),
                                     NpcInfoState().encode_tick(3200, 3200, 0, after))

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
        from api.sailing import boat_manager
        from net import worldentity_info as worlds

        self.worlds = worlds
        self.manager = boat_manager
        self.boat = SimpleNamespace(fine_x=3200 << 7, fine_z=3200 << 7, level=0, angle=0)
        record = boat_manager.BoatRecord(
            42, self.boat, None, None, 7, 2, 3, b"deck", None, lambda _: [],
        )
        self.enterContext(patch.object(current_world(), "live_boats", {42: record}))
        self.observers = [SimpleNamespace(player_info_state=SimpleNamespace(),
                                          build_center_x=x, build_center_z=3200)
                          for x in (3200, 3248)]

    def test_late_observers_use_placed_facilities_and_current_sail_flags(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from api.cache.world_entity_repository import WorldEntityType
        from api.sailing.deck_entry import enter_owner_deck
        from api.sailing.facility_definitions import SailingFacilityDefinition, SailingFacilityDefinitions
        from api.sailing.dock_definitions import DOCK_BY_NAME
        from api.sailing.sailing_state import hotspot_varbit
        from content.skills.sailing.sailing_defs import RAFT_TYPE
        from net.zone_codecs import build_loc_add_change

        dock = DOCK_BY_NAME["Port Sarim"]
        region = SimpleNamespace(base_x=6432, base_z=32)
        owner = SimpleNamespace(
            username="Owner", worldentity_ride=(43, *dock.ret, dock.level), sailing_data_slot=2,
            build_center_x=dock.ret[0], build_center_z=dock.ret[1],
            player_info_state=SimpleNamespace(), varps=Mock(),
        )
        owner.varps.get_varbit.side_effect = {hotspot_varbit(2, 0): 16}.__getitem__
        definitions = Mock(spec=SailingFacilityDefinitions)
        # Fixture placement comes from the facility repository, not the base deck.
        base_x, base_z = RAFT_TYPE.subscene_base
        definitions.hotspots_for.return_value = (SimpleNamespace(
            index=0, x=base_x + 3, z=base_z + 1, level=1, facing=0),)
        definitions.get_facility.return_value = SailingFacilityDefinition(
            8463, (60247,), ((8778, 8), (4820, 32)), 11, 18, "Oak cargo hold", 2, 30,
        )
        from dataclasses import replace
        from content.skills.sailing.sailing_defs import DeckLoc
        sail = replace(RAFT_TYPE.sail, wood_tile=(3843, 6459), linen_tile=(3843, 6461), linen_loc_id=29506)
        boat = replace(RAFT_TYPE, sail=sail, deck_locs=[
            DeckLoc(29506, 3843, 6461, 1, 10, 0, sail.opflags_down), *RAFT_TYPE.deck_locs,
        ])
        with (patch("api.sailing.boat_scene.toggle_facility_collision") as place,
              patch("api.sailing.boat_scene.alloc_boat_instance", return_value=region),
              patch("api.sailing.boat_scene.next_we_index", return_value=43)):
            enter_owner_deck(owner, boat, dock, definitions, slot=2, acceleration=128, base_speed=256,
                                       world_entity_types={boat.we_type_id: WorldEntityType(boat.we_type_id, bounds_width=128, bounds_height=384)})
            definitions.get_facility.assert_called_once_with("raft", 0, 15)
            placed = self.manager.get_live_boat(43)
            self.assertEqual(placed.state.acceleration, 128)
            self.assertEqual(placed.state.max_speed, 256)
            self.assertEqual(placed.deck_snapshot(), owner.player_info_state._we_pending[-1])
            from api.sailing.boat_scene import sail_block

            owner.sailing_boat_type = boat
            with patch("api.sailing.boat_scene._send_now"):
                sail_block(owner, region, [("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_trim)])
            owner.varps.get_varbit.side_effect = AssertionError("observer read the owner's varbits")
            observers = [
                SimpleNamespace(player_info_state=SimpleNamespace(),
                                build_center_x=dock.ret[0], build_center_z=dock.ret[1])
                for _ in range(2)
            ]
            for observer in observers:
                self.worlds.select_boats(observer)
                self.worlds.build_worldentity_packets(observer)
                sections = observer.player_info_state._we_sections
                zones = next(zones for _, index, _, zones in sections if index == 43)
                facilities = [ctx for _, _, ctx in zones if ctx.startswith(("WE_LOC_ADD(60245", "WE_LOC_ADD(60247"))]
                self.assertEqual(facilities, ["WE_LOC_ADD(60247@6435,33,L1)"])
                linen = next((prot, payload) for prot, payload, ctx in zones if ctx.startswith("WE_LOC_ADD(29506"))
                self.assertEqual(linen, build_loc_add_change(29506, 6435, 37, 10, 0, op_flags=17))
            place.assert_called_once_with(owner, DeckLoc(60247, 6435, 33, 1, 10, 0, 15))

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

    def test_same_tick_replacement_rebuilds_for_both_observers(self):
        from net.worldentity_codecs import tracked_world_views

        old = self.manager.get_live_boat(42)
        for session in self.observers:
            self.worlds.select_boats(session)
            self.worlds.build_worldentity_packets(session)
        old.events_ready = [[("stale",)]]
        # Second observer already selected the old deck before reallocation.
        self.worlds.select_boats(self.observers[1])
        replacement = self.manager.BoatRecord(
            42, self.boat, None, None, 9, 4, 5, b"new", b"npc", lambda sails: [])
        self.manager.unregister_live_boat(42)
        self.manager.register_live_boat(replacement)
        self.assertFalse(self.worlds.adopt_tracked_boat(self.observers[0], 42))
        self.worlds.select_boats(self.observers[0])
        for session in self.observers:
            pending = []
            payload = self.worlds.build_worldentity_packets(session, pending=pending)[0][1]
            self.assertEqual(payload[:4], bytes.fromhex("01 00 002a"))
            self.assertEqual(tracked_world_views(payload, {42: (7, 2, 3)}), {42: (9, 4, 5)})
            state = session.player_info_state
            self.assertEqual(state._we_tracked, {42})
            self.assertEqual(state._we_sections, [(b"new", 42, b"npc", [])])
            self.assertEqual(state._we_events, [])
            self.assertIs(session.we_tracker.allocations[42], old.allocation)
            pending[0]()
            self.assertEqual(session.we_tracker.order, [42])
            self.assertIs(session.we_tracker.allocations[42], replacement.allocation)
            self.assertTrue(self.worlds.adopt_tracked_boat(session, 42))

    def test_embark_and_trim_wait_for_delivery(self):
        session = self.observers[0]
        self.worlds.seed_tracker(session, 42, 100, 200, 0, 12)
        session.player_info_state._we_pending = (b"info", b"deck", 42, None, [])
        self.worlds.select_boats(session)
        self.assertEqual(session.player_info_state._we_tracked, {42})
        pending = []
        self.assertEqual(self.worlds.build_worldentity_packets(session, pending=pending), [])
        self.assertEqual(session.we_tracker.order, [])
        pending.pop()()
        self.assertEqual(session.we_tracker.last, {42: (100, 200, 0, 12)})
        session.player_info_state._we_pending = None
        self.worlds.select_boats(session)
        packet = self.worlds.build_worldentity_packets(session, pending=pending)
        self.assertEqual(packet[0][1], b"\0")
        self.assertEqual(session.we_tracker.order, [42])
        pending.pop()()
        self.assertEqual(session.we_tracker.order, [])


class TickDeliveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from engine.process.player_post_tick_process import PlayerPostTickProcess
        from api.sailing import boat_manager
        from net import worldentity_info as worlds
        from net.crypto import IsaacRandom
        from net.packet_framing import PacketWriter

        self.post = PlayerPostTickProcess(Mock(), Mock(), Mock(), Mock())
        self.player = PlayerInfoState(1, "Test", PlayerRegistry())
        self.player._cur_x, self.player._cur_z, self.player._cur_level = 3200, 3200, 0
        self.player.prepare_tick()
        self.session = SimpleNamespace(
            cur_x=3200, cur_z=3200, cur_level=0, build_center_x=3200, build_center_z=3200,
            player_info_state=self.player, npc_info_state=NpcInfoState(), ticks_sent=0,
            visible_zone_keys={(400, 400, 0)}, last_processed_zone=(400, 400, 0),
            username="Test", logged_in=True, writer=Mock(), pending_root_rebuild=(3200, 3200),
            packet_writer=PacketWriter(IsaacRandom([1, 2, 3, 4])))
        boat = SimpleNamespace(fine_x=3200 << 7, fine_z=3200 << 7, level=0, angle=0)
        rec = boat_manager.BoatRecord(42, boat, None, None, 7, 2, 3, b"deck", None, lambda sails: [])
        self.enterContext(patch.object(current_world(), "live_boats", {42: rec}))
        worlds.select_boats(self.session)
        npc = Npc(42, 2790, None, 3200, 3200, 0, cur_x=3200, cur_z=3200)
        self.updates = snapshot(npc)

    def assert_unsent(self):
        self.assertEqual(self.session.npc_info_state.high_res, [])
        self.assertEqual(self.session.we_tracker.order, [])
        self.assertEqual(self.session.we_tracker.pending_adds, [42])
        self.assertEqual(self.player.tick_count, 0)
        self.assertEqual(len(self.player._we_sections), 1)
        self.assertEqual(self.session.pending_root_rebuild, (3200, 3200))
        self.assertEqual(self.session.visible_zone_keys, {(400, 400, 0)})
        self.assertEqual(self.session.last_processed_zone, (400, 400, 0))

    async def test_sailing_rebuild_replays_overlapping_root_scenery_once(self):
        from unittest.mock import Mock, patch
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor

        player = self.session
        player.worldentity_ride = (42, 3200, 3200, 0)
        player.cur_x, player.cur_z, player.cur_level = 9000, 9000, 1
        world = Mock(world=current_world())
        world.visual_changes.return_value = [
            ((3201, 3201, 0, 2), {"id": 99, "shape": 10, "angle": 0}),
        ]
        zones = PlayerZoneUpdateProcessor(world)
        await self.post._encode_player(player, 1, self.updates)
        self.assertIsNone(player.last_processed_zone)
        self.assertFalse(player.visible_zone_keys)
        with patch("engine.game.loc_world._send_zone_reset_to") as reset, \
             patch("engine.game.loc_world._send_loc_add_to") as replay, \
             patch.object(current_world().zone_updates, "pending", []):
            zones.process(player)
            zones.process(player)
        reset.assert_any_call(player, 3200, 3200, 0)
        replay.assert_called_once_with(player, 99, 3201, 3201, 0, 10, 0)

    async def test_login_batch_commits_after_write_without_consuming_periodic_rebuild(self):
        from unittest.mock import AsyncMock
        from engine.process.player_login_process import PlayerLoginProcess

        self.session.writer.drain = AsyncMock()
        self.session.writer.write.side_effect = BrokenPipeError
        with self.assertRaises(BrokenPipeError):
            await PlayerLoginProcess._send_initial_tick(None, self.session)
        self.assert_unsent()
        self.session.writer.drain.assert_not_awaited()
        self.session.writer.write.side_effect = lambda data: self.assert_unsent()
        await PlayerLoginProcess._send_initial_tick(None, self.session)
        self.assertEqual(self.session.we_tracker.order, [42])
        self.assertEqual(self.session.npc_info_state.high_res, [])
        self.assertEqual(self.session.pending_root_rebuild, (3200, 3200))
        self.assertEqual(self.session.ticks_sent, 1)
        self.session.writer.drain.assert_awaited_once_with()

    async def test_bad_deck_preserves_all_observers_until_corrected_write(self):
        from net.protocol_defs_r243 import ServerProt
        zones = self.player._we_sections[0][-1]
        zones.append((ServerProt.IF_SETHIDE, b"", "invalid"))
        with self.assertLogs("rsprox.posttick", "ERROR") as logs:
            await self.post._encode_player(self.session, 1, self.updates)
        self.assertIn("expects 5B", logs.output[0])
        self.assert_unsent()
        self.session.writer.write.assert_not_called()
        self.assertEqual(self.session.packet_writer.cipher.call_count, 0)
        zones.clear()
        self.session.writer.write.side_effect = lambda data: self.assert_unsent()
        await self.post._encode_player(self.session, 1, self.updates)
        self.assertEqual(self.session.npc_info_state.high_res, [42])
        self.assertEqual(self.session.we_tracker.order, [42])
        self.assertEqual(self.player.tick_count, 1)
        self.assertEqual(self.player._we_sections, [])
        self.assertIsNone(self.session.pending_root_rebuild)

    async def test_broken_pipe_discards_commits_and_disconnects(self):
        self.session.writer.write.side_effect = BrokenPipeError
        await self.post._encode_player(self.session, 1, self.updates)
        self.assert_unsent()
        self.assertGreater(self.session.packet_writer.cipher.call_count, 0)
        self.post.logout_process.queue_logout.assert_called_once_with(
            self.session, reason="encode_connection_reset")

    async def test_zone_failure_after_delivery_ends_session(self):
        self.post.zone_processor.process.side_effect = ValueError("bad zone")
        with self.assertLogs("rsprox.posttick", "ERROR"):
            await self.post.process_post_tick([self.session], 1, self.updates)
        self.assertEqual(self.player.tick_count, 1)
        self.session.writer.write.assert_called_once()
        self.post.logout_process.queue_logout.assert_called_once_with(
            self.session, reason="tick_output_error")
