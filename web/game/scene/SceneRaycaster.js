// World picking follows TSPS SceneRaycaster.ts.
import { getPerformancePolicy } from "../performance/PerformancePolicy.js";
import { inverseViewModelRay, rayIntersectsBox } from "../math/Raycast.js";
import { mapAreaAt, squareVisibility } from "../../render/MapAreas.js";
import { InteractType } from "../../render/InteractType.js";
import { sampleLocVertexHeight } from "./BridgeHeightSampler.js";

import { resolveHeightSamplePlaneForLocal, resolveInteractionPlaneForLocal } from "./PlaneResolver.js";
import { SceneBuilder } from "../../rs/scene/SceneBuilder.js";
import { Scene } from "../../rs/scene/Scene.js";
import { LocModelLoader } from "../../rs/config/loctype/LocModelLoader.js";
import { wallDecorationOffset } from "../../rs/scene/WallDecorationOffset.js";
import { npcTypeHasModel } from "../../rs/config/npctype/NpcType.js";
import { getLocPlaneCullLevelForFlags } from "../../render/loc/SceneLocs.js";
import { roofRangeVisible } from "../../render/RoofCutaway.js";
import { MAX_LEVELS } from "./TileSurface.js";

const MODEL_WORLD_SCALE = 1 / 128;
const LOC_SEARCH_RANGE = 6;
const PLAYER_PICK_HALF_SIZE = 40 / 128;

function addStackedActor(stacks, hit, x, z, level) {
    if (x % 1 !== 0.5 || z % 1 !== 0.5) return;
    const key = `${hit.worldViewId ?? -1},${x},${z},${level}`;
    if (!stacks.has(key)) stacks.set(key, []);
    stacks.get(key).push(hit);
    hit.stackKey = key;
}

function mouseFrame(ray, focalPx) {
    const [ox, oy, oz] = ray.eye;
    const [dx, dy, dz] = ray.direction;
    const horizontal = Math.hypot(dx, dz);
    const rx = horizontal > 1e-6 ? -dz / horizontal : 1;
    const rz = horizontal > 1e-6 ? dx / horizontal : 0;
    return {ox, oy, oz, dx, dy, dz, rx, rz,
        ux: -rz * dy, uy: rz * dx - rx * dz, uz: rx * dy, pad: 5 / focalPx};
}

function projectToMouseFrame(frame, x, y, z, out, index) {
    const {ox, oy, oz, dx, dy, dz, rx, rz, ux, uy, uz} = frame;
    x -= ox;
    y -= oy;
    z -= oz;
    const depth = x * dx + y * dy + z * dz;
    out[index] = (x * rx + z * rz) / depth;
    out[index + 1] = (x * ux + y * uy + z * uz) / depth;
    out[index + 2] = depth;
}

function paddedFaceDepth(projected, pad, a, b, c) {
    const ax = projected[a], ay = projected[a + 1], az = projected[a + 2];
    const bx = projected[b], by = projected[b + 1], bz = projected[b + 2];
    const cx = projected[c], cy = projected[c + 1], cz = projected[c + 2];
    if (az <= 0 || bz <= 0 || cz <= 0 ||
        Math.min(ax, bx, cx) > pad || Math.max(ax, bx, cx) < -pad ||
        Math.min(ay, by, cy) > pad || Math.max(ay, by, cy) < -pad) return;
    return (az + bz + cz) / 3;
}

export class SceneRaycaster {
    projected = new Float32Array(0);
    locModelMeshCache = new Map();
    contourPlanes = new WeakMap();
    readyLocModelMeshes = new WeakMap();
    animatedLocIndex = new WeakMap();

    constructor(mapManager, osrsClient) {
        this.mapManager = mapManager;
        this.osrsClient = osrsClient;
    }

    clearCache() {
        this.locModelMeshCache.clear();
        this.contourPlanes = new WeakMap();
        this.interactLocModelLoader?.clearCache();
        this.interactLocModelLoader = undefined;
    }

