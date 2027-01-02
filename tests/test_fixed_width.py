"""Revision 243 fixed fields. Expected values come from the injected client."""
import struct
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.cache import enum_type
from api.cache.cache_store import I32, U16, U32
from api.cache.db_repository import _DbBuffer, load_db_row, load_db_table
from api.cache.definition_reader import (
    DefinitionBuffer, I16, I64, read_nullable_loc, read_nullable_u16, read_params, read_u16, read_u24,
)
from api.cache.world_entity_repository import load_world_entity_type
from engine.game.npc_type_decoder import decode_npc
from engine.game.obj_type_decoder import decode_all_objs, decode_obj
from engine.map.map_loader import MapDataError, _decode_loc_type, load_loc_types
from net.packet_buffer import PacketBuffer
from net.packet_framing import JagBuf


class FixedFieldTests(unittest.TestCase):
    def test_cursor_boundaries_and_truncated_prefixes(self):
        for field, width, signed in ((None, 1, False), (U16, 2, False), (I16, 2, True),
                                     (I32, 4, True), (U32, 4, False), (I64, 8, True)):
            high = 1 << (width * 8 - 1)
            for bits in (0, 1, high - 1, high, 2 * high - 2, 2 * high - 1):
                data = b'!' + bits.to_bytes(width, 'big')
                buf = DefinitionBuffer(data + b'*', 'field')
                buf.offset = 1
                expected = bits - high * 2 if signed and bits >= high else bits
                with self.subTest(field=field, bits=bits):
                    self.assertEqual(buf.integer(field), expected)
                    self.assertEqual(buf.offset, 1 + width)
                    self.assertEqual(buf.integer(), 42)
                    for cut in range(width):
                        buf = DefinitionBuffer(data[:1 + cut], 'field')
                        buf.offset = 1
                        with self.assertRaisesRegex(ValueError, 'field at byte 1: unexpected end'):
                            buf.integer(field)
                        self.assertEqual(buf.offset, 1)
                    buf.offset = -1
                    with self.assertRaisesRegex(ValueError, 'byte -1'):
                        buf.integer(field)
                    self.assertEqual(buf.offset, -1)

    def test_unsigned_keys_and_signed_loc_ids(self):
        for word, expected in (('000000', 0), ('00ffff', 65535), ('7fffff', 8388607),
                               ('800000', -8388608), ('fffffe', -2), ('ffffff', None)):
            data = bytes.fromhex('aa' + word + '55')
            self.assertEqual(read_u24(data, 1), int(word, 16))
            self.assertEqual(read_nullable_loc(data, 1), (expected, 4))
        self.assertEqual(read_u16(b'!\xff\xff', 1), (65535, 3))
        self.assertEqual(read_nullable_u16(b'!\xff\xff', 1), (None, 3))
        for read, size in ((read_u16, 2), (read_nullable_u16, 2),
                           (read_u24, 3), (read_nullable_loc, 3)):
            for pos in (-1, *range(1, size + 1)):
                with self.assertRaises(IndexError):
                    read(bytes(size), pos)

    def test_db_long_dispatch_and_atomic_failures(self):
        for wire in ('31', '38', '47', '6e', '73', '74', '80d5'):
            for load, header in ((load_db_row, '030100'), (load_db_table, '010180')):
                data = bytes.fromhex(header + '01' + wire + '01 8000000000000000 ff 00')
                result = load(7, data)
                columns = result.columns if load is load_db_row else result
                self.assertEqual(columns[0].values, ((-9223372036854775808,),))
                for cut in range(len(data)):
                    with self.assertRaisesRegex(ValueError, 'DB (row|table) 7 at byte'):
                        load(7, data[:cut])
        for kind, width in ((0, 4), (49, 8)):
            for cut in range(width):
                buf = _DbBuffer(bytes(1 + cut), 'DB row 9')
                buf.offset = 1
                with self.assertRaisesRegex(ValueError, 'DB row 9 at byte 1: unexpected end'):
                    buf.value(kind)
                self.assertEqual(buf.offset, 1)

    def test_long_enum_default_and_ordered_entries(self):
        data = bytes.fromhex('08 ffffffffffffffff 07 0002 ffffffff 8000000000000000'
                             ' 80000000 7fffffffffffffff 00')
        index = SimpleNamespace(group_file_ids={8: [7]})
        files = {}
        with patch.object(enum_type.ArchiveIndex, 'parse', return_value=index), patch.object(
                enum_type, 'read_group_files', return_value=files):
            self.assertEqual(enum_type.load_enum(None, 7), {})
            for cut in range(len(data)):
                files[7] = data[:cut]
                with self.assertRaises((IndexError, struct.error)):
                    enum_type.load_enum(None, 7)
            files[7] = data
            self.assertEqual(list(enum_type.load_enum(None, 7).items()),
                             [(-1, -(1 << 63)), (-(1 << 31), (1 << 63) - 1)])

    def test_world_geometry_and_unused_fields(self):
        data = bytes.fromhex('02 ff 04 8000 05 ffff 06 7fff 07 0001 08 ffff 09 8000'
                             ' 14 ffff 17 01 18 02 1c 19 ffff 1b 8000 00')
        world = load_world_entity_type(4, data)
        self.assertEqual((world.base_plane, world.base_x_offset, world.base_y_offset,
                          world.bounds_x, world.bounds_y, world.bounds_width, world.bounds_height,
                          world.idle_animation_id, world.scene_tint_hsl),
                         (255, -32768, -1, 32767, 1, 65535, 32768, 65535, 32768))
        for cut in range(len(data)):
            with self.assertRaisesRegex(ValueError, 'World entity 4 at byte'):
                load_world_entity_type(4, data[:cut])


