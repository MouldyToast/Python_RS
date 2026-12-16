"""Verify the main interface plugins are still discovered and wired after moving."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from api.core.core_module import CoreModule
from api.instances.instance_manager import InstanceManager

from api.account.character.persistence_registry import PersistenceRegistry
from api.config.refs import components
from api.parsers.dumps_loader import DumpsLoader
from api.player_output.dialogs import PAUSEBUTTON_HANDLERS
from api.script import script_dsl
from content.interfaces import item_picker
from content.interfaces.bank import bank_item_ops
from content.interfaces.bank import (bank, bank_fillers, bank_incinerator, bank_looting_bag,
                                    bank_placeholders, bank_settings, bank_storage_popup,
                                    bank_tabs, bank_tutorial, bank_worn, deposit_box,
                                    group_storage, slot_locks)
from content.interfaces.tournament_supplies import tournament_supplies
from engine.events.event_bus import EventBus
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader, load_plugins
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.map_clock import MapClock
from engine.module.injector import Injector
from net.protocol_defs_r243 import ClientProt


class InterfaceContentDiscoveryTest(unittest.TestCase):
    def test_interface_plugins_register_their_handlers(self):
        dumps_path = Path(__file__).resolve().parents[1] / "data" / "osrs-dumps"
        server = SimpleNamespace(
            ground_objs=Mock(), obj_types={}, weapon_registry=Mock(), spell_attack_registry=Mock(),
            magic_rune_manager=Mock(), autocast_weapons=Mock(),
            dumps_loader=DumpsLoader(dumps_path).load(),
            packet_registry=PacketHandlerRegistry(),
            combat_system=SimpleNamespace(
                equipment=object(), equip_ctx=object(), npc_combat=object(),
                autocast_slot_to_child={}, seq_durations=object(), burns=Mock(),
            ),
            gameframe=object(), npc_world=Mock(),
            magic_spell_registry=SimpleNamespace(combat_spells=lambda: []),
        )
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.dict(PAUSEBUTTON_HANDLERS))
        script_dsl.init_resolver(server.dumps_loader, None)
        bus = EventBus()
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            injector = Injector()
            injector.bind_instance(InstanceManager, Mock())
            CoreModule.bind(injector)
            injector.bind(MapClock, MapClock)
            GameServerModule.bind_inventory(injector, server)
            GameServerModule.bind_objects(injector, server)
            GameServerModule.bind_combat(injector, server)
            injector.bind_instance(PacketHandlerRegistry, server.packet_registry)
            server.persistence_registry = injector.get(PersistenceRegistry)
            self.assertEqual(load_plugins("api", bus, server, injector=injector), 14)
            self.assertEqual(load_plugins("content.interfaces", bus, server), 15)

        follower = (387 << 16) | 7
        self.assertFalse(bus.keyed.contains("if_button", follower))
        with patch("content.pets.pet.call_follower") as call:
            pets = PluginClasspathScan("content.pets")
            self.assertEqual(PluginScriptLoader.start(pets, injector, server), 1)
            player = object()
            self.assertTrue(bus.publish("if_button", follower, session=player, op=1))
            call.assert_called_once_with(player, server)

        for comp in (
            components.combat_interface_retaliate,
            components.emote_contents,
            components.equipment_side_items,
            components.side_journal_quest_list,
            components.logout_logout,
            components.music_jukebox,
            components.settings_side_settings_open,
            components.stats_attack,
            components.magic_spellbook_filtermenu,
            components.orbs_worldmap,
            components.orbs_xp_drops,
            bank_item_ops.COMP_BANK_ITEMS,
            bank_tabs.COMP_BANK_TABS,
            (bank.IFACE_BANKMAIN, bank_tabs.COMP_SEARCH),
            *((bank.IFACE_BANKMAIN, child) for child in bank_fillers.COMP_FILLER_MODES),
            (bank.IFACE_BANKMAIN, bank_fillers.COMP_FILLER_CONFIRM),
            bank_incinerator.COMP_INCINERATOR_CONFIRM,
            (bank.IFACE_BANKMAIN, bank_placeholders.COMP_PLACEHOLDER_TOGGLE),
            (bank.IFACE_BANKMAIN, bank_placeholders.COMP_RELEASE_PLACEHOLDERS),
            *((bank.IFACE_BANKMAIN, child) for child in bank_settings.COMP_SETTING_TOGGLES),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POPUP_OUT),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POPUP_IN),
            (bank.IFACE_BANKMAIN, bank_storage_popup.COMP_POTIONSTORE_BUTTON),
            (deposit_box.IFACE_DEPOSITBOX, deposit_box.COMP_BOX_DEPOSITWORN_TOGGLE),
            bank_item_ops.COMP_SIDE_ITEMS,
            bank_looting_bag.COMP_LOOTINGBAG_ITEMS,
            (bank.IFACE_BANKSIDE, bank_looting_bag.COMP_LOOTINGBAG_BANKALL),
            (bank.IFACE_BANKSIDE, bank_looting_bag.COMP_LOOTINGBAG_DISMISS),
            bank_worn.COMP_SIDE_WORNOPS,
            *((bank.IFACE_BANKMAIN, child) for child in bank_worn.COMP_WORN_SLOTS),
            (bank.IFACE_BANKMAIN, bank_worn.COMP_EXTRA_QUIVER_AMMO),
            (bank.IFACE_BANKMAIN, bank_worn.COMP_DEPOSIT_WORN),
            components.bankmain_bank_tut,
            bank_tutorial.COMP_HIGHLIGHT_NEXT,
            bank_tutorial.COMP_HIGHLIGHT_PREV,
            deposit_box.COMP_BOX_INVENTORY,
            slot_locks.COMP_LOCKS_SLOTS,
            slot_locks.COMP_LOCKS_IGNORE,
            slot_locks.COMP_LOCKS_EXTRAOPTIONS,
            group_storage.COMP_GROUP_ITEMS,
            group_storage.COMP_GROUP_SIDE_ITEMS,
            item_picker.CANVAS,
            tournament_supplies.LIST_COMP,
            tournament_supplies.COMP_LOADOUT_APPLY,
        ):
            with self.subTest(component=comp):
                self.assertTrue(bus.keyed.contains("if_button", (comp[0] << 16) | comp[1]))

        for source, target in (
            (bank_item_ops.COMP_BANK_ITEMS, bank_tabs.COMP_BANK_TABS),
            (bank_tabs.COMP_BANK_TABS, bank_tabs.COMP_BANK_TABS),
            (bank_item_ops.COMP_BANK_ITEMS, bank_item_ops.COMP_BANK_ITEMS),
            (bank_item_ops.COMP_SIDE_ITEMS, bank_item_ops.COMP_SIDE_ITEMS),
            (bank_worn.COMP_SIDE_WORNOPS, bank_worn.COMP_SIDE_WORNOPS),
            (deposit_box.COMP_BOX_INVENTORY, deposit_box.COMP_BOX_INVENTORY),
        ):
            key = EventBus.compose_long_key((source[0] << 16) | source[1],
                                       (target[0] << 16) | target[1])
            self.assertTrue(bus.keyed.contains("if_drag", key))

        self.assertIn(bank_tutorial.IFACE_SCREENHIGHLIGHT, PAUSEBUTTON_HANDLERS)

        for packet in (ClientProt.CLICKWORLDMAP, ClientProt.TELEPORT,
                       ClientProt.RESUME_PAUSEBUTTON, ClientProt.RESUME_P_STRINGDIALOG,
                       ClientProt.RESUME_P_NAMEDIALOG):
            self.assertIsNotNone(server.packet_registry.get(packet[0]))

        # Both original run-toggle entry points must still execute once.
        session = SimpleNamespace(username="test", running=False, varps=Mock(), player_info_state=Mock())
        with patch("api.player.vars.player_common_var_extensions.sync_run_varp") as sync:
            for comp, running, speed in (
                (components.orbs_runbutton, True, 2),
                (components.settings_side_runmode, False, 1),
            ):
                self.assertTrue(bus.publish("if_button", (comp[0] << 16) | comp[1],
                                            session=session, op=1))
                self.assertIs(session.running, running)
                session.player_info_state.set_move_speed.assert_called_with(speed)
            self.assertEqual(sync.call_count, 2)