    drawDistance() {
        const explicit = getPerformancePolicy().explicitDrawDistance;
        return explicit === null ? this.osrsClient.renderDistance : Math.max(25, Math.min(90, explicit));
    }

    getWorldEntityAdjustedRay(ray, square) {
        const transform = this.worldEntityTransformProvider?.(square);
        if (!transform) return;
        const {view, modelView, originX, originZ} = transform;
        return inverseViewModelRay(ray, view, modelView, originX, originZ);
    }

    async raycast(ray, {focalPx, maxHits = Infinity, basePlane, waitForLocMeshes = true,
        maxDistance = Math.max(32, (this.drawDistance() ?? 25) + 32)}) {
        const length = Math.hypot(...ray.direction);
        if (!length || !Number.isFinite(maxDistance) || maxDistance <= 0) return [];
        ray = {eye: ray.eye, direction: ray.direction.map(value => value / length),
            near: ray.near * length, far: Math.min(ray.far * length, maxDistance)};
        const candidates = [];
        // Resolve forms, placement and animation frames synchronously at the click.
        // Cache 2796 model and pose reads complete asynchronously after this snapshot.
        const resolvedLocTypes = new Map();
        const hits = [];
        const actorStacks = new Map();
        const npcsByMap = this.npcCandidatesProvider?.();
        const {visibleMaps, visibleMapCount} = this.mapManager;
        const maps = [...visibleMaps.slice(0, visibleMapCount), ...(this.worldEntityMapsProvider?.() ?? [])];
        const area = this.mapAreaProvider?.();
        const mapRays = new Map();
        for (const square of maps) {
            const effectiveRay = square.worldViewId === undefined ? ray : this.getWorldEntityAdjustedRay(ray, square);
            if (!effectiveRay) continue;
            const x = square.getRenderBaseTileX(), z = square.getRenderBaseTileY();
            const span = square.getLocalTileSpan();
            const box = rayIntersectsBox(effectiveRay, [x, -1000, z], [x + span, 1000, z + span]);
            if (!box) continue;
            const frame = mouseFrame(effectiveRay, focalPx);
            const plane = square.interactionPlane >= 0 ? square.interactionPlane : basePlane;
            mapRays.set(square, {ray: effectiveRay, frame, plane});
            this.traverseMapTiles(square, effectiveRay, box, plane, resolvedLocTypes, candidates, hits, area);
            this.collectNpcHitsForMap(square, effectiveRay, frame, npcsByMap?.get(square), hits, plane, actorStacks);
        }
        this.collectPlayerHits(ray, basePlane, hits, actorStacks, mapRays);
        for (const hit of hits) {
            const stack = actorStacks.get(hit.stackKey);
            if (stack?.length > 1) hit.stackedActors = stack;
        }
        const locHits = await Promise.all(candidates.map(async ({square, locType, parts, hit}) => {
            const {ray, frame} = mapRays.get(square);
            let t;
            for (const {mesh, entityX, entityZ, groundY} of parts) {
                // Like TSPS's streamed model provider, a hover uses resident meshes.
                // A click can still wait for a cold model or pose to resolve.
                const model = waitForLocMeshes ? await mesh : this.readyLocModelMeshes.get(mesh);
                const depth = this.intersectLocModel(ray, frame, model, entityX, entityZ, groundY);
                if (depth !== undefined && (t === undefined || depth < t)) t = depth;
            }
            if (!square.deleted && t !== undefined) return {...hit, t, name: locType.name, actions: locType.actions};
        }));
        hits.push(...locHits.filter(Boolean));
        hits.sort((a, b) => a.t - b.t);
        if (hits.length > maxHits) hits.length = maxHits;
        return hits;
    }

