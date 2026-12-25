import logging
import struct
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from time import perf_counter
from zlib import crc32

from api.cache.cache_store import (
    ArchiveIndex, container_size, decompress, split_group_files,
    read_short_smart, read_incr_short_smart,
)
from api.instances.instance_region import INSTANCE_AREA_MIN_X
from config import GAME_CACHE
from engine.map.terrain_water import is_water_overlay_id
from engine.map.zone_loc_map import LocIndex, ZoneLocMap
from engine.routefinder.collision_flags import (
    TILE_BLOCK_MAP_SQUARE, TILE_LINK_BELOW, TILE_REMOVE_ROOFS, TILE_COLOURED,
    BLOCK_WALK, ROOF,
    MAP_SQUARE_SIZE, LEVEL_COUNT,
)
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.loc_collision import toggle_loc
from engine.game.step_validator import can_travel
from engine.routefinder.route_finding import find_route

logger = logging.getLogger("rsprox.maploader")


class MapDataError(ValueError):
    """An indexed map is unreadable, incomplete or malformed."""


class WorldPreparationError(MapDataError):
    """One or more required groups failed. The loader must be discarded."""


_PLANE_SIZE = MAP_SQUARE_SIZE ** 2
_NON_MAP_FILES = 38  # Cache 2796 has one auxiliary group with 38 three-byte files.


@dataclass(frozen=True, slots=True)
class PendingScenery:
    scenery: bytes
    bridges: bytes
    water: bytes


@dataclass(frozen=True, slots=True)
class MapBuffer:
    mx: int
    mz: int
    terrain: bytes
    scenery: bytes


@dataclass(frozen=True, slots=True)
class DecodedMap:
    mx: int
    mz: int
    tiles: bytearray
    locs: list[tuple[int, int, int, int, int, int]]
    water: bytes = b""


def _static_square(mx, mz):
    return 0 <= mx < INSTANCE_AREA_MIN_X // MAP_SQUARE_SIZE and 0 <= mz < 256


