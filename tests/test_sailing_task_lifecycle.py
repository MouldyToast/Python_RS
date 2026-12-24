from contextlib import ExitStack
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_repository import CharacterRepository
from api.account.saver.account_saving_service import AccountSavingService
from api.account.loader.account_loader import AccountLoader
from api.mechanics.task_slots import TaskSlot
from api.player.player import Player
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState, pack_combined
from api.player_output.ui_api import close_modals, if_open_main_modal
from api.sailing.cargo import INV_CARGO_HOLD
from api.stats.stats import STAT_SAILING
from api.sailing.port_task_tables import BountyDescriptor, PortTaskDescriptor, PortTaskRewards
from content.skills.sailing import sailing_tasks as tasks
from engine.game.inv import INV_INVENTORY, get_inv
from engine.events.event_bus import EventBus
from engine.game.player_queue import delay, process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from tests.bank_fixture import BankPacketTestCase


class TaskLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.bus = EventBus()
        dialogs.register_dialog_packets(self.bus, PacketHandlerRegistry())
        self.dock = SimpleNamespace(dbrow=30, name="Fixture dock")
        no_bounty = BountyDescriptor(None, None, None, None, None)
        self.task = PortTaskDescriptor(101, 10, "Fixture task", 0, 2, 30, 30, 30,
                                       ((700, 1),), no_bounty, reward_xp=17)
        self.other = PortTaskDescriptor(102, 11, "Other fixture", 0, 2, 30, 30, 30,
                                        ((701, 1),), no_bounty)
        self.bits, self.varps = {}, {}
        self.session = SimpleNamespace(username="Fixture", invs={}, ui=InterfaceState(), open_modal_ifaces=[],
            pending_input=None,
            player_info_state=Mock(combat_level=3), varps=SimpleNamespace(
                get_varbit=lambda key: self.bits.get(key, 0),
                set_varbit=self.bits.__setitem__,
                get_varp=lambda key: self.varps.get(key, 0),
                set_varp=self.varps.__setitem__))
        self.catalog = SimpleNamespace(by_id={10: self.task, 11: self.other},
                                       by_row={101: self.task, 102: self.other},
                                       rows_by_starting_port={30: (101, 102)},
                                       cargo_item_ids=frozenset({700, 701}))
        self.reward_catalog = PortTaskRewards((34377, 34379, 34381, 34383, 34385), {}, {},
                                               {34377: 1}, 995, 32090)
        self.server = SimpleNamespace(loc_world=SimpleNamespace(loc_types={
            1234: {"ops": {1: "Take-cargo", 2: "Take-last-cargo", 3: "Take-any-cargo"}},
            1235: {"ops": {1: "Deposit-cargo"}},
        }), sailing_content=SimpleNamespace(
            port_tasks=self.catalog, port_task_rewards=self.reward_catalog, ledger_loc_ids=frozenset({1234, 1235}), docks={30: self.dock},
        ))
        self.worn = get_inv(self.session, tasks.INV_WORN)
        self.backpack = get_inv(self.session, INV_INVENTORY)
        self.fields = tasks.TASK_SLOTS[0]
        stack = self.enterContext(ExitStack())
        for name in ("_send_now", "mes"):
            stack.enter_context(patch("api.player_output.ui_api." + name))
        for name in ("_flush_varps", "_synth_sound"):
            stack.enter_context(patch("api.player_output.output." + name))
        stack.enter_context(patch("engine.game.inv.inv_send"))
        stack.enter_context(patch("engine.game.inv._STACKABLE", {995, *self.reward_catalog.coin_bags}))
        stack.enter_context(patch.object(tasks.random, "random", return_value=0.9))
        self.queue = stack.enter_context(patch("engine.game.player_queue.queue_action"))
        self.real_choice = dialogs.choice_dialog
        self.choice = stack.enter_context(patch("api.player_output.dialogs.choice_dialog"))
        self.pet = stack.enter_context(patch("content.pets.pet.try_skilling_pet"))
        self.xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
        stack.enter_context(patch.object(tasks, "_refresh_appearance"))
        stack.enter_context(patch.object(tasks, "active_cargo_capacity", return_value=20))
        stack.enter_context(patch.object(tasks, "_obj_display_name", return_value="Fixture cargo"))
        stack.enter_context(patch.object(tasks, "item_statement"))
        stack.enter_context(patch.object(tasks, "_DOCK_BY_LEDGER", {99: self.dock}))

    def slot(self, index=0):
        return TaskSlot.read(self.session.varps, tasks.TASK_SLOTS[index])

    def start(self, index=0, task_id=10, taken=0, delivered=0):
        fields = tasks.TASK_SLOTS[index]
        TaskSlot.reset(self.session.varps, fields, task_id)
        self.bits[fields["taken"]] = taken
        self.bits[fields["delivered"]] = delivered

    def board(self):
        tasks.open_task_board(self.session, self.dock, self.catalog)
        self.assertIn(tasks.IF_NOTICEBOARD, self.session.open_modal_ifaces)

    def select(self, dbrow=101):
        index = self.session.main_modal_data.rows.index(dbrow)
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        bus.publish("if_button", pack_combined(*tasks.COMP_NOTICEBOARD_LIST), session=self.session,
                    op=1, sub=index * tasks.TASK_BOARD_WIDGET_STRIDE)
        return self.session.pending_input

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
            self.assertEqual(set(self.session.main_modal_data.rows) - {0}, {101, 102})
            index = self.session.main_modal_data.rows.index(101)
            key = (tasks.IF_NOTICEBOARD << 16) | tasks.COMP_NOTICEBOARD_LIST[1]
            for op, sub in ((2, 0), (1, 1), (1, 5), (1, 48)):
                with self.subTest(op=op, sub=sub):
                    bus.publish("if_button", key, session=self.session, op=op, sub=sub)
                    self.assertIsNone(self.session.pending_input)
            delay(self.session, 2)
            bus.publish("if_button", key, session=self.session,
                        op=1, sub=index * tasks.TASK_BOARD_WIDGET_STRIDE)
            self.assertIsNone(self.session.pending_input)
            process_queues(self.session)
            process_queues(self.session)
            self.assertTrue(bus.publish("if_button", key, session=self.session,
                                        op=1, sub=index * tasks.TASK_BOARD_WIDGET_STRIDE))
            self.session.pending_input(1)
            self.assertEqual(self.slot().task_id, 10)

    def test_replacement_releases_displayed_rows_and_popup(self):
        self.board()
        reply = self.select()
        if_open_main_modal(self.session, 212)
        self.assertIsNone(self.session.main_modal_data)
        self.assertIsNone(self.session.pending_input)
        self.assertFalse(self.session.ui.contains_overlay(tasks.IF_TASK_INFO))
        reply(1)
        self.assertEqual(self.slot().task_id, 0)
        self.assertEqual(self.session.open_modal_ifaces, [212])

    def test_replacing_dock_invalidates_old_popup(self):
        self.board()
        old = self.select()
        other = SimpleNamespace(dbrow=31)
        self.catalog.rows_by_starting_port[31] = (102,)
        self.catalog.by_id[11] = self.catalog.by_row[102] = replace(self.other, starting_port=31)
        tasks.open_task_board(self.session, other, self.catalog)
        current = self.select(102)
        old(1)
        self.assertIs(self.session.pending_input, current)
        current(1)
        self.assertEqual(self.slot().task_id, 11)
        self.assertIs(self.session.main_modal_data.dock, other)

    def test_revoked_rows_cannot_be_selected_accepted_or_cancelled(self):
        self.board()
        reply = self.select()
        with patch.dict(self.catalog.rows_by_starting_port, {30: (102,)}):
            reply(1)
            self.assertEqual(self.slot().task_id, 0)
            self.assertIsNone(self.select())
        self.session.ui.clear_events(tasks.IF_NOTICEBOARD)
        self.assertIsNone(self.select())
        self.start(taken=1)
        self.carry()
        self.board()
        self.select()(1)
        del self.catalog.by_row[101]
        self.choice.call_args.args[3](2)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.assertFalse(self.session.varps.get_varbit(tasks.refs.varbits.sailing_port_task_cancel_warning_disabled))

    def test_accept_cannot_turn_into_cancel_while_popup_is_open(self):
        self.board()
        accept = self.select()
        self.start()
        accept(1)
        self.choice.assert_not_called()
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
            self.assertEqual(list(tasks._tasks_for_dock(self.session, 30, "cargo", tables=self.catalog)), [])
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
        close_modals(self.session)
        self.assertIsNone(self.session.pending_input)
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

    def test_reopening_board_discards_cancel_prompt_and_late_answer(self):
        self.session.varps.flush_changed = lambda: ()
        self.session.packet_writer = Mock()
        self.session.writer = Mock()
        self.start()
        self.board()
        self.choice.side_effect = self.real_choice
        self.select()(1)
        self.assertTrue(self.session.ui.contains_modal(219))
        self.board()
        self.assertFalse(self.session.ui.contains_modal(219))
        close_modals(self.session)
        dialogs.handle_resume_pausebutton(self.bus, self.session, (219, 1, 1), {})
        self.assertEqual(self.slot().task_id, 10)
        self.assertFalse(self.session.open_modal_ifaces)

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
            tasks._on_ledger_click(self.session, None, {"id": 99}, self.server, operation="Deposit-cargo")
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
        self.assertEqual(self.backpack[0], (34377, 1))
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
            tasks._on_ledger_click(self.session, None, {"id": 99}, self.server, operation="Deposit-cargo")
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
        self.pet.assert_not_called()

    def test_interrupted_delivery_can_retry_from_saved_progress(self):
        self.start(taken=1)
        self.carry()
        self.deliver()
        old = self.queue.call_args.args[2]
        from content.skills.sailing.sailing_gangplank import SailingPersistence

        SailingPersistence().save(self.session)
        old(self.session)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.assertEqual(self.bits[tasks.VB_BUSY], 0)
        self.xp.assert_not_called()
        self.pet.assert_not_called()
        self.deliver()
        self.queue.call_args.args[2](self.session)
        self.pet.assert_called_once_with(self.session, self.server, STAT_SAILING, "port_task")
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertEqual(self.backpack[0], (34377, 1))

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

    def test_full_backpack_at_delivery_commit_queues_reward_exactly_once(self):
        self.start(taken=1)
        self.carry()
        self.deliver()
        commit = self.queue.call_args.args[2]
        for i in range(self.backpack.size):
            self.backpack[i] = (800, 1)
        commit(self.session)
        commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
        self.assertEqual(tasks._reward_state(self.session).unclaimed, [34377])
        self.xp.assert_called_once_with(self.session, STAT_SAILING, 17)
        self.assertEqual(self.varps[tasks.VP_TASKS_COMPLETED], 1)

    def test_collect_stow_and_deliver_three_crates_through_the_registered_ledger(self):
        self.task = replace(self.task, cargo=((700, 3),), ending_port=31)
        self.catalog.by_id[10] = self.task
        destination = SimpleNamespace(dbrow=31, name="Destination")
        self.start()
        self.start(index=1, task_id=11, taken=1)
        with patch.dict(tasks._DOCK_BY_LEDGER, {100: destination}), patch.object(tasks, "active_cargo_capacity", return_value=20):
            bus = EventBus()
            tasks.register_tasks(bus, self.server)

            def ledger(parent):
                self.assertTrue(bus.publish("loc_op1", 1234 if parent == 99 else 1235,
                                            session=self.session, dispatcher=None,
                                            info={"id": 1234 if parent == 99 else 1235, "base_id": parent}))

            cargo = get_inv(self.session, INV_CARGO_HOLD[1])
            for taken in range(1, 4):
                ledger(99)
                self.assertEqual(self.slot(), TaskSlot(10, taken, 0, 0))
                self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 1)
                self.queue.call_args.args[2](self.session)
                tasks.item_statement.call_args.kwargs["on_close"](self.session)
                if taken < 3:
                    tasks.deposit_carried_cargo(self.session, self.server)
                    self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 0)
            for i in range(self.backpack.size):
                self.backpack[i] = (800, 1)
            for delivered in (1, 2):
                ledger(100)
                commit = self.queue.call_args.args[2]
                commit(self.session)
                commit(self.session)
                self.assertEqual(self.slot(), TaskSlot(10, 3, delivered, 0))
                self.assertEqual(self.slot(1), TaskSlot(11, 1, 0, 0))
                self.assertNotIn(tasks.VP_TASKS_COMPLETED, self.varps)
                self.assertFalse(self.bits.get(tasks.VB_TASKS_COMPLETED_TODAY))
                self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
                self.assertEqual(self.bits[tasks.VB_CARRYING_CARGO], 0)
                self.assertIn("more crate", tasks.item_statement.call_args.args[2])
                self.xp.assert_not_called()
                tasks.item_statement.call_args.kwargs["on_close"](self.session)
                self.queue.reset_mock()
                ledger(99)
                self.queue.assert_not_called()
                tasks.withdraw_cargo_to_worn(self.session, self.server, delivered - 1, 700)

            self.assertTrue(cargo.is_empty())
            self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 1)
            # Final completion now proceeds even when the pack is full.
            ledger(100)
            commit = self.queue.call_args.args[2]
            commit(self.session)
            commit(self.session)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertEqual(self.slot(1), TaskSlot(11, 1, 0, 0))
        self.assertEqual(self.varps[tasks.VP_TASKS_COMPLETED], 1)
        self.assertEqual(self.bits[tasks.VB_TASKS_COMPLETED_TODAY], 1)
        self.assertEqual(self.backpack[0], (800, 1))
        self.assertEqual(tasks._reward_state(self.session).unclaimed, [34377])
        self.xp.assert_called_once_with(self.session, STAT_SAILING, 17)

    def test_take_cargo_choice_revalidates_task_and_position(self):
        self.start()
        self.start(index=1, task_id=11)
        self.session.cur_x = 50
        tasks._on_ledger_click(self.session, None, {"id": 99}, self.server, operation="Take-cargo")
        choose = self.choice.call_args.args[3]
        self.session.cur_x = 51
        choose(2)
        self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
        tasks._on_ledger_click(self.session, None, {"id": 99}, self.server, operation="Take-cargo")
        self.choice.call_args.args[3](2)
        self.assertEqual(self.slot(), TaskSlot(10, 0, 0, 0))
        self.assertEqual(self.slot(1), TaskSlot(11, 1, 0, 0))
        self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 2)
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (701, 1))

    def test_last_and_any_pickup_follow_collectable_slots_and_leave_history_after_stowing(self):
        self.catalog.by_id[11] = replace(self.other, cargo=((701, 3),))
        self.start()
        self.start(index=1, task_id=11)
        bus = EventBus()
        tasks.register_tasks(bus, self.server)

        def ledger(op):
            self.assertTrue(bus.publish(f"loc_op{op}", 1234, session=self.session,
                                        dispatcher=None, info={"id": 1234, "base_id": 99}))

        def stow():
            self.queue.call_args.args[2](self.session)
            tasks.item_statement.call_args.kwargs["on_close"](self.session)
            tasks.deposit_carried_cargo(self.session, self.server)

        ledger(2)  # no previous pickup -> regular menu
        self.choice.call_args.args[3](2)
        self.assertEqual(self.slot(1).taken, 1)
        stow()
        self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 0)
        self.choice.reset_mock()
        ledger(2)
        self.assertEqual(self.slot(1).taken, 2)
        self.assertEqual(self.slot().taken, 0)
        self.choice.assert_not_called()
        stow()
        with patch.object(tasks.random, "choice", side_effect=lambda options: options[-1]) as pick:
            ledger(3)
        pick.assert_called_once()
        self.assertEqual([entry[2] for entry in pick.call_args.args[0]], [0, 1])
        self.assertEqual(self.slot(1).taken, 3)
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (701, 1))
        stow()
        ledger(2)  # exhausted last -> only remaining collectable
        self.assertEqual(self.slot().taken, 1)
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.choice.assert_not_called()
        self.assertFalse(bus.contains("loc_op2", 1235))
        self.assertFalse(bus.contains("loc_op3", 1235))

    def test_invalid_last_falls_back_to_choice_and_any_excludes_wrong_port_and_exhausted(self):
        third = replace(self.other, task_id=12, cargo_port=31)
        fourth = replace(self.other, task_id=13, cargo=((701, 2),))
        self.catalog.by_id.update({12: third, 13: fourth})
        self.start()
        self.start(index=1, task_id=11, taken=1)
        self.start(index=2, task_id=12)
        self.start(index=3, task_id=13)
        self.session._last_cargo_slot = 2
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        args = dict(session=self.session, dispatcher=None, info={"id": 1234, "base_id": 99})
        bus.publish("loc_op2", 1234, **args)
        self.assertEqual(len(self.choice.call_args.args[2]), 2)
        self.choice.reset_mock()
        with patch.object(tasks.random, "choice", side_effect=lambda options: options[-1]) as pick:
            bus.publish("loc_op3", 1234, **args)
        self.assertEqual([entry[2] for entry in pick.call_args.args[0]], [0, 3])
        self.assertEqual(self.slot(3).taken, 1)
        self.choice.assert_not_called()

    def test_last_and_any_reject_full_hands_and_stale_operations(self):
        self.start()
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        args = dict(session=self.session, dispatcher=None, info={"id": 1234, "base_id": 99})
        self.worn[tasks.WEARPOS_LEFTHAND] = (800, 1)
        for op in (1, 2, 3):
            self.assertTrue(bus.publish(f"loc_op{op}", 1234, **args))
        self.assertEqual(self.slot().taken, 0)
        self.worn[tasks.WEARPOS_LEFTHAND] = None
        self.carry()
        for op in (1, 2, 3):
            bus.publish(f"loc_op{op}", 1234, **args)
        self.assertEqual(self.slot().taken, 0)
        self.queue.assert_not_called()
        self.worn[tasks.CARGO_WORN_SLOT] = None
        self.bits[tasks.VB_CARRYING_CARGO] = 0
        bus.publish("loc_op1", 1235, session=self.session, dispatcher=None, info={"id": 1235, "base_id": 99})
        self.queue.assert_not_called()

    def test_cancel_removes_only_outstanding_cargo_without_touching_other_tasks(self):
        self.task = replace(self.task, cargo=((700, 3),))
        self.catalog.by_id[10] = self.catalog.by_row[101] = self.task
        self.start(taken=3, delivered=1)
        self.start(index=1, task_id=11, taken=1)
        self.carry()
        hold = get_inv(self.session, INV_CARGO_HOLD[2])
        hold[7], hold[8] = (700, 1), (701, 1)
        self.board()
        self.select()(1)
        self.choice.call_args.args[3](1)
        self.assertEqual(self.slot(), TaskSlot(0, 0, 0, 0))
        self.assertEqual(self.slot(1), TaskSlot(11, 1, 0, 0))
        self.assertIsNone(hold[7])
        self.assertEqual(hold[8], (701, 1))
        self.assertIsNone(self.worn[tasks.CARGO_WORN_SLOT])
        self.xp.assert_not_called()

    def test_cancel_preserves_crates_shared_by_outstanding_tasks(self):
        self.catalog.by_id[11] = replace(self.other, cargo=((700, 1),), ending_port=31)
        self.start(taken=1)
        self.start(index=1, task_id=11, taken=1)
        self.carry()
        self.board()
        self.select()(1)
        self.choice.call_args.args[3](1)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.slot(1), TaskSlot(11, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))

    def test_dialog_close_discards_uncommitted_delivery(self):
        self.start(taken=1)
        self.carry()
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        self.deliver()
        old = self.queue.call_args.args[2]
        bus.publish_unbound("dialog_close", session=self.session)
        old(self.session)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.xp.assert_not_called()

    def test_login_recovers_old_staged_delivery_without_awarding_a_crate(self):
        self.start(taken=1, delivered=1)
        self.carry()
        self.bits[tasks.VB_BUSY] = 1
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        bus.publish_unbound("session_engine_login", session=self.session)
        self.assertEqual(self.slot(), TaskSlot(10, 1, 0, 0))
        self.assertEqual(self.bits[tasks.VB_LAST_CARGO_TAKEN], 1)
        self.assertEqual(self.bits[tasks.VB_BUSY], 0)
        self.assertEqual(self.worn[tasks.CARGO_WORN_SLOT], (700, 1))
        self.xp.assert_not_called()

    @unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
    def test_saved_multi_crate_progress_and_hold_survive_both_login_stages(self):
        from api.cache.cache_store import CacheStore
        from api.cache.db_repository import DbRepository
        from api.sailing.port_task_tables import load_sailing_port_task_tables

        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        self.addCleanup(cache.close)
        catalog = load_sailing_port_task_tables(DbRepository(cache))
        task = next(task for task in catalog.by_id.values() if task.cargo_amount == 2 and task.reward_xp)
        self.server.sailing_content.port_tasks = catalog
        store = VarbitStore(cache)
        player = Player(username="Courier", varps=PlayerVarps(store))
        TaskSlot.reset(player.varps, self.fields, task.task_id)
        player.varps.set_varbit(self.fields["taken"], 2)
        player.varps.set_varbit(self.fields["delivered"], 1)
        get_inv(player, INV_CARGO_HOLD[1])[0] = (task.cargo_item_id, 1)
        snapshot = player.to_save_dict()
        session = SimpleNamespace(username="Courier", player_info_state=Mock(), invs={}, varps=PlayerVarps(store))
        loader = AccountLoader(None)
        loader.apply_entity(session, snapshot)
        loader.apply_varps(session, snapshot)
        bus = EventBus()
        tasks.register_tasks(bus, self.server)
        bus.publish_unbound("session_engine_login", session=session)
        self.assertEqual(TaskSlot.read(session.varps, self.fields), TaskSlot(task.task_id, 2, 1, 0))
        cargo = get_inv(session, INV_CARGO_HOLD[1])
        self.assertEqual(cargo[0], (task.cargo_item_id, 1))
        tasks.withdraw_cargo_to_worn(session, self.server, 0, task.cargo_item_id)
        dock = SimpleNamespace(dbrow=task.ending_port)
        with patch.dict(tasks._DOCK_BY_LEDGER, {100: dock}):
            self.assertTrue(bus.publish("loc_op1", 1235, session=session, dispatcher=None,
                                        info={"id": 1235, "base_id": 100}))
            self.queue.call_args.args[2](session)
        self.assertTrue(cargo.is_empty())
        self.assertEqual(TaskSlot.read(session.varps, self.fields), TaskSlot(0, 0, 0, 0))
        self.xp.assert_called_once_with(session, STAT_SAILING, task.reward_xp)


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class NoticeboardPackets(BankPacketTestCase):
    @classmethod
    def setUpClass(cls):
        from api.cache.cache_store import CacheStore
        from api.cache.db_repository import DbRepository
        from api.sailing.port_task_tables import load_sailing_port_task_tables

        cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cache.close)
        cls.catalog = load_sailing_port_task_tables(DbRepository(cache))
        cls.bits = VarbitStore(cache)

    def setUp(self):
        super().setUp()
        self.server.packet_registry = self.inputs.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.server.sailing_content = SimpleNamespace(port_tasks=self.catalog, ledger_loc_ids=())
        tasks.register_tasks(self.bus, self.server)
        self.player.logged_in = True
        self.player.varps = PlayerVarps(self.bits)
        self.player.player_info_state = Mock()
        self.loc = next(loc for loc, dock in tasks._DOCK_BY_NOTICEBOARD.items()
                   if dock.dbrow in self.catalog.rows_by_starting_port)
        self.open_board()

    def open_board(self):
        self.bus.publish("loc_op1", self.loc, session=self.player, dispatcher=None, info={"id": self.loc})
        self.task = self.catalog.by_row[self.player.main_modal_data.rows[0]]

    def select(self):
        self.button(tasks.COMP_NOTICEBOARD_LIST, 1, 0)
        self.assertTrue(self.player.ui.contains_overlay(tasks.IF_TASK_INFO))

    def cancel_prompt(self):
        TaskSlot.reset(self.player.varps, tasks.TASK_SLOTS[0], self.task.task_id)
        self.select()
        self.reply(1)
        self.assertTrue(self.player.ui.contains_modal(219))

    def answer(self, pick):
        self.packet(client_encoders.resume_pause_button(219 << 16 | 1, pick))

    def test_decline_delay_and_retry(self):
        original = self.player.main_modal_data
        self.select()
        self.reply(0)
        self.assertIsNot(self.player.main_modal_data, original)
        self.assertIs(self.player.main_modal_data.dock, original.dock)
        self.select()
        delay(self.player, 1)
        self.reply(1)
        self.assertFalse(self.player.ui.contains_overlay(tasks.IF_TASK_INFO))
        process_queues(self.player)
        self.reply(1)
        self.assertFalse(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id)
        row = self.player.main_modal_data.rows[0]
        self.select()
        self.reply(1)
        self.assertEqual(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id,
                         self.catalog.by_row[row].task_id)

    def test_replacement_then_close_revokes_cancel_choice(self):
        self.cancel_prompt()
        if_open_main_modal(self.player, 212)
        self.assertFalse(self.player.ui.contains_modal(219))
        close_modals(self.player)
        self.answer(1)
        self.assertEqual(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id, self.task.task_id)
        self.assertFalse(self.player.open_modal_ifaces)

    def test_walk_revokes_popup(self):
        self.select()
        self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
        self.assertIsNone(self.player.main_modal_data)
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertFalse(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id)

    def test_logout_revokes_popup(self):
        self.select()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.assertIsNone(self.player.main_modal_data)
        self.assertIsNone(self.player.pending_input)
        self.reply(1)
        self.assertFalse(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id)

    def test_declining_cancellation_keeps_progress_and_redraws(self):
        self.cancel_prompt()
        self.answer(3)
        self.answer(1)
        self.assertEqual(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id, self.task.task_id)
        self.assertEqual(self.player.main_modal_data.dock.dbrow, self.task.starting_port)
        self.assertFalse(self.player.varps.get_varbit(18130))

    def test_logout_revokes_choice(self):
        self.cancel_prompt()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.answer(1)
        self.assertFalse(self.player.ui.contains_modal(219))
        self.assertEqual(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id, self.task.task_id)

    def test_cancel_preference_survives_json_and_skips_only_the_confirmation(self):
        self.cancel_prompt()
        self.answer(2)
        self.assertFalse(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id)
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        self.assertTrue(AccountSavingService(repository).save(self.player))
        self.player, self.output = self.new_player(self.player.username)
        self.player.logged_in = True
        self.player.varps = PlayerVarps(self.bits)
        AccountLoader(repository).apply_varps(self.player, repository.load(self.player.username))
        self.assertEqual(self.player.varps.get_varbit(18130), 1)
        self.open_board()
        TaskSlot.reset(self.player.varps, tasks.TASK_SLOTS[0], self.task.task_id)
        self.select()
        self.reply(1)
        self.assertFalse(self.player.ui.contains_modal(219))
        self.assertFalse(TaskSlot.read(self.player.varps, tasks.TASK_SLOTS[0]).task_id)


if __name__ == "__main__":
    unittest.main()