    pickRoofHover(ray, maxDistance = ray.far) {
        const length = Math.hypot(...ray.direction);
        if (!length) return;
        const focalPx = ray.focalPx;
        ray = {...ray, direction: ray.direction.map(value => value / length),
            near: ray.near * length, far: Math.min(ray.far, maxDistance) * length};
        if (ray.far < ray.near) return;
        const frame = mouseFrame(ray, focalPx);
        const candidates = [];
        const resolvedLocTypes = new Map();
        const area = this.mapAreaProvider?.();
        const {visibleMaps, visibleMapCount, worldEntityMapIds} = this.mapManager;
        for (let i = 0; i < visibleMapCount; i++) {
            const square = visibleMaps[i];
            if (square.farOnly || square.interactionPlane >= 0 || worldEntityMapIds?.has(square.id)) continue;
            const x = square.getRenderBaseTileX(), z = square.getRenderBaseTileY();
            const span = square.getLocalTileSpan();
            const box = rayIntersectsBox(ray, [x, -1000, z], [x + span, 1000, z + span]);
            if (box) this.traverseMapTiles(square, ray, box, undefined, resolvedLocTypes, candidates, undefined, area, true);
        }
        let best;
        for (const {parts, hit} of candidates) {
            for (const {mesh, entityX, entityZ, groundY} of parts) {
                const t = this.intersectLocModel(ray, frame, this.readyLocModelMeshes.get(mesh), entityX, entityZ, groundY);
                if (t !== undefined && (!best || t < best.t)) best = {...hit, t};
            }
        }
        return best;
    }

    collectPlayerHits(ray, basePlane, hits, actorStacks, mapRays) {
        const players = this.playerCandidatesProvider?.() ?? [];
        for (const {player, x, z, ground, height, square} of players) {
            const worldViewId = square?.worldViewId;
            const deck = worldViewId === undefined ? undefined : mapRays.get(square);
            if (worldViewId !== undefined && !deck || player.level !== (deck?.plane ?? basePlane)) continue;
            const box = rayIntersectsBox(deck?.ray ?? ray, [x - PLAYER_PICK_HALF_SIZE, ground, z - PLAYER_PICK_HALF_SIZE],
                [x + PLAYER_PICK_HALF_SIZE, ground + Math.max(0.5, height), z + PLAYER_PICK_HALF_SIZE]);
            const hit = {interactType: InteractType.NPC, playerServerId: player.id,
                player, worldViewId, tileX: Math.floor(x), tileY: Math.floor(z)};
            addStackedActor(actorStacks, hit, x, z, player.level);
            if (box) hits.push({...hit, t: box.tMin});
        }
    }

    collectObjHits(square, ray, x, z, plane, hits, area) {
        const baseX = square.getRenderBaseTileX(), baseZ = square.getRenderBaseTileY();
        const worldX = baseX + x, worldZ = baseZ + z;
        if (area !== undefined && mapAreaAt(worldX, worldZ) !== area) return;
        const stacks = this.osrsClient.groundItems?.getStacksAt(worldX, worldZ, plane, square.worldViewId);
        if (!stacks?.length) return;
        const heightPlane = resolveHeightSamplePlaneForLocal(square, plane, x, z);
        const height = this.sampleHeightAt(worldX + 0.5, worldZ + 0.5, plane, square) +
            (square.getObjSurfaceHeight?.(heightPlane, x, z) ?? 0) / 128;
        const box = rayIntersectsBox(ray, [worldX, height - 0.1, worldZ], [worldX + 1, height + 0.2, worldZ + 1]);
        if (!box) return;
        for (const stack of stacks) hits.push({t: box.tMin, interactType: InteractType.OBJ,
            interactId: stack.id, mapId: square.id, tileX: worldX, tileY: worldZ, plane, worldViewId: square.worldViewId});
    }

