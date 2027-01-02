"""Native revision-243 TCP session used by the browser gateway's upstream side."""

import asyncio
import secrets
import struct

from api.cache.cache_store import U16
from config import CURRENT_REVISION
from net import client_encoders
from net.crypto import PUBLIC_EXPONENT, IsaacRandom, XTEA_DELTA, XTEA_MASK, XTEA_ROUNDS
from net.packet_framing import JagBuf, PacketWriter, PROTOCOL_CAPACITY, VAR_BYTE, VAR_SHORT
from net.messages import MoveGameClick, MoveMinimapClick
from net.protocol import encode_game_click, encode_minimap_click
from net.protocol_defs_r243 import ClientProt, ServerProt
from net.rebuild import decode_login
from net.session_codecs import LoginDisplay
from net.worldentity_codecs import encode_world_entity_option


def _xtea_encrypt(data: bytes, key: list[int]) -> bytes:
    """Encrypt complete XTEA blocks for a native login payload."""
    if len(data) % 8:
        raise ValueError("XTEA data must contain complete blocks")
    result = bytearray()
    for v0, v1 in struct.iter_unpack(">II", data):
        total = 0
        for _ in range(XTEA_ROUNDS):
            v0 = (v0 + ((((v1 << 4) ^ (v1 >> 5)) + v1) ^ (total + key[total & 3]))) & XTEA_MASK
            total = (total + XTEA_DELTA) & XTEA_MASK
            v1 = (v1 + ((((v0 << 4) ^ (v0 >> 5)) + v0) ^ (total + key[(total >> 11) & 3]))) & XTEA_MASK
        result.extend(struct.pack(">II", v0, v1))
    return bytes(result)


class LoginRejected(ConnectionError):
    def __init__(self, code: int):
        self.code = code
        super().__init__(f"Revision-243 login rejected (status {code})")