class EntityFieldTests(unittest.TestCase):
    def assert_prefixes(self, decode, data):
        for cut in range(len(data)):
            with self.subTest(record=data.hex(), cut=cut):
                with self.assertRaises((IndexError, struct.error, ValueError)):
                    decode(data[:cut])
        return decode(data)

    def test_item_wear_slots_models_and_signed_cost(self):
        item = self.assert_prefixes(lambda b: decode_obj(1, b), bytes.fromhex(
            '0d7f0e801bff 2d8000000000 2effffffff 2f7fffffff 32fffffffe 0c80000000 00'))
        self.assertEqual((item.wearpos1, item.wearpos2, item.wearpos3), (127, 128, 255))
        self.assertEqual(item.manwear, [-2147483648, -1, 2147483647])
        self.assertEqual(item.womanwear, [-1, -1, -2])
        self.assertEqual(item.cost, -2147483648)
        self.assertEqual(decode_obj(0, b'\0').wearpos1, -1)
        self.assertEqual(decode_obj(0, bytes.fromhex('2d800000000000')).manwear, [-2147483648])

    def test_stack_weight_after_last_mode(self):
        for modes, expected in (('', -32768), ('0b', 0), ('0ba0', -32768), ('a00b', 0)):
            for record in (modes + '4b800000', '4b8000' + modes + '00'):
                obj = decode_obj(7, bytes.fromhex(record))
                self.assertEqual((obj.stackable, obj.weight), (expected == 0, expected))
        self.assertEqual(decode_obj(7, bytes.fromhex('4b7fff00')).weight, 32767)

    def test_colour_bit_patterns_replace_previous_arrays(self):
        data = bytes.fromhex('280100010002 28018000ffff 29017fff8000 00')
        for decode in (decode_obj, decode_npc):
            self.assert_prefixes(lambda b: decode(2, b), data)
        obj = decode_obj(2, data)
        npc = decode_npc(2, data)
        self.assertEqual((obj.recolor, obj.retexture), ({32768: 65535}, {32767: 32768}))
        self.assertEqual((npc.recol_s, npc.recol_d, npc.retex_s, npc.retex_d),
                         ([32768], [65535], [32767], [32768]))

    def test_npc_models_light_and_replaced_fallback(self):
        data = bytes.fromhex('3d02 80000000 ffffffff 3e01 7fffffff 6480 65ff'
                             ' 76 0001 ffff 0004 00 0002 6a 0001 ffff 01 0003 ffff 00')
        npc = self.assert_prefixes(lambda b: decode_npc(1, b), data)
        self.assertEqual((npc.models, npc.head_models), ([-2147483648, -1], [2147483647]))
        self.assertFalse(npc.has_model)
        self.assertEqual((npc.ambient, npc.contrast), (-128, -5))
        self.assertEqual((npc.multi_varbit, npc.multi_varp, npc.multi_npc_default, npc.multi_npc),
                         (1, None, None, [3, None]))

    def test_loc_normal_detail_and_selector_commit(self):
        with self.assertRaises(struct.error):
            _decode_loc_type(bytes.fromhex('070180'))
        data = bytes.fromhex('0601 80000000 0a 0701 00000002 0e03 00')
        loc = self.assert_prefixes(_decode_loc_type, data)
        self.assertEqual((loc['models'], loc['width']), (((-2147483648,),), 3))
        for record, ids in (('5c 0001 ffff ffff 01 8000 ffff 00', (32768, None)),
                            ('62 0001 ffff ffffff 01 800000 ffffff 00', (-8388608, None))):
            data = bytes.fromhex(record)
            selectors = set(), set()
            for cut in range(len(data)):
                with self.assertRaises(IndexError):
                    _decode_loc_type(data[:cut], selectors)
                self.assertEqual(selectors, (set(), set()))
            t = _decode_loc_type(data, selectors)['multiloc']
            self.assertEqual((t['variants'], t['fallback']), (ids, None))
            self.assertEqual(selectors, ({1}, set()))

    def test_parameters_unsigned_key_and_signed_values(self):
        data = bytes.fromhex('03 02 ffffff 8000000000000000 01 000001 4100 03 800000 ffffffff')
        expected = {16777215: -(1 << 63), 1: 'A', 8388608: -1}
        params = {}
        self.assertEqual(read_params(data, 0, params), len(data))
        self.assertEqual(params, expected)
        for decode in (decode_npc, decode_obj):
            t = self.assert_prefixes(lambda b: decode(1, b), b'\xf9' + data + b'\0')
            self.assertEqual(t.params, expected)
        loc = self.assert_prefixes(_decode_loc_type, b'\xf9' + data + b'\x0e\x03\0')
        self.assertEqual(loc['width'], 3)

    def test_entity_ops_and_skipped_fields(self):
        conditional = '01 ffff 0002 80000000 00000000 4100'
        sub = '01 8000 ffff 0002 80000000 00000000 4200'
        for decode, base, tail, attr in ((lambda b: decode_obj(1, b), 200, '0d03', 'wearpos1'),
                                         (lambda b: decode_npc(1, b), 251, '0c03', 'size'),
                                         (_decode_loc_type, 100, '0e03', 'width')):
            # Injected action objects need a parent and, for the last rule, a sub-action.
            prefix = bytes.fromhex('1f4100') + bytes([base]) + bytes.fromhex('01014200')
            rule = bytes([base + 2]) + bytes.fromhex('010001ffff000280000000000000004200' + tail + '00')
            record = self.assert_prefixes(decode, prefix + rule)
            self.assertEqual(record[attr] if base == 100 else getattr(record, attr), 3)
            # Server projections also consume isolated payloads without materialising a menu.
            for k, value in enumerate(('01024100', conditional, sub)):
                data = bytes([base + k]) + bytes.fromhex(value + tail + '00')
                result = self.assert_prefixes(decode, data)
                self.assertEqual(result[attr] if base == 100 else getattr(result, attr), 3)
            if base == 251:
                self.assertEqual(result.conditional_sub_ops,
                                 {(1, 32768): [(65535, 2, -2147483648, 0, 'B')]})

    def test_fixed_skips_require_complete_payload_and_next_opcode(self):
        for decode, tail, groups in (
            (lambda b: decode_obj(1, b).wearpos1, '0d03', {
                1: (42, 113, 114, 115, 208), 2: (4, 5, 6, 7, 8, 95, 99, 204, 205, 207, 209, 210, 211),
                3: (125, 126), 4: (44, 51, 52, 53, 54, *range(100, 110), 203), 5: (45, 48)}),
            (lambda b: decode_npc(1, b).size, '0c03', {
                1: (149, 151), 2: (42, 146), 4: (148,), 6: (150,), 7: (152,)}),
            (lambda b: _decode_loc_type(b)['width'], '0e03', {
                1: (19, 28, 29, 39, 75, 81, 91, 95, 96), 2: (24, 42, 61, 65, 66, 67, 68, 70, 71, 72, 82, 200),
                4: (78,), 6: (93,), 7: (79,)}),
        ):
            for size, codes in groups.items():
                for op in codes:
                    data = bytes([op]) + bytes(size) + bytes.fromhex(tail + '00')
                    self.assertEqual(self.assert_prefixes(decode, data), 3)

    def test_counted_and_optional_payloads(self):
        for read, tail, payloads in (
            (lambda b: decode_obj(1, b).wearpos1, '0d03',
             ('094100', '2b0102410000', 'a100028000ffff')),
            (lambda b: decode_npc(1, b).size, '0c03',
             ('98000100020304028000ffff', 'cb008000000001')),
            (lambda b: _decode_loc_type(b)['width'], '0e03',
             ('4f000100020304028000ffff', '28018000ffff', '29018000ffff',
              '0701000000010601800000000a', '0601000000010a070180000000')),
        ):
            for payload in payloads:
                self.assertEqual(self.assert_prefixes(read, bytes.fromhex(payload + tail + '00')), 3)
        offsets = decode_obj(1, bytes.fromhex('7d807fff7eff008000'))
        self.assertEqual((offsets.manwear_offset, offsets.womanwear_offset),
                         ((-128, 127, -1), (-1, 0, -128)))
        self.assertEqual(decode_obj(1, bytes.fromhex('a100028000ffff00')).holding_whitelist,
                         (32768, 65535))

    def test_bad_loc_identifies_the_file(self):
        index = SimpleNamespace(group_file_ids={6: [7]}, group_crcs={})
        cache = SimpleNamespace(read_group=lambda a, g: bytes.fromhex('00 00000003 070180'))
        with patch('engine.map.map_loader.ArchiveIndex.parse', return_value=index):
            with self.assertRaisesRegex(MapDataError, 'Invalid location definition 2/6/7') as caught:
                load_loc_types(cache)
        self.assertIsInstance(caught.exception.__cause__, struct.error)

    def test_bad_item_skipped_without_consuming_next_record(self):
        files = {1: bytes.fromhex('2d80000000'), 2: bytes.fromhex('0d8000')}
        with patch('engine.game.obj_type_decoder.ArchiveIndex.parse'), patch(
                'engine.game.obj_type_decoder.read_group_files', return_value=files), self.assertLogs(
                'rsprox.obj_type_decoder', level='WARNING'):
            result = decode_all_objs(None)
        self.assertEqual(list(result), [2])
        self.assertEqual(result[2].wearpos1, 128)