    collectNpcHitsForMap(square, ray, frame, candidates, hits, basePlane, actorStacks) {
        if (!candidates?.length) return;
        const loader = this.osrsClient.npcEcs.npcTypeLoader;
        const targets = [];
        for (const candidate of candidates) {
            const {npc, worldX, worldZ} = candidate;
            if (npc.level !== basePlane) continue;
            // The binary NPC state is joined to the server's per-observer resolved
            // type in NpcEcs.visibleNpcs. Use that form for both picking and Examine.
            const npcType = loader?.load(npc.modelType);
            if (!npcTypeHasModel(npcType)) continue;
            const hit = {
                interactType: InteractType.NPC, interactId: npc.baseType,
                mapId: square.id, worldViewId: square.worldViewId, npcServerId: npc.id, npcEcsId: npc.id,
                spawn: npc.spawn, npcType, npcLevel: npc.level, drawPriority: npc.drawPriority,
                tileX: Math.floor(worldX), tileY: Math.floor(worldZ),
            };
            if (npc.size === 1) addStackedActor(actorStacks, hit, worldX, worldZ, npc.level);
            targets.push({...candidate, hit});
        }
        for (const {npc, worldX, worldZ, ground, height, triangles, hit} of targets) {
            const size = Math.max(1, npc.size);
            const reach = size * 0.5 + height;
            if (!rayIntersectsBox(ray, [worldX - reach, ground - 0.5, worldZ - reach],
                [worldX + reach, ground + height * 1.5 + 0.5, worldZ + reach])) continue;

            let t;
            if (hit.npcType.name.toLowerCase().includes("fishing spot")) {
                t = this.intersectFishingSpot(ray, worldX, worldZ, ground, height, size);
            } else {
                const points = triangles();
                if (points?.length >= 3) {
                    t = this.intersectNpcModel(ray, frame, points, size === 1);
                } else {
                    // TSPS uses the footprint while the posed model is streaming.
                    const half = Math.max(0.32, size * 0.42);
                    t = rayIntersectsBox(ray, [worldX - half, ground + 0.05, worldZ - half],
                        [worldX + half, ground + Math.max(0.5, height), worldZ + half])?.tMin;
                }
            }
            if (t === undefined) continue;
            const stackedNpcs = (actorStacks.get(hit.stackKey) ?? []).filter(other => other !== hit);
            hits.push({...hit, t, stackedNpcs});
        }
    }

    intersectFishingSpot(ray, x, z, ground, height, size) {
        const half = Math.max(0.5, size * 0.5);
        return rayIntersectsBox(ray, [x - half, ground - 0.05, z - half],
            [x + half, ground + Math.max(0.5, height), z + half])?.tMin;
    }

    intersectNpcModel(ray, frame, triangles, boxOnly) {
        let minX = Infinity, minY = Infinity, minZ = Infinity;
        let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
        for (const [x, y, z] of triangles) {
            minX = Math.min(minX, x);
            minY = Math.min(minY, y);
            minZ = Math.min(minZ, z);
            maxX = Math.max(maxX, x);
            maxY = Math.max(maxY, y);
            maxZ = Math.max(maxZ, z);
        }
        const pad = boxOnly ? 8 * MODEL_WORLD_SCALE : 0;
        const halfX = Math.max((maxX - minX) / 2, 32 * MODEL_WORLD_SCALE) + pad;
        const halfZ = Math.max((maxZ - minZ) / 2, 32 * MODEL_WORLD_SCALE) + pad;
        const midX = (minX + maxX) / 2, midZ = (minZ + maxZ) / 2;
        const box = rayIntersectsBox(ray, [midX - halfX, minY, midZ - halfZ],
            [midX + halfX, maxY, midZ + halfZ]);
        if (!box || boxOnly) return box?.tMin;

        const count = triangles.length;
        if (this.projected.length < count * 3) this.projected = new Float32Array(count * 3);
        for (let i = 0; i < count; i++) {
            projectToMouseFrame(frame, ...triangles[i], this.projected, i * 3);
        }
        let best = Infinity;
        for (let i = 0; i + 2 < count; i += 3) {
            const a = i * 3;
            const t = paddedFaceDepth(this.projected, frame.pad, a, a + 3, a + 6);
            if (t !== undefined && t >= ray.near && t <= ray.far) best = Math.min(best, t);
        }
        return Number.isFinite(best) ? best : undefined;
    }

