"""Packed rev243 cargo hold registration and interaction dispatch regressions."""

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.cache.cache_store import CacheStore
from api.cache.db_repository import DbRepository
from api.config import refs
from api.parsers.multiloc_builder import build_multiloc_table
from api.sailing.boat_definitions import load_sailing_boat_definitions
from api.sailing.cargo import load_cargo_hold_loc_ids
from api.sailing.facility_definitions import load_sailing_facility_definitions
from api.sailing.dock_definitions import DOCK_LIST
from api.sailing.port_task_tables import load_ledger_loc_ids, load_sailing_port_task_tables
from content.skills.sailing import sailing_cargo_hold as hold, sailing_tasks as tasks
from engine.events.event_bus import EventBus
from engine.game.loc_world import LocWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.map.map_loader import load_loc_types


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedMultilocRegistrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        db = DbRepository(cache)
        cls.facilities = load_sailing_facility_definitions(db, load_sailing_boat_definitions(db))
        cls.locs = load_loc_types(cache)
        cls.transforms = build_multiloc_table(cls.locs)
        cls.hold_ids = load_cargo_hold_loc_ids(cls.facilities, cls.locs, cls.transforms)
        cls.ledger_ids = load_ledger_loc_ids(DOCK_LIST, cls.locs, cls.transforms)
        cls.task_tables = load_sailing_port_task_tables(db)

    def test_shared_packed_index_matches_pre_migration_dump_index(self):
        # Fingerprint recorded after comparing all 4,891 actual rows with
        # the previous rev243 dump builder, including defaults and selectors.
        digest = hashlib.sha256(json.dumps(sorted(self.transforms.items()),
                                            separators=(",", ":"), sort_keys=True).encode()).hexdigest()
        self.assertEqual(len(self.transforms), 4891)
        self.assertEqual(digest, "780a2781430732fbf02b956d3ce94f38ac8f23df23123667a7634c12e7cb9726")

    def test_all_fitted_tiers_and_both_states_are_registered_from_packed_data(self):
        server = SimpleNamespace(sailing_cargo_hold_loc_ids=self.hold_ids)
        bus = EventBus()
        hold.register_cargo_hold(bus, server)
        parents = [f.loc_id for f in self.facilities.facilities.values()
                   if f.cargo_capacity is not None]
        self.assertEqual(len(parents), 21)
        self.assertEqual(len(self.hold_ids), 42)
        # A separate parent and both distinct visible child IDs per tier.
        self.assertTrue(set(parents).isdisjoint(self.hold_ids))
        self.assertEqual(self.hold_ids,
                         {loc for parent in parents for loc in self.transforms[parent][2].values()})
        world = LocWorld(Mock(), self.locs)
        defs = SimpleNamespace(locs={}, objs={})
        dispatcher = InteractionDispatcher(defs, None)
        dispatcher.loc_world = world
        dispatcher.bus = bus
        dispatcher._multiloc_table = self.transforms
        x, z = 3201, 3200
        session = SimpleNamespace(
            username="Fixture", cur_x=3200, cur_z=3200, cur_level=0,
            prev_x=3200, prev_z=3200, player_info_state=Mock(_known_face_entity=None),
            sailing_boat=object(), varps=Mock(),
        )
        for parent in parents:
            world.loc_angles.clear()
            world.loc_angles[x, z, 0, parent] = (10, 0)
            for state in (0, 1):
                visible = self.transforms[parent][2][state]
                for click in (parent, visible):
                    with self.subTest(parent=parent, carrying=state, clicked=click):
                        self.assertTrue(bus.contains("loc_op1", visible))
                        session.varps.get_varbit.side_effect = lambda key: (
                            state if key == refs.varbits.sailing_carrying_cargo else 0)
                        info = {"id": click, "x": x, "z": z, "subop": 0}
                        with (patch.object(dispatcher, "_walk_to_loc"),
                              patch("api.player_output.ui_api.clear_pending_action")):
                            dispatcher._handle_locobj(session, "loc", 1, info)
                        self.assertEqual(info["id"], visible)
                        self.assertEqual(info["base_id"], parent)
                        with (patch("engine.interact.interaction_processor.process_movement"),
                              patch.object(hold, "open_cargo_hold") as opened,
                              patch.object(tasks, "deposit_carried_cargo") as deposited):
                            process_interaction(session, None, bus, 1)
                            if state == 0:
                                opened.assert_called_once_with(session, server)
                                deposited.assert_not_called()
                            else:
                                deposited.assert_called_once_with(session, server)
                                opened.assert_not_called()

    def test_invalid_packed_hold_transform_is_rejected_not_substituted(self):
        transforms = dict(self.transforms)
        parent = next(f.loc_id for f in self.facilities.facilities.values()
                      if f.cargo_capacity is not None)
        kind, selector, variants, fallback = transforms[parent]
        transforms[parent] = (kind, selector, {0: variants[0]}, fallback)
        with self.assertRaisesRegex(ValueError, "unexpected carrying-state transforms"):
            load_cargo_hold_loc_ids(self.facilities, self.locs, transforms)

    def test_shared_ledger_variants_dispatch_to_the_clicked_dock(self):
        from engine.game.inv import get_inv

        server = SimpleNamespace(sailing_port_task_tables=self.task_tables,
                                 sailing_ledger_loc_ids=self.ledger_ids)
        bus = EventBus()
        with (patch.object(tasks, "_task_tables", None),
              patch("api.player_output.dialogs.register_pausebutton_handler")):
            tasks.register_tasks(bus, server)
        docks = [d for d in DOCK_LIST if d.ledger_loc_id > 0]
        self.assertEqual(len(docks), 30)
        self.assertEqual(len(self.ledger_ids), 2)
        for loc in self.ledger_ids:
            self.assertTrue(bus.contains("loc_op1", loc))
        # Each configured dock's placed parent shares the two visible IDs.
        world = LocWorld(Mock(), self.locs)
        dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        dispatcher.loc_world, dispatcher.bus = world, bus
        dispatcher._multiloc_table = self.transforms
        x, z = 3201, 3200
        session = SimpleNamespace(username="Fixture", cur_x=3200, cur_z=3200,
                                  cur_level=0, prev_x=3200, prev_z=3200,
                                  player_info_state=Mock(_known_face_entity=None),
                                  varps=Mock(), invs={})
        get_inv(session, tasks.INV_WORN)[tasks.CARGO_WORN_SLOT] = (700, 1)
        for dock in docks:
            parent = dock.ledger_loc_id
            world.loc_angles.clear()
            world.loc_angles[x, z, 0, parent] = (10, 0)
            for state in (0, 1):
                visible = self.transforms[parent][2][state]
                self.assertIn(visible, self.ledger_ids)
                session.varps.get_varbit.side_effect = lambda key: (
                    state if key == refs.varbits.sailing_carrying_cargo else 0)
                for click in (parent, visible):
                    with self.subTest(dock=dock.name, state=state, clicked=click):
                        info = {"id": click, "x": x, "z": z, "subop": 0}
                        with (patch.object(dispatcher, "_walk_to_loc"),
                              patch("api.player_output.ui_api.clear_pending_action")):
                            dispatcher._handle_locobj(session, "loc", 1, info)
                        self.assertEqual(info["base_id"], parent)
                        self.assertEqual(info["id"], visible)
                        with (patch("engine.interact.interaction_processor.process_movement"),
                              patch("api.player_output.ui_api.mes"),
                              patch.object(tasks, "_active_task_for_dock", return_value=None) as active):
                            process_interaction(session, None, bus, 1)
                        if state == 0:
                            active.assert_called_once_with(session, dock.dbrow, "cargo")
                        else:
                            active.assert_called_once_with(session, dock.dbrow, "delivery",
                                                           cargo_obj_id=700)

    def test_invalid_ledger_operation_is_rejected(self):
        locs = dict(self.locs)
        parent = next(d.ledger_loc_id for d in DOCK_LIST if d.ledger_loc_id > 0)
        variant = self.transforms[parent][2][0]
        locs[variant] = dict(locs[variant], ops={1: "Open"})
        with self.assertRaisesRegex(ValueError, "missing Take-cargo operation"):
            load_ledger_loc_ids(DOCK_LIST, locs, self.transforms)
