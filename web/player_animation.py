"""Revision 243 cache transport for the browser's player sequence and frame loaders."""

import gzip
import json

from web.cache_animation import decode_sequence, frame_transforms, skeleton
from web.export_scene import read_group


def encode(data):
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=3, mtime=0)


def player_sequence(archives, sequence_id):
    record = archives.sequences.get(sequence_id)
    if record is None:
        return None
    frames, frame_step, max_loops, skeletal_id, _ = decode_sequence(record)
    if frames is None or skeletal_id >= 0 or not frames[0]:
        return None
    lengths, files, groups = frames
    return encode({
        "frameLengths": lengths,
        "frameIds": [(group << 16) | file for group, file in zip(groups, files)],
        "frameStep": frame_step,
        "maxLoops": max_loops,
    })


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
