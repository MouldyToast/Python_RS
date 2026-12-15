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
                self.assertEqual({key: loc[key] for key in ("width", "length", "block_walk",
                    "block_range", "break_route_finding", "force_approach_flags")}, {
                    "width": 3, "length": 2, "block_walk": 1, "block_range": False,
                    "break_route_finding": True, "force_approach_flags": 13,
                })

    def test_model_groups_follow_tsps_precedence(self):
        typed = b"\x01\x02\x00\x02\x00\x00\x03\x04"
        untyped = b"\x05\x02\x00\x03\x00\x04"
        wide = b"\x07\x02\x00\x01\x00\x03\x00\x00\x00\x04"
        self.assertEqual(_decode_loc_type(typed + untyped + b"\x00")["models"], ((2,), (3,)))
        self.assertEqual(_decode_loc_type(untyped + typed + b"\x00")["models"], ((3, 4),))
        self.assertEqual(_decode_loc_type(typed + wide + b"\x00")["models"], ((65539, 4),))

    def test_multiloc_widths_explicit_defaults_and_null_variants(self):
        from api.parsers.multiloc_builder import build_multiloc_table
        from engine.interact.interaction_dispatcher import InteractionDispatcher
        from types import SimpleNamespace

        # TSPS: 77/92 use u2, 97/98 use signed g3, 92/98 add fallback.
        for opcode, width, explicit in ((77, 2, False), (92, 2, True),
                                        (97, 3, False), (98, 3, True)):
            with self.subTest(opcode=opcode):
                first = 0x12345 if width == 3 else 0x1234
                null = (2 ** (8 * width) - 1).to_bytes(width, "big")
                payload = (bytes([opcode]) + b"\x00\x11\xff\xff"
                           + ((first + 1).to_bytes(width, "big") if explicit else b"")
                           + b"\x01" + first.to_bytes(width, "big") + null + b"\x00")
                selectors = (set(), set())
                decoded = _decode_loc_type(payload, selectors)
                self.assertEqual(selectors, ({17}, set()))
                self.assertEqual(decoded["multiloc"]["variants"], (first, None))
                table = build_multiloc_table({1: decoded})
                fallback = first + 1 if explicit else None
                self.assertEqual(table, {1: ("varbit", 17, {0: first}, fallback)})
                dispatcher = InteractionDispatcher(None, None)
                dispatcher._multiloc_table = table
                for selector_value, expected in [(0, first), (1, fallback), (9, fallback)]:
                    session = SimpleNamespace(varps=SimpleNamespace(
                        get_varbit=lambda _key: selector_value))
                    self.assertEqual(dispatcher._resolve_multiloc(session, 1), expected)
