import unittest
from unittest.mock import patch

from net.player_info import PlayerInfoState
from web.export_scene import default_avatar


class PlayerRenderLayerTests(unittest.TestCase):
    def test_player_kit_layers_and_torso_priorities(self):
        kits = {kit: [part] for part, kit in enumerate(PlayerInfoState.DEFAULT_IDENTKIT)}
        kits[PlayerInfoState.DEFAULT_IDENTKIT[2]] = [2, 7]

        def mesh(_cache, model, *, include_skins):
            priorities = {1: 2, 2: 4} if model == 2 else {0: 3} if model == 7 else {}
            return {"faces": [0] * 12, "facePriorities": priorities}

        with (patch("web.export_scene.read_group", return_value=kits),
              patch("web.export_scene.identity_kit_models", side_effect=lambda ids: ids),
              patch("web.export_scene.load_mesh", side_effect=mesh)):
            layers = default_avatar(None, None)

        self.assertEqual([mesh["renderLayer"] for mesh in layers], [7, 7, 0, 0, 7, 7, 0, 0])
        self.assertEqual(layers[2]["faceRenderLayers"], {1: 1, 2: 3})
        self.assertEqual(layers[3]["faceRenderLayers"], {0: 2})
