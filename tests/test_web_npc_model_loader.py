import struct
import unittest
from unittest.mock import patch

from engine.game.npc_type_decoder import NpcTypeData, decode_npc
from net.browser_server import CacheScenes
from web.rs.config.npctype.NpcModelLoader import get_model_data


class NpcModelTests(unittest.TestCase):
    def test_model_lists_replace_earlier_lists_and_preserve_signed_absent_parts(self):
        raw = (bytes([1, 1, 0, 42, 60, 1, 0, 43, 61, 2]) + struct.pack(">ii", 80000, -1)
               + bytes([62, 1]) + struct.pack(">i", 90000) + bytes([0]))
        form = decode_npc(2, raw)
        self.assertEqual(form.models, [80000, -1])
        self.assertEqual(form.head_models, [90000])
        scenes = CacheScenes.__new__(CacheScenes)
        scenes.npc_types = {1: NpcTypeData(1, multi_npc=[2]), 2: form}
        self.assertIsNone(scenes._npc_definition(2, 1))
        with patch("web.rs.config.npctype.NpcModelLoader.load_mesh") as load:
            self.assertIsNone(get_model_data(None, form))
            load.assert_not_called()

    def test_ordered_substitutions_and_shared_bind_vertices(self):
        npc = NpcTypeData(20, models=[1, 2], recol_s=[12, 12, 13], recol_d=[13, 20, 14],
                          retex_s=[2, 5], retex_d=[5, 9])

        def part(_, model_id, *, include_skins):
            return {"vertices": [0, 0, 0, model_id, 1, 2, 4, 5, 6],
                    "faces": [0, 1, 2, 12], "materials": {0: [2, 0, 1, 2]},
                    "skins": [model_id] * 3, "priority": model_id}

        with patch("web.rs.config.npctype.NpcModelLoader.load_mesh", side_effect=part):
            base = get_model_data(None, npc, include_skins=True)
        self.assertEqual(base["faces"], [0, 1, 2, 14, 0, 3, 2, 14])
        self.assertEqual(base["skins"], [1, 1, 1, 2])
        self.assertEqual(base["materials"], {0: [9, 0, 1, 2], 1: [9, 0, 3, 2]})
        self.assertEqual(base["faceRenderLayers"], {0: 1, 1: 2})
        with patch("web.rs.config.npctype.NpcModelLoader.load_mesh",
                   side_effect=[part(None, 1, include_skins=True), ValueError("missing model")]):
            with self.assertRaisesRegex(ValueError, "missing model"):
                get_model_data(None, npc)

    def test_nested_morph_asset_uses_root_sequences_and_rejects_unrelated_type(self):
        parent = NpcTypeData(1, walk_anim=100, multi_npc=[2])
        intermediate = NpcTypeData(2, multi_npc=[1], multi_npc_default=3)
        leaf = NpcTypeData(3, models=[88])
        scenes = CacheScenes.__new__(CacheScenes)
        scenes.npc_types = {1: parent, 2: intermediate, 3: leaf, 4: NpcTypeData(4, models=[89])}
        self.assertEqual(scenes._npc_render_types(3, 1), (leaf, parent))
        self.assertEqual(scenes._npc_render_types(4, 1), (None, None))
