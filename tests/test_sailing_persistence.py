"""Exercise persistence through both account loader stages."""

from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry, PersistenceSegment
from api.account.loader.account_loader import AccountLoader
from api.sailing.sailing_state import (
    BoatLocation, get_sailing_state, _SLOT_OWNED, _SLOT_TYPE, boat_slot_varbit,
)
from content.skills.sailing import sailing_gangplank as flow
from api.sailing.dock_definitions import DOCK_LIST
from content.skills.sailing.sailing_defs import VB_LAST_PERSONAL_BOAT
from engine.game.varbits import PlayerVarps, VarbitStore


class SailingPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.dock = DOCK_LIST[0]
        self.owners = [boat_slot_varbit(slot, _SLOT_OWNED) for slot in range(1, 6)]
        self.types = [boat_slot_varbit(slot, _SLOT_TYPE) for slot in range(1, 6)]
        store = VarbitStore()
        # Synthetic backing varp layout, using the production PlayerVarps class.
        store.defs = {key: (key, 0, 3) for key in
                      self.owners + self.types + [VB_LAST_PERSONAL_BOAT]}
        self.session = SimpleNamespace(username="Fixture", varps=PlayerVarps(store),
                                       cur_x=100, cur_z=100, cur_level=0)
        self.registry = PersistenceRegistry()
        self.segment = flow.SailingPersistence()
        self.registry.register(self.segment)
        self.loader = AccountLoader(None, persistence_registry=self.registry)
        self.saved_varps = {self.owners[0]: 1, self.owners[1]: 1,
                            self.types[1]: 1, VB_LAST_PERSONAL_BOAT: 2}

    def modern(self, active=2):
        return {"boats": {
            "1": {"slot": 1, "type": "raft", "location": {
                "kind": "docked", "dock": self.dock.name, "pose": [100, 200, 3]}},
            "2": {"slot": 2, "type": "skiff", "location": {
                "kind": "at_sea", "dock": self.dock.name, "pose": [200, 300, 4]}},
        }, "active_boat_slot": active, "return_point": list(self.dock.return_coords)}

    def load(self, sailing, varps):
        saved = {"varps": varps, "sailing": sailing}
        self.loader.apply_entity(self.session, saved)
        self.session.varps.reset()
        self.loader.apply_varps(self.session, saved)

    def test_legacy_migration_uses_restored_ownership_and_type(self):
        saved = {"varps": self.saved_varps, "sailing": {"docked_boats": {
            "1": {"dock": self.dock.name, "pose": [100, 200, 3]},
            "2": {"dock": self.dock.name, "pose": [200, 300, 4]},
            "3": {"dock": self.dock.name, "pose": [300, 400, 5]},
        }}}
        self.loader.apply_entity(self.session, saved)
        self.assertEqual(get_sailing_state(self.session).boats, {})
        self.session.varps.reset()
        self.loader.apply_varps(self.session, saved)
        state = get_sailing_state(self.session)
        self.assertEqual(set(state.boats), {1, 2})
        self.assertEqual(state.boats[2].type, "skiff")
        self.assertEqual(state.active_boat_slot, 2)
        self.assertEqual(state.boats[2].location.pose, (200, 300, 4))

    def test_modern_active_pose_survives_both_login_stages(self):
        data = {"varps": self.saved_varps, "sailing": self.modern(active="2")}
        self.loader.apply_entity(self.session, data)
        self.assertEqual(flow._saved_sea_boat(self.session).slot, 2)
        self.session.varps.reset()
        self.loader.apply_varps(self.session, data)
        self.assertEqual(flow._validated_login_boat(self.session).location,
                         BoatLocation("at_sea", self.dock.name, (200, 300, 4)))
        self.assertIsNone(self.session._login_recovery_dock)

    def test_unowned_active_record_recovers_without_spawning_or_granting(self):
        self.load(self.modern(), {self.owners[0]: 1})
        state = get_sailing_state(self.session)
        self.assertEqual(set(state.boats), {1})
        self.assertIsNone(state.active_boat_slot)
        self.assertEqual(self.session._login_recovery_dock, self.dock.name)
        with ExitStack() as stack:
            recover = stack.enter_context(patch.object(flow, "_recover_login_boat"))
            queue = stack.enter_context(patch.object(flow, "queue_action"))
            stack.enter_context(patch.object(flow, "mes"))
            flow._login_embark_tick0(self.session, Mock())
            recover.assert_called_once_with(self.session, self.dock)
            queue.assert_not_called()
        self.assertEqual(self.session.varps.get_varbit(self.owners[1]), 0)

    def test_ownership_is_rechecked_at_deferred_embark(self):
        self.load(self.modern(), self.saved_varps)
        self.session.varps.set_varbit(self.owners[1], 0)
        with (patch.object(flow, "_recover_login_boat") as recover,
              patch.object(flow, "_alloc_boat_instance") as allocate,
              patch.object(flow, "mes")):
            flow._login_embark_tick1(self.session, Mock())
        recover.assert_called_once_with(self.session, self.dock)
        allocate.assert_not_called()
        self.assertEqual(set(get_sailing_state(self.session).boats), {1})

    def test_recovery_uses_shore_anchor_and_clears_transition(self):
        self.session._login_recovery_dock = self.dock.name
        self.session._login_fade_active = True
        with ExitStack() as stack:
            jump = stack.enter_context(patch.object(flow, "telejump"))
            clear = stack.enter_context(patch.object(flow, "_clear_boat_state"))
            shore = stack.enter_context(patch.object(flow, "_restore_shore_ui"))
            stack.enter_context(patch.object(flow, "_set_varbit"))
            stack.enter_context(patch.object(flow, "_flush_varps"))
            fade = stack.enter_context(patch.object(flow, "_fade_from_black"))
            flow._recover_login_boat(self.session, self.dock)
            jump.assert_called_once_with(self.session, *self.dock.return_coords)
            clear.assert_called_once_with(self.session)
            shore.assert_called_once_with(self.session)
            fade.assert_called_once_with(self.session)
        self.assertFalse(self.session._login_fade_active)
        self.assertIsNone(self.session._login_recovery_dock)

    def test_disconnect_before_recovery_tick_saves_shore_coords(self):
        self.load(self.modern(), {self.owners[0]: 1})
        with patch.object(self.session.varps, "set_varbit"):
            result = self.segment.save(self.session)
        self.assertEqual((self.session.cur_x, self.session.cur_z, self.session.cur_level),
                         self.dock.return_coords)
        self.assertEqual(set(result["boats"]), {1})

    def test_other_segments_keep_original_load_order(self):
        events = []

        class Probe(PersistenceSegment):
            key = "probe"

            def load(inner, session, data):
                events.append(("load", session.varps.get_varbit(self.owners[0])))

            def after_varps(inner, session, data):
                events.append(("after", session.varps.get_varbit(self.owners[0])))

        self.registry.register(Probe())
        data = {"varps": self.saved_varps, "probe": {}}
        self.loader.apply_entity(self.session, data)
        self.loader.apply_varps(self.session, data)
        self.assertEqual(events, [("load", 0), ("after", 1)])


if __name__ == "__main__":
    unittest.main()
