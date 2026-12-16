"""Revision-243 chat pages through the native input and browser event paths."""
from unittest import TestCase
from api.player.ui.interface_events import IfCloseSub
from unittest.mock import Mock, patch

from api.config.refs import components, interfaces
from api.inv_plugin.combat_equipment_ops import _confirm_destroy, drop_or_destroy
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import IfEvent
from content.items.warped_sceptre import BUSY_VARBIT, WarpedSceptre
from content.skills.construction.rooms import portal_nexus
from engine.game.entity.pathing_entity import resume_active_coroutine
from engine.game.inv import INV_INVENTORY, get_inv
from engine.game.item import item_stack
from engine.game.entity.pathing_entity import delay
from net.browser_widget_actions import BrowserWidgetActions
from net.interface_codecs import decode_pause_button, pack_combined
from tests.dialog_world import World


class ProtectedDialogTests(TestCase):
    def setUp(self):
        self.world = World()
        self.player = self.world.login(1)
        self.browser = BrowserWidgetActions()
        self.send = self.enterContext(patch("api.player_output.ui_api._send_now", side_effect=self.record))
        self.enterContext(patch("api.player_output.output._send", self.send))

    def record(self, player, prot, payload, label):
        if player is self.player:
            name = label.split("(")[0]
            packets = {"IF_OPENSUB": "if_open_sub", "IF_CLOSESUB": "if_close_sub",
                       "IF_SETEVENTS": "if_set_events_v2"}
            if name in packets:
                self.browser.record(packets[name], payload)

    def answer(self, component, sub=-1):
        self.world.reply(self.player, component=component, quantity=sub)

    def assert_closed(self, player):
        self.assertIsNone(player.active_coroutine)
        self.assertNotIn(pack_combined(*components.chatbox_chatmodal), player.ui.modals)

    def test_each_page_requires_exact_component_and_enabled_slot(self):
        p = self.player
        cases = (
            (dialogs.mesbox, ("Welcome",), components.messagebox_continue, -1, 0),
            (dialogs.player_dialogue, ("Hello",), components.chat_right_continue, -1, 1),
            (dialogs.npc_dialogue, (101, "Guard", "Stop"), components.chat_left_continue, -1, 0),
            (dialogs.item_statement, (42, "Done"), components.objectbox_universe, 0, -1),
            (dialogs.item_statement, (42, "Done"), components.objectbox_universe, 1, 2),
            (dialogs.double_item_statement, (42, 43, "Done"), components.objectbox_double_pausebutton, -1, 0),
        )
        for show, args, component, valid, invalid in cases:
            with self.subTest(page=show.__name__, sub=valid):
                callback = Mock()
                self.assertTrue(show(p, *args, callback))
                group, child = component
                uid = pack_combined(*component)
                self.assertNotIn(group, dialogs.PAUSEBUTTON_HANDLERS)
                self.assertTrue(self.browser.allows_resume(uid, valid))
                self.assertFalse(self.browser.allows_resume(uid, invalid))
                self.answer(component, invalid)
                self.assertTrue(p.active_coroutine.is_suspended)
                # ProtectedAccess loses the page on an enabled but unexpected component.
                p.ui.events.add(group, child + 1, valid, valid, IfEvent.PauseButton)
                self.answer((group, child + 1), valid)
                self.assert_closed(p)
                self.answer(component, valid)
                callback.assert_not_called()
                self.assertTrue(show(p, *args, callback))
                self.answer(component, valid)
                self.answer(component, valid)
                callback.assert_called_once_with()
                self.assert_closed(p)
                self.assertNotIn(group, p.ui.events)
                self.assertFalse(self.browser.allows_resume(uid, valid))

    def test_negative_one_is_the_only_null_subcomponent(self):
        self.assertEqual(decode_pause_button(bytes.fromhex("0500a6037fff")), (934, 5, -1))
        self.assertEqual(decode_pause_button(bytes.fromhex("0500a6037eff")), (934, 5, 65534))

    def test_same_coroutine_can_pause_on_multiple_pages(self):
        seen = []

        def interaction(access):
            yield from access.chat_npc(42, "Guard", "Hello", 567)
            seen.append((yield from access.choice("Continue?", ["Yes", "No"])))
            yield from access.objbox(123, "Finished")
            seen.append("done")

        self.assertTrue(self.world.launcher.launch(self.player, interaction))
        original = self.player.active_coroutine
        self.answer(components.chat_left_continue)
        self.assertIs(original, self.player.active_coroutine)
        self.answer(components.chatmenu_options, 3)
        self.answer(components.chatmenu_options, 0)
        resume_active_coroutine(self.player, "not a pause button")
        self.assertEqual(seen, [])
        self.answer(components.chatmenu_options, 2)
        self.assertEqual(seen, [2])
        self.answer(components.objectbox_universe, 1)
        self.assertEqual(seen, [2, "done"])
        self.assert_closed(self.player)

    def test_chained_callback_preserves_next_modal_and_rejects_old_page(self):
        result = Mock()
        p = self.player
        dialogs.mesbox(p, "Read this", lambda: dialogs.choice_dialog(p, "Choose", ["A", "B"], result))
        original = p.active_coroutine
        self.answer(components.messagebox_continue)
        self.assertIsNot(p.active_coroutine, original)
        self.assertFalse(original.is_suspended)
        self.answer(components.messagebox_continue)
        self.assertTrue(p.ui.contains_modal(interfaces.chatmenu))
        self.answer(components.chatmenu_options, 2)
        result.assert_called_once_with(2)
        self.assert_closed(p)

    def test_closing_a_main_modal_releases_access_for_the_next_prompt(self):
        p = self.player
        ui_api.if_open_main_modal(p, 212)
        self.assertFalse(dialogs.mesbox(p, "Blocked"))
        ui_api.close_modals(p)
        self.assertTrue(dialogs.mesbox(p, "Next"))
        self.answer(components.messagebox_continue)
        self.assert_closed(p)

    def test_close_all_rejects_a_listener_mounting_a_replacement(self):
        p = self.player
        ui_api.if_open_main_modal(p, 212)
        self.world.bus.subscribe_keyed(IfCloseSub, 212, lambda event: ui_api.if_open_main_modal(event.player, 312))
        with self.assertRaisesRegex(RuntimeError, "Could not close all modals"):
            ui_api.if_close_modals(p, self.world.bus)
        self.assertTrue(p.ui.contains_modal(312))
        self.assertEqual(list(p.ui.modals.values()), [312])

    def test_logout_reconnect_movement_and_delayed_continuations(self):
        old = self.player
        invalid = Mock()
        dialogs.item_statement(old, 42, "Read", invalid)
        self.player = self.world.login(1)
        self.world.reply(old, component=components.objectbox_universe, quantity=1)
        old.logged_in = False
        self.send.reset_mock()
        self.world.bus.publish_unbound("session_logout", session=old)
        self.send.assert_not_called()
        self.assert_closed(old)
        p = self.player
        dialogs.mesbox(p, "Wait", invalid)
        ui_api.clear_pending_action(p, self.world.bus)
        self.answer(components.messagebox_continue)
        dialogs.mesbox(p, "Wait", invalid)
        delay(p, 1)
        self.answer(components.messagebox_continue)
        invalid.assert_not_called()
        self.assert_closed(p)
        self.assertFalse(dialogs.mesbox(p, "Busy", invalid))

    def test_destroy_choice_bound_to_exact_inventory_entry_and_world(self):
        other = World()
        p, q = self.player, other.login(1)
        a, b = get_inv(p, INV_INVENTORY), get_inv(q, INV_INVENTORY)
        a[0], b[0] = item_stack(42, 1, {"id": 1}), item_stack(42, 1, {"id": 2})
        ctx, ctx2 = Mock(), Mock()
        button = components.confirmdestroy_universe
        with patch("api.player_output.output._send_inv") as send:
            drop_or_destroy(ctx, p, 0, destroy=True)
            drop_or_destroy(ctx2, q, 0, destroy=True)
            self.answer(button, 2)
            self.assertTrue(self.browser.allows_resume(pack_combined(*button), 1))
            self.answer(button, 0)
            self.assertIsNotNone(a[0])
            self.assert_closed(p)
            other.reply(q, component=button, quantity=1)
            self.assertIsNone(b[0])
            send.assert_called_once_with(q, INV_INVENTORY, b)
            ctx.equipment.name.assert_not_called()
            ctx2.equipment.name.assert_called_once_with(42)
            drop_or_destroy(ctx, p, 0, destroy=True)
            replacement = item_stack(42, 1, {"id": 3})
            a[0] = replacement
            self.answer(button, 1)
            self.assertIs(a[0], replacement)
            self.assertEqual(send.call_count, 1)

    def test_custom_confirmation_follows_original_item_and_runs_once(self):
        p = self.player
        inv = get_inv(p, INV_INVENTORY)
        item = inv[0] = item_stack(42, 1, {"id": 4})
        finish = Mock()
        _confirm_destroy(Mock(), p, 0, 42, 1, confirm=finish)
        inv[0], inv[3] = None, item
        self.answer(components.confirmdestroy_universe, 1)
        self.answer(components.confirmdestroy_universe, 1)
        finish.assert_called_once_with(p, inv, 3, item)

    def test_busy_flag_is_cleared_when_an_item_statement_is_replaced(self):
        p = self.player
        p.varps.store.defs[BUSY_VARBIT] = (120, 0, 0)
        service = WarpedSceptre(Mock())
        service.item_statement(p, (42, 1), "Updated")
        self.assertEqual(p.varps.get_varbit(BUSY_VARBIT), 1)
        dialogs.mesbox(p, "Next")
        self.assertEqual(p.varps.get_varbit(BUSY_VARBIT), 0)
        self.answer(components.messagebox_continue)
        self.assert_closed(p)

    def test_amulet_choices_keep_the_player_that_opened_them(self):
        p = self.player
        for name, coords, varbit in (("xeric", portal_nexus._XERIC_COORDS, portal_nexus._VB_XERIC),
                                     ("digsite", portal_nexus._DIGSITE_COORDS, portal_nexus._VB_DIGSITE)):
            with self.subTest(name=name), patch.object(portal_nexus, "standard_teleport") as teleport:
                getattr(portal_nexus, f"_{name}_op2")(p)
                self.answer(components.chatmenu_options, 2)
                self.assertEqual(teleport.call_args.args, (p, *coords[2]))
                p.varps.store.defs[varbit] = (200, 0, 3)
                getattr(portal_nexus, f"_{name}_op3")(p)
                self.answer(components.chatmenu_options, 1)
                self.assertEqual(p.varps.get_varbit(varbit), 1)
