"""Packed metadata checks; no supplemental gameplay data is synthesized."""
import os
from collections import Counter
from pathlib import Path
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.cache.cache_store import ArchiveIndex, CacheStore
from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.sailing.charting_tables import ChartInteraction, ChartType, load_sailing_charting_tables, load_spyglass_views
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.events.event_bus import EventBus
from content.skills.sailing.sailing_charting_defs import CHART_INTERACTIONS
from content.skills.sailing import sailing_spyglass
from content.skills.sailing import sailing_charting as charting
from tests.test_sailing_progress_tables import fixture_db, build_row


class ChartingValidationTests(unittest.TestCase):
    def fixture(self):
        cols = {
            154: {0:(0,), 1:(36,), 2:(74,), 3:(74,), 4:(1,), 5:(118,), 6:(74,), 7:(74,)},
            **{table:{0:(74,)} for table in range(155, 161)},
            161: {0:(36,), 2:(13,), 3:(0,)},
            200: {0:(0,), 1:(36,)},
            201: {0:(0,), 1:(0,), 2:(36,), 3:(0,), 4:(74,), 5:(0,), 6:(0,), 7:(22,)},
            194: {},
        }
        schemas = {table:{index:DbColumn(types) for index, types in fields.items()}
                   for table, fields in cols.items()}
        schemas[154][4] = DbColumn((1,), ((0,),))
        schemas[201][6] = DbColumn((0,), ((1,),))
        def row(id, table, values):
            return build_row(id, table, schemas[table],
                             {key:((value,),) for key, value in values.items()})
        rows = {
            154: (row(10, 154, {0:2, 1:"Example", 2:20, 5:155}),),
            155: (row(11, 155, {0:10}),),
            201: (row(20, 201, {0:0, 2:"Example region", 3:0, 4:21, 5:1}),
                  row(21, 201, {0:1, 1:0, 2:"Example parent", 3:1, 5:1})),
        }
        return fixture_db(schemas, rows)

    def test_defaults_and_omissions_remain_distinct(self):
        data = load_sailing_charting_tables(self.fixture())
        task = data.by_id[2]
        self.assertEqual((task.row_id, task.type_row), (10, 11))
        self.assertFalse(task.repeat_xp)
        self.assertIsNone(task.hazard_row)
        self.assertIsNone(task.secondary_sea_row)
        self.assertEqual(data.core.field(10, 4).source, "default")
        self.assertEqual(data.core.field(10, 6).source, "absent")

    def test_completion_uses_reader_metadata_and_preserves_word_bits(self):
        tables = load_sailing_charting_tables(
            self.fixture(), interactions={2: ChartInteraction(1, None, (100, 200), None, 1)},
        )
        # A neighboring sea bit is already set. Completing the fixture
        # must not overwrite it or replay the bonus on a second click.
        bits = {}
        words = {5016: 2, 5028: 4, 5029: 4}
        session = SimpleNamespace(
            username="Fixture", stats={charting.STAT_SAILING: (10, 10)},
            varps=SimpleNamespace(get_varbit=lambda key: bits.get(key, 0),
                                  set_varbit=bits.__setitem__,
                                  get_varp=lambda key: words.get(key, 0),
                                  set_varp=words.__setitem__),
            player_info_state=Mock(),
        )
        with ExitStack() as stack:
            mes = stack.enter_context(patch("api.player_output.ui_api.mes"))
            script = stack.enter_context(patch("api.player_output.ui_api.run_client_script"))
            stack.enter_context(patch("api.player_output.ui_api._open_sub"))
            for name in ("_flush_varps", "_synth_sound", "_send"):
                stack.enter_context(patch("api.player_output.output." + name))
            xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
            charting._complete_chart_task(session, 2, tables=tables)
            self.assertEqual(bits, {})
            self.assertEqual(words, {5016: 6, 5028: 5, 5029: 5})
            self.assertTrue(any("Example region" in call.args[1] and "1/1" in call.args[1]
                                for call in mes.call_args_list))
            self.assertTrue(any("Example" in call.args for call in script.call_args_list))
            self.assertEqual(xp.call_count, 2)
            charting._complete_chart_task(session, 2, tables=tables)
            self.assertEqual(xp.call_count, 2)

    def test_missing_and_duplicate_typed_links_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = ()
        with self.assertRaisesRegex(ValueError, "missing or mismatched typed row"):
            load_sailing_charting_tables(db)
        db = self.fixture()
        db._rows_by_table[156] = (DbRow(12, 156, {0:DbColumn((74,), ((10,),))}),)
        with self.assertRaisesRegex(ValueError, "duplicate typed link"):
            load_sailing_charting_tables(db)

    def test_runtime_interaction_join_requires_exact_keys_and_one_target(self):
        with self.assertRaisesRegex(ValueError, "do not match"):
            load_sailing_charting_tables(self.fixture(), interactions={})
        with self.assertRaisesRegex(ValueError, "exactly one interaction target"):
            load_sailing_charting_tables(
                self.fixture(), interactions={2: ChartInteraction(1, 2, (1, 2), None, 1)},
            )
        tables = load_sailing_charting_tables(
            self.fixture(), interactions={2: ChartInteraction(1, None, (1, 2), None, 10)},
        )
        self.assertEqual(tables.charts_by_loc, {1: (2,)})
        self.assertEqual(tables.charts_by_npc, {})
        self.assertEqual(tables.by_id[2].type_table, ChartType.GENERIC)
        self.assertEqual(tables.by_id[2].interaction.required_level, 10)

    def test_spyglass_join_rejects_view_for_non_spyglass(self):
        with self.assertRaisesRegex(ValueError, "spyglass IDs do not match"):
            load_sailing_charting_tables(self.fixture(), spyglass_views={2: load_spyglass_views()[2]})

    def test_wrong_table_reference_rejected(self):
        db = self.fixture()
        db._rows_by_table[155] = (DbRow(11, 155, {0:DbColumn((74,), ((20,),))}),)
        with self.assertRaisesRegex(ValueError, "missing table 154 row 20"):
            load_sailing_charting_tables(db)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedChartingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.data = load_sailing_charting_tables(DbRepository(cache), interactions=CHART_INTERACTIONS,
                                                  spyglass_views=load_spyglass_views())
        cls.varbit_store = VarbitStore(cache)
        cls.config_index = ArchiveIndex.parse(cache, 2)
        root = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        cls.symbols = {}
        for name in ("dbrow", "varbit"):
            cls.symbols[name] = dict((int(k), v) for k, v, *_ in
                                    (line.split("\t") for line in
                                     (root / "symbols" / (name + ".sym")).read_text().splitlines()))
        cls.varbits = {}
        for line in (root / "config/dump.varbit").read_text().splitlines():
            if line.startswith("["):
                fields = cls.varbits.setdefault(line[1:-1], {})
            elif "=" in line:
                k, v = line.split("=", 1)
                fields[k] = v

    def test_packed_metadata_counts_and_links(self):
        data = self.data
        self.assertEqual(set(data.by_id), set(range(358)))
        self.assertEqual({t:len(ids) for t, ids in data.charts_by_type.items()},
                         {155:94, 156:57, 157:54, 158:65, 159:31, 160:57})
        self.assertEqual(Counter(s.kind for s in data.seas_by_id.values()), {0:70, 1:6, 2:4, 3:1})
        self.assertEqual(len(data.hazards.integer_index(0)), 11)
        self.assertEqual(len(data.tools_by_slot), 5)
        self.assertEqual(sum(t.repeat_xp for t in data.by_id.values()), 54)
        self.assertEqual(sum(t.secondary_sea_row is not None for t in data.by_id.values()), 33)
        self.assertEqual(sum(t.hazard_row is not None for t in data.by_id.values()), 96)
        self.assertEqual(sum(t.required_dock_row is not None for t in data.by_id.values()), 6)
        self.assertEqual(set(data.hazards.schema), {0, 1})
        self.assertTrue(all(set(table.schema) == {0} for table in data.types.values()))
        self.assertNotIn(8, data.seas.schema)  # rapid-presence field is not shipped

    def test_existing_saved_bits_and_type_and_packed_sea_membership(self):
        data = self.data
        for uid, chart in data.by_id.items():
            with self.subTest(uid=uid):
                old_varbit = 18574 + uid
                bit = self.varbits[self.symbols["varbit"][old_varbit]]
                self.assertEqual(bit["basevar"], f"sailing_charting_completion_{uid >> 5}")
                self.assertEqual((int(bit["startbit"]), int(bit["endbit"])), (uid & 31, uid & 31))
                word, mask = chart.completion_flag
                self.assertEqual(self.varbit_store.get(old_varbit), (word, uid & 31, uid & 31))
                self.assertEqual(mask, 1 << (uid & 31))
                self.assertEqual(chart.interaction, CHART_INTERACTIONS[uid])
                self.assertIn(uid, data.charts_by_sea[chart.sea_row])
        self.assertEqual(sum(map(len, data.charts_by_sea.values())), len(data.by_id))
        # Verify both completion words against the decoded varbits for
        # every sea/group/ocean, not a legacy human-maintained ID list.
        by_word_bit = {(bit.get("basevar"), bit.get("startbit"), bit.get("endbit"))
                       for bit in self.varbits.values()}
        for sea in data.seas_by_id.values():
            uid = sea.unique_id
            for ever in (False, True):
                word, mask = charting._sea_completion_flag(uid, ever=ever)
                expected = 5028 + 2 * (uid >> 5) + int(ever)
                self.assertEqual((word, mask), (expected, 1 << (uid & 31)))
                field = "ever_complete" if ever else "completion"
                self.assertIn((f"sailing_charting_sea_{field}_{uid >> 5}",
                               str(uid & 31), str(uid & 31)), by_word_bit)

    def test_packed_word_writes_are_equivalent_to_saved_varbits(self):
        # Includes the signed bit 31 and transitions between varp words.
        for uid in (0, 31, 32, 63, 64, 351, 352, 357):
            with self.subTest(uid=uid):
                chart = self.data.by_id[uid]
                word, mask = chart.completion_flag
                before = 0xAAAAAAAA & ~mask
                old = PlayerVarps(self.varbit_store)
                new = PlayerVarps(self.varbit_store)
                for varps in (old, new):
                    varps.set_varp(word, before)
                    varps.flush_changed()
                self.assertFalse(chart.is_charted(new))
                old.set_varbit(18574 + uid, 1)
                chart.mark_charted(new)
                self.assertTrue(chart.is_charted(new))
                self.assertEqual(old.varps, new.varps)
                self.assertEqual(old.flush_changed(), new.flush_changed())
                chart.mark_charted(new)
                self.assertEqual(new.flush_changed(), [])

    def test_runtime_indexes_and_spyglass_use_the_packed_catalog(self):
        tables = self.data
        self.assertEqual(sum(map(len, tables.charts_by_loc.values())), 270)
        self.assertEqual(sum(map(len, tables.charts_by_npc.values())), 88)
        for index in (tables.charts_by_loc, tables.charts_by_npc):
            self.assertTrue(all(ids == tuple(sorted(ids)) for ids in index.values()))
        chart = tables.by_id[2]
        session = SimpleNamespace(
            worldentity_ride=(9, *chart.interaction.location, 0),
            varps=PlayerVarps(self.varbit_store),
        )
        uid, selected = sailing_spyglass._find_nearby_spyglass_task(session, tables)
        self.assertEqual(uid, 2)
        self.assertIs(selected, chart)
        chart.mark_charted(session.varps)
        self.assertNotEqual(sailing_spyglass._find_nearby_spyglass_task(session, tables)[0], 2)
        # A distinct per-interaction level must not be silently replaced
        # by the packed sea's recommended level.
        chart = tables.by_id[6]
        self.assertEqual(chart.interaction.required_level, 1)
        self.assertEqual(tables.seas_by_row[chart.sea_row].required_level, 5)

    def test_spyglass_views_join_every_packed_spyglass_and_no_other_chart(self):
        views = load_spyglass_views()
        self.assertEqual(len(views), 57)
        self.assertEqual(set(views), set(self.data.charts_by_type[ChartType.SPYGLASS]))
        for uid, chart in self.data.by_id.items():
            self.assertEqual(chart.view, views.get(uid))
        # Confirm exact captured first camera and independently timed views.
        shot = self.data.by_id[2].view.shots[0]
        self.assertEqual((shot.tick, shot.kind, shot.x, shot.z, shot.height, shot.rate, shot.rate2),
                         (0, "moveto", 3105, 3178, 2000, 232, 100))
        self.assertEqual(self.data.by_id[111].view.fade_out, 56)
        self.assertEqual(self.data.by_id[357].view.fade_out, 10)
        # The capture for 285 omits the initial look-at; do not synthesize it.
        self.assertEqual([s.kind for s in self.data.by_id[285].view.shots if s.tick == 0],
                         ["moveto"])

    def test_startup_registration_uses_joined_interactions(self):
        bus = EventBus()
        noticeboard = Mock()
        bus.subscribe_keyed("loc_op1", 60287, noticeboard)
        loc_world = Mock()
        server = SimpleNamespace(sailing_content=SimpleNamespace(charting=self.data), loc_world=loc_world)
        charting.register_charting(bus, server)
        self.assertFalse(bus.keyed.contains("loc_op1", 59281))  # spyglass item owns this
        for loc, ids in self.data.charts_by_loc.items():
            if any(self.data.by_id[uid].type_table != ChartType.SPYGLASS for uid in ids):
                self.assertTrue(bus.keyed.contains("loc_op1", loc))
        for npc in self.data.charts_by_npc:
            self.assertTrue(bus.keyed.contains("npc_op1", npc))
        self.assertTrue(bus.publish("loc_op1", 60287))
        noticeboard.assert_called_once()
        self.assertEqual(loc_world.loc_add.call_count, 175)
        self.assertEqual(Counter(call.args[3] for call in loc_world.loc_add.call_args_list),
                         {59281: 56, 59282: 54, 59283: 65})
        self.assertFalse(self.data.by_id[231].interaction.marker)
        self.assertTrue(all(call.args[2] == 0 and call.args[4:] == (10, 0)
                            for call in loc_world.loc_add.call_args_list))

    def test_tool_item_refs(self):
        items = set(self.config_index.group_file_ids[10])
        self.assertEqual({slot: tool.items for slot, tool in self.data.tools_by_slot.items()},
                         {0: (31986,), 1: (31803,), 2: (31805,),
                          3: (31807,), 4: (7534, 7535)})
        for slot, tool in self.data.tools_by_slot.items():
            self.assertEqual(tool.slot, slot)
            self.assertEqual(tool.name, self.data.tools.scalar(tool.row_id, 0))
            self.assertTrue(set(tool.items) <= items)

    def test_tool_actions_use_catalog_ids(self):
        from dataclasses import replace
        from content.skills.sailing import sailing_cargo_hold as hold
        from engine.game.inv import get_inv, INV_INVENTORY
        # A distinct fixture item proves registration and grant use the
        # catalog rather than a second inline slot->item table.
        tools = dict(self.data.tools_by_slot)
        tools[1] = replace(tools[1], items=(1234,))
        tables = replace(self.data, tools_by_slot=tools)
        server = SimpleNamespace(sailing_content=SimpleNamespace(charting=tables), obj_types={})
        bus = EventBus()
        sailing_spyglass.register_spyglass(bus, server)
        self.assertTrue(bus.keyed.contains("held_op1", 1234))
        self.assertFalse(bus.keyed.contains("held_op1", 31803))
        session = SimpleNamespace(username="Fixture", invs={})
        inv = get_inv(session, INV_INVENTORY)
        with patch.multiple(hold, mes=Mock(), inv_send=Mock(),
                            _refresh_side_whitelist=Mock(), _synth_sound=Mock()), \
                patch("engine.game.inv._STACKABLE", set()):
            hold._on_tool_op(session, server, sub=1)
            self.assertEqual(inv[0], (1234, 1))
            hold._on_tool_op(session, server, sub=4)
            self.assertEqual((inv[1], inv[2]), ((7534, 1), (7535, 1)))
            # Unfinished duck/crowbar reclaim is not silently enabled.
            hold._on_tool_op(session, server, sub=2)
            self.assertIsNone(inv[3])
            for i in range(3, inv.size - 1):
                inv[i] = (995, 1)
            hold._on_tool_op(session, server, sub=4)
            self.assertIsNone(inv[inv.size - 1])
