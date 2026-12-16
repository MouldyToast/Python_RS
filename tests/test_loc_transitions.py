"""The merged revision 243 loc catalog through the transition event handler."""

from engine.plugin.scripts.script_context import script_context
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from content.generic.locs.transitions import TransitionScript
from api.locs.transport_connections import destination_for, load_transitions
from engine.events.event_bus import EventBus


class LocTransitionTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_transitions()
        self.bus = EventBus()
        definitions = {
            2: SimpleNamespace(ops={1: "Enter"}),
            6481: SimpleNamespace(ops={1: "Enter"}),
            12743: SimpleNamespace(ops={}),
            12744: SimpleNamespace(ops={1: "Open"}),
            1814: SimpleNamespace(ops={1: "Pull"}),
        }
        self.server = SimpleNamespace(
            entity_defs=SimpleNamespace(locs=definitions),
            map_loader=SimpleNamespace(loc_angles={}),
        )
        with patch("content.generic.locs.transitions.get_pairs",
                   return_value=SimpleNamespace(transition_pairs={})):
            TransitionScript().startup(script_context(self.bus), self.server)

    def _click(self, loc_id, x, z, *, plane=0):
        session = SimpleNamespace(cur_x=x, cur_z=z - 1, cur_level=plane)
        with patch("content.generic.locs.transitions.telejump") as move:
            self.assertTrue(self.bus.publish(
                "loc_transition_op1", loc_id, session=session, dispatcher=object(),
                info={"id": loc_id, "x": x, "z": z},
            ))
        return session, move

    def test_reviewed_portal_uses_its_tsps_landing(self):
        session, move = self._click(6481, 3233, 2888)
        move.assert_called_once_with(session, 3233, 9312, 0)

    def test_tsps_landing_wins_at_the_exact_placement(self):
        session, move = self._click(2, 2622, 3392)
        move.assert_called_once_with(session, 2620, 9797, 0)
        self.assertIsNone(self.catalog.entry_for({"id": 2, "x": 2622, "z": 3392}, 1, 1))

    def test_lever_uses_the_same_catalog(self):
        session, move = self._click(1814, 2561, 3311)
        move.assert_called_once_with(session, 3154, 3924, 0)

    def test_authored_op_is_registered_without_a_dump_label(self):
        self.assertTrue(self.bus.keyed.contains("loc_transition_op1", 12743))

    def test_multiloc_route_uses_the_recorded_cache_state(self):
        self.assertTrue(self.bus.keyed.contains("loc_transition_op1", 12744))
        entry = next(row for key, row in self.catalog.placed.items() if key[0] == 12743)
        loc = {"id": 12744, "base_id": 12743, "x": entry["x"], "z": entry["y"]}
        self.assertIs(self.catalog.entry_for(loc, 1, entry["z"]), entry)
        loc["base_id"] += 2
        self.assertIsNone(self.catalog.entry_for(loc, 1, entry["z"]))

    def test_sides_use_the_tsps_nearest_approach_tile(self):
        entry = self.catalog.entry_for({"id": 51, "x": 2662, "z": 3500}, 1, 0)
        self.assertIsNotNone(entry)
        self.assertEqual(destination_for(entry, (2661, 3500, 0)), (2662, 3500, 0))
        self.assertEqual(destination_for(entry, (2662, 3500, 0)), (2661, 3500, 0))
