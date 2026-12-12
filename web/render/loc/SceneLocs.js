import { embeddedWallDecorationShift, wallDecorationNudge, wallDecorationOffset } from "../../rs/scene/WallDecorationOffset.js";
import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";
const doorNames = ["door", "gate", "trapdoor", "portcullis", "grill"];
const doorActions = new Set(["open", "close", "unlock", "lock"]);

export function isDoorLocType(locType) {
    if ((locType.seqId ?? -1) !== -1) return false;
    const name = locType.name?.toLowerCase() ?? "";
    return doorNames.some(word => name.includes(word)) ||
        !!locType.actions?.some(action => action && doorActions.has(action.toLowerCase()));
}

export function isDoorLoc(locType, varManager, loader) {
    const shown = locType.transforms && varManager ? locType.transform(varManager, loader) : locType;
    return shown !== undefined && isDoorLocType(shown);
}

export function isRoofLocModelType(modelType) {
    return modelType >= 12 && modelType <= 21;
}

export function getLocPlaneCullLevel(scene, originalLevel, x, z, modelType) {
    const tile = x * 64 + z;
    return getLocPlaneCullLevelForFlags(originalLevel, modelType, level => scene.planes[level]?.renderFlags?.[tile]);
}

export function getLocPlaneCullLevelForFlags(originalLevel, modelType, flagsAt) {
    const bridge = !!(flagsAt(1) & 2);
    const level = bridge ? Math.max(0, originalLevel - 1) : originalLevel;
    const flags = flagsAt(level) ?? 0;
    const basePlaneCullLevel = flags & 8 ? 0 : bridge && level > 0 ? level - 1 : level;
    if (!isRoofLocModelType(modelType)) return basePlaneCullLevel;
    const baseTarget = level <= 1 ? level + 1 : level;
    return Math.max(basePlaneCullLevel, baseTarget, originalLevel);
}

export function isLowDetail(plane, x, z, type, shape) {
    const tile = x * 64 + z;
    const [color, texture, overlayShape, rotation] = plane.overlays?.[tile] ?? [null, null, -1, 0];
    const underlay = plane.colors?.[tile] != null || plane.floorTextures?.[tile] != null;
    return isLowDetailLoc(type, shape, plane.renderFlags?.[tile], () =>
        TILE_FACES[overlayShape + 1][rotation].every(face =>
            face.overlay ? color != null || texture != null : underlay));
}

function isLowDetailLoc(type, shape, flags, hasFloor) {
    if (shape === 22 && type.interactive === false && type.clipType !== 1 && !type.obstructsGround) {
        return hasFloor();
    }
    const decoration = shape >= 4 && shape <= 8;
    return !!(type.interactive && (shape === 10 || shape === 11 || decoration) && (flags & 4));
}

export function isLowDetailInstanceLoc(scene, loc, type, materials) {
    const {x, y, type: shape, heightLevel: level} = loc;
    return isLowDetailLoc(type, shape, scene.tileRenderFlags[level][x][y], () => {
        const under = materials?.underlays[scene.tileUnderlays[level][x][y] - 1];
        const over = materials?.overlays[(scene.tileOverlays[level][x][y] & 32767) - 1];
        const modelShape = over ? scene.tileShapes[level][x][y] + 1 : 0;
        return TILE_FACES[modelShape][scene.tileRotations[level][x][y]].every(({overlay}) => {
            const material = overlay ? over : under;
            return material?.[0] != null || material?.[1] != null;
        });
    });
}

// TSPS plants roof geometry in the low nibble and attaches walls, decorations
// and other locs to the high nibble of each covered world tile.
export function markRoofGeometry(roofLocPlanes, sceneModel, shape, width = 1, length = 1) {
    const {planeCullLevel, roofTile} = sceneModel;
    if (!roofLocPlanes || !roofTile || planeCullLevel <= 0) return;
    const [x, z] = roofTile;
    const bit = 1 << (planeCullLevel + (isRoofLocModelType(shape) ? 0 : 4));
    for (let tz = Math.max(z, 0); tz < Math.min(z + length, 64); tz++) {
        for (let tx = Math.max(x, 0); tx < Math.min(x + width, 64); tx++) {
            roofLocPlanes[tz * 64 + tx] |= bit;
        }
    }
}


// The instance adapter stores map planes before Scene.setLinkBelow. At maxLevel
// 3 the higher bridge replicas own the original locs; later additions stay on
// the shifted tiles. Keep the original plane for heights and model data.
export function getSceneLocs(scene) {
    const tiles = new Map();
    for (const loc of scene.locations) {
        const key = (loc.level * scene.sizeX + loc.x) * scene.sizeY + loc.y;
        let tile = tiles.get(key);
        if (!tile) tiles.set(key, tile = {locs: []});
        if (loc.type <= 3) tile.wall = loc;
        else if (loc.type <= 8) tile.decoration = loc;
        else if (loc.type === 22) tile.floor = loc;
        else tile.locs.push(loc);
    }
    const result = new Map();
    for (const tile of tiles.values()) {
        const diagonal = tile.locs.find(loc => loc.type === 9);
        const displacement = loc => scene.locTypeLoader.load(loc.id).decorDisplacement ?? 16;
        for (const loc of [tile.floor, tile.wall, tile.decoration, ...tile.locs]) {
            if (!loc) continue;
            const {x, y, type, rotation, heightLevel} = loc;
            if (type === 22 && heightLevel > 0 && !scene.tileUnderlays[heightLevel][x][y] &&
                !scene.tileOverlays[heightLevel][x][y]) continue;
            const flags = level => scene.tileRenderFlags[level][x][y];
            const bridge = !!(flags(1) & 2);
            const logicalLevel = Math.max(0, heightLevel - Number(bridge));
            const replica = bridge && heightLevel >= 2 && !loc.added;
            const tileLevel = replica ? heightLevel : logicalLevel;
            const basePlane = (flags(replica ? 0 : tileLevel) | flags(tileLevel)) & 8
                ? 0 : Math.max(0, tileLevel - Number(bridge));
            const planeCullLevel = isRoofLocModelType(type)
                ? Math.max(basePlane, heightLevel <= 1 ? heightLevel + 1 : heightLevel) : basePlane;
            const multiTile = type === 10 || type === 11;
            const width = multiTile ? loc.sizeX : 1, length = multiTile ? loc.sizeY : 1;
            const decoration = type >= 4 && type <= 8;
            const shift = decoration ? embeddedWallDecorationShift(type, rotation, diagonal &&
                {rotation: diagonal.rotation, displacement: displacement(diagonal)}) : [0, 0];
            const nudge = decoration ? wallDecorationNudge(type, rotation) : [0, 0];
            const [dx, dz] = decoration ? wallDecorationOffset(type, rotation, tile.wall ? displacement(tile.wall) : 16) : [0, 0];
            result.set(loc, {logicalLevel, planeCullLevel, width, length,
                priority: type === 22 ? 3 : decoration ? 10 : 1,
                sceneX: (x << 7) + (width << 6) + shift[0] + nudge[0],
                sceneZ: (y << 7) + (length << 6) + shift[1] + nudge[1], dx, dz});
        }
    }
    return result;
}
