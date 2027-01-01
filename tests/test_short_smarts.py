"""Revision 243 unsigned smarts, checked scenery deltas and DB table IDs."""
import struct
import unittest

from api.cache.cache_store import read_incr_short_smart, read_short_smart
from api.cache.db_repository import DbColumn, _DbBuffer, load_db_row, load_db_table
from engine.map.map_loader import decode_locs, WorldPreparationError
from tests.test_parallel_world import WorldFixture, square
from tests.test_static_world import terrain


class ShortSmartTests(unittest.TestCase):
    def test_all_wire_values_and_next_offset(self):
        for value in range(128):
            self.assertEqual(read_short_smart(bytes([42, value, 99]), 1), (value, 2))
        for word in range(32768, 65536):
            data = b'*' + word.to_bytes(2) + b'c'
            self.assertEqual(read_short_smart(data, 1), (word & 0x7fff, 3))

    def test_bad_offsets_and_incomplete_payloads(self):
        for read in (read_short_smart, read_incr_short_smart):
            for pos in (-2, -1, 2, 3):
                with self.assertRaises(IndexError):
                    read(b'\0\0', pos)
            for first in range(128, 256):
                with self.assertRaisesRegex(struct.error, 'offset 1'):
                    read(bytes([0, first]), 1)

    def test_repeated_escapes_and_every_incomplete_prefix(self):
        for wire, expected in (('00', 0), ('8000', 0), ('807f', 127), ('8080', 128),
                               ('fffe', 32766), ('ffff00', 32767), ('ffff8000', 32767),
                               ('ffff01', 32768), ('ffffffff7f', 65661), ('fffffffffffe', 98300)):
            data = bytes.fromhex('42' + wire)
            with self.subTest(wire=wire):
                self.assertEqual(read_incr_short_smart(data + b'c', 1), (expected, len(data)))
                for cut in range(1, len(data)):
                    with self.assertRaises(IndexError if cut % 2 else struct.error):
                        read_incr_short_smart(data[:cut], 1)

    def test_reject_overflow_including_a_wrap_to_the_zero_terminator(self):
        runs = b'\xff\xff' * 65538
        self.assertEqual(read_incr_short_smart(runs + b'\1', 0), (2147483647, 131077))
        for data in (runs + b'\2', runs + b'\xff\xff\0', runs * 2 + b'\4', runs * 2 + b'\5'):
            with self.assertRaisesRegex(ValueError, 'incremental smart.*offset 1'):
                read_incr_short_smart(b'*' + data, 1)
        with self.assertRaises(IndexError):
            read_incr_short_smart(runs + b'\xff\xff', 0)
        with self.assertRaises(struct.error):
            read_incr_short_smart(runs + b'\xff\xff\x80', 0)

    def test_nonminimal_deltas_and_both_terminators(self):
        data = bytes.fromhex('8001 8001 2a 8000 8000')
        self.assertEqual(decode_locs(data), [(0, 0, 0, 0, 10, 2)])
        errors = (struct.error, ValueError, struct.error, IndexError,
                  ValueError, struct.error, ValueError, struct.error)
        for cut, error in enumerate(errors, 1):
            with self.assertRaises(error):
                decode_locs(data[:cut])


class SceneryOverflowTests(WorldFixture):
    def test_checked_sum_and_failed_preparation_do_not_publish(self):
        # First run reaches ID 2147483646. A second legal delta can overflow it.
        first = b'\xff\xff' * 65538 + b'\1\0'
        self.assertEqual(decode_locs(first + b'\1\1\x28\0\0'),
                         [(2147483647, 0, 0, 0, 10, 0)])
        for data, error in ((first + b'\2\0\0', 'scenery ID.*offset 131078'),
                            (b'\xff\xff' * 65539 + b'\0\0\0', 'incremental smart.*offset 0')):
            root = self.fixture({257: square(terrain((0, 0, 0, [2, 6])), data)})
            for workers in (0, 4):
                with self.subTest(workers=workers, error=error):
                    loader = self.open_loader(root)
                    with self.assertRaisesRegex(WorldPreparationError, 'scenery 5/257: Invalid scenery .*' + error):
                        loader.prepare_world(workers=workers)
                    self.assertFalse(loader.world_ready or loader.is_square_ready(1, 1))
                    self.assertFalse(loader._water_tiles or loader._loc_squares or loader.loc_angles)


class DbSmartTests(unittest.TestCase):
    def test_table_ids_match_injected_row_constructor(self):
        self.assertEqual(load_db_row(1, b'\0').table_id, -1)
        for wire, expected in (('00', 0), ('7f', 127), ('8000', 0), ('8001', 128),
                               ('a601', 166), ('808001', 16384), ('80808001', 2097152),
                               ('8080808000', 0), ('ffffffff07', 2147483647),
                               ('8080808008', -2147483648), ('ffffffff0f', -1)):
            data = bytes.fromhex('04' + wire)
            with self.subTest(wire=wire):
                self.assertEqual(load_db_row(1, data + b'\0').table_id, expected)
                buf = _DbBuffer(data + b'c', 'row')
                buf.offset = 1
                self.assertEqual((buf.packed_id(), buf.offset), (expected, len(data)))
                for cut in range(1, len(data)):
                    buf = _DbBuffer(data[:cut], 'row')
                    buf.offset = 1
                    with self.assertRaisesRegex(ValueError, f'row at byte {cut}: unexpected end'):
                        buf.packed_id()
                    self.assertEqual(buf.offset, cut)

    def test_invalid_fifth_byte_stops_before_sixth(self):
        for last in (16, 127, 128, 255):
            buf = _DbBuffer(bytes([4, 128, 128, 128, 128, last, 1]), 'DB row 7')
            buf.offset = 1
            with self.assertRaisesRegex(ValueError, 'DB row 7 at byte 1: invalid packed table ID'):
                buf.packed_id()
            self.assertEqual(buf.offset, 6)

    def test_row_and_schema_share_smart_types_and_counts(self):
        for load, header, label in ((load_db_row, '030100', 'row'), (load_db_table, '010180', 'table')):
            data = bytes.fromhex(header + ' 01 8000 8001 0000002a ff 00')
            result = load(7, data)
            columns = result.columns if label == 'row' else result
            self.assertEqual(columns[0], DbColumn((0,), ((42,),)))
            for cut, start in ((4, 4), (5, 4), (6, 6), (7, 6)):
                with self.assertRaisesRegex(ValueError, f'DB {label} 7 at byte {start}: truncated unsigned'):
                    load(7, data[:cut])
            with self.assertRaisesRegex(ValueError, 'byte 4: unknown script variable type 32767'):
                load(7, bytes.fromhex(header + ' 01 ffff'))
        buf = _DbBuffer(b'*\x80', 'row')
        buf.offset = 1
        with self.assertRaises(ValueError):
            buf.smart()
        self.assertEqual(buf.offset, 1)
