"""Synthetic slot, board and delayed-delivery regression tests."""

from contextlib import ExitStack
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.mechanics.task_slots import TaskSlot
from api.stats.stats import STAT_SAILING
from api.sailing.port_task_tables import BountyDescriptor, PortTaskDescriptor
from content.skills.sailing import sailing_tasks as tasks
from engine.game.inv import INV_INVENTORY, get_inv
from engine.events.event_bus import EventBus


class TaskLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.dock = SimpleNamespace(dbrow=30, name="Fixture dock")
        no_bounty = BountyDescriptor(None, None, None, None, None)
        self.task = PortTaskDescriptor(101, 10, "Fixture task", 0, 2, 30, 30, 30,
                                       ((700, 1),), no_bounty, reward_xp=17)
        self.other = PortTaskDescriptor(102, 11, "Other fixture", 0, 2, 30, 30, 30,
                                        ((701, 1),), no_bounty)
        self.bits, self.varps = {}, {}
        self.session = SimpleNamespace(username="Fixture", invs={}, open_modal_ifaces=[],
            player_info_state=Mock(), varps=SimpleNamespace(
                get_varbit=lambda key: self.bits.get(key, 0),
                set_varbit=self.bits.__setitem__,
                get_varp=lambda key: self.varps.get(key, 0),
                set_varp=self.varps.__setitem__))
        self.catalog = SimpleNamespace(by_id={10: self.task, 11: self.other},
                                       by_row={101: self.task, 102: self.other},
                                       rows_by_starting_port={30: (101, 102)},
                                       cargo_item_ids=frozenset({700, 701}))
        self.server = SimpleNamespace(sailing_content=SimpleNamespace(
            port_tasks=self.catalog, ledger_loc_ids=frozenset({1234, 1235}),
        ))
        self.worn = get_inv(self.session, tasks.INV_WORN)
        self.backpack = get_inv(self.session, INV_INVENTORY)
        self.fields = tasks.TASK_SLOTS[0]
        stack = self.enterContext(ExitStack())
        for name in ("_open_sub", "_close_sub", "run_client_script", "if_set_events", "mes"):
            stack.enter_context(patch("api.player_output.ui_api." + name))
        for name in ("_flush_varps", "_synth_sound"):
            stack.enter_context(patch("api.player_output.output." + name))
        stack.enter_context(patch("engine.game.inv.inv_send"))
        stack.enter_context(patch("engine.game.inv._STACKABLE", {tasks.OBJ_COINS}))
        self.queue = stack.enter_context(patch("engine.game.player_queue.queue_action"))
        self.choice = stack.enter_context(patch("api.player_output.dialogs.choice_dialog"))
        self.xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
        stack.enter_context(patch.object(tasks, "_refresh_appearance"))
        stack.enter_context(patch.object(tasks, "_obj_display_name", return_value="Fixture cargo"))
        stack.enter_context(patch.object(tasks, "_show_objectbox"))
        stack.enter_context(patch.object(tasks, "_DOCK_BY_LEDGER", {99: self.dock}))

    def slot(self, index=0):
        return TaskSlot.read(self.session.varps, tasks.TASK_SLOTS[index])

    def start(self, index=0, task_id=10, taken=0):
        fields = tasks.TASK_SLOTS[index]
        TaskSlot.reset(self.session.varps, fields, task_id)
        self.bits[fields["taken"]] = taken

    def board(self):
        tasks.open_task_board(self.session, self.dock, self.catalog)
        self.assertIn(tasks.IF_NOTICEBOARD, self.session.open_modal_ifaces)

    def select(self, dbrow=101):
        index = self.session._task_board_dbrows.index(dbrow)
        tasks._on_task_board_click(
            self.session, op=1, sub=index * tasks.TASK_BOARD_WIDGET_STRIDE, tables=self.catalog,
        )
        return self.session.pending_count_input

    def carry(self, obj=700):
        self.worn[tasks.CARGO_WORN_SLOT] = (obj, 1)
        self.bits[tasks.VB_CARRYING_CARGO] = 1

    def deliver(self):
        tasks._do_cargo_delivery(self.session, self.server, 10, self.task, 0, self.dock)

    def test_registered_noticeboard_consumes_server_catalog(self):
        bus = EventBus()
        with patch.object(tasks, "_DOCK_BY_NOTICEBOARD", {77: self.dock}):
            tasks.register_tasks(bus, self.server)
            other_server = SimpleNamespace(sailing_content=SimpleNamespace(
                port_tasks=SimpleNamespace(rows_by_starting_port={}), ledger_loc_ids=(),
            ))
            tasks.register_tasks(EventBus(), other_server)
            self.assertTrue(bus.publish("loc_op1", 77, session=self.session,
                                        dispatcher=None, info={"id": 77}))
            self.assertEqual(set(self.session._task_board_dbrows) - {0}, {101, 102})
            index = self.session._task_board_dbrows.index(101)
            key = (tasks.IF_NOTICEBOARD << 16) | tasks.COMP_NOTICEBOARD_LIST[1]
            self.assertTrue(bus.publish("if_button", key, session=self.session,
                                        op=1, sub=index * tasks.TASK_BOARD_WIDGET_STRIDE))
            self.session.pending_count_input(1)
            self.assertEqual(self.slot().task_id, 10)

    def test_missing_or_bounty_cargo_cannot_enter_courier_path(self):
        for task in (
            PortTaskDescriptor(103, 12, "Missing cargo", 0, 1, 30, None, 30,
                               (), BountyDescriptor(None, None, None, None, None)),
            PortTaskDescriptor(104, 13, "Bounty", 1, 1, 30, 30, 30,
                               (), BountyDescriptor(1, 2, 700, 1, 1)),
        ):
            self.catalog.by_id[task.task_id] = task
            self.start(task_id=task.task_id)
            self.assertIsNone(tasks._active_task_for_dock(self.session, 30, "cargo", tables=self.catalog))
            tasks._do_cargo_pickup(self.session, self.server, task.task_id, task, 0)
            self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
            self.assertEqual(self.slot().taken, 0)
        self.queue.assert_not_called()

    def test_board_switch_close_and_popup_replacement_invalidate_callbacks(self):
        self.board()
        old = self.select()
        replacement = self.select(102)
        old(1)
        self.assertEqual(self.slot().task_id, 0)
        tasks._forget_task_board(self.session)
        self.assertIsNone(self.session.pending_count_input)
        replacement(1)
        self.assertEqual(self.slot().task_id, 0)
        self.board()
        current = self.select()
        self.session.open_modal_ifaces = []
        current(1)
        self.assertEqual(self.slot().task_id, 0)

    def test_accept_resets_all_stale_progress_and_is_consume_once(self):
        for field in ("taken", "delivered", "count"):
            self.bits[self.fields[field]] = 1
        self.board()
        accept = self.select()
        accept(1)
        accept(1)
        self.assertEqual(self.slot(), TaskSlot(10, 0, 0, 0))
        self.assertEqual(self.slot(1).task_id, 0)

    def test_cancel_cannot_clear_a_reallocated_slot(self):
        self.start()
        self.board()
        self.select()(1)
        cancel = self.choice.call_args.args[3]
        self.start(task_id=11, taken=1)
        cancel(1)
        self.assertEqual(self.slot(), TaskSlot(11, 1, 0, 0))
        self.assertEqual(self.session.open_modal_ifaces, [])

    def test_cancel_clears_all_progress(self):
        self.start(taken=1)
        self.bits[self.fields["count"]] = 6
        self.board()
        self.select()(1)
        self.choice.call_args.args[3](1)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))

    def test_pickup_does_not_overwrite_equipment(self):
        self.start()
        self.worn[tasks.CARGO_WORN_SLOT] = (800, 1)
        tasks._do_cargo_pickup(self.session, self.server, 10, self.task, 0)
        self.assertEqual(self.slot(), TaskSlot(10, 0, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (800, 1))
        self.queue.assert_not_called()

    def test_ledger_selects_matching_cargo_not_first_task_at_dock(self):
        self.start(taken=1)
        self.start(index=1, task_id=11, taken=1)
        self.carry(701)
        with patch.object(tasks, "_do_cargo_delivery") as delivery:
            tasks._on_ledger_click(self.session, None, {"id": 99}, self.server)
        delivery.assert_called_once_with(self.session, self.server, 11, self.other, 1, self.dock)

    def test_delivery_is_single_commit_and_clears_progress(self):
        self.start(taken=1)
        self.carry()
        self.bits[self.fields["count"]] = 3
        self.deliver()
        self.deliver()
        self.queue.assert_called_once()
        commit = self.queue.call_args.args[2]
        commit(self.session)
        commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
        self.assertEqual(self.backpack[0], (tasks.OBJ_COINS, 200))
        self.assertEqual(self.varps[tasks.VP_TASKS_COMPLETED], 1)
        self.xp.assert_called_once_with(self.session, STAT_SAILING, 17)

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_consumes_packed_identity_and_joined_reward_in_live_delivery(self):
        from api.cache.cache_store import CacheStore
        from api.cache.db_repository import DbRepository
        from api.sailing.port_task_tables import load_sailing_port_task_tables

        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        try:
            catalog = load_sailing_port_task_tables(DbRepository(cache))
        finally:
            cache.close()
        task = catalog.by_row[8667]  # prior XP registry omitted this task
        dock = SimpleNamespace(dbrow=task.ending_port)
        self.start(task_id=task.task_id, taken=1)
        self.carry(task.cargo_item_id)
        self.server.sailing_content.port_tasks = catalog
        with patch.object(tasks, "_DOCK_BY_LEDGER", {99: dock}):
            tasks._on_ledger_click(self.session, None, {"id": 99}, self.server)
            commit = self.queue.call_args.args[2]
            commit(self.session)
            commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.xp.assert_called_once_with(self.session, STAT_SAILING, 158)

    def test_wrong_cargo_and_stale_delivery_do_not_grant_rewards(self):
        self.start(taken=1)
        self.carry(701)
        self.deliver()
        self.queue.assert_not_called()
        self.carry()
        self.deliver()
        commit = self.queue.call_args.args[2]
        self.start(task_id=11, taken=1)
        commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(11, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.assertTrue(self.backpack.is_empty())
        self.xp.assert_not_called()

    def test_interrupted_delivery_can_retry_from_saved_progress(self):
        self.start(taken=1)
        self.bits[self.fields["delivered"]] = 1
        self.carry()
        self.deliver()
        self.queue.call_args.args[2](self.session)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertEqual(self.backpack[0], (tasks.OBJ_COINS, 200))

    def test_delivery_revalidates_carried_item_at_commit(self):
        self.start(taken=1)
        self.carry()
        self.deliver()
        commit = self.queue.call_args.args[2]
        self.carry(701)
        commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (701, 1))
        self.assertTrue(self.backpack.is_empty())
        self.xp.assert_not_called()

    def test_reward_space_revalidated_before_delivery_commit(self):
        self.start(taken=1)
        self.carry()
        self.deliver()
        commit = self.queue.call_args.args[2]
        for i in range(self.backpack.size):
            self.backpack[i] = (800, 1)
        commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.xp.assert_not_called()
        self.queue.reset_mock()
        self.deliver()
        self.queue.assert_not_called()


if __name__ == "__main__":
    unittest.main()
