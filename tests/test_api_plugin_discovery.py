"""Shared API plugin registration must preserve the content-era dispatch."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.social.social import get_social
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.packet_handler_registry import PacketHandlerRegistry
from net.protocol_defs_r243 import ClientProt


class ApiPluginDiscoveryTest(unittest.TestCase):
    def test_shared_plugins_start_and_dispatch_existing_handlers(self):
        bus = EventBus()
        combat = SimpleNamespace(
            equip_ctx=object(), inv_comp=(149, 0), worn_slot_comps={3: (387, 18)},
            npc_combat=object(), equipment=object(), autocast_slot_to_child={},
            seq_durations=object(),
        )
        spell = SimpleNamespace(component=(218 << 16) | 1)
        server = SimpleNamespace(
            bus=bus, combat_system=combat, tick=17, npc_world=object(),
            dumps_loader=SimpleNamespace(path=Path(__file__).resolve().parents[1] / "data/osrs-dumps"),
            magic_rune_manager=object(), magic_spell_registry=SimpleNamespace(combat_spells=lambda: [spell]),
            packet_registry=PacketHandlerRegistry(),
            persistence_registry=PersistenceRegistry(),
        )
        with (
            patch("api.inv_plugin.combat_equipment_ops.handle_inventory_click") as held,
            patch("api.inv_plugin.combat_equipment_ops.handle_worn_click") as worn,
            patch("api.combat.combat_scripts.combat_pvn.handle_attack_click") as attack,
            patch("api.combat.combat_scripts.combat_pvn.handle_cast_click") as cast,
            patch("api.combat.npc_targeting.disengage_on_logout") as disengage,
            patch("api.obj_plugin.obj_take.ObjTakePlugin._on_take") as take,
            self.assertNoLogs("rsprox.events", level="ERROR"),
        ):
            self.assertEqual(PluginScan("api").start(bus, server), 9)

            session = SimpleNamespace(username="test",
                                      ui=SimpleNamespace(modals={}, contains_overlay=lambda group: group == 387))
            npc, info, interaction = object(), {}, object()
            self.assertTrue(bus.publish_claimable("if_buttonx", 149 << 16,
                                                  session=session, op=2, sub=5, obj=385))
            held.assert_called_once_with(combat.equip_ctx, session=session, op=2, sub=5, obj=385)
            self.assertTrue(bus.publish("if_button", (387 << 16) | 18,
                                        session=session, op=1))
            worn.assert_called_once_with(combat.equip_ctx, session, 3, 1, from_overlay=True)

            for op in range(1, 6):
                self.assertTrue(bus.publish(f"npc_op{op}_text", hash("attack"),
                                            session=session, npc=npc, info=info,
                                            interaction=interaction, tick=22))
                self.assertTrue(bus.publish(f"obj_op{op}_text", hash("take"),
                                            session=session, info=info))
            self.assertEqual(attack.call_count, 5)
            attack.assert_called_with(combat.npc_combat, combat.equipment,
                                      combat.autocast_slot_to_child, combat.seq_durations,
                                      server, session, info, tick=22, interaction=interaction)
            self.assertEqual(take.call_count, 5)
            self.assertTrue(bus.publish("npc_t", spell.component, session=session,
                                        npc=npc, info=info))
            cast.assert_called_once_with(combat.npc_combat, session, npc, spell, server.magic_rune_manager,
                                         server.npc_world, bus, 17)
            # The social logout handler has its own real packet/presence path;
            # an empty player registry leaves it with no recipients.
            bus.publish_unbound("session_logout", session=session, players={})
            disengage.assert_called_once_with(server.npc_world, session)

        for packet in (
            ClientProt.RESUME_PAUSEBUTTON, ClientProt.RESUME_P_STRINGDIALOG,
            ClientProt.RESUME_P_NAMEDIALOG, ClientProt.FRIENDLIST_ADD,
            ClientProt.FRIENDLIST_DEL, ClientProt.IGNORELIST_ADD,
            ClientProt.IGNORELIST_DEL, ClientProt.MESSAGE_PRIVATE,
            ClientProt.SET_CHATFILTERSETTINGS,
        ):
            self.assertIsNotNone(server.packet_registry.get(packet[0]))

        get_social(session).friends["Bob"] = True
        self.assertEqual(server.persistence_registry.save_all(session),
                         {"social": {"friends": ["Bob"], "ignores": []}})