class NativeClientR243:
    """One upstream connection. Call receive serially from one consumer."""

    def __init__(self, reader, writer, seeds, player_index, staff_mod_level=0):
        self._reader = reader
        self._writer = writer
        self._outbound = PacketWriter(IsaacRandom(seeds))
        self._inbound = IsaacRandom([(seed + 50) & 0xFFFFFFFF for seed in seeds])
        self._sizes = ServerProt.get_size_by_opcode()
        self.player_index = player_index
        self.staff_mod_level = staff_mod_level

    @classmethod
    async def connect(cls, host, port, modulus, username, password, *, timeout=10,
                      display=LoginDisplay.NATIVE):
        # Credentials must round-trip. Never substitute '?' for an unsupported character.
        name = username.encode("cp1252")
        secret = password if isinstance(password, bytes) else password.encode("cp1252")
        if not name or not secret or b"\0" in name or b"\0" in secret:
            raise ValueError("Missing or invalid login credentials")
        modulus_size = (modulus.bit_length() + 7) // 8
        rsa_block_size = 1 + 16 + 8 + 6 + len(secret) + 1
        if modulus <= 0 or rsa_block_size >= modulus_size:
            raise ValueError("Login block exceeds the RSA modulus")

        if len(name) + modulus_size + 25 > 0xFFFF:
            raise ValueError("Login payload exceeds the native length field")

        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)

        async def login():
            writer.write(b"\x0e")
            await writer.drain()
            status = (await reader.readexactly(1))[0]
            if status != 0:
                raise LoginRejected(status)
            session_id = await reader.readexactly(8)
            seeds = [secrets.randbits(32) for _ in range(4)]
            rsa_plain = b"\x01" + struct.pack(">4I", *seeds) + session_id + bytes(6) + secret + b"\0"
            ciphertext = pow(int.from_bytes(rsa_plain, "big"), PUBLIC_EXPONENT, modulus)
            rsa_block = ciphertext.to_bytes(modulus_size, "big")
            username_block = name + bytes(8 - len(name) % 8)
            payload = (
                struct.pack(">III3BH", CURRENT_REVISION, 1, 0, 0, 0, display, len(rsa_block))
                + rsa_block
                + _xtea_encrypt(username_block, seeds)
            )
            writer.write(struct.pack(">BH", 16, len(payload)) + payload)
            await writer.drain()
            status = (await reader.readexactly(1))[0]
            if status != 2:
                raise LoginRejected(status)
            # Python_RS sends a vestigial length byte, followed by 34 actual bytes.
            response = await reader.readexactly(35)
            player_index = U16.unpack_from(response, 8)[0]
            if not 0 < player_index < PROTOCOL_CAPACITY:
                raise ConnectionError("Invalid local player index")
            return cls(reader, writer, seeds, player_index, staff_mod_level=response[6])

        try:
            return await asyncio.wait_for(login(), timeout)
        except BaseException:
            writer.close()
            raise

    async def receive(self):
        """Read one native server packet, including smart ISAAC opcodes."""
        opcode = ((await self._reader.readexactly(1))[0] - self._inbound.next_int()) & 0xFF
        if opcode >= 128:
            low = ((await self._reader.readexactly(1))[0] - self._inbound.next_int()) & 0xFF
            opcode = ((opcode - 128) << 8) | low
        size = self._sizes.get(opcode)
        if size is None:
            raise ConnectionError(f"Unknown revision-243 server opcode {opcode}")
        if size == VAR_BYTE:
            size = (await self._reader.readexactly(1))[0]
        elif size == VAR_SHORT:
            size = U16.unpack(await self._reader.readexactly(2))[0]
        return opcode, await self._reader.readexactly(size)

    async def initial_position(self):
        """Consume the first post-login packet and read its absolute GPI position."""
        opcode, payload = await self.receive()
        position, self.npc_build_base = decode_login(opcode, payload)
        return position

    async def client_cheat(self, command):
        payload = JagBuf()
        payload.pjstr(command)
        payload.p1(0)  # Executed command, not an autocomplete request.
        self._writer.write(self._outbound.send_raw(ClientProt.CLIENT_CHEAT, payload.to_bytes()))
        await self._writer.drain()

    async def set_chat_filter_settings(self, public, private, trade):
        payload = bytes((public, private, trade))
        self._writer.write(self._outbound.send_raw(ClientProt.SET_CHATFILTERSETTINGS, payload))
        await self._writer.drain()

    async def message_public(self, chat_type, colour, effect, pattern, encoded_text):
        payload = bytes((chat_type, colour, effect, *pattern)) + encoded_text
        self._writer.write(self._outbound.send_raw(ClientProt.MESSAGE_PUBLIC, payload))
        await self._writer.drain()

    async def clickworldmap(self, coordinate):
        payload = JagBuf()
        payload.p4_alt3(coordinate)
        self._writer.write(self._outbound.send_raw(ClientProt.CLICKWORLDMAP, payload.to_bytes()))
        await self._writer.drain()

    async def move_gameclick(self, x, z, *, ctrl=False):
        if not (0 <= x < 16384 and 0 <= z < 16384):
            raise ValueError("Movement target is outside the native coordinate range")
        packet, payload = encode_game_click(MoveGameClick(x, z, int(ctrl)))
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def move_minimapclick(self, x, z, keys, dx, dy, yaw, fine_x, fine_y):
        packet, payload = encode_minimap_click(MoveMinimapClick(x, z, keys), dx, dy, yaw, fine_x, fine_y)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def set_heading(self, heading):
        payload = JagBuf(capacity=1)
        payload.p1_alt3(heading)
        self._writer.write(self._outbound.send_raw(ClientProt.SET_HEADING, payload.to_bytes()))
        await self._writer.drain()

    async def opworldentity(self, op, index):
        packet, payload = encode_world_entity_option(op, index)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opobj(self, op, obj_id, x, z, *, ctrl=False):
        packet, payload = client_encoders.opobj(op, obj_id, x, z, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def examine_obj(self, obj_id, x, z):
        packet, payload = client_encoders.examine_obj(obj_id, x, z)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opobjt(self, uid, slot, item_id, obj_id, x, z, *, ctrl=False):
        packet, payload = client_encoders.opobjt(uid, slot, item_id, obj_id, x, z, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opplayer(self, op, index, *, ctrl=False):
        packet, payload = client_encoders.opplayer(op, index, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opplayert(self, uid, slot, item_id, index, *, ctrl=False):
        packet, payload = client_encoders.opplayert(uid, slot, item_id, index, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opnpc(self, op, index, *, ctrl=False):
        packet, payload = client_encoders.opnpc(op, index, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def examine_npc(self, type_id):
        packet, payload = client_encoders.examine_npc(type_id)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def opnpct(self, uid, slot, item_id, index, *, ctrl=False):
        packet, payload = client_encoders.opnpct(uid, slot, item_id, index, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def oploc(self, op, loc_id, x, z, *, ctrl=False):
        packet, payload = client_encoders.oploc(op, loc_id, x, z, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def examine_loc(self, loc_id):
        packet, payload = client_encoders.examine_loc(loc_id)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def oploct(self, uid, slot, item_id, loc_id, x, z, *, ctrl=False):
        packet, payload = client_encoders.oploct(uid, slot, item_id, loc_id, x, z, ctrl=ctrl)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def close_modal(self):
        packet, payload = client_encoders.close_modal()
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def resume_countdialog(self, amount):
        packet, payload = client_encoders.resume_countdialog(amount)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def resume_namedialog(self, name):
        packet, payload = client_encoders.resume_namedialog(name)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def resume_pause_button(self, uid, slot):
        packet, payload = client_encoders.resume_pause_button(uid, slot)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def if_script_trigger(self, uid, slot, crc, args):
        packet, payload = client_encoders.if_script_trigger(uid, slot, crc, args)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def if_buttonx(self, uid, op, slot=-1, item_id=-1):
        packet, payload = client_encoders.if_buttonx(uid, op, slot, item_id)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def if_subop(self, uid, op, slot, item_id, sub_op_id):
        packet, payload = client_encoders.if_subop(uid, op, slot, item_id, sub_op_id)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def if_buttond(self, uid, source_slot, target_slot, source_item, target_item, *, target_uid=None):
        packet, payload = client_encoders.if_buttond(uid, source_slot, target_slot, source_item, target_item,
                                                    target_uid=target_uid)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def if_buttont(self, uid, source_slot, target_slot, source_item, target_item):
        packet, payload = client_encoders.if_buttont(uid, source_slot, target_slot, source_item, target_item)
        self._writer.write(self._outbound.send_raw(packet, payload))
        await self._writer.drain()

    async def close(self):
        self._writer.close()
        await self._writer.wait_closed()