    traverseMapTiles(square, ray, {tMin, tMax}, basePlane, resolvedLocTypes, candidates, hits, area, roofHover = false) {
        const visibility = squareVisibility(square, area);
        if (visibility < 0) return;
        const mixedArea = visibility === 0 ? area : undefined;
        const span = square.getLocalTileSpan();
        const clampTile = value => Math.min(span - 1, Math.max(0, Math.floor(value)));
        const x0 = ray.eye[0] - square.getRenderBaseTileX() + tMin * ray.direction[0];
        const z0 = ray.eye[2] - square.getRenderBaseTileY() + tMin * ray.direction[2];
        const dx = (tMax - tMin) * ray.direction[0], dz = (tMax - tMin) * ray.direction[2];
        let x = clampTile(x0), z = clampTile(z0);
        const endX = clampTile(x0 + dx), endZ = clampTile(z0 + dz);
        const stepX = dx > 0 ? 1 : -1, stepZ = dz > 0 ? 1 : -1;
        const deltaX = dx ? Math.abs(1 / dx) : Infinity;
        const deltaZ = dz ? Math.abs(1 / dz) : Infinity;
        let nextX = dx ? (stepX > 0 ? x + 1 - x0 : x0 - x) * deltaX : Infinity;
        let nextZ = dz ? (stepZ > 0 ? z + 1 - z0 : z0 - z) * deltaZ : Infinity;
        const visited = new Uint8Array(MAX_LEVELS * span * span);
        for (let step = 0; step <= span * 2 + 2; step++) {
            if (!roofHover) this.collectObjHits(square, ray, x, z, basePlane, hits, mixedArea);
            // A loc can extend into the ray from a neighbouring chunk. Test its anchor.
            this.collectTileHits(square, x, z, basePlane, visited, resolvedLocTypes, candidates, roofHover, mixedArea);
            if (x === endX && z === endZ) break;
            if (nextX < nextZ) {
                x += stepX;
                nextX += deltaX;
            } else {
                z += stepZ;
                nextZ += deltaZ;
            }
            if (x < 0 || x >= span || z < 0 || z >= span) break;
        }
    }

