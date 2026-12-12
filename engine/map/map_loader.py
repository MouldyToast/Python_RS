"""
Game map loader — terrain decoders, loc decoders, LocType config, and the
GameMapLoader orchestrator.

Ported from rsmod GameMapDecoder.kt, MapTileDecoder.kt, MapLocListDecoder.kt,
LocTypeDecoder.kt.
"""
import asyncio
import struct
import logging

from api.cache.cache_store import (
    ArchiveIndex, CacheStore, decompress, split_group_files,
    read_short_smart, read_incr_short_smart, decompress_xtea,
)
from engine.routefinder.collision_flags import (
    TILE_BLOCK_MAP_SQUARE, TILE_LINK_BELOW, TILE_REMOVE_ROOFS, TILE_COLOURED,
    BLOCK_WALK, ROOF,
    MAP_SQUARE_SIZE, LEVEL_COUNT,
)
from engine.routefinder.collision_map import CollisionFlagMap, CollisionFlagPatch
from engine.routefinder.loc_collision import toggle_loc
from engine.game.step_validator import can_travel
from engine.routefinder.route_finding import find_route

logger = logging.getLogger("rsprox.maploader")


# ============================================================================
# Terrain tile decoder — ported from rsmod MapTileDecoder.kt
# ============================================================================

def decode_terrain(data):
    """
    Decode an m{rx}_{rz} terrain file.
    Returns a bytearray of size LEVEL_COUNT * 64 * 64 with tile flags.
    Index: (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)

    Opcodes are 2-byte unsigned shorts (confirmed by raw cache data:
    0081=underlay, 0001=height, etc.). Overlay IDs are also 2-byte shorts.
    Matches rsmod MapTileDecoder.decode(InlineByteBuf).
    """
    tiles = bytearray(LEVEL_COUNT * MAP_SQUARE_SIZE * MAP_SQUARE_SIZE)
    pos = 0
    for level in range(LEVEL_COUNT):
        for x in range(MAP_SQUARE_SIZE):
            for z in range(MAP_SQUARE_SIZE):
                while pos + 1 < len(data):
                    opcode = struct.unpack_from(">H", data, pos)[0]
                    pos += 2
                    if opcode == 0:
                        break
                    elif opcode == 1:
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
    return tiles


def _tile_at(tiles, x, z, level):
    """Get tile flags from the terrain tile array."""
    idx = (z & 0x3F) | ((x & 0x3F) << 6) | ((level & 0x3) << 12)
    return tiles[idx]


# ============================================================================
# Loc list decoder — ported from rsmod MapLocListDecoder.kt
# ============================================================================

def decode_locs(data):
    """
    Decode an l{rx}_{rz} loc file (after XTEA decryption + decompression).
    Returns list of (loc_id, local_x, local_z, level, shape, angle).
    """
    locs = []
    pos = 0
    curr_loc_id = -1

    while pos < len(data):
        offset, pos = read_incr_short_smart(data, pos)
        if offset == 0:
            break
        curr_loc_id += offset

        local_coords = 0
        while pos < len(data):
            diff, pos = read_short_smart(data, pos)
            if diff == 0:
                break
            local_coords += diff - 1

            attribs = data[pos]; pos += 1
            shape = attribs >> 2
            angle = attribs & 0x3
            local_z = local_coords & 0x3F
            local_x = (local_coords >> 6) & 0x3F
            level = (local_coords >> 12) & 0x3
            locs.append((curr_loc_id, local_x, local_z, level, shape, angle))

    return locs


# ============================================================================
# LocType config loader — ported from rsmod LocTypeDecoder.kt
# ============================================================================

def _decode_loc_type(data):
    """
    Decode a single loc type definition. Returns a dict with
    collision-relevant fields only:
      width, length, blockWalk, blockRange, breakRouteFinding
    """
    # Defaults from rsmod LocTypeBuilder.kt
    width = 1
    length = 1
    block_walk = 2       # DEFAULT_BLOCK_WALK
    block_range = True   # DEFAULT_BLOCK_RANGE
    break_route_finding = False
    force_approach_flags = 0

    pos = 0
    while pos < len(data):
        code = data[pos]; pos += 1
        if code == 0:
            break
        elif code == 1:
            count = data[pos]; pos += 1
            pos += count * 3  # model (u2) + shape (u1) each
        elif code == 2:
            # name: null-terminated string
            while pos < len(data) and data[pos] != 0:
                pos += 1
            pos += 1  # skip null
        elif code == 3:
            # desc: null-terminated string
            while pos < len(data) and data[pos] != 0:
                pos += 1
            pos += 1
        elif code == 5:
            count = data[pos]; pos += 1
            pos += count * 2  # models only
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
            # op[code-30]: null-terminated string
            while pos < len(data) and data[pos] != 0:
                pos += 1
            pos += 1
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
        elif code in (77, 92):
            pos += 2  # multiVarBit
            pos += 2  # multiVarp
            if code == 92:
                pos += 2  # defaultLoc
            count = data[pos]; pos += 1
            pos += (count + 1) * 2  # multiLoc entries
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
    }


