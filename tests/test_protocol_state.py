"""Revision 243 synthetic vectors from RsProt e780c51 and rsprox ff7f31d0."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from api.player_output.output import _flush_varps, _send_inv, _send_inv_partial, _send_inv_stop
from engine.game.inv import Inv, inv_send, inv_send_stop
from engine.game.varbits import PlayerVarps


class StatePackets(unittest.TestCase):
    def setUp(self):
        self.packets = []

        def capture(packet, payload, context):
            self.packets.append((packet, payload.hex()))
            return payload

        self.session = SimpleNamespace(packet_writer=SimpleNamespace(send_raw=capture),
                                       writer=Mock(), varps=PlayerVarps(SimpleNamespace(defs={})))

    def test_varps_first_write_order_final_value_and_forced_zero(self):
        pv = self.session.varps
        for key, value in [(0x1234, 1), (2, 127), (0x1234, -128), (3, 128),
                           (4, -129), (5, 0x80000000), (6, 0xffffffff), (2, 127)]:
            pv.set_varp(key, value)
        pv.dirty.add(7)
        _flush_varps(self.session)
        self.assertEqual(self.packets, [
            ((83, 3), "00b412"), ((83, 3), "ff8200"),
            ((90, 6), "000080000083"), ((90, 6), "ffff7fff0084"),
            ((90, 6), "008000000085"), ((83, 3), "7f8600"), ((83, 3), "808700"),
        ])
        self.assertEqual(pv.flush_changed(), [])
        pv.set_varp(2, 0)
        pv.reset()
        self.assertEqual(pv.flush_changed(), [])

    def test_full_partial_and_stop(self):
        _send_inv(self.session, 93, [None, (0x1234, 254), (127, 255), (0, 0xffffffff)])
        inv = [None] * 129
        inv[128] = (0x1234, 255)
        inv[0] = (0, 254)
        _send_inv_partial(self.session, 93, inv, [128, 127, 0, 127], other=True)
        _send_inv_stop(self.session, 0x1234)
        self.assertEqual(self.packets, [
            ((17, -2), "fffffad1005d0004" "008000" "02b512" "01000000ff0000" "01ffffffff8100"),
            ((24, -2), "fffeee32005d" "80801235ff000000ff" "7f0000" "000001fe" "7f0000"),
            ((67, 2), "3412"),
        ])

    def test_stop_forces_full_snapshot(self):
        inv = Inv(93, 3)
        inv[2] = (995, 5)
        inv_send(self.session, inv)
        inv[2] = None
        inv[0] = (995, 1)
        inv_send(self.session, inv)
        inv_send_stop(self.session, inv)
        inv[1] = (1, 1)
        inv_send(self.session, inv)
        self.assertEqual([packet[0] for packet, _ in self.packets], [17, 24, 67, 17])
        self.assertEqual(self.packets[1][1], "fffffad1005d0003e401020000")
        self.assertFalse(inv.modified)
