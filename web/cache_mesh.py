"""Read positions and indexed faces from local cache model records.

Model block layouts follow xrsps's BSD-licensed ModelData decoder.
See LICENSE-cache-model-reader for its copyright and license.
"""

import struct


class DeltaReader:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self):
        offset = self.offset
        first = self.data[offset]
        if first < 128:
            self.offset += 1
            return first - 64
        self.offset += 2
        return ((first << 8) | self.data[offset + 1]) - 49152


def face_transparency_to_alpha(transparency):
    # TSPS SceneBuffer.faceTransparencyToAlpha preserves nearly transparent faces.
    return min(255, 256 - (253 if transparency == 255 else transparency))


def decode_mesh(data, *, include_skins=False, include_face_skins=False):
    variant = data[-2:]
    if variant == b"\xff\xfe":
        tail = len(data) - 23
        vertices, faces, textures, properties, priority, alpha, face_skin, vertex_skin, maya_groups, sx, sy, sz, links, skins = (
            struct.unpack_from(">HH7B5H", data, tail)
        )
        vertex_flags = 0
        face_types = vertices
        face_properties = face_types + faces * (1 + (priority == 255) + bool(face_skin))
        vertex_labels = face_properties + faces * bool(properties)
        face_links = vertex_labels + skins + faces * bool(alpha)
        face_colors = face_links + links
        texture_triangles = face_colors + faces * 2
        axes = face_colors + faces * 2 + textures * 6
    elif variant == b"\xff\xfd":
        tail = len(data) - 26
        vertices, faces, textures, properties, priority, alpha, face_skin, textured, vertex_skin, maya_groups, sx, sy, sz, links, texture_links, skins = (
            struct.unpack_from(">HH8B6H", data, tail)
        )
        vertex_flags = textures
        face_types = vertex_flags + vertices + faces * bool(properties)
        vertex_labels = face_types + faces * (1 + (priority == 255) + bool(face_skin))
        face_links = vertex_labels + skins + faces * bool(alpha)
        face_texture_ids = face_links + links
        selector_offset = face_texture_ids + faces * 2 * bool(textured)
        face_colors = selector_offset + texture_links
        axes = face_colors + faces * 2
    else:
        raise ValueError(f"Unsupported model format {variant.hex()}")

    if axes + sx + sy + sz > tail:
        raise ValueError("Model geometry streams exceed the record")
    deltas = [DeltaReader(data[axes:axes + sx]), DeltaReader(data[axes + sx:axes + sx + sy]),
              DeltaReader(data[axes + sx + sy:axes + sx + sy + sz])]
    xyz = [0, 0, 0]
    points = []
    for flags in data[vertex_flags:vertex_flags + vertices]:
        for axis, stream in enumerate(deltas):
            if flags & (1 << axis):
                xyz[axis] += stream.read()
        points.extend(xyz)

    indices = DeltaReader(data[face_links:face_links + links])
    a = b = c = last = 0
    triangles = []
    materials = {}
    flat_faces = {}
    hidden_faces = {}
    face_priorities = {}
    face_opacities = {}
    if variant == b"\xff\xfd":
        texture_triangles = axes + sx + sy + sz
        simple_selectors = {selector: simple for simple, selector in
                            enumerate(i for i in range(textures) if data[i] == 0)}
    for index, face_type in enumerate(data[face_types:face_types + faces]):
        if priority == 255:
            band = data[face_types + faces + index]
            if band:
                face_priorities[index] = band
        if face_type == 1:
            a = last + indices.read()
            b = a + indices.read()
            last = b
        elif face_type == 2:
            b = c
        elif face_type == 3:
            a = c
        elif face_type == 4:
            a, b = b, a
        else:
            raise ValueError("Invalid model face type")
        c = last + indices.read()
        last = c
        if not all(0 <= vertex < vertices for vertex in (a, b, c)):
            raise ValueError("Model face index is out of range")
        color = struct.unpack_from(">H", data, face_colors + index * 2)[0]
        texture = selector = -1
        if properties:
            if variant == b"\xff\xfe":
                flags = data[face_properties + index]
                if flags & 1:
                    flat_faces[index] = True
                if flags & 2:
                    texture = color
                    selector = flags >> 2
                    color = 127
            else:
                render_type = data[vertex_flags + vertices + index]
                if render_type == 1:
                    flat_faces[index] = True
                elif render_type == 2:
                    hidden_faces[index] = True
        transparency = data[face_links - faces + index] if alpha else 0
        if variant == b"\xff\xfd" and textured:
            texture = struct.unpack_from(">H", data, face_texture_ids + index * 2)[0] - 1
            if texture >= 0 and textures:
                selector = data[selector_offset] - 1
                selector_offset += 1

        # ModelData treats signed -1 as hidden and signed -2 as flat for
        # untextured faces. SceneBuffer still uses the latter's alpha byte.
        if transparency == 255 or (transparency == 254 and texture >= 0):
            hidden_faces[index] = True
        elif transparency == 254:
            hidden_faces.pop(index, None)
            flat_faces[index] = True
            color = 128
        if transparency > 1 and index not in hidden_faces:
            face_opacities[index] = face_transparency_to_alpha(transparency)

        if texture >= 0:
            mapping = [a, b, c]
            if 0 <= selector < textures:
                simple = selector if variant == b"\xff\xfe" else simple_selectors.get(selector)
                if simple is not None:
                    mapping = struct.unpack_from(">HHH", data, texture_triangles + simple * 6)
            materials[index] = [texture, *mapping]
        triangles.extend((a, b, c, color))
    mesh = {"vertices": points, "faces": triangles, "materials": materials}
    if flat_faces:
        mesh["flatFaces"] = flat_faces
    if hidden_faces:
        mesh["hiddenFaces"] = hidden_faces
    if priority == 255:
        mesh["facePriorities"] = face_priorities
    elif priority:
        mesh["priority"] = priority
    if face_opacities:
        mesh["faceOpacities"] = face_opacities
    if include_skins:
        mesh["skins"] = list(data[vertex_labels:vertex_labels + vertices]) if vertex_skin else []
    if include_skins and maya_groups:
        pos = vertex_labels + (vertices if vertex_skin else 0)
        weights = []
        for _ in range(vertices):
            count = data[pos]
            pos += 1
            weights.append(tuple(struct.iter_unpack("BB", data[pos:pos + count * 2])))
            pos += count * 2
        if pos != vertex_labels + skins:
            raise ValueError("Invalid skeletal vertex weights")
        mesh["boneWeights"] = weights
    if include_face_skins and face_skin:
        mesh["hasFaceSkins"] = True
    if include_skins and face_skin:
        start = face_types + faces * (1 + (priority == 255))
        mesh["faceSkins"] = list(data[start:start + faces])
    if include_skins and alpha:
        mesh["faceAlphas"] = list(data[face_links - faces:face_links])
    return mesh
