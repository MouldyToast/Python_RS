"""Cache-worn player composition and render layers following TSPS PlayerModelLoader."""

import json
import struct
from pathlib import Path

# Offline exports and compatibility responses use the same signed HSL palettes as the worker.
_BODY_PALETTE = json.loads((Path(__file__).parent / "rs/config/player/PlayerDesignColors.json").read_text("utf-8"))

COMPOSITION_SLOT_TO_KIT_PART = {4: 2, 6: 3, 7: 5, 8: 0, 9: 4, 10: 6, 11: 1}
EQUIPMENT_SLOTS = {0, 1, 2, 3, 4, 5, 7, 9, 10}
KIT_REPLACEMENTS = {4: 2, 7: 5, 9: 4, 10: 6}


def identity_kit(data):
    models, recolor, retexture = [], {}, {}
    body_part, selectable = -1, True
    pos = 0
    while (opcode := data[pos]) != 0:
        pos += 1
        if opcode == 1:
            body_part = data[pos]
            pos += 1
        elif opcode in (2, 5):
            count = data[pos]
            pos += 1
            size = 2 if opcode == 2 else 4
            end = pos + count * size
            models = [int.from_bytes(data[i:i + size], "big") for i in range(pos, end, size)]
            pos = end
        elif opcode == 3:
            selectable = False
        elif opcode in (40, 41):
            count = data[pos]
            pos += 1
            end = pos + count * 4
            pairs = struct.iter_unpack(">HH", data[pos:end])
            (recolor if opcode == 40 else retexture).update(pairs)
            pos = end
        elif 60 <= opcode < 80:
            pos += 2 if opcode < 70 else 4
        else:
            raise ValueError(f"Unknown identity kit opcode {opcode}")
    return models, recolor, retexture, body_part, selectable


def default_kits_for_gender(kits, gender):
    defaults = [-1] * 7
    head = jaw = -1
    for kit_id in sorted(kits):
        _, _, _, body_part, selectable = identity_kit(kits[kit_id])
        part = body_part - 7 * gender
        if 0 <= part < 7 and selectable and defaults[part] < 0:
            defaults[part] = kit_id
        if part == 0 and kit_id > 0 and head < 0:
            head = kit_id
        if part == 1 and jaw < 0:
            jaw = kit_id
    if defaults[0] <= 0 and head >= 0:
        defaults[0] = head
    if defaults[1] < 0:
        defaults[1] = jaw
    if gender == 1:
        defaults[1] = 296
    return defaults


def recolor_mesh(mesh, colors):
    if colors:
        # TSPS applies ModelData.recolor once per pair, in definition order.
        # Fold later substitutions first so each face only needs one lookup.
        final_colors = {}
        for source, target in reversed(colors.items()):
            final_colors[source] = final_colors.get(target, target)
        faces = mesh["faces"]
        for i in range(3, len(faces), 4):
            faces[i] = final_colors.get(faces[i], faces[i])


def retexture_mesh(mesh, textures):
    if textures:
        for material in mesh["materials"].values():
            material[0] = textures.get(material[0], material[0])


def compose_player_model(cache, kits, kit_ids, equipment, load_mesh, *, include_skins, gender=0, colors=(0,) * 5):
    hidden_parts = set()
    extras = []
    for composition_slot, obj in equipment:
        if not 0 <= composition_slot < 12:
            continue
        for slot in (obj.wearpos2, obj.wearpos3):
            if slot in COMPOSITION_SLOT_TO_KIT_PART:
                hidden_parts.add(COMPOSITION_SLOT_TO_KIT_PART[slot])
        slot = obj.params.get(1564, obj.wearpos1)
        if slot not in EQUIPMENT_SLOTS and slot not in (11, 12, 13):
            slot = composition_slot
        if composition_slot in (6, 8, 11):
            # TSPS compositionItems, distinct from inventory equipment slots.
            hidden_parts.add(COMPOSITION_SLOT_TO_KIT_PART[composition_slot])
            extras.append((11, composition_slot, obj))
        elif slot in EQUIPMENT_SLOTS:
            if slot in KIT_REPLACEMENTS:
                hidden_parts.add(KIT_REPLACEMENTS[slot])
            extras.append((slot, composition_slot, obj))

    meshes, torso = [], []
    fallback = None
    for part, kit in enumerate(kit_ids):
        if part in hidden_parts:
            continue
        if kit < 0:
            if fallback is None:
                fallback = default_kits_for_gender(kits, gender)
            kit = fallback[part]
        if kit not in kits:
            continue
        models, kit_colors, textures, _, _ = identity_kit(kits[kit])
        for model_id in models:
            mesh = load_mesh(cache, model_id, include_skins=include_skins)
            recolor_mesh(mesh, kit_colors)
            retexture_mesh(mesh, textures)
            meshes.append(mesh)
            if part == 2:
                torso.append(mesh)
            else:
                mesh["renderLayer"] = 0 if part in (5, 6) else 7

    # In TSPS equipment composition the body is appended before the amulet.
    for slot, composition_slot, obj in sorted(extras, key=lambda extra: {2: 4, 4: 2}.get(extra[0], extra[0])):
        offsets = obj.womanwear_offset if gender else obj.manwear_offset
        for model_id in (obj.womanwear if gender else obj.manwear):
            if model_id < 0:
                continue
            mesh = load_mesh(cache, model_id, include_skins=include_skins)
            points = mesh["vertices"]
            for axis, (scale, offset) in enumerate(zip(obj.resize, offsets)):
                for i in range(axis, len(points), 3):
                    points[i] = int(points[i] * scale / 128) + offset
            recolor_mesh(mesh, obj.recolor)
            retexture_mesh(mesh, obj.retexture)
            mesh["renderLayer"] = 0 if slot in (4, 7, 10) else 5 if slot == 2 else 7
            if composition_slot == 1 and "facePriorities" in mesh:
                cape_render_layers(mesh)
            meshes.append(mesh)

    apply_torso_layers(meshes, torso)
    if colors is None:
        return meshes
    body_colors = {}
    for part, index in enumerate(colors):
        for sources, palettes in ((_BODY_PALETTE["PLAYER_BODY_RECOLOR_FROM_1"], _BODY_PALETTE["PLAYER_BODY_RECOLOR_TO_1"]),
                                  (_BODY_PALETTE["PLAYER_BODY_RECOLOR_FROM_2"], _BODY_PALETTE["PLAYER_BODY_RECOLOR_TO_2"])):
            if 0 <= index < len(palettes[part]):
                body_colors[sources[part] & 65535] = palettes[part][index] & 65535
    for mesh in meshes:
        recolor_mesh(mesh, body_colors)
    return meshes


