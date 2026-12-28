"""Courier bag/claim lifecycle through packed cache, held ops and account saves."""

from contextlib import ExitStack
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_repository import CharacterRepository
from api.account.character.persistence_registry import PersistenceRegistry
from api.account.loader.account_loader import AccountLoader
from api.cache.cache_store import CacheStore
from api.combat.combat_commons.types import CombatState
from api.combat.death.player_death import player_death
from api.inv_plugin.combat_equipment_ops import handle_inventory_click
from api.player_output import dialogs
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import has_chat_dialog
from api.mechanics.task_slots import TaskSlot
from api.player.player import Player
from api.sailing.dock_definitions import DOCK_LIST, load_sailing_dock_definitions
from api.sailing.port_task_tables import load_port_task_rewards, load_sailing_port_task_tables
from api.stats.stats import STAT_SAILING
from content.skills.sailing import sailing_tasks as tasks
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, INV_BANK, get_inv, inv_count
from engine.game.npc_type_decoder import decode_all_npcs
from engine.game.player_queue import delay
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, interface_output
from tests.fixtures import packed_database, packed_objects


@unittest.skipUnless(os.environ.get("OSRS_CACHE_2796"), "Set OSRS_CACHE_2796 to extracted cache")
class PackedTaskRewardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = CacheStore(Path(os.environ["OSRS_CACHE_2796"]))
        cls.addClassCleanup(cls.cache.close)
        db = packed_database(cls.cache.cache_dir)
        cls.catalog = load_sailing_port_task_tables(db)
        cls.obj_types = packed_objects(cls.cache.cache_dir)
        cls.stackable = frozenset(i for i, typ in cls.obj_types.items() if typ.stackable or typ.certtemplate > 0)
        cls.npc_types = decode_all_npcs(cls.cache)
        cls.docks = load_sailing_dock_definitions(db)
        cls.rewards = load_port_task_rewards(cls.catalog, cls.docks, cls.obj_types,
                                           Path("data/osrs-dumps"))
        cls.store = VarbitStore(cls.cache)

    def setUp(self):
        self.registry = PersistenceRegistry()
        self.bus = EventBus()
        self.npc = SimpleNamespace(index=50, spawn_generation=0, type_id=15459, name="Port master", dead=False, level=0)
        self.server = SimpleNamespace(bus=self.bus, obj_types=self.obj_types,
            npc_world=SimpleNamespace(npc_types=self.npc_types,
                                      get=lambda i: self.npc if i == self.npc.index else None),
            persistence_registry=self.registry,
            sailing_content=SimpleNamespace(port_task_rewards=self.rewards, port_tasks=self.catalog))
        self.session = Player(username="Courier", varps=PlayerVarps(self.store))
        self.backpack = get_inv(self.session, INV_INVENTORY)
        self.worn = get_inv(self.session, tasks.INV_WORN)
        self.docks_by_row = {dock.dbrow: dock for dock in DOCK_LIST}
        self.fields = tasks.TASK_SLOTS[0]
        tasks.register_task_rewards(self.bus, self.server)
        stack = self.enterContext(ExitStack())
        for name in ("_flush_varps", "_synth_sound"):
            stack.enter_context(patch("api.player_output.output." + name))
        self.pet = stack.enter_context(patch("content.pets.pet.try_skilling_pet"))
        self.message = stack.enter_context(patch("api.player_output.ui_api.mes"))
        stack.enter_context(patch("engine.game.inv.inv_send"))
        stack.enter_context(patch("engine.game.inv._STACKABLE", self.stackable))
        self.box = stack.enter_context(patch.object(tasks, "item_statement", wraps=tasks.item_statement))
        self.session.ui = InterfaceState(self.bus)
        self.session.logged_in = True
        self.session.packet_writer = Mock()
        self.session.writer = Mock()
        self.server.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.inputs = PlayerInputProcess({}, Mock(handles=lambda opcode: False), self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)
        self.xp = stack.enter_context(patch("api.skills.skill_xp.stat_advance"))
        self.queue = stack.enter_context(patch("engine.game.player_queue.queue_action"))
        stack.enter_context(patch.object(tasks, "_refresh_appearance"))
        stack.enter_context(patch.object(tasks, "_obj_display_name", side_effect=lambda _, id: self.obj_types[id].name))
        self.session.player_info_state = Mock(combat_level=3)

    def click(self, slot, session=None):
        player = session or self.session
        player.combat = CombatState()
        if getattr(player, "ui", None) is None:
            player.ui = InterfaceState()
        item = get_inv(player, INV_INVENTORY)[slot]
        handle_inventory_click(SimpleNamespace(server=self.server), player, 2, slot, item[0])

    def save_and_load(self):
        with TemporaryDirectory() as directory:
            repository = CharacterRepository(directory)
            repository.save(self.session.username, {**self.session.to_save_dict(), **self.registry.save_all(self.session)})
            snapshot = repository.load(self.session.username)
        target = Player(username="Courier", varps=PlayerVarps(self.store))
        loader = AccountLoader(None, persistence_registry=self.registry)
        loader.apply_entity(target, snapshot)
        loader.apply_varps(target, snapshot)
        target.player_info_state = Mock()
        return target

    def final_delivery(self, task, *, slot=0):
        fields = tasks.TASK_SLOTS[slot]
        TaskSlot.reset(self.session.varps, fields, task.task_id)
        self.session.varps.set_varbit(fields["taken"], task.cargo_amount)
        self.session.varps.set_varbit(fields["delivered"], task.cargo_amount - 1)
        self.worn[tasks.CARGO_WORN_SLOT] = (task.cargo_item_id, 1)
        self.session.varps.set_varbit(tasks.VB_CARRYING_CARGO, 1)
        self.session.varps.set_varbit(tasks.VB_LAST_CARGO_TAKEN, slot + 1)
        tasks._do_cargo_delivery(self.session, self.server, task.task_id, task, slot,
                                 self.docks_by_row[task.ending_port])
        commit = self.queue.call_args.args[2]
        commit(self.session)
        commit(self.session)
        self.reply(193, 0, 1)

    def test_delayed_courier_feedback_releases_busy_after_pickup_and_delivery(self):
        task = self.catalog.by_id[8]
        TaskSlot.reset(self.session.varps, self.fields, task.task_id)
        tasks._do_cargo_pickup(self.session, self.server, task.task_id, task, 0)
        for action in ("pickup", "delivery"):
            with self.subTest(action=action):
                if action == "delivery":
                    tasks._do_cargo_delivery(self.session, self.server, task.task_id, task, 0,
                                             self.docks_by_row[task.ending_port])
                self.queue.call_args.args[2](self.session)
                self.assertEqual(self.session.varps.get_varbit(tasks.VB_BUSY), 1)
                delay(self.session, 2)
                self.reply(193, 0, 1)
                delay(self.session, 0)
                self.assertEqual(self.session.varps.get_varbit(tasks.VB_BUSY), 0)
                self.assertIsNone(self.session._courier_action)

    def test_packed_bag_operations_and_quest_flags(self):
        self.assertEqual(self.rewards.coin_bags, (34377, 34379, 34381, 34383, 34385))
        self.assertEqual(len(self.rewards.reward_bags), 30)
        self.assertEqual(len(self.rewards.loot_by_bag), 95)
        self.assertEqual(len(self.rewards.open_ops), 155)
        for id, op in self.rewards.open_ops.items():
            self.assertEqual(self.obj_types[id].iop[op - 1], "Open")
            self.assertTrue(self.bus.contains("held_op1", id))
        self.assertEqual(self.rewards.shark_paint, 32090)
        self.assertEqual(self.rewards.reward_bags[8604][0], 34217)  # summer shore alias
        quest = [task for task in self.catalog.by_id.values() if task.no_reward]
        self.assertEqual([(t.task_id, t.row_id, t.reward_xp, t.quest_delivery, t.cancellable)
                          for t in quest],
                         [(599, 9262, 100, True, False), (600, 9263, 150, False, True)])
        for id in (15459, 15461):
            for op in (1, 3, 4):
                self.assertTrue(self.bus.contains(f"npc_op{op}", id))

    def test_bag_tiers_and_independent_paint_roll(self):
        task = next(t for t in self.catalog.by_id.values() if t.ending_port == 8587 and t.cargo_amount)
        for xp, tier in ((399, 0), (400, 1), (1000, 2), (2500, 3), (6000, 4)):
            sample = replace(task, reward_xp=xp)
            with patch.object(tasks.random, "random", side_effect=[0.19999, 0.0]):
                self.assertEqual(tasks._roll_task_rewards(self.rewards, sample),
                                 (self.rewards.reward_bags[8587][tier], 32090))
            with patch.object(tasks.random, "random", side_effect=[0.2, 1 / 36]):
                self.assertEqual(tasks._roll_task_rewards(self.rewards, sample),
                                 (self.rewards.coin_bags[tier],))
        with patch.object(tasks.random, "random", side_effect=[0.0, 0.9]):
            self.assertEqual(tasks._roll_task_rewards(self.rewards, replace(task, ending_port=-1, reward_xp=399)),
                             (34377,))

    def test_final_delivery_full_pack_then_claim_after_reload(self):
        self.backpack[:] = [(4151, 1)] * self.backpack.size
        task = self.catalog.by_id[8]
        with patch.object(tasks.random, "random", side_effect=[0.9, 0.0]) as roll:
            self.final_delivery(task)
        self.assertEqual(roll.call_count, 2)
        self.pet.assert_called_once_with(self.session, self.server, STAT_SAILING, "port_task")
        self.assertEqual(tasks._reward_state(self.session).unclaimed, [34377, 32090])
        self.assertEqual(TaskSlot.read(self.session.varps, self.fields), TaskSlot(0, 0, 0, 0))
        self.xp.assert_called_once_with(self.session, STAT_SAILING, task.reward_xp)
        self.assertEqual(self.session.varps.get_varp(tasks.VP_TASKS_COMPLETED), 1)
        restored = self.save_and_load()
        restored.ui = InterfaceState(self.bus)
        restored.writer = Mock()
        restored.packet_writer = Mock()
        self.assertEqual(restored.varps.get_varp(tasks.VP_TASKS_COMPLETED), 1)
        self.assertEqual(restored.varps.get_varbit(tasks.VB_TASKS_COMPLETED_TODAY), 1)
        back = get_inv(restored, INV_INVENTORY)
        self.bus.publish("npc_op3", self.npc.type_id, session=restored, npc=self.npc)
        self.assertEqual(tasks._reward_state(restored).unclaimed, [34377, 32090])
        back[0] = None
        self.bus.publish("npc_op3", self.npc.type_id, session=restored, npc=self.npc)
        self.assertEqual(back[0], (34377, 1))
        self.assertEqual(tasks._reward_state(restored).unclaimed, [32090])
        back[1] = None
        self.bus.publish("npc_op3", self.npc.type_id, session=restored, npc=self.npc)
        self.bus.publish("npc_op3", self.npc.type_id, session=restored, npc=self.npc)
        self.assertEqual(back[1], (32090, 1))
        self.assertEqual(inv_count(back, 34377), 1)
        self.assertEqual(inv_count(back, 32090), 1)
        self.assertEqual(tasks._reward_state(restored).unclaimed, [])
        self.pet.assert_called_once()
        text = "According to my records, you don't have any port task rewards to claim."
        self.assertIn(interface_output.set_text(231, 6, text),
                      [call.args[:2] for call in restored.packet_writer.send_raw.call_args_list])

    def test_two_quest_deliveries_never_roll_bags_and_protect_first(self):
        self.backpack[:] = [(4151, 1)] * self.backpack.size
        for index, id in enumerate((599, 600), 1):
            task = self.catalog.by_id[id]
            self.message.reset_mock()
            with patch.object(tasks.random, "random", side_effect=AssertionError("quest must not roll")):
                self.final_delivery(task)
            self.assertEqual(tasks._reward_state(self.session).unclaimed, [])
            self.assertEqual(self.session.varps.get_varp(tasks.VP_TASKS_COMPLETED), index)
            self.assertEqual(self.box.call_args.args[2].endswith("complete your courier task!"), id == 600)
            self.assertEqual(self.message.call_count, int(id == 600))
        self.pet.assert_not_called()
        self.assertEqual([c.args[2] for c in self.xp.call_args_list], [100, 150])
        TaskSlot.reset(self.session.varps, self.fields, 599)
        self.bus.publish("npc_op4", self.npc.type_id, session=self.session, npc=self.npc)
        self.assertTrue(self.session.ui.contains_modal(231))
        self.assertEqual(TaskSlot.read(self.session.varps, self.fields).task_id, 599)

    def test_coin_bag_full_pack_refusal_and_only_clicked_stack_consumed(self):
        self.backpack[:] = [(4151, 1)] * self.backpack.size
        self.backpack[0], self.backpack[1] = (34377, 2), (34377, 3)
        with patch.object(tasks.random, "random", side_effect=AssertionError("full bag must not roll")):
            self.click(1)
        self.assertIn("two free inventory spaces", self.box.call_args.args[2])
        self.assertEqual(self.backpack[1], (34377, 3))
        self.backpack[2] = None
        with patch.object(tasks.random, "random", return_value=0.0):
            self.click(1)
        self.assertEqual(self.backpack[0], (34377, 2))
        self.assertEqual(self.backpack[1], (34377, 2))
        self.assertEqual(self.backpack[2], (995, 800))

    def test_paid_bag_roll_is_cleared_even_if_refresh_fails(self):
        self.backpack[0], self.backpack[1] = (34385, 2), (995, 0x7fffffff - 100)
        with patch.object(tasks.random, "random", return_value=0.5):
            self.click(0)
        pending = tasks._reward_state(self.session).pending_bags
        self.assertEqual(pending, {34385: (995, 8000)})
        self.backpack[1] = None
        with patch("engine.game.inv.inv_send", side_effect=ConnectionError), self.assertRaises(ConnectionError):
            self.click(0)
        self.assertEqual(self.backpack[:2], [(34385, 1), (995, 8000)])
        self.assertFalse(pending)
        with patch.object(tasks.random, "random", return_value=0.0) as roll:
            self.click(0)
        roll.assert_called_once()
        self.assertIsNone(self.backpack[0])

    def test_coin_roll_preserved_at_stack_cap_across_relog(self):
        self.backpack[0], self.backpack[1] = (34385, 2), (995, 0x7fffffff - 100)
        with patch.object(tasks.random, "random", return_value=0.5):
            self.click(0)
        self.assertEqual(self.backpack[0], (34385, 2))
        self.assertEqual(tasks._reward_state(self.session).pending_bags, {34385: (995, 8000)})
        restored = self.save_and_load()
        back = get_inv(restored, INV_INVENTORY)
        back[1] = None
        with patch.object(tasks.random, "random", side_effect=AssertionError("pending reward rerolled")):
            self.click(0, restored)
        self.assertEqual(back[0], (34385, 1))
        self.assertEqual(back[1], (995, 8000))
        self.assertEqual(tasks._reward_state(restored).pending_bags, {})

    def test_reward_bag_roll_survives_bank_and_login(self):
        bag = self.rewards.reward_bags[8587][0]
        table = self.rewards.loot_by_bag[bag]
        # Force the weighted shared coin drop, blocked by a full pack
        # with a remaining bag stack. Keep the exact rolled amount.
        self.backpack[:] = [(4151, 1)] * self.backpack.size
        self.backpack[0] = (bag, 2)
        with patch.object(tasks.random, "random", side_effect=[0.0, 0.5]):
            self.click(0)
        payout = table.shared[0].minimum + (table.shared[0].maximum - table.shared[0].minimum + 1) // 2
        self.assertEqual(tasks._reward_state(self.session).pending_bags, {bag: (995, payout)})
        self.assertEqual(self.backpack[0], (bag, 2))
        # Simulate transfer into the shared saved bank container; the roll
        # is not tied to a backpack index or item metadata.
        bank = get_inv(self.session, INV_BANK)
        bank[7], self.backpack[0] = self.backpack[0], None
        restored = self.save_and_load()
        back, bank = get_inv(restored, INV_INVENTORY), get_inv(restored, INV_BANK)
        back[1], bank[7] = bank[7], None
        with patch.object(tasks.random, "random", side_effect=AssertionError("pending reward rerolled")):
            self.click(1, restored)
        self.assertEqual(back[1], (bag, 1))
        self.assertEqual(back[0], (995, payout))
        self.assertFalse(tasks._reward_state(restored).pending_bags)

    def test_local_drop_uses_local_weights_and_unsupported_bag_refuses(self):
        bag, table = next(iter(self.rewards.loot_by_bag.items()))
        with patch.object(tasks.random, "random", side_effect=[0.99999, 0.99999, 0.99999]):
            self.assertEqual(tasks._roll_bag(self.rewards, bag),
                             (table.local[-1].item_id, table.local[-1].maximum))
        unsupported = next(id for id in self.rewards.open_ops
                           if id not in self.rewards.coin_bags and id not in self.rewards.loot_by_bag)
        self.backpack[0] = (unsupported, 1)
        with patch.object(tasks.random, "random", side_effect=AssertionError("unsupported bag rolled")):
            self.click(0)
        self.assertEqual(self.backpack[0], (unsupported, 1))
        self.message.assert_called_once_with(self.session, "This reward bag has no supported loot table.")

    def reply(self, group, child=5, sub=-1):
        self.assertTrue(self.session.ui.contains_modal(group))
        (opcode, _), payload = client_encoders.resume_pause_button(group << 16 | child, sub)
        self.inputs._handle_client_packet(self.session, opcode, payload)

    def test_talk_claim_and_stale_cancel_choice_use_same_handlers(self):
        tasks._reward_state(self.session).unclaimed.append(34377)
        self.bus.publish("npc_op1", self.npc.type_id, session=self.session, npc=self.npc)
        self.reply(217)
        self.reply(231)
        self.reply(219, 1, 1)
        self.reply(217)
        self.assertEqual(self.backpack[0], (34377, 1))
        self.assertEqual(tasks._reward_state(self.session).unclaimed, [])
        self.reply(231)
        TaskSlot.reset(self.session.varps, self.fields, 8)
        self.bus.publish("npc_op4", self.npc.type_id, session=self.session, npc=self.npc)
        TaskSlot.reset(self.session.varps, self.fields, 9)
        self.reply(219, 1, 1)
        self.assertEqual(TaskSlot.read(self.session.varps, self.fields).task_id, 9)
        self.bus.publish("npc_op4", self.npc.type_id, session=self.session, npc=self.npc)
        self.reply(219, 1, 1)
        self.assertEqual(TaskSlot.read(self.session.varps, self.fields), TaskSlot(0, 0, 0, 0))

    def test_talk_cancel_pages_and_decline(self):
        for index, fields in tasks.TASK_SLOTS.items():
            TaskSlot.reset(self.session.varps, fields, 8 + index)
        for pick in (3, 2):
            self.bus.publish("npc_op1", self.npc.type_id, session=self.session, npc=self.npc)
            self.reply(217)
            self.reply(231)
            self.reply(219, 1, pick)
            self.reply(217)
            if pick == 3:
                self.assertFalse(has_chat_dialog(self.session))
        self.reply(219, 1, 5)
        self.reply(219, 1, 2)
        self.assertFalse(has_chat_dialog(self.session))
        self.assertEqual(TaskSlot.read(self.session.varps, tasks.TASK_SLOTS[4]).task_id, 12)
        self.bus.publish("npc_op4", self.npc.type_id, session=self.session, npc=self.npc)
        self.reply(219, 1, 5)
        self.reply(219, 1, 1)
        self.reply(231)
        self.assertEqual(TaskSlot.read(self.session.varps, tasks.TASK_SLOTS[4]).task_id, 0)
        self.assertEqual(TaskSlot.read(self.session.varps, self.fields).task_id, 8)

    def test_talk_claim_rechecks_player_and_master_before_reward(self):
        pending = tasks._reward_state(self.session).unclaimed
        for reason in ("ride", "dead", "respawn", "replacement", "dying", "logout"):
            with self.subTest(reason=reason):
                pending[:] = [34377]
                self.backpack[0] = None
                self.bus.publish("npc_op1", self.npc.type_id, session=self.session, npc=self.npc)
                self.reply(217)
                self.reply(231)
                self.reply(219, 1, 1)
                if reason == "ride":
                    self.session.worldentity_ride = (123, 3200, 3200)
                elif reason == "dead":
                    self.npc.dead = True
                elif reason == "respawn":
                    self.npc.spawn_generation += 1
                elif reason == "replacement":
                    self.npc = SimpleNamespace(**vars(self.npc))
                elif reason == "dying":
                    self.session.combat = CombatState()
                    player_death(self.session, self.session.combat)
                    self.assertFalse(has_chat_dialog(self.session))
                else:
                    PlayerLogoutProcess({}, Mock()).queue_logout(self.session)
                (opcode, _), payload = client_encoders.resume_pause_button(217 << 16 | 5, -1)
                self.inputs._handle_client_packet(self.session, opcode, payload)
                self.npc.dead = False
                self.session.combat = None
                self.assertEqual(pending, [34377])
                self.assertIsNone(self.backpack[0])
                self.assertFalse(has_chat_dialog(self.session))
                self.assertFalse(self.session.ui.modals)

    def test_direct_claim_refuses_dying_player(self):
        pending = tasks._reward_state(self.session).unclaimed
        pending.append(34377)
        self.session.combat = CombatState()
        player_death(self.session, self.session.combat)
        self.bus.publish("npc_op3", self.npc.type_id, session=self.session, npc=self.npc)
        self.assertEqual(pending, [34377])
        self.assertIsNone(self.backpack[0])
        self.assertFalse(has_chat_dialog(self.session))

    def test_interrupted_master_does_not_block_bag_after_chat_closes(self):
        for reason in ("delay", "replacement"):
            with self.subTest(reason=reason):
                self.backpack[0] = (34377, 1)
                self.bus.publish("npc_op1", self.npc.type_id, session=self.session, npc=self.npc)
                if reason == "delay":
                    delay(self.session, 2)
                    self.reply(217)
                    delay(self.session, 0)
                else:
                    dialogs.mesbox(self.session, "Replacement", None)
                    self.reply(229, 4)
                self.assertFalse(self.session.ui.modals)
                self.click(0)
                self.assertEqual(inv_count(self.backpack, 34377), 0)

    def test_master_cannot_cancel_after_movement_death_or_npc_replacement(self):
        TaskSlot.reset(self.session.varps, self.fields, 8)
        for reason in ("move", "dead", "replacement"):
            with self.subTest(reason=reason):
                self.bus.publish("npc_op4", self.npc.type_id, session=self.session, npc=self.npc)
                if reason == "move":
                    self.session.cur_x += 1
                elif reason == "dead":
                    self.npc.dead = True
                else:
                    self.npc = SimpleNamespace(**vars(self.npc))
                self.reply(219, 1, 1)
                self.npc.dead = False
                self.assertEqual(TaskSlot.read(self.session.varps, self.fields).task_id, 8)

    def test_daily_completion_reset_on_reload_preserves_total(self):
        self.session.varps.set_varp(tasks.VP_TASKS_COMPLETED, 7)
        self.session.varps.set_varbit(tasks.VB_TASKS_COMPLETED_TODAY, 3)
        tasks._reward_state(self.session).completed_day = "2020-01-01"
        restored = self.save_and_load()
        self.assertEqual(restored.varps.get_varp(tasks.VP_TASKS_COMPLETED), 7)
        self.assertEqual(restored.varps.get_varbit(tasks.VB_TASKS_COMPLETED_TODAY), 0)
        tasks._count_completion(restored)
        self.assertEqual(restored.varps.get_varp(tasks.VP_TASKS_COMPLETED), 8)
        self.assertEqual(restored.varps.get_varbit(tasks.VB_TASKS_COMPLETED_TODAY), 1)


if __name__ == "__main__":
    unittest.main()
