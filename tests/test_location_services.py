"""Location service coverage without requiring a packed game cache."""

from or_cache.types.object_server_type import ObjectServerType
from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch, call

from api.player.player import Player
from api.locs import climb_links, loc_pairs, transport_connections
from content.generic.locs import doors, ladders, transitions
from engine.events.event_bus import EventBus


class LocationServicesTests(unittest.TestCase):
    def test_plugins_share_one_pair_discovery_cache(self):
        expected = loc_pairs.PairSets({1: 2}, {3: 4})
        server = object()
        with (patch.object(loc_pairs, "_cache", None),
              patch.object(loc_pairs, "_build", return_value=expected) as build):
            self.assertIs(doors.get_pairs(server), expected)
            self.assertIs(transitions.get_pairs(server), expected)
            build.assert_called_once_with(server)

    def test_partner_uses_loaded_nearest_placement_before_loading_more_maps(self):
        angles = {(3203, 3200, 0, 42): 0, (3201, 3200, 1, 42): 0}
        loader = Mock()
        self.assertEqual(loc_pairs.find_partner_pos(angles, 42, 3200, 3200, loader),
                         (3201, 3200, 1))
        loader.load_area.assert_not_called()

    def test_partner_dungeon_fallback_loads_before_rescanning(self):
        angles = {}
        def load(x, z, radius):
            if z == 9600:
                angles[(x + 1, z, 0, 42)] = 0
        loader = Mock(load_area=Mock(side_effect=load))
        self.assertEqual(loc_pairs.find_partner_pos(angles, 42, 3200, 3200, loader),
                         (3201, 9600, 0))
        self.assertEqual(loader.load_area.call_args_list, [call(3200, 9600, radius=16)])

    def test_both_plugins_share_the_committed_transport_catalog(self):
        catalog = transport_connections.load_transitions()
        self.assertIs(ladders.load_transitions(), catalog)
        self.assertIs(transitions.tc.load_transitions(), catalog)
        project = Path(__file__).resolve().parents[1]
        self.assertEqual(transport_connections._CATALOG_PATH,
                         project / "data/transports/loc_transitions.json")
        self.assertTrue(catalog.placed)
        self.assertTrue(climb_links.DECLARED_LINKS)

    def make_staircase(self):
        types = {
            900001: ObjectServerType(900001, name="Staircase", actions={1: "Climb-up"}),
            900002: ObjectServerType(900002, name="Staircase", actions={1: "Climb-down"}),
        }
        placements = {(3200, 3200, 0, 900001): (10, 0),
                      (3200, 3200, 1, 900002): (10, 0)}
        world = SimpleNamespace(
            loc_types=types, loc_angles=placements,
            live_loc_is=lambda x, z, plane, id_: placements.get((x, z, plane, id_), (None, None)),
            dynamic_locs_at=lambda *args: (),
            collision=SimpleNamespace(get=lambda *args: 0),
        )
        def nearby(x, z, plane, radius):
            return [key for key in placements
                    if key[2] == plane and abs(key[0] - x) <= radius and abs(key[1] - z) <= radius]
        loader = Mock(nearby_loc_keys=nearby, can_travel=lambda *args: True)
        bus = EventBus()
        script = ladders.LadderScript()
        script.startup(script_context(bus), SimpleNamespace(loc_world=world, map_loader=loader))
        return bus, script, placements

    def test_staircase_plugin_resolves_live_landing_through_climb_service(self):
        bus, script, _ = self.make_staircase()
        player = Player(cur_x=3199, cur_z=3200, cur_level=0)
        with patch.object(ladders, "telejump") as move:
            self.assertTrue(bus.publish("loc_op1", 900001, session=player,
                                        dispatcher=object(), info={"id": 900001, "x": 3200, "z": 3200}))
        move.assert_called_once_with(player, 3199, 3200, 1)
        self.assertIsInstance(script.links, climb_links.ClimbLinks)

    def test_staircase_plugin_does_not_move_when_destination_is_removed(self):
        bus, _, placements = self.make_staircase()
        del placements[(3200, 3200, 1, 900002)]
        player = Player(cur_x=3199, cur_z=3200, cur_level=0)
        with patch.object(ladders, "telejump") as move:
            self.assertTrue(bus.publish("loc_op1", 900001, session=player,
                                        dispatcher=object(), info={"id": 900001, "x": 3200, "z": 3200}))
        move.assert_not_called()
