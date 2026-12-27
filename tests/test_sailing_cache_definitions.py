from engine.world import current_world
import json
import os
import unittest
from copy import copy
from dataclasses import fields, replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.account.character.character_repository import CharacterRepository
from api.account.loader.account_loader import AccountLoader
from api.cache.cache_store import ArchiveIndex, CacheStore, container_size, read_group_files
from api.cache.db_repository import DbColumn, load_db_row, load_db_table
from api.config import refs
from api.player_output.interfaces import InterfaceState
from api.instances.instance_region import InstanceSpaceExhausted
from api.instances.world_entity_scene import WorldEntityScene
from api.parsers.sym_resolve import load_sym_names
from api.sailing.boat_definitions import BOAT_TYPE_IDS, load_sailing_boat_definitions
from api.sailing.appearance_tables import load_sailing_appearance_tables
from api.sailing.boat_part_definitions import load_sailing_boat_parts
from api.sailing.cargo import INV_CARGO_HOLD, cargo_capacity_of, load_sailing_cargo_whitelist
from api.sailing.boat_scene import dock_pose
from api.sailing.dock_definitions import (
    DOCK_BY_NAME, DOCK_BY_SHIPWRIGHT_ID, DOCK_LIST, load_sailing_dock_definitions, validate_shipwright_npcs,
)
from api.sailing.facility_definitions import load_sailing_facility_definitions, load_sailing_schematics
from api.sailing.sailing_state import (
    BOAT_SLOT_COUNT, _SLOT_BOTTLE_PREV_PORT, _SLOT_BRAZIER, _SLOT_FACILITIES_UNALT,
    _SLOT_FLAG, _SLOT_HULL, _SLOT_KEEL, _SLOT_NAME_1, _SLOT_NAME_2, _SLOT_NAME_3,
    _SLOT_OWNED, _SLOT_PORT, _SLOT_SAIL, _SLOT_STEERING, _SLOT_TRIM, _SLOT_TYPE,
    BoatLocation, boat_hp_varbits, boat_slot_varbit, current_boat_hp, get_sailing_state,
    hotspot_varbit, sail_pattern_varbit, saved_boat_name, set_saved_boat_name, store_boat_hp,
)
from content.skills.sailing.sailing_defs import (
    RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE, VB_SIDEPANEL_HP, VB_SIDEPANEL_HP_MAX, VB_BUSY, VB_MINIMAP_STATE,
    VB_BOARDED_BOAT_NAME_1, VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3,
)
from content.skills.sailing import sailing_gangplank as gangplank, sailing_shipyard as shipyard, sailing_trim as trim
from engine.game.player_queue import process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.game.inv import INV_INVENTORY, INV_WORN, INV_SIZES, get_inv
from engine.game.npc_type_decoder import decode_npc
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING, xp_for_level
from engine.map.map_loader import decode_locs
from tests.fixtures import packed_database, packed_objects


