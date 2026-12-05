import struct
import unittest

from web.cache_mesh import decode_mesh


def triangle_with_alpha(transparency):
    flags = bytes([0, 1, 4])
    face = bytes([1, transparency, 64, 65, 65])
    color = struct.pack(">H", 5400)
    coordinates = bytes([65, 65])
    footer = struct.pack(">HH8B6H", 3, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 3, 0, 0)
    return flags + face + color + coordinates + footer + b"\xff\xfd"


class ModelAlphaTests(unittest.TestCase):
    def test_signed_minus_two_is_flat_and_translucent(self):
        mesh = decode_mesh(triangle_with_alpha(254))
        self.assertEqual(mesh["flatFaces"], {0: True})
        self.assertEqual(mesh["faceOpacities"], {0: 2})

    def test_signed_minus_one_hides_the_face(self):
        mesh = decode_mesh(triangle_with_alpha(255))
        self.assertEqual(mesh["hiddenFaces"], {0: True})
        self.assertNotIn("faceOpacities", mesh)
