import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from engine.game.npc_type_decoder import NpcTypeData
from net.browser_server import CacheScenes, relay_ticks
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

    async def test_npc_morph_changes_with_observer_state(self):
        socket = SimpleNamespace(send=AsyncMock())
        values = iter([0, 1, 2])
        session = SimpleNamespace(
            cur_x=3222, cur_z=3218, cur_level=0, player_index=1, invs={},
            player_info_state=SimpleNamespace(_high_res_set={1}),
            npc_info_state=SimpleNamespace(high_res=[42]),
            varps=SimpleNamespace(get_varbit=lambda _: next(values)),
        )
        parent = NpcTypeData(1, ready_anim=10, multi_varbit=5, multi_varp=12,
                             multi_npc=[2, None], multi_npc_default=3)
        form = NpcTypeData(2, models=[8])
        fallback = NpcTypeData(3, models=[9], ready_anim=11)

        def world_npc(_):
            return SimpleNamespace(type_id=1, cur_x=3223, cur_z=3218, level=0,
                                   last_direction=0, no_face_target=True)

        game = SimpleNamespace(
            npc_world=SimpleNamespace(npc_types={1: parent, 2: form, 3: fallback}, get=world_npc),
            ground_objs=SimpleNamespace(_by_uid={}),
        )
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *[(ServerProt.SERVER_TICK_END[0], b"")] * 4,
            (ServerProt.LOGOUT[0], b""),
        ]))

        await relay_ticks(socket, native, session, game)

        _, selected, hidden, default = (json.loads(call.args[0]) for call in socket.send.await_args_list)
        self.assertEqual(selected["npcs"][0]["id"], 42)
        self.assertEqual(selected["npcs"][0]["type"], 2)
        self.assertEqual(selected["npcs"][0]["assetType"], "2-1")
        self.assertEqual(hidden["npcs"], [])
        self.assertEqual(default["npcs"][0]["type"], 3)
        self.assertNotIn("assetType", default["npcs"][0])

        scenes = CacheScenes.__new__(CacheScenes)
        scenes.npc_types = game.npc_world.npc_types
        self.assertEqual(scenes._npc_render_types(2, 1), (form, parent))
        self.assertEqual(scenes._npc_render_types(3), (fallback, fallback))
        self.assertEqual(scenes._npc_render_types(3, 1), (None, None))
