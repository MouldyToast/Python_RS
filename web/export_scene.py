"""Export deterministic browser terrain and static location records from cache 2777."""

import argparse
import base64
from colorsys import rgb_to_hls
from copy import copy
from functools import cached_property, lru_cache
from itertools import accumulate
import hashlib
import json
import logging
import math
from pathlib import Path
import re
import struct

from api.cache.cache_store import ArchiveIndex, CacheStore, decompress, split_group_files
from engine.map.map_loader import decode_locs
from web.cache_location import decode_location_model
from net.player_info import PlayerInfoState
from web.cache_mesh import decode_mesh

logger = logging.getLogger(__name__)

CACHE_ID = 2777
REVISION = 243
SCHEMA = 5
SQUARE_SIZE = 64
# Reference tables identify the configuration and map archives used by this exporter.
REFERENCE_HASHES = {
    2: "0b0bd6f8e941cfaf1f3edaec1e699d1ade4f0159851acff3fa599d2e2e34c836",
    5: "efa688004f7899f4c567200c889383347bc50b245b3f10ba5276cf8aa10171e1",
    7: "c58f5b6ebe42183d9ab605584536fe4694901d89485b51850258794d020e75eb",
    8: "9632dc99be0cde049687bcf6ee571b59ccf1695925adf5b23a88833aa0cb06f2",
    9: "2f67cfd882e5d3e45e2b18c3214bd5aae310cf41c93a5501251e7a1e56238086",
}


def noise(x, z):
    n = x + z * 57
    n = (n << 13) ^ n
    return ((n * (n * n * 15731 + 789221) + 1376312589) >> 19) & 255


@lru_cache(maxsize=8192)
def smooth_noise(x, z):
    corners = sum(noise(x + dx, z + dz) for dx in (-1, 1) for dz in (-1, 1))
    sides = noise(x - 1, z) + noise(x + 1, z) + noise(x, z - 1) + noise(x, z + 1)
    return corners // 16 + sides // 8 + noise(x, z) // 4


def interpolate(a, b, offset, scale):
    weight = (65536 - int(65536 * math.cos(math.pi * offset / scale))) >> 1
    return (a * (65536 - weight) >> 16) + (b * weight >> 16)


def sample_noise(x, z, scale):
    x, dx = divmod(x, scale)
    z, dz = divmod(z, scale)
    south = interpolate(smooth_noise(x, z), smooth_noise(x + 1, z), dx, scale)
    north = interpolate(smooth_noise(x, z + 1), smooth_noise(x + 1, z + 1), dx, scale)
    return interpolate(south, north, dz, scale)


def ground_height(x, z):
    x += 932731
    z += 556238
    height = sample_noise(x + 45365, z + 91923, 4) - 128
    height += (sample_noise(x + 10294, z + 37821, 2) - 128) >> 1
    height += (sample_noise(x, z, 1) - 128) >> 2
    return max(10, min(60, int(height * 0.3) + 35)) * 8


# Expanded offline exports and compatibility responses use the BSD-licensed
# xrsps indexed sprite layout (see LICENSE-cache-model-reader).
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


def read_group(cache, archive, index, group):
    raw = cache.read_group(archive, group)
    data = decompress(raw) if raw else None
    file_ids = index.group_file_ids.get(group)
    if data is None or not file_ids:
        raise ValueError(f"Cache archive {archive} group {group} is missing or unreadable")
    return split_group_files(data, file_ids)