class DbDecoderTests(unittest.TestCase):
    def test_row_preserves_signed_references_and_ordered_tuples(self):
        row = load_db_row(8112, bytes.fromhex(
            "04 a601"  # packed table 166
            " 03 40"
            " 05 01 00 01 00000000"  # explicit zero
            " 20 04 16 00 00 4a 02"  # two (coord, int, int, dbrow) tuples
            " 10000004 00000001 00000002 ffffffff"
            " 10000005 00000002 00000001 00001fb0"
            " 21 01 8024 00"  # two-byte smart carrying type 36, empty column
            " ff 00"
        ))
        self.assertEqual((row.id, row.table_id), (8112, 166))
        self.assertEqual(row.columns[5], DbColumn((0,), ((0,),)))
        self.assertEqual(row.columns[32], DbColumn(
            (22, 0, 0, 74), ((0x10000004, 1, 2, -1), (0x10000005, 2, 1, 8112)),
        ))
        self.assertEqual(row.columns[33], DbColumn((36,), ()))
        self.assertNotIn(4, row.columns)

    def test_table_preserves_schema_and_defaults(self):
        table = load_db_table(166, bytes.fromhex(
            "01 06 01 01 24 84 01 00 01 00000001 85 01 24 01 5261667400 ff 00",
        ))
        self.assertEqual(table[1], DbColumn((36,), ()))
        self.assertEqual(table[4], DbColumn((0,), ((1,),)))
        self.assertEqual(table[5], DbColumn((36,), (("Raft",),)))

    def test_malformed_files_report_their_file_id_and_byte_offset(self):
        with self.assertRaisesRegex(ValueError, "DB row 8110 at byte 0: unknown opcode 7"):
            load_db_row(8110, b"\x07\x00")
        with self.assertRaisesRegex(ValueError, "DB table 166 at byte 4: unknown script variable type 127"):
            load_db_table(166, bytes.fromhex("01 01 00 01 7f"))
        with self.assertRaisesRegex(ValueError, "DB row 8110 at byte 1: invalid packed table ID"):
            load_db_row(8110, bytes.fromhex("04 ffffffff10 00"))


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to the extracted disk cache")
class SailingPackedCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        cls.db = packed_database(cls.cache.cache_dir)
        cls.varbits = VarbitStore(cls.cache)

    def test_login_deck_failure_retry_reveal_and_logout(self):
        from api.account.character.persistence_registry import PersistenceRegistry
        from api.cache.world_entity_repository import WorldEntityRepository
        from api.instances.instance_region import InstanceRegionManager
        from engine.routefinder.collision_map import CollisionFlagMap
        from net.player_info import PlayerInfoState
        from net.player_session import PlayerSession

        boats = load_sailing_boat_definitions(self.db)
        content = SimpleNamespace(boats=boats, boat_parts=load_sailing_boat_parts(self.db, boats),
                                  facilities=load_sailing_facility_definitions(self.db, boats),
                                  appearance=load_sailing_appearance_tables(self.db))
        server = SimpleNamespace(sailing_content=content, world_entity_types={})
        manager = InstanceRegionManager(Mock(collision=CollisionFlagMap(), loc_angles={}, static_locs={}))
        live = {}
        self.enterContext(patch.object(current_world(), "instance_regions", manager))
        self.enterContext(patch.object(current_world(), "live_boats", live))
        self.enterContext(patch.object(current_world(), "next_we_index", 1024))
        registry = PersistenceRegistry()
        segment = gangplank.SailingPersistence()
        registry.register(segment)
        loader = AccountLoader(None, persistence_registry=registry)
        dock = DOCK_BY_NAME["Port Sarim"]
        pose = (390848, 408768, 1024)
        varps = PlayerVarps(self.varbits)
        varps.set_varbit(boat_slot_varbit(1, _SLOT_OWNED), 1)
        saved = {"varps": varps.varps.copy(), "sailing": {
            "active_boat_slot": 1, "return_point": list(dock.return_coords),
            "boats": {"1": {"slot": 1, "type": "raft", "location": {
                "kind": "at_sea", "dock": dock.name, "pose": list(pose)}}}}}

        def login():
            player = PlayerSession("Sailor", 1, None, None, None, Mock(), fully_ready=True,
                                   packet_writer=Mock(), player_info_state=PlayerInfoState(1))
            player.ui = InterfaceState()
            player.varps = PlayerVarps(self.varbits)
            player.cur_x = player.build_center_x = dock.ret[0]
            player.cur_z = player.build_center_z = dock.ret[1]
            player.cur_level = 0
            loader.apply_entity(player, saved)
            send = Mock()
            gangplank._login_restore(player, send, server)
            self.assertEqual(send.call_count, 6)
            player.varps.reset()
            loader.apply_varps(player, saved)
            for _ in range(3):
                process_queues(player)
            self.assertFalse(live)
            self.assertEqual(manager.region_count, 0)
            self.assertEqual(gangplank._saved_sea_boat(player).location.pose, pose)
            process_queues(player)
            return player

        with patch.object(manager, "_take_slot", side_effect=InstanceSpaceExhausted()):
            exhausted = login()
            self.assertTrue(get_sailing_state(exhausted).active_boat.location.docked_at(dock))
            self.assertIsNone(exhausted.worldentity_ride)
            self.assertEqual(exhausted.varps.get_varbit(VB_BUSY), 0)
        failed = login()
        self.assertIsNone(failed.worldentity_ride)
        self.assertEqual((failed.cur_x, failed.cur_z, failed.cur_level), dock.return_coords)
        self.assertEqual(failed.varps.get_varbit(VB_BUSY), 0)
        self.assertEqual(failed.varps.get_varbit(VB_MINIMAP_STATE), 0)
        saved["sailing"] = segment.save(failed)
        server.world_entity_types = WorldEntityRepository(self.cache)
        for interrupt in (False, True):
            with self.subTest(interrupt=interrupt):
                player = login()
                record = live[player.worldentity_ride[0]]
                self.assertIs(record.rider_session, player)
                self.assertEqual(player.pending_root_rebuild, (pose[0] >> 7, pose[1] >> 7))
                self.assertEqual(record.region.slot, 0)
                self.assertTrue(record.region.contains(player.cur_x, player.cur_z))
                self.assertIsNone(gangplank._saved_sea_boat(player))
                self.assertEqual(player.player_info_state._we_pending[2], record.we_index)
                self.assertEqual(player.we_tracker.seed, (record.we_index, (*pose[:2], 0, pose[2])))
                self.assertEqual(player.varps.get_varbit(VB_BUSY), 1)
                if interrupt:
                    gangplank.telejump(player, *dock.return_coords)
                with patch.object(gangplank, "_board_stats_block", wraps=gangplank._board_stats_block) as stats:
                    process_queues(player)
                    self.assertEqual(stats.call_count, int(not interrupt))
                self.assertEqual(player.varps.get_varbit(VB_BUSY), 0)
                self.assertEqual(player.varps.get_varbit(VB_MINIMAP_STATE), 0)
                gangplank._logout_free_region(player)
                self.assertFalse(live)
                self.assertEqual(manager.region_count, 0)

    def test_saved_slot_varbits_match_the_packed_revision_243_symbols(self):
        varbits = self.varbits
        dumps = Path(__file__).resolve().parents[1] / "data" / "osrs-dumps"
        symbols = load_sym_names(dumps, "varbit.sym")
        fields = {
            "owned": _SLOT_OWNED, "type": _SLOT_TYPE, "port": _SLOT_PORT,
            "bottle_previous_port": _SLOT_BOTTLE_PREV_PORT,
            "facilities_unaltered": _SLOT_FACILITIES_UNALT,
            "name_1": _SLOT_NAME_1, "name_2": _SLOT_NAME_2, "name_3": _SLOT_NAME_3,
            "hull": _SLOT_HULL, "keel": _SLOT_KEEL, "sail": _SLOT_SAIL, "steering": _SLOT_STEERING,
            "flag": _SLOT_FLAG, "brazier": _SLOT_BRAZIER, "trim": _SLOT_TRIM,
        }
        self.assertEqual(BOAT_SLOT_COUNT, 5)
        for slot in range(1, BOAT_SLOT_COUNT + 1):
            ids = {name: boat_slot_varbit(slot, offset) for name, offset in fields.items()}
            ids.update({f"hotspot_{index}": hotspot_varbit(slot, index) for index in range(13)})
            ids["sail_pattern"] = sail_pattern_varbit(slot)
            ids["stored_hp"], ids["stored_maxhp"] = boat_hp_varbits(slot)
            for name, varbit_id in ids.items():
                with self.subTest(slot=slot, field=name):
                    self.assertEqual(varbit_id, symbols[f"sailing_boat_{slot}_{name}"])
                    self.assertIsNotNone(varbits.get(varbit_id))

    def test_shipwright_service_bindings_use_existing_spawns_and_packed_npc_ops(self):
        definitions = load_sailing_dock_definitions(self.db)
        files = read_group_files(self.cache, 2, ArchiveIndex.parse(self.cache, 2), 9)
        path = Path(__file__).resolve().parents[1] / "data" / "npc_spawns.json"
        spawns = {row["npc_id"]: row for row in json.loads(path.read_text(encoding="utf-8"))}
        self.assertEqual({npc_id: dock.dbrow for npc_id, dock in DOCK_BY_SHIPWRIGHT_ID.items()},
                         {15363: 8587, 15370: 8600, 15372: 8605, 15374: 8608})
        npc_types = {}
        for npc_id, dock in DOCK_BY_SHIPWRIGHT_ID.items():
            npc = decode_npc(npc_id, files[npc_id])
            npc_types[npc_id] = npc
            self.assertEqual(npc.name, spawns[npc_id]["name"])
            self.assertEqual(definitions[dock.dbrow].name, dock.name)
        validate_shipwright_npcs(npc_types)
        invalid = dict(npc_types)
        npc_id = next(iter(invalid))
        invalid[npc_id] = replace(invalid[npc_id], ops={})
        with self.assertRaisesRegex(ValueError, f"NPC {npc_id} lacks the packed shipwright service ops"):
            validate_shipwright_npcs(invalid)

    def test_dock_definitions_and_shore_gangplanks_match_revision_243(self):
        db = self.db
        definitions = load_sailing_dock_definitions(db)
        self.assertEqual(len(definitions), 62)
        self.assertEqual(set(definitions) - {dock.dbrow for dock in DOCK_LIST}, {17362})
        self.assertEqual(definitions[8609].level_required, 52)  # Red Rock's old inline value was 50.
        self.assertEqual(definitions[17362].name, "The Graveyard")
        quests = {row.id for row in db.get_rows(0)}
        references = [dock.quest_row for dock in definitions.values() if dock.quest_row is not None]
        self.assertEqual(len(references), 16)
        self.assertEqual(len(set(references)), 10)
        self.assertLessEqual(set(references), quests)
        self.assertEqual(set(db.tables[194]), {0, 1, 2, 4, 5, 13})  # Geometry is server-side.
        index = ArchiveIndex.parse(self.cache, 5)
        locations = {}
        for dock in DOCK_LIST:
            with self.subTest(dock=dock.name):
                self.assertEqual(definitions[dock.dbrow].name, dock.name)
                x, z = dock.loc
                square = (x >> 6) << 8 | (z >> 6)
                if square not in locations:
                    loc_file = read_group_files(self.cache, 5, index, square)[1]
                    locations[square] = {(loc, lx, lz) for loc, lx, lz, _, _, _ in decode_locs(loc_file)}
                self.assertIn((dock.gangplank_loc_id, x & 63, z & 63), locations[square])
                self.assertIs(gangplank._clicked_dock({"x": x, "z": z, "level": dock.level}), dock)

        catherby = DOCK_BY_NAME["Catherby"]
        self.assertEqual(catherby.return_coords, (2796, 3413, 0))
        self.assertEqual(dock_pose(catherby, RAFT_TYPE), (357952, 436288, 512))
        for boat in (SKIFF_TYPE, SLOOP_TYPE):
            self.assertEqual(dock_pose(catherby, boat), (357952, 436160, 512))
        self.assertEqual(dock_pose(DOCK_BY_NAME["Port Sarim"], RAFT_TYPE), (390848, 408768, 0))
        cavern = gangplank._clicked_dock({"base_id": 62398, "x": 2582, "z": 8606, "level": 0})
        self.assertEqual(cavern.return_coords, (2583, 8605, 0))

    def test_dock_reader_rejects_invalid_quest_reference(self):
        db = copy(self.db)
        rows = db.get_rows(194)
        row = next(row for row in rows if db.get_column(row, 5) is not None)
        invalid = replace(row, columns={**row.columns, 5: DbColumn((74,), ((-1,),))})
        get_rows = db.get_rows
        with patch.object(db, "get_rows", side_effect=lambda table: (
            tuple(invalid if r.id == row.id else r for r in rows)
            if table == 194 else get_rows(table)
        )):
            with self.assertRaisesRegex(ValueError, rf"table 194, row {row.id}, column 5: missing table 0 row -1"):
                load_sailing_dock_definitions(db)

    def test_guest_disembarking_uses_packed_mooring_requirement(self):
        docks = load_sailing_dock_definitions(self.db)
        server = SimpleNamespace(sailing_content=SimpleNamespace(docks=docks))
        dock = DOCK_BY_NAME["Buccaneers' Haven"]
        xp = xp_for_level(76) * 100
        guest = SimpleNamespace(varps=PlayerVarps(self.varbits), stats={STAT_SAILING: (99, xp - 1)})
        fine_x, fine_z, _ = dock_pose(dock, RAFT_TYPE)
        record = SimpleNamespace(
            state=SimpleNamespace(fine_x=fine_x, fine_z=fine_z, level=dock.level),
            rider_session=SimpleNamespace(sailing_dock=dock),
        )
        guest.sailing_guest_boat = record
        with (
            patch("api.player_output.dialogs.mesbox") as message,
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch.object(gangplank, "_leave_guest"),
            patch.object(gangplank, "_set_varbit"),
            patch.object(gangplank, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch.object(gangplank, "telejump") as move,
            patch.object(gangplank, "_synth_sound"),
            patch.object(gangplank, "mes") as chat,
        ):
            gangplank._disembark_guest(guest, record, dock, server)
            message.assert_called_once_with(guest, "You need a Sailing level of 76 to disembark here.", None)
            self.assertFalse(getattr(guest, "_action_queue", None))

            guest.stats[STAT_SAILING] = (1, xp)
            gangplank._disembark_guest(guest, record, dock, server)
            guest.stats[STAT_SAILING] = (99, xp - 1)
            process_queues(guest)
            process_queues(guest)
            move.assert_not_called()
            chat.assert_called_once_with(guest, "You need a Sailing level of 76 to disembark here.")
            guest.stats[STAT_SAILING] = (1, xp)
            gangplank._disembark_guest(guest, record, dock, server)
            process_queues(guest)
            process_queues(guest)
            move.assert_called_once_with(guest, 2081, 3689, 0)

    def test_guest_can_leave_at_an_already_moored_port_without_level(self):
        docks = load_sailing_dock_definitions(self.db)
        server = SimpleNamespace(sailing_content=SimpleNamespace(docks=docks))
        dock = DOCK_BY_NAME["Catherby"]
        fine_x, fine_z, _ = dock_pose(dock, RAFT_TYPE)
        record = SimpleNamespace(
            state=SimpleNamespace(fine_x=fine_x, fine_z=fine_z, level=dock.level),
            rider_session=SimpleNamespace(sailing_dock=dock),
        )
        guest = SimpleNamespace(varps=PlayerVarps(self.varbits), stats={STAT_SAILING: (1, 0)}, sailing_guest_boat=record)
        with (
            patch("api.player_output.dialogs.mesbox") as message,
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch.object(gangplank, "_leave_guest"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch.object(gangplank, "telejump") as move,
            patch.object(gangplank, "_synth_sound"),
            patch.object(gangplank, "mes"),
        ):
            gangplank._disembark_guest(guest, record, dock, server)
            message.assert_not_called()
            process_queues(guest)
            process_queues(guest)
            move.assert_called_once_with(guest, *dock.return_coords)

    def test_owner_disembark_checks_packed_level_before_and_after_fade(self):
        docks = load_sailing_dock_definitions(self.db)
        server = SimpleNamespace(sailing_content=SimpleNamespace(docks=docks))
        previous = DOCK_BY_NAME["Port Sarim"]
        for dock in (DOCK_BY_NAME["Catherby"], DOCK_BY_NAME["Buccaneers' Haven"]):
            with self.subTest(dock=dock.name):
                level = server.sailing_content.docks[dock.dbrow].level_required
                xp = xp_for_level(level) * 100
                good = (1, xp) if dock.is_mooring_point else (level, xp - 1)
                bad = (99, xp - 1) if dock.is_mooring_point else (level - 1, xp)
                fine_x, fine_z, angle = dock_pose(dock, RAFT_TYPE)
                boat = SimpleNamespace(we_index=1024, fine_x=fine_x, fine_z=fine_z, level=dock.level, angle=angle)
                owner = SimpleNamespace(username="Owner", varps=PlayerVarps(self.varbits), sailing_boat=boat, sailing_dock=previous,
                                        sailing_data_slot=2, sailing_boat_type=RAFT_TYPE,
                                        stats={STAT_SAILING: bad})
                state = get_sailing_state(owner)
                state.record(1, "raft", BoatLocation("docked", previous.name))
                original = BoatLocation("at_sea", previous.name, (fine_x, fine_z, angle))
                state.record(2, "raft", original)
                state.return_point = previous.return_coords
                record = SimpleNamespace(state=boat, rider_session=owner)
                click = {"base_id": dock.gangplank_loc_id}
                with (
                    patch.object(gangplank, "get_live_boat", return_value=record),
                    patch("api.player_output.dialogs.mesbox") as message,
                    patch("api.sailing.sailing_ui_helpers._fade_to_black") as fade,
                    patch("api.sailing.sailing_ui_helpers._fade_from_black") as reveal,
                    patch("api.sailing.sailing_ui_helpers._flush_varps") as flush,
                    patch.object(gangplank, "run_client_script"),
                    patch.object(gangplank, "_leave_owner_deck") as disembark,
                ):
                    expected = f"You need a Sailing level of {level} to disembark here."
                    gangplank._disembark(owner, click, server)
                    message.assert_called_once_with(owner, expected, None)
                    self.assertFalse(getattr(owner, "_action_queue", None))
                    fade.assert_not_called()

                    owner.stats[STAT_SAILING] = good
                    gangplank._disembark(owner, click, server)
                    owner.stats[STAT_SAILING] = bad
                    process_queues(owner)
                    message.assert_called_with(owner, expected, None)
                    reveal.assert_called_once_with(owner)
                    self.assertEqual(owner.varps.get_varbit(VB_BUSY), 0)
                    self.assertEqual(owner.varps.get_varbit(VB_MINIMAP_STATE), 0)
                    flush.assert_called_once_with(owner)
                    disembark.assert_not_called()
                    self.assertIs(owner.sailing_dock, previous)
                    self.assertEqual(state.boats[2].location, original)
                    self.assertEqual(state.return_point, previous.return_coords)

                    owner.stats[STAT_SAILING] = good
                    gangplank._disembark(owner, click, server)
                    process_queues(owner)
                    disembark.assert_called_once_with(owner)
                    self.assertEqual(state.boats[1].location, BoatLocation("docked", previous.name))
                    self.assertEqual(state.boats[2].location, BoatLocation("docked", dock.name, (fine_x, fine_z, angle)))
                    self.assertEqual(state.return_point, dock.return_coords)

                    # Returning to an already moored dock is not a new unlock.
                    owner.stats[STAT_SAILING] = (1, 0)
                    gangplank._disembark(owner, click, server)
                    process_queues(owner)
                    self.assertEqual(disembark.call_count, 2)
                    process_queues(owner)
                    process_queues(owner)

    def test_cargo_inventory_sizes_match_the_packed_inv_types(self):
        files = read_group_files(self.cache, 2, ArchiveIndex.parse(self.cache, 2), 5)
        self.assertEqual(tuple(INV_CARGO_HOLD.values()), (963, 964, 965, 966, 967))
        for inv_id in INV_CARGO_HOLD.values():
            self.assertEqual(files[inv_id], b"\x02" + INV_SIZES[inv_id].to_bytes(2, "big") + b"\x00")

    def test_revision_243_boat_definitions(self):
        raw = self.cache.read_group(255, 2)
        self.assertEqual(
            sha256(raw[:container_size(raw)]).hexdigest(),
            "e60bc58e0824bcba3fa217eeb7c25dafbb5e6470ab7a3708a0b151a1c6cc90b4",
        )
        db = self.db
        rows = db.get_rows(166)
        self.assertEqual([row.id for row in rows], [8110, 8111, 8112, 8113, 17348])
        self.assertNotIn(3, rows[0].columns)
        self.assertEqual(db.get_column(rows[0], 3).values, (("",),))

        definitions = load_sailing_boat_definitions(db)
        self.assertEqual(
            [(boat.row_id, boat.name, boat.level_required, boat.player_capacity, boat.retrieval_cost)
             for boat in (definitions[0], definitions[1], definitions[2])],
            [(8110, "Raft", 1, 2, 250), (8111, "Skiff", 15, 5, 3750),
             (8112, "Sloop", 50, 10, 50000)],
        )

    def test_fitted_holds_use_cache_stats_and_keep_saved_hotspot_option_order(self):
        db = self.db
        definitions = load_sailing_facility_definitions(db, load_sailing_boat_definitions(db))
        self.assertEqual(len(definitions.facilities), 95)
        self.assertEqual(sum(facility.cargo_capacity is not None for facility in definitions.facilities.values()), 21)

        for type_id, boat, basic_size, rosewood_size in (
            (0, RAFT_TYPE, 20, 120), (1, SKIFF_TYPE, 30, 180), (2, SLOOP_TYPE, 40, 240),
        ):
            with self.subTest(boat=boat.key):
                current_options = tuple(h.options for h in definitions.hotspots_by_type[type_id])
                values = {}
                varps = SimpleNamespace(get_varbit=lambda key: values.get(key, 0))
                self.assertEqual(cargo_capacity_of(definitions, varps, boat.key, 2), 0)
                for hotspot, options in enumerate(current_options):
                    for index, row_id in enumerate(options, 1):
                        item = definitions.facilities[row_id]
                        if item.name in ("Cargo hold", "Rosewood cargo hold"):
                            values[hotspot_varbit(2, hotspot)] = index
                            expected = basic_size if item.name == "Cargo hold" else rosewood_size
                            self.assertEqual(cargo_capacity_of(definitions, varps, boat.key, 2), expected)
                            self.assertEqual(cargo_capacity_of(definitions, varps, boat.key, 1), 0)

    def test_cache_facilities_match_the_retired_revision_243_tables(self):
        db = self.db
        definitions = load_sailing_facility_definitions(db, load_sailing_boat_definitions(db))
        records = {}
        for type_id, hotspots in definitions.hotspots_by_type.items():
            records[type_id] = []
            for hotspot in hotspots:
                facilities = [definitions.facilities[row_id] for row_id in hotspot.options]
                records[type_id].append([
                    (facility.dbrow_id, facility.loc_id, facility.materials, facility.con_req,
                     facility.sail_req, facility.name, facility.subtype)
                    for facility in facilities
                ])
        # Digest of the old ordered tuples from rev243_testing at 8731d2e0.
        actual = sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(actual, "140eacc5541e63bc39a0138b4e5187d2c48de799d6a01c32aea84b9978499c0b")

    def test_hotspot_collision_and_operation_flags_match_packed_locs(self):
        from api.instances.instance_region import InstanceRegionManager
        from api.sailing.boat_scene import (
            place_deck_locs, alloc_boat_instance, instance_coord, toggle_facility_collision,
        )
        from engine.map.map_loader import GameMapLoader
        from engine.routefinder.collision_flags import LOC, LOC_PROJ_BLOCKER, LOC_ROUTE_BLOCKER
        from net.zone_codecs import build_loc_add_change

        db = self.db
        definitions = load_sailing_facility_definitions(db, load_sailing_boat_definitions(db))
        loader = GameMapLoader(self.cache)
        manager = InstanceRegionManager(loader)
        files = read_group_files(self.cache, 2, ArchiveIndex.parse(self.cache, 2), 6)
        loc_types = loader._ensure_loc_types()
        collision = loader.collision
        values = {}
        session = SimpleNamespace(varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0)),
                                  _collision_ref=collision, _loc_types_ref=loc_types)
        slot = 2
        blocking_placeholders = set()
        options_checked = 0

        def mask(loc_id):
            lt = loc_types[loc_id]
            self.assertEqual((lt["width"], lt["length"]), (1, 1))
            if not lt["block_walk"]:
                return 0
            return (LOC | (LOC_PROJ_BLOCKER if lt["block_range"] else 0)
                    | (LOC_ROUTE_BLOCKER if lt["break_route_finding"] else 0))

        for boat in (RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE):
            with patch("api.sailing.boat_scene.get_region_manager", return_value=manager):
                region = alloc_boat_instance(boat)
            hotspots = definitions.hotspots_for(boat.key)
            for hs in hotspots:
                self.assertIn(hs.loc_id, loc_types)
                # The packed files begin with an operation-one opcode.
                self.assertEqual(files[hs.loc_id][0], 30)
                if mask(hs.loc_id):
                    blocking_placeholders.add(hs.loc_id)
                coords = (*instance_coord(boat, region, hs.x, hs.z), hs.level)
                baseline = collision.get(*coords)
                self.assertEqual(baseline & (LOC | LOC_PROJ_BLOCKER | LOC_ROUTE_BLOCKER), 0)
                self.assertFalse(any((loc.x, loc.z, loc.level, loc.shape) ==
                                     (hs.x, hs.z, hs.level, 10) for loc in boat.deck_locs))
                for value in (0, *range(1, len(hs.options) + 1), len(hs.options) + 1):
                    with self.subTest(boat=boat.key, hotspot=hs.index, value=value):
                        values[hotspot_varbit(slot, hs.index)] = value
                        picked = definitions.get_facility(boat.key, hs.index, value - 1)
                        live = place_deck_locs(session, region, boat, slot, definitions)
                        at = [loc for loc in live if (loc.x, loc.z, loc.level, loc.shape) ==
                              (*coords, 10)]
                        if picked is not None:
                            options_checked += 1
                            self.assertEqual(len(at), 1)
                            loc = at[0]
                            self.assertEqual((loc.loc_id, loc.op_flags), (picked.loc_id, 15))
                            self.assertEqual(collision.get(*coords), baseline | mask(picked.loc_id))
                            toggle_facility_collision(session, loc, add=False)
                            self.assertEqual(collision.get(*coords), baseline)
                            loc_id, rotation, flags = picked.loc_id, loc.rotation, 16
                        else:
                            self.assertFalse(at)
                            self.assertEqual(collision.get(*coords), baseline)
                            loc_id, rotation, flags = hs.loc_id, hs.rotation, 1
                        packets = shipyard._build_shipyard_deck_locs(region, boat, session, slot, definitions)
                        self.assertIn(build_loc_add_change(loc_id, *coords[:2], 10, rotation, op_flags=flags),
                                      [p[:2] for p in packets])
                        self.assertEqual(collision.get(*coords), baseline | mask(loc_id))
                        # Reset this existing instance using the same collision API
                        # so the next case starts with its original packed terrain.
                        from content.skills.sailing.sailing_defs import DeckLoc
                        toggle_facility_collision(session, DeckLoc(loc_id, *coords, 10, rotation, flags), add=False)
                        self.assertEqual(collision.get(*coords), baseline)
                values.clear()
                # Preview stamped the other empty hotspots too; clear those
                # before testing their live empty state.
                for other in hotspots:
                    x, z = instance_coord(boat, region, other.x, other.z)
                    toggle_facility_collision(session, DeckLoc(other.loc_id, x, z, other.level,
                                                               10, other.rotation, 1), add=False)
            manager.free(region)
        self.assertEqual(options_checked, 238)
        self.assertEqual(blocking_placeholders, {59665, 59669, 59670, 59680, 59681})

    def test_shipyard_edits_restore_packed_placeholder_collision(self):
        from api.instances.instance_region import InstanceRegionManager
        from api.sailing.boat_scene import alloc_boat_instance, instance_coord
        from engine.map.map_loader import GameMapLoader
        from engine.routefinder.collision_flags import LOC
        from net.zone_codecs import build_loc_add_change

        db = self.db
        definitions = load_sailing_facility_definitions(db, load_sailing_boat_definitions(db))
        loader = GameMapLoader(self.cache)
        manager = InstanceRegionManager(loader)
        with patch("api.sailing.boat_scene.get_region_manager", return_value=manager):
            region = alloc_boat_instance(SKIFF_TYPE)
        self.addCleanup(manager.free, region)
        server = SimpleNamespace(sailing_content=SimpleNamespace(facilities=definitions, workbench=SimpleNamespace(hammers={29775}, saws={24880})))
        hs = definitions.get_hotspot("skiff", 1)
        slot = 2
        key = hotspot_varbit(slot, hs.index)
        values = {boat_slot_varbit(slot, _SLOT_OWNED): 1}
        session = SimpleNamespace(
            username="Owner", invs={}, _shipyard_active=True, _shipyard_boat_type=SKIFF_TYPE,
            _shipyard_boat_slot=slot, _shipyard_region=region,
            _collision_ref=loader.collision, _loc_types_ref=loader._ensure_loc_types(),
            stats={STAT_SAILING: (99, xp_for_level(99)*100), STAT_CONSTRUCTION: (99, xp_for_level(99)*100)},
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__),
        )
        x, z = instance_coord(SKIFF_TYPE, region, hs.x, hs.z)
        session.cur_x, session.cur_z, session.cur_level = x, z, hs.level
        original = loader.collision.get(x, z, hs.level)
        self.assertFalse(original & LOC)
        shipyard._build_shipyard_deck_locs(region, SKIFF_TYPE, session, slot, definitions)
        self.assertEqual(loader.collision.get(x, z, hs.level), original | LOC)
        worn = get_inv(session, INV_WORN)
        worn[3], worn[5] = (24880, 1), (29775, 1)
        backpack = get_inv(session, INV_INVENTORY)
        with (
            patch.object(shipyard, "_flush_varps"),
            patch.object(shipyard, "set_sidepanel_events"),
            patch.object(shipyard, "inv_send"),
            patch("api.skills.skill_xp.stat_advance"),
            patch.object(shipyard, "run_client_script"),
            patch("api.player_output.ui_api.if_set_text"),
            patch("api.sailing.boat_scene.send_we_zone_block") as zones,
        ):
            # Build and replace using real packed material requirements.
            for index in (0, 1):
                fac = definitions.get_facility("skiff", hs.index, index)
                for inv_slot, entry in enumerate(fac.build_requirements.material_totals()):
                    backpack[inv_slot] = entry
                edit = shipyard._capture_facility_edit(session, SKIFF_TYPE, slot, hs.index, server)
                shipyard._facility_build_commit(session, edit, index, fac, server)
                self.assertTrue(backpack.is_empty())
                self.assertEqual(values[key], index + 1)
                self.assertEqual(loader.collision.get(x, z, hs.level), original | LOC)
                self.assertEqual(zones.call_args.args[1][-1][:2],
                                 build_loc_add_change(fac.loc_id, x, z, 10, hs.facing, op_flags=16))

            edit = shipyard._capture_facility_edit(session, SKIFF_TYPE, slot, hs.index, server)
            shipyard._facility_remove_commit(session, edit, server)
            self.assertEqual(values[key], 0)
            self.assertEqual(loader.collision.get(x, z, hs.level), original | LOC)
            # Existing capture-backed two-update removal sequence is preserved.
            self.assertEqual(zones.call_args.args[1][-1][:2],
                             build_loc_add_change(hs.loc_id, x, z, 10, hs.rotation))

    def test_shipyard_build_and_remove_resolve_the_cache_facility(self):
        from api.instances.instance_region import InstanceRegion
        from api.sailing.boat_scene import instance_coord

        db = self.db
        boats = load_sailing_boat_definitions(db)
        definitions = load_sailing_facility_definitions(db, boats)
        server = SimpleNamespace(sailing_content=SimpleNamespace(boats=boats, facilities=definitions, workbench=SimpleNamespace(hammers={29775}, saws={24880})))
        values = {hotspot_varbit(1, 0): 15, boat_slot_varbit(2, _SLOT_OWNED): 1}
        session = SimpleNamespace(
            username="Owner", invs={}, ui=InterfaceState(), player_info_state=Mock(), _shipyard_active=True,
            _shipyard_boat_type=RAFT_TYPE, _shipyard_boat_slot=2,
            stats={STAT_SAILING: (99, xp_for_level(99)*100), STAT_CONSTRUCTION: (99, xp_for_level(99)*100)},
            _shipyard_region=InstanceRegion(0, 0, 6432, 32, 0, 0, 0, 8, 8),
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__, set_varp=Mock()),
        )
        hs = definitions.get_hotspot("raft", 0)
        session.cur_x, session.cur_z = instance_coord(RAFT_TYPE, session._shipyard_region, hs.x, hs.z)
        session.cur_level = hs.level
        worn = get_inv(session, INV_WORN)
        worn[3], worn[5] = (24880, 1), (29775, 1)
        backpack = get_inv(session, INV_INVENTORY)
        for slot, entry in enumerate(((960, 4), (4819, 16), (2349, 6), (954, 1))):
            backpack[slot] = entry

        with (
            patch("api.player_output.ui_api._send_now"),
            patch.object(shipyard, "_flush_varps"),
            patch.object(shipyard, "set_sidepanel_events"),
            patch.object(shipyard, "inv_send"),
            patch("api.skills.skill_xp.stat_advance"),
            patch.object(shipyard, "queue_action", wraps=shipyard.queue_action) as queue,
            patch.object(shipyard, "run_client_script"),
            patch("api.player_output.ui_api.if_set_text"),
            patch("api.player_output.output._synth_sound"),
            patch("api.player_output.dialogs.choice_dialog") as choice,
            patch("api.sailing.boat_scene.send_we_zone_block") as zones,
            patch("api.sailing.boat_scene.toggle_facility_collision") as collision,
        ):
            edit = shipyard._capture_facility_edit(session, RAFT_TYPE, 2, 0, server)
            shipyard._open_customisation(session, server, edit)
            shipyard._handle_facility_build_trigger(session, 8434, server)
            queue.assert_called()
            process_queues(session)
            self.assertTrue(backpack.is_empty())
            self.assertEqual(values[hotspot_varbit(2, 0)], 8)
            self.assertEqual(values[hotspot_varbit(1, 0)], 15)
            self.assertEqual(collision.call_args.args[1].loc_id, 60483)
            self.assertIn("WE_LOC_ADD(60483", zones.call_args.args[1][-1][2])

            values[boat_slot_varbit(2, _SLOT_FACILITIES_UNALT)] = 1
            shipyard._handle_facility_op5(session, {"id": 60483, "x": session.cur_x, "z": session.cur_z}, server)
            choice.call_args.args[3](1)
            choice.call_args.args[3](1)
            queue.assert_called()
            process_queues(session)
            self.assertEqual(values[hotspot_varbit(2, 0)], 0)
            self.assertEqual(values[boat_slot_varbit(2, _SLOT_FACILITIES_UNALT)], 0)
            self.assertEqual(values[hotspot_varbit(1, 0)], 15)
            self.assertEqual(collision.call_args_list[-2].args[1].loc_id, 60483)
            self.assertFalse(collision.call_args_list[-2].kwargs["add"])
            self.assertEqual(collision.call_args.args[1].loc_id, 59663)
            self.assertIn("WE_LOC_ADD(59663", zones.call_args.args[1][-1][2])

    def test_duplicate_facility_ids_target_the_clicked_hotspot_through_oploc(self):
        from api.instances.instance_region import InstanceRegionManager
        from api.sailing.boat_scene import alloc_boat_instance, instance_coord
        from engine.events.event_bus import EventBus
        from engine.interact.interaction_dispatcher import InteractionDispatcher
        from engine.interact.interaction_processor import process_interaction
        from engine.map.map_loader import GameMapLoader
        from net.client_encoders import oploc

        db = self.db
        boats = load_sailing_boat_definitions(db)
        definitions = load_sailing_facility_definitions(db, boats)
        server = SimpleNamespace(
            npc_world={},
            sailing_content=SimpleNamespace(facilities=definitions, boats=boats, schematics=load_sailing_schematics(db)),
            packet_registry=Mock(),
        )
        manager = InstanceRegionManager(GameMapLoader(self.cache))
        with patch("api.sailing.boat_scene.get_region_manager", return_value=manager):
            region = alloc_boat_instance(SLOOP_TYPE)
        self.addCleanup(manager.free, region)

        # Both packed hotspots allow the same row, but lie in different
        # zones of a multi-zone instance. IDs alone cannot distinguish them.
        first, second = (definitions.get_hotspot("sloop", index) for index in (0, 3))
        common = min(set(first.options) & set(second.options))
        facility = definitions.facilities[common]
        slot = 2
        first_key = hotspot_varbit(slot, first.index)
        second_key = hotspot_varbit(slot, second.index)
        values = {boat_slot_varbit(slot, _SLOT_OWNED): 1,
                  first_key: first.options.index(common) + 1,
                  second_key: second.options.index(common) + 1,
                  hotspot_varbit(1, second.index): second.options.index(common) + 1}
        original = values.copy()
        session = SimpleNamespace(
            username="Owner", invs={}, _shipyard_active=True, _shipyard_boat_type=SLOOP_TYPE,
            _shipyard_boat_slot=slot, _shipyard_region=region,
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__),
            ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
            player_info_state=Mock(active_face_entity=None),
        )
        x, z = instance_coord(SLOOP_TYPE, region, second.x, second.z)
        session.cur_x = session.prev_x = x + 1
        session.cur_z = session.prev_z = z
        session.cur_level = second.level

        dispatcher = InteractionDispatcher(SimpleNamespace(locs={}, objs={}), None)
        dispatcher.bus = EventBus()
        shipyard.SailingShipyardScript().startup(dispatcher.bus, server)

        def click(op, loc_id, target_x=x, target_z=z):
            packet, payload = oploc(op, loc_id, target_x, target_z)
            self.assertTrue(dispatcher.handle(session, packet[0], payload))
            self.assertEqual((session.interaction.target_x, session.interaction.target_z),
                             (target_x, target_z))
            process_interaction(session, None, dispatcher.bus, 1)

        with (
            patch("engine.interact.interaction_dispatcher.walk_to"),
            patch("engine.interact.interaction_processor.process_movement"),
            patch.object(shipyard, "_open_customisation") as open_modal,
            patch.object(shipyard, "queue_action", wraps=shipyard.queue_action) as queue,
            patch.object(shipyard, "_flush_varps"),
            patch.object(shipyard, "set_sidepanel_events"),
            patch("api.player_output.dialogs.choice_dialog") as dialog,
            patch.object(shipyard, "run_client_script"),
            patch("api.player_output.ui_api.if_set_text"),
            patch("api.player_output.output._synth_sound"),
            patch("api.sailing.boat_scene.send_we_zone_block"),
        ):
            # A placeholder click on a now-fitted hotspot is stale.
            click(1, second.loc_id)
            # The same facility ID at an adjacent, non-hotspot tile is invalid.
            click(5, facility.loc_id, x + 1, z)
            session.cur_level = second.level - 1
            click(5, facility.loc_id)
            session.cur_level = second.level
            open_modal.assert_not_called()
            dialog.assert_not_called()
            queue.assert_not_called()

            click(5, facility.loc_id)
            dialog.call_args.args[3](2)
            edit = shipyard._capture_facility_edit(session, SLOOP_TYPE, slot, second.index, server)
            open_modal.assert_called_once_with(session, server, edit, busy=True)

            click(5, facility.loc_id)
            dialog.call_args.args[3](1)
            dialog.call_args.args[3](1)
            queue.assert_called()
            process_queues(session)
            self.assertEqual(values[first_key], original[first_key])
            self.assertEqual(values[second_key], 0)
            self.assertEqual(values[hotspot_varbit(1, second.index)], original[hotspot_varbit(1, second.index)])

            # The second spot is now empty; the first still has the same ID.
            dialog.reset_mock()
            open_modal.reset_mock()
            click(5, facility.loc_id)
            dialog.assert_not_called()
            click(1, second.loc_id)
            edit = shipyard._capture_facility_edit(session, SLOOP_TYPE, slot, second.index, server)
            open_modal.assert_called_once_with(session, server, edit)

            # Invalid legacy selections project an empty hotspot, without
            # rewriting the saved choice merely by opening its modal.
            open_modal.reset_mock()
            values[second_key] = len(second.options) + 1
            click(1, second.loc_id)
            edit = shipyard._capture_facility_edit(session, SLOOP_TYPE, slot, second.index, server)
            open_modal.assert_called_once_with(session, server, edit)
            self.assertEqual(values[second_key], len(second.options) + 1)

    def test_cargo_whitelist_matches_packed_items_and_category_members(self):
        whitelist = load_sailing_cargo_whitelist(self.db)
        self.assertEqual(len(whitelist.item_ids), 78)
        self.assertEqual(whitelist.categories, {1176, 2280, 2294, 2295, 2296})
        objects = packed_objects(self.cache.cache_dir)
        for obj_id in (377, 31918, 31932, 31964, 32435, 32822, 32847):
            self.assertTrue(whitelist.allows(obj_id, objects), obj_id)
        for obj_id in (378, 995, 1511):
            self.assertFalse(whitelist.allows(obj_id, objects), obj_id)
        self.assertTrue(whitelist.allows(32847, objects, category=2296))
        self.assertFalse(whitelist.allows(32435, objects, category=2296))

    def test_fitted_mast_resolves_packed_stats_and_trim_uses_the_active_boat_slot(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        catalog = load_sailing_boat_parts(db, boats)
        parts = catalog[2]
        masts = [parts.upgrades["sails"] for parts in catalog.values()]
        self.assertEqual([len(masts[type_id]) for type_id in range(3)], [7, 7, 7])
        self.assertEqual([masts[type_id][3].boost_ticks for type_id in range(3)], [26, 27, 27])
        self.assertEqual([mast.extra_acceleration for mast in masts[0]], [0, 0, 0, 0, 64, 64, 64])
        self.assertEqual([mast.storm_resistance for mast in masts[0]], [0, 1, 1, 1, 2, 2, 2])

        values = {boat_slot_varbit(1, _SLOT_SAIL): 3, boat_slot_varbit(2, _SLOT_SAIL): 4}
        varps = SimpleNamespace(get_varbit=lambda key: values.get(key, 0))
        self.assertEqual(parts.fitted_part(varps, 2, "sails"), (4, masts[2][4]))
        self.assertEqual(parts.fitted_part(varps, 3, "sails"), (0, masts[2][0]))
        values[boat_slot_varbit(3, _SLOT_SAIL)] = 15
        self.assertEqual(parts.fitted_part(varps, 3, "sails"), (0, masts[2][0]))

        fitted = parts.spec_for(SLOOP_TYPE, parts.fitted(varps, 2))
        session = SimpleNamespace(
            username="Owner", sailing_boat=SimpleNamespace(at_helm=True), sailing_boat_type=fitted,
            sailing_region=SimpleNamespace(base_x=6432, base_z=32), sailing_data_slot=2, varps=varps,
            player_info_state=Mock(), _trim_gust_active=True,
        )
        server = SimpleNamespace(sailing_content=SimpleNamespace(boat_parts=catalog))
        with (
            patch("api.player_output.output._send"),
            patch("api.skills.skill_xp.stat_advance") as advance,
            patch.object(trim, "_we_sail_block"),
            patch.object(trim, "_synth_sound"),
            patch.object(trim, "queue_action"),
        ):
            trim.handle_trim(session, {}, server)
        self.assertEqual(session._trim_boost_duration, 30)
        advance.assert_called_once_with(session, STAT_SAILING, 64)

    def test_hull_keel_stats_follow_the_saved_boat_slot(self):
        db = self.db
        definitions = load_sailing_boat_parts(db, load_sailing_boat_definitions(db))
        self.assertEqual([len(definitions[type_id].upgrades["hull"]) for type_id in range(3)], [7, 7, 7])
        self.assertEqual([len(definitions[type_id].upgrades["keel"]) for type_id in range(3)], [0, 7, 7])
        values = {boat_slot_varbit(2, _SLOT_HULL): 6, boat_slot_varbit(2, _SLOT_KEEL): 6}
        varps = SimpleNamespace(get_varbit=lambda key: values.get(key, 0))
        for boat, hp, armour, cap in (("raft", 20, 0, 320), ("skiff", 80, 100, 384), ("sloop", 110, 100, 448)):
            fitted = definitions[BOAT_TYPE_IDS[boat]].fitted(varps, 1).stats()
            self.assertEqual((fitted.hitpoints, fitted.armour, fitted.base_speed, fitted.speed_cap),
                             (hp, armour, 192, cap))
        fitted = definitions[2].fitted(varps, 2)
        self.assertEqual((fitted.tier("hull"), fitted.tier("keel")), (6, 6))
        upgraded = fitted.stats()
        self.assertEqual((upgraded.hitpoints, upgraded.armour, upgraded.base_speed, upgraded.speed_cap),
                         (360, 1000, 384, 448))
        raft = definitions[0].fitted(varps, 2)
        self.assertEqual((raft.tier("keel"), raft.stats().hitpoints, raft.stats().armour), (0, 120, 0))
        values[boat_slot_varbit(2, _SLOT_HULL)] = 15
        values[boat_slot_varbit(2, _SLOT_KEEL)] = 15
        self.assertEqual(definitions[2].fitted(varps, 2),
                         definitions[2].fitted(varps, 1))

    def test_saved_names_and_health_survive_first_acquisition_relog_guest_and_preview(self):
        db = self.db
        varbits = self.varbits
        boats = load_sailing_boat_definitions(db)
        appearance = load_sailing_appearance_tables(db)
        facilities = load_sailing_facility_definitions(db, boats)
        limits = appearance.name_word_limits
        parts = load_sailing_boat_parts(db, boats)
        dock = DOCK_BY_NAME["Port Sarim"]
        bits = (VB_BOARDED_BOAT_NAME_1, VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3)

        def projected(session):
            return tuple(session.varps.get_varbit(bit) for bit in bits)

        def board(session, slot, **kwargs):
            gangplank._set_aboard_varbits(
                session, 387, RAFT_TYPE, dock, data_slot=slot,
                boat_definition=boats[0], facility_definitions=facilities,
                fitted_parts=parts[0].fitted(kwargs.get("source_varps", session.varps), slot),
                name_word_limits=limits, **kwargs,
            )

        owner = SimpleNamespace(username="Owner", varps=PlayerVarps(varbits))
        board(owner, 1)
        self.assertEqual(saved_boat_name(owner.varps, 1), RAFT_TYPE.initial_name)
        self.assertEqual(projected(owner), RAFT_TYPE.initial_name)
        # A slot's saved zero is a real default selection, not uninitialized.
        original = (0, limits[1], 0)
        other = (0, 0, limits[2])
        set_saved_boat_name(owner.varps, 1, original)
        set_saved_boat_name(owner.varps, 2, other)
        owner.varps.set_varbit(boat_slot_varbit(2, _SLOT_OWNED), 1)
        store_boat_hp(owner.varps, 2, 11, 20)
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        repository.save(owner.username, {"varps": owner.varps.varps})
        restored = SimpleNamespace(username="Owner", varps=PlayerVarps(varbits))
        loader = AccountLoader(repository)
        self.assertTrue(loader.apply_varps(restored, loader.load(restored.username)))
        for slot, expected, hp in ((2, other, 11), (1, original, 20)):
            board(restored, slot)
            self.assertEqual(projected(restored), expected)
            self.assertEqual(restored.varps.get_varbit(VB_SIDEPANEL_HP), hp)
            self.assertEqual(saved_boat_name(restored.varps, 1), original)
            self.assertEqual(saved_boat_name(restored.varps, 2), other)

        guest = SimpleNamespace(username="Guest", varps=PlayerVarps(varbits))
        set_saved_boat_name(guest.varps, 2, (0, 1, 1))
        store_boat_hp(guest.varps, 2, 17, 20)
        board(guest, 2, guest_count=2, source_varps=restored.varps)
        self.assertEqual(projected(guest), other)
        self.assertEqual(guest.varps.get_varbit(VB_SIDEPANEL_HP), 11)
        self.assertEqual(guest.varps.get_varbit(VB_SIDEPANEL_HP_MAX), 20)
        self.assertEqual(current_boat_hp(guest.varps, 2, 20), 17)
        self.assertEqual(current_boat_hp(restored.varps, 2, 20), 11)
        self.assertEqual(saved_boat_name(guest.varps, 2), (0, 1, 1))
        self.assertFalse(guest.varps.get_varbit(boat_slot_varbit(2, _SLOT_OWNED)))

        # Preview uses the selected slot, not the last boat shown or the hull default.
        restored._shipyard_boat_type = RAFT_TYPE
        restored._shipyard_dock = dock
        restored._shipyard_boat_slot = 2
        server = SimpleNamespace(
            sailing_content=SimpleNamespace(
                boats=boats,
                appearance=appearance,
                facilities=facilities,
                boat_parts=load_sailing_boat_parts(db, boats),
            ),
        )
        with (patch.object(shipyard, "_flush_varps"),
              patch.object(shipyard, "telejump"),
              patch.object(shipyard, "queue_action"),
              patch.object(shipyard, "_prepare_shipyard_entity"),
              patch.object(shipyard, "run_client_script"),
              patch.object(shipyard, "open_sidepanel"),
              patch("api.sailing.boarding.despawn_moored_boat"),
              patch("net.worldentity_info.reset_tracker")):
            shipyard._shipyard_teleport(restored, server)
        self.assertEqual(restored.varps.get_varbit(VB_SIDEPANEL_HP), 11)
        self.assertEqual(projected(restored), other)
        self.assertEqual(saved_boat_name(restored.varps, 2), other)
        self.assertEqual(saved_boat_name(restored.varps, 1), original)

        set_saved_boat_name(restored.varps, 1, (0, 0, 0))
        board(restored, 1)
        self.assertEqual(projected(restored), (0, 0, 0))
        self.assertEqual(saved_boat_name(restored.varps, 1), (0, 0, 0))

        # Invalid indices never reach the active display; the saved value is retained.
        invalid = (1, limits[1] + 1, 0)
        set_saved_boat_name(restored.varps, 1, invalid)
        board(restored, 1)
        self.assertEqual(projected(restored), (0, 0, 0))
        self.assertEqual(saved_boat_name(restored.varps, 1), invalid)

    def test_existing_supplemental_references_resolve_in_packed_indexes(self):
        """Check reference existence, not visual or animation parity."""
        configs = ArchiveIndex.parse(self.cache, 2).group_file_ids
        sounds = ArchiveIndex.parse(self.cache, 4).group_file_ids
        for boat in (RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE):
            with self.subTest(boat=boat.key):
                sequences = set(boat.preload_anims)
                sequences.update(getattr(boat.helm, name) for name in (
                    "loc_inactive", "loc_active", "loc_loop", "player_grab", "player_loop",
                ))
                synths = {boat.synth_board, boat.helm.synth_grab, boat.helm.synth_release}
                for field in fields(boat.sail):
                    value = getattr(boat.sail, field.name)
                    if field.name.startswith("anim_"):
                        sequences.update(value)
                    elif field.name.startswith("trim_"):
                        sequences.add(value)
                    elif field.name.startswith("synth_"):
                        synths.add(value)
                self.assertIn(boat.hp_npc_id, configs[9])
                self.assertLessEqual(sequences, set(configs[12]))
                self.assertLessEqual({boat.sail.vfx_wind, boat.sail.vfx_speedboost}, set(configs[13]))
                self.assertLessEqual(synths, sounds.keys())

    def test_boarding_uses_fitted_cache_stats_without_mutating_supplemental_stats(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        for boat in (RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE):
            with self.subTest(boat=boat.key):
                slot = 2
                values = {boat_slot_varbit(slot, _SLOT_HULL): 1,
                          boat_slot_varbit(slot, _SLOT_KEEL): 1,
                          boat_slot_varbit(slot, _SLOT_SAIL): 1}
                varps = SimpleNamespace(get_varbit=lambda key: values.get(key, 0))
                fitted = parts[BOAT_TYPE_IDS[boat.key]].fitted(varps, slot).stats()
                supplemental = boat.stats
                session = SimpleNamespace(sailing_boat_type=boat)
                with (patch.object(gangplank, "_set_varp") as set_varp,
                      patch.object(gangplank, "_set_varbit") as set_varbit,
                      patch.object(gangplank, "_flush_varps")):
                    gangplank._board_stats_block(session, fitted)
                set_varp.assert_any_call(session, gangplank.VP_SIDEPANEL_BOAT_ARMOUR, fitted.armour)
                set_varp.assert_any_call(session, gangplank.VP_SIDEPANEL_STAB_DEF, supplemental.stab_def)
                set_varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_BASESPEED, fitted.base_speed)
                set_varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_SPEEDCAP, fitted.speed_cap)
                set_varbit.assert_any_call(session, gangplank.VB_SIDEPANEL_ACCELERATION, fitted.acceleration)
                self.assertIs(boat.stats, supplemental)

    def test_shipyard_repairs_only_the_selected_boat_to_its_fitted_maximum(self):
        db = self.db
        definitions = load_sailing_boat_parts(db, load_sailing_boat_definitions(db))
        server = SimpleNamespace(sailing_content=SimpleNamespace(boat_parts=definitions))
        first_hp_bit, _ = boat_hp_varbits(1)
        hp_bit, _ = boat_hp_varbits(2)
        values = {first_hp_bit: 20, hp_bit: 45,
                  boat_slot_varbit(2, _SLOT_OWNED): 1,
                  boat_slot_varbit(2, _SLOT_HULL): 6, boat_slot_varbit(2, _SLOT_KEEL): 6}
        session = SimpleNamespace(
            username="Owner", invs={}, _shipyard_boat_type=SLOOP_TYPE, _shipyard_boat_slot=2,
            _shipyard_active=True, _shipyard_region=object(), ui=InterfaceState(),
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__, get_varp=lambda _: 0, set_varp=Mock()),
        )
        backpack = get_inv(session, INV_INVENTORY)
        backpack[0] = (995, 20000)
        with (
            patch("api.player_output.dialogs.choice_dialog") as choice,
            patch.object(shipyard, "mes"),
            patch("api.player_output.ui_api._open_sub"),
            patch("api.player_output.output._synth_sound"),
            patch.object(shipyard, "inv_send"),
            patch.object(shipyard, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._send_now"),
            patch.object(shipyard, "run_client_script"),
            patch.object(shipyard, "queue_action"),
        ):
            from api.player_output.dialogs import Dialogue
            Dialogue(session).start(shipyard._repair, server)
            confirm = choice.call_args.args[3]
            confirm(1)
            confirm(1)
            for _ in range(3):
                process_queues(session)
        self.assertEqual(backpack[0], (995, 20000 - (360 - 45) * 50))
        self.assertEqual(values[first_hp_bit], 20)
        self.assertEqual(values[hp_bit], 360)
        self.assertEqual(values[VB_SIDEPANEL_HP], 360)

    def test_shipyard_sail_build_spends_cache_materials_and_updates_only_the_selected_boat(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        facilities = load_sailing_facility_definitions(db, boats)
        mast = parts[0].upgrades["sails"][2]
        self.assertEqual((mast.row_id, mast.loc_id, mast.cloth_loc_id), (8301, 59532, 29507))
        self.assertEqual(mast.materials, ((6333, 5), (1539, 20), (31475, 5)))
        server = SimpleNamespace(sailing_content=SimpleNamespace(boats=boats, boat_parts=parts, facilities=facilities))
        values = {boat_slot_varbit(1, _SLOT_SAIL): 1, boat_slot_varbit(2, _SLOT_OWNED): 1}
        session = SimpleNamespace(
            username="Owner", invs={}, _shipyard_active=True, _shipyard_boat_type=RAFT_TYPE,
            _shipyard_boat_slot=2, _shipyard_region=SimpleNamespace(base_x=6432, base_z=32),
            stats={STAT_SAILING: [35, xp_for_level(35)*100], STAT_CONSTRUCTION: [26, xp_for_level(26)*100]},
            ui=InterfaceState(), varps=SimpleNamespace(
                get_varbit=lambda key: values.get(key, 0), set_varbit=values.__setitem__, set_varp=Mock(),
            ),
        )
        session.ui.open_overlay(937, 161, 76)
        backpack = get_inv(session, INV_INVENTORY)
        for index, entry in enumerate(mast.materials):
            backpack[index] = entry

        with (
            patch.object(shipyard, "mes"),
            patch.object(shipyard, "run_client_script"),
            patch.object(shipyard, "inv_send"),
            patch.object(shipyard, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch("api.player_output.dialogs.mesbox") as notice,
            patch("api.player_output.ui_api._send_now"),
            patch("api.player_output.output._synth_sound"),
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch("api.skills.skill_xp.stat_advance") as xp,
            patch("api.sailing.boat_scene.send_we_zone_block") as zone,
        ):
            shipyard._open_customisation(session, server)
            shipyard._handle_facility_build_trigger(session, 8301, server)
            self.assertEqual(backpack[0], mast.materials[0])
            self.assertIsNone(getattr(session, "_movement_script", None))

            session.stats[STAT_SAILING] = [36, xp_for_level(36)*100]
            shipyard._handle_facility_build_trigger(session, 8301, server)
            self.assertEqual(values[boat_slot_varbit(2, _SLOT_SAIL)], 2)
            self.assertEqual(values[boat_slot_varbit(1, _SLOT_SAIL)], 1)
            self.assertTrue(backpack.is_empty())
            xp.assert_called_once_with(session, STAT_CONSTRUCTION, 41)
            process_queues(session)
            self.assertEqual(values[shipyard.VB_SIDEPANEL_BOOST_DURATION], 24)
            self.assertIn("WE_LOC_ADD(59532", zone.call_args.args[1][1][2])
            self.assertIn("WE_LOC_ADD(29507", zone.call_args.args[1][3][2])
            session._shipyard_region = None
            for _ in range(3):
                process_queues(session)
            notice.assert_not_called()
            session._shipyard_region = SimpleNamespace(base_x=6432, base_z=32)

            self.assertEqual(session.open_modal_ifaces, [])
            self.assertFalse(session.ui.contains_modal(939))
            self.assertTrue(session.ui.contains_overlay(937))
            shipyard._open_customisation(session, server)
            shipyard._handle_facility_build_trigger(session, 8301, server)
            xp.assert_called_once()

        for type_id, boat_type in enumerate((RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE)):
            model = parts[type_id]
            varps = SimpleNamespace(get_varbit=lambda _: 0)
            for tier, option in enumerate(model.upgrades["sails"]):
                fitted = model.spec_for(boat_type, model.fitted(varps, 2, ("sails", tier)))
                ids = {loc.loc_id for loc in fitted.deck_locs}
                self.assertTrue({option.loc_id, option.cloth_loc_id} <= ids)
                self.assertEqual(fitted.sail.linen_loc_id, option.cloth_loc_id)

    def test_starter_cargo_uses_saved_facility_once_and_stays_removed_on_restore(self):
        from api.sailing.boat_scene import place_deck_locs
        from content.skills.sailing.sailing_defs import VB_SIDEPANEL_HOTSPOTS_ALL

        db = self.db
        boats = load_sailing_boat_definitions(db)
        definitions = load_sailing_facility_definitions(db, boats)
        parts = load_sailing_boat_parts(db, boats)
        appearance = load_sailing_appearance_tables(db)
        dock = DOCK_BY_NAME["Port Sarim"]
        region = SimpleNamespace(base_x=6432, base_z=32)
        slot = 2

        def varps(values):
            return SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                   set_varbit=values.__setitem__, set_varp=Mock())

        for type_id, boat_type, index, value in (
            (0, RAFT_TYPE, 0, 15), (1, SKIFF_TYPE, 6, 1), (2, SLOOP_TYPE, 10, 1),
        ):
            with self.subTest(boat=boat_type.key):
                # A newly acquired slot is initialized once; other slots stay isolated.
                values = {hotspot_varbit(1, index): 7}
                owner = SimpleNamespace(varps=varps(values))
                args = dict(data_slot=slot, boat_definition=boats[type_id],
                            facility_definitions=definitions, name_word_limits=appearance.name_word_limits,
                            fitted_parts=parts[type_id].fitted(owner.varps, slot))
                gangplank._set_aboard_varbits(owner, 387, boat_type, dock, **args)
                self.assertEqual(values[hotspot_varbit(slot, index)], value)
                self.assertEqual(values[hotspot_varbit(1, index)], 7)
                self.assertEqual(values[VB_SIDEPANEL_HOTSPOTS_ALL[index]], value)
                facility = definitions.get_facility(boat_type.key, index, value - 1)
                self.assertEqual(facility.name, "Cargo hold")
                self.assertTrue(cargo_capacity_of(definitions, owner.varps, boat_type.key, slot))

                with patch("api.sailing.boat_scene.toggle_facility_collision") as collision:
                    live = place_deck_locs(owner, region, boat_type, slot, definitions)
                    preview = shipyard._build_shipyard_deck_locs(region, boat_type, owner, slot, definitions)
                    self.assertEqual(sum(loc.loc_id == facility.loc_id for loc in live), 1)
                    prefix = f"WE_LOC_ADD({facility.loc_id}@"
                    self.assertEqual(sum(ctx.startswith(prefix) for _, _, ctx in preview), 1)
                    self.assertEqual(collision.call_count, 1 + len(definitions.hotspots_for(boat_type.key)))

                # Removing the facility then reconnecting must not recreate it.
                values[hotspot_varbit(slot, index)] = 0
                gangplank._set_aboard_varbits(owner, 387, boat_type, dock, **args)
                self.assertEqual(values[hotspot_varbit(slot, index)], 0)
                self.assertEqual(values[VB_SIDEPANEL_HOTSPOTS_ALL[index]], 0)
                self.assertEqual(cargo_capacity_of(definitions, owner.varps, boat_type.key, slot), 0)
                with patch("api.sailing.boat_scene.toggle_facility_collision") as collision:
                    live = place_deck_locs(owner, region, boat_type, slot, definitions)
                    preview = shipyard._build_shipyard_deck_locs(region, boat_type, owner, slot, definitions)
                    self.assertFalse(any(loc.loc_id == facility.loc_id for loc in live))
                    self.assertFalse(any(ctx.startswith(prefix) for _, _, ctx in preview))
                    placeholder = definitions.get_hotspot(boat_type.key, index).loc_id
                    self.assertTrue(any(ctx.startswith(f"WE_LOC_ADD({placeholder}@") for _, _, ctx in preview))
                    self.assertEqual(collision.call_count, len(definitions.hotspots_for(boat_type.key)))
                    self.assertTrue(all(call.args[1].op_flags == 1 for call in collision.call_args_list))

                # Guests see the owner's empty or fitted slot, not their own saved cargo.
                guest_values = {hotspot_varbit(slot, index): value}
                guest = SimpleNamespace(varps=varps(guest_values))
                for saved_value in (0, value):
                    values[hotspot_varbit(slot, index)] = saved_value
                    gangplank._set_aboard_varbits(
                        guest, 387, boat_type, dock, **args,
                        source_varps=owner.varps, guest_count=2,
                    )
                    self.assertEqual(guest_values[VB_SIDEPANEL_HOTSPOTS_ALL[index]], saved_value)
                    self.assertEqual(guest_values[hotspot_varbit(slot, index)], value)
                    self.assertNotIn(boat_slot_varbit(slot, _SLOT_OWNED), guest_values)

    def test_fitted_underside_parts_use_packed_placement_and_preserve_deck_order(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        records = {}
        for type_id, boat_type in enumerate((RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE)):
            model = parts[type_id]
            varps = SimpleNamespace(get_varbit=lambda key: 0)
            fitted = model.spec_for(boat_type, model.fitted(varps, 2))
            records[boat_type.key] = [
                (loc.loc_id, loc.x, loc.z, loc.level, loc.shape, loc.rotation, loc.op_flags)
                for loc in fitted.deck_locs
            ]
            self.assertIs(model.spec_for(fitted, model.fitted(varps, 2)), fitted)
            for part, table, column in (("keel", 177, 3), ("trim", 186, 2)):
                rows = {row.id: row for row in db.get_rows(table)}
                for tier, option in enumerate(model.upgrades[part]):
                    with self.subTest(boat=boat_type.key, part=part, tier=tier):
                        coord, loc_id, rotation, shape = db.require_column(
                            rows[option.row_id], column, (22, 30, 0, 8))[0]
                        expected = ((coord >> 14) & 0x3fff, coord & 0x3fff,
                                    (coord >> 28) & 3, shape, rotation)
                        self.assertEqual(option.placement, expected)
                        self.assertEqual(option.loc_id, loc_id)
                        # Unpainted trim follows hull tier; painted trim is explicit.
                        replacement = ("hull", tier) if part == "trim" and tier < model.unpainted_trim_count else (part, tier)
                        updated = model.spec_for(fitted, model.fitted(varps, 2, replacement))
                        matches = [loc for loc in updated.deck_locs if loc.loc_id == loc_id]
                        self.assertEqual(len(matches), 1)
                        self.assertEqual((matches[0].x, matches[0].z, matches[0].level,
                                          matches[0].shape, matches[0].rotation), expected)
                        self.assertEqual(matches[0].op_flags, 15)
                        self.assertEqual(len(updated.deck_locs), len(fitted.deck_locs))
        self.assertEqual(sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                         "2413414ac363b43cbfbe9bbaaf8bf7bb4699f5b514c59c5eabed904bf58202b2")

    def test_hull_bounds_and_template_grid_match_packed_cache(self):
        from api.cache.world_entity_repository import WorldEntityRepository
        from api.sailing.boat_collision import BoatHull
        from api.sailing.boat_scene import instance_coord, make_zone_lookup

        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        entities = WorldEntityRepository(self.cache)
        boat_rows = {row.id: row for row in db.get_rows(166)}
        hull_rows = {row.id: row for row in db.get_rows(178)}
        index = ArchiveIndex.parse(self.cache, 5)
        varps = SimpleNamespace(get_varbit=lambda _: 0)
        region = SimpleNamespace(base_x=6432, base_z=32)
        for type_id, (base, expected_hull, expected_board) in enumerate((
            (RAFT_TYPE, BoatHull(128, 384), (3843, 6460, 1)),
            (SKIFF_TYPE, BoatHull(256, 640), (3844, 6452, 1)),
            (SLOOP_TYPE, BoatHull(384, 1280, 0, -256), (3844, 6442, 1)),
        )):
            self.assertEqual(BoatHull.from_world_entity(entities.get(base.we_type_id)), expected_hull)
            self.assertEqual(base.board_dest, expected_board)
            self.assertIsNone(db.get_column(boat_rows[boats[type_id].row_id], 33))
            bx, bz = base.subscene_base
            group = (bx >> 6) << 8 | (bz >> 6)
            static_locs = decode_locs(read_group_files(self.cache, 5, index, group)[1])
            # These supplemental placements are not baked into the map template.
            for loc in base.deck_locs:
                self.assertNotIn((loc.loc_id, loc.x & 63, loc.z & 63, loc.level, loc.shape, loc.rotation), static_locs)
            for tier, option in enumerate(parts[type_id].upgrades["hull"]):
                with self.subTest(boat=base.key, tier=tier):
                    model = parts[type_id]
                    fitted = model.spec_for(base, model.fitted(varps, 2, ("hull", tier)))
                    hull_id = db.require_scalar(hull_rows[option.row_id], 3, 30)
                    self.assertEqual(option.loc_id, hull_id)
                    zx, zz = fitted.template_zone
                    sx, sz = base.subscene_size
                    matches = [loc for loc in static_locs if loc[0] == hull_id
                               and zx <= ((bx & ~63) + loc[1]) // 8 < zx + sx
                               and zz <= ((bz & ~63) + loc[2]) // 8 < zz + sz]
                    self.assertEqual(len(matches), 1)
                    _, x, z, level, shape, rotation = matches[0]
                    self.assertEqual((level, shape, rotation), (0, 10, 0))
                    self.assertEqual(((bx & ~63) + x) // 8, fitted.template_zone[0])
                    self.assertEqual(((bz & ~63) + z) // 8, fitted.template_zone[1])
                    self.assertEqual(fitted.subscene_base, base.subscene_base)
                    self.assertEqual(fitted.board_dest, expected_board)
                    self.assertEqual(instance_coord(fitted, region, *fitted.board_dest[:2]),
                                     (region.base_x + base.boarding_tile[0], region.base_z + base.boarding_tile[1]))
                    lookup = make_zone_lookup(fitted, region)
                    self.assertEqual(lookup(region.base_x // 8, region.base_z // 8, 0),
                                     (*fitted.template_zone, 0, 0))
                    if base.subscene_size[1] == 2:
                        self.assertEqual(lookup(region.base_x // 8, region.base_z // 8 + 1, 1),
                                         (fitted.template_zone[0], fitted.template_zone[1] + 1, 1, 0))

    def test_all_rig_options_use_packed_placements_and_animation_anchors(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        rows = {table: {row.id: row for row in db.get_rows(table)} for table in (179, 181, 230)}
        varps = SimpleNamespace(get_varbit=lambda _: 0)
        for type_id, base in enumerate((RAFT_TYPE, SKIFF_TYPE, SLOOP_TYPE)):
            model = parts[type_id]
            patterns = model.upgrades["sail_pattern"]
            fitted = model.spec_for(base, model.fitted(varps, 2))
            self.assertIsNone(base.helm_tile)
            self.assertIsNone(base.sail.wood_tile)
            for part, options, table, column, schema in (
                ("sails", model.upgrades["sails"], 179, 12, (30, 22, 0, 8, 74)),
                ("steering", model.upgrades["steering"], 181, 6, (22, 30, 0, 8, 74)),
                ("sail_pattern", patterns, 230, 12, (30, 22, 0, 8, 74)),
            ):
                for tier, option in enumerate(options):
                    with self.subTest(boat=base.key, part=part, tier=tier):
                        first, second, rotation, shape, _ = db.require_column(rows[table][option.row_id], column, schema)[0]
                        coord, loc_id = (first, second) if part == "steering" else (second, first)
                        expected = ((coord >> 14) & 0x3fff, coord & 0x3fff, (coord >> 28) & 3, shape, rotation)
                        self.assertEqual(option.placement, expected)
                        # Existing entity animation packets address a centrepiece on level 1.
                        self.assertEqual(expected[2:], (1, 10, 0))
                        if part == "sails":
                            self.assertEqual(option.loc_id, loc_id)
                            updated = model.spec_for(fitted, model.fitted(varps, 2, (part, tier)))
                            self.assertEqual(updated.sail.wood_tile, expected[:2])
                            self.assertEqual(updated.sail.linen_loc_id, option.cloth_loc_id)
                            self.assertIs(model.spec_for(updated, model.fitted(varps, 2, (part, tier))), updated)
                        elif part == "steering":
                            self.assertEqual(option.loc_id, loc_id)
                            updated = model.spec_for(fitted, model.fitted(varps, 2, (part, tier)))
                            self.assertEqual(updated.helm_tile, expected[:2])
                            self.assertIs(model.spec_for(updated, model.fitted(varps, 2, (part, tier))), updated)
                        else:
                            self.assertEqual(option.loc_id, loc_id)
                            updated = model.spec_for(fitted, model.fitted(varps, 2, (part, tier)))
                            self.assertEqual(updated.sail.linen_tile, expected[:2])
                            self.assertEqual(updated.sail.linen_loc_id, loc_id)
                        matches = [loc for loc in updated.deck_locs if loc.loc_id == loc_id]
                        self.assertEqual(len(matches), 1)
                        loc = matches[0]
                        self.assertEqual((loc.x, loc.z, loc.level, loc.shape, loc.rotation), expected)
                        self.assertEqual(loc.op_flags, 15 if part == "steering" else 2)
                        self.assertEqual(len(updated.deck_locs), len(fitted.deck_locs))

    def test_shipyard_installs_hull_keel_and_steering_on_the_selected_boat(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        server = SimpleNamespace(
            sailing_content=SimpleNamespace(
                boats=boats, boat_parts=parts,
                facilities=load_sailing_facility_definitions(db, boats),
            ),
        )
        values = {boat_slot_varbit(2, _SLOT_OWNED): 1}
        old = SimpleNamespace(base_x=6432, base_z=32, contains=lambda x, z: True)
        rebuilt = SimpleNamespace(base_x=6688, base_z=32, contains=lambda x, z: True)
        new = SimpleNamespace(base_x=6944, base_z=32)
        session = SimpleNamespace(
            username="Owner", invs={}, ui=InterfaceState(), _shipyard_active=True, _shipyard_boat_type=SKIFF_TYPE,
            _shipyard_boat_slot=2, _shipyard_region=old, cur_x=6436, cur_z=36, cur_level=1,
            _shipyard_scene=WorldEntityScene.resolve(SKIFF_TYPE.we_type_id, SKIFF_TYPE.subscene_size),
            stats={STAT_SAILING: [99, xp_for_level(99)*100], STAT_CONSTRUCTION: [99, xp_for_level(99)*100]},
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__, set_varp=Mock()),
        )
        fitted = parts[1].fitted(session.varps, 2)
        original_max = fitted.stats().hitpoints
        first_hp_bit, _ = boat_hp_varbits(1)
        hp_bit, max_hp_bit = boat_hp_varbits(2)
        store_boat_hp(session.varps, 1, original_max, original_max)
        store_boat_hp(session.varps, 2, original_max - 12, original_max)
        session._shipyard_boat_type = parts[1].spec_for(SKIFF_TYPE, fitted)
        backpack = get_inv(session, INV_INVENTORY)

        def teleport(rider, x, z, level):
            rider.cur_x, rider.cur_z, rider.cur_level = x, z, level

        with (
            patch.object(shipyard, "inv_send"),
            patch.object(shipyard, "mes"),
            patch.object(shipyard, "run_client_script"),
            patch.object(shipyard, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch("api.player_output.dialogs.mesbox") as notice,
            patch.object(shipyard, "telejump", side_effect=teleport) as move,
            patch("api.player_output.ui_api._send_now"),
            patch("api.player_output.output._synth_sound"),
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch("api.skills.skill_xp.stat_advance") as xp,
            patch("api.sailing.boat_scene.alloc_boat_instance") as allocate,
            patch("api.sailing.boat_scene.send_we_zone_block") as zone,
            patch.object(shipyard, "get_region_manager") as manager,
        ):
            for part, offset, tier in (
                ("hull", _SLOT_HULL, 1), ("hull", _SLOT_HULL, 2), ("keel", _SLOT_KEEL, 1),
                ("steering", _SLOT_STEERING, 1),
            ):
                option = parts[1].upgrades[part][tier]
                if part == "hull":
                    allocate.return_value = rebuilt if tier == 1 else new
                for index, entry in enumerate(option.materials):
                    backpack[index] = entry
                shipyard._open_customisation(session, server)
                zone.reset_mock()

                if part == "hull" and tier == 1:
                    allocate.side_effect = InstanceSpaceExhausted()
                    shipyard._handle_facility_build_trigger(session, option.row_id, server)
                    self.assertEqual(backpack[0], option.materials[0])
                    self.assertNotIn(boat_slot_varbit(2, offset), values)
                    self.assertIs(session._shipyard_region, old)
                    xp.assert_not_called()
                    allocate.side_effect = None
                    with (patch.object(shipyard, "inv_remove", side_effect=ValueError("interrupted")),
                          self.assertRaisesRegex(ValueError, "interrupted")):
                        shipyard._handle_facility_build_trigger(session, option.row_id, server)
                    manager.return_value.free.assert_called_once_with(rebuilt)
                    manager.reset_mock()
                    self.assertIs(session._shipyard_region, old)
                    self.assertEqual(backpack[0], option.materials[0])
                    xp.assert_not_called()
                shipyard._handle_facility_build_trigger(session, option.row_id, server)
                self.assertTrue(backpack.is_empty())
                self.assertEqual(values[boat_slot_varbit(2, offset)], tier)
                self.assertNotIn(boat_slot_varbit(1, offset), values)
                damaged_hull = part == "hull" and tier == 1
                process_queues(session)
                maximum = parts[1].fitted(session.varps, 2).stats().hitpoints
                for _ in range(3):
                    process_queues(session)
                notice.assert_called_once()
                notice.reset_mock()
                damage = 12 if damaged_hull else 0
                self.assertEqual(values[max_hp_bit], maximum)
                self.assertEqual(values[hp_bit], maximum - damage)
                self.assertEqual(values[first_hp_bit], original_max)
                if damaged_hull:
                    store_boat_hp(session.varps, 2, maximum, maximum)
                xp.assert_called_with(session, STAT_CONSTRUCTION, option.construction_xp)
                if part != "hull":
                    contexts = [packet[2] for packet in zone.call_args.args[1]]
                    self.assertTrue(any(ctx.startswith(f"WE_LOC_ADD({option.loc_id}@") for ctx in contexts))
                else:
                    self.assertEqual(zone.call_args.args[1][1][2], "REBUILD_WORLDENTITY")

        self.assertEqual(allocate.call_args.args[0].template_zone, (482, 806))
        self.assertEqual([item.args[0] for item in manager.return_value.free.call_args_list], [old, rebuilt])
        self.assertEqual([item.args[1:] for item in move.call_args_list], [(6692, 36, 1), (6948, 36, 1)])
        self.assertIs(session._shipyard_region, new)
        self.assertEqual(values[shipyard.VB_SIDEPANEL_FACILITY_HELM], 1)
        self.assertEqual(values[shipyard.VB_SIDEPANEL_RAPID_RESISTANCE],
                         parts[1].upgrades["steering"][1].rapid_resistance)

    def test_shipyard_persists_cosmetics_and_preserves_the_fitted_mast(self):
        db = self.db
        boats = load_sailing_boat_definitions(db)
        parts = load_sailing_boat_parts(db, boats)
        server = SimpleNamespace(
            sailing_content=SimpleNamespace(
                boats=boats, boat_parts=parts,
                facilities=load_sailing_facility_definitions(db, boats),
            ),
        )
        self.assertEqual([len(parts[i].upgrades["sail_pattern"]) for i in range(3)], [10, 10, 10])
        values = {boat_slot_varbit(2, _SLOT_OWNED): 1, sail_pattern_varbit(1): 3}
        session = SimpleNamespace(
            username="Owner", invs={}, ui=InterfaceState(), _shipyard_active=True, _shipyard_boat_type=SKIFF_TYPE,
            _shipyard_boat_slot=2, _shipyard_region=SimpleNamespace(base_x=6432, base_z=32),
            stats={STAT_SAILING: [99, xp_for_level(99)*100], STAT_CONSTRUCTION: [99, xp_for_level(99)*100]},
            varps=SimpleNamespace(get_varbit=lambda key: values.get(key, 0),
                                  set_varbit=values.__setitem__, set_varp=Mock()),
        )
        session._shipyard_boat_type = parts[1].spec_for(SKIFF_TYPE, parts[1].fitted(session.varps, 2))
        backpack = get_inv(session, INV_INVENTORY)
        skiff_parts = parts[1]
        paint = skiff_parts.upgrades["sail_pattern"][1]
        self.assertEqual((paint.row_id, paint.loc_id, paint.materials), (16292, 29519, ((4622, 10),)))

        def submit(option):
            shipyard._open_customisation(session, server)
            shipyard._handle_facility_build_trigger(
                session, option.row_id, server,
            )

        with (
            patch.object(shipyard, "inv_send"),
            patch.object(shipyard, "mes") as message,
            patch.object(shipyard, "run_client_script"),
            patch.object(shipyard, "_flush_varps"),
            patch("api.sailing.sailing_ui_helpers._flush_varps"),
            patch("api.sailing.sailing_ui_helpers._fade_from_black"),
            patch("api.player_output.dialogs.mesbox") as notice,
            patch("api.player_output.ui_api._send_now"),
            patch("api.player_output.output._synth_sound") as sound,
            patch("api.player_output.dialogs.item_statement") as statement,
            patch("api.sailing.sailing_ui_helpers._fade_to_black"),
            patch("api.skills.skill_xp.stat_advance") as xp,
            patch("api.sailing.boat_scene.send_we_zone_block") as zone,
        ):
            mast = skiff_parts.upgrades["sails"][2]
            for option, loc_id in ((paint, paint.loc_id), (mast, paint.loc_id),
                                   (skiff_parts.upgrades["sail_pattern"][0], mast.cloth_loc_id)):
                backpack[:] = [*option.materials, *([None] * (len(backpack) - len(option.materials)))]
                submit(option)
                self.assertTrue(backpack.is_empty())
                process_queues(session)
                self.assertEqual(session._shipyard_boat_type.sail.linen_loc_id, loc_id)
                for _ in range(3):
                    process_queues(session)
                notice.assert_called_once()
                notice.reset_mock()
                self.assertIn(f"WE_LOC_ADD({loc_id}@", zone.call_args.args[1][-1][2])
            xp.assert_called_once_with(session, STAT_CONSTRUCTION, mast.construction_xp)
            self.assertEqual(values[sail_pattern_varbit(1)], 3)
            self.assertEqual(values[sail_pattern_varbit(2)], 0)
            self.assertEqual(values[boat_slot_varbit(2, _SLOT_SAIL)], 2)

            for part, tier, offset, sidepanel in (
                ("trim", 7, _SLOT_TRIM, refs.varbits.sailing_sidepanel_facility_trim),
                ("flag", 1, _SLOT_FLAG, refs.varbits.sailing_sidepanel_facility_flag),
                ("brazier", 0, _SLOT_BRAZIER, refs.varbits.sailing_sidepanel_facility_brazier),
            ):
                option = skiff_parts.upgrades[part][tier]
                backpack[:] = [*option.materials, *([None] * (len(backpack) - len(option.materials)))]
                if part == "brazier":
                    submit(option)
                    self.assertIsNone(getattr(session, "_movement_script", None))
                    self.assertIn("read the relevant schematic", message.call_args.args[1])
                    self.assertEqual(backpack[0], option.materials[0])
                    backpack[-1] = (32403, 1)
                    session.open_modal_ifaces = []
                    shipyard._read_schematic(session, len(backpack) - 1, schematic=load_sailing_schematics(db).by_item[32403])
                    self.assertIsNone(backpack[-1])
                    self.assertEqual(values[refs.varbits.lost_schematic_eternal_brazier], 1)
                    sound.assert_called_with(session, 2655)
                    self.assertEqual(statement.call_args.args[1], 32403)
                submit(option)
                self.assertEqual([item for item in backpack if item],
                                 [item for item in option.materials if item[0] in option.kept_materials])
                process_queues(session)
                expected = tier if option.value is None else option.value
                for _ in range(3):
                    process_queues(session)
                notice.assert_called_once()
                notice.reset_mock()
                self.assertEqual(values[boat_slot_varbit(2, offset)], expected)
                self.assertNotIn(boat_slot_varbit(1, offset), values)
                self.assertEqual(values[sidepanel], expected)
                self.assertTrue(any(packet[2].startswith(f"WE_LOC_ADD({option.loc_id}@")
                                    for packet in zone.call_args.args[1]))

        self.assertEqual(values[refs.varbits.sailing_sidepanel_boat_icyseas_resistant], 1)
        restored = skiff_parts.spec_for(SKIFF_TYPE, skiff_parts.fitted(session.varps, 2))
        self.assertEqual(restored.deck_locs, session._shipyard_boat_type.deck_locs)
        self.assertTrue({59632, 59489, 59708} <= {loc.loc_id for loc in restored.deck_locs})