class PacketFieldTests(unittest.TestCase):
    def test_alternate_orders_transforms_and_failure_positions(self):
        # Injected ze reads over 80 12 34 56 78 9a bc de. Each test starts at byte 1.
        data = bytes.fromhex('ff 80123456789abcde')
        jag = {
            'g1': 128, 'g1s': -128, 'g1_alt1': 0, 'g1_alt2': 128, 'g1_alt3': 0,
            'g2': 32786, 'g2s': -32750, 'g2_alt1': 4736, 'g2_alt2': 32914, 'g2_alt3': 4608,
            'g3': 8393268, 'g3_alt2': 8401938, 'g3_alt3': 1212468,
            'g4': -2146290602, 'g4_alt1': 1446253184, 'g4_alt2': 878084114, 'g4_alt3': 310400564,
        }
        stream = {name: jag[name] for name in ('g1', 'g2', 'g2s', 'g3', 'g4')}
        stream.update(g4u=0x80123456, g8=-9218247941278745378)
        for cls, fields, cursor in ((JagBuf, jag, 'pos'), (PacketBuffer, stream, 'reader_index')):
            for name, expected in fields.items():
                width = int(name[1])
                for cut in range(width + 1):
                    with self.subTest(buffer=cls, name=name, cut=cut):
                        buf = cls(data[:1 + cut])
                        self.assertEqual(buf.g1(), 255)
                        if cut == width:
                            self.assertEqual(getattr(buf, name)(), expected)
                            end = 1 + width
                        else:
                            if cls is PacketBuffer:
                                error = BufferError
                            elif name in ('g1', 'g1s', 'g1_alt1', 'g1_alt2', 'g4_alt2', 'g4_alt3') or width == 3:
                                error = IndexError
                            else:
                                error = struct.error
                            with self.assertRaises(error):
                                getattr(buf, name)()
                            end = 1 + cut if cls is PacketBuffer or width == 3 else 1
                        self.assertEqual(getattr(buf, cursor), end)
