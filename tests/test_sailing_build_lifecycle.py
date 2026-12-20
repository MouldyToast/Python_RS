"""Packed schematic, build-gate and shipyard transaction coverage (cache 2796)."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_repository import CharacterRepository
from api.account.loader.account_loader import AccountLoader
from api.cache.cache_store import ArchiveIndex, CacheStore, read_group_files
from api.cache.db_repository import DbRepository
from api.instances.instance_region import InstanceRegion
from api.player.player import Player
from api.player_output import dialogs, ui_api
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.movement import clear_route, telejump
from engine.game.player_queue import delay, process_queues, queue_action
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from api.player_output.interfaces import InterfaceState
from engine.events.event_bus import EventBus
from api.sailing.boat_definitions import load_sailing_boat_definitions
from api.sailing.boat_part_definitions import load_sailing_boat_parts
from api.sailing.facility_definitions import load_sailing_facility_definitions, load_sailing_schematics
from api.sailing.sailing_state import _SLOT_OWNED, boat_slot_varbit, hotspot_varbit
from api.sailing.workbench_definitions import load_workbench_definitions
from api.stats.stats import STAT_CONSTRUCTION, STAT_SAILING, xp_for_level
from content.skills.sailing import sailing_shipyard as yard
from content.skills.sailing.sailing_defs import SLOOP_TYPE
from engine.game.inv import INV_INVENTORY, INV_WORN, get_inv
from engine.game.obj_type_decoder import decode_all_objs
from engine.game.varbits import PlayerVarps, VarbitStore


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedBuildLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        cls.db = DbRepository(cls.cache)
        cls.store = VarbitStore(cls.cache)
        cls.boats = load_sailing_boat_definitions(cls.db)
        cls.objs = decode_all_objs(cls.cache)
        cls.schematics = load_sailing_schematics(cls.db, obj_types=cls.objs)
        cls.parts = load_sailing_boat_parts(cls.db, cls.boats, schematics=cls.schematics)
        cls.facilities = load_sailing_facility_definitions(cls.db, cls.boats, schematics=cls.schematics)
        cls.workbench = load_workbench_definitions(cls.cache, cls.objs, Path("data/osrs-dumps"))

    def setUp(self):
        self.session = Player(username="Builder", varps=PlayerVarps(self.store),
                              stats={STAT_SAILING: [99, xp_for_level(99)*100],
                                     STAT_CONSTRUCTION: [99, xp_for_level(99)*100]})
        s = self.session
        s.player_info_state = Mock()
        s._shipyard_active = True
        s._shipyard_boat_type = SLOOP_TYPE
        s._shipyard_boat_slot = 2
        s._shipyard_region = InstanceRegion(0, 0, 6400, 64, 0, 0, 0, 8, 8)
        s.cur_x, s.cur_z, s.cur_level = 6403, 67, 1
        s.ui = InterfaceState()
        s.ui.open_overlay(937, 161, 76)
        s.logged_in = True
        s.open_modal_ifaces = []
        s.packet_writer = Mock()
        s.writer = Mock()
        s.varps.set_varbit(boat_slot_varbit(2, _SLOT_OWNED), 1)
        self.server = SimpleNamespace(npc_world={}, sailing_content=SimpleNamespace(
            facilities=self.facilities, boat_parts=self.parts, schematics=self.schematics,
            workbench=self.workbench, boats=self.boats))
        self.pack = get_inv(s, INV_INVENTORY)
        self.worn = get_inv(s, INV_WORN)
        self.worn[3], self.worn[5] = (24880, 1), (29775, 1)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "run_client_script", "set_sidepanel_events",
                     "inv_send"):
            stack.enter_context(patch.object(yard, name))
        self.message = stack.enter_context(patch.object(yard, "mes"))
        self.queue = stack.enter_context(patch.object(yard, "queue_action"))
        self.xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
        self.zones = stack.enter_context(patch("api.sailing.boat_scene.send_we_zone_block"))
        stack.enter_context(patch("api.sailing.boat_scene.toggle_facility_collision"))
        stack.enter_context(patch("api.player_output.ui_api._send_now"))
        stack.enter_context(patch("api.player_output.output._synth_sound"))
        self.box = stack.enter_context(patch("api.player_output.dialogs.double_item_statement",
                                             wraps=dialogs.double_item_statement))
        self.read_box = stack.enter_context(patch("api.player_output.dialogs.item_statement"))

        self.bus = EventBus()
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda _: False), self.bus, None, None)
        self.server.packet_registry = self.inputs.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.server)
        yard.SailingShipyardScript().startup(self.bus, self.server)

    def open_hotspot(self, index):
        edit = yard._capture_facility_edit(self.session, SLOOP_TYPE, 2, index, self.server)
        self.assertIsNotNone(edit)
        yard._open_customisation(self.session, self.server, edit)

    def context(self):
        vp = self.session.varps
        return (vp.get_varp(yard.VP_CUST_BOAT), vp.get_varbit(yard.VB_CUST_BOAT_SLOT),
                vp.get_varbit(yard.VB_CUST_TYPE), vp.get_varbit(yard.VB_CUST_HOTSPOT_ID))

    def test_replacement_and_direct_close_clear_context(self):
        for attached in (False, True):
            with self.subTest(attached=attached):
                s = self.session
                s.ui.bus = self.bus if attached else None
                self.open_hotspot(1)
                self.assertEqual(self.context(), (8112, 2, 1, 1))
                ui_api.if_open_main_modal(s, 212)
                self.assertEqual(self.context(), (-1, 0, 0, 0))
                self.open_hotspot(1)
                ui_api.if_close_sub(s, ui_api.MAINMODAL)
                self.assertEqual(self.context(), (-1, 0, 0, 0))
                self.assertTrue(s.ui.contains_overlay(937))

    def select(self, row, hotspot=None):
        hs = next(h for h in self.facilities.hotspots_for("sloop")
                  if row in h.options and (hotspot is None or h.index == hotspot))
        self.open_hotspot(hs.index)
        facility = self.facilities.facilities[row]
        return hs, facility

    def fill(self, facility):
        self.pack[:] = [None] * self.pack.size
        for index, entry in enumerate(facility.build_requirements.material_totals()):
            self.pack[index] = entry

    def submit(self, row):
        yard._handle_facility_build_trigger(self.session, row, self.server)

    def packet(self, encoded):
        (opcode, _), payload = encoded
        self.inputs._handle_client_packet(self.session, opcode, payload)

    def build(self, row, slot=0, action=0):
        self.packet(client_encoders.if_script_trigger(939 << 16 | 17, slot, 3442404753, [row, action]))

    def walk(self):
        self.packet(encode_game_click(MoveGameClick(6404, 67, 0)))

    def test_build_packet_checks_grant_action_and_delay_then_commits_once(self):
        s = self.session
        hs, gale = self.select(8517)
        self.fill(gale)
        s.varps.set_varbit(gale.required_unlocks[0], 1)
        self.queue.side_effect = queue_action
        self.build(8517, action=1)
        self.build(8517, slot=len(hs.options))
        s.ui.clear_events(939)
        self.build(8517)
        self.queue.assert_not_called()
        self.open_hotspot(hs.index)
        delay(s, 2)
        self.build(8517)
        self.queue.assert_not_called()
        yard.run_client_script.assert_called_with(s, yard.CS2_CUSTOMISATION_INIT)
        process_queues(s)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 1)
        process_queues(s)
        self.build(8517)
        self.build(8517)
        self.assertEqual(self.context(), (-1, 0, 0, 0))
        self.assertFalse(s.open_modal_ifaces)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 1)
        self.queue.assert_called_once()
        self.xp.assert_not_called()
        process_queues(s)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        self.assertEqual([item for item in self.pack if item], [(31745, 1)])
        self.xp.assert_called_once_with(s, STAT_CONSTRUCTION, 1517)
        self.zones.assert_called_once()

    def test_schematics_replace_hotspot_and_only_current_panel_claims_busy(self):
        s = self.session
        self.open_hotspot(1)
        self.bus.publish("loc_op1", yard.LOC_SHIPYARD_SCHEMATICS, session=s)
        self.assertEqual(self.context(), (8112, 2, 0, 0))
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        process_queues(s)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 1)
        self.build(8517)
        self.queue.assert_not_called()
        self.walk()
        self.assertEqual(self.context(), (-1, 0, 0, 0))
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        self.assertIsNone(s.main_modal_data)

    def test_hotspot_replacement_revokes_old_options_and_grants(self):
        s = self.session
        _, cannon = self.select(8427, 3)
        self.fill(cannon)
        process_queues(s)
        self.open_hotspot(9)
        self.assertEqual(self.context(), (8112, 2, 1, 9))
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        yard.run_client_script.reset_mock()
        self.build(8427, slot=1)
        yard.run_client_script.assert_not_called()
        self.build(8427)
        yard.run_client_script.assert_called_once_with(s, yard.CS2_CUSTOMISATION_INIT)
        self.queue.assert_not_called()
        self.assertEqual(self.pack[0], cannon.materials[0])

    def test_changed_placement_or_revoked_ownership_invalidates_displayed_options(self):
        hs, cannon = self.select(8427)
        self.fill(cannon)
        vp = self.session.varps
        vp.set_varbit(hotspot_varbit(2, hs.index), 1)
        self.build(8427)
        self.open_hotspot(hs.index)
        vp.set_varbit(boat_slot_varbit(2, _SLOT_OWNED), 0)
        self.build(8427)
        process_queues(self.session)
        self.assertEqual(vp.get_varbit(yard.VB_BUSY), 0)
        self.queue.assert_not_called()
        self.xp.assert_not_called()

    def test_closing_panel_preserves_external_busy(self):
        self.session.varps.set_varbit(yard.VB_BUSY, 1)
        self.open_hotspot(1)
        process_queues(self.session)
        ui_api.close_modals(self.session)
        self.assertEqual(self.session.varps.get_varbit(yard.VB_BUSY), 1)

    def test_logout_between_trigger_and_commit_preserves_materials(self):
        _, cannon = self.select(8427)
        self.fill(cannon)
        self.build(8427)
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.session)
        self.queue.call_args.args[2](self.session)
        self.assertEqual(self.pack[0], cannon.materials[0])
        self.xp.assert_not_called()
        self.zones.assert_not_called()

    def test_logout_clears_panel_and_deferred_claim(self):
        self.open_hotspot(1)
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.session)
        process_queues(self.session)
        self.assertEqual(self.context(), (-1, 0, 0, 0))
        self.assertEqual(self.session.varps.get_varbit(yard.VB_BUSY), 0)
        self.assertIsNone(self.session.main_modal_data)

    def test_preview_panel_updates_follow_visit_across_walk_but_stop_on_exit(self):
        s = self.session
        s._shipyard_region = InstanceRegion(0, 0, 6400, 64, 0, 0, 0, 8, 16)
        s._shipyard_boat_type = self.parts[2].spec_for(SLOOP_TYPE, self.parts[2].fitted(s.varps, 2))
        s.we_exit_cleanup = yard._leave_preview
        s.worldentity_ride = (100, 200, 300, 0)
        self.queue.side_effect = queue_action
        with (patch.object(yard, "get_region_manager"),
              patch("content.skills.sailing.sailing_gangplank._hint_arrow_reset")):
            self.bus.publish("loc_op1", yard.LOC_GANGPLANK_SHIPYARD_BOARD, session=s)
            self.assertEqual(s.varps.get_varbit(yard.VB_BOARDED_BOAT), 1)
            process_queues(s)
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_STATS_UPDATE), 0)
            self.bus.publish("loc_op1", yard.LOC_GANGPLANK_SHIPYARD_DISEMBARK, session=s)
            clear_route(s)
            s.cur_x += 1
            process_queues(s)
            self.assertEqual(s.varps.get_varbit(yard.VB_BOARDED_BOAT), 0)
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_PLAYERS_TOTAL), 1)
            process_queues(s)
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_PLAYERS_TOTAL), 0)

            self.bus.publish("loc_op1", yard.LOC_GANGPLANK_SHIPYARD_BOARD, session=s)
            self.bus.publish("loc_op1", yard.LOC_GANGPLANK_SHIPYARD_DISEMBARK, session=s)
            telejump(s, 3200, 3200)
            self.zones.reset_mock()
            with self.assertNoLogs("rsprox.player_queue", level="ERROR"):
                process_queues(s)
                process_queues(s)
            self.zones.assert_not_called()
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_STATS_UPDATE), 1)
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_PLAYERS_TOTAL), 0)
            self.assertEqual(s.varps.get_varbit(yard.VB_SIDEPANEL_AMMO_UPDATE), 0)

    def test_telejump_out_of_preview_revokes_pending_build_before_save(self):
        s = self.session
        s._shipyard_return_coords = (3000, 3100, 0)
        s.we_exit_cleanup = yard._leave_preview
        s.worldentity_ride = (100, 200, 300, 0)
        region = s._shipyard_region
        _, cannon = self.select(8427)
        self.fill(cannon)
        self.build(8427)
        commit = self.queue.call_args.args[2]
        with patch.object(yard, "get_region_manager") as manager:
            telejump(s, 3200, 3200, 0)
            commit(s)
            yard.normalize_shipyard_save(s)
            manager.return_value.free.assert_called_once_with(region)
        self.assertEqual((s.cur_x, s.cur_z), (3200, 3200))
        self.assertIsNone(s._shipyard_return_coords)
        self.assertIsNone(s.worldentity_ride)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        self.assertEqual(self.pack[0], cannon.materials[0])
        self.xp.assert_not_called()

    def test_failed_preview_releases_partial_allocation_and_allows_later_exit(self):
        from api.sailing.appearance_tables import load_sailing_appearance_tables
        from api.sailing.dock_definitions import DOCK_BY_NAME

        s = self.session
        s._shipyard_active = False
        region, s._shipyard_region = s._shipyard_region, None
        self.server.sailing_content.appearance = load_sailing_appearance_tables(self.db)
        dock = DOCK_BY_NAME["Port Sarim"]
        s.cur_x, s.cur_z, s.cur_level = dock.return_coords

        def fail(player, *args, **kwargs):
            player._shipyard_region = region
            player.worldentity_ride = (100, 200, 300, 0)
            raise RuntimeError("scene unavailable")

        with (patch.object(yard, "_prepare_shipyard_entity", side_effect=fail),
              patch.object(yard, "open_sidepanel"), patch.object(yard, "_play_music"),
              patch.object(yard, "get_region_manager") as manager,
              patch.object(yard, "if_open_overlay") as restore):
            yard._shipyard_boat_selected(s, dock, 2, self.server)
            with self.assertLogs(yard.logger, level="ERROR"):
                process_queues(s)
            self.assertIsNone(s.worldentity_ride)
            self.assertIsNone(s._shipyard_region)
            process_queues(s)
            self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
            telejump(s, 3200, 3200)
            yard.normalize_shipyard_save(s)
            self.assertFalse(s._shipyard_active)
            self.assertEqual((s.cur_x, s.cur_z), (3200, 3200))
            restore.assert_called_once_with(s, yard.IF_COMBAT_INTERFACE, yard.SLOT_SIDE0)
            manager.return_value.free.assert_called_once_with(region)

    def test_exit_revokes_pending_build_before_fade(self):
        s = self.session
        s._shipyard_return_coords = (3000, 3100, 0)
        _, cannon = self.select(8427)
        self.fill(cannon)
        self.build(8427)
        commit = self.queue.call_args.args[2]
        with patch("api.sailing.sailing_ui_helpers._fade_to_black"):
            self.bus.publish("loc_op1", yard.LOC_SHIPYARD_PORTAL_EXIT, session=s)
        commit(s)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 1)
        clear_route(s)
        self.assertEqual(s.varps.get_varbit(yard.VB_BUSY), 0)
        self.assertEqual(self.pack[0], cannon.materials[0])
        self.zones.assert_not_called()
        self.xp.assert_not_called()

    def test_walk_after_tool_continue_cannot_reopen_panel(self):
        self.select(8427)
        self.worn[3] = None
        self.build(8427)
        self.assertTrue(self.session.ui.contains_modal(11))
        self.packet(client_encoders.resume_pause_button(11 << 16 | 4, -1))
        self.walk()
        self.queue.call_args.args[2](self.session)
        self.assertFalse(self.session.open_modal_ifaces)
        self.assertEqual(self.context(), (-1, 0, 0, 0))

    def test_all_28_gates_match_actual_compiled_9078_switch(self):
        data = read_group_files(self.cache, 12, ArchiveIndex.parse(self.cache, 12), 9078)[0]
        # Use the existing revision-243 browser script decoder rather than
        # implementing another packed CS2 decoder for the server's test.
        js = '''
import {readFileSync} from "node:fs";
import {parseScriptFromBytes} from "./web/rs/cs2/Script.js";
import {Opcodes} from "./web/rs/cs2/Opcodes.js";
const s = parseScriptFromBytes(9078, readFileSync(0));
const pc = s.instructions.indexOf(Opcodes.SWITCH);
const gates = [...s.switches[0]].map(([row, offset]) => {
    const target = pc + offset + 1;
    if (s.instructions[target] !== Opcodes.GET_VARBIT) throw Error("unexpected gate");
    return [row, s.intOperands[target]];
});
console.log(JSON.stringify(gates));'''
        result = subprocess.run(["node", "--input-type=module", "-e", js], input=data,
                                capture_output=True, check=True)
        raw = dict(json.loads(result.stdout))
        self.assertEqual(raw, {row: d.learned_varbit for row, d in self.schematics.by_row.items()})
        self.assertEqual((len(self.schematics.by_item), len(raw)), (12, 28))
        records = {**self.facilities.facilities,
                   **{o.row_id: o for boat in self.parts.values() for options in boat.upgrades.values() for o in options}}
        for row, definition in records.items():
            self.assertEqual(definition.required_unlocks, (raw[row],) if row in raw else ())
        self.assertTrue(all(self.store.get(varbit) is not None for varbit in raw.values()))

    def test_all_read_items_consume_clicked_slot_once_and_survive_repository_roundtrip(self):
        self.session.open_modal_ifaces = []
        for schematic in self.schematics.by_item.values():
            with self.subTest(item=schematic.item_id):
                self.pack[0], self.pack[1] = (schematic.item_id, 2), (schematic.item_id, 1)
                yard._read_schematic(self.session, 1, schematic=schematic)
                self.assertEqual(self.pack[0], (schematic.item_id, 2))
                self.assertIsNone(self.pack[1])
                self.assertEqual(self.session.varps.get_varbit(schematic.learned_varbit), 1)
                yard._read_schematic(self.session, 0, schematic=schematic)
                self.assertEqual(self.pack[0], (schematic.item_id, 2))
                self.assertIn("already know", self.message.call_args.args[1])
        with TemporaryDirectory() as directory:
            repo = CharacterRepository(directory)
            repo.save(self.session.username, self.session.to_save_dict())
            restored = Player(username=self.session.username, varps=PlayerVarps(self.store))
            loader = AccountLoader(repo)
            snapshot = loader.load(restored.username)
            loader.apply_entity(restored, snapshot)
            loader.apply_varps(restored, snapshot)
            for schematic in self.schematics.by_item.values():
                self.assertEqual(restored.varps.get_varbit(schematic.learned_varbit), 1)

    def test_locked_gale_then_learned_build_preserves_wind_mote_and_awards_xp_once(self):
        hs, gale = self.select(8517)
        self.fill(gale)
        original = list(self.pack)
        self.submit(gale.dbrow_id)
        self.assertIn("read the relevant schematic", self.message.call_args.args[1])
        self.assertEqual(list(self.pack), original)
        self.queue.assert_not_called()
        self.session.varps.set_varbit(gale.required_unlocks[0], 1)
        self.submit(gale.dbrow_id)
        commit = self.queue.call_args.args[2]
        commit(self.session)
        commit(self.session)
        self.assertEqual([item for item in self.pack if item], [(31745, 1)])
        self.assertEqual(self.session.varps.get_varbit(hotspot_varbit(2, hs.index)), hs.options.index(gale.dbrow_id)+1)
        self.assertEqual(self.session.varps.get_varbit(hotspot_varbit(1, hs.index)), 0)
        self.xp.assert_called_once_with(self.session, STAT_CONSTRUCTION, 1517)
        self.zones.assert_called_once()
        yard.set_sidepanel_events.assert_called_once_with(self.session, SLOOP_TYPE, preview=True)
        yard.run_client_script.assert_any_call(self.session, 8776, self.session.username, 1, "", 1)

    def test_base_levels_and_tools_refused_without_consuming_materials(self):
        _, gale = self.select(8517)
        self.fill(gale)
        self.session.varps.set_varbit(gale.required_unlocks[0], 1)
        self.session.stats[STAT_CONSTRUCTION] = [99, xp_for_level(gale.con_req - 1)*100]
        self.submit(gale.dbrow_id)
        self.assertIn("Construction level", self.message.call_args.args[1])
        self.queue.assert_not_called()
        self.session.stats[STAT_CONSTRUCTION] = [1, xp_for_level(gale.con_req)*100]
        self.worn[3] = None
        self.submit(gale.dbrow_id)
        self.box.assert_called_once()
        self.assertEqual(self.box.call_args.args[1:3], (8794, 2347))
        self.assertFalse(self.session.open_modal_ifaces)
        self.assertTrue(self.session.ui.contains_overlay(937))
        self.queue.assert_not_called()
        self.assertTrue(self.session.ui.contains_modal(11))
        self.packet(client_encoders.resume_pause_button(11 << 16 | 4, -1))
        self.queue.call_args.args[2](self.session)
        self.assertEqual(self.session.open_modal_ifaces, [939])
        self.xp.assert_not_called()

    def test_packed_variant_limit_excludes_replaced_hotspot(self):
        # Sloop has several cannon-capable hotspots; two fitted variants block a third.
        cannon = self.facilities.facilities[8427]
        choices = [h for h in self.facilities.hotspots_for("sloop") if cannon.dbrow_id in h.options]
        self.assertGreaterEqual(len(choices), 3)
        first, second, third = choices[:3]
        vp = self.session.varps
        vp.set_varbit(hotspot_varbit(2, first.index), first.options.index(8428)+1)
        vp.set_varbit(hotspot_varbit(2, second.index), second.options.index(8429)+1)
        self.select(8427, third.index)
        self.fill(cannon)
        self.submit(8427)
        self.assertIn("maximum of 2", self.message.call_args.args[1])
        self.queue.assert_not_called()
        self.select(8427, first.index)
        self.submit(8427)
        self.queue.assert_called_once()

    def test_closed_wrong_mode_and_wrong_slot_refuse_and_cancel_pending(self):
        hs, cannon = self.select(8427)
        self.fill(cannon)
        ui_api.close_modals(self.session)
        self.submit(8427)
        yard._open_customisation(self.session, self.server)
        self.submit(8427)
        self.open_hotspot(hs.index)
        self.session._shipyard_boat_slot = 1
        self.submit(8427)
        self.queue.assert_not_called()
        self.session._shipyard_boat_slot = 2
        self.submit(8427)
        commit = self.queue.call_args.args[2]
        yard._cancel_pending_facility_build(self.session)
        commit(self.session)
        self.assertEqual(self.session.varps.get_varbit(hotspot_varbit(2, hs.index)), 0)
        self.assertEqual(self.pack[0], cannon.materials[0])
        self.zones.assert_not_called()
        self.xp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
