"""Pinned TSPS catalog, cache audit and revision 243 OPLOC playback."""

import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.cache.cache_store import CacheStore
from api.config.refs import varbits
from api.parsers.entity_defs import EntityDefs
from api.parsers.multiloc_builder import build_multiloc_table
from config import DATA_DIR as PROJECT_DATA
from content.generic.locs.ladders import LadderScript
from content.generic.locs.transitions import TransitionScript
from content.world.loc_teleports import DATA_DIR, LocTeleports, LocTeleportsScript
from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.game.multiway_areas import MultiwayAreaIndex
from engine.game.player_queue import is_delayed
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.map.map_loader import GameMapLoader
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt, ServerProt
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from tools.import_tsps_loc_teleports import audit
from web.cache_transport import validate_cache


class LocTeleportCatalogTests(unittest.TestCase):
    def test_lookup_requires_tile_plane_slot_and_object(self):
        catalog = LocTeleports()
        entry = catalog.entry_for(2328, 3494, 0, 1, 19790)
        self.assertEqual(entry["to"], [1994, 4983, 3])
        for args in (
            (2329, 3494, 0, 1, 19790),
            (2328, 3495, 0, 1, 19790),
            (2328, 3494, 1, 1, 19790),
            (2328, 3494, 0, 2, 19790),
            (2328, 3494, 0, 1, 19791),
        ):
            with self.subTest(args=args):
                self.assertIsNone(catalog.entry_for(*args))

    def test_duplicate_tile_and_slot_are_rejected_even_with_different_ids(self):
        row = {"x": 2328, "y": 3494, "z": 0, "op": 1, "id": 19790}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "loc-teleports.json"
            path.write_text(json.dumps({"locs": [row, {**row, "id": 19791}]}),
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate loc teleport"):
                LocTeleports(path)


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PackedLocTeleportAuditTests(unittest.TestCase):
    def test_audit_validates_pilots_and_multiloc_options(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        validate_cache(cache)
        swaps = json.loads((DATA_DIR / "loc-swaps.json").read_text(encoding="utf-8"))
        report = audit(cache, LocTeleports(), swaps)
        rows = {(r["id"], r["placement"], r["op"]): r for r in report["rows"]}
        self.assertEqual(report["entries"], len(rows))
        expected = {
            (19790, (2328, 3494, 0), 1): (1994, 4983, 3),
            (8930, (2542, 3740, 0), 1): (2545, 10143, 0),
            (42594, (3656, 3408, 0), 1): (3679, 9797, 0),
            (34514, (1311, 10185, 0), 1): (1311, 3808, 0),
        }
        for key, destination in expected.items():
            with self.subTest(loc=key):
                row = rows[key]
                self.assertEqual(row["source"], "placed")
                self.assertEqual(row["cache_review"], [])
                self.assertIn({"role": "destination", "tile": destination,
                               "collision": "clear_floor"}, row["tiles"])

        tunnel = rows[54161, (3655, 9814, 0), 1]
        self.assertIsNone(tunnel["cache_option"])
        self.assertTrue(tunnel["matching_option_ids"])
        self.assertNotIn("active_option", tunnel["cache_review"])


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PackedLocTeleportPlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(TEST_CACHE)
        cls.addClassCleanup(cls.cache.close)
        validate_cache(cls.cache)
        cls.defs = EntityDefs(PROJECT_DATA / "osrs-dumps").load()
        cls.multiway = MultiwayAreaIndex().load(PROJECT_DATA / "multiway.json")
        cls.varbits = VarbitStore(cls.cache)

    def setUp(self):
        self.maps = GameMapLoader(self.cache)
        self.world = LocWorld(self.maps.collision, self.maps._ensure_loc_types())
        self.world.loc_angles = self.maps.loc_angles
        self.world.static_locs = self.maps.static_locs
        self.bus = EventBus()
        self.dispatcher = InteractionDispatcher(self.defs, None)
        self.dispatcher._multiloc_table = build_multiloc_table(self.world.loc_types)
        self.dispatcher.loc_world = self.world
        self.dispatcher.bus = self.bus
        self.server = SimpleNamespace(loc_world=self.world, map_loader=self.maps, entity_defs=self.defs)
        self.arrival = Mock()
        self.bus.subscribe_unbound("loc-teleports:arrived", self.arrival)
        self.main = PlayerMainProcess(self.bus, Mock(), self.maps, Mock())
        self.tick = 0
        patcher = patch("engine.game.multiway_areas._index", self.multiway)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch("api.player_output.ui_api.clear_pending_action")
        patcher.start()
        self.addCleanup(patcher.stop)

    def _start(self):
        LadderScript().startup(self.bus, self.server)
        TransitionScript().startup(self.bus, self.server)
        self.playback = LocTeleportsScript()
        self.playback.startup(self.bus, self.server)

    def _player(self, x, z, level=0):
        self.maps.load_area(x, z, 8)
        return SimpleNamespace(
            username="tester", player_index=1, cur_x=x, cur_z=z, cur_level=level, prev_x=x, prev_z=z,
            varps=PlayerVarps(self.varbits), target_x=-1, target_z=-1, rebuild_sent=True,
            fully_ready=True, ticks_sent=0, player_info_state=Mock(_known_face_entity=None),
            _collision_ref=self.maps.collision, running=False, interaction=None, music_mode=1,
            logged_in=True, hp=10, packet_writer=Mock(), writer=Mock(),
        )

    def _tick(self, player):
        self.tick += 1
        asyncio.run(self.main.process(player, self.tick))

    def _enqueue_click(self, player, id_, x, z):
        payload = JagBuf(capacity=8)
        payload.p2(x)
        payload.p2(z)
        payload.p2_alt3(id_)
        payload.p1_alt2(0)
        payload.p1_alt2(0)
        self.assertTrue(self.dispatcher.handle(player, ClientProt.OPLOC1_V2[0], payload.to_bytes()))

    def _click(self, player, id_, x, z):
        self._enqueue_click(player, id_, x, z)
        self._tick(player)

    @staticmethod
    def _position(player):
        return player.cur_x, player.cur_z, player.cur_level

    @staticmethod
    def _packets(player, protocol):
        return [call.args[1] for call in player.packet_writer.send_raw.call_args_list
                if call.args[0] == protocol]

    def test_pilot_routes_use_the_captured_handler_tick_and_destination(self):
        self._start()
        fixtures = (
            (19790, (2328, 3494), (2328, 3496, 0), (1994, 4983, 3), 0),
            (8930, (2542, 3740), (2544, 3740, 0), (2545, 10143, 0), 1),
            (34514, (1311, 10185), (1311, 10188, 0), (1311, 3808, 0), 2),
        )
        for loc_id, source, start, destination, ticks in fixtures:
            with self.subTest(loc_id=loc_id):
                player = self._player(*start)
                player.varps.set_varbit(2780, 15)  # Eagles' Peak entrance's Enter variant
                self.arrival.reset_mock()
                self._click(player, loc_id, *source)
                for _ in range(ticks):
                    self.assertEqual(self._position(player), start)
                    self.arrival.assert_not_called()
                    self._tick(player)
                self.assertEqual(self._position(player), destination)
                self.arrival.assert_called_once_with(session=player, loc_id=loc_id, location=(*source, 0))
                if loc_id == 19790:
                    message = self._packets(player, ServerProt.MESSAGE_GAME)
                    self.assertEqual(message, [b"i\x00You enter the tunnel.\x00"])

    def test_lithkren_captured_sides_precede_the_same_ids_generic_climb(self):
        self._start()
        for start_z, destination_z in ((10468, 10473), (10473, 10468)):
            with self.subTest(start_z=start_z), patch("content.generic.locs.ladders.choice_dialog") as choice:
                player = self._player(3549, start_z)
                self._click(player, 32113, 3549, 10469)
                choice.assert_not_called()
                self.assertEqual(self._position(player), (3549, start_z, 0))
                self._tick(player)
                self.assertEqual(self._position(player), (3549, destination_z, 0))

        player = self._player(3549, 10409)
        with patch("content.generic.locs.ladders.choice_dialog") as choice:
            self._click(player, 32113, 3549, 10410)
            choice.assert_called_once()

    def test_explicit_content_keeps_priority_and_stale_multiloc_yields(self):
        explicit = Mock()
        self.bus.subscribe("loc_op1", 34514, explicit)
        self._start()
        player = self._player(1311, 10188)
        self._click(player, 34514, 1311, 10185)
        explicit.assert_called_once()
        self.assertEqual(self._position(player), (1311, 10188, 0))

        player = self._player(2328, 3496)
        player.varps.set_varbit(2780, 15)
        self._enqueue_click(player, 19926, 2328, 3494)
        self.assertIsNotNone(player.interaction)
        player.varps.set_varbit(2780, 10)
        self._tick(player)
        self.assertEqual(self._position(player), (2328, 3496, 0))
        self.arrival.assert_not_called()

    def test_araxyte_animation_fade_arrival_and_cleanup(self):
        self._start()
        player = self._player(3657, 3407)
        self._click(player, 42594, 3656, 3408)
        for _ in range(2):
            player.player_info_state.set_sequence.assert_not_called()
            self._tick(player)
        player.player_info_state.set_sequence.assert_called_once_with(2796, 0)
        self.assertEqual(len(self._packets(player, ServerProt.SYNTH_SOUND)), 1)
        self.assertEqual(len(self._packets(player, ServerProt.IF_OPENSUB)), 1)
        self._tick(player)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 2)
        self.assertEqual(self._position(player), (3657, 3407, 0))
        self.assertFalse(player.multiway_active)
        self._tick(player)
        self.assertEqual(self._position(player), (3679, 9797, 0))
        self.assertTrue(player.multiway_active)
        self.assertEqual(player.varps.get_varbit(4605), 1)
        self.arrival.assert_called_once()
        self._tick(player)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)
        self.assertEqual(len(self._packets(player, ServerProt.RUNCLIENTSCRIPT)), 2)
        self._tick(player)
        self.assertTrue(is_delayed(player))
        self._tick(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(len(self._packets(player, ServerProt.IF_CLOSESUB)), 1)

    def test_displacement_cancels_travel_and_restores_overlay(self):
        self._start()
        player = self._player(3657, 3407)
        self._click(player, 42594, 3656, 3408)
        for _ in range(3):
            self._tick(player)
        self.assertTrue(is_delayed(player))
        player.cur_x += 1
        self._tick(player)
        self.assertFalse(is_delayed(player))
        self.assertIsNone(player._loc_teleport)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 0)
        self.assertEqual(len(self._packets(player, ServerProt.IF_CLOSESUB)), 1)
        self.arrival.assert_not_called()

    def test_logout_restores_minimap_before_saving(self):
        self._start()
        player = self._player(3657, 3407)
        self._click(player, 42594, 3656, 3408)
        for _ in range(3):
            self._tick(player)
        self.assertEqual(player.varps.get_varbit(varbits.minimap_state), 2)

        def save(session):
            self.assertEqual(session.varps.get_varbit(varbits.minimap_state), 0)
            self.assertIsNone(session._loc_teleport)

        saving_service = SimpleNamespace(save=Mock(side_effect=save))
        logout = PlayerLogoutProcess({1: player}, Mock(), saving_service, self.bus)
        logout.queue_logout(player)
        logout.process()
        saving_service.save.assert_called_once_with(player)
        self.arrival.assert_not_called()

    def test_answer_can_move_on_its_own_tick_even_with_an_animation(self):
        self._start()
        player = self._player(3657, 3407)
        entry = self.playback.entries.entry_for(3656, 3408, 0, 1, 42594)
        self.playback.travel(player, entry, (3679, 9797, 0), answer={"animTick": 0, "tick": 0})
        player.player_info_state.set_sequence.assert_called_once_with(2796, 0)
        self.assertEqual(self._position(player), (3679, 9797, 0))
        self.arrival.assert_called_once()
