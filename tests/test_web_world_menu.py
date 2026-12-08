"""Verify the browser bridge encodes world menu actions for revision 243."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from net.interaction_codecs_r243 import INTERACTION_PACKETS
from net.native_client_r243 import NativeClientR243
from net.protocol_defs_r243 import ClientProt


class WorldMenuWireTests(IsolatedAsyncioTestCase):
    async def test_scenery_options_preserve_slot_and_full_placed_id(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for slot in range(1, 6):
            with self.subTest(slot=slot):
                await NativeClientR243.oploc(client, slot, 70000, 3226, 3223, ctrl=True)
                opcode, payload = client._outbound.send_raw.call_args.args
                self.assertEqual(opcode, getattr(ClientProt, f"OPLOC{slot}_V3"))
                self.assertEqual(len(payload), opcode[1])
                name, decode = INTERACTION_PACKETS[opcode[0]]
                self.assertEqual(name, f"OPLOC{slot}_V3")
                self.assertEqual(decode(payload), {"x": 3226, "z": 3223, "id": 70000, "subop": 0, "ctrl": True})

    async def test_examine_uses_the_revision_243_type_id_packet(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.examine_loc(client, 70000)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.OPLOC6_V2)
        self.assertEqual(payload.hex(), "017011")
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload), {"type_id": 70000})

    async def test_npc_packets_distinguish_slot_index_from_examine_type(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for slot in range(1, 6):
            for ctrl in (False, True):
                with self.subTest(slot=slot, ctrl=ctrl):
                    await NativeClientR243.opnpc(client, slot, 0x1234, ctrl=ctrl)
                    opcode, payload = client._outbound.send_raw.call_args.args
                    self.assertEqual(opcode, getattr(ClientProt, f"OPNPC{slot}_V2"))
                    self.assertEqual(len(payload), opcode[1])
                    self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload),
                                     {"index": 0x1234, "subop": 0, "ctrl": ctrl})
        await NativeClientR243.examine_npc(client, 3106)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.OPNPC6)
        self.assertEqual(payload.hex(), "a20c")
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload), {"type_id": 3106})
        await NativeClientR243.opnpct(client, 149 << 16, 7, 946, 0x1234, ctrl=True)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.OPNPCT)
        self.assertEqual(len(payload), opcode[1])
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload),
                         {"index": 0x1234, "sub": 7, "obj": 946, "component": 149 << 16, "ctrl": True})