    collectTileHits(square, x, z, basePlane, visited, resolvedLocTypes, candidates, roofHover, area) {
        const span = square.getLocalTileSpan();
        const baseX = square.getRenderBaseTileX(), baseZ = square.getRenderBaseTileY();
        const effectivePlane = square.interactionPlane >= 0 ? square.interactionPlane : basePlane;
        const interactionLevel = typeof effectivePlane === "number"
            ? resolveInteractionPlaneForLocal(square, effectivePlane, x, z) : undefined;
        const roof = !roofHover && this.roofVisibility?.(square);
        const startPlane = interactionLevel ?? 0;
        const endPlane = (interactionLevel ?? (MAX_LEVELS - 1)) + 1;
        for (let level = startPlane; level < endPlane; level++) {
            for (let anchorX = Math.max(0, x - LOC_SEARCH_RANGE); anchorX <= Math.min(span - 1, x + LOC_SEARCH_RANGE); anchorX++) {
                for (let anchorZ = Math.max(0, z - LOC_SEARCH_RANGE); anchorZ <= Math.min(span - 1, z + LOC_SEARCH_RANGE); anchorZ++) {
                    const visitKey = (level * span + anchorX) * span + anchorZ;
                    if (visited[visitKey]) continue;
                    visited[visitKey] = 1;

                    const ids = square.getLocIdsAtLocal(level, anchorX, anchorZ);
                    if (!ids.length) continue;
                    const worldX = baseX + anchorX, worldZ = baseZ + anchorZ;
                    if (area !== undefined && mapAreaAt(worldX, worldZ) !== area) continue;
                    const typeRots = square.getLocTypeRotsAtLocal(level, anchorX, anchorZ);
                    for (let i = 0; i < ids.length; i++) {
                        const id = ids[i];
                        const locType = this.getResolvedLocType(id, resolvedLocTypes);
                        if (!locType || (!roofHover && !this.isLocTypeInteractive(locType))) continue;

                        const packed = typeRots[i] ?? 10;
                        const {modelType, rawRotation, modelRotation} = this.decodeLocModelTypeRotation(packed);
                        const rawType = packed & 63;
                        const instanceLoc = square.instanceLocs?.get(`${anchorX},${anchorZ},${level},${id},${packed}`);
                        if (square.instanceLocs && (!instanceLoc ||
                            (roof && !roofRangeVisible(instanceLoc, instanceLoc.planeCullLevel, roof.planeLimit, roof.mask)))) continue;
                        if (!instanceLoc && roof?.mask) {
                            const flag = plane => square.getTileRenderFlag(plane, anchorX, anchorZ);
                            const original = Math.min(MAX_LEVELS - 1, level + Number(!!(flag(1) & 2)));
                            const cullPlane = getLocPlaneCullLevelForFlags(original, rawType, flag);
                            if (!roofRangeVisible({roofTile: [anchorX, anchorZ]}, cullPlane, roof.planeLimit, roof.mask)) continue;
                        }
                        const placed = this.osrsClient.locTypeLoader.load(id) ?? locType;
                        let sizeX = Math.max(1, placed.sizeX ?? 1);
                        let sizeZ = Math.max(1, placed.sizeY ?? 1);
                        if (rawRotation & 1) [sizeX, sizeZ] = [sizeZ, sizeX];

                        const groundY = instanceLoc?.groundY ?? this.sampleHeightAt(worldX + sizeX / 2, worldZ + sizeZ / 2, level, square);
                        const tileCenterX = (worldX << 7) + (sizeX << 6);
                        const tileCenterZ = (worldZ << 7) + (sizeZ << 6);
                        let entityX = tileCenterX, entityZ = tileCenterZ;
                        if (rawType === 5 || rawType === 6 || rawType === 8) {
                            const wall = typeRots.findIndex(value => (value & 63) <= 3);
                            const displacement = wall < 0 ? 16
                                : this.osrsClient.locTypeLoader.load(ids[wall])?.decorDisplacement ?? 16;
                            const [dx, dz] = wallDecorationOffset(rawType, rawRotation, displacement);
                            entityX += dx;
                            entityZ += dz;
                        }

                        const partAt = (x, z, rotation) => {
                            let animated = this.animatedLocAt(square, id, level,
                                x - (baseX << 7), z - (baseZ << 7), locType.id);
                            if (!animated) {
                                const override = square.locAnimationOverrides?.get(`${worldX},${worldZ},${level},${rawType},${rawRotation}`);
                                if (override && (override.locId === undefined || override.locId === id)) {
                                    animated = {seqId: override.seqId, frame: 0};
                                }
                            }
                            const contour = animated?.contour && this.pickContour(square, animated.contour,
                                tileCenterX - (baseX << 7), tileCenterZ - (baseZ << 7));
                            return {entityX: x, entityZ: z, groundY: contour ? -1.5 - contour.entityY / 128 : groundY,
                                mesh: this.getLocModelMesh(locType, modelType, rotation, animated, contour, !!instanceLoc)};
                        };
                        const parts = instanceLoc ? instanceLoc.parts.map(([x, z, rotation]) =>
                            partAt((baseX << 7) + x, (baseZ << 7) + z, rotation)) : [partAt(entityX, entityZ, modelRotation)];
                        if (!instanceLoc && rawType === 8) parts.push(partAt(tileCenterX, tileCenterZ, ((rawRotation + 2) & 3) + 4));
                        candidates.push({square, locType, parts, hit: {
                            interactType: InteractType.LOC, interactId: id, mapId: square.id,
                            tileX: worldX, tileY: worldZ, locLevel: level, locTypeRot: packed,
                            worldViewId: square.worldViewId,
                        }});
                    }
                }
            }
        }
    }

    getResolvedLocType(id, resolvedLocTypes) {
        if (resolvedLocTypes.has(id)) return resolvedLocTypes.get(id);
        const {locTypeLoader, varManager} = this.osrsClient;
        let type;
        try {
            type = locTypeLoader?.load(id);
            if (type?.transforms) type = type.transform(varManager, locTypeLoader) ?? type;
        } catch {
            type = undefined;
        }
        resolvedLocTypes.set(id, type);
        return type;
    }