def load_loc_types(cache):
    """
    Load all LocType configs from cache archive 2, group 6.
    Returns {loc_id: {width, length, block_walk, block_range, break_route_finding}}.
    """
    ARCHIVE_CONFIG = 2
    GROUP_LOC = 6

    index = ArchiveIndex.parse(cache, ARCHIVE_CONFIG)
    file_ids = index.group_file_ids.get(GROUP_LOC, [])
    if not file_ids:
        logger.warning("No loc type files found in archive 2 group 6")
        return {}

    raw = cache.read_group(ARCHIVE_CONFIG, GROUP_LOC)
    if raw is None:
        logger.warning("Failed to read loc type group from cache")
        return {}

    data = decompress(raw)
    if data is None:
        logger.warning("Failed to decompress loc type group")
        return {}

    files = split_group_files(data, file_ids)
    logger.info(f"Splitting loc type group: {len(files)} files from {len(file_ids)} IDs")

    loc_types = {}
    for file_id, file_data in files.items():
        if file_data:
            loc_types[file_id] = _decode_loc_type(file_data)

    logger.info(f"Loaded {len(loc_types)} loc type configs")
    return loc_types


# ============================================================================
# GameMapLoader — orchestrator
# ============================================================================

class GameMapLoader:
    """
    Loads terrain and loc data from cache to build the collision map.
    Follows rsmod GameMapDecoder.decodeAll() pattern.
    """

    PREPARED_LIMIT = 32

    def __init__(self, cache, xtea_store=None):
        self._cache = cache
        self._xtea_store = xtea_store
        self._maps_index = ArchiveIndex.parse(cache, 5)  # archive 5 = MAPS
        self._loc_types = None  # lazy load
        self._loaded_squares = set()
        self._prepared_squares = {}
        self._prefetch_task = None
        self.collision = CollisionFlagMap()
        # Static loc index: (abs_x, abs_z, level) → {id, shape, angle}
        # Used by LocWorld to look up door shape/angle on first click.
        # Only stores wall shapes (0-3, 9) to keep the dict small.
        self.static_locs = {}
        # Placed loc angles: (abs_x, abs_z, level, loc_id) → angle int.
        # Broader than static_locs (all shapes, not just walls).  Used by
        # transition handlers (staircases) that need the placed rotation.
        self.loc_angles = {}
        # NPC spawns decoded from mapsquare FILE 2, consumed by
        # NpcWorld.sync_spawns(): [(square_key, npc_id, x, z, level)]
        self.npc_spawns = []
        logger.info(
            f"Maps index: {len(self._maps_index.group_file_ids)} groups, "
            f"has_names={'yes' if self._maps_index.name_to_group else 'no'}"
        )

    def _ensure_loc_types(self):
        if self._loc_types is None:
            self._loc_types = load_loc_types(self._cache)
        return self._loc_types

    def _get_loc_type(self, loc_id):
        types = self._ensure_loc_types()
        return types.get(loc_id)

    def load_square(self, mx, mz):
        """
        Load a single mapsquare (mx, mz) — terrain + locs.
        mx/mz are mapsquare coordinates (region_x, region_z).

        Archive 5 layout (rev 239, has_names=False):
          Group ID = (mx << 8) | mz
          File 0 = terrain, File 1 = locs
          (File 2 exists but is NOT NPC spawns — the Jagex cache carries
           no spawn data; rsmod packs its own from npcs.toml configs.)
        """
        key = (mx, mz)
        if key in self._loaded_squares:
            return
        if key in self._prepared_squares:
            patch, static_locs, loc_angles = self._prepared_squares.pop(key)
            patch.apply(self.collision)
            self.static_locs.update(static_locs)
            self.loc_angles.update(loc_angles)
        else:
            self._read_square(self._cache, mx, mz, self.collision, self.static_locs, self.loc_angles)
        self._loaded_squares.add(key)

    def _read_square(self, cache, mx, mz, collision, static_locs, loc_angles):
        ms_id = (mx << 8) | mz
        base_x = mx * MAP_SQUARE_SIZE
        base_z = mz * MAP_SQUARE_SIZE

        # Read the entire mapsquare group
        raw = cache.read_group(5, ms_id)
        if raw is None:
            return

        data = decompress(raw)
        if data is None and self._xtea_store is not None:
            xtea_key = self._xtea_store.get(mx, mz)
            if xtea_key != (0, 0, 0, 0):
                data = decompress_xtea(raw, xtea_key)
                if data is not None:
                    logger.info(f"XTEA decrypt OK for mapsquare ({mx},{mz}) group={ms_id}")
        if data is None:
            logger.info(f"Failed to load mapsquare ({mx},{mz}) group={ms_id} raw={'NONE' if raw is None else f'{len(raw)}B'}")
            return

        # Split multi-file group into individual files
        file_ids = self._maps_index.group_file_ids.get(ms_id, [0])
        files = split_group_files(data, file_ids)

        # --- File 0: Terrain ---
        tiles = None
        terrain_data = files.get(0)
        if terrain_data and len(terrain_data) > 0:
            tiles = decode_terrain(terrain_data)
            n = self._apply_terrain(collision, base_x, base_z, tiles)
            logger.debug(f"Terrain ({mx},{mz}): {len(terrain_data)}B, {n} tiles applied")

        # --- File 1: Locs ---
        loc_data = files.get(1)
        if loc_data and len(loc_data) > 1 and tiles is not None:
            locs = decode_locs(loc_data)
            n = self._apply_locs(collision, static_locs, loc_angles, base_x, base_z, tiles, locs)
            logger.debug(f"Locs ({mx},{mz}): {len(loc_data)}B, {len(locs)} locs, {n} applied")

        # (File 2 intentionally ignored — it is not NPC spawn data.
        #  Spawns load from npc_spawns.json; see extract_rsmod_spawns.py.)

    @staticmethod
    def _apply_terrain(collision, base_x, base_z, tiles):
        """Apply terrain flags to collision map. Matches rsmod putMaps()."""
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
                    resolved_level = level
                    if flags & TILE_LINK_BELOW:
                        resolved_level = level - 1
                    if resolved_level >= 0:
                        collision.set(abs_x, abs_z, resolved_level, mask)
                        count += 1
        return count

    def _apply_locs(self, collision, static_locs, loc_angles, base_x, base_z, tiles, locs):
        """Apply loc collision flags. Matches rsmod putLocs()."""
        count = 0
        for loc_id, local_x, local_z, level, shape, angle in locs:
            loc_type = self._get_loc_type(loc_id)
            if loc_type is None:
                continue

            # Resolve visual level (LINK_BELOW handling)
            tile_flags = _tile_at(tiles, local_x, local_z, level)
            if level < LEVEL_COUNT - 1:
                tile_above = _tile_at(tiles, local_x, local_z, level + 1)
            else:
                tile_above = tile_flags

            if tile_above & TILE_LINK_BELOW:
                resolved_flags = tile_above
            else:
                resolved_flags = tile_flags

            visual_level = level
            if resolved_flags & TILE_LINK_BELOW:
                visual_level = level - 1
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
            # Index wall-shaped locs for door/gate lookups (shapes 0-3, 9)
            # Key includes loc_id so multiple wall locs on the same tile don't
            # overwrite each other (e.g. a door + decorative wall corner).
            if shape in (0, 1, 2, 3, 9):
                static_locs[(abs_x, abs_z, visual_level, loc_id)] = {
                    "id": loc_id, "shape": shape, "angle": angle,
                }
            # Broad placement index for non-wall lookups (transitions,
            # trapdoor shape resolution, etc.).  Stores (shape, angle).
            loc_angles[(abs_x, abs_z, visual_level, loc_id)] = (shape, angle)
            count += 1
        return count

    @staticmethod
    def _area_squares(center_x, center_z, radius):
        for mx in range((center_x - radius) >> 6, ((center_x + radius) >> 6) + 1):
            for mz in range((center_z - radius) >> 6, ((center_z + radius) >> 6) + 1):
                yield mx, mz

    def prefetch_area(self, center_x, center_z, radius=80):
        if self._prefetch_task is not None and not self._prefetch_task.done():
            return
        missing = [key for key in self._area_squares(center_x, center_z, radius)
                   if 0 <= key[0] <= 255 and 0 <= key[1] <= 255
                   if key not in self._loaded_squares and key not in self._prepared_squares]
        if not missing:
            return
        self._ensure_loc_types()
        self._prefetch_task = asyncio.create_task(self._prefetch(missing))

    def _prepare_squares(self, keys):
        # CacheStore uses seek/read pairs. The worker owns independent file handles.
        cache = CacheStore(self._cache.cache_dir)
        cache.group_cache_budget = 0
        prepared = {}
        try:
            for mx, mz in keys:
                patch, static_locs, loc_angles = CollisionFlagPatch(), {}, {}
                self._read_square(cache, mx, mz, patch, static_locs, loc_angles)
                prepared[mx, mz] = patch, static_locs, loc_angles
        finally:
            cache.close()
        return prepared

    async def _prefetch(self, keys):
        try:
            prepared = await asyncio.to_thread(self._prepare_squares, keys)
        except Exception:
            logger.exception("Could not prepare upcoming collision squares")
            return
        for key, square in prepared.items():
            if key not in self._loaded_squares:
                self._prepared_squares[key] = square
        while len(self._prepared_squares) > self.PREPARED_LIMIT:
            self._prepared_squares.pop(next(iter(self._prepared_squares)))

    async def finish_prefetch(self):
        if self._prefetch_task is not None:
            await self._prefetch_task

    def load_area(self, center_x, center_z, radius=80):
        """Load all mapsquares overlapping a square around the center."""
        loaded = 0
        for key in self._area_squares(center_x, center_z, radius):
            if key not in self._loaded_squares:
                self.load_square(*key)
                loaded += 1
        if loaded:
            logger.info(
                f"Loaded {loaded} mapsquares around ({center_x},{center_z}), "
                f"{self.collision.zone_count} zones allocated"
            )

    def can_travel(self, level, x, z, dx, dz, extra_flag=0):
        """Check if a size-1 entity can step from (x,z) by (dx,dz)."""
        return can_travel(self.collision, level, x, z, dx, dz, extra_flag)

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
