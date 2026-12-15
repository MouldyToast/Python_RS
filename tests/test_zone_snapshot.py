"""Synthetic locations verify the reusable zone snapshot compiler and callers."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.instances.zone_snapshot import encode_zone_snapshot
from api.sailing.boat_scene import build_deck_loc_packets, _place_deck_locs
from content.skills.sailing import sailing_shipyard
from content.skills.sailing.sailing_defs import DeckLoc
from api.sailing.facility_definitions import (
    SailingHotspotDefinition, SailingFacilityDefinitions, SailingFacilityDefinition,
)
from net.zone_codecs import build_loc_add_change, full_header


class ZoneSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.region = SimpleNamespace(base_x=6400, base_z=64)

    def test_sorted_zones_preserve_order_and_empty_plane_headers(self):
        # Deliberately interleave zones, levels, and two placements on a tile.
        locs = (DeckLoc(123, 6408, 72, 1, 10, 1, 2),
                DeckLoc(124, 6401, 66, 3, 22, 0, 0),
                DeckLoc(125, 6401, 66, 1, 10, 2, 7),
                DeckLoc(126, 6408, 72, 1, 22, 3, 1))
        packets = encode_zone_snapshot(self.region, iter(locs))
        self.assertEqual([packet[:2] for packet in packets], [
            full_header(6400, 64, 6400, 64, 0),
            full_header(6400, 64, 6400, 64, 1),
            build_loc_add_change(125, 6401, 66, 10, 2, op_flags=7),
            full_header(6400, 64, 6408, 72, 1),
            build_loc_add_change(123, 6408, 72, 10, 1, op_flags=2),
            build_loc_add_change(126, 6408, 72, 22, 3, op_flags=1),
            full_header(6400, 64, 6400, 64, 2),
            full_header(6400, 64, 6400, 64, 3),
            build_loc_add_change(124, 6401, 66, 22, 0, op_flags=0),
        ])
        self.assertEqual(packets[4][2], "WE_LOC_ADD(123@6408,72,L1)")
        preview = encode_zone_snapshot(self.region, locs, include_level_in_context=False)
        self.assertEqual([p[:2] for p in preview], [p[:2] for p in packets])
        self.assertEqual(preview[4][2], "WE_LOC_ADD(123@6408,72)")

    def test_empty_snapshot_and_invalid_plane(self):
        self.assertEqual([p[:2] for p in encode_zone_snapshot(self.region, [])],
                         [full_header(6400, 64, 6400, 64, plane) for plane in range(4)])
        with self.assertRaisesRegex(ValueError, "Invalid location plane 4"):
            encode_zone_snapshot(self.region, [DeckLoc(123, 6400, 64, 4, 10, 0, 0)])

    def test_live_snapshot_changes_flags_without_mutating_placements(self):
        sail = SimpleNamespace(linen_loc_id=123)
        locs = (DeckLoc(123, 6401, 65, 1, 10, 0, 2), DeckLoc(124, 6402, 65, 1, 10, 0, 3))
        base = encode_zone_snapshot(self.region, locs)
        self.assertEqual(build_deck_loc_packets(self.region, sail, locs, None), base)
        changed = build_deck_loc_packets(self.region, sail, locs, 16)
        self.assertEqual(changed[2][:2], build_loc_add_change(123, 6401, 65, 10, 0, op_flags=16))
        self.assertEqual(changed[3], base[3])
        self.assertEqual(locs[0].op_flags, 2)
        self.assertEqual(build_deck_loc_packets(self.region, sail, locs, None), base)

    def test_live_deck_uses_loaded_hotspot_and_ignores_empty_slot(self):
        boat = SimpleNamespace(key="raft", subscene_base=(100, 200), deck_locs=[])
        hotspots = (
            SailingHotspotDefinition(0, 125, 103, 203, 1, 1, 3, 1, 200, (201,)),
            SailingHotspotDefinition(1, 126, 110, 201, 1, 1, 0, 1, 201, (201,)),
        )
        facility = SailingFacilityDefinition(201, (127,), (), 1, 1, "Fixture", 0)
        definitions = SailingFacilityDefinitions({0: hotspots}, {201: facility})
        session = SimpleNamespace(varps=Mock())
        session.varps.get_varbit.side_effect = [1, 0]
        with patch("api.sailing.boat_scene.toggle_facility_collision") as collision:
            placements = _place_deck_locs(session, self.region, boat, 2, definitions)
        self.assertEqual(placements, (DeckLoc(127, 6403, 67, 1, 10, 1, 15),))
        collision.assert_called_once_with(session, placements[0])

    def test_preview_projects_model_flags_and_facilities_before_encoding(self):
        # Synthetic object IDs and template coordinates, not a real deck layout.
        deck = [DeckLoc(123, 101, 201, 1, 10, 2, 6), DeckLoc(124, 109, 201, 1, 10, 0, 4)]
        hotspots = (SailingHotspotDefinition(0, 125, 103, 203, 1, 1, 0, 1, 200, ()),
                    SailingHotspotDefinition(1, 126, 110, 201, 1, 3, 0, 1, 201, ()))
        boat = SimpleNamespace(key="fixture", subscene_base=(100, 200), deck_locs=deck,
                               helm_tile=(101, 201), sail=SimpleNamespace(wood_tile=(109, 201), linen_tile=(108, 201)))
        session = SimpleNamespace(varps=Mock())
        session.varps.get_varbit.side_effect = [2, 8]
        facilities = Mock()
        facilities.hotspots_for.return_value = hotspots
        facilities.get_facility.side_effect = [SailingFacilityDefinition(201, (127,), (), 1, 1, "Fixture", 14), None]
        with patch("api.sailing.boat_scene.toggle_facility_collision") as collision:
            actual = sailing_shipyard._build_shipyard_deck_locs(self.region, boat, session, 2, facilities)
        expected = encode_zone_snapshot(self.region, [
            DeckLoc(123, 6401, 65, 1, 10, 2, sailing_shipyard.OPFLAGS_SHIPYARD_HELM),
            DeckLoc(124, 6409, 65, 1, 10, 0, sailing_shipyard.OPFLAGS_SHIPYARD_SAIL),
            DeckLoc(127, 6403, 67, 1, 10, 2, 16),
            DeckLoc(126, 6410, 65, 1, 10, 3, 1),
        ], include_level_in_context=False)
        self.assertEqual(actual, expected)
        self.assertEqual(facilities.get_facility.call_args_list[0].args, ("fixture", 0, 1))
        self.assertEqual(facilities.get_facility.call_args_list[1].args, ("fixture", 1, 7))
        self.assertEqual([call.args[1] for call in collision.call_args_list], [
            DeckLoc(127, 6403, 67, 1, 10, 2, 16), DeckLoc(126, 6410, 65, 1, 10, 3, 1),
        ])
        self.assertEqual(deck[0], DeckLoc(123, 101, 201, 1, 10, 2, 6))