def floor_material(data, *, overlay):
    """Read the scene color and texture ID from a rev243 floor definition."""
    primary = None
    texture = None
    pos = 0
    sizes = {2: 1, 3: 2, 5: 0, 8: 0, 9: 2, 10: 0, 11: 1,
             12: 0, 13: 3, 14: 1, 15: 2, 16: 1} if overlay else {2: 2, 3: 2, 4: 0, 5: 0}
    while (opcode := data[pos]) != 0:
        pos += 1
        if opcode == 1:
            primary = int.from_bytes(data[pos:pos + 3], "big")
            pos += 3
        elif opcode == 2 or (overlay and opcode == 3):
            size = 1 if overlay and opcode == 2 else 2
            texture = int.from_bytes(data[pos:pos + size], "big")
            pos += size
            if texture == 0xFFFF:
                texture = None
        elif overlay and opcode == 7:
            pos += 3  # alternate minimap color
        elif overlay and opcode == 6:
            pos = data.index(0, pos) + 1
        else:
            if opcode not in sizes:
                raise ValueError(f"Unknown floor opcode {opcode}")
            pos += sizes[opcode]
    return (None if primary == 0xFF00FF else primary), texture


def terrain_tiles(data, mx, mz):
    """Yield terrain fields in cache order for both scene and border reads."""
    pos = 0
    for _ in range(4 * SQUARE_SIZE * SQUARE_SIZE):
        underlay = overlay = shape = rotation = flags = 0
        while True:
            opcode = struct.unpack_from(">H", data, pos)[0]
            pos += 2
            if opcode in (0, 1):
                break
            if opcode <= 49:
                overlay = struct.unpack_from(">H", data, pos)[0] & 0x7FFF
                shape, rotation = divmod(opcode - 2, 4)
                pos += 2
            elif opcode <= 81:
                flags = opcode - 49
            else:
                underlay = opcode - 81
        height = None
        if opcode == 1:
            height = data[pos]
            pos += 1
        yield underlay, overlay, shape, rotation, height, flags
    if data[pos:] not in (b"", b"\0"):
        raise ValueError(f"Terrain for {mx},{mz} has {len(data) - pos} trailing bytes")


def decode_tiles(data, mx, mz, underlays, overlays):
    size = SQUARE_SIZE
    planes = []
    tiles = terrain_tiles(data, mx, mz)
    for level in range(4):
        heights, colors, underlay_ids = [], [], []
        floor_overlays = {}
        floor_textures = {}
        render_flags = {}
        for x in range(size):
            for z in range(size):
                underlay, overlay, shape, rotation, height, flags = next(tiles)
                underlay_ids.append(underlay)

                if height is not None:
                    height = (0 if height == 1 else height) * 8
                elif level:
                    height = 240
                else:
                    height = ground_height(mx * size + x, mz * size + z)
                if level:
                    height += planes[-1]["heights"][x * size + z]
                heights.append(height)

                tile = x * size + z
                if flags:
                    render_flags[tile] = flags
                color, texture = underlays.get(underlay - 1, (None, None))
                colors.append(color)
                if texture is not None:
                    floor_textures[tile] = texture
                if overlay - 1 in overlays:
                    color, texture = overlays[overlay - 1]
                    floor_overlays[tile] = [color, texture, shape, rotation]
        planes.append({"heights": heights, "colors": colors, "floorTextures": floor_textures,
                       "overlays": floor_overlays, "underlayIds": underlay_ids, "renderFlags": render_flags})
    next(tiles, None)
    return planes


def load_mesh(cache, model_id, *, include_skins=False, include_face_skins=False):
    raw = cache.read_group(7, model_id)
    geometry = decompress(raw) if raw else None
    if geometry is None:
        raise ValueError(f"Missing model {model_id}")
    return decode_mesh(geometry, include_skins=include_skins, include_face_skins=include_face_skins)


def default_avatar(cache, config_index, *, include_skins=False):
    kits = read_group(cache, 2, config_index, 3)
    return player_model(cache, kits, PlayerInfoState.DEFAULT_IDENTKIT, include_skins=include_skins)


def player_model(cache, kits, kit_ids, equipment=(), *, include_skins=False, gender=0, colors=(0,) * 5):
    from web.player_model import compose_player_model

    return compose_player_model(cache, kits, kit_ids, equipment, load_mesh, include_skins=include_skins,
                                gender=gender, colors=colors)


# Compatibility for expanded offline squares and older schema-5 clients.
BLEND_RADIUS = 5


