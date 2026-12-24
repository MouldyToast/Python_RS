"""Revision 243 generic climb routing and multiway arrival against cache 2796."""

from engine.world import current_world
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.areas.multiway import MULTIWAY_INDICATOR_VARBIT
from config import DATA_DIR
from api.locs.climb_links import DECLARED_LINKS, UP
from api.player_output.interfaces import InterfaceState
from content.generic.locs.ladders import LadderScript
from api.locs.transport_connections import LocTransitions
from engine.events.event_bus import EventBus
from engine.game.multiway_areas import MultiwayAreaIndex
from engine.game.movement import set_route
from engine.game.player_queue import is_delayed, process_queues
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.process.player_area_processor import process_player_areas
from net.client_encoders import oploc
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from tests.fixtures import MapTestCase


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class PackedClimbTests(MapTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.multiway = MultiwayAreaIndex().load(DATA_DIR / "multiway.json")

    def setUp(self):
        super().setUp()
        self.dispatcher = InteractionDispatcher(self.defs, None)
        self.dispatcher.loc_world = self.world
        self.bus = EventBus()
        self.dispatcher.bus = self.bus
        self.script = LadderScript()
        self.script.startup(self.bus, SimpleNamespace(loc_world=self.world, map_loader=self.map_loader))
        current_world().zone_updates.clear_pending()
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.enterContext(patch.object(current_world(), "multiway_areas", self.multiway))

    def _session(self, x, z, plane):
        self.map_loader.load_area(x, z, 6)
        varps = Mock()
        varps.flush_changed.return_value = ()
        return SimpleNamespace(username="tester", cur_x=x, cur_z=z, cur_level=plane,
                               prev_x=x, prev_z=z, varps=varps, target_x=-1, target_z=-1,
                               ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
                               player_info_state=Mock(active_face_entity=None),
                               _collision_ref=self.world.collision, running=False,
                               interaction=None, logged_in=True)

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
        process_interaction(player, self.map_loader, self.bus, 9)

    def test_wizards_tower_climb_updates_multiway_on_arrival_in_both_directions(self):
        player = self._session(3105, 3162, 0)
        process_player_areas(player)
        self.assertTrue(player.multiway_active)

        self._click(player, 2147, 3104, 3162)
        player.player_info_state.set_sequence.assert_called_once_with(827, 0)
        self.assertEqual(self._position(player), (3105, 3162, 0))
        process_player_areas(player)
        player.varps.set_varbit.assert_called_once_with(MULTIWAY_INDICATOR_VARBIT, 1)

        process_queues(player)
        self.assertEqual(self._position(player), (3104, 9576, 0))
        process_player_areas(player)
        player.varps.set_varbit.assert_called_with(MULTIWAY_INDICATOR_VARBIT, 0)

        player.player_info_state.reset_mock()
        player.prev_x, player.prev_z = player.cur_x, player.cur_z
        self.map_loader.load_area(player.cur_x, player.cur_z, 6)
        self._click(player, 2148, 3103, 9576)
        player.player_info_state.set_sequence.assert_called_once_with(828, 0)
        process_queues(player)
        self.assertEqual(self._position(player), (3105, 3162, 0))
        process_player_areas(player)
        player.varps.set_varbit.assert_called_with(MULTIWAY_INDICATOR_VARBIT, 1)

    def test_rebuilt_source_tile_cancels_ladder_arrival_even_with_the_same_geometry(self):
        player = self._session(3105, 3162, 0)
        self._click(player, 2147, 3104, 3162)
        self.assertTrue(is_delayed(player))
        key = (3104, 3162, 0, 2147)
        shape, angle = self.world.loc_angles[key]
        self.world.loc_angles[key] = (shape, angle)
        process_queues(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(self._position(player), (3105, 3162, 0))

    def test_route_replacement_at_ladder_start_cancels_climb(self):
        player = self._session(3105, 3162, 0)
        self._click(player, 2147, 3104, 3162)
        self.assertTrue(is_delayed(player))
        set_route(player, 3106, 3162)
        process_queues(player)
        self.assertFalse(is_delayed(player))
        self.assertEqual(self._position(player), (3105, 3162, 0))
        self.assertEqual(player.target_x, 3106)

    def test_lumbridge_top_floor_follows_the_whole_staircase_without_animation(self):
        player = self._session(3205, 3209, 0)
        self._click(player, 56230, 3204, 3207, slot=2)
        self.assertEqual(self._position(player), (3205, 3209, 2))
        player.player_info_state.set_sequence.assert_not_called()

    def test_middle_floor_climb_asks_and_chooses_the_direction(self):
        player = self._session(3165, 3307, 1)
        with patch("content.generic.locs.loc_teleports.choice_dialog") as choice:
            self._click(player, 12965, 3164, 3307)
            _, title, options, answer = choice.call_args.args
        self.assertEqual(title, "Climb up or down the ladder?")
        self.assertEqual(options, ["Climb Up.", "Climb Down."])
        self.assertEqual(self._position(player), (3165, 3307, 1))
        player.player_info_state.set_sequence.assert_not_called()
        answer(2)
        player.player_info_state.set_sequence.assert_called_once_with(827, 0)
        process_queues(player)
        self.assertEqual(self._position(player), (3165, 3307, 1))
        self.assertTrue(is_delayed(player))
        process_queues(player)
        self.assertEqual(self._position(player), (3165, 3307, 0))
        self.assertFalse(is_delayed(player))

    def test_captured_up_answer_uses_recorded_tile_one_cycle_after_reply(self):
        player = self._session(3165, 3307, 1)
        with patch("content.generic.locs.loc_teleports.choice_dialog") as choice:
            self._click(player, 12965, 3164, 3307)
            choice.call_args.args[3](1)
        player.player_info_state.set_sequence.assert_called_once_with(828, 0)
        process_queues(player)
        self.assertEqual(self._position(player), (3165, 3307, 1))
        process_queues(player)
        self.assertEqual(self._position(player), (3164, 3306, 2))

    def test_previous_step_defers_animation_and_staircase_by_one_cycle(self):
        player = self._session(3165, 3307, 0)
        player.last_move_cycle = 8
        self._click(player, 12964, 3164, 3307)
        player.player_info_state.set_sequence.assert_not_called()
        self.assertTrue(is_delayed(player))
        process_queues(player)
        player.player_info_state.set_sequence.assert_called_once_with(828, 0)
        self.assertEqual(player.cur_level, 0)
        process_queues(player)
        self.assertEqual(player.cur_level, 1)
        self.assertFalse(is_delayed(player))

        player = self._session(3205, 3209, 0)
        player.last_move_cycle = 8
        self._click(player, 56230, 3204, 3207, slot=2)
        self.assertEqual(player.cur_level, 0)
        process_queues(player)
        self.assertEqual(player.cur_level, 2)
        player.player_info_state.set_sequence.assert_not_called()

    def test_staircase_return_prefers_map_over_legacy_placement_from_both_sides(self):
        for x, z in ((3205, 3209), (3206, 3208)):
            player = self._session(x, z, 1)
            packet, payload = oploc(3, 16672, 3204, 3207)
            self.assertTrue(self.dispatcher.handle(player, packet[0], payload))
            process_interaction(player, self.map_loader, self.bus, 9)
            self.assertEqual(self._position(player), (x, z, 0))
            player.player_info_state.set_sequence.assert_not_called()

    def test_captured_tower_ladders_skip_the_middle_floor_in_both_directions(self):
        for x, z, px, pz in ((2388, 3793, 2387, 3793), (2388, 3804, 2387, 3804),
                             (2410, 3823, 2410, 3824), (2421, 3823, 2421, 3824)):
            for loc, floor in ((21395, 0), (21396, 2)):
                with self.subTest(x=x, z=z, floor=floor):
                    player = self._session(px, pz, floor)
                    self._click(player, loc, x, z)
                    if floor == 0:
                        player.player_info_state.set_sequence.assert_not_called()
                        process_queues(player)
                    # TSPS specifies 828 even on the way back down.
                    player.player_info_state.set_sequence.assert_called_once_with(828, 0)
                    self.assertEqual(self._position(player), (px, pz, floor))
                    process_queues(player)
                    self.assertEqual(self._position(player), (px, pz, 2 - floor))

    def test_climb_cancelled_on_death_or_private_area_replacement(self):
        for death in (False, True):
            player = self._session(3165, 3307, 0)
            manager = Mock()
            with patch.object(current_world(), "instance_manager", manager):
                self._click(player, 12964, 3164, 3307)
                if death:
                    player.hp = 0
                else:
                    manager.session_for_player.return_value = object()
                process_queues(player)
            self.assertEqual(player.cur_level, 0)
            self.assertFalse(is_delayed(player))

    def test_middle_floor_answer_is_cancelled_if_the_player_has_moved(self):
        player = self._session(3165, 3307, 1)
        with patch("content.generic.locs.loc_teleports.choice_dialog") as choice:
            self._click(player, 12965, 3164, 3307)
            answer = choice.call_args.args[3]
        player.cur_x += 1
        answer(1)
        process_queues(player)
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
                self.map_loader.load_area(declared.other[1], declared.other[2], 4)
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
