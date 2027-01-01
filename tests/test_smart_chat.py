"""Frozen injected-client bytes. The Python writer is not the decoder oracle."""
import asyncio
import unittest
from hashlib import sha256
from pathlib import Path

from net.huffman import HuffmanCodec
from net.input_codecs import decode_message_public
from net.native_client_r243 import NativeClientR243
from net.packet_framing import JagBuf, PacketReader, PacketWriter, VAR_BYTE
from net.player_masks import encode_chat
from net.protocol_defs_r243 import ClientProt
from net.social_codecs import decode_private


class ChatSmartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        table = Path(__file__).resolve().parents[1] / 'data/osrs-dumps/binary/huffman'
        cls.codec = HuffmanCodec(table.read_bytes())

    def test_compressed_strings_and_all_prefixes(self):
        for text, hex_wire in (('', '00'), ('A', '010680'), ('hello', '05838c70'),
                               ('A€Ÿ', '030680006a23e4e0'), ('Test 123!', '09137bc4008060068080')):
            wire = bytes.fromhex(hex_wire)
            with self.subTest(text=text):
                self.assertEqual(self.codec.encode(text), wire)
                self.assertEqual(self.codec.decode(b'*' + wire + b'c', 1), text)
                self.assertEqual(self.codec.decode(b'\x80' + wire), text)
                for data in (wire, b'\x80' + wire):
                    for cut in range(len(data)):
                        with self.assertRaises(IndexError):
                            self.codec.decode(b'*' + data[:cut], 1)
        with self.assertRaises(IndexError):
            self.codec.decode(b'\0', -1)

    def test_length_boundaries_and_bit_order(self):
        # gg.al compresses A as the nine bits 000001101, padded only at the end.
        for n, prefix, digest in (
            (127, '7f', 'f469a95701eb3f015c843094d8ae821fc5f9fdca985a95ccdcfbf87c1e59eaf2'),
            (128, '8080', '520104c41e2d9807d3bb0033c62a66f41c25c41874d201801f4560cbc933b848'),
            (255, '80ff', '492cbeaa935da6768fa548c1a9ea8b7a2296ec6b586183c17f85c545b58834e3'),
            (32767, 'ffff', '584f8d91378fbd27c7597820a445e0bbb86541b913c36fab63bae596119e6e2b'),
        ):
            bits = '000001101' * n
            payload = int(bits + '0' * (-len(bits) % 8), 2).to_bytes((len(bits) + 7) // 8)
            wire = bytes.fromhex(prefix) + payload
            self.assertEqual(sha256(wire).hexdigest(), digest)
            self.assertEqual(self.codec.decode(wire), 'A' * n)
            self.assertEqual(self.codec.encode('A' * n), wire)
            with self.assertRaises(IndexError):
                self.codec.decode(wire[:-1])
        with self.assertRaises(ValueError):
            self.codec.encode('A' * 32768)

    def test_public_pattern_trailer_private_recipient_and_mask(self):
        message = decode_message_public(bytes.fromhex('030d01 07 05838c70 02'), self.codec)
        self.assertEqual((message.message, message.pattern, message.clan_type), ('hello', b'\7', 2))
        with self.assertRaises(IndexError):
            decode_message_public(bytes.fromhex('030d01 07 80 02'), self.codec)
        name, body = decode_private(bytes.fromhex('5800 05838c70'))
        self.assertEqual((name, self.codec.decode(body)), ('X', 'hello'))
        self.assertEqual(encode_chat(('hello', 13, 1, b'\7'), self.codec),
                         bytes.fromhex('010d 8000 7c f00c0385 07'))


class CipherBytes:
    """Distinct predetermined low bytes make an extra cipher call observable."""

    def __init__(self):
        self.values = iter((255, 2, 3))
        self.call_count = 0

    def next_int(self):
        self.call_count += 1
        return next(self.values)


class SmartPacketTests(unittest.IsolatedAsyncioTestCase):
    async def test_injected_opcode_stream_and_bit_boundaries(self):
        # zd.ie peeks without advancing. zd.ab consumes one cipher word per byte.
        stream = asyncio.StreamReader()
        stream.feed_data(bytes.fromhex('97ef1ff94b45c261'))
        stream.feed_eof()
        client = NativeClientR243(stream, None, [1, 2, 3, 4], 1)
        client._sizes = dict.fromkeys((127, 128, 32767, 0), 0)
        for opcode, calls in ((127, 1), (128, 3), (32767, 5), (0, 6), (0, 8)):
            self.assertEqual(await client.receive(), (opcode, b''))
            self.assertEqual(client._inbound.call_count, calls)

        # Injected zd.ap starting one byte into aa bc de.
        buf = JagBuf()
        buf.p1(0xaa)
        buf.init_bit_access()
        for width, value in ((3, 5), (6, 57), (5, 23), (2, 2)):
            buf.p_bits(width, value)
        buf.finish_bit_access()
        self.assertEqual((buf.pos, buf.to_bytes()), (3, bytes.fromhex('aabcde')))

    async def test_two_cipher_calls_for_wide_opcode_then_one_for_narrow(self):
        wire = bytes.fromhex('7f82 01 41 08 01 42')
        writer = PacketWriter(CipherBytes())
        self.assertEqual(writer.write_packet(128, VAR_BYTE, b'A') +
                         writer.write_packet(5, VAR_BYTE, b'B'), wire)
        for cut in range(len(wire) + 1):
            stream = asyncio.StreamReader()
            stream.feed_data(wire[:cut])
            stream.feed_eof()
            client = NativeClientR243(stream, None, [0] * 4, 1)
            client._inbound = CipherBytes()
            client._sizes = {128: VAR_BYTE, 5: VAR_BYTE}
            for end, expected in ((4, (128, b'A')), (7, (5, b'B'))):
                if cut < end:
                    with self.assertRaises(asyncio.IncompleteReadError):
                        await client.receive()
                    break
                self.assertEqual(await client.receive(), expected)
            self.assertEqual(client._inbound.call_count, min(2, cut) + int(cut > 4))

    async def test_fragmented_client_chat_does_not_consume_cipher_twice(self):
        # MESSAGE_PUBLIC (20, byte length) and MESSAGE_PRIVATE (27, short length).
        reader = PacketReader(CipherBytes(), ClientProt)
        for wire, opcode, header in (('13 07 00000005838c70', 20, 2), ('1d 0006 580005838c70', 27, 3)):
            data = bytes.fromhex(wire)
            for byte in data[:-1]:
                reader.feed(bytes([byte]))
                self.assertIsNone(reader.decode_next())
            reader.feed(data[-1:])
            self.assertEqual(reader.decode_next(), (opcode, data[header:]))
        self.assertEqual(reader.cipher.call_count, 2)
