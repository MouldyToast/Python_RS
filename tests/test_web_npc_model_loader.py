import struct
import unittest

from engine.game.npc_type_decoder import decode_npc


class NpcModelTests(unittest.TestCase):
    def test_model_lists_replace_earlier_lists_and_preserve_signed_absent_parts(self):
        raw = (bytes([1, 1, 0, 42, 60, 1, 0, 43, 61, 2]) + struct.pack(">ii", 80000, -1)
               + bytes([62, 1]) + struct.pack(">i", 90000) + bytes([0]))
        form = decode_npc(2, raw)
        self.assertEqual(form.models, [80000, -1])
        self.assertEqual(form.head_models, [90000])
        self.assertFalse(form.has_model)
