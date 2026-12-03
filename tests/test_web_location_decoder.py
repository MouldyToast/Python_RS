import unittest

from web.cache_location import decode_location_model


class LocationModelDecoderTests(unittest.TestCase):
    def test_multiloc_records_preserve_following_model_fields(self):
        for opcode, size, fallback in ((77, 2, None), (92, 2, 0x2345), (97, 3, None), (98, 3, 0x12345)):
            with self.subTest(opcode=opcode):
                transform = bytes([opcode]) + b"\xff\xff\x00\x01"
                if fallback is not None:
                    transform += fallback.to_bytes(size, "big")
                variant = 0x10002 if size == 3 else 0x102
                transform += b"\x01" + variant.to_bytes(size, "big") + b"\xff" * size
                model = b"\x01\x01\x12\x34\x0a"
                recolor = b"\x28\x01\x00\x02\x00\x03"
                loc = decode_location_model(transform + model + recolor + b"\0")
                self.assertEqual(loc["models"], {10: [0x1234]})
                self.assertEqual(loc["recolor"], {2: 3})
                self.assertTrue(loc["dynamicModel"])
                self.assertEqual(loc["multiloc"], {
                    "varbit": None, "varp": 1, "variants": [variant, None], "fallback": fallback,
                })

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