    isLocTypeInteractive(type) {
        return type.isInteractive === 1 || !!type.actions?.some(action => action?.length > 0);
    }

    decodeLocModelTypeRotation(packed) {
        const rawType = packed & 63;
        const rawRotation = (packed >> 6) & 3;
        let modelType = rawType, modelRotation = rawRotation;
        if (rawType === 11) {
            modelType = 10;
            modelRotation = rawRotation + 4;
        }
        if (rawType >= 5 && rawType <= 8) {
            modelType = 4;
            if (rawType === 7) modelRotation = ((rawRotation + 2) & 3) + 4;
            else if (rawType !== 5) modelRotation = rawRotation + 4;
        }
        return {modelType, rawRotation, modelRotation};
    }

    sampleHeightAt(worldX, worldZ, basePlane, fallback) {
        const map = fallback?.worldViewId !== undefined ? fallback :
            this.mapManager.getMapForWorldTile(worldX, worldZ) ?? fallback;
        const x = worldX - map.getRenderBaseTileX(), z = worldZ - map.getRenderBaseTileY();
        const effectivePlane = map.interactionPlane >= 0 ? map.interactionPlane : basePlane;
        const plane = resolveHeightSamplePlaneForLocal(map, effectivePlane, Math.floor(x), Math.floor(z));
        return this.sampleHeightAtExactPlane(map, worldX, worldZ, plane);
    }

    sampleHeightAtExactPlane(map, worldX, worldZ, plane) {
        const x = worldX - map.getRenderBaseTileX(), z = worldZ - map.getRenderBaseTileY();
        return -1.5 + sampleLocVertexHeight(map.heightMapTextureData, plane, x, z);
    }

    getInteractLocModelLoader() {
        if (this.interactLocModelLoader) return this.interactLocModelLoader;
        const {modelLoader, locTypeLoader, textureLoader, seqTypeLoader, seqFrameLoader, skeletalSeqLoader} = this.osrsClient;
        if (!modelLoader || !locTypeLoader || !textureLoader || !seqTypeLoader || !seqFrameLoader) return;
        return this.interactLocModelLoader = new LocModelLoader(modelLoader,
            {seqTypeLoader, seqFrameLoader, skeletalSeqLoader});
    }

    animatedLocAt(map, id, level, x, z, drawnId = id) {
        const animated = map.locsAnimated;
        if (!animated?.length) return;
        let index = this.animatedLocIndex.get(animated);
        if (!index) {
            index = new Map();
            for (const loc of animated) {
                const key = `${loc.id}|${loc.x}|${loc.y}`;
                const matches = index.get(key);
                if (matches) matches.push(loc);
                else index.set(key, [loc]);
            }
            this.animatedLocIndex.set(animated, index);
        }
        const matches = index.get(`${id}|${x}|${z}`) ?? index.get(`${drawnId}|${x}|${z}`);
        return matches?.find(loc => loc.level === level) ?? matches?.[0];
    }

    // Weighted poses depend on the destination terrain. Share the signed grid and
    // its pick meshes only while the corresponding height texture data is live.
    pickContour(square, {plane, entityY}, x, z) {
        const data = square.heightMapTextureData;
        let planes = this.contourPlanes.get(data);
        if (!planes) this.contourPlanes.set(data, planes = []);
        const border = square.size ? 0 : Scene.MAP_SQUARE_BORDER_SIZE;
        const layer = planes[plane] ??= {
            heightMap: SceneBuilder.projectHeightMap((u, v) => sampleLocVertexHeight(data, plane, u, v),
                plane, undefined, square.size, border),
            meshes: new Map(),
        };
        const pad = border * 128;
        return {heightMap: layer.heightMap, meshes: layer.meshes, entityX: x + pad, entityY, entityZ: z + pad};
    }

