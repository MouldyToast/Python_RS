"""Shared API plugin registration must preserve the content-era dispatch."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.social.social import get_social
from engine.events.event_bus import EventBus
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import load_plugins
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.module.injector import Injector
from net.protocol_defs_r243 import ClientProt


class ApiPluginDiscoveryTest(unittest.TestCase):
    def test_shared_plugins_start_and_dispatch_existing_handlers(self):
        bus = EventBus()
        combat = SimpleNamespace(
            equip_ctx=object(),
            npc_combat=object(), equipment=object(), autocast_slot_to_child={},
            seq_durations=object(),
        )
        spell = SimpleNamespace(component=(218 << 16) | 1)
        server = SimpleNamespace(
            ground_objs=Mock(), obj_types={},
            bus=bus, combat_system=combat, tick=17, npc_world=object(),
            dumps_loader=SimpleNamespace(enums={2775: {"values": {3: "slot3"}}},
                                         component_ids={"slot3": (387, 18)},
                                         path=Path(__file__).resolve().parents[1] / "data/osrs-dumps"),
            magic_spell_registry=SimpleNamespace(combat_spells=lambda: [spell]),
            packet_registry=PacketHandlerRegistry(),
            persistence_registry=PersistenceRegistry(),
        )
        with (
            patch("api.player.interact.held_interactions.HeldInteractions.interact") as held,
            patch("api.player.interact.worn_interactions.WornInteractions.interact") as worn,
            patch("api.player_output.ui_api.if_close"),
            patch("api.combat.combat_scripts.combat_pvn.handle_attack_click") as attack,
            patch("api.combat.combat_scripts.combat_pvn.handle_cast_click") as cast,
            patch("api.combat.combat_scripts.combat_nvp.disengage_on_logout") as disengage,
            patch("api.obj_plugin.obj_take.ObjTakePlugin.trigger_take") as take,
            self.assertNoLogs("rsprox.events", level="ERROR"),
        ):
            injector = Injector()
            GameServerModule.bind_inventory(injector, server)
            GameServerModule.bind_objects(injector, server)
            injector.bind_instance(PacketHandlerRegistry, server.packet_registry)
            injector.bind_instance(PersistenceRegistry, server.persistence_registry)
            self.assertEqual(load_plugins("api", bus, server, injector=injector), 11)

            session = SimpleNamespace(username="test", invs={93: [None]*5 + [(1323, 1)]},
                                      worn=[None]*3 + [(1323, 1)])
            npc, info, interaction = object(), {}, object()
            self.assertTrue(bus.publish("if_button", 149 << 16,
                                        session=session, op=2, sub=5))
            held.assert_called_once_with(session, session.invs[93], 5, 1)
            self.assertTrue(bus.publish("if_button", (387 << 16) | 18,
                                        session=session, op=1))
            worn.assert_called_once_with(session, session.worn, 3, 1)

            for op in range(1, 6):
                self.assertTrue(bus.publish(f"npc_op{op}_text", hash("attack"),
                                            session=session, npc=npc, info=info,
                                            interaction=interaction, tick=22))
                self.assertFalse(bus.contains(f"obj_op{op}_text", hash("take")))
            self.assertTrue(bus.publish("obj_op3_default", -1, session=session, info=info,
                                        interaction=interaction, tick=22))
            self.assertEqual(attack.call_count, 5)
            attack.assert_called_with(combat.npc_combat, combat.equipment,
                                      combat.autocast_slot_to_child, combat.seq_durations,
                                      server, session, info, tick=22, interaction=interaction)
            take.assert_called_once_with(session=session, info=info, interaction=interaction, tick=22)
            self.assertTrue(bus.publish("npc_t", spell.component, session=session,
                                        npc=npc, info=info))
            cast.assert_called_once_with(combat.npc_combat, session, info,
                                         tick=17, bus=bus, spell=spell)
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
