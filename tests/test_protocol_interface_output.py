"""Independent revision 243 vectors from RsProt e780c51 and rsprox ff7f31d0."""
import unittest

from api.player_output import interfaces
from net import interface_output as ui
from net.protocol import encode_if_open_sub, encode_if_set_events


class InterfaceOutput(unittest.TestCase):
    def test_interface_vectors(self):
        component = (0x1234, 0x5678)
        cases = [
            (ui.open_top, (0x1234,), 114, "b412"),
            (ui.close_sub, component, 79, "12345678"),
            (ui.move_sub, (*component, 0xabcd, 0xef01), 77, "abcdef01 12345678"),
            (ui.set_text, (*component, "Hi"), 100, "12345678 486900"),
            (ui.set_hide, (*component, True), 5, "34127856 01"),
            (ui.set_object, (*component, 0x1122, 0x01020304), 52, "02010403 78563412 11a2"),
            (ui.set_anim, (*component, 0x1122), 34, "12345678 2211"),
            (ui.set_npc_head, (*component, 0x1122), 127, "12345678 1122"),
            (ui.set_npc_head_active, (*component, 0x1122), 71, "11a2 12345678"),
            (ui.set_player_head, component, 39, "56781234"),
            (ui.set_model_v2, (*component, 0x01020304), 141, "56781234 02010403"),
            (ui.set_position, (*component, -2, 0x1122), 50, "feff 78563412 a211"),
            (ui.set_colour, (*component, 0x1122), 64, "34127856 1122"),
            (ui.set_angle, (*component, 0x1122, 0x3344, 0x5566), 104, "3344 12345678 11a2 5566"),
            (ui.set_scroll_pos, (*component, 0x1122), 82, "34127856 a211"),
            (ui.set_rotate_speed, (*component, -2, 0x1122), 120, "78563412 2211 feff"),
            (ui.clear_inv, component, 53, "78563412"),
            (ui.set_player_model_self, (*component, True), 101, "78563412 ff"),
            (ui.set_player_model_base_colour, (*component, 3, 7), 70, "87 78563412 7d"),
            (ui.set_player_model_body_type, (*component, 1), 59, "56781234 ff"),
            (ui.set_player_model_obj, (*component, 0x01020304), 27, "02010403 56781234"),
            (ui.resync_v2, (161, [(0xabcdef01, 123, 1)], [(0x12345678, -1, 2, -1, 0x80000000)]),
             115, "00a1 0001 abcdef01 007b 01 12345678 ffff 0002 ffffffff 80000000"),
        ]
        for encoder, args, opcode, vector in cases:
            with self.subTest(encoder=encoder.__name__):
                expected = bytes.fromhex(vector)
                size = -2 if opcode in (100, 115) else len(expected)
                self.assertEqual(encoder(*args), ((opcode, size), expected))
                self.assertEqual(getattr(interfaces, "build_if_" + encoder.__name__)(*args), expected)
        self.assertEqual(encode_if_open_sub(0x1122, *component, 1),
                         ((1, 7), bytes.fromhex("1122 12345678 7f")))
        self.assertEqual(encode_if_set_events(*component, -1, 2, 0x8000000001020304),
                         ((46, 16), bytes.fromhex("03040102 ff7f 78563412 0200 00000080")))
        self.assertEqual(ui.trigger_on_dialog_abort(), ((84, 0), b""))
