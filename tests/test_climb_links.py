"""Revision 243 generic climb routing and multiway arrival against cache 2796."""

from tests.movement_fixture import movement_processor
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.player.player import Player
from api.areas.multiway import MULTIWAY_INDICATOR_VARBIT, update_multiway_indicator
from api.cache.cache_store import CacheStore
from api.parsers.entity_defs import EntityDefs
from config import DATA_DIR
from api.locs.climb_links import DECLARED_LINKS, UP
from content.generic.locs.ladders import LadderScript
from api.locs.transport_connections import LocTransitions
from engine.events.event_bus import EventBus
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc_world import LocWorld
from engine.game.multiway_areas import MultiwayAreaIndex
from engine.game.player_queue import process_queues
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.map.map_loader import GameMapLoader
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from web.cache_transport import validate_cache


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PackedClimbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(TEST_CACHE))
        cls.addClassCleanup(cls.cache.close)
        validate_cache(cls.cache)
        cls.defs = EntityDefs(DATA_DIR / "osrs-dumps").load()
        cls.multiway = MultiwayAreaIndex().load(DATA_DIR / "multiway.json")

    def setUp(self):
        self.map_loader = GameMapLoader(self.cache)
        self.world = LocWorld(self.map_loader.collision, self.map_loader._ensure_loc_types(),
                                  updates=ZoneUpdateMap(), loc_zones=self.map_loader.loc_zones)
        self.world.loc_angles = self.map_loader.loc_angles
        self.dispatcher = InteractionDispatcher(self.defs, None)
        self.dispatcher.loc_world = self.world
        self.bus = EventBus()
        self.dispatcher.bus = self.bus
        self.script = LadderScript()
        self.script.startup(script_context(self.bus), SimpleNamespace(loc_world=self.world, map_loader=self.map_loader))
        for target, replacement in (
            ("api.player_output.ui_api.clear_pending_action", Mock()),
            ("engine.game.multiway_areas._index", self.multiway),
        ):
            patcher = patch(target, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _session(self, x, z, plane):
        self.map_loader.load_area(x, z, 6)
        varps = Mock()
        varps.flush_changed.return_value = ()
        player = Player(username="tester", cur_x=x, cur_z=z, cur_level=plane,
                        prev_x=x, prev_z=z, varps=varps)
        player.player_info_state = Mock(_known_face_entity=None)
        player._collision_ref = self.world.collision
        player.logged_in = True
        player.current_map_clock = player.processed_map_clock = 9
        return player

    @staticmethod
    def _next_tick(player):
        player.current_map_clock += 1
        player.processed_map_clock = player.current_map_clock
        process_queues(player)

    @staticmethod
    def _position(player):
        return player.cur_x, player.cur_z, player.cur_level

    def _click(self, player, id_, x, z, slot=1):
        buf = JagBuf(capacity=8)
        if slot == 1:
            opcode = ClientProt.OPLOC1_V2
            buf.p2(x)
            buf.p2(z)
            buf.p2_alt3(id_)
            buf.p1_alt2(0)
            buf.p1_alt2(0)
        else:
            opcode = ClientProt.OPLOC2_V2
            buf.p1_alt1(0)
            buf.p2_alt2(id_)
            buf.p2(z)
            buf.p2_alt1(x)
            buf.p1(0)
        self.assertTrue(self.dispatcher.handle(player, opcode[0], buf.to_bytes()))
        self.assertIsNotNone(player.interaction)
        process_interaction(player, movement_processor(self.map_loader.collision), self.bus, player.current_map_clock)

    def test_wizards_tower_climb_updates_multiway_on_arrival_in_both_directions(self):
        player = self._session(3105, 3162, 0)
        update_multiway_indicator(player)
        self.assertTrue(player.multiway_active)

        self._click(player, 2147, 3104, 3162)
        player.player_info_state.set_sequence.assert_called_once_with(827, 0)
        self.assertEqual(self._position(player), (3105, 3162, 0))
        update_multiway_indicator(player)
        player.varps.set_varbit.assert_called_once_with(MULTIWAY_INDICATOR_VARBIT, 1)

        self._next_tick(player)
        self.assertEqual(self._position(player), (3104, 9576, 0))
        update_multiway_indicator(player)
        player.varps.set_varbit.assert_called_with(MULTIWAY_INDICATOR_VARBIT, 0)

        player.player_info_state.reset_mock()
        player.prev_x, player.prev_z = player.cur_x, player.cur_z
        # The fixture skips PlayerBuildAreaProcessor after the underground telejump.
        self.map_loader.load_area(player.cur_x, player.cur_z, radius=80)
        self._click(player, 2148, 3103, 9576)
        player.player_info_state.set_sequence.assert_called_once_with(828, 0)
        self._next_tick(player)
        self.assertEqual(self._position(player), (3105, 3162, 0))
        update_multiway_indicator(player)
        player.varps.set_varbit.assert_called_with(MULTIWAY_INDICATOR_VARBIT, 1)

    def test_lumbridge_top_floor_follows_the_whole_staircase_without_animation(self):
        player = self._session(3205, 3209, 0)
        self._click(player, 56230, 3204, 3207, slot=2)
        self.assertEqual(self._position(player), (3205, 3209, 2))
        player.player_info_state.set_sequence.assert_not_called()

    def test_middle_floor_climb_asks_and_chooses_the_direction(self):
        player = self._session(3165, 3307, 1)
        with patch("content.generic.locs.ladders.choice_dialog") as choice:
            self._click(player, 12965, 3164, 3307)
            _, title, options, answer = choice.call_args.args
        self.assertEqual(title, "Which way would you like to climb?")
        self.assertEqual(options, ("Climb up", "Climb down"))
        self.assertEqual(self._position(player), (3165, 3307, 1))
        player.player_info_state.set_sequence.assert_not_called()
        answer(2)
        player.player_info_state.set_sequence.assert_called_once_with(827, 0)
        self._next_tick(player)
        self.assertEqual(self._position(player), (3165, 3307, 0))

    def test_middle_floor_answer_is_cancelled_if_the_player_has_moved(self):
        player = self._session(3165, 3307, 1)
        with patch("content.generic.locs.ladders.choice_dialog") as choice:
            self._click(player, 12965, 3164, 3307)
            answer = choice.call_args.args[3]
        player.cur_x += 1
        answer(1)
        self._next_tick(player)
        self.assertEqual(self._position(player), (3166, 3307, 1))
        player.player_info_state.set_sequence.assert_not_called()

    def test_removed_destination_loc_does_not_fall_through_to_an_empty_floor(self):
        player = self._session(3165, 3307, 1)
        links = self.script.links
        start = self._position(player)
        source = links.placed(12965, 3164, 3307, 1)
        other = links.other_end(source, UP)
        self.assertEqual((other.x, other.z, other.plane), (3164, 3307, 2))
        self.world.loc_del(other.x, other.z, other.plane, other.id, other.shape, other.angle)
        self.assertIsNone(links.destination(source, UP, start))
        self.assertIsNone(links.adjacent_floor(source, UP, "Ladder", start))

    def test_declared_tsps_endpoints_exist_and_all_explicit_landings_match(self):
        links = self.script.links
        self.assertEqual(len(DECLARED_LINKS), 36)
        for (id_, x, z, plane), declared in DECLARED_LINKS.items():
            with self.subTest(loc=(id_, x, z, plane)):
                self.map_loader.load_area(x, z, 4)
                loc = links.placed(id_, x, z, plane)
                self.assertIsNotNone(loc)
                other = links.other_end(loc, declared.direction)
                self.assertEqual(other[:4], declared.other)
                if declared.landing:
                    self.assertEqual(links.destination(loc, declared.direction, (x, z, plane)),
                                     declared.landing)


class RecordedClimbTests(unittest.TestCase):
    def test_a_fixed_recording_requires_a_local_origin_for_ladder_compatibility(self):
        catalog = LocTransitions([{
            "id": 2147, "option": "Climb-down", "climb": True, "to": [3104, 9576, 0],
            "sides": [{"from": [3105, 3162, 0], "to": [3104, 9576, 0]}],
        }])
        loc = {"id": 2147, "x": 3104, "z": 3162}
        self.assertEqual(
            catalog.recorded_destination(loc, "climb-down", (3105, 3162, 0), climb=True),
            (3104, 9576, 0),
        )
        other_placement = {"id": 2147, "x": 3201, "z": 3200}
        self.assertIsNone(
            catalog.recorded_destination(other_placement, "climb-down", (3200, 3200, 0), climb=True)
        )
        self.assertIsNone(
            catalog.recorded_destination(loc, "climb-down", (3105, 3162, 1), climb=True)
        )
