"""Packed rev243 cargo hold registration and interaction dispatch regressions."""

import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

from api.cache.cache_store import CacheStore
from api.cache.db_repository import DbRepository
from api.config import refs
from api.parsers.multiloc_builder import build_multiloc_table
from api.player_output.interfaces import InterfaceState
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

    def test_helm_approaches_are_local_to_each_server(self):
        from content.skills.sailing import sailing_helm
        from content.skills.sailing.sailing_gangplank import SailingGangplankScript
        from engine.packet_handler_registry import PacketHandlerRegistry

        for _ in range(2):
            bus = EventBus()
            server = MagicMock(packet_registry=PacketHandlerRegistry())
            with (patch("content.skills.sailing.sailing_charting.register_charting"),
                  patch("content.skills.sailing.sailing_spyglass.register_spyglass"),
                  patch.object(sailing_helm, "_navigate") as navigate,
                  patch.object(sailing_helm, "_stop_navigating") as stop):
                SailingGangplankScript().startup(bus, server)
            definitions = {}
            dispatcher = InteractionDispatcher(SimpleNamespace(locs=definitions), None)
            dispatcher.bus = bus
            dispatcher._multiloc_table = self.transforms
            session = SimpleNamespace(
                username="Helm", ui=InterfaceState(), player_info_state=Mock(active_face_entity=None),
                varps=Mock(), cur_level=1, writer=Mock(), packet_writer=Mock(),
            )
            for first, goal in ((59554, (6435, 6440)), (59598, (6436, 6439))):
                for parent in range(first, first + 21, 3):
                    for state, handler in ((0, navigate), (1, stop)):
                        with self.subTest(parent=parent, state=state):
                            visible = self.transforms[parent][2][state]
                            loc = self.locs[visible]
                            definitions[visible] = SimpleNamespace(name=loc["name"], ops=loc["ops"],
                                                                   get_int=loc.get)
                            session.varps.get_varbit.return_value = state
                            session.prev_x = session.cur_x = goal[0] - 1
                            session.prev_z = session.cur_z = goal[1]
                            info = {"id": parent, "x": 6435, "z": 6440, "subop": 0}
                            dispatcher._handle_locobj(session, "loc", 1, info)
                            self.assertEqual((session.target_x, session.target_z), goal)
                            self.assertEqual(session.interaction.exact_goal, goal)
                            handler.reset_mock()
                            with patch("engine.interact.interaction_processor.process_movement"):
                                process_interaction(session, None, bus, 1)
                                handler.assert_not_called()
                                session.prev_x = session.cur_x = goal[0]
                                process_interaction(session, None, bus, 2)
                            handler.assert_called_once_with(session, info)
                            self.assertIsNone(session.interaction)

    def test_shared_packed_index_matches_pre_migration_dump_index(self):
        # Fingerprint recorded after comparing all 4,891 actual rows with
        # the previous rev243 dump builder, including defaults and selectors.
        digest = hashlib.sha256(json.dumps(sorted(self.transforms.items()),
                                            separators=(",", ":"), sort_keys=True).encode()).hexdigest()
        self.assertEqual(len(self.transforms), 4891)
        self.assertEqual(digest, "780a2781430732fbf02b956d3ce94f38ac8f23df23123667a7634c12e7cb9726")

    def test_all_fitted_tiers_and_both_states_are_registered_from_packed_data(self):
        from api.instances.instance_region import InstanceRegion
        from api.sailing.boat_scene import hotspot_loc
        from api.sailing.sailing_state import hotspot_varbit
        from content.skills.sailing.sailing_defs import BOAT_TYPES

        server = SimpleNamespace(loc_world=SimpleNamespace(loc_types=self.locs),
                                 sailing_content=SimpleNamespace(cargo_hold_loc_ids=self.hold_ids,
                                                                 facilities=self.facilities))
        bus = EventBus()
        hold.register_cargo_hold(bus, server)
        parents = {f.loc_id for f in self.facilities.facilities.values() if f.cargo_capacity is not None}
        self.assertEqual(len(parents), 21)
        self.assertEqual(len(self.hold_ids), 42)
        self.assertTrue(parents.isdisjoint(self.hold_ids))
        self.assertEqual(self.hold_ids,
                         {loc for parent in parents for loc in self.transforms[parent][2].values()})
        # Like a live embarked deck, fitted locs are sent in its zone
        # snapshot and are not registered in LocWorld's static index.
        world = LocWorld(Mock(), self.locs)
        dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        dispatcher.loc_world, dispatcher.bus = world, bus
        dispatcher._multiloc_table = self.transforms
        region = InstanceRegion(1, 0, 6432, 32, 0, 0, 0, 8, 16)
        session = SimpleNamespace(
            ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
            username="Fixture", player_info_state=Mock(active_face_entity=None),
            sailing_boat=object(), sailing_region=region, sailing_data_slot=2, varps=Mock(),
        )
        seen = set()
        for boat_type in BOAT_TYPES.values():
            session.sailing_boat_type = boat_type
            for hotspot in self.facilities.hotspots_for(boat_type.key):
                for option, row in enumerate(hotspot.options, 1):
                    facility = self.facilities.facilities[row]
                    if facility.cargo_capacity is None:
                        continue
                    parent = facility.loc_id
                    seen.add(parent)
                    loc = hotspot_loc(region, boat_type, hotspot, facility)
                    x, z = loc.x, loc.z
                    session.cur_x = session.prev_x = x - 1
                    session.cur_z = session.prev_z = z
                    session.cur_level = loc.level
                    for state in (0, 1):
                        visible = self.transforms[parent][2][state]
                        for click in (parent, visible):
                            with self.subTest(parent=parent, carrying=state, clicked=click):
                                self.assertTrue(bus.contains("loc_op1", visible))
                                self.assertTrue(bus.contains("loc_op2", visible))
                                bits = {refs.varbits.sailing_carrying_cargo: state,
                                        hotspot_varbit(2, hotspot.index): option}
                                session.varps.get_varbit.side_effect = lambda key: bits.get(key, 0)

                                def queue(op, clicked=click):
                                    info = {"id": clicked, "x": x, "z": z, "subop": 0}
                                    with patch("engine.interact.interaction_dispatcher.walk_to"):
                                        dispatcher._handle_locobj(session, "loc", op, info)
                                    self.assertEqual(info["id"], visible if clicked == click else clicked)
                                    self.assertEqual(info["base_id"], parent)

                                queue(1)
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
                                queue(2)
                                with (patch("engine.interact.interaction_processor.process_movement"),
                                      patch.object(hold, "_on_deposit_all_inventory") as bulk):
                                    process_interaction(session, None, bus, 1)
                                    bulk.assert_called_once_with(session, server)
                                    # Change the active slot's fitted hold after the click.
                                    queue(2)
                                    bits[hotspot_varbit(2, hotspot.index)] = 0
                                    process_interaction(session, None, bus, 1)
                                    bulk.assert_called_once_with(session, server)
                                    bits[hotspot_varbit(2, hotspot.index)] = option
                                    # A queued variant is stale if carrying state changed.
                                    queue(2)
                                    bits[refs.varbits.sailing_carrying_cargo] = 1 - state
                                    process_interaction(session, None, bus, 1)
                                    bulk.assert_called_once_with(session, server)
        self.assertEqual(seen, parents)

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

        server = SimpleNamespace(loc_world=SimpleNamespace(loc_types=self.locs), sailing_content=SimpleNamespace(
            port_tasks=self.task_tables, ledger_loc_ids=self.ledger_ids,
        ))
        bus = EventBus()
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
                                  ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
                                  player_info_state=Mock(active_face_entity=None),
                                  varps=Mock(), invs={})
        worn = get_inv(session, tasks.INV_WORN)
        for dock in docks:
            parent = dock.ledger_loc_id
            world.loc_angles.clear()
            world.loc_angles[x, z, 0, parent] = (10, 0)
            for state in (0, 1):
                visible = self.transforms[parent][2][state]
                self.assertIn(visible, self.ledger_ids)
                session.varps.get_varbit.side_effect = lambda key: (
                    state if key == refs.varbits.sailing_carrying_cargo else 0)
                worn[tasks.CARGO_WORN_SLOT] = (700, 1) if state else None
                for op in (1, 2, 3):
                    self.assertEqual(bus.contains(f"loc_op{op}", visible), op == 1 or state == 0)
                    if state and op != 1:
                        continue
                    for click in (parent, visible):
                        with self.subTest(dock=dock.name, state=state, clicked=click, op=op):
                            info = {"id": click, "x": x, "z": z, "subop": 0}
                            with patch("engine.interact.interaction_dispatcher.walk_to"):
                                dispatcher._handle_locobj(session, "loc", op, info)
                            self.assertEqual(info["base_id"], parent)
                            self.assertEqual(info["id"], visible)
                            with (patch("engine.interact.interaction_processor.process_movement"),
                                  patch("api.player_output.ui_api.mes"),
                                  patch.object(tasks, "_tasks_for_dock", return_value=iter(())) as active):
                                process_interaction(session, None, bus, 1)
                            if state == 0:
                                active.assert_called_once_with(session, dock.dbrow, "cargo", tables=self.task_tables)
                            else:
                                active.assert_called_once_with(session, dock.dbrow, "delivery",
                                                               tables=self.task_tables, cargo_obj_id=700)

    def test_invalid_ledger_operation_is_rejected(self):
        locs = dict(self.locs)
        parent = next(d.ledger_loc_id for d in DOCK_LIST if d.ledger_loc_id > 0)
        variant = self.transforms[parent][2][0]
        locs[variant] = dict(locs[variant], ops={1: "Open"})
        with self.assertRaisesRegex(ValueError, "missing Take-cargo operation"):
            load_ledger_loc_ids(DOCK_LIST, locs, self.transforms)

    def test_missing_packed_secondary_ops_are_rejected(self):
        parent = next(d.ledger_loc_id for d in DOCK_LIST if d.ledger_loc_id > 0)
        visible = self.transforms[parent][2][0]
        for op in (2, 3):
            locs = dict(self.locs)
            locs[visible] = dict(locs[visible], ops={k: v for k, v in locs[visible]["ops"].items() if k != op})
            with self.assertRaisesRegex(ValueError, "missing Take-"):
                load_ledger_loc_ids(DOCK_LIST, locs, self.transforms)
        visible = next(iter(self.hold_ids))
        locs = dict(self.locs)
        locs[visible] = dict(locs[visible], ops={k: v for k, v in locs[visible]["ops"].items() if k != 2})
        with self.assertRaisesRegex(ValueError, "missing Deposit-all operation"):
            load_cargo_hold_loc_ids(self.facilities, locs, self.transforms)

    def test_ledger_stale_variant_and_unplaced_parent_cannot_trigger_pickup(self):
        server = SimpleNamespace(loc_world=SimpleNamespace(loc_types=self.locs),
                                 sailing_content=SimpleNamespace(port_tasks=self.task_tables,
                                                                 ledger_loc_ids=self.ledger_ids))
        bus = EventBus()
        tasks.register_tasks(bus, server)
        parent = next(d.ledger_loc_id for d in DOCK_LIST if d.ledger_loc_id > 0)
        visible = self.transforms[parent][2][0]
        world = LocWorld(Mock(), self.locs)
        dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        dispatcher.loc_world, dispatcher.bus = world, bus
        dispatcher._multiloc_table = self.transforms
        session = SimpleNamespace(username="Fixture", cur_x=3200, cur_z=3200, cur_level=0,
                                  prev_x=3200, prev_z=3200, interaction=None, invs={},
                                  ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
                                  player_info_state=Mock(active_face_entity=None), varps=Mock())
        x, z = 3201, 3200
        state = 0
        session.varps.get_varbit.side_effect = lambda key: state if key == refs.varbits.sailing_carrying_cargo else 0

        def click(loc):
            with patch("engine.interact.interaction_dispatcher.walk_to"):
                dispatcher._handle_locobj(session, "loc", 2, {"id": loc, "x": x, "z": z, "subop": 0})

        with (patch("engine.interact.interaction_processor.process_movement"),
              patch.object(tasks, "_tasks_for_dock") as active):
            click(parent)  # fabricated location
            process_interaction(session, None, bus, 1)
            world.loc_angles[x, z, 0, parent] = (10, 0)
            click(visible)
            state = 1
            process_interaction(session, None, bus, 2)  # queued while empty
            click(visible)  # already stale on arrival
            process_interaction(session, None, bus, 3)
            active.assert_not_called()
