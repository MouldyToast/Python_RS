import unittest

from web.cache_location import decode_location_model


class LocationModelDecoderTests(unittest.TestCase):
    def test_multiloc_records_preserve_following_model_fields(self):
        for opcode, fallback in ((97, b""), (98, b"\xff\xff\xff")):
            with self.subTest(opcode=opcode):
                transform = bytes([opcode]) + b"\xff\xff\x00\x01" + fallback
                transform += b"\x01\x01\x00\x02\xff\xff\xff"
                model = b"\x01\x01\x12\x34\x0a"
                recolor = b"\x28\x01\x00\x02\x00\x03"
                loc = decode_location_model(transform + model + recolor + b"\0")
                self.assertEqual(loc["models"], {10: [0x1234]})
                self.assertEqual(loc["recolor"], {2: 3})

    def test_option_and_sound_payloads_preserve_following_fields(self):
        payloads = {
            93: b"\0" * 6,
            95: b"\0",
            96: b"\0",
            100: b"\0" * 2 + b"Option\0",
            101: b"\0" * 13 + b"Option\0",
            102: b"\0" * 14 + b"Option\0",
        }
        for opcode, payload in payloads.items():
            with self.subTest(opcode=opcode):
                loc = decode_location_model(bytes([opcode]) + payload + b"\x1d\xf9\0")
                self.assertEqual(loc["ambient"], -7)
