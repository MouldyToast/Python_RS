"""Verify the main interface plugins are still discovered and wired after moving."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.config.refs import components
from api.player_output.interfaces import InterfaceState
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.parsers import sym_resolve
from content.interfaces import item_picker
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import (bank, bank_fillers, bank_incinerator, bank_looting_bag,
                                    bank_placeholders, bank_settings, bank_storage_popup,
                                    bank_tabs, bank_tutorial, bank_worn, deposit_box,
                                    group_storage, slot_locks)
from content.interfaces.tournament_supplies import tournament_supplies
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.packet_handler_registry import PacketHandlerRegistry
from net.protocol_defs_r243 import ClientProt
from tests.fixtures import loaded_dumps


class InterfaceContentDiscoveryTest(unittest.TestCase):
    def test_interface_plugins_register_their_handlers(self):
        server = SimpleNamespace(
            dumps_loader=loaded_dumps(), music=Mock(),
            packet_registry=PacketHandlerRegistry(),
            combat_system=SimpleNamespace(
                equipment=object(), equip_ctx=object(), npc_combat=object(),
                inv_comp=components.inventory_items[:2], worn_slot_comps={}, equipment_slot_comps={3: (84, 13)},
                autocast_slot_to_child={}, seq_durations=object(),
            ),
            gameframe=object(),
            magic_spell_registry=SimpleNamespace(combat_spells=lambda: []),
            persistence_registry=PersistenceRegistry(),
        )
        self.enterContext(patch.object(sym_resolve, "_loader", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        sym_resolve.init_resolver(server.dumps_loader)
        bus = EventBus()
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            self.assertEqual(PluginScan("api").start(bus, server), 9)
            self.assertEqual(PluginScan("content.interfaces").start(bus, server), 15)

        for comp in (
            components.combat_interface_retaliate,
            components.emote_contents,
            components.wornitems_equipment,
            components.side_journal_quest_list,
            components.logout_logout,
            components.music_jukebox,
            components.settings_side_settings_open,
            components.stats_attack,
            components.magic_spellbook_filtermenu,
            components.orbs_worldmap,
            components.orbs_xp_drops,
            bank_tabs.COMP_BANK_TABS,
            (bank.IFACE_BANKMAIN, bank_tabs.COMP_SEARCH),
            *((bank.IFACE_BANKMAIN, child) for child in bank_fillers.COMP_FILLER_MODES),
            (bank.IFACE_BANKMAIN, bank_fillers.COMP_FILLER_CONFIRM),
            (bank.IFACE_BANKMAIN, bank_placeholders.COMP_PLACEHOLDER_TOGGLE),
            (bank.IFACE_BANKMAIN, bank_placeholders.COMP_RELEASE_PLACEHOLDERS),
            *((bank.IFACE_BANKMAIN, child) for child in bank_settings.COMP_SETTING_TOGGLES),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POPUP_OUT),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POPUP_IN),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POTIONSTORE_BUTTON),
            (deposit_box.IFACE_DEPOSITBOX, deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE),
            (bank.IFACE_BANKSIDE, bank_looting_bag.COMP_LOOTINGBAG_BANKALL),
            (bank.IFACE_BANKSIDE, bank_looting_bag.COMP_LOOTINGBAG_DISMISS),
            *((bank.IFACE_BANKMAIN, child) for child in bank_worn.COMP_WORN_SLOTS),
            (bank.IFACE_BANKMAIN, bank_worn.COMP_EXTRA_QUIVER_AMMO),
            (bank.IFACE_BANKMAIN, bank_worn.COMP_DEPOSIT_WORN),
            components.bankmain_bank_tut,
            bank_tutorial.COMP_HIGHLIGHT_NEXT,
            bank_tutorial.COMP_HIGHLIGHT_PREV,
            slot_locks.COMP_LOCKS_SLOTS,
            slot_locks.COMP_LOCKS_IGNORE,
            slot_locks.COMP_LOCKS_EXTRAOPTIONS,
        ):
            with self.subTest(component=comp):
                self.assertTrue(bus.contains("if_button", (comp[0] << 16) | comp[1]))

        for comp in (
            components.equipment_side_items,
            components.equipment_slot3,
            bank_incinerator.COMP_INCINERATOR_CONFIRM,
            bank_item_ops.COMP_BANK_ITEMS,
            bank_item_ops.COMP_SIDE_ITEMS,
            bank_looting_bag.COMP_LOOTINGBAG_ITEMS,
            bank_worn.COMP_SIDE_WORNOPS,
            deposit_box.COMP_BOX_INVENTORY,
            group_storage.COMP_GROUP_ITEMS,
            group_storage.COMP_GROUP_SIDE_ITEMS,
        ):
            with self.subTest(component=comp):
                self.assertTrue(bus.contains("if_buttonx", (comp[0] << 16) | comp[1]))

        for comp in (
            item_picker.CANVAS,
            tournament_supplies.COMP_CATALOGUE_LIST,
            tournament_supplies.PREVIEW_ITEMS,
            *tournament_supplies.WORN_SLOT_COMPS.values(),
            tournament_supplies.LIST_COMP,
            tournament_supplies.COMP_LOADOUT_APPLY,
        ):
            with self.subTest(component=comp):
                self.assertTrue(bus.contains("configured_button", (comp[0] << 16) | comp[1]))

        for source, target in (
            (bank_item_ops.COMP_BANK_ITEMS, bank_tabs.COMP_BANK_TABS),
            (bank_tabs.COMP_BANK_TABS, bank_tabs.COMP_BANK_TABS),
            (bank_item_ops.COMP_BANK_ITEMS, bank_item_ops.COMP_BANK_ITEMS),
            (bank_item_ops.COMP_SIDE_ITEMS, bank_item_ops.COMP_SIDE_ITEMS),
            (bank_worn.COMP_SIDE_WORNOPS, bank_worn.COMP_SIDE_WORNOPS),
            (deposit_box.COMP_BOX_INVENTORY, deposit_box.COMP_BOX_INVENTORY),
        ):
            key = EventBus.compose_key((source[0] << 16) | source[1],
                                       (target[0] << 16) | target[1])
            self.assertTrue(bus.contains("if_drag", key))

        self.assertIn(934, PAUSEBUTTON_HANDLERS)
        self.assertTrue(bus.contains("if_button", 934 << 16 | 5))
        self.assertTrue(bus.contains("if_button", 934 << 16 | 8))
        self.assertIn(bank_tutorial.IFACE_SCREENHIGHLIGHT, PAUSEBUTTON_HANDLERS)

        for packet in (ClientProt.CLICKWORLDMAP, ClientProt.TELEPORT,
                       ClientProt.RESUME_PAUSEBUTTON, ClientProt.RESUME_P_STRINGDIALOG,
                       ClientProt.RESUME_P_NAMEDIALOG):
            self.assertIsNotNone(server.packet_registry.get(packet[0]))

        session = SimpleNamespace(ui=InterfaceState(), running=False, player_info_state=Mock())
        with patch("engine.game.movement._sync_run_varp") as sync:
            for comp, target, running, speed in (
                (components.orbs_runbutton, 33, True, 2),
                (components.orbs_nomap_runbutton, 33, False, 1),
                (components.settings_side_runmode, 87, True, 2),
            ):
                session.ui.open_overlay(comp[0], 161, target)
                self.assertTrue(bus.publish("if_button", (comp[0] << 16) | comp[1],
                                            session=session, op=1))
                self.assertIs(session.running, running)
                session.player_info_state.set_move_speed.assert_called_with(speed)
            self.assertEqual(sync.call_count, 3)
