"""Revision 243 player resolution, mask and failure boundaries."""
import unittest
from unittest.mock import patch

from net.huffman import HuffmanCodec
from net.packet_framing import JagBuf
from net.player_info import PlayerInfoState
from net.player_registry import PlayerRegistry


class PlayerUpdates(unittest.TestCase):
    def setUp(self):
        self.registry = PlayerRegistry()
        self.local = self.add(1)
        self.other = self.add(2)

    def add(self, index, name="Test"):
        player = PlayerInfoState(index, name, self.registry)
        player._cur_x, player._cur_z, player._cur_level = 3200, 3200, 0
        self.registry.register(index, player)
        player.prepare_tick()
        return player

    def sync(self):
        self.local.encode_tick()
        for player in self.registry.infos.values():
            player.clear_pending()

    def test_four_independently_aligned_passes(self):
        far = self.add(3)
        far._cur_x = 3400
        self.sync()
        self.local.set_walk(1, -1)
        self.registry.update_position(3, 1, 3400, 3200)
        self.registry.prepare()
        self.local.stationary[4] = 0
        # Active high walk, stationary high skip, stationary low delta + skip,
        # active low skip. Each pass pads separately before the next begins.
        self.assertEqual(self.local.encode_tick(), bytes.fromhex("94 00 abff40 00"))

    def test_replaced_slot_demotes_then_resends_identity(self):
        observer = self.add(3)
        observer.encode_tick()
        self.sync()
        self.registry.unregister(2)
        replacement = self.add(2, "Replacement")
        for view in (self.local, observer):
            view.encode_tick()
            self.assertNotIn(2, view._high_res_set)
            self.assertNotIn(2, view._appearance_synced)
            payload = view.encode_tick()
            self.assertIn(2, view._high_res_set)
            self.assertTrue(payload.endswith(replacement._ext_first_add_data))

    def test_exact_move_alone(self):
        self.sync()
        self.local.set_exact_move(-1, 2, 3, -4, 5, 6, 7)
        self.assertTrue(self.local.encode_tick().endswith(bytes.fromhex(
            "02 80 ff 7e 03 84 0005 8600 8700")))

    def test_late_failure_retries_without_consuming_chat_or_slots(self):
        view = self.local
        view.browser_chat_updates = {}
        view.huffman = HuffmanCodec(bytes([8]) * 256)
        view.set_chat("Hello")
        view.prepare_tick()
        expected = PlayerInfoState(1, "Test", self.registry)
        expected._cur_x, expected._cur_z = 3200, 3200
        expected.huffman = view.huffman
        expected.set_chat("Hello")
        expected.prepare_tick()
        original = JagBuf.pdata

        def fail_remote(buf, data):
            if data == self.other._ext_first_add_data:
                raise ValueError("failed remote mask")
            original(buf, data)

        with patch.object(JagBuf, "pdata", fail_remote):
            with self.assertRaisesRegex(ValueError, "remote mask"):
                view.encode_tick()
        self.assertEqual(view.tick_count, 0)
        self.assertEqual(view.browser_chat_updates, {})
        self.assertEqual(view._high_res_set, {1})
        self.assertFalse(any(view.stationary))
        self.assertEqual(view.encode_tick(), expected.encode_tick())
        self.assertEqual(view.browser_chat_updates, {1: [{"name": "Test", "text": "Hello"}]})

    def test_after_cleanup_new_observer_only_gets_persistent_state(self):
        self.other.set_sequence(1234, 5)
        self.other.prepare_tick()
        self.other.clear_pending()
        self.assertTrue(self.local.encode_tick().endswith(self.other._ext_persistent_data))

    def test_mask_layout_and_count_boundaries(self):
        from net import player_masks as masks
        from net.player_resolution import write_skips

        self.assertEqual(masks.encode_face(-1), b"\x18")
        self.assertEqual(masks.encode_face(0x1234), bytes.fromhex("00 01 1234 00"))
        self.assertEqual(masks.encode_face_angle(128, False), bytes.fromhex("10 8080"))
        self.assertEqual(masks.encode_face_angle(128), bytes.fromhex("50 8080"))
        self.assertEqual(masks.encode_move_speed(2), b"\x7e")
        self.assertEqual(masks.encode_temp_speed(1), b"\x81")
        self.assertEqual(masks.encode_sequence((-1, 3)), bytes.fromhex("ffff fd"))
        self.assertEqual(masks.encode_appearance(b"\x00\xff"), bytes.fromhex("02 7f80"))
        codec = HuffmanCodec(bytes([8]) * 256)
        self.assertEqual(masks.encode_chat(("Hi", 14, 3, b"\x01\x02"), codec),
                         bytes.fromhex("030e 80 00 7d e9c882 0102"))
        for count, bits in [(0, "000"), (1, "00100001"), (31, "00111111"),
                            (32, "01000100000"), (255, "01011111111"),
                            (256, "01100100000000"), (2046, "01111111111110")]:
            buf = JagBuf(capacity=4)
            buf.init_bit_access()
            write_skips(buf, count)
            buf.finish_bit_access()
            self.assertEqual("".join(f"{b:08b}" for b in buf.to_bytes()), bits + "0" * (-len(bits) % 8))

    def test_teleport_widths_and_wrapping(self):
        from net.player_resolution import movement

        for dx, dz, width in [(-16, 15, 5), (-17, 15, 14), (16, -16, 14), (16384, -1, 14)]:
            self.local.set_teleport(dx, dz, -1)
            size, value = movement(self.local)
            mask = (1 << width) - 1
            bits = f"11{int(width == 14)}11{dx & mask:0{width}b}{dz & mask:0{width}b}"
            self.assertEqual((size, value), (len(bits), int(bits, 2)))
