import unittest

from engine.map.map_loader import _decode_loc_type


class LocationCollisionDecoderTests(unittest.TestCase):
    def test_engine_reads_collision_fields_after_rev243_payloads(self):
        payloads = {
            6: b"\x01\x00\x01\x02\x03\x0a",
            7: b"\x01\x00\x01\x02\x03",
            93: b"\0" * 6,
            95: b"\0",
            96: b"\0",
            97: b"\xff\xff\x00\x01\x01\x01\x00\x02\xff\xff\xff",
            98: b"\xff\xff\x00\x01\x01\x23\x45\x00\xff\xff\xff",
            100: b"\0" * 2 + b"Option\0",
            101: b"\0" * 13 + b"Option\0",
            102: b"\0" * 14 + b"Option\0",
        }
        collision_fields = bytes([14, 3, 15, 2, 18, 27, 69, 0x1D, 74, 0])
        for opcode, payload in payloads.items():
            with self.subTest(opcode=opcode):
                loc = _decode_loc_type(bytes([opcode]) + payload + collision_fields)
                self.assertEqual(loc, {
                    "width": 3, "length": 2, "block_walk": 1, "block_range": False,
                    "break_route_finding": True, "force_approach_flags": 13,
                })
