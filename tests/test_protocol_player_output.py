"""Synthetic revision 243 vectors from RsProt e780c51 and rsprox ff7f31d0."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from net.player_session import PlayerSession
from api.stats.stats import add_run_energy, send_run_energy, send_stat, set_run_energy
from content.grand_exchange.grand_exchange import _send_stockmarket_slot
from api.music.music_system import MusicSystem
from content.skills.sailing import sailing_helm, sailing_spyglass
from engine.game.varbits import PlayerVarps
from net import effect_codecs, player_codecs


class PlayerOutputTests(unittest.TestCase):
    def setUp(self):
        self.packets = []

        def record(packet, payload, context):
            self.packets.append((packet, payload.hex()))
            return payload

        self.session = PlayerSession("test", 1, None, None, None, Mock(), music_mode=0,
                                     packet_writer=SimpleNamespace(send_raw=record),
                                     varps=PlayerVarps(SimpleNamespace(defs={})))

    def test_stats_and_energy(self):
        self.session.stats = {3: [10, 115499]}
        self.session.hp = 10
        send_stat(self.session, 3)
        self.assertEqual(self.session.stats[3], [10, 115499])
        for percent in (-1, 12.5, 101):
            self.session.run_energy = percent
            send_run_energy(self.session)
        self.assertEqual(self.packets, [
            ((12, 7), "7d0000048280f6"), ((14, 2), "0000"),
            ((14, 2), "04e2"), ((14, 2), "2710"),
        ])

    def test_energy_clamps_percent_and_only_sends_changes(self):
        self.session.run_energy = 100
        for percent in (-1, 12.5, 12.5, 101):
            set_run_energy(self.session, percent)
        add_run_energy(self.session, 10)
        add_run_energy(self.session, -10)
        self.assertEqual(self.session.run_energy, 100)
        self.assertEqual(self.packets, [((14, 2), "0000"), ((14, 2), "04e2"), ((14, 2), "2710")])

    def test_stockmarket_offer_and_reset(self):
        _send_stockmarket_slot(self.session, 7, 9, 0xabcd, 0x01020304, 0x12345678, 123, 456)
        _send_stockmarket_slot(self.session, 7)
        self.assertEqual(self.packets, [
            ((56, 20), "0709abcd01020304123456780000007b000001c8"),
            ((56, 20), "07" + "00" * 19),
        ])

    def test_music_order_and_repeat_suppression(self):
        tracks = [SimpleNamespace(midi_id=midi, dbrow_id=midi, duration=100, display_name="A")
                  for midi in (0x1234, 0x5678)]
        music = MusicSystem(SimpleNamespace(jukebox=tracks), {})
        self.session.music_mode = 2
        for slot in (0, 0, 1):
            music.play_track(self.session, slot)
        music.stop(self.session)
        self.assertEqual(self.packets[0], ((35, 10), "34128000800080000080"))
        self.assertEqual(self.packets[3], ((35, 10), "7856bc00bc0080000080"))
        self.assertEqual(self.packets[6], ((78, 4), "14008000"))
        self.assertEqual([p[0] for p, _ in self.packets[2::3]], [90, 90, 83])
        self.assertEqual(self.packets[1], self.packets[4])
        self.assertIsNone(self.session.music_track)

    def test_world_modes_and_operation_visibility(self):
        sailing_helm._send_set_interaction_mode(self.session, -2, 1, 1)
        sailing_helm._send_set_interaction_mode(self.session, 0x1234, 2, 3)
        sailing_helm._send_reset_interaction_mode(self.session, 0x1234)
        sailing_spyglass._hide_ops(self.session, True)
        sailing_spyglass._minimap_toggle(self.session, 2)
        self.assertEqual(self.packets, [
            ((126, 4), "fffe0101"), ((126, 4), "12340203"), ((51, 2), "1234"),
            ((7, 1), "01"), ((9, 1), "01"), ((13, 1), "01"), ((33, 1), "02"),
        ])

    def test_distinct_fades_jingle_and_menu_fields(self):
        self.assertEqual(effect_codecs.midi_song(0x1234, 1, 2, 3, 4),
                         ((35, 10), bytes.fromhex("34128200830084000081")))
        self.assertEqual(effect_codecs.midi_jingle(0x1234, 0xabcdef),
                         ((98, 5), bytes.fromhex("cdabef3412")))
        self.assertEqual(player_codecs.run_weight(-2), ((16, 2), b"\xff\xfe"))
        self.assertEqual(player_codecs.player_op(2, None), ((49, -1), b"\x7enull\0\x80"))
        self.assertEqual(player_codecs.player_op(3, "Follow", True),
                         ((49, -1), b"\x7dFollow\0\x7f"))
