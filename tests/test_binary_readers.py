"""Revision 243 injected Buffer and PacketBuffer controls, independent of Python writers."""
import struct
import unittest

from net.crypto import IsaacRandom
from net.packet_buffer import PacketBuffer
from net.packet_framing import JagBuf, PacketReader
from net.protocol_defs_r243 import ClientProt
from net.rebuild import npc_build_base
from net.worldentity_codecs import tracked_world_views


class BinaryReaders(unittest.TestCase):
    def test_transformed_fields_and_all_partial_cursors(self):
        # ze.cv/ex/es/ej/eh, ce/cg/ek/eb/en, ln/fw/ei, cu/ft/fv/fb and cf.
        data = bytes.fromhex("80123456789abcde")
        fields = {
            "g1": 128, "g1s": -128, "g1_alt1": 0, "g1_alt2": 128, "g1_alt3": 0,
            "g2": 32786, "g2s": -32750, "g2_alt1": 4736, "g2_alt2": 32914,
            "g2_alt3": 4608, "g3": 8393268, "g3_alt2": 8401938, "g3_alt3": 1212468,
            "g4": -2146290602, "g4_alt1": 1446253184, "g4_alt2": 878084114,
            "g4_alt3": 310400564, "g4u": 0x80123456, "g8": -9218247941278745378,
        }
        indexed = {"g1", "g1s", "g1_alt1", "g1_alt2", "g4_alt2", "g4_alt3"}
        for cls in (JagBuf, PacketBuffer):
            for name, value in fields.items():
                if cls is JagBuf and name in ("g4u", "g8"):
                    continue
                if cls is PacketBuffer and ("alt" in name or name == "g1s"):
                    continue
                width = int(name[1])
                for n in range(width + 1):
                    with self.subTest(cls=cls, name=name, n=n):
                        buf = cls(b"!" + data[:n])
                        buf.g1()
                        read = getattr(buf, name)
                        if n == width:
                            self.assertEqual(read(), value)
                            end = 1 + width
                        elif cls is PacketBuffer:
                            with self.assertRaisesRegex(BufferError, "Buffer underflow"):
                                read()
                            end = 1 + n
                        else:
                            error = IndexError if name in indexed or width == 3 else struct.error
                            with self.assertRaises(error):
                                read()
                            end = 1 + n if width == 3 else 1
                        self.assertEqual(buf.pos if cls is JagBuf else buf.reader_index, end)

    def test_fragmented_and_coalesced_headers(self):
        # zd.br with seed 1,2,3,4 for client opcodes 10,20,27,7.
        wire = bytes.fromhex("48 abcd 4b 02 dead 8e 0003 aabbcc 4b")
        packets = [(10, b"\xab\xcd"), (20, b"\xde\xad"), (27, b"\xaa\xbb\xcc"), (7, b"")]
        for cut in range(len(wire) + 1):
            cipher = IsaacRandom([1, 2, 3, 4])
            reader = PacketReader(cipher, ClientProt)
            first = reader.decode_all(wire[:cut])
            self.assertEqual(first, packets[:sum(cut >= end for end in (3, 7, 13, 14))])
            self.assertIsNone(reader.decode_next())
            self.assertEqual(cipher.call_count, sum(cut > start for start in (0, 3, 7, 13)))
            self.assertEqual(first + reader.decode_all(wire[cut:]), packets)
            self.assertEqual(cipher.call_count, 4)

    def test_unknown_drops_current_buffer_and_consumes_one_header(self):
        cipher = IsaacRandom([1, 2, 3, 4])
        reader = PacketReader(cipher, ClientProt)
        with self.assertLogs("rsprox.gameserver", "WARNING") as log:
            self.assertEqual(reader.decode_all(b"\x3dgarbage"), [])
        self.assertIn("Unknown client opcode 255", log.output[0])
        self.assertEqual(reader.decode_all(b"\x3e"), [(7, b"")])
        self.assertEqual(cipher.call_count, 2)

    def test_rebuild_offsets_and_truncation(self):
        # ia.dk after GPI and dn.dc before instance templates.
        normal = bytes.fromhex("7fff 0110 8102")
        instance = bytes.fromhex("7f 0110 0201 0000")
        self.assertEqual(npc_build_base(bytes(4608) + normal), (3152, 4056))
        self.assertEqual(npc_build_base(instance, instanced=True), (3152, 4056))
        for n in range(4):
            with self.assertRaises(ValueError):
                npc_build_base(normal[:n])
            with self.assertRaises(ValueError):
                npc_build_base(instance[:1+n], instanced=True)

    def test_world_view_signed_type_unsigned_view_and_both_extension_orders(self):
        # ix.ao reads high-resolution flags after coordinates, ADD flags
        # transformed before the type. Both optional fields follow coordinates.
        previous = {42: (7, 2, 3)}
        high = bytes.fromhex("01 02 01 ff 03 7f 1214 01")
        add = bytes.fromhex("8001 02 7d 8000 5d 06 0102 03 7e 1214 02")
        last = bytes.fromhex("0001 02 80 ffff 3b 00")
        self.assertEqual(tracked_world_views(b"\x00" + last, {}), {1: (-1, 4, 5)})
        self.assertEqual(tracked_world_views(high + add + last, previous),
                         {42: (7, 2, 3), 32769: (-32768, 2, 3), 1: (-1, 4, 5)})
        for flags, extra in enumerate((b"", b"\x7f", b"\x12\x14\x01", b"\x7f\x12\x14\x01")):
            stationary = bytes((1, 1, flags)) + extra
            self.assertEqual(tracked_world_views(stationary + last, previous),
                             {42: (7, 2, 3), 1: (-1, 4, 5)})
            single = add[:3] + bytes((128 - flags,)) + add[4:11] + extra
            self.assertEqual(tracked_world_views(b"\x00" + single + last, {}),
                             {32769: (-32768, 2, 3), 1: (-1, 4, 5)})
        for n in range(1, len(add)):
            with self.assertRaises(IndexError if n <= 7 else ValueError):
                tracked_world_views(b"\x00" + add[:n], previous)
        self.assertEqual(previous, {42: (7, 2, 3)})
        with self.assertRaisesRegex(ValueError, "Unsupported world entity"):
            tracked_world_views(b"\x01\x01\x04", previous)
