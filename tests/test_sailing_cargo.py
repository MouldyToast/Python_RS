import unittest
from types import SimpleNamespace
from unittest.mock import DEFAULT, Mock, patch

from api.account.character.character_data import parse_invs
from api.sailing.cargo import cargo_inventory_id
from content.skills.sailing import sailing_cargo_hold as hold, sailing_tasks as tasks
from engine.game.inv import INV_INVENTORY, get_inv


class SailingCargoTests(unittest.TestCase):
    def setUp(self):
        self.session = SimpleNamespace(username="rider", invs={}, varps=Mock(), player_info_state=Mock())
        self.session.varps.get_varbit.return_value = 0
        self.legacy = get_inv(self.session, cargo_inventory_id(self.session))
        self.legacy[239] = (995, 11)
        self.session.sailing_data_slot = 2
        self.session.sailing_boat = object()
        self.hold = get_inv(self.session, cargo_inventory_id(self.session))
        self.server = SimpleNamespace()

    def test_open_binds_slot_two_before_sending_its_inventory(self):
        with (
            patch("api.player_output.output._flush_varps"),
            patch.multiple(hold, inv_send=DEFAULT, _synth_sound=DEFAULT,
                           if_open_main_side_pair=DEFAULT, if_set_events=DEFAULT,
                           if_set_text=DEFAULT, run_client_script=DEFAULT) as mocks,
        ):
            hold.open_cargo_hold(self.session, self.server)
        self.session.varps.set_varp.assert_called_once_with(hold.VARP_CARGOHOLD_INV, 964)
        mocks["inv_send"].assert_called_once_with(self.session, self.hold, force_full=True, other=True)
        self.assertEqual(self.hold.size, 240)
        saved = parse_invs({"invs": [
            {"type": 963, "objs": [{"slot": 239, "obj": 995, "count": 11}]},
            {"type": 964, "objs": [{"slot": 239, "obj": 995, "count": 5}]},
        ]})
        self.assertEqual([(inv.inv_id, inv.rows[0].count) for inv in saved], [(963, 11), (964, 5)])

    def test_withdraw_x_reply_after_boat_switch_does_not_touch_either_hold(self):
        self.hold[0] = (995, 8)
        self.legacy[0] = (995, 20)
        with patch.object(hold, "count_dialog") as dialog:
            hold._on_main_withdraw(self.session, self.server, op=5, sub=0)
        self.session.sailing_data_slot = 1
        dialog.call_args.args[2](5)
        self.assertEqual(self.hold[0], (995, 8))
        self.assertEqual(self.legacy[0], (995, 20))
        self.assertTrue(get_inv(self.session, INV_INVENTORY).is_empty())

    def test_carried_crate_is_stored_before_its_delayed_message(self):
        crate_id = min(tasks.ALL_CARGO_OBJ_IDS)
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

    def test_courier_crate_withdraw_uses_the_clicked_slot_on_the_active_boat(self):
        crate_id = min(tasks.ALL_CARGO_OBJ_IDS)
        self.legacy[1] = (crate_id, 1)
        self.hold[0], self.hold[1] = (crate_id, 1), (crate_id, 1)
        with (
            patch("api.player_output.output._flush_varps"),
            patch("api.player_output.output._synth_sound"),
            patch("api.player_output.ui_api._close_sub"),
            patch("engine.game.inv.inv_send"),
            patch.object(tasks, "_refresh_appearance"),
        ):
            hold._on_main_withdraw(self.session, self.server, op=1, sub=1)
        self.assertEqual(self.legacy[1], (crate_id, 1))
        self.assertEqual(self.hold[0], (crate_id, 1))
        self.assertIsNone(self.hold[1])
        worn = get_inv(self.session, tasks.INV_WORN)
        self.assertEqual(worn[tasks.CARGO_WORN_SLOT], (crate_id, 1))
