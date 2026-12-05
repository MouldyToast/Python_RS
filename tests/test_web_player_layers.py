import struct
import unittest
from unittest.mock import patch

from net.player_info import PlayerInfoState
from web.export_scene import default_avatar


class PlayerRenderLayerTests(unittest.TestCase):
    def test_native_appearance_and_browser_snapshot_share_the_design(self):
        from types import SimpleNamespace
        from net.browser_server import browser_player_position

        info = PlayerInfoState(1)
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0)
        self.assertNotIn("design", browser_player_position(session, 0))
        kits = (45, -1, 56, 61, 67, 70, 79)
        colors = (1, 2, 3, 4, 5)
        info.needs_appearance = False
        info.set_design(1, kits, colors)
        self.assertTrue(info.needs_appearance)
        appearance = info._build_appearance()
        expected_slots = b"".join(struct.pack(">H", kits[part] + 256)
                                  if part >= 0 and kits[part] >= 0 else b"\x00"
                                  for part in info.IDENTKIT_SLOT_LIST)
        self.assertTrue(appearance.startswith(b"\x01\xff\xff" + expected_slots * 2 + bytes(colors)))
        self.assertEqual(browser_player_position(session, 0)["design"],
                         "1~45,-1,56,61,67,70,79~1,2,3,4,5")

    def test_iron_platebody_uses_ordered_cache_recolors(self):
        from web.player_model import recolor_mesh

        mesh = {"faces": [0, 1, 2, 24, 0, 1, 2, 61, 0, 1, 2, 41]}
        recolor_mesh(mesh, {24: 61, 61: 33, 41: 24})
        self.assertEqual(mesh["faces"][3::4], [33, 33, 24])

    def test_player_kit_layers_and_torso_priorities(self):
        kits = {kit: struct.pack(">BBHB", 2, 1, part, 0)
                for part, kit in enumerate(PlayerInfoState.DEFAULT_IDENTKIT)}
        kits[PlayerInfoState.DEFAULT_IDENTKIT[2]] = struct.pack(">BBHHB", 2, 2, 2, 7, 0)

        def mesh(_cache, model, *, include_skins):
            priorities = {1: 2, 2: 4} if model == 2 else {0: 3} if model == 7 else {}
            return {"faces": [0] * 12, "facePriorities": priorities}

        with (patch("web.export_scene.read_group", return_value=kits),
              patch("web.export_scene.load_mesh", side_effect=mesh)):
            layers = default_avatar(None, None)

        self.assertEqual([mesh["renderLayer"] for mesh in layers], [7, 7, 0, 0, 7, 7, 0, 0])
        self.assertEqual(layers[2]["faceRenderLayers"], {1: 1, 2: 3})
        self.assertEqual(layers[3]["faceRenderLayers"], {0: 2})

    def test_worn_models_follow_coverage_transform_and_layers(self):
        from engine.game.obj_type_decoder import decode_obj
        from web.player_model import compose_player_model, merge_player_meshes

        kits = {part: struct.pack(">BBHB", 2, 1, part, 0) for part in range(7)}
        body = decode_obj(100, bytes([13, 4, 14, 6, 45]) + struct.pack(">IB", 100, 0)
                          + bytes([125, 255, 2, 3, 110, 0, 64, 40, 1, 0, 32, 0, 64,
                                   41, 1, 0, 3, 0, 4, 0]))
        cape = decode_obj(101, bytes([13, 1, 45]) + struct.pack(">IB", 101, 0) + bytes([0]))
        neck = decode_obj(102, bytes([13, 2, 45]) + struct.pack(">IB", 102, 0) + bytes([0]))
        loaded = []

        def load(_cache, model, *, include_skins):
            loaded.append(model)
            return {"vertices": [-3, 0, 0, 0, 2, 0, 0, 0, 2],
                    "faces": [0, 1, 2, 32] * 4, "materials": {0: [3, 0, 1, 2]},
                    "skins": [2, 4, 5],
                    "facePriorities": {1: 5, 2: 6, 3: 7} if model == 101 else {}}

        parts = compose_player_model(None, kits, range(7), [(2, neck), (4, body), (1, cape)],
                                     load, include_skins=True)
        self.assertEqual(loaded, [0, 1, 4, 5, 6, 101, 100, 102])
        self.assertEqual([m["renderLayer"] for m in parts[-3:]], [0, 0, 5])
        self.assertEqual(parts[-3]["faceRenderLayers"], {1: 4, 2: 6, 3: 7})
        self.assertEqual(parts[-2]["vertices"][:3], [-2, 2, 3])
        self.assertEqual(parts[-2]["faces"][3], 64)
        self.assertEqual(parts[-2]["materials"][0], [4, 0, 1, 2])
        merged = merge_player_meshes(parts, include_skins=True)
        self.assertLess(len(merged["vertices"]), sum(len(m["vertices"]) for m in parts))
        self.assertEqual(merged["skins"][:3], [2, 4, 5])
        self.assertEqual(merged["faceRenderLayers"][21], 4)
        self.assertEqual(merged["faceRenderLayers"][31], 5)
