"""Revision 243 session boundaries and sailing world context order."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.sailing.boat_scene import send_we_zone_block
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_info import build_tick_packets
from net.protocol_defs_r243 import ServerProt

ZONE = (ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS_V2, b"\x81\x88\x70", "deck")
ROOT = (116, b"\x00\x00\x02")
DECK = (116, b"\x12\x34\x01")
END = (23, b"")


class SessionPackets(unittest.TestCase):
    def setUp(self):
        self.sent = []

        def record(prot, payload, context):
            self.sent.append((prot[0], bytes(payload)))
            return bytes([prot[0]]) + payload

        self.writer = SimpleNamespace(send_raw=record)
        self.session = SimpleNamespace(username="test", packet_writer=self.writer, writer=Mock(),
                                       combat=SimpleNamespace(last_combat=10), cur_level=1)
        self.state = SimpleNamespace(tick_count=0, stage_tick=lambda: (b"player", lambda: None))

    def tick(self, **options):
        return build_tick_packets(self.writer, self.state, 3200, 3201, level=2, **options)

    def test_manual_logout_delivery_before_transport_close(self):
        self.session.logged_in = True
        process = PlayerLogoutProcess({}, Mock())
        process.request_logout(self.session, 26)
        process.request_logout(self.session, 26)
        self.assertEqual(self.sent, [(85, b"")])
        self.session.writer.write.assert_called_once_with(b"\x55")
        self.session.writer.close.assert_not_called()

    def test_immediate_block_restores_root_and_queues_observer_copy(self):
        boat = SimpleNamespace(events_pending=[])
        self.session.worldentity_ride = (0x1234, 3200, 3201, 2)
        with patch("api.sailing.boat_scene.get_live_boat", return_value=boat):
            send_we_zone_block(self.session, [ZONE])
        self.assertEqual(self.sent, [DECK, (ZONE[0][0], ZONE[1]), ROOT])
        self.assertEqual(boat.events_pending, [[ZONE]])
        self.session.worldentity_ride = None
        with self.assertLogs("rsprox.sailing.scene", "WARNING"):
            send_we_zone_block(self.session, [ZONE])
        self.assertEqual(len(self.sent), 3)

    def test_embark_once_and_tick_end_ownership(self):
        self.state._we_pending = (b"add", b"rebuild", 0x1234, b"npc", [ZONE])
        self.tick()
        self.assertEqual(self.sent[0], ROOT)
        self.assertEqual(self.sent[-7:], [
            DECK, (ServerProt.SET_NPC_UPDATE_ORIGIN[0], bytes(2)),
            (ServerProt.REBUILD_WORLDENTITY_V2[0], b"rebuild"),
            (ServerProt.NPC_INFO_LARGE_V6[0], b"npc"), (ZONE[0][0], ZONE[1]), ROOT, END,
        ])
        self.assertIsNone(self.state._we_pending)
        self.sent.clear()
        self.tick(include_tick_end=False)
        self.assertEqual([p for p in self.sent if p[0] in (116, 23)], [ROOT])

    def test_observer_switches_only_on_change(self):
        self.state._we_sections = [(b"rebuild", 0x1234, None, [])]
        self.state._we_events = [(0x1234, [ZONE]), (0x2345, [ZONE]), (0x2345, [ZONE])]
        self.tick()
        event = (ZONE[0][0], ZONE[1])
        self.assertEqual([p for p in self.sent if p[0] in (116, 23, event[0])],
                         [ROOT, DECK, event, (116, b"\x23\x45\x01"), event, event, ROOT, END])
        self.assertEqual((self.state._we_sections, self.state._we_events), ([], []))