def underlay_components(rgb):
    red, green, blue = ((rgb >> shift & 255) / 256 for shift in (16, 8, 0))
    hue, lightness, saturation = rgb_to_hls(red, green, blue)
    # Cache hue is signed in the red-to-magenta sector.
    if red >= blue > green:
        hue -= 1
    multiplier = max(1, int(512 * saturation * min(lightness, 1 - lightness)))
    return int(hue * multiplier), int(saturation * 256), int(lightness * 256), multiplier, 1


def pack_hsl(hue, saturation, lightness):
    for threshold in (179, 192, 217, 243):
        if lightness > threshold:
            saturation //= 2
    return ((int(hue / 4) & 63) << 10) | ((saturation // 32) << 7) | (lightness // 2)


def blend_underlay_corners(size, material_at, components):
    """Blend a (size + 1) square of corners using surrounding underlay IDs."""
    radius = BLEND_RADIUS
    first = 1 - radius
    span = size + 2 * radius
    empty = (0, 0, 0, 0, 0)
    materials = [[material_at(x, z) for z in range(first, first + span)]
                 for x in range(first, first + span)]
    # Integral sums give each corner the same sliding window as TSPS:
    # [corner - radius + 1, corner + radius] on each axis.
    sums = [[[0] * (span + 1)] for _ in empty]
    for row in materials:
        values = [components.get(material, empty) for material in row]
        for table, channel in zip(sums, zip(*values)):
            table.append([0] + [above + partial for above, partial in
                                zip(table[-1][1:], accumulate(channel))])

    corners = []
    for x in range(size + 1):
        for z in range(size + 1):
            if materials[x - first][z - first] not in components:
                corners.append(None)
                continue
            end_x, end_z = x + 2 * radius, z + 2 * radius
            hue, sat, light, multiplier, count = (
                table[end_x][end_z] - table[end_x][z] - table[x][end_z] + table[x][z]
                for table in sums
            )
            corners.append(pack_hsl(int(256 * hue / multiplier), sat // count, light // count))
    return corners


def validate_cache(cache):
    for archive, expected in REFERENCE_HASHES.items():
        reference = cache.read_group(255, archive)
        if reference is None or hashlib.sha256(reference).hexdigest() != expected:
            raise ValueError(f"Archive {archive} does not match OpenRS2 cache {CACHE_ID}")


class SceneBuilder:
    def __init__(self, cache):
        validate_cache(cache)
        self.map_index = ArchiveIndex.parse(cache, 5)
        config_index = ArchiveIndex.parse(cache, 2)
        self.cache_dir = cache.cache_dir
        self.config_index = config_index
        self.loc_defs = read_group(cache, 2, config_index, 6)
        self.avatar = default_avatar(cache, config_index)
        self.texture_defs = read_group(cache, 9, ArchiveIndex.parse(cache, 9), 0)
        self.transparent_texture_ids = [i for i, definition in self.texture_defs.items() if not definition[4]]
        self.sprite_index = ArchiveIndex.parse(cache, 8)
        self._reset_caches()

    def _floor_definitions(self, group, *, overlay):
        cache = CacheStore(self.cache_dir)
        try:
            files = read_group(cache, 2, self.config_index, group)
            return {i: floor_material(data, overlay=overlay) for i, data in files.items()}
        finally:
            cache.close()

    @cached_property
    def underlays(self):
        return self._floor_definitions(1, overlay=False)

    @cached_property
    def overlays(self):
        return self._floor_definitions(4, overlay=True)

    @cached_property
    def underlay_components(self):
        return {i + 1: underlay_components(rgb)
                for i, (rgb, _) in self.underlays.items() if rgb is not None}

    def _reset_caches(self):
        self.texture_layers = {}
        self.loc_types = {}
        self.meshes = {}
        self.terrain_underlays = {}
        self.shadow_corners = {}

    def fork(self):
        """Share loaded definitions while giving each worker its own caches."""
        builder = copy(self)
        builder._reset_caches()
        return builder

    def scene_mesh(self, cache, model_id):
        if model_id not in self.meshes:
            try:
                self.meshes[model_id] = load_mesh(cache, model_id, include_face_skins=True)
            except (ValueError, IndexError, struct.error) as exc:
                logger.warning("Skipping unsupported scene model %s: %s", model_id, exc)
                self.meshes[model_id] = None
        return self.meshes[model_id]

    def scenery_shadow(self, cache, loc, model_ids, shape, angle):
        if loc["dynamicModel"] or loc["mergeNormals"]:
            return 15
        scale_x, _, scale_z = loc["resize"]
        shift_x, _, shift_z = loc["offset"]
        radius_squared = 0
        for model_id in model_ids:
            mesh = self.scene_mesh(cache, model_id)
            if mesh is None:
                continue
            vertices = mesh["vertices"]
            for i in range(0, len(vertices), 3):
                x, z = vertices[i], vertices[i + 2]
                if loc["mirror"]:
                    z = -z
                if angle == 1:
                    x, z = z, -x
                elif angle == 2:
                    x, z = -x, -z
                elif angle == 3:
                    x, z = -z, x
                x = math.trunc(x * scale_x / 128) + shift_x
                z = math.trunc(z * scale_z / 128) + shift_z
                if shape == 11:
                    x, z = (x + z) * 46340 // 65536, (z - x) * 46340 // 65536
                radius_squared = max(radius_squared, x * x + z * z)
        return min(30, int(math.sqrt(radius_squared) + 0.99) // 4)

    def scenery_shadows(self, cache, mx, mz, files, planes):
        size = SQUARE_SIZE
        straight = (((0, 0), (0, 1)), ((0, 1), (1, 1)),
                    ((1, 0), (1, 1)), ((0, 0), (1, 0)))
        diagonal = ((0, 1), (1, 1), (1, 0), (0, 0))
        for plane in planes:
            plane["shadowCorners"] = []
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                nx, nz = mx + dx, mz + dz
                if not (0 <= nx <= 255 and 0 <= nz <= 255):
                    continue
                key = nx, nz
                group = (nx << 8) | nz
                if group not in self.map_index.group_file_ids:
                    continue
                if key not in self.shadow_corners:
                    square_files = files if key == (mx, mz) else read_group(cache, 5, self.map_index, group)
                    corners = {}
                    strengths = {}
                    for loc_id, x, z, level, shape, angle in decode_locs(square_files.get(1, b"")):
                        if shape not in (0, 1, 3, 10, 11) or loc_id not in self.loc_defs:
                            continue
                        if loc_id not in self.loc_types:
                            self.loc_types[loc_id] = decode_location_model(self.loc_defs[loc_id])
                        loc = self.loc_types[loc_id]
                        model_ids = loc["models"].get(10 if shape == 11 else shape)
                        if not loc["castsShadow"] or not model_ids:
                            continue
                        if shape < 10:
                            offsets = straight[angle] if shape == 0 else (diagonal[angle],)
                            strength = 50
                        else:
                            width, length = loc["width"], loc["length"]
                            if angle & 1:
                                width, length = length, width
                            offsets = ((u, v) for u in range(width + 1) for v in range(length + 1))
                            placement = loc_id, shape, angle
                            if placement not in strengths:
                                strengths[placement] = self.scenery_shadow(cache, loc, model_ids, shape, angle)
                            strength = strengths[placement]
                        for u, v in offsets:
                            corner = level, x + u, z + v
                            corners[corner] = max(corners.get(corner, 0), strength)
                    self.shadow_corners[key] = sorted(corners.items())
                for (level, local_x, local_z), strength in self.shadow_corners[key]:
                    x, z = dx * size + local_x, dz * size + local_z
                    if strength and -1 <= x <= size + 1 and -1 <= z <= size + 1:
                        planes[level]["shadowCorners"].append((x, z, strength))
        while len(self.shadow_corners) > 32:
            del self.shadow_corners[next(iter(self.shadow_corners))]

    def blend_floors(self, cache, mx, mz, planes, worker_blend=False):
        size = SQUARE_SIZE
        self.terrain_underlays[mx, mz] = tuple(plane.pop("underlayIds") for plane in planes)
        neighborhood = {}
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                nx, nz = mx + dx, mz + dz
                if not (0 <= nx <= 255 and 0 <= nz <= 255):
                    continue
                key = nx, nz
                group = (nx << 8) | nz
                if key not in self.terrain_underlays and group in self.map_index.group_file_ids:
                    files = read_group(cache, 5, self.map_index, group)
                    if 0 in files:
                        flat = [tile[0] for tile in terrain_tiles(files[0], nx, nz)]
                        area = size * size
                        self.terrain_underlays[key] = tuple(
                            flat[start:start + area] for start in range(0, len(flat), area)
                        )
                if key in self.terrain_underlays:
                    neighborhood[dx, dz] = self.terrain_underlays[key]
        while len(self.terrain_underlays) > 32:
            del self.terrain_underlays[next(iter(self.terrain_underlays))]

        for level, plane in enumerate(planes):
            def material_at(x, z):
                dx, local_x = divmod(x, size)
                dz, local_z = divmod(z, size)
                square = neighborhood.get((dx, dz))
                return square[level][local_x * size + local_z] if square else 0

            if worker_blend:
                # 65 corners need IDs from local -4 through 69 on both axes.
                extent = range(1 - BLEND_RADIUS, size + BLEND_RADIUS + 1)
                plane["underlayRows"] = [[material_at(x, z) for z in extent] for x in extent]
            else:
                plane["underlayCorners"] = blend_underlay_corners(size, material_at, self.underlay_components)

    def materials(self, cache, texture_ids):
        used_textures = {}
        texture_scrolls = {}
        for texture_id in sorted(texture_ids.intersection(self.texture_defs)):
            if texture_id not in self.texture_layers:
                definition = self.texture_defs[texture_id]
                sprite = int.from_bytes(definition[:2], "big")
                sprite_data = read_group(cache, 8, self.sprite_index, sprite)[0]
                self.texture_layers[texture_id] = texture_layer(definition, sprite_data)
            used_textures[texture_id] = self.texture_layers[texture_id]
            scroll = texture_scroll(self.texture_defs[texture_id])
            if any(scroll):
                texture_scrolls[texture_id] = scroll
        return used_textures, texture_scrolls

    def build(self, cache, mx, mz, *, indexed_models=False, indexed_textures=False, worker_blend=False, worker_terrain=False, worker_locs=False):
        if len(self.meshes) > 2048:
            self.meshes.clear()
        if len(self.loc_types) > 8192:
            self.loc_types.clear()
        group = (mx << 8) | mz
        if group not in self.map_index.group_file_ids:
            return None
        files = read_group(cache, 5, self.map_index, group)
        if 0 not in files:
            return None
        if worker_terrain:
            planes = [{} for _ in range(4)]
        else:
            planes = decode_tiles(files[0], mx, mz, self.underlays, self.overlays)
            self.blend_floors(cache, mx, mz, planes, worker_blend)
        self.scenery_shadows(cache, mx, mz, files, planes)
        for plane in planes:
            plane["locations"] = []
        used_meshes = {}
        used_types = {}
        texture_ids = set()
        if not worker_terrain:
            for plane in planes:
                texture_ids.update(plane["floorTextures"].values())
                texture_ids.update(overlay[1] for overlay in plane["overlays"].values()
                                   if overlay[1] is not None)
        def location_type(loc_id):
            if loc_id not in self.loc_types:
                self.loc_types[loc_id] = decode_location_model(self.loc_defs[loc_id])
            return self.loc_types[loc_id]

        def export_location(loc_id, shape):
            loc = location_type(loc_id)
            model_ids = []
            for model_id in loc["models"].get(shape, ()):
                mesh = self.scene_mesh(cache, model_id)
                if mesh is None:
                    continue
                model_ids.append(model_id)
                used_meshes[model_id] = mesh
                for texture_id, *_ in mesh["materials"].values():
                    texture_ids.add(loc["retexture"].get(texture_id, texture_id))
            used_types[loc_id] = {key: loc[key] for key in (
                "width", "length", "resize", "offset", "recolor", "retexture", "mirror", "decorDisplacement",
                "contourGround", "contourLimit", "ambient", "contrast", "multiloc", "seqId", "seqRandomStart", "mergeNormals",
            )}
            return model_ids

        placements = () if worker_locs else decode_locs(files.get(1, b""))
        for loc_id, x, z, level, shape, angle in placements:
            if loc_id not in self.loc_defs:
                continue
            loc = location_type(loc_id)
            model_shape = 10 if shape == 11 else 4 if 5 <= shape <= 8 else shape
            model_ids = export_location(loc_id, model_shape)
            placement = [loc_id, x, z, shape, angle, model_ids]
            if (multiloc := loc["multiloc"]) is not None:
                targets = dict.fromkeys([*multiloc["variants"], multiloc["fallback"]])
                placement.append({target: export_location(target, model_shape)
                                  for target in targets if target in self.loc_defs})
            elif not model_ids:
                continue
            planes[level]["locations"].append(placement)
        used_textures, texture_scrolls = ({}, {}) if indexed_textures else self.materials(cache, texture_ids)
        square = {"schema": SCHEMA, "revision": REVISION, "square": [mx, mz],
                  "size": SQUARE_SIZE, "planes": planes, "models": used_meshes,
                  "types": used_types, "textureSize": TEXTURE_SIZE, "textures": used_textures,
                  "textureScrolls": texture_scrolls, "textureIds": sorted(self.texture_defs),
                  "avatar": self.avatar}
        if worker_locs:
            square["workerLocs"] = True
        if worker_terrain:
            square["workerTerrain"] = True
        if indexed_textures:
            square["sourceTextureIds"] = sorted(texture_ids.intersection(self.texture_defs))
        if indexed_models:
            square["modelIds"] = sorted(used_meshes)
            del square["models"]
        data = json.dumps(square, separators=(",", ":")).encode()
        return data


def export(cache_dir, output, squares):
    cache = CacheStore(cache_dir)
    try:
        builder = SceneBuilder(cache)
        output.mkdir(parents=True, exist_ok=True)
        entries = {}
        for mx, mz in sorted(set(squares)):
            data = builder.build(cache, mx, mz)
            if data is None:
                raise ValueError(f"Map square {mx},{mz} is missing from cache {CACHE_ID}")
            digest = hashlib.sha256(data).hexdigest()
            name = f"{mx}-{mz}-{digest}.json"
            temporary = output / f".{name}.tmp"
            temporary.write_bytes(data)
            temporary.replace(output / name)
            entries[f"{mx},{mz}"] = {"file": name, "sha256": digest}
        manifest = {"schema": SCHEMA, "revision": REVISION, "cache": CACHE_ID, "squares": entries,
                    "transparentTextureIds": builder.transparent_texture_ids}
        temporary = output / ".manifest.tmp"
        temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        temporary.replace(output / "manifest.json")
    finally:
        cache.close()


def parse_square(value):
    if not re.fullmatch(r"\d{1,3},\d{1,3}", value):
        raise argparse.ArgumentTypeError("Use map-square coordinates such as 50,50")
    x, z = map(int, value.split(","))
    if not (0 <= x <= 255 and 0 <= z <= 255):
        raise argparse.ArgumentTypeError("Map-square coordinates must be between 0 and 255")
    return x, z


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--square", type=parse_square, action="append", help="Repeat to export multiple squares")
    args = parser.parse_args()
    try:
        export(args.cache, args.output, args.square or [(50, 50)])
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        parser.exit(1, f"Scene export failed: {exc}\n")
    print(f"Wrote {args.output / 'manifest.json'}")


if __name__ == "__main__":
    main()
