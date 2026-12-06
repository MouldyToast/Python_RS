"""Revision 243 cache transport for the browser's player sequence and frame loaders."""

import gzip
import json

from web.cache_animation import decode_sequence, frame_transforms, skeleton
from web.cache_skeletal import read_bind_pose, read_curve_keys
from web.export_scene import read_group


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)


def sequence_definition(archives, sequence_id):
    record = archives.sequences.get(sequence_id)
    if record is None:
        return None
    playback = {}
    frames, frame_step, max_loops, skeletal_id, duration = decode_sequence(record, playback)
    movement_priority = 2 if "masks" in playback or "skeletalMasks" in playback else 0
    playback.setdefault("precedenceAnimating", movement_priority)
    playback.setdefault("priority", movement_priority)
    playback.update(frameStep=frame_step, maxLoops=max_loops, looping=max_loops is not None)
    if skeletal_id >= 0:
        return {**playback, "skeletalId": skeletal_id, "skeletalDuration": duration} if duration > 0 else None
    if not frames or not frames[0]:
        return None
    lengths, files, groups = frames
    return {
        **playback,
        "frameLengths": lengths,
        "frameIds": [(group << 16) | file for group, file in zip(groups, files)],
    }


def player_sequence(archives, sequence_id):
    definition = sequence_definition(archives, sequence_id)
    return encode(definition) if definition else None


def player_frame_map(cache, archives, group):
    if group not in archives.frame_index.group_file_ids:
        return None
    records = read_group(cache, 0, archives.frame_index, group)
    bases, frames = {}, {}
    for file, frame in records.items():
        base_id = int.from_bytes(frame[:2], "big")
        if base_id not in bases:
            data = read_group(cache, 1, archives.base_index, base_id)[0]
            types, labels = skeleton(data)
            bases[base_id] = list(types), labels
        types, _ = bases[base_id]
        frames[file] = base_id, list(frame_transforms(frame, types))
    return encode({"bases": bases, "frames": frames})

def player_skeletal_sequence(cache, archives, skeletal_id):
    group, file = skeletal_id >> 16, skeletal_id & 0xffff
    if file not in archives.skeletal_index.group_file_ids.get(group, ()):
        return None
    record = read_group(cache, 22, archives.skeletal_index, group)[file]
    base_id = int.from_bytes(record[1:3], "big")
    base = read_group(cache, 1, archives.base_index, base_id)[0]
    types, labels = skeleton(base)
    pose_id, bone_curves, alpha_curves = read_curve_keys(record)
    offset = 1 + 2 * len(types) + sum(map(len, labels))
    parents, defaults, inverse_bind = read_bind_pose(base, offset, pose_id)
    return encode({
        "baseId": base_id,
        "parents": parents,
        "defaults": defaults,
        "inverseBind": inverse_bind,
        "boneCurves": bone_curves,
        "alphaCurves": [(labels[group], alpha_curves[group])
                        for group, kind in enumerate(types) if kind == 5 and group in alpha_curves],
    })
