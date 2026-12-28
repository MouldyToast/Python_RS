import unittest
from types import SimpleNamespace
from unittest.mock import DEFAULT, Mock, call, patch

from api.account.character.character_data import parse_invs
from api.sailing.boarding import attach_deck
from api.sailing.cargo import (
    COURIER_CARGO_CATEGORY, SALVAGE_CATEGORY, SailingCargoWhitelist, cargo_inventory_id,
)
from api.sailing.facility_definitions import SailingFacilityDefinition, SailingFacilityDefinitions, SailingHotspotDefinition
from content.skills.sailing import sailing_cargo_hold as hold, sailing_shipyard as shipyard, sailing_tasks as tasks
from api.sailing.sailing_state import hotspot_varbit, boat_slot_varbit, _SLOT_OWNED
from content.skills.sailing.sailing_defs import RAFT_TYPE
from api.player_output.interfaces import IfEvent, InterfaceState, pack_combined
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.obj_type_decoder import ObjTypeData


class SailingCargoTests(unittest.TestCase):
    def setUp(self):
        self.session = SimpleNamespace(username="rider", invs={}, varps=Mock(), player_info_state=Mock())
        self.values = {hotspot_varbit(2, 0): 2}
        self.session.varps.get_varbit.side_effect = lambda key: self.values.get(key, 0)
        self.session.sailing_boat_type = RAFT_TYPE
        self.legacy = get_inv(self.session, cargo_inventory_id(self.session))
        self.legacy[239] = (995, 11)
        self.session.sailing_data_slot = 2
        self.session.sailing_boat = object()
        self.session.sailing_region = SimpleNamespace(contains=lambda x, z: x == 6401 and z == 20)
        self.session.cur_x, self.session.cur_z = 6401, 20
        self.session.open_modal_ifaces = [hold.IF_CARGOHOLD, hold.IF_CARGOHOLD_SIDE]
        self.session.ui = InterfaceState()
        self.session.ui.set_events(*hold.COMP_ITEMS, 0, 239, hold.HOLD_EVENTS)
        self.session.ui.set_events(*hold.COMP_SIDE_ITEMS, 0, 27, hold.SIDE_EVENTS)
        self.session.varps.get_varp.return_value = 964
        self.loc_info = {"x": 6401, "z": 20}
        self.hold = get_inv(self.session, cargo_inventory_id(self.session))
        definitions = SailingFacilityDefinitions({0: (SailingHotspotDefinition(0, 123, 101, 201, 1, 1, 0, 1, 100, (8462, 8463)),)}, {
            8462: SailingFacilityDefinition(8462, (60245,), (), 1, 1, "Cargo hold", 2, 20),
            8463: SailingFacilityDefinition(8463, (60247,), (), 11, 18, "Oak cargo hold", 2, 30),
        })
        whitelist = SailingCargoWhitelist(frozenset({377}), frozenset({1176, COURIER_CARGO_CATEGORY, SALVAGE_CATEGORY}))
        self.server = SimpleNamespace(
            loc_world=SimpleNamespace(loc_types={
                1234: {"ops": {1: "Open", 2: "Deposit-all"}},
                1235: {"ops": {1: "Deposit-held", 2: "Deposit-all"}},
            }),
            sailing_content=SimpleNamespace(
                cargo_hold_loc_ids=frozenset({1234, 1235}),
                facilities=definitions,
                cargo_whitelist=whitelist,
                port_tasks=SimpleNamespace(cargo_item_ids=frozenset({32435}), by_id={}),
            ),
            obj_types={2: ObjTypeData(2, category=1176), 377: ObjTypeData(377),
                       378: ObjTypeData(378, category=1176, certtemplate=799),
                       995: ObjTypeData(995), 32435: ObjTypeData(32435, category=2294),
                       32847: ObjTypeData(32847, category=2296)},
        )
        self.enterContext(patch.object(hold, "_flush_varps"))
        self.enterContext(patch.object(hold, "_synth_sound"))

    def test_open_binds_slot_two_before_sending_its_inventory(self):
        backpack = get_inv(self.session, INV_INVENTORY)
        backpack[0:4] = [(377, 1), (378, 1), (995, 20), (2, 0)]
        backpack[27] = (32847, 1)
        with patch.multiple(hold, inv_send=DEFAULT, _synth_sound=DEFAULT,
                           if_open_main_side_pair=DEFAULT, if_set_events=DEFAULT,
                            if_set_text=DEFAULT, run_client_script=DEFAULT) as mocks:
            hold.open_cargo_hold(self.session, self.server)
        self.assertEqual(self.session.varps.set_varp.call_args_list, [
            call(hold.VARP_CARGOHOLD_INV, 964), call(hold.VARP_SIDE_WHITELIST, 1 | (1 << 27)),
        ])
        mocks["inv_send"].assert_called_once_with(self.session, self.hold, force_full=True, other=True)
        self.assertEqual(self.hold.size, 240)
        mocks["if_set_text"].assert_called_once_with(self.session, hold.COMP_CAPACITY, "30")
        saved = parse_invs({"invs": [
            {"type": 963, "objs": [{"slot": 239, "obj": 995, "count": 11}]},
            {"type": 964, "objs": [{"slot": 239, "obj": 995, "count": 5}]},
        ]})
        self.assertEqual([(inv.inv_id, inv.rows[0].count) for inv in saved], [(963, 11), (964, 5)])

    def test_cargo_controls_require_their_live_slot_grants(self):
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with patch.object(hold, "_on_tool_op") as collect, patch.object(hold, "_on_dismiss_warning") as dismiss:
            for component, sub, handler in ((hold.COMP_TOOLS, 4, collect), (hold.COMP_SIDE_DISMISS, 0, dismiss)):
                key = pack_combined(*component)
                bus.publish("if_button", key, session=self.session, op=1, sub=sub)
                self.session.ui.set_events(*component, sub, sub, IfEvent.Op1)
                bus.publish("if_button", key, session=self.session, op=2, sub=sub)
                bus.publish("if_button", key, session=self.session, op=1, sub=sub + 1)
                handler.assert_not_called()
                bus.publish("if_button", key, session=self.session, op=1, sub=sub)
                handler.assert_called_once()

    def test_cargo_grid_reply_checks_current_slot_and_boat(self):
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        self.hold[0] = (995, 8)
        self.session.pending_input = None
        with patch("api.player_output.ui_api._runclientscript"), patch.object(hold, "inv_send"):
            for change in ("slot", "boat"):
                with self.subTest(change=change):
                    self.hold[0] = (995, 8)
                    bus.publish_claimable("if_buttonx", pack_combined(*hold.COMP_ITEMS),
                                          session=self.session, op=5, sub=0, obj=995)
                    if change == "slot":
                        self.hold[0] = (377, 1)
                    else:
                        self.session.sailing_boat = object()
                    self.session.pending_input(1)
                    self.assertTrue(get_inv(self.session, INV_INVENTORY).is_empty())

    def test_cargo_x_rechecks_metadata_in_both_directions(self):
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        backpack = get_inv(self.session, INV_INVENTORY)
        with patch("api.player_output.ui_api._runclientscript"), patch.object(hold, "inv_send") as send:
            for component, source, target in ((hold.COMP_ITEMS, self.hold, backpack),
                                              (hold.COMP_SIDE_ITEMS, backpack, self.hold)):
                with self.subTest(component=component):
                    target.clear()
                    source[0] = item = item_stack(377, 1, {"serial": 1})
                    bus.publish_claimable("if_buttonx", pack_combined(*component),
                                          session=self.session, op=5, sub=0, obj=377)
                    item_meta(item)["serial"] = 2
                    self.session.pending_input(1)
                    self.assertIsNone(self.session.pending_input)
                    self.assertIs(source[0], item)
                    self.assertTrue(target.is_empty())
                    send.assert_not_called()

    def test_withdraw_x_reply_after_boat_switch_does_not_touch_either_hold(self):
        self.hold[0] = (995, 8)
        self.legacy[0] = (995, 20)
        with patch.object(hold, "count_dialog") as dialog:
            hold._cargo_item_op(self.session, self.server, op=5, sub=0, withdraw=True)
        self.session.sailing_data_slot = 1
        dialog.call_args.args[2](5)
        self.assertEqual(self.hold[0], (995, 8))
        self.assertEqual(self.legacy[0], (995, 20))
        self.assertTrue(get_inv(self.session, INV_INVENTORY).is_empty())

    def test_carried_crate_is_stored_before_its_delayed_message(self):
        crate_id = min(self.server.sailing_content.port_tasks.cargo_item_ids)
        worn = get_inv(self.session, tasks.INV_WORN)
        worn[tasks.CARGO_WORN_SLOT] = (crate_id, 1)
        with (
            patch("api.player_output.output._flush_varps"),
            patch("engine.game.inv.inv_send"),
            patch("engine.game.player_queue.queue_action") as queue,
            patch.object(tasks, "_refresh_appearance"),
        ):
            tasks.deposit_carried_cargo(self.session, self.server)
        queue.assert_called_once()
        self.assertEqual(self.hold[0], (crate_id, 1))
        self.assertIsNone(worn[tasks.CARGO_WORN_SLOT])
        self.assertEqual(self.legacy[239], (995, 11))

    def test_hold_loc_refuses_guest_access_in_both_carrying_states(self):
        guest = Mock(varps=Mock())
        record = SimpleNamespace(we_index=1024, region=object(), guests=set(),
                                 state=SimpleNamespace(fine_x=0, fine_z=0, level=0))
        attach_deck(guest, record, guest=True)
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with (patch.object(hold, "open_cargo_hold") as opened,
              patch.object(tasks, "deposit_carried_cargo") as deposit,
              patch.object(hold, "_on_deposit_all_inventory") as bulk):
            for state, loc_id in enumerate(sorted(self.server.sailing_content.cargo_hold_loc_ids)):
                guest.varps.get_varbit.return_value = state
                for op in (1, 2):
                    self.assertTrue(bus.publish(f"loc_op{op}", loc_id, session=guest, dispatcher=None, info=self.loc_info))
        opened.assert_not_called()
        deposit.assert_not_called()
        bulk.assert_not_called()

    def test_deposit_held_refuses_a_stowed_crate_and_a_missing_hold(self):
        crate_id = min(self.server.sailing_content.port_tasks.cargo_item_ids)
        backpack = get_inv(self.session, INV_INVENTORY)
        backpack[0] = (crate_id, 1)
        worn = get_inv(self.session, tasks.INV_WORN)
        self.values[tasks.VB_CARRYING_CARGO] = 1
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with (patch("api.player_output.ui_api.mes") as message,
              patch("engine.game.player_queue.queue_action") as queue):
            self.assertTrue(bus.publish("loc_op1", 1235, session=self.session, dispatcher=None, info=self.loc_info))
            self.assertEqual(backpack[0], (crate_id, 1))
            message.assert_not_called()

            backpack[0] = None
            worn[tasks.CARGO_WORN_SLOT] = (crate_id, 1)
            self.values[hotspot_varbit(2, 0)] = 0
            self.assertTrue(bus.publish("loc_op1", 1235, session=self.session, dispatcher=None, info=self.loc_info))
            message.assert_called_once_with(self.session, "Your cargo hold is too full to hold any more cargo.")
        self.assertEqual(worn[tasks.CARGO_WORN_SLOT], (crate_id, 1))
        self.assertTrue(self.hold.is_empty())
        queue.assert_not_called()

    def test_courier_crate_withdraw_uses_the_clicked_slot_on_the_active_boat(self):
        crate_id = min(self.server.sailing_content.port_tasks.cargo_item_ids)
        self.legacy[1] = (crate_id, 1)
        self.hold[0], self.hold[1] = (crate_id, 1), (crate_id, 1)
        with (
            patch("api.player_output.output._flush_varps"),
            patch("api.player_output.output._synth_sound"),
            patch("api.player_output.ui_api._close_sub"),
            patch("engine.game.inv.inv_send"),
            patch.object(tasks, "_refresh_appearance"),
        ):
            hold._cargo_item_op(self.session, self.server, op=1, sub=1, withdraw=True)
        self.assertEqual(self.legacy[1], (crate_id, 1))
        self.assertEqual(self.hold[0], (crate_id, 1))
        self.assertIsNone(self.hold[1])
        worn = get_inv(self.session, tasks.INV_WORN)
        self.assertEqual(worn[tasks.CARGO_WORN_SLOT], (crate_id, 1))

    def test_deposits_respect_fitted_slots_and_merge_existing_stacks(self):
        backpack = get_inv(self.session, INV_INVENTORY)
        backpack[0], backpack[1] = (2, 50), (377, 2)
        self.hold[0] = (2, 10)
        for index in range(1, 29):
            self.hold[index] = (377, 1)

        with (
            patch("engine.game.inv._stackable_ids", return_value={2}),
            patch.object(hold, "inv_send"),
            patch.object(hold, "mes"),
        ):
            hold._on_deposit_all_inventory(self.session, self.server)
            hold._cargo_item_op(self.session, self.server, op=2, sub=1, withdraw=False)
        self.assertEqual(self.hold[0], (2, 60))
        self.assertEqual(self.hold[29], (377, 1))
        self.assertIsNone(self.hold[30])
        self.assertEqual(backpack[1], (377, 1))

    def test_deposit_held_keeps_the_crate_in_hand_when_fitted_hold_is_full(self):
        crate_id = min(self.server.sailing_content.port_tasks.cargo_item_ids)
        worn = get_inv(self.session, tasks.INV_WORN)
        worn[tasks.CARGO_WORN_SLOT] = (crate_id, 1)
        self.values[hotspot_varbit(2, 0)] = 1
        self.hold[:20] = [(1511, 1)] * 20
        with (
            patch("api.player_output.ui_api.mes") as message,
            patch("engine.game.player_queue.queue_action") as queue,
        ):
            tasks.deposit_carried_cargo(self.session, self.server)
        message.assert_called_once()
        queue.assert_not_called()
        self.assertIsNone(self.hold[20])
        self.assertEqual(worn[tasks.CARGO_WORN_SLOT], (crate_id, 1))

    def test_shipyard_refuses_to_remove_a_loaded_hold_and_repacks_on_downgrade(self):
        self.session._shipyard_region = self.session.sailing_region
        self.session.cur_level = self.server.sailing_content.facilities.get_hotspot("raft", 0).level
        self.session._shipyard_active = True
        self.session._shipyard_boat_type = RAFT_TYPE
        self.session._shipyard_boat_slot = 2
        self.values[boat_slot_varbit(2, _SLOT_OWNED)] = 1
        edit = shipyard._capture_facility_edit(self.session, RAFT_TYPE, 2, 0, self.server)
        self.hold[29] = (995, 40)
        with (
            patch.object(shipyard, "mes") as message,
            patch.object(shipyard, "_set_varbit"),
            patch.object(shipyard, "_flush_varps"),
        ):
            shipyard._facility_remove_commit(self.session, edit, self.server)
        message.assert_called_once_with(self.session, "You'll need to empty your cargo hold first.")
        self.assertEqual(self.hold[29], (995, 40))
        self.assertTrue(shipyard._fit_cargo_after_facility_change(self.session, self.server, RAFT_TYPE, 2, 0, 1))
        self.assertEqual(self.hold[0], (995, 40))
        self.assertIsNone(self.hold[29])
        self.assertEqual(self.legacy[239], (995, 11))

    def test_non_whitelisted_backpack_item_cannot_be_deposited(self):
        backpack = get_inv(self.session, INV_INVENTORY)
        backpack[0] = (995, 50)
        with (
            patch.object(hold, "mes") as message,
            patch.object(hold, "count_dialog") as dialog,
        ):
            hold._cargo_item_op(self.session, self.server, op=2, sub=0, withdraw=False)
            hold._cargo_item_op(self.session, self.server, op=5, sub=0, withdraw=False)
        self.assertEqual(message.call_args_list, [
            call(self.session, "The cargo hold cannot store that item."),
            call(self.session, "The cargo hold cannot store that item."),
        ])
        dialog.assert_not_called()
        self.assertEqual(backpack[0], (995, 50))
        self.assertTrue(self.hold.is_empty())

    def test_deposit_all_buttons_filter_by_cache_category(self):
        backpack = get_inv(self.session, INV_INVENTORY)
        backpack[0:4] = [(378, 1), (32847, 1), (32435, 1), (377, 1)]
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with (
            patch.object(hold, "inv_send"),
            patch("engine.game.inv._stackable_ids", return_value=set()),
        ):
            self.assertTrue(bus.publish("if_button", pack_combined(*hold.COMP_DEPOSITALL_SALVAGE), session=self.session))
            self.assertEqual(backpack[0:4], [(378, 1), None, (32435, 1), (377, 1)])
            self.session.varps.set_varp.assert_called_with(hold.VARP_SIDE_WHITELIST, (1 << 2) | (1 << 3))
            self.assertTrue(bus.publish("if_button", pack_combined(*hold.COMP_DEPOSITALL_CARGO), session=self.session))
            self.assertEqual(backpack[0:4], [(378, 1), None, None, (377, 1)])
            self.assertTrue(bus.publish("if_button", pack_combined(*hold.COMP_DEPOSITALL_INVENTORY), session=self.session))
        self.assertEqual(backpack[0:4], [(378, 1), None, None, None])
        self.assertEqual(self.hold[0:3], [(32847, 1), (32435, 1), (377, 1)])
        self.session.varps.set_varp.assert_called_with(hold.VARP_SIDE_WHITELIST, 0)

    def test_deposit_all_loc_uses_backpack_only_even_while_carrying(self):
        back = get_inv(self.session, INV_INVENTORY)
        worn = get_inv(self.session, tasks.INV_WORN)
        worn[tasks.CARGO_WORN_SLOT] = (32435, 1)
        self.values[tasks.VB_CARRYING_CARGO] = 1
        self.values[tasks.VB_LAST_CARGO_TAKEN] = 2
        back[:4] = [(377, 2), (32847, 1), (995, 10), (378, 2)]
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        self.session.open_modal_ifaces = []
        with (patch.object(hold, "inv_send"), patch("engine.game.inv._stackable_ids", return_value=set()),
              patch.object(hold, "open_cargo_hold") as opened,
              patch.object(tasks, "deposit_carried_cargo") as held):
            self.assertTrue(bus.publish("loc_op2", 1235, session=self.session, dispatcher=None, info=self.loc_info))
        opened.assert_not_called()
        held.assert_not_called()
        self.assertEqual(back[:4], [None, None, (995, 10), (378, 2)])
        self.assertEqual(self.hold[:3], [(377, 1), (377, 1), (32847, 1)])
        self.assertEqual(worn[tasks.CARGO_WORN_SLOT], (32435, 1))
        self.assertEqual(self.values[tasks.VB_LAST_CARGO_TAKEN], 2)
        hold._synth_sound.assert_called_once_with(self.session, hold.SYNTH_DEPOSIT_ALL)

    def test_deposit_all_distinguishes_full_hold_from_empty_backpack_and_rejects_other_deck(self):
        back = get_inv(self.session, INV_INVENTORY)
        back[0] = (377, 1)
        self.hold[:30] = [(377, 1)] * 30
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with (patch.object(hold, "inv_send"), patch("engine.game.inv._stackable_ids", return_value=set()),
              patch.object(hold, "mes") as message):
            bus.publish("loc_op2", 1234, session=self.session, dispatcher=None, info={"x": 6402, "z": 20})
            message.assert_not_called()
            bus.publish("loc_op2", 1234, session=self.session, dispatcher=None, info=self.loc_info)
            message.assert_called_once_with(self.session, "Your cargo hold is full.")
            self.assertEqual(back[0], (377, 1))
            message.reset_mock()
            back[0] = None
            bus.publish("loc_op2", 1234, session=self.session, dispatcher=None, info=self.loc_info)
            message.assert_called_once_with(self.session, "You have nothing suitable to deposit.")
        self.assertEqual(self.hold[30], None)
        self.assertEqual(hold._synth_sound.call_args_list, [
            call(self.session, hold.SYNTH_DEPOSIT_ALL), call(self.session, hold.SYNTH_DEPOSIT_FAIL),
        ])

    def test_stale_button_item_or_boat_binding_cannot_withdraw_or_deposit(self):
        self.hold[1] = (32435, 2)
        back = get_inv(self.session, INV_INVENTORY)
        back[0] = (377, 2)
        bus = EventBus()
        hold.register_cargo_hold(bus, self.server)
        with patch.object(hold, "inv_send"):
            self.assertTrue(bus.publish_claimable("if_buttonx", pack_combined(*hold.COMP_ITEMS),
                                                 session=self.session, obj=377, sub=1, op=1))
            self.assertTrue(bus.publish_claimable("if_buttonx", pack_combined(*hold.COMP_SIDE_ITEMS),
                                                 session=self.session, obj=32435, sub=0, op=1))
            self.session.sailing_data_slot = 1
            bus.publish("if_button", pack_combined(*hold.COMP_DEPOSITALL_INVENTORY), session=self.session)
            self.session.sailing_data_slot = 2
            self.session.open_modal_ifaces = []
            bus.publish("if_button", pack_combined(*hold.COMP_ITEMS), session=self.session, op=1, sub=1)
        self.assertEqual(self.hold[1], (32435, 2))
        self.assertEqual(back[0], (377, 2))
        self.assertEqual(self.legacy[239], (995, 11))
        self.assertIsNone(get_inv(self.session, tasks.INV_WORN)[tasks.CARGO_WORN_SLOT])
