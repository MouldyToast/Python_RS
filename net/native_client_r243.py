"""Native revision-243 TCP session used by the browser gateway's upstream side."""

import asyncio
import secrets
import struct

from config import CURRENT_REVISION
from net.crypto import PUBLIC_EXPONENT, IsaacRandom, XTEA_DELTA, XTEA_MASK, XTEA_ROUNDS
from net.packet_framing import JagBuf, PacketWriter, PROTOCOL_CAPACITY, VAR_BYTE, VAR_SHORT
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from net.protocol_defs_r243 import ClientProt, ServerProt


LOGIN_GPI_SIZE = (30 + (PROTOCOL_CAPACITY - 2) * 18 + 7) // 8


def npc_build_base(payload, *, instanced=False):
    """Southwest tile of the revision-243 rebuild, in its active world."""
    if instanced:
        x_hi, x_lo, z_hi, z_lo = payload[1:5]
        zone_z = z_hi << 8 | z_lo
    else:
        x_hi, x_lo, z_lo, z_hi = payload[-4:]
        zone_z = z_hi << 8 | ((z_lo - 128) & 255)
    zone_x = x_hi << 8 | ((x_lo - 128) & 255)
    return (zone_x - 6) << 3, (zone_z - 6) << 3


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
    async def connect(cls, host, port, modulus, username, password, *, timeout=10):
        name = username.encode("latin-1")
        secret = password.encode("latin-1")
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
                struct.pack(">III3BH", CURRENT_REVISION, 1, 0, 0, 0, 0, len(rsa_block))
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
            player_index = int.from_bytes(response[8:10], "big")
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
            size = int.from_bytes(await self._reader.readexactly(2), "big")
        return opcode, await self._reader.readexactly(size)

    async def initial_position(self):
        """Consume the first post-login packet and read its absolute GPI position."""
        opcode, payload = await self.receive()
        if opcode != ServerProt.REBUILD_NORMAL_V2[0] or len(payload) != LOGIN_GPI_SIZE + 6:
            raise ConnectionError("Expected REBUILD_NORMAL_V2 after login")
        self.npc_build_base = npc_build_base(payload)
        packed = int.from_bytes(payload[:4], "big") >> 2
        return (packed >> 14) & 0x3FFF, packed & 0x3FFF, packed >> 28

    async def client_cheat(self, command):
        payload = JagBuf()
        payload.pjstr(command)
        payload.p1(0)  # Executed command, not an autocomplete request.
        self._writer.write(self._outbound.send_raw(ClientProt.CLIENT_CHEAT, payload.to_bytes()))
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

    async def opobj3_v2(self, obj_id, x, z):
        await self.opobj(3, obj_id, x, z)

    async def opobj(self, op, obj_id, x, z, *, ctrl=False):
        payload = JagBuf()
        modifier = int(ctrl)
        packet = getattr(ClientProt, f"OPOBJ{op}_V2")
        if op == 1:
            payload.p2_alt2(x)
            payload.p1_alt1(0)
            payload.p2(z)
            payload.p1_alt3(modifier)
            payload.p2(obj_id)
        elif op == 2:
            payload.p2_alt3(x)
            payload.p1_alt1(modifier)
            payload.p2(z)
            payload.p2_alt2(obj_id)
            payload.p1_alt2(0)
        elif op == 3:
            payload.p2_alt2(x)
            payload.p1(modifier)
            payload.p2(obj_id)
            payload.p1(0)
            payload.p2_alt1(z)
        elif op == 4:
            payload.p1_alt1(modifier)
            payload.p2_alt3(x)
            payload.p1_alt1(0)
            payload.p2_alt1(obj_id)
            payload.p2_alt2(z)
        elif op == 5:
            payload.p1_alt1(0)
            payload.p1(modifier)
            payload.p2(x)
            payload.p2(obj_id)
            payload.p2(z)
        self._writer.write(self._outbound.send_raw(packet, payload.to_bytes()))
        await self._writer.drain()

    async def examine_obj(self, obj_id, x, z):
        payload = JagBuf()
        payload.p2_alt3(x)
        payload.p2_alt3(z)
        payload.p2_alt1(obj_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPOBJ6, payload.to_bytes()))
        await self._writer.drain()

    async def opobjt(self, uid, slot, item_id, obj_id, x, z, *, ctrl=False):
        payload = JagBuf()
        payload.p2_alt2(z)
        payload.p2_alt3(item_id)
        payload.p2_alt3(x)
        payload.p1_alt3(int(ctrl))
        payload.p2(slot)
        payload.p4(uid)
        payload.p2_alt3(obj_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPOBJT, payload.to_bytes()))
        await self._writer.drain()

    async def opplayer(self, op, index, *, ctrl=False):
        from net.interaction_codecs_r243 import OPPLAYER_FIELDS

        payload = JagBuf()
        for field in OPPLAYER_FIELDS[op - 1]:
            getattr(payload, "p" + field[1:])(int(ctrl) if field.startswith("g1") else index)
        self._writer.write(self._outbound.send_raw(getattr(ClientProt, f"OPPLAYER{op}"), payload.to_bytes()))
        await self._writer.drain()

    async def opplayert(self, uid, slot, item_id, index, *, ctrl=False):
        payload = JagBuf()
        payload.p2(slot)
        payload.p4(uid)
        payload.p2_alt1(index)
        payload.p2_alt3(item_id)
        payload.p1_alt3(int(ctrl))
        self._writer.write(self._outbound.send_raw(ClientProt.OPPLAYERT, payload.to_bytes()))
        await self._writer.drain()

    async def opnpc(self, op, index, *, ctrl=False):
        payload = JagBuf()
        modifier = int(ctrl)
        if op == 1:
            packet = ClientProt.OPNPC1_V2
            payload.p1_alt3(modifier)
            payload.p2_alt3(index)
            payload.p1_alt1(0)
        elif op == 2:
            packet = ClientProt.OPNPC2_V2
            payload.p1_alt1(0)
            payload.p2_alt1(index)
            payload.p1_alt2(modifier)
        elif op == 3:
            packet = ClientProt.OPNPC3_V2
            payload.p1_alt1(modifier)
            payload.p1_alt3(0)
            payload.p2_alt3(index)
        elif op == 4:
            packet = ClientProt.OPNPC4_V2
            payload.p1_alt2(0)
            payload.p1(modifier)
            payload.p2_alt3(index)
        elif op == 5:
            packet = ClientProt.OPNPC5_V2
            payload.p1_alt2(0)
            payload.p2_alt3(index)
            payload.p1_alt2(modifier)
        else:
            raise ValueError("NPC option must be between 1 and 5")
        self._writer.write(self._outbound.send_raw(packet, payload.to_bytes()))
        await self._writer.drain()

    async def examine_npc(self, type_id):
        payload = JagBuf()
        payload.p2_alt3(type_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPNPC6, payload.to_bytes()))
        await self._writer.drain()

    async def opnpct(self, uid, slot, item_id, index, *, ctrl=False):
        payload = JagBuf()
        payload.p2_alt1(index)
        payload.p2_alt1(slot)
        payload.p1_alt3(int(ctrl))
        payload.p4(uid)
        payload.p2(item_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPNPCT, payload.to_bytes()))
        await self._writer.drain()

    async def oploc(self, op, loc_id, x, z, *, ctrl=False):
        # The V3 packets carry the full revision-243 loc ID.
        payload = JagBuf()
        modifier = int(ctrl)
        if op == 1:
            packet = ClientProt.OPLOC1_V3
            payload.p1_alt3(0)
            payload.p2(x)
            payload.p3(loc_id)
            payload.p1(modifier)
            payload.p2_alt3(z)
        elif op == 2:
            packet = ClientProt.OPLOC2_V3
            payload.p2_alt2(z)
            payload.p3(loc_id)
            payload.p2_alt1(x)
            payload.p1_alt1(0)
            payload.p1_alt3(modifier)
        elif op == 3:
            packet = ClientProt.OPLOC3_V3
            payload.p1_alt2(0)
            payload.p2_alt3(x)
            payload.p2(z)
            payload.p1(modifier)
            payload.p3_alt3(loc_id)
        elif op == 4:
            packet = ClientProt.OPLOC4_V3
            payload.p3_alt3(loc_id)
            payload.p2(x)
            payload.p1_alt2(modifier)
            payload.p2_alt3(z)
            payload.p1_alt1(0)
        elif op == 5:
            packet = ClientProt.OPLOC5_V3
            payload.p2_alt1(x)
            payload.p1_alt2(modifier)
            payload.p3_alt3(loc_id)
            payload.p1_alt3(0)
            payload.p2_alt2(z)
        else:
            raise ValueError("Scenery option must be between 1 and 5")
        self._writer.write(self._outbound.send_raw(packet, payload.to_bytes()))
        await self._writer.drain()

    async def examine_loc(self, loc_id):
        payload = JagBuf()
        payload.p3_alt2(loc_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPLOC6_V2, payload.to_bytes()))
        await self._writer.drain()

    async def oploct_v2(self, uid, slot, item_id, loc_id, x, z, *, ctrl=False):
        payload = JagBuf()
        payload.p2_alt1(z)
        payload.p4_alt1(uid)
        payload.p2(item_id)
        payload.p1_alt2(int(ctrl))
        payload.p2_alt3(slot)
        payload.p2_alt1(x)
        payload.p3_alt2(loc_id)
        self._writer.write(self._outbound.send_raw(ClientProt.OPLOCT_V2, payload.to_bytes()))
        await self._writer.drain()

    async def close_modal(self):
        self._writer.write(self._outbound.send_raw(ClientProt.CLOSE_MODAL, b""))
        await self._writer.drain()

    async def if_buttonx(self, uid, op, slot=-1, item_id=-1):
        payload = struct.pack(">IHHB", uid, slot & 0xFFFF, item_id & 0xFFFF, op)
        self._writer.write(self._outbound.send_raw(ClientProt.IF_BUTTONX, payload))
        await self._writer.drain()

    async def if_subop(self, uid, op, slot, item_id, sub_op_id):
        payload = struct.pack(">IHHBB", uid, slot, item_id, op, sub_op_id - 1)
        self._writer.write(self._outbound.send_raw(ClientProt.IF_SUBOP, payload))
        await self._writer.drain()

    async def if_buttond(self, uid, source_slot, target_slot, source_item, target_item):
        payload = JagBuf()
        payload.p4_alt3(uid)
        payload.p2_alt2(target_slot)
        payload.p4_alt1(uid)
        payload.p2_alt1(target_item)
        payload.p2_alt2(source_slot)
        payload.p2_alt3(source_item)
        self._writer.write(self._outbound.send_raw(ClientProt.IF_BUTTOND, payload.to_bytes()))
        await self._writer.drain()

    async def if_buttont(self, uid, source_slot, target_slot, source_item, target_item):
        payload = JagBuf()
        payload.p2_alt3(target_slot)
        payload.p4_alt1(uid)
        payload.p2_alt1(source_slot)
        payload.p4(uid)
        payload.p2(target_item)
        payload.p2(source_item)
        self._writer.write(self._outbound.send_raw(ClientProt.IF_BUTTONT, payload.to_bytes()))
        await self._writer.drain()

    async def close(self):
        self._writer.close()
        await self._writer.wait_closed()