    getLocModelMesh(locType, modelType, modelRotation, animated, contour, fractional = false) {
        const seqId = animated ? (animated.frame === -1 ? -1 : animated.seqId) : locType.seqId ?? -1;
        const seqFrame = seqId === -1 ? -1 : animated && !animated.skeletal ? animated.frame : 0;
        const cache = contour?.meshes ?? this.locModelMeshCache;
        let key = `${locType.id}|${modelType}|${modelRotation}|${seqId}|${seqFrame}`;
        if (fractional && seqId !== -1) key += "|float";
        if (contour) key += `|${contour.entityX}|${contour.entityY}|${contour.entityZ}`;
        const cached = cache.get(key);
        if (cached) return cached;
        const loader = this.getInteractLocModelLoader();
        if (!loader) return;
        const request = loader.getModelAnimated(locType, modelType, modelRotation, seqId, seqFrame, contour, {fractional})
            .then(model => {
                const mesh = this.buildLocModelMesh(model);
                if (mesh) this.readyLocModelMeshes.set(request, mesh);
                else if (cache.get(key) === request) cache.delete(key);
                return mesh;
            })
            .catch(error => {
                if (cache.get(key) === request) cache.delete(key);
                console.warn("Could not load loc model for picking", key, error);
            });
        cache.set(key, request);
        if (cache.size > 1024) cache.delete(cache.keys().next().value);
        return request;
    }

    buildLocModelMesh(model) {
        if (!model?.verticesCount) return;
        const {verticesX, verticesZ, indices1, indices2, indices3, faceColors3} = model;
        const verticesY = model.contourVerticesY ?? model.verticesY;
        const faceCount = Math.min(model.faceCount, indices1.length, indices2.length, indices3.length);
        if (!faceCount) return;
        const axes = [verticesX, verticesY, verticesZ];
        const min = axes.map(axis => axis[0]), max = min.slice();
        for (let i = 1; i < model.verticesCount; i++) {
            for (let axis = 0; axis < 3; axis++) {
                const value = axes[axis][i];
                min[axis] = Math.min(min[axis], value);
                max[axis] = Math.max(max[axis], value);
            }
        }
        return {verticesX, verticesY, verticesZ, indices1, indices2, indices3, faceColors3, faceCount, min, max};
    }

    intersectLocModel(ray, frame, mesh, entityX, entityZ, groundY) {
        if (!mesh) return;
        const x = entityX * MODEL_WORLD_SCALE, z = entityZ * MODEL_WORLD_SCALE;
        // The browser renderer's world uses positive-up Y. Models are negative-up.
        const min = [x + mesh.min[0] * MODEL_WORLD_SCALE, groundY - mesh.max[1] * MODEL_WORLD_SCALE,
            z + mesh.min[2] * MODEL_WORLD_SCALE];
        const max = [x + mesh.max[0] * MODEL_WORLD_SCALE, groundY - mesh.min[1] * MODEL_WORLD_SCALE,
            z + mesh.max[2] * MODEL_WORLD_SCALE];
        const box = rayIntersectsBox(ray, min, max);
        if (!box) return;

        const {verticesX, verticesY, verticesZ, indices1, indices2, indices3, faceColors3, faceCount} = mesh;
        const count = verticesX.length;
        if (this.projected.length < count * 3) this.projected = new Float32Array(count * 3);
        for (let i = 0; i < count; i++) {
            projectToMouseFrame(frame, x + verticesX[i] * MODEL_WORLD_SCALE,
                groundY - verticesY[i] * MODEL_WORLD_SCALE, z + verticesZ[i] * MODEL_WORLD_SCALE,
                this.projected, i * 3);
        }
        let best = Infinity;
        let hasVisibleFace = false;
        for (let i = 0; i < faceCount; i++) {
            if (faceColors3?.[i] === -2) continue;
            hasVisibleFace = true;
            const a = indices1[i], b = indices2[i], c = indices3[i];
            if (a < 0 || b < 0 || c < 0 || a >= count || b >= count || c >= count) continue;
            const t = paddedFaceDepth(this.projected, frame.pad, a * 3, b * 3, c * 3);
            if (t !== undefined && t <= ray.far && t < best) best = t;
        }
        if (!hasVisibleFace) return box.tMin;
        return Number.isFinite(best) ? best : undefined;
    }
}