def _decode_ground(buffer):
    water = bytearray(_PLANE_SIZE // 8)
    try:
        tiles = decode_terrain(buffer.terrain, water_tiles=water)
    except (IndexError, struct.error, ValueError) as exc:
        raise MapDataError(f"Invalid terrain ({buffer.mx},{buffer.mz}): {exc}") from exc
    return tiles, bytes(water) if any(water) else b""


def _decode_scenery(mx, mz, data):
    if data in (b"", b"\0"):
        return []
    try:
        return decode_locs(data)
    except (IndexError, struct.error, ValueError) as exc:
        raise MapDataError(f"Invalid scenery ({mx},{mz}): {exc}") from exc


def decode_map(buffer: MapBuffer) -> DecodedMap:
    """Decode one independent pair of files without cache or world access."""
    tiles, water = _decode_ground(buffer)
    locs = _decode_scenery(buffer.mx, buffer.mz, buffer.scenery)
    return DecodedMap(buffer.mx, buffer.mz, tiles, locs, water)


def decode_terrain(data, *, water_tiles=None):
    """
    Decode an m{rx}_{rz} terrain file.
    Returns a bytearray of size LEVEL_COUNT * 64 * 64 with tile flags.
    Index: (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)

    Opcodes are 2-byte unsigned shorts (confirmed by raw cache data:
    0081=underlay, 0001=height, etc.). Overlay IDs are also 2-byte shorts.
    If supplied, water_tiles receives the ground-plane water bitset.
    """
    tiles = bytearray(LEVEL_COUNT * MAP_SQUARE_SIZE * MAP_SQUARE_SIZE)
    pos = 0
    for level in range(LEVEL_COUNT):
        for x in range(MAP_SQUARE_SIZE):
            for z in range(MAP_SQUARE_SIZE):
                overlay_id = 0
                while pos + 1 < len(data):
                    opcode = struct.unpack_from(">H", data, pos)[0]
                    pos += 2
                    if opcode == 0:
                        break
                    elif opcode == 1:
                        if pos == len(data):
                            raise ValueError("missing terrain height")
                        pos += 1  # height byte
                        break
                    elif opcode <= 49:
                        # overlay ID: signed short
                        overlay_id = struct.unpack_from(">h", data, pos)[0]
                        pos += 2
                        if overlay_id != 0:
                            idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                            tiles[idx] |= TILE_COLOURED
                    elif opcode <= 81:
                        rule = opcode - 49
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        if rule & TILE_BLOCK_MAP_SQUARE:
                            tiles[idx] |= TILE_BLOCK_MAP_SQUARE
                        if rule & TILE_LINK_BELOW:
                            tiles[idx] |= TILE_LINK_BELOW
                        if rule & TILE_REMOVE_ROOFS:
                            tiles[idx] |= TILE_REMOVE_ROOFS
                    else:
                        # underlay: id = opcode - 81 (always > 0)
                        idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
                        tiles[idx] |= TILE_COLOURED
                else:
                    raise ValueError(f"unterminated terrain tile ({x},{z},{level})")
                if level == 0 and water_tiles is not None and is_water_overlay_id(overlay_id):
                    idx = (x << 6) | z
                    water_tiles[idx >> 3] |= 1 << (idx & 7)
    return tiles


def _tile_at(tiles, x, z, level):
    return tiles[(level << 12) | (x << 6) | z]


def _resolve_level(bridges, x, z, level):
    return level - 1 if bridges[(x << 6) | z] & TILE_LINK_BELOW else level


def _bridge_level(tiles, x, z, level):
    return _resolve_level(memoryview(tiles)[_PLANE_SIZE:2 * _PLANE_SIZE], x, z, level)


def decode_locs(data):
    """
    Decode the plain loc file after group decompression and splitting.
    Returns list of (loc_id, local_x, local_z, level, shape, angle).
    """
    locs = []
    pos = 0
    curr_loc_id = -1

    while pos < len(data):
        offset, pos = read_incr_short_smart(data, pos)
        if offset == 0:
            if pos != len(data):
                raise ValueError("data after scenery terminator")
            return locs
        curr_loc_id += offset

        local_coords = 0
        while pos < len(data):
            diff, pos = read_short_smart(data, pos)
            if diff == 0:
                break
            local_coords += diff - 1
            if local_coords >= LEVEL_COUNT * MAP_SQUARE_SIZE ** 2:
                raise ValueError("scenery position outside map square")

            attribs = data[pos]; pos += 1
            shape = attribs >> 2
            angle = attribs & 0x3
            local_z = local_coords & 0x3F
            local_x = (local_coords >> 6) & 0x3F
            level = (local_coords >> 12) & 0x3
            locs.append((curr_loc_id, local_x, local_z, level, shape, angle))

    if data:
        raise ValueError("unterminated scenery")
    return locs


# ============================================================================
# LocType config loader — ported from rsmod LocTypeDecoder.kt
# ============================================================================

def _decode_loc_type(data, selectors=None):
    """
    Decode collision fields, standard operations and multiloc transforms
    from the configured revision-243 loc definition.
    """
    # Defaults from rsmod LocTypeBuilder.kt
    width = 1
    length = 1
    block_walk = 2       # DEFAULT_BLOCK_WALK
    block_range = True   # DEFAULT_BLOCK_RANGE
    break_route_finding = False
    force_approach_flags = 0
    name = None
    models = None
    ops = {}
    multiloc = None

    pos = 0
    while pos < len(data):
        code = data[pos]; pos += 1
        if code == 0:
            break
        elif code in (1, 5, 6, 7):
            count = data[pos]; pos += 1
            wide = code in (6, 7)
            model_id_size = 4 if wide else 2
            typed = code in (1, 6)
            stride = model_id_size + typed
            end = pos + count * stride
            # TSPS LocType keeps the first short model list. Wide opcodes
            # replace it. Preserve the model grouping for catalog matching.
            if count and (wide or models is None):
                ids = tuple(int.from_bytes(data[i:i + model_id_size], "big", signed=wide)
                            for i in range(pos, end, stride))
                models = tuple((model_id,) for model_id in ids) if typed else (ids,)
            pos = end
        elif code == 2:
            end = data.index(0, pos)
            name = data[pos:end].decode("cp1252", errors="replace")
            pos = end + 1
        elif code == 3:
            # desc: null-terminated string
            while pos < len(data) and data[pos] != 0:
                pos += 1
            pos += 1
        elif code == 14:
            width = data[pos]; pos += 1
        elif code == 15:
            length = data[pos]; pos += 1
        elif code == 17:
            block_walk = 0
            block_range = False
        elif code == 18:
            block_range = False
        elif code == 19:
            pos += 1  # active
        elif code in (21, 22, 23):
            pass  # hillSkew, shareLight, occlude — no data
        elif code == 24:
            pos += 2  # anim (unsigned short or null)
        elif code == 27:
            block_walk = 1
        elif code == 28:
            pos += 1  # wallWidth
        elif code == 29:
            pos += 1  # ambient (signed byte)
        elif 30 <= code < 35:
            end = data.index(0, pos)
            op = data[pos:end].decode("cp1252", errors="replace")
            if op and op.casefold() != "hidden":
                ops[code - 29] = op
            pos = end + 1
        elif code == 39:
            pos += 1  # contrast
        elif code in (40, 41):
            count = data[pos]; pos += 1
            pos += count * 4  # src (u2) + dest (u2) each
        elif code == 61:
            pos += 2  # category
        elif code == 62:
            pass  # mirror
        elif code == 64:
            pass  # shadow
        elif code in (65, 66, 67):
            pos += 2  # resizeX/Y/Z
        elif code == 68:
            pos += 2  # mapscene
        elif code == 69:
            # Mask to 4 bits: the rev-239 cache byte carries a fifth
            # bit (observed 0x1E/0x1B/0x1D — always 0x10 | blocked-
            # sides mask, exactly one open side). The reach rotation
            # formula (client transcription, rsmod Rotations.rotate)
            # is a 4-bit rotate: an unmasked 0x10 leaks through the
            # `flags >> (4 - angle)` wrap term and corrupts the low
            # nibble (0x1E @ angle 1 -> 0xF = ALL sides blocked; the
            # Lumbridge climb-down bug). rsmod stores the raw byte
            # and would corrupt identically — verified against its
            # LocTypeDecoder/Rotations; the mask here is deliberate
            # divergence justified by live-game behaviour.
            force_approach_flags = data[pos] & 0xF; pos += 1
        elif code in (70, 71, 72):
            pos += 2  # offsetX/Y/Z (signed short)
        elif code == 73:
            pass  # forceDecor
        elif code == 74:
            break_route_finding = True
        elif code == 75:
            pos += 1  # raiseObject
        elif code in (77, 92, 97, 98):
            # TSPS LocType (62775a1694d0): 97/98 use signed 24-bit
            # loc IDs; 92/98 have an explicit out-of-range fallback.
            varbit, varp = struct.unpack_from(">HH", data, pos)
            pos += 4
            varbit = None if varbit == 65535 else varbit
            varp = None if varp == 65535 else varp
            if selectors is not None:
                if varbit is not None:
                    selectors[0].add(varbit)
                elif varp is not None:
                    selectors[1].add(varp)
            loc_id_size = 3 if code in (97, 98) else 2

            def transform_id():
                nonlocal pos
                value = int.from_bytes(data[pos:pos + loc_id_size], "big",
                                       signed=loc_id_size == 3)
                pos += loc_id_size
                return None if value == (-1 if loc_id_size == 3 else 65535) else value

            fallback = transform_id() if code in (92, 98) else None
            count = data[pos]; pos += 1
            variants = tuple(transform_id() for _ in range(count + 1))
            multiloc = {"varbit": varbit, "varp": varp,
                        "variants": variants, "fallback": fallback}
        elif code == 78:
            pos += 2 + 1 + 1  # bgsoundSound + range + size
        elif code == 79:
            pos += 2 + 2 + 1 + 1  # delays + range + size
            count = data[pos]; pos += 1
            pos += count * 2  # randomSounds
        elif code == 81:
            pos += 1  # treeSkew
        elif code == 82:
            pos += 2  # mapIcon
        elif code in (89, 90):
            pass  # randomAnimFrame, fixLocAnimAfterLocChange
        elif code == 93:
            pos += 6  # sound fade-in and fade-out curve and duration
        elif code in (95, 96):
            pos += 1  # cross-world sound or thickness
        elif code in (100, 101, 102):
            pos += {100: 2, 101: 13, 102: 14}[code]
            pos = data.index(0, pos) + 1  # entity operation name
        elif code == 200:
            pos += 2  # contentGroup
        elif code == 249:
            # paramMap
            count = data[pos]; pos += 1
            for _ in range(count):
                is_string = data[pos]; pos += 1
                _key = ((data[pos] & 0xFF) << 16) | ((data[pos + 1] & 0xFF) << 8) | (data[pos + 2] & 0xFF)
                pos += 3
                if is_string:
                    while pos < len(data) and data[pos] != 0:
                        pos += 1
                    pos += 1
                else:
                    pos += 4
        else:
            # Unknown opcode — can't safely skip, bail out with defaults
            logger.debug(f"Unknown loc type opcode {code} at pos {pos-1}")
            break

    return {
        "width": width,
        "length": length,
        "block_walk": block_walk,
        "block_range": block_range,
        "break_route_finding": break_route_finding,
        "force_approach_flags": force_approach_flags,
        "name": name, "models": models, "ops": ops, "multiloc": multiloc,
    }


def load_loc_types(cache, selectors=None):
    """
    Load all LocType configs from cache archive 2, group 6.
    Returns {loc_id: decoded loc fields}.
    """
    ARCHIVE_CONFIG = 2
    GROUP_LOC = 6

    index = ArchiveIndex.parse(cache, ARCHIVE_CONFIG, include_crcs=True)
    file_ids = index.group_file_ids.get(GROUP_LOC, [])
    if not file_ids:
        logger.warning("No loc type files found in archive 2 group 6")
        return {}

    raw = cache.read_group(ARCHIVE_CONFIG, GROUP_LOC)
    if raw is None:
        logger.warning("Failed to read loc type group from cache")
        return {}
    _check_container(raw, index, ARCHIVE_CONFIG, GROUP_LOC)

    data = decompress(raw)
    if data is None:
        logger.warning("Failed to decompress loc type group")
        return {}

    files = split_group_files(data, file_ids)
    if len(files) != len(file_ids):
        raise MapDataError("Invalid location definition table in 2/6")
    logger.info(f"Splitting loc type group: {len(files)} files from {len(file_ids)} IDs")

    loc_types = {}
    for file_id, file_data in files.items():
        if file_data:
            loc_types[file_id] = _decode_loc_type(file_data, selectors)

    logger.info(f"Loaded {len(loc_types)} loc type configs")
    return loc_types


def _check_container(raw, index, archive, group):
    end = container_size(raw)
    if len(raw) < 5 or raw[0] not in (0, 1, 2) or len(raw) - end not in (0, 2):
        raise MapDataError(f"Invalid container for {archive}/{group}")
    expected_crc = index.group_crcs.get(group)
    if expected_crc is not None and crc32(memoryview(raw)[:end]) != expected_crc:
        raise MapDataError(f"CRC mismatch for {archive}/{group}")


# One square per job. A second wave keeps workers fed while the coordinator
# reads the cache and publishes earlier results in archive order.
MAX_WORLD_WORKERS = 64
JOBS_PER_WORKER = 2


def _terrain_data(buffer, collision, apply):
    tiles, water = _decode_ground(buffer)
    apply(buffer.mx, buffer.mz, tiles, collision)
    bridges = bytes(tiles[_PLANE_SIZE:2 * _PLANE_SIZE]) if len(buffer.scenery) > 1 else b""
    return PendingScenery(buffer.scenery, bridges, water)


def _stage_locs(key, bridges, locs, collision, apply, lookup):
    if not locs:
        return None, 0
    square = ZoneLocMap()
    count, missing = apply(key, bridges, locs, collision, square, lookup)
    if missing:
        raise MapDataError(f"Map {key} has {missing} missing location definitions")
    return square, count


def _build_terrain(buffer, apply):
    collision = CollisionFlagMap()
    return collision, _terrain_data(buffer, collision, apply)


def _build_scenery(key, source, apply, definitions):
    collision = CollisionFlagMap()
    locs = _decode_scenery(*key, source.scenery)
    square, count = _stage_locs(key, source.bridges, locs, collision, apply, definitions.get)
    return collision, square, count


class GameMapLoader:
    def __init__(self, cache):
        self._cache = cache
        self._maps_index = ArchiveIndex.parse(cache, 5, include_crcs=True)
        self._loc_types = None
        self._scenery_selectors = set(), set()
        self._loaded_squares = set()
        self.world_ready = False
        self._water_tiles = {}
        self.collision = CollisionFlagMap()
        # One map record per resolved tile and ID. Both live views are shared
        # with LocWorld, while instances and furniture write through the views.
        self._loc_squares = {}
        self.loc_angles = LocIndex(self._loc_squares)
        self.static_locs = LocIndex(self._loc_squares, walls=True)
        logger.info(
            f"Maps index: {len(self._maps_index.group_file_ids)} groups, "
            f"has_names={'yes' if self._maps_index.name_to_group else 'no'}"
        )

    def _ensure_loc_types(self):
        if self._loc_types is None:
            selectors = set(), set()
            definitions = load_loc_types(self._cache, selectors)
            if not definitions:
                raise MapDataError("No location definitions in archive 2 group 6")
            self._scenery_selectors = selectors
            self._loc_types = definitions
        return self._loc_types

    @property
    def scenery_selectors(self):
        self._ensure_loc_types()
        varbits, varps = self._scenery_selectors
        return sorted(varbits), sorted(varps)

    def _get_loc_type(self, loc_id):
        types = self._ensure_loc_types()
        return types.get(loc_id)

    def read_map_buffer(self, mx, mz) -> MapBuffer | None:
        """Read archive 5 files 0 and 1. Holes and non-map groups have no buffer."""
        if not _static_square(mx, mz):
            return None
        group = (mx << 8) | mz
        ids = self._maps_index.group_file_ids.get(group)
        if ids is None:
            return None
        if 0 not in ids or 1 not in ids:
            raise MapDataError(f"Map 5/{group} requires both terrain and scenery")
        raw = self._cache.read_group(5, group)
        if raw is None:
            raise MapDataError(f"Missing indexed map 5/{group}")
        _check_container(raw, self._maps_index, 5, group)
        data = decompress(raw)
        expected_size = int.from_bytes(raw[5:9] if raw[0] else raw[1:5], "big")
        if not data or len(data) != expected_size:
            raise MapDataError(f"Invalid decompression for map 5/{group}")
        files = split_group_files(data, ids)
        trailer = 1 + 4 * len(ids) * data[-1]
        if len(files) != len(ids) or sum(map(len, files.values())) + trailer != len(data):
            raise MapDataError(f"Invalid file table for map 5/{group}")
        if len(files) == _NON_MAP_FILES and all(len(file) == 3 for file in files.values()):
            return None
        return MapBuffer(mx, mz, files[0], files[1])

    def prepare_world(self, *, workers=0):
        """Build before gameplay. Zero keeps the direct sequential control."""
        if type(workers) is not int or not 0 <= workers <= MAX_WORLD_WORKERS:
            raise ValueError(f"world workers must be between 0 and {MAX_WORLD_WORKERS}")
        if self.world_ready:
            return
        if self._loaded_squares or self.collision.zone_count or self.loc_angles or self.static_locs:
            raise WorldPreparationError("World preparation requires a fresh map loader")
        start = perf_counter()
        for archive in (5, 2):
            reference = self._cache.read_group(255, archive)
            if not reference or sha256(reference).hexdigest() != GAME_CACHE["referenceHashes"][str(archive)]:
                raise WorldPreparationError(f"Missing or mismatched reference 255/{archive}")
        groups = sorted(self._maps_index.group_file_ids)
        if not groups:
            raise WorldPreparationError("Empty maps index")
        self._ensure_loc_types()
        pool = ThreadPoolExecutor(workers, thread_name_prefix="world-map") if workers else None
        try:
            eligible, placements = self._prepare_groups(groups, pool, workers)
        finally:
            if pool is not None:
                pool.shutdown(wait=True, cancel_futures=True)
        self.world_ready = True
        logger.info("Static world ready in %.2fs: %d squares, %d skipped, %d zones, "
                    "%d placements, %d indexed, %d walls, %d water bitsets",
                    perf_counter() - start, eligible, len(groups) - eligible, self.collision.zone_count,
                    placements, len(self.loc_angles), len(self.static_locs), len(self._water_tiles))

    def _prepare_groups(self, groups, pool, workers):
        index = self._maps_index.group_file_ids
        pending = {}
        failures = []
        logger.info("Preparing static terrain from %d archive 5 groups, workers=%d", len(groups), workers)
        for i, (group, task) in enumerate(self._jobs(groups, pool, workers), 1):
            try:
                source = self._prepare_terrain(group, task)
                if source is not None:
                    pending[group] = source
                    del source
                elif _static_square(*divmod(group, 256)) and len(index[group]) != _NON_MAP_FILES:
                    raise MapDataError("indexed terrain was skipped")
            except (ValueError, OSError) as exc:
                failures.append(f"terrain 5/{group}: {exc}")
            if i % 500 == 0 or i == len(groups):
                logger.info("Terrain %d/%d groups, %d errors", i, len(groups), len(failures))

        # Keep only encoded scenery, plane-1 flags and final water bitsets.
        # Release each source as its turn arrives. Decoded placements stay local.
        eligible = len(pending)
        placements = 0
        for i, (group, task) in enumerate(self._jobs(tuple(pending), pool, workers, pending), 1):
            try:
                placements += self._prepare_scenery(group, pending.pop(group), task)
                if not self.is_square_ready(*divmod(group, 256)):
                    raise MapDataError("square did not reach readiness")
            except (ValueError, OSError) as exc:
                failures.append(f"scenery 5/{group}: {exc}")
            if i % 500 == 0 or i == eligible:
                logger.info("Scenery %d/%d squares, %d errors", i, eligible, len(failures))

        if failures:
            raise WorldPreparationError(
                f"Static world incomplete ({len(failures)} failures): " + "; ".join(failures[:10]))
        if not eligible or len(self._loaded_squares) != eligible:
            raise WorldPreparationError(f"Invalid static coverage: {len(self._loaded_squares)}/{eligible}")
        return eligible, placements

    def _jobs(self, groups, pool, workers, pending=None):
        if pool is None:
            for group in groups:
                yield group, None
            return

        queue = deque()
        for group in groups:
            task = self._submit(pool, group, pending)
            queue.append((group, task))
            if len(queue) == JOBS_PER_WORKER * workers:
                yield queue.popleft()
        while queue:
            yield queue.popleft()

    def _submit(self, pool, group, pending):
        # CacheStore shares seek positions. Only the coordinator reads it.
        # Definitions have been loaded in full and stay read-only until join.
        if pending is not None:
            return pool.submit(_build_scenery, divmod(group, 256), pending[group],
                               self._apply_locs, self._loc_types)
        try:
            buffer = self._terrain_buffer(group)
        except (ValueError, OSError) as exc:
            # Report read failures alongside decode failures in archive order.
            task = Future()
            task.set_exception(exc.with_traceback(None))
            return task
        if buffer is None:
            task = Future()
            task.set_result(None)
            return task
        return pool.submit(_build_terrain, buffer, self._apply_terrain)

    def _terrain_buffer(self, group):
        if not 0 <= group <= 0xffff:
            raise MapDataError("outside packed coordinates")
        return self.read_map_buffer(*divmod(group, 256))

    def _prepare_terrain(self, group, task=None):
        if task is None:
            buffer = self._terrain_buffer(group)
            if buffer is None:
                return None
            return _terrain_data(buffer, self.collision, self._apply_terrain)
        result = task.result()
        if result is None:
            return None
        collision, source = result
        self.collision.merge_static(collision)
        return source

    def _prepare_scenery(self, group, source, task=None):
        key = divmod(group, 256)
        if task is not None:
            collision, square, count = task.result()
            self._complete_square(key, collision, square, source.water)
            return count
        locs = _decode_scenery(*key, source.scenery)
        return self._place_square(key, source.bridges, locs, source.water, CollisionFlagMap())

    def is_square_ready(self, mx, mz) -> bool:
        """A neighbour's wall may allocate collision here before this square is ready."""
        return (mx, mz) in self._loaded_squares

    def load_square(self, mx, mz) -> bool:
        """Single-square entry point for partial-cache tools and tests."""
        if self.is_square_ready(mx, mz):
            return True
        if self.world_ready:
            return False
        buffer = self.read_map_buffer(mx, mz)
        if buffer is None:
            return False
        self.apply_square(decode_map(buffer))
        return True

    def apply_square(self, decoded: DecodedMap) -> int:
        """Construct one square privately. Return the number of placements applied."""
        key = decoded.mx, decoded.mz
        if key in self._loaded_squares:
            return 0
        if not _static_square(*key) or len(decoded.tiles) != LEVEL_COUNT * MAP_SQUARE_SIZE ** 2:
            raise MapDataError(f"Invalid decoded map {key}")
        collision = CollisionFlagMap()
        self._apply_terrain(*key, decoded.tiles, collision)
        bridges = memoryview(decoded.tiles)[_PLANE_SIZE:2 * _PLANE_SIZE]
        return self._place_square(key, bridges, decoded.locs, decoded.water, collision)

    def _place_square(self, key, bridges, locs, water, collision):
        square, count = _stage_locs(key, bridges, locs, collision, self._apply_locs, self._get_loc_type)
        self._complete_square(key, collision, square, water)
        return count

    def _complete_square(self, key, collision, square, water):
        """Publish to the shared views on the world thread, with readiness last."""
        try:
            if square is not None:
                self._loc_squares[key] = square
                self.loc_angles.register(key, square)
                self.static_locs.register(key, square)
            if water:
                self._water_tiles[key] = water
            self.collision.merge_static(collision)
        except BaseException:
            self._water_tiles.pop(key, None)
            self._loc_squares.pop(key, None)
            self.loc_angles.unregister(key)
            self.static_locs.unregister(key)
            raise
        self._loaded_squares.add(key)

    def is_water(self, x, z, level):
        if level != 0:
            return False
        water_tiles = self._water_tiles.get((x >> 6, z >> 6))
        if water_tiles is None:
            return False
        idx = ((x & 63) << 6) | (z & 63)
        return bool(water_tiles[idx >> 3] & (1 << (idx & 7)))

    @staticmethod
    def _apply_terrain(mx, mz, tiles, collision):
        base_x, base_z = mx * MAP_SQUARE_SIZE, mz * MAP_SQUARE_SIZE
        bridges = memoryview(tiles)[_PLANE_SIZE:2 * _PLANE_SIZE]
        count = 0
        for level in range(LEVEL_COUNT):
            for x in range(MAP_SQUARE_SIZE):
                for z in range(MAP_SQUARE_SIZE):
                    flags = _tile_at(tiles, x, z, level)
                    if flags == 0:
                        continue

                    mask = 0
                    if flags & TILE_BLOCK_MAP_SQUARE:
                        mask |= BLOCK_WALK
                    if flags & TILE_REMOVE_ROOFS:
                        mask |= ROOF

                    abs_x = base_x + x
                    abs_z = base_z + z
                    resolved_level = _resolve_level(bridges, x, z, level)
                    if resolved_level >= 0:
                        collision.set(abs_x, abs_z, resolved_level, mask)
                        count += 1
        return count

    @staticmethod
    def _apply_locs(key, bridges, locs, collision, square, lookup):
        base_x, base_z = key[0] * MAP_SQUARE_SIZE, key[1] * MAP_SQUARE_SIZE
        positions = {}
        count = missing = 0
        for loc_id, local_x, local_z, level, shape, angle in locs:
            loc_type = lookup(loc_id)
            if loc_type is None:
                missing += 1
                continue

            visual_level = _resolve_level(bridges, local_x, local_z, level)
            if visual_level < 0:
                continue

            abs_x = base_x + local_x
            abs_z = base_z + local_z

            toggle_loc(
                collision, abs_x, abs_z, visual_level,
                width=loc_type["width"],
                length=loc_type["length"],
                shape=shape,
                angle=angle,
                block_walk=loc_type["block_walk"],
                block_range=loc_type["block_range"],
                break_route_finding=loc_type["break_route_finding"],
                add=True,
            )
            # Every placement contributes collision, even when its lookup
            # key already exists. Only the packed index coalesces duplicates.
            square.add(positions, local_x, local_z, visual_level, loc_id, shape, angle)
            count += 1
        return count, missing

    def load_area(self, center_x, center_z, radius=80):
        """Partial-cache tools can still request a region before world preparation."""
        if self.world_ready:
            return
        loaded = 0
        for mx in range((center_x - radius) >> 6, ((center_x + radius) >> 6) + 1):
            for mz in range((center_z - radius) >> 6, ((center_z + radius) >> 6) + 1):
                if not self.is_square_ready(mx, mz) and self.load_square(mx, mz):
                    loaded += 1
        if loaded:
            logger.info(
                f"Loaded {loaded} mapsquares around ({center_x},{center_z}), "
                f"{self.collision.zone_count} zones allocated"
            )

    def nearby_loc_keys(self, x, z, level, radius):
        """Static placement keys from the overlapping world squares."""
        min_x, max_x, min_z, max_z = x - radius, x + radius, z - radius, z + radius
        for mx in range(min_x >> 6, (max_x >> 6) + 1):
            for mz in range(min_z >> 6, (max_z >> 6) + 1):
                square = self._loc_squares.get((mx, mz))
                if square is not None:
                    yield from square.nearby(mx, mz, level, min_x, min_z, max_x, max_z)

    def can_travel(self, level, x, z, dx, dz, extra_flag=0):
        return can_travel(self.collision, level, x, z, dx, dz, extra_flag=extra_flag)

    def find_path(self, level, src_x, src_z, dest_x, dest_z,
                  dest_width=1, dest_length=1,
                  loc_shape=-1, loc_angle=0, block_access_flags=0):
        """
        Find a path from src to dest.
        Returns list of (x, z) waypoints (excluding start).

        For loc interactions, pass the loc's placed shape/angle and
        type's width/length/forceApproachFlags so the BFS uses
        ReachStrategy instead of a simple coordinate match.

        For NPC interactions, pass dest_width=dest_length=npc.size
        and loc_shape=-2 (exclusive rectangle strategy).

        For plain map clicks, defaults give the original behavior.
        """
        logger.info(
            f"find_path({src_x},{src_z})→({dest_x},{dest_z}) level={level} "
            f"dest={dest_width}x{dest_length} shape={loc_shape} "
            f"angle={loc_angle} access={block_access_flags}"
        )

        waypoints, alternative, success = find_route(
            self.collision, level, src_x, src_z, dest_x, dest_z,
            dest_width=dest_width, dest_length=dest_length,
            loc_shape=loc_shape, loc_angle=loc_angle,
            block_access_flags=block_access_flags,
        )

        logger.info(
            f"find_path result: {len(waypoints)} waypoints, "
            f"alt={alternative}, success={success}, "
            f"first3={waypoints[:3]}"
        )

        return waypoints