def cape_render_layers(mesh):
    priorities = mesh["facePriorities"]
    upper = sorted({priority for priority in priorities.values() if priority > 2})
    start = 4 if len(upper) == 3 else 5 if len(upper) > 3 else 6
    bands = {p: 7 if len(upper) == 1 else int(start + (i * (7 - start)) / (len(upper) - 1) + 0.5)
             for i, p in enumerate(upper)}
    mesh["renderLayer"] = 0
    mesh["faceRenderLayers"] = {face: bands.get(priority, 0) for face, priority in priorities.items()}


def apply_torso_layers(meshes, torso):
    fixed_priorities = {mesh.get("priority", 0) for mesh in meshes if "facePriorities" not in mesh}
    merged_face_priorities = len(fixed_priorities) > 1 or any("facePriorities" in mesh for mesh in meshes)

    def torso_priority(mesh):
        if not merged_face_priorities or "facePriorities" in mesh:
            return 0
        return mesh.get("priority", 0)

    distinct = set()
    for mesh in torso:
        priorities = mesh.get("facePriorities", {})
        distinct.update(priorities.values())
        if len(priorities) < len(mesh["faces"]) // 4:
            distinct.add(torso_priority(mesh))
    ordered = sorted(distinct)
    remapped = {priority: 3 if i == len(ordered) - 1 else min(i, 2)
                for i, priority in enumerate(ordered)}
    for mesh in torso:
        priorities = mesh.get("facePriorities", {})
        mesh["renderLayer"] = remapped.get(torso_priority(mesh), 0)
        mesh["faceRenderLayers"] = {face: remapped[priority] for face, priority in priorities.items()}


def merge_player_meshes(meshes, *, include_skins, authored_layers=True):
    """Keep each face's render layer while welding exact bind-space vertices."""
    merged = {"vertices": [], "faces": [], "materials": {}}
    if authored_layers:
        merged["faceRenderLayers"] = {}
    elif any("facePriorities" in part for part in meshes) or len({part.get("priority", 0) for part in meshes}) > 1:
        merged["facePriorities"] = {}
    per_face = ("flatFaces", "hiddenFaces", "faceOpacities")
    by_position = {}
    if include_skins:
        merged.update(skins=[], boneWeights=[], faceSkins=[], faceAlphas=[])

    for mesh in meshes:
        def copy_vertex(index):
            position = tuple(mesh["vertices"][index * 3:index * 3 + 3])
            mapped = by_position.get(position)
            if mapped is None:
                mapped = len(by_position)
                by_position[position] = mapped
                merged["vertices"].extend(position)
                if include_skins:
                    skins = mesh.get("skins")
                    bones = mesh.get("boneWeights")
                    merged["skins"].append(skins[index] if skins else -1)
                    merged["boneWeights"].append(bones[index] if bones else ())
            return mapped

        first = len(merged["faces"]) // 4
        faces = mesh["faces"]
        for i in range(0, len(faces), 4):
            face = i // 4
            merged["faces"].extend((*map(copy_vertex, faces[i:i + 3]), faces[i + 3]))
            if authored_layers:
                merged["faceRenderLayers"][first + face] = mesh.get("faceRenderLayers", {}).get(
                    face, mesh.get("renderLayer", 0))
            elif "facePriorities" in merged:
                merged["facePriorities"][first + face] = mesh.get("facePriorities", {}).get(face, mesh.get("priority", 0))
            for field in per_face:
                value = mesh.get(field, {}).get(face)
                if value is not None:
                    merged.setdefault(field, {})[first + face] = value
            if include_skins:
                skins = mesh.get("faceSkins")
                alphas = mesh.get("faceAlphas")
                merged["faceSkins"].append(skins[face] if skins else -1)
                merged["faceAlphas"].append(alphas[face] if alphas else 0)
        for face, (texture, *indices) in mesh["materials"].items():
            merged["materials"][first + face] = [texture, *map(copy_vertex, indices)]
    return merged
