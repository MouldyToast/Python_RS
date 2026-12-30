export const HEIGHT_MAP_GLSL = `
uniform highp isampler2DArray u_heightMap;
uniform int u_sceneBorderSize;

int heightMapTexel(ivec2 tile, uint layer) {
    ivec2 texel = clamp(tile + u_sceneBorderSize, ivec2(0), textureSize(u_heightMap, 0).xy - 1);
    return texelFetch(u_heightMap, ivec3(texel, int(layer)), 0).r;
}
const int tileSize = 128;

int getTileHeight(int x, int z, uint plane) {
    return heightMapTexel(ivec2(x, z), plane) * 8;
}

// Height interpolation that matches the terrain mesh surface.
//
// The terrain is triangulated per-tile along one of two diagonals depending
// on tile shape/rotation. Since that data isn't available in the shader we
// compute the height for BOTH possible diagonal splits and take the maximum.
// This guarantees objects sit at or above the rendered terrain surface
// regardless of the actual diagonal — a small upward bias on mismatched
// tiles is far less noticeable than clipping underground.
float getHeightInterp(vec2 pos, uint plane) {
    vec2 tilePos = pos / float(tileSize);
    ivec2 tile = ivec2(floor(tilePos));
    vec2 offset = fract(tilePos);
    float hSW = float(getTileHeight(tile.x, tile.y, plane));
    float hSE = float(getTileHeight(tile.x + 1, tile.y, plane));
    float hNW = float(getTileHeight(tile.x, tile.y + 1, plane));
    float hNE = float(getTileHeight(tile.x + 1, tile.y + 1, plane));

    // SE-NW diagonal (offset.x + offset.y = 1)
    // Keep fractional terrain heights between vertices.
    float h0;
    if (offset.x + offset.y <= 1.0) {
        h0 = hSW + (hSE - hSW) * offset.x + (hNW - hSW) * offset.y;
    } else {
        h0 = hNE + (hNW - hNE) * (1.0 - offset.x) + (hSE - hNE) * (1.0 - offset.y);
    }

    // SW-NE diagonal (offset.x = offset.y)
    float h1;
    if (offset.x <= offset.y) {
        h1 = hSW + (hNW - hSW) * offset.y + (hNE - hNW) * offset.x;
    } else {
        h1 = hSW + (hSE - hSW) * offset.x + (hNE - hSE) * offset.y;
    }

    return max(h0, h1);
}

// Low two bits are the actor surface kind. Higher bits describe the camera triangles.
int getTileSurface(int x, int z, uint plane) {
    return heightMapTexel(ivec2(x, z), plane + 4u) & 3;
}

// The ground of one tile at offset (0-1 across it), from its corners (SW, SE, NW, NE), as the
// native getTileHeight: on a plain tile the two triangles it is drawn with (split south-east to
// north-west), otherwise the smooth blend of its four corners.
float actorTileHeight(vec4 h, int surface, vec2 offset) {
    if (surface == 1) {
        return offset.x + offset.y <= 1.0
            ? h.x + (h.y - h.x) * offset.x + (h.z - h.x) * offset.y
            : h.w + (h.z - h.w) * (1.0 - offset.x) + (h.y - h.w) * (1.0 - offset.y);
    }
    return mix(mix(h.x, h.y, offset.x), mix(h.z, h.w, offset.x), offset.y);
}

vec4 getTileCornerHeights(ivec2 tile, uint plane) {
    return vec4(
        float(getTileHeight(tile.x, tile.y, plane)),
        float(getTileHeight(tile.x + 1, tile.y, plane)),
        float(getTileHeight(tile.x, tile.y + 1, plane)),
        float(getTileHeight(tile.x + 1, tile.y + 1, plane)));
}

// The ground under one point, for an actor.
float getActorHeightInterp(vec2 pos, uint plane) {
    vec2 tilePos = pos / float(tileSize);
    ivec2 tile = ivec2(floor(tilePos));
    return actorTileHeight(getTileCornerHeights(tile, plane), getTileSurface(tile.x, tile.y, plane), fract(tilePos));
}

// Where an actor stands, as the native getMinTileHeightInRadius: on the highest ground under
// its footprint. That is its centre, the four points halfSize units out on each diagonal, and
// every tile corner inside that square. On a slope it stands on the high side, clear of the
// ground under its centre. halfSize 0 is the ground under the centre alone.
float getActorFootprintHeight(vec2 pos, uint plane, float halfSize) {
    if (halfSize < 0.5) {
        return getActorHeightInterp(pos, plane);
    }
    vec2 low = (pos - halfSize) / float(tileSize);
    vec2 high = (pos + halfSize) / float(tileSize);
    ivec2 lowTile = ivec2(floor(low));
    ivec2 highTile = ivec2(floor(high));
    if (lowTile == highTile) {
        // The whole footprint is on one tile: its corners serve all five points.
        vec4 h = getTileCornerHeights(lowTile, plane);
        int surface = getTileSurface(lowTile.x, lowTile.y, plane);
        vec2 a = fract(low);
        vec2 b = fract(high);
        float height = actorTileHeight(h, surface, fract(pos / float(tileSize)));
        height = max(height, actorTileHeight(h, surface, a));
        height = max(height, actorTileHeight(h, surface, vec2(a.x, b.y)));
        height = max(height, actorTileHeight(h, surface, vec2(b.x, a.y)));
        return max(height, actorTileHeight(h, surface, b));
    }
    float height = getActorHeightInterp(pos, plane);
    height = max(height, getActorHeightInterp(pos + vec2(-halfSize, -halfSize), plane));
    height = max(height, getActorHeightInterp(pos + vec2(-halfSize, halfSize), plane));
    height = max(height, getActorHeightInterp(pos + vec2(halfSize, -halfSize), plane));
    height = max(height, getActorHeightInterp(pos + vec2(halfSize, halfSize), plane));
    for (int x = lowTile.x + 1; x <= highTile.x; x++) {
        for (int z = lowTile.y + 1; z <= highTile.y; z++) {
            height = max(height, float(getTileHeight(x, z, plane)));
        }
    }
    return height;
}

// Local positions are in cache units with upward Y. March along the same
// perspective ray as TSPS, then project the crossing for its depth alone.
float actorFloorY(vec2 xz, uint plane, float groundOffset) {
    return getHeightInterp(xz, plane) + groundOffset;
}

const float ACTOR_FLOOR_MARCH_STEP = 8.0;
const int ACTOR_FLOOR_MARCH_STEPS = 128;
const int ACTOR_FLOOR_BISECTIONS = 6;

vec3 actorFloorViewPos(vec3 localPos, vec3 eye, uint plane, float groundOffset) {
    if (localPos.y >= actorFloorY(localPos.xz, plane, groundOffset)) {
        return localPos;
    }
    vec3 ray = eye - localPos;
    float stepT = ACTOR_FLOOR_MARCH_STEP / max(length(ray), 0.001);
    float maxT = 0.999;
    float under = 0.0;
    float over = -1.0;
    for (int i = 1; i <= ACTOR_FLOOR_MARCH_STEPS; i++) {
        float t = min(float(i) * stepT, maxT);
        vec3 p = localPos + ray * t;
        if (p.y >= actorFloorY(p.xz, plane, groundOffset)) {
            over = t;
            break;
        }
        under = t;
        if (t >= maxT) {
            break;
        }
    }
    if (over < 0.0) {
        return localPos;
    }
    for (int i = 0; i < ACTOR_FLOOR_BISECTIONS; i++) {
        float mid = 0.5 * (under + over);
        vec3 p = localPos + ray * mid;
        if (p.y >= actorFloorY(p.xz, plane, groundOffset)) {
            over = mid;
        } else {
            under = mid;
        }
    }
    return localPos + ray * over;
}
`;
