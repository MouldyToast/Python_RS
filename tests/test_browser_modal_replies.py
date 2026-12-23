"""Browser replies replaying actual server grants through revision 243 input."""
import asyncio
import json
import os
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock

from api.config.refs import components, interfaces, varps
from api.parsers.sym_resolve import resolve_sym
from api.player_output import dialogs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import MAINMODAL, if_close_sub, if_open_main, if_set_events
from content.interfaces import item_picker
from engine.game.player_queue import delay, process_queues, process_timers
from engine.packet_handler_registry import PacketHandlerRegistry
from net import client_encoders
from net.browser_server import _UI_PACKET_TYPES, relay_input
from net.browser_widget_actions import BrowserWidgetActions
from net.interface_codecs import pack_combined
from tests.bank_fixture import BankPacketTestCase
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class BrowserModalReplies(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.player.logged_in = True
        self.inputs.packet_registry = PacketHandlerRegistry()
        dialogs.register_dialog_packets(self.bus, self.inputs.packet_registry)
        self.ui = BrowserWidgetActions()
        self.forwarded = []

    def record(self):
        for packet, payload in self.output:
            if kind := _UI_PACKET_TYPES.get(packet[0]):
                self.ui.record(kind, payload, self.player)
        self.output.clear()

    async def if_buttonx(self, *args):
        self.forwarded.append(args)
        self.packet(client_encoders.if_buttonx(*args))

    async def resume_pause_button(self, *args):
        self.forwarded.append(args)
        self.packet(client_encoders.resume_pause_button(*args))

    async def resume_countdialog(self, amount):
        self.forwarded.append(amount)
        self.packet(client_encoders.resume_countdialog(amount))

    def send(self, *messages):
        async def stream():
            for message in messages:
                yield json.dumps(message)
        asyncio.run(relay_input(stream(), self, self.player, self.server, self.ui))

    def test_skillmulti_quantity_and_close_before_callback(self):
        def select(player, recipe, amount):
            self.assertIsNone(player.pending_skill_menu)
            answers.append((recipe, amount))

        answers = []
        reply = dict(type="resume_pause_button", uid=pack_combined(*components.skillmulti_a), slot=1)
        for slot, amount in ((1, 1), (0, 1), (28, 5)):
            dialogs.skill_menu(self.player, mode=0, title="Make?",
                               options=[dialogs.SkillOption(item_id=50, label="Bow", recipe="bow", max_quantity=5)],
                               on_select=select)
            self.record()
            self.send(dict(reply, slot=29), dict(reply, uid=reply["uid"] + 1))
            self.assertIsNotNone(self.player.pending_skill_menu)
            self.send(dict(reply, slot=slot), dict(reply, slot=slot))
            self.assertEqual(answers.pop(), ("bow", amount))
            self.assertEqual(answers, [])
            self.record()
            self.assertFalse(self.ui.contains_modal(270))
        self.send(reply)
        self.assertEqual(answers, [])

    def test_granted_main_selection_consumes_once_even_under_protection(self):
        from content.skills.construction.construction import ROOM_LIST

        select = Mock()
        dialogs.register_modal_selection(self.bus, ROOM_LIST, select)
        reply = dict(type="resume_pause_button", uid=pack_combined(*ROOM_LIST), slot=1)
        for ticks in (0, 2):
            if_open_main(self.player, ROOM_LIST[0], data="current")
            if_set_events(self.player, ROOM_LIST, 1, 2, IfEvent.PauseButton)
            self.record()
            delay(self.player, ticks)
            self.send(dict(reply, slot=3), dict(reply, uid=reply["uid"] + 1))
            self.assertTrue(self.player.open_modal_ifaces)
            self.send(reply, reply)
            self.assertFalse(self.player.open_modal_ifaces)
        select.assert_called_once_with(self.player, "current", 1)

    def test_static_make_quantity_requires_live_main_modal(self):
        dialogs.bind_make_quantity(self.bus, "smithing")
        if_open_main(self.player, interfaces.smithing)
        self.record()
        uid = pack_combined(*resolve_sym("component_tuple", "smithing:make_5"))
        click = dict(type="widget_action", uid=uid, op=1)
        self.send(dict(click, slot=0), dict(click, op=2), click)
        self.assertEqual(self.player.varps.get_varp(varps.makexcrafting), 5)
        if_close_sub(self.player, MAINMODAL)
        self.send(click)
        self.assertEqual(self.forwarded, [(uid, 1, -1, -1)])

    def test_configured_picker_precedes_item_and_plain_handlers(self):
        item_picker.ItemPickerScript().startup(self.bus, self.server)
        uid = pack_combined(*item_picker.CANVAS)
        fallback = Mock()
        self.bus.subscribe("if_buttonx", uid, fallback)
        self.bus.subscribe("if_button", uid, fallback)
        item_picker.open_picker(self.player, self.server, "Shark")
        self.record()
        click = dict(type="widget_action", uid=uid, op=1, slot=0, itemId=385)
        self.send(click)
        self.assertFalse(self.forwarded)
        for _ in range(2):
            process_queues(self.player)
            process_timers(self.player)
        self.record()
        self.send(dict(click, slot=500), dict(click, op=9), dict(click, itemId=995), click)
        self.assertEqual(self.backpack[0], (385, 1))
        fallback.assert_not_called()
        self.player.ui.clear_events(item_picker.CANVAS[0])
        self.send(click)
        self.assertEqual(len(self.forwarded), 2)

    def test_static_confirmation_shares_button_validation(self):
        answer = Mock()
        dialogs.register_modal_confirmation(self.bus, (326, 97), (326, 99), answer)
        if_open_main(self.player, interfaces.teleport_other, data="offer")
        self.record()
        uid = 326 << 16 | 97
        reply = dict(type="resume_pause_button", uid=uid, slot=-1)
        self.send(dict(reply, slot=0), dict(reply, uid=uid + 1))
        self.assertFalse(self.forwarded)
        delay(self.player, 1)
        self.send(reply)
        answer.assert_not_called()
        delay(self.player, 0)
        self.send(reply, dict(type="widget_action", uid=uid, op=1))
        answer.assert_called_once_with(self.player, "offer")
        self.assertFalse(self.player.open_modal_ifaces)

    def test_bank_tutorial_overlay_can_page_and_close_but_cannot_withdraw(self):
        from content.interfaces.bank import bank, bank_tutorial as tutorial

        self.server.dumps_loader = self.loader
        bank.BankOpenScript().startup(self.bus, self.server)
        self.bank[0] = (995, 100)
        self.open()
        self.record()
        self.send(dict(type="widget_action", uid=pack_combined(*components.bankmain_bank_tut),
                       op=1, requestId=1, mountId=self.ui.mount_id))
        self.record()
        self.assertTrue(self.player.main_modal_read_only)
        self.send(dict(type="widget_action", uid=pack_combined(*components.bankmain_items),
                       op=1, slot=0, itemId=995, requestId=2, mountId=self.ui.mount_id))
        self.assertEqual(self.bank[0], (995, 100))
        self.send(dict(type="widget_action", uid=pack_combined(*tutorial.COMP_HIGHLIGHT_NEXT),
                       slot=tutorial.HIGHLIGHT_BUTTON_SUB, op=1))
        self.assertEqual(self.player.varps.get_varbit(tutorial.VARBIT_HINT_STEP), 1)
        reply = dict(type="resume_pause_button", uid=pack_combined(*tutorial.COMP_HIGHLIGHT_PAUSE), slot=-1)
        self.send(reply, reply)
        self.assertFalse(self.player.main_modal_read_only)
        self.assertEqual(len(self.forwarded), 3)

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_cache_skillmulti_script_to_native_callback(self):
        from playwright.sync_api import sync_playwright
        from tests.test_web_inventory import packet
        from tools.profile_terrain_draw import cache_server

        select = Mock()
        dialogs.skill_menu(self.player, mode=0, title="Make?",
                           options=[dialogs.SkillOption(item_id=50, label="Bow", recipe="bow", max_quantity=1)],
                           on_select=select)
        packets = [packet(kind, payload) for prot, payload in self.output
                   if (kind := _UI_PACKET_TYPES.get(prot[0]))]
        self.record()
        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get("PYTHON_RS_CHROMIUM"))
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                replies = page.evaluate("""async packets => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { WidgetActionRouter } = await import("/game/widgets/WidgetActionRouter.js");
                    const { sendResumePauseButton } = await import("/network/serverConnection/outgoing/widgets.js");
                    const client = new OsrsClient();
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    client.widgetManager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 96, groupId:162, mode:1});
                    const sent = [];
                    const socket = {readyState:WebSocket.OPEN, send:msg => sent.push(JSON.parse(msg))};
                    client.sendResumePauseButton = (...args) => sendResumePauseButton(socket, ...args);
                    for (const p of packets) await client.applyServerPacket(p, performance.now(), 1);
                    client.stopClientTickLoop();
                    const router = new WidgetActionRouter(client, () => socket);
                    await router.handleWidgetAction(client.widgetManager.getWidgetByUid((270 << 16) | 15), 1);
                    return sent;
                }""", packets)
            finally:
                browser.close()
        self.assertEqual(replies, [dict(type="resume_pause_button", uid=270 << 16 | 15, slot=1)])
        self.send(*replies)
        select.assert_called_once_with(self.player, "bow", 1)

    def test_make_x_uses_the_current_count_prompt_once(self):
        dialogs.bind_make_quantity(self.bus, "crafting_gold")
        if_open_main(self.player, interfaces.crafting_gold)
        self.record()
        uid = pack_combined(*resolve_sym("component_tuple", "crafting_gold:make_x"))
        self.send(dict(type="widget_action", uid=uid, op=1))
        self.record()
        reply = dict(type="resume_countdialog", promptId=self.ui.prompt_id, amount=40)
        self.send(dict(reply, promptId=self.ui.prompt_id - 1, amount=3), reply, dict(reply, amount=1))
        self.assertEqual(self.player.varps.get_varp(varps.makexcrafting), 28)
        self.assertEqual(self.forwarded, [(uid, 1, -1, -1), 40])

    def test_paired_shop_uses_item_handler_and_both_mounts(self):
        from api.mechanics.shop_stock import ShopStock
        from api.sailing.boat_shop import INV_SHIPYARD_SHOP
        from content.skills.sailing import sailing_shipyard

        item_picker.ItemPickerScript().startup(self.bus, self.server)
        sailing_shipyard._register_supply_shop(self.bus, self.server)
        self.server.obj_types = {4819: SimpleNamespace(cost=2)}
        stock = ShopStock(INV_SHIPYARD_SHOP, 5, [(4819, 1000)], self.server.obj_types,
                          sells_at=1300, buys_at=500)
        self.server.sailing_content = SimpleNamespace(shops=SimpleNamespace(supplies=stock))
        self.server.tick = 2
        self.server._players = {1: self.player}
        self.backpack[0] = (995, 100)
        self.bus.publish("npc_op3", sailing_shipyard.NPC_SHIPYARD_MANAGER_VIS, session=self.player)
        self.record()
        buy = dict(type="widget_action", uid=pack_combined(*item_picker.CANVAS), slot=1, op=2, itemId=4819)
        self.send(dict(buy, slot=0), buy)
        self.assertEqual(stock.counts[4819], 999)
        self.ui.close_modal(interfaces.shopside)
        self.send(buy)
        self.assertEqual(len(self.forwarded), 1)
