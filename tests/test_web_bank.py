"""Replay native bank grants, then take browser input through revision 243."""
import asyncio
import json
from unittest.mock import patch

from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_close
from content.interfaces.bank import bank
from net import client_encoders, interface_codecs
from net.browser_server import _UI_PACKET_TYPES, relay_input
from net.browser_widget_actions import BrowserWidgetActions
from tests.bank_fixture import BankPacketTestCase


GRID = 12 << 16 | 12
SIDE = 15 << 16 | 3


class BrowserBankTests(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.player.logged_in = True
        self.server.dumps_loader = self.loader
        self.enterContext(patch("engine.game.inv._STACKABLE", None))
        bank.BankOpenScript().startup(self.bus, self.server)
        self.bank[0] = (995, 100)
        self.backpack[0] = (995, 5)
        self.mirror = BrowserWidgetActions()
        self.forwarded = []
        self.reopen()

    def reopen(self):
        self.output.clear()
        self.open()
        for packet, payload in self.output:
            if kind := _UI_PACKET_TYPES.get(packet[0]):
                self.mirror.record(kind, payload, self.player)

    async def if_buttonx(self, *args):
        self.forwarded.append(args)
        self.packet(client_encoders.if_buttonx(*args))

    def send(self, *messages):
        async def stream():
            for msg in messages:
                yield json.dumps(msg)
        asyncio.run(relay_input(stream(), self, self.player, self.server, self.mirror))

    def action(self, **args):
        return dict(dict(type="widget_action", uid=GRID, op=1, slot=0, itemId=995,
                         mountId=self.mirror.mount_id, requestId=1), **args)

    def test_round_trip_and_replay(self):
        click = self.action()
        self.send(click, click)
        self.assertEqual((self.bank[0], self.backpack[0]), ((995, 99), (995, 6)))
        self.send(self.action(uid=SIDE, op=2, requestId=2))
        self.assertEqual((self.bank[0], self.backpack[0]), ((995, 100), (995, 5)))
        self.assertEqual(len(self.forwarded), 2)

    def test_only_a_fresh_bank_open_resets_note_withdrawal(self):
        note = refs.varbits.bank_withdrawnotes
        self.send(self.action(uid=12 << 16 | refs.components.bankmain_note.child, slot=-1, itemId=-1))
        self.assertEqual(self.player.varps.get_varbit(note), 1)
        self.reopen()
        self.assertEqual(self.player.varps.get_varbit(note), 1)
        if_close(self.player)
        self.reopen()
        self.assertEqual(self.player.varps.get_varbit(note), 0)

    def test_invalid_items_permissions_and_lifecycle(self):
        for n, change in enumerate([dict(itemId=4151), dict(itemId=True), dict(itemId=-1),
                                    dict(slot=-1), dict(slot=1410), dict(slot=1), dict(uid=GRID+1),
                                    dict(uid=SIDE, slot=28), dict(op=12), dict(op=33), dict(op=True),
                                    dict(subOpId=1), dict(mountId=False)], 1):
            self.send(self.action(requestId=n, **change))
        self.mirror.record("if_set_events_v2", interface_codecs.set_events(12, 12, 0, 0, IfEvent.Op2))
        self.send(self.action(requestId=20))
        self.player.ui.set_events(12, 12, 0, 0, IfEvent.Op1)
        self.send(self.action(requestId=21, op=2))
        self.mirror.record("if_open_sub", interface_codecs.open_sub(301, 161, 74, 0))
        self.send(self.action(uid=SIDE, op=2, requestId=22))
        stale = self.action(requestId=23)
        if_close(self.player)
        self.send(stale)
        self.reopen()
        self.send(stale)
        self.player.main_modal_read_only = True
        self.send(self.action(requestId=24))
        self.assertEqual(self.forwarded, [])

    async def if_buttond(self, *args, target_uid):
        self.forwarded.append(args)
        self.packet(client_encoders.if_buttond(*args, target_uid=target_uid))

    async def resume_countdialog(self, amount):
        self.forwarded.append(amount)
        self.packet(client_encoders.resume_countdialog(amount))

    def test_drag_snapshot_and_cross_component_target(self):
        self.bank[1] = (1511, 1)
        drag = dict(type="widget_drag", mountId=self.mirror.mount_id, sourceWidgetId=GRID, sourceSlot=0,
                    sourceItemId=995, targetWidgetId=GRID, targetSlot=1, targetItemId=1511)
        for i, change in enumerate([dict(sourceSlot=-1), dict(targetSlot=1410), dict(sourceItemId=1511),
                                    dict(targetItemId=995), dict(targetWidgetId=SIDE), dict(targetSlot=True)], 1):
            self.send(dict(drag, requestId=i, **change))
        self.assertFalse(self.forwarded)
        move = dict(drag, requestId=7)
        self.send(move, move, dict(move, requestId=8))
        self.assertEqual(self.bank.slots[:2], [(1511, 1), (995, 100)])
        self.assertEqual(len(self.forwarded), 1)
        tabs = 12 << 16 | 10
        self.send(dict(drag, requestId=9, sourceSlot=1, targetWidgetId=tabs, targetSlot=11, targetItemId=-1))
        self.assertEqual(self.bank.slots[:2], [(995, 100), (1511, 1)])
        self.send(self.action(uid=tabs, slot=11, requestId=10))
        from api.bank.bank_storage import VARBIT_CURRENT_TAB
        self.assertEqual(self.player.varps.get_varbit(VARBIT_CURRENT_TAB), 1)

    def test_amount_is_bound_to_the_original_prompt_and_stack(self):
        def ask(request):
            self.output.clear()
            self.send(self.action(op=6, requestId=request))
            for packet, payload in self.output:
                if kind := _UI_PACKET_TYPES.get(packet[0]):
                    self.mirror.record(kind, payload, self.player)
            self.assertIsNotNone(self.player.pending_input)
            return dict(type="resume_countdialog", promptId=self.mirror.prompt_id, amount=17)

        stale = ask(1)
        valid = ask(2)
        self.send(stale, dict(valid, amount=True), dict(valid, amount=1 << 31))
        self.assertEqual(self.bank[0], (995, 100))
        self.send(valid, valid)
        self.assertEqual(self.forwarded.count(17), 1)
        self.assertEqual((self.bank[0], self.backpack[0]), ((995, 83), (995, 22)))
        replaced = ask(3)
        self.bank[0] = (1511, 1)
        self.send(replaced)
        self.assertEqual(self.bank[0], (1511, 1))
        self.assertEqual(self.backpack[0], (995, 22))

    def test_wrong_session_and_replaced_container(self):
        other, _ = self.new_player("Other")
        other.open_modal_ifaces = [12, 15]
        self.assertFalse(self.mirror.accept_request(self.action(), other))
        self.player.main_modal_inventories.clear()
        self.send(self.action())
        self.assertFalse(self.forwarded)
