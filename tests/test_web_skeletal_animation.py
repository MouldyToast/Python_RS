import base64
import gzip
import json
from types import SimpleNamespace
import struct
import unittest
from unittest.mock import patch

from web.cache_animation import bake_animations
from web.cache_skeletal import SkeletalPose, scenery_bind_mesh, skin_mesh
from web.player_animation import player_sequence, player_skeletal_sequence


def matrix(x=0):
    return struct.pack(">19f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, 0, 0, 1, 0, 0, 0)


def curve(kind, bone, channel, values):
    return (struct.pack(">BBBH4B", kind, bone + 64, channel, len(values), 0, 0, 0, 0) +
            b"".join(struct.pack(">h5f", tick, value, 1, 0, 1, 0)
                     for tick, value in enumerate(values)))


class SkeletalAnimationTests(unittest.TestCase):
    def setUp(self):
        self.base = (bytes([1, 5, 1, 0]) + struct.pack(">HBh", 2, 1, -1) + matrix() +
                     struct.pack(">h", 0) + matrix(10))
        self.track = (struct.pack(">BHHHBH", 1, 9, 0, 2, 0, 3) +
                      curve(1, 0, 4, [0, 6]) + curve(1, 1, 4, [10, 14]) +
                      curve(4, 0, 16, [0, 0.5]))
        self.mesh = {
            "vertices": [10, 0, 0, 10, 0, 0], "skins": [], "faces": [0, 1, 0, 0],
            "boneWeights": [[(1, 255)], [(0, 127), (1, 128)]], "faceSkins": [0],
        }

    def test_parent_and_child_skinning_use_inverse_bind_matrices(self):
        pose = SkeletalPose.read(self.track, self.base, 4, 2)
        self.assertEqual(skin_mesh(self.mesh, pose.matrices(0)), self.mesh["vertices"])
        moved = skin_mesh(self.mesh, pose.matrices(1))
        self.assertAlmostEqual(moved[0], 20)
        self.assertAlmostEqual(moved[3], 16 + 4 * 128 / 255)

    def test_baker_uses_skeletal_track_before_legacy_frames(self):
        sequence = (struct.pack(">B4HBHB", 1, 1, 8, 0, 31, 2, 2, 13) +
                    struct.pack(">iBHHB", (7 << 16) | 3, 15, 4, 6, 0))
        archives = SimpleNamespace(sequences={1: sequence}, skeletal_index=None, base_index=None)
        groups = {(22, 7): {3: self.track}, (1, 9): {0: self.base}}
        with patch("web.cache_animation.read_group", side_effect=lambda _, a, _index, g: groups[a, g]):
            track = bake_animations(None, [self.mesh], [("idle", 1)], archives=archives,
                                    animate_faces=True, compact=True)["idle"]
        self.assertEqual(track["poseEncoding"], "f32le")
        self.assertEqual(track["durations"], [20, 20])
        self.assertEqual(track["poseIndices"], [0, 1])
        self.assertTrue(track["looping"])
        self.assertEqual(track["faceOpacities"], [[{}], [{0: 129}]])
        self.assertEqual(struct.unpack_from("<f", base64.b64decode(track["poses"][1][0]))[0], 20)

    def test_sequence_movement_priorities_use_explicit_opcodes_then_mask_defaults(self):
        for flags, expected in [(bytes([3, 1, 0]), (2, 2)),
                                (bytes([17, 1, 0, 9, 1, 10, 0]), (1, 0))]:
            sequence = flags + struct.pack(">BiBHHB", 13, 7, 15, 0, 3, 0)
            archives = SimpleNamespace(sequences={1: sequence})
            result = json.loads(gzip.decompress(player_sequence(archives, 1)))
            self.assertEqual((result["precedenceAnimating"], result["priority"]), expected)

    def test_player_transport_publishes_curve_keys_and_bind_pose(self):
        skeletal_id = (7 << 16) | 3
        sequence = struct.pack(">BiBHHB", 13, skeletal_id, 15, 4, 6, 0)
        archives = SimpleNamespace(sequences={1: sequence}, base_index=None,
                                   skeletal_index=SimpleNamespace(group_file_ids={7: [3]}))
        self.assertEqual(json.loads(gzip.decompress(player_sequence(archives, 1))), {
            "skeletalId": skeletal_id, "skeletalDuration": 2, "frameStep": 0, "maxLoops": None, "looping": False,
            "precedenceAnimating": 0, "priority": 0,
        })

        groups = {(22, 7): {3: self.track}, (1, 9): {0: self.base}}
        with patch("web.player_animation.read_group", side_effect=lambda _, a, _index, g: groups[a, g]):
            data = json.loads(gzip.decompress(player_skeletal_sequence(None, archives, skeletal_id)))
            self.assertIsNone(player_skeletal_sequence(None, archives, 7 << 16))
        self.assertEqual(data["parents"], [-1, 0])
        self.assertEqual(data["inverseBind"][1][9], -10)
        self.assertEqual(data["boneCurves"]["1"]["3"][1][1], [1, 14, 1, 0, 1, 0])
        self.assertEqual(data["alphaCurves"][0], [[0], [False, [[0, 0, 1, 0, 1, 0], [1, 0.5, 1, 0, 1, 0]]]])

    def test_scenery_transform_applies_scale_and_offset_before_skinning(self):
        loc = {"resize": [64, 128, 256], "offset": [7, 3, -5], "mirror": False}
        mesh = {"vertices": [10, -2, 20], "boneWeights": [[(1, 255)]]}
        # Yaw one transforms (10,20) to (20,-10). Authored scale and offset
        # produce (17,-25), which is then rotated back to (25,17) for skinning.
        prepared = scenery_bind_mesh(mesh, loc, 10, 1)
        self.assertEqual(prepared["vertices"], [25, 1, 17])
        pose = SkeletalPose.read(self.track, self.base, 4, 2)
        self.assertEqual(skin_mesh(prepared, pose.matrices(1), snap=True), [35, 1, 17])
        self.assertEqual(mesh["vertices"], [10, -2, 20])
