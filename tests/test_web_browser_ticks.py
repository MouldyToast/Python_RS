import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from net.browser_server import relay_ticks
from net.protocol_defs_r243 import ServerProt


class BrowserTickTests(unittest.IsolatedAsyncioTestCase):
    async def test_bootstrap_omits_npcs_but_regular_empty_snapshot_is_published(self):
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.SERVER_TICK_END[0], b""),
            (ServerProt.LOGOUT[0], b""),
        ]))
        session = SimpleNamespace(
            cur_x=3222, cur_z=3218, cur_level=0, player_index=1, invs={},
            player_info_state=SimpleNamespace(_high_res_set={1}),
            npc_info_state=SimpleNamespace(high_res=[]),
        )
        game = SimpleNamespace(ground_objs=SimpleNamespace(_by_uid={}))

        await relay_ticks(socket, native, session, game)

        bootstrap, regular = (json.loads(call.args[0]) for call in socket.send.await_args_list)
        self.assertNotIn("npcs", bootstrap)
        self.assertEqual(regular["npcs"], [])
