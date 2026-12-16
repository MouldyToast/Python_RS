"""Skillmulti through the live packet registry, UI masks and player lifecycle."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.config import refs
from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS, choice_dialog
from api.player_output.dialogs_plugin import DialogsPlugin
from api.player_output.interfaces import InterfaceState
from api.player_output.ui_api import if_close, if_open_main_modal
from content.skills.cooking.cooking import COOK_QUANTITY_VARP, CookingPlugin
from content.skills.cooking.cooking_combo import CookingComboPlugin
from content.skills.cooking.gnome_cocktails import GnomeCocktailPlugin
from content.skills.cooking.milk_churning import MilkChurningPlugin
from content.skills.cooking.wine_creation import WineCreationPlugin
from content.skills.crafting.crafting import CraftingPlugin
from content.skills.fletching.fletching import FletchingPlugin
from content.skills.herblore.herblore import HerblorePlugin
from content.skills.magic.magic import MagicPlugin
from content.skills.skilling_menu import (
    PREVIOUS_SELECTION_VARP, SkillMultiConfig, SkillMultiEntry, open_skill_multi,
)
from content.skills.smithing.smithing import SmithingPlugin
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.plugin.scripts.script_context import script_context
from engine.process.player_input_process import PlayerInputProcess
from net.browser_widget_actions import BrowserWidgetActions
from net.client_encoders import resume_pause_button


class World:
    def __init__(self):
        self.bus = EventBus()
        self.packets = PacketHandlerRegistry()
        self.players = {}
        self.launcher = ProtectedAccessLauncher()
        DialogsPlugin(self.packets).startup(script_context(self.bus))

    def login(self, index):
        store = VarbitStore()
        store.defs[10670] = (100, 0, 0)
        player = Player(username=f"test{index}", player_index=index, varps=PlayerVarps(store))
        player.ui = InterfaceState()
        player.logged_in = True
        player.invs = {}
        player.player_info_state = NS()
        self.players[index] = player
        return player

    def reply(self, player, slot=0, quantity=1, component=None):
        group, child = component or refs.SKILLMULTI_ITEMS[slot]
        (opcode, _), payload = resume_pause_button(group << 16 | child, quantity)
        self.packets.get(opcode)(player, payload, self.players)


class SkillingMenuTests(TestCase):
    def setUp(self):
        self.send = self.enterContext(patch("api.player_output.ui_api._send_now"))
        self.enterContext(patch("api.player_output.output._send"))
        self.world = World()
        self.p = self.world.login(1)
        self.config = SkillMultiConfig(22, "Make", (
            SkillMultiEntry(101, "A", max_count=2),
            SkillMultiEntry(102, "B", max_count=7),
        ), events_end_at_max_count=True)
        self.complete = Mock()

    def open(self):
        return open_skill_multi(self.world.launcher, self.p, self.config, self.complete)

    def assert_closed(self, p):
        self.assertIsNone(p.active_coroutine)
        self.assertFalse(p.ui.contains_modal(270))
        self.assertNotIn(270, p.ui.events)

    def test_overlapping_skills_and_worlds_with_same_player_index(self):
        other = World()
        b, c = self.world.login(2), other.login(1)
        cooking = CookingPlugin(self.world.launcher)
        smithing = SmithingPlugin(self.world.launcher)
        crafting = CraftingPlugin(other.launcher)
        cooking._begin = Mock()
        smithing._smelt_resume = Mock()
        crafting._cut_gem = Mock()
        food = NS(cooked_id=2, raw_id=1, name="Fish")
        bar = NS(obj_id=4, name="Bar", materials=[(3, 1, "Ore")])
        gem = NS(uncut_id=5, product_ids=[(6, 1), (7, 1)], product_names=["One", "Two"])
        get_inv(self.p, INV_INVENTORY)[0] = (1, 3)
        get_inv(b, INV_INVENTORY)[0] = (3, 2)
        get_inv(c, INV_INVENTORY)[0] = (5, 4)
        smithing._smelt = [NS(obj_id=11, name="Missing", materials=[(12, 1, "Ore")]), bar]
        cooking._open_cook_menu(self.p, [food], "range")
        smithing._open_smelt(b)
        crafting._open_gem_menu(c, gem)
        self.assertNotIn(270, PAUSEBUTTON_HANDLERS)
        other.reply(c, 1, 4)
        crafting._cut_gem.assert_called_once_with(c, gem, 1, 4)
        self.assertEqual(c.varps.get_varp(PREVIOUS_SELECTION_VARP), 1)
        cooking._begin.assert_not_called()
        smithing._smelt_resume.assert_not_called()
        self.world.reply(b, 0, 28)
        smithing._smelt_resume.assert_called_once_with(b, bar, 2)
        self.world.reply(self.p, 0, 2)
        self.world.reply(self.p, 0, 2)
        cooking._begin.assert_called_once_with(self.p, food, "range", 2)
        for player in (self.p, b, c):
            self.assert_closed(player)

    def test_wrong_component_quantity_player_and_replay(self):
        self.assertTrue(self.open())
        self.assertFalse(self.open())
        self.world.reply(self.p, component=(219, 1))
        self.world.reply(self.p, 2)
        self.world.reply(self.p, 1, 8)
        self.p.logged_in = False
        self.world.reply(self.p)
        self.p.logged_in = True
        self.complete.assert_not_called()
        self.assertTrue(self.p.active_coroutine.is_suspended)
        self.world.reply(self.p, 0, 7)
        self.world.reply(self.p, 1, 1)
        self.complete.assert_called_once()
        self.assertEqual(self.complete.call_args.args[0].amount, 2)
        self.assert_closed(self.p)

    def test_movement_close_and_interface_replacement(self):
        process = PlayerInputProcess(None, None, self.world.bus, None, None)
        actions = (
            lambda: if_close(self.p, self.world.bus),
            lambda: process._apply_move_click(self.p, NS(x=3210, z=3211, key_combination=0), "walk"),
            lambda: choice_dialog(self.p, "Another", ["One", "Two"], Mock()),
            lambda: if_open_main_modal(self.p, 312),
        )
        for interrupt in actions:
            self.assertTrue(self.open())
            interrupt()
            self.assert_closed(self.p)
            self.world.reply(self.p)
            self.complete.assert_not_called()
            if_close(self.p, self.world.bus)

    def test_logout_and_reconnect_do_not_share_a_suspension(self):
        self.open()
        old = self.p
        self.p = self.world.login(1)
        self.open()
        self.world.reply(old)
        self.complete.assert_not_called()
        self.world.bus.publish_unbound("session_logout", session=old)
        self.assert_closed(old)
        self.world.reply(self.p, 1, 0)
        self.complete.assert_called_once()
        self.assertEqual(self.complete.call_args.args[0].amount, 1)

    def test_empty_filtered_and_unavailable_entries(self):
        hidden = SkillMultiEntry(10, "Empty", max_count=0)
        entries = (hidden, self.config.entries[0])
        self.config = SkillMultiConfig(22, "Make", (hidden,))
        self.assertFalse(self.open())
        self.send.assert_not_called()
        self.config = SkillMultiConfig(22, "Make", entries)
        self.open()
        self.world.reply(self.p)
        self.assertIs(self.complete.call_args.args[0].entry, entries[1])
        self.config = SkillMultiConfig(22, "Make", entries, show_unavailable=True)
        self.open()
        self.world.reply(self.p)
        self.assertEqual(self.complete.call_args.args[0].amount, 0)

    def test_browser_replays_real_mount_event_and_close_packets(self):
        browser = BrowserWidgetActions()
        names = {"IF_OPENSUB": "if_open_sub", "IF_SETEVENTS": "if_set_events_v2",
                 "IF_CLOSESUB": "if_close_sub"}

        def record(player, opcode, payload, label):
            name = names.get(label.split("(")[0])
            if name:
                browser.record(name, payload)

        self.send.side_effect = record
        self.open()
        uid = 270 << 16 | refs.SKILLMULTI_ITEMS[1].child
        self.assertTrue(browser.allows_resume(uid, 7))
        self.assertFalse(browser.allows_resume(uid, 8))
        self.assertFalse(browser.allows_resume(uid + 1, 1))
        self.world.reply(self.p, 1, 7)
        self.assertFalse(browser.allows_resume(uid, 7))

    def test_cooking_remembers_quantity_without_sending_server_varp_on_login(self):
        cook = CookingPlugin(self.world.launcher)
        cook._begin = Mock()
        food = NS(raw_id=1, cooked_id=2, name="Fish")
        with patch("content.skills.skilling_menu.run_client_script") as scripts:
            get_inv(self.p, INV_INVENTORY)[0] = (1, 5)
            cook._open_cook_menu(self.p, [food], "fire")
            self.assertEqual(scripts.call_args.args[4:], (5, 2, *([-1] * 17), 5))
            self.world.reply(self.p, 0, 3)
            saved = self.p.to_save_dict()
            player = self.world.login(1)
            CharacterApplier().apply_varps(player, saved)
            self.assertEqual(player.varps.get_varp(COOK_QUANTITY_VARP), 3)
            self.assertNotIn(COOK_QUANTITY_VARP, player.varps.dirty)
            get_inv(player, INV_INVENTORY)[0] = (1, 4)
            cook._open_cook_menu(player, [food], "fire")
            self.assertEqual(scripts.call_args.args[-1], 3)
            self.world.reply(player, 0, 4)
            self.assertEqual(player.varps.get_varp(COOK_QUANTITY_VARP), 0)
            self.assertNotIn(COOK_QUANTITY_VARP, player.varps.dirty)

    def test_skill_callbacks_receive_only_their_selected_recipe(self):
        launcher = self.world.launcher
        combo = CookingComboPlugin(launcher)
        cocktail = GnomeCocktailPlugin(launcher)
        churn = MilkChurningPlugin(launcher)
        wine = WineCreationPlugin(launcher)
        herb = HerblorePlugin(launcher)
        fletch = FletchingPlugin(launcher)
        magic = MagicPlugin(launcher)
        product = NS(product_id=42, product=42, name="Test", combo=NS(mode=22),
                     cocktail=NS(name="Mix"), button_id=42, grapes_id=1, unfermented_id=42)
        combo._max_makes = Mock(return_value=3)
        cocktail._cocktails = [product]
        churn._ids = [1, 2, 3, 4]
        churn._names = ["Milk", "Cream", "Butter", "Cheese"]
        wine._jug_id = 2
        inv = get_inv(self.p, INV_INVENTORY)
        inv[0], inv[1] = (1, 3), (2, 3)
        herb._item_name = fletch._obj_name = magic._obj_name = str
        cases = (
            (combo, "_begin", combo._open_make_menu, ([product],), (product, 2)),
            (cocktail, "_mix", cocktail._on_mix_op, (), (product,)),
            (churn, "_begin", churn._on_churn_op, (), (1, 2)),
            (wine, "_begin", wine._open_wine_menu, (product,), (product, 2)),
            (herb, "_begin_complex", herb._open_complex_menu, (product, 3), (product, 2)),
            (fletch, "_menu_resume", fletch._open_multi_menu, ([product], 22, "log_cut"),
             ("log_cut", (product,), 2)),
            (magic, "_menu_resume", magic._open_menu, ("Enchant", 19, [42], ("bolt", [product])),
             ("bolt", product, 2)),
        )
        for skill, handler, show, args, expected in cases:
            with self.subTest(skill=type(skill).__name__), patch.object(skill, handler) as callback:
                show(self.p, *args)
                self.world.reply(self.p, 0, 2)
                callback.assert_called_once_with(self.p, *expected)
                self.assert_closed(self.p)
