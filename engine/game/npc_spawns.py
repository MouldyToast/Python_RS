import json
import logging
import os

from api.cache.cache_store import I32, U16
from config import data_file_candidates

logger = logging.getLogger("rsprox.npc_spawns")


def load_npc_spawns(world):
    paths = data_file_candidates("npc_spawns.json", override=os.environ.get("NPC_SPAWNS_PATH"))
    path = next((candidate for candidate in paths if candidate.is_file()), None)
    if path is None:
        logger.warning("npc_spawns.json not found, skipping world NPC spawns")
        return 0

    entries = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    added = 0
    for entry in entries:
        npc = world.spawn(entry["npc_id"], entry["x"], entry["z"], entry.get("level", 0),
                          stationary=entry.get("stationary"), face_direction=entry.get("face_direction"))
        added += npc is not None
    logger.info("Loaded %d NPC spawns from %s", added, path)
    return added


def decode_npc_spawn_file(data, mx, mz):
    if not data or len(data) < 2:
        return []
    (count,) = U16.unpack_from(data)
    spawns = []
    off = 2
    for _ in range(count):
        if off + 4 > len(data):
            logger.warning(
                f"npc spawn file truncated in square ({mx},{mz})")
            break
        (packed,) = I32.unpack_from(data, off)
        off += 4
        npc_id = packed & 0xFFFF
        local_z = (packed >> 16) & 0x3F
        local_x = (packed >> 22) & 0x3F
        level = (packed >> 28) & 0x3
        spawns.append((npc_id, mx * 64 + local_x, mz * 64 + local_z, level))
    return spawns
