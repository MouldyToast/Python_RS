"""The same five-byte field carries unsigned bits, signed IDs or ZigZag values."""
import unittest

from api.cache.cache_store import read_uleb128
from net.client_encoders import if_script_trigger
from net.interface_codecs import decode_if_script_trigger
from net.script_codecs import run_client_script


# Injected df.fk field writers, including ze.cq for each scalar.
HEADER = bytes.fromhex('ffff ff7f ab031100 56781234')
ARGS = (150, -1, 0, 1, -64, 63, 64, -65, 2147483647, -2147483648)
BODY = bytes.fromhex('ac02 01 00 02 7f 7e 8001 8101 feffffff0f ffffffff0f')


class PackedIntTests(unittest.TestCase):
    def test_header_and_absent_arguments(self):
        for cut in range(len(HEADER)):
            self.assertIsNone(decode_if_script_trigger(HEADER[:cut]))
        self.assertEqual(decode_if_script_trigger(HEADER)['args'], [])

    def test_unsigned_bits_and_each_truncated_prefix(self):
        for wire, value in (('00', 0), ('7f', 127), ('8000', 0), ('8100', 1),
                            ('8001', 128), ('808001', 16384), ('80808001', 2097152),
                            ('8080808008', 2147483648), ('ffffffff0f', 4294967295)):
            data = bytes.fromhex(wire)
            self.assertEqual(read_uleb128(b'*' + data + b'c', 1), (value, len(data) + 1))
            for cut in range(len(data)):
                with self.assertRaises(IndexError):
                    read_uleb128(b'*' + data[:cut], 1)
                if cut:
                    self.assertIsNone(decode_if_script_trigger(HEADER + b"\0" + data[:cut]))
        with self.assertRaises(IndexError):
            read_uleb128(b'\0', -1)

    def test_reject_excess_fifth_bits_even_with_a_valid_first_argument(self):
        for high in range(16, 256):
            wire = bytes([128, 128, 128, 128, high, 1])
            with self.assertRaises(ValueError):
                read_uleb128(wire, 0)
            self.assertIsNone(decode_if_script_trigger(HEADER + b'\0' + wire))

    def test_trigger_and_script_array_wire_bytes(self):
        self.assertEqual(if_script_trigger(939 << 16 | 17, -1, 0x12345678, ARGS),
                         ((52, -2), HEADER + BODY))
        self.assertEqual(decode_if_script_trigger(HEADER + BODY), {
            'interface_id': 939, 'component_id': 17, 'sub': -1, 'obj': -1,
            'crc': 0x12345678, 'args': list(ARGS),
        })
        self.assertEqual(decode_if_script_trigger(HEADER + b'\x81\0')['args'], [-1])
        self.assertEqual(run_client_script(42, ARGS)[1], b'W\0\x0a' + BODY + bytes.fromhex('0000002a'))
        self.assertEqual(run_client_script(42, [0] * 128)[1],
                         b'W\0\x80\1' + bytes(128) + bytes.fromhex('0000002a'))

    def test_out_of_range_integers_cannot_generate_undecodable_packets(self):
        for value in (-2147483649, 2147483648):
            with self.assertRaises(OverflowError):
                if_script_trigger(0, -1, 0, [value])
            with self.assertRaises(OverflowError):
                run_client_script(42, [value])
