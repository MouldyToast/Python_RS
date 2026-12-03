"""Read local cache texture sprites as normalized RGBA layers.

Indexed sprite layout follows the BSD-licensed xrsps SpriteLoader.
See LICENSE-cache-model-reader for its copyright and license.
"""

import base64
import struct

TEXTURE_SIZE = 128
SCROLL_DIRECTIONS = ((0, 0), (0, -1), (-1, 0), (0, 1), (1, 0))


def texture_scroll(definition):
    direction, speed = definition[5:7]
    if direction >= len(SCROLL_DIRECTIONS):
        return (0, 0)
    u, v = SCROLL_DIRECTIONS[direction]
    return (u * speed, v * speed)


def sprite_rgba(data, opaque):
    count = struct.unpack_from(">H", data, len(data) - 2)[0]
    metadata = len(data) - 7 - count * 8
    if not count or metadata < 1:
        raise ValueError("Invalid sprite metadata")
    width, height, palette_entries = struct.unpack_from(">HHB", data, metadata)
    if not (0 < width <= TEXTURE_SIZE and 0 < height <= TEXTURE_SIZE):
        raise ValueError(f"Unsupported texture sprite dimensions {width}×{height}")
    x, y, sub_width, sub_height = (
        struct.unpack_from(">H", data, metadata + 5 + field * count * 2)[0]
        for field in range(4)
    )
    if x + sub_width > width or y + sub_height > height:
        raise ValueError("Texture sprite exceeds its canvas")
    palette_start = metadata - palette_entries * 3
    palette = [b"\0\0\0"] + [
        data[i:i + 3] for i in range(palette_start, metadata, 3)
    ]
    flags = data[0]
    if flags & ~3:
        raise ValueError(f"Unknown sprite encoding {flags}")
    pixel_count = sub_width * sub_height
    if palette_start < 1 + pixel_count * (2 if flags & 2 else 1):
        raise ValueError("Truncated texture sprite")
    normalized = bytearray(width * height * 4)
    for row in range(sub_height):
        for col in range(sub_width):
            index = col * sub_height + row if flags & 1 else row * sub_width + col
            color = data[1 + index]
            alpha = data[1 + pixel_count + index] if flags & 2 else 255 if opaque or color else 0
            offset = ((y + row) * width + x + col) * 4
            normalized[offset:offset + 4] = palette[color] + bytes([alpha])

    if width == height == TEXTURE_SIZE:
        return bytes(normalized)
    rgba = bytearray()
    for row in range(TEXTURE_SIZE):
        for col in range(TEXTURE_SIZE):
            offset = (row * height // TEXTURE_SIZE * width + col * width // TEXTURE_SIZE) * 4
            rgba.extend(normalized[offset:offset + 4])
    return bytes(rgba)


def texture_layer(definition, sprite_data):
    if len(definition) != 7:
        raise ValueError("Expected a revision-243 texture definition")
    return base64.b64encode(sprite_rgba(sprite_data, bool(definition[4]))).decode("ascii")
