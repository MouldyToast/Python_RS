"""Verify the main interface plugins are still discovered and wired after moving."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.config.refs import components
from api.parsers.dumps_loader import DumpsLoader
from api.plugins import load_api_plugins
from engine.events.event_bus import EventBus, load_plugins
from engine.packet_handler_registry import PacketHandlerRegistry
from net.protocol_defs_r243 import ClientProt


class InterfaceContentDiscoveryTest(unittest.TestCase):
    def test_interface_plugins_register_their_handlers(self):
        dumps_path = Path(__file__).resolve().parents[1] / "data" / "osrs-dumps"
        server = SimpleNamespace(
            dumps_loader=DumpsLoader(dumps_path).load(),
            packet_registry=PacketHandlerRegistry(),
            combat_system=SimpleNamespace(
                equipment=object(), equip_ctx=object(), npc_combat=object(),
                inv_comp=components.inventory_items[:2], worn_slot_comps={},
                autocast_slot_to_child={}, seq_durations=object(),
            ),
            gameframe=object(),
            magic_spell_registry=SimpleNamespace(combat_spells=lambda: []),
            persistence_registry=PersistenceRegistry(),
        )
        bus = EventBus()
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            self.assertEqual(load_api_plugins(bus, server), 6)
            self.assertEqual(load_plugins("content.interfaces", bus, server), 12)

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
        ):
            with self.subTest(component=comp):
                self.assertTrue(bus.contains("if_button", (comp[0] << 16) | comp[1]))

        for packet in (ClientProt.CLICKWORLDMAP, ClientProt.TELEPORT,
                       ClientProt.RESUME_PAUSEBUTTON, ClientProt.RESUME_P_STRINGDIALOG,
                       ClientProt.RESUME_P_NAMEDIALOG):
            self.assertIsNotNone(server.packet_registry.get(packet[0]))

        # Both original run-toggle entry points must still execute once.
        session = SimpleNamespace(username="test", running=False, player_info_state=Mock())
        with patch("engine.game.movement._sync_run_varp") as sync:
            for comp, running, speed in (
                (components.orbs_runbutton, True, 2),
                (components.settings_side_runmode, False, 1),
            ):
                self.assertTrue(bus.publish("if_button", (comp[0] << 16) | comp[1],
                                            session=session, op=1))
                self.assertIs(session.running, running)
                session.player_info_state.set_move_speed.assert_called_with(speed)
            self.assertEqual(sync.call_count, 2)
