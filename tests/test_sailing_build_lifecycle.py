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
from api.player_output.interfaces import IfEvent, InterfaceState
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
        s.ui.open_modal(939, 161, 16)
        s.open_modal_ifaces = [939]
        s.varps.set_varbit(boat_slot_varbit(2, _SLOT_OWNED), 1)
        s.varps.set_varbit(yard.VB_CUST_BOAT_SLOT, 2)
        s.varps.set_varbit(yard.VB_CUST_TYPE, 1)
        self.server = SimpleNamespace(sailing_content=SimpleNamespace(
            facilities=self.facilities, boat_parts=self.parts, schematics=self.schematics,
            workbench=self.workbench, boats=self.boats))
        self.pack = get_inv(s, INV_INVENTORY)
        self.worn = get_inv(s, INV_WORN)
        self.worn[3], self.worn[5] = (24880, 1), (29775, 1)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "run_client_script", "_if_setevents", "set_sidepanel_events",
                     "inv_send", "_facility_build_close", "_open_customisation"):
            stack.enter_context(patch.object(yard, name))
        self.message = stack.enter_context(patch.object(yard, "mes"))
        self.queue = stack.enter_context(patch.object(yard, "queue_action"))
        self.xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
        self.zones = stack.enter_context(patch("api.sailing.boat_scene.send_we_zone_block"))
        stack.enter_context(patch("api.sailing.boat_scene.toggle_facility_collision"))
        stack.enter_context(patch("api.player_output.ui_api._send_now"))
        stack.enter_context(patch("api.player_output.output._synth_sound"))
        self.box = stack.enter_context(patch("api.player_output.dialogs.double_item_statement"))
        self.read_box = stack.enter_context(patch("api.player_output.dialogs.item_statement"))

    def select(self, row, hotspot=None):
        hs = next(h for h in self.facilities.hotspots_for("sloop")
                  if row in h.options and (hotspot is None or h.index == hotspot))
        self.session.varps.set_varbit(yard.VB_CUST_HOTSPOT_ID, hs.index)
        facility = self.facilities.facilities[row]
        return hs, facility

    def fill(self, facility):
        self.pack[:] = [None] * self.pack.size
        for index, entry in enumerate(facility.build_requirements.material_totals()):
            self.pack[index] = entry

    def submit(self, row):
        yard._handle_facility_build_trigger(self.session, row, self.server)

    def test_only_granted_build_action_reaches_shipyard(self):
        bus = EventBus()
        with patch("api.sailing.boat_lifecycle.register_selection_purpose"):
            yard.SailingShipyardScript().startup(bus, self.server)
        player = self.session
        player.logged_in = True
        player.ui.set_events(939, 17, 0, 4, IfEvent.IfScriptTrigger)
        with patch.object(yard, "_handle_facility_build_trigger") as build:
            for slot, action in ((0, 1), (5, 0), (0, 0)):
                bus.publish("if_script_trigger", 939 << 16 | 17, session=player,
                            sub=slot, crc=3442404753, args=[8434, action])
            build.assert_called_once_with(player, 8434, self.server)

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
        self.box.call_args.args[4]()
        self.queue.call_args.args[2](self.session)
        yard._open_customisation.assert_called_once()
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
        self.session.open_modal_ifaces = []
        self.submit(8427)
        self.session.open_modal_ifaces = [939]
        self.session.varps.set_varbit(yard.VB_CUST_TYPE, 0)
        self.submit(8427)
        self.session.varps.set_varbit(yard.VB_CUST_TYPE, 1)
        self.session.varps.set_varbit(yard.VB_CUST_BOAT_SLOT, 1)
        self.submit(8427)
        self.queue.assert_not_called()
        self.session.varps.set_varbit(yard.VB_CUST_BOAT_SLOT, 2)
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
