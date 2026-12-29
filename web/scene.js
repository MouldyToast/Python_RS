import { VarManager } from "./rs/config/vartype/VarManager.js";
import { recordVarReads, touchesSquare, varReadsMatch } from "./game/worker/MapSquareCache.js";
import { sampleHeightAtExactPlane } from "./render/render/terrain/pick.js";
import { clearWorldEntityOverlays, ensureWorldEntityOverlaysLoaded } from "./render/render/worldEntity.js";
import { placeWorldEntities, playerDeckId } from "./render/render/worldEntityPlacement.js";
import { projectDeckToWorld, sailingCameraTarget } from "./render/render/worldEntityMotion.js";
import { getCollisionFlagAt } from "./render/render/collision.js";
import {receiveUpdate} from "./game/movement/PlayerMovementSync.js";
import { Frustum } from "./game/Frustum.js";
import { ACTOR_GROUND_CLEARANCE_MODEL_UNITS } from "./render/render/init/shaders.js";
import { publishMinimapView } from "./render/render/minimap.js";
import { GroundItemMeshes } from "./render/render/draw3.js";
import { getGfxPlacement } from "./render/render/draw.js";
import { buildNpcModelHighlightTriangles } from "./render/render/interact/highlight2.js";
import { rebuildInstanceGeometry, loadInstanceScene, scheduleInstanceLocUpdate, clearInstance } from "./render/render/instance.js";
import {
    appendNpcOverlays, appendPlayerPrayer, beginSceneFrame, prepareWorldFrame, checkFrameInteractions, finishSceneFrame, maskWorldImage, updateMapStreaming,
} from "./render/render/frame/render.js";
import { isGeometryMapVisible } from "./render/render/frame/render2.js";
import { NpcInstanceFlushController } from "./game/npc/NpcInstanceFlushController.js";
import { playerFaceOrder } from "./render/player/PlayerFaceOrder.js";
import { usesNpcPriorityPass, getNpcPriorityGeometry, getPainterIndices, drawNpcPriorityPass } from "./render/npc/NpcPriorityPass.js";
import { squareVisibility, visibleMapArea } from "./render/MapAreas.js";
import { locPriority } from "./render/loc/SceneLocs.js";
import { sceneryBatchVisibility, sceneryRangeInArea, sceneryRangeVisible } from "./render/SceneryVisibility.js";
import { addLocAlphaDraws, createSceneryDraw, drawTerrain, filterSceneryRanges, isMapWithinRenderDistance } from "./render/render/draw2.js";
import { createOverlay, projectOverlay } from "./ui/devoverlay/Overlay.js";
import { ensureActorTileSelectionForFrame } from "./render/render/overlays4.js";
import { tickWorldEntities, updateAnimatedLocs } from "./render/render/tick.js";
import { shouldRenderNpcFromMap, shouldRenderPlayerIndex } from "./render/render/tick2.js";
import { resolveUnbatchedNpcGeometry } from "./render/render/anim/npc2.js";
import { createPlayerDrawBatch } from "./render/player/PlayerDrawBatch.js";
import { createPlayerRenderer, playerActionLift } from "./render/player/PlayerRenderer.js";
import { HeadingIndicators } from "./render/HeadingIndicators.js";
import { ProjectileRenderer } from "./render/projectiles/ProjectileRenderer.js";
import { ProjectileManager, resolveProjectileEndpoint } from "./render/projectiles/ProjectileManager.js";
import { GfxManager } from "./render/gfx/GfxManager.js";
import { GfxRenderer } from "./render/gfx/GfxRenderer.js";
import { SpotAnimGpuCache } from "./render/gfx/SpotAnimGpuCache.js";
import { sampleActorStandingHeightForWorldTile } from "./game/scene/BridgeHeightSampler.js";
import { footprintHalf, npcFootprint, playerFootprint } from "./game/scene/ActorFootprint.js";
import { resolveHeightSamplePlaneForLocal } from "./game/scene/PlaneResolver.js";
import { SCENE_BORDER_SIZE, squareNpcInstances, createNpcRenderBundles } from "./render/loader/SdMapDataLoader.js";
import { takeSceneResources } from "./render/render/init/cache.js";
import { createModelInfoTexture } from "./render/WebGLMapSquare.js";
import {
    actorHeading, actorPosition, animationTrack,
} from "./scene_actor.js";
import { createNpcPoseCache } from "./render/npc/AsyncNpcPoseCache.js";
import { computeFrameRoofPlaneLimit } from "./render/render/camera/roof.js";
import { roofRangeVisible } from "./render/RoofCutaway.js";
import { resolveScenery, squareHeight } from "./scene_geometry.js";
import { cancelPendingMapUploads } from "./render/render/streaming.js";
import { locUpdateGroup } from "./render/render/locs.js";
import { mapNeighbors, needsBorderUpdate, queueLoadMap, readSquare } from "./render/render/streaming2.js";
import { beginLocReloadBatch, cancelLocReload, clearMaps as clearRendererMaps } from "./render/render/map.js";
import { MapManager } from "./game/MapManager.js";
import { pitchAngle, viewportRect } from "./game/CameraViewport.js";
import { installOrbit } from "./camera.js";
import { resolveCameraFocusHeight, updateCameraFollow } from "./render/render/camera2.js";

const TEXTURES_PER_UPLOAD = 4;
const MAX_NPC_MODEL_REQUESTS = 3;
const NPC_MODEL_RETRY_MS = 3000;
const TREE_FOLIAGE_TEXTURE = 8;
const TERRAIN_Y_ORIGIN = -1.5;

export async function loadScene(renderer, position, requestSignal, sceneryVars, npcEcs, clientState) {
    requestSignal.throwIfAborted();
    const controller = new AbortController();
    const {signal} = controller;
    const cancel = () => controller.abort(requestSignal.reason);
    requestSignal.addEventListener("abort", cancel, {once: true});
    function disposeScene() {
        requestSignal.removeEventListener("abort", cancel);
        controller.abort();
    }
    const x = Math.floor(position.x / 64);
    const z = Math.floor(position.z / 64);
    const client = renderer.osrsClient;
    const { manifest, mapFileIndex, rendererAssets, configGroups, animationIndices, workerPool: worker } = client;

    const hasTerrain = (mx, mz) => mapFileIndex.getTerrainArchiveId(mx, mz) !== -1;

    function readMapSquare(mx, mz, required = false, signal) {
        return readSquare(renderer, mx, mz, required, signal);
    }
    try {
        // Reinitialize scene-owned jobs on the same client workers. The world-map
        // archive renderer keeps its worker binding for the full client lifetime.
        if (renderer.hasLoadedScene) {
            await worker.initCache(animationIndices, [], manifest.transparentTextureIds, configGroups);
            client.worldMap.setVars(sceneryVars);
        }
        renderer.hasLoadedScene = true;
        const center = rendererAssets ? undefined : await readMapSquare(x, z, true, signal);
        signal.throwIfAborted();
        return drawScene(renderer, center, rendererAssets ?? center, position, readMapSquare, signal,
            worker, sceneryVars, npcEcs, clientState, disposeScene,
            manifest.source === "cache" ? hasTerrain : undefined);
    } catch (error) {
        disposeScene();
        throw error;
    }
}

export function actorBounds(geometry, player = false) {
    let radiusSquared = 0, bottom = Infinity, top = -Infinity;
    let hasAlpha = false;
    for (let i = 0; i < geometry.length; i += 9) {
        const x = geometry[i], y = geometry[i + 1], z = geometry[i + 2];
        radiusSquared = Math.max(radiusSquared, x * x + z * z);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
        const material = geometry[i + 8];
        const transparency = ((material - Math.floor(material)) * 2048) % 256;
        // TSPS reserves the first three player transparency values for opaque decals.
        hasAlpha ||= transparency > (player ? 3 : 0);
    }
    return { radius: Math.sqrt(radiusSquared), bottom, top, hasAlpha };
}

export function actorInFrustum(planes, [offsetX, offsetY, offsetZ], first, second = first) {
    const radius = Math.max(first.radius, second.radius);
    const bottom = Math.min(first.bottom, second.bottom);
    const top = Math.max(first.top, second.top);
    return planes.every(([x, y, z, w]) =>
        x * offsetX + y * (offsetY + (y < 0 ? bottom : top)) + z * offsetZ + w +
        radius * Math.hypot(x, z) >= -0.001);
}

export function sceneUploadQueue(requestFrame = requestAnimationFrame, cancelFrame = cancelAnimationFrame) {
    const ordinary = [];
    const urgent = [];
    let frame;
    let servedUrgent = false;

    function release() {
        // Interleave urgent NPC uploads with ordinary work so region loading can still finish.
        const queue = urgent.length && (!ordinary.length || !servedUrgent) ? urgent : ordinary;
        servedUrgent = queue === urgent;
        const resolve = queue.shift();
        frame = ordinary.length || urgent.length ? requestFrame(release) : undefined;
        resolve();
    }

    return {
        next(priority = false) {
            return new Promise(resolve => {
                (priority ? urgent : ordinary).push(resolve);
                if (frame === undefined) {
                    servedUrgent = false;
                    frame = requestFrame(release);
                }
            });
        },
        dispose() {
            if (frame !== undefined) cancelFrame(frame);
            frame = undefined;
            for (const resolve of [...urgent.splice(0), ...ordinary.splice(0)]) resolve();
        },
    };
}

function drawScene(renderer, center, assets, position, readSquare, signal, worker, sceneryVars, npcEcs, clientState, disposeScene, hasTerrain) {
    const { canvas } = renderer;
    const frameScheduler = renderer.createFrameScheduler(now => renderer.render(frameHost, now));
    const scheduleDraw = frameScheduler.schedule;
    let refreshMapGrid = false;
    function refreshMapWindow() {
        refreshMapGrid = true;
        scheduleDraw();
    }
    const baseX = (position.x >> 6) * 64, baseZ = (position.z >> 6) * 64;
    const heightAt = (x, z, fallback, mapLevel) => squareHeight(drawnSources(), mapLevel, x, z, fallback);
    const layers = new Map();
    const textureScrolls = new Float32Array(512);
    let textureScrollsDirty = false;
    const { manifest: clientManifest, seqTypeLoader, cacheAnimationLoaders } = renderer.osrsClient;
    const { gl, avatar, avatarBuffer, program, poseTexture, drawBackend, textureIdIndexMap, texture, repeatSampler, foliageSampler } =
        takeSceneResources(renderer, assets);
    const combatOverlay = renderer.startupOverlay ??
        createOverlay(gl, signal, scheduleDraw, renderer.osrsClient.getSpriteCache(clientManifest), renderer.overlayDefinitions);
    renderer.startupOverlay = undefined;
    combatOverlay.bindScene(signal, scheduleDraw);
    const smoothTerrain = new URLSearchParams(globalThis.location.search).get("smoothTerrain") === "1";
    gl.useProgram(program);
    gl.uniform1i(gl.getUniformLocation(program, "smoothTerrain"), Number(smoothTerrain));
    const packedAttribute = gl.getAttribLocation(program, "packedTerrain");
    gl.vertexAttribI4ui(packedAttribute, 0, 0, 0, 0);
    const textureSize = assets.textureSize;
    globalThis.sceneProbe?.settings(renderer, gl, drawBackend, textureSize, smoothTerrain);
    gl.uniform1i(gl.getUniformLocation(program, "foliageTextures"), 1);
    const foliageLayerUniform = gl.getUniformLocation(program, "foliageLayer");
    const mapManager = new MapManager(center, {
        clientState, client: renderer.osrsClient, signal, readSquare, installSquare, hasTerrain,
        completedSquares: clientManifest.source === "cache" && !!assets.textureIds && !center,
        releaseMesh: (mesh, replacement) => mesh.delete(replacement),
        onDraw: scheduleDraw,
        getLocRevision: key => renderer.locMapRevisions.get(key) ?? 0,
        canReuseMap: (key, source, mesh) =>
            mesh.locRevision === (source.locRevision ?? 0) &&
            mesh.reloadVersion === renderer.locReloadVersions?.get(key) &&
            (!mesh.selectorReads || varReadsMatch(VarManager.fromSceneryVars(sceneryVars), mesh.selectorReads)),
        needsBorderUpdate,
    });
    const { terrain, recentSquares } = mapManager;
    const instanceHost = { renderer, workerPool: worker, sceneryVars, uploadMaterials, scheduleDraw,
        textureIdIndexMap, layers, textureSize, smoothTerrain, minimizeDrawCalls: !drawBackend.supportsMultiDraw,
        mapManager,
        getLocUpdates: () => renderer.getLocUpdates(),
        onLocAnimationReady: overrides => renderer.onLocAnimationReady(overrides) };
    const drawnMeshes = () => instanceHost.instanceTerrain?.meshes ?? terrain;
    const collisionFlagAt = (plane, x, z) => getCollisionFlagAt(drawnMeshes(), plane, x, z);
    const drawnSources = () => instanceHost.instanceTerrain?.sources ?? mapManager.activeSquares;
    const deckHost = {workerPool: worker, installSquare, scheduleDraw, sceneryVars: () => sceneryVars,
        textureIdIndexMap, layers, textureSize, smoothTerrain, minimizeDrawCalls: !drawBackend.supportsMultiDraw};
    const worldViews = () => renderer.osrsClient.worldViewManager;
    function actorDeck(actor) {
        return renderer.worldEntityOverlays.get(playerDeckId(renderer.osrsClient, actor));
    }
    function isDeckActor(actor) {
        return actor.onWorldEntity || (actor.worldViewId ?? -1) >= 0;
    }
    const borderScenery = new WeakMap();
    const layouts = new Map();
    const actorBufferBounds = new WeakMap();
    const npcGeometry = new WeakMap();
    const displayedNpcPoses = new WeakMap();
    const playerLabels = new Map();
    const playerBatchLayouts = new Map();
    const labelAttribute = gl.getAttribLocation(program, "vertexLabel");
    const biasAttribute = gl.getAttribLocation(program, "faceBias");
    const attributes = [["point", 3, 0], ["color", 3, 12], ["texCoord", 2, 24], ["texLayer", 1, 32]]
        .map(([name, size, offset]) => [gl.getAttribLocation(program, name), size, offset]);

    function bindAttributes(buffer, descriptors) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        for (const [attribute, size, offset] of descriptors) {
            gl.enableVertexAttribArray(attribute);
            gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 36, offset);
        }
    }

    function upload(target, data, packed = false, faceBias) {
        gl.bindBuffer(gl.ARRAY_BUFFER, target);
        // The optional signed stream follows the vertices in the same VBO.
        // Numeric sizes reserve both ranges for the staged map uploader.
        const bytes = typeof data === "number" ? data : data.byteLength;
        if (faceBias) {
            gl.bufferData(gl.ARRAY_BUFFER, bytes + faceBias.byteLength, gl.STATIC_DRAW);
            if (typeof data !== "number") {
                gl.bufferSubData(gl.ARRAY_BUFFER, 0, data);
                gl.bufferSubData(gl.ARRAY_BUFFER, bytes, faceBias);
            }
        } else gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        if (!layouts.has(target)) {
            const layout = gl.createVertexArray();
            gl.bindVertexArray(layout);
            if (packed) {
                gl.enableVertexAttribArray(packedAttribute);
                gl.vertexAttribIPointer(packedAttribute, 3, gl.UNSIGNED_INT, 12, 0);
            } else bindAttributes(target, attributes);
            if (faceBias) {
                gl.enableVertexAttribArray(biasAttribute);
                gl.vertexAttribPointer(biasAttribute, 1, gl.BYTE, false, 0, bytes);
            }
            gl.bindVertexArray(null);
            layouts.set(target, layout);
        }
    }

    function bindPlayerLabels(labelBuffer) {
        gl.bindBuffer(gl.ARRAY_BUFFER, labelBuffer);
        gl.enableVertexAttribArray(labelAttribute);
        gl.vertexAttribPointer(labelAttribute, 1, gl.UNSIGNED_SHORT, false, 0, 0);
    }

    function playerBatchLayout(buffer) {
        let layout = playerBatchLayouts.get(buffer);
        if (layout) return layout;
        layout = gl.createVertexArray();
        gl.bindVertexArray(layout);
        bindAttributes(buffer, attributes);
        const labels = playerLabels.get(buffer);
        if (labels) bindPlayerLabels(labels);
        playerBatchLayouts.set(buffer, layout);
        return layout;
    }

    let painterBuffer, uploadedPainterIndices;
    function uploadActor(buffer, geometry, labels, opaqueEnd, npcType) {
        const painter = usesNpcPriorityPass(npcType) && opaqueEnd > 0 ? getNpcPriorityGeometry(geometry, opaqueEnd) : undefined;
        actorBufferBounds.set(buffer, { ...actorBounds(geometry, npcType === undefined && opaqueEnd === undefined), opaqueEnd, painter });
        if (npcType !== undefined) npcGeometry.set(buffer, geometry);
        upload(buffer, geometry);
        if (labels) {
            const labelBuffer = gl.createBuffer();
            playerLabels.set(buffer, labelBuffer);
            gl.bindVertexArray(layouts.get(buffer));
            gl.bindBuffer(gl.ARRAY_BUFFER, labelBuffer);
            gl.bufferData(gl.ARRAY_BUFFER, labels, gl.STATIC_DRAW);
            bindPlayerLabels(labelBuffer);
            gl.bindVertexArray(null);
        }
    }

    function releaseBuffer(buffer) {
        npcGeometry.delete(buffer);
        gl.deleteVertexArray(layouts.get(buffer));
        layouts.delete(buffer);
        if (playerBatchLayouts.has(buffer)) {
            gl.deleteVertexArray(playerBatchLayouts.get(buffer));
            playerBatchLayouts.delete(buffer);
        }
        if (playerLabels.has(buffer)) {
            gl.deleteBuffer(playerLabels.get(buffer));
            playerLabels.delete(buffer);
        }
        gl.deleteBuffer(buffer);
    }

    const uploads = sceneUploadQueue();
    const nextUpload = uploads.next;
    const uploadHost = {
        gl, mapManager, scheduleDraw, releaseBuffer, mapsToLoad: [], pendingStreamMapsByGeneration: new Map(), textureLayers: textureIdIndexMap,
        createBuffer(data, packed = false, faceBias) {
            const buffer = gl.createBuffer();
            if (!buffer) throw new Error("Could not allocate map geometry");
            try {
                upload(buffer, data, packed, faceBias);
                return buffer;
            } catch (error) {
                releaseBuffer(buffer);
                throw error;
            }
        },
        createIndexBuffer(buffer, indices, prepared) {
            const indexBuffer = prepared ?? gl.createBuffer();
            if (!indexBuffer) throw new Error("Could not allocate map indices.");
            gl.bindVertexArray(buffer ? layouts.get(buffer) : null);
            try {
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
                if (!prepared) gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
                if (!buffer) gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, null);
                return indexBuffer;
            } catch (error) {
                gl.deleteBuffer(indexBuffer);
                throw error;
            } finally {
                gl.bindVertexArray(null);
            }
        },
        writeBuffer(buffer, bytes, offset) {
            gl.bindBuffer(gl.COPY_WRITE_BUFFER, buffer);
            gl.bufferSubData(gl.COPY_WRITE_BUFFER, offset, bytes);
            gl.bindBuffer(gl.COPY_WRITE_BUFFER, null);
        },
    };


    function assignMaterial(id) {
        if (!assets.textureIds && !textureIdIndexMap.has(id) && textureIdIndexMap.size < 256) {
            textureIdIndexMap.set(id, textureIdIndexMap.size);
        }
        return textureIdIndexMap.get(id);
    }

    function uploadMaterial(id, levels, scrolls) {
        if (layers.has(id)) return;
        const layer = textureIdIndexMap.get(id);
        if (layer === undefined) return;
        const endTexture = globalThis.sceneProbe?.span("textureSubmit");
        for (const [mip, rgba] of levels.entries()) {
            const size = textureSize >> mip;
            gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, mip, 0, 0, layer, size, size, 1,
                gl.RGBA, gl.UNSIGNED_BYTE, rgba);
        }
        endTexture?.();
        globalThis.sceneProbe?.count("texture.bytes", levels.reduce((n, rgba) => n + rgba.byteLength, 0));
        layers.set(id, layer);
        const scroll = scrolls?.[id];
        if (scroll) {
            textureScrolls.set(scroll, layer * 2);
            textureScrollsDirty = true;
        }
    }

    async function uploadMaterials(decoded, scrolls, current) {
        for (let start = 0; start < decoded.length; start += TEXTURES_PER_UPLOAD) {
            await nextUpload();
            if (!current()) return;
            for (const [id, levels] of decoded.slice(start, start + TEXTURES_PER_UPLOAD)) {
                uploadMaterial(id, levels, scrolls);
            }
        }
    }

    function squareBuildInput(key, scene, instance, locSourceUpdate) {
        const level = renderer.getPlayerRawPlane();
        const [mx, mz] = scene.square;
        const cacheLocBorders = !instance && clientManifest.source === "cache" && (scene.pendingBuild || !!scene.terrainBorderBridges);
        const neighbors = cacheLocBorders ? [] : mapNeighbors(scene.square, instance?.sources ?? recentSquares);
        let sceneLocUpdates;
        if (cacheLocBorders) {
            // Cache eligibility covers the full source border, including its
            // outer tile even when decodeLocs skips placements there.
            const inScene = loc => touchesSquare(scene.square, loc);
            sceneLocUpdates = Object.fromEntries(Object.entries(renderer.getLocUpdates())
                .map(([key, entries]) => [key, entries.filter(inScene)]));
        }
        const edge = neighbors.reduce((mask, neighbor, index) => mask | (Number(!!neighbor) << index), 0);
        const overrides = instance
            ? (instance.locAnimationOverrides ?? []).filter(loc => (loc.x >> 6) === mx && (loc.y >> 6) === mz)
            : renderer.getLocUpdates(mx, mz).locAnimationOverrides;
        if (scene.pendingBuild) {
            return {square: scene.square, level, maxLevel: 3, persistentCache: true, allPlanes: true,
                pendingChange: !!locUpdateGroup(renderer, key),
                locUpdates: renderer.getLocUpdates(mx, mz), sceneLocUpdates, sceneryVars,
                textureIdIndexMap, textureSize, loadedTextureIds: new Set(layers.keys()), smoothTerrain,
                minimizeDrawCalls: !drawBackend.supportsMultiDraw, roofCutawayGeometry: renderer.roofCutawayGeometry};
        }
        const resolve = tracked => resolveScenery(scene, level, sceneryVars, instance ? [] : overrides, !instance, tracked);
        const {result, reads} = locSourceUpdate ? {result: {plane: scene.planes[level]}}
            : instance ? {result: resolve()} : recordVarReads(VarManager.fromSceneryVars(sceneryVars), resolve);
        const {plane, variantKey: sceneryKey} = result;
        const variantKey = JSON.stringify([sceneryKey, scene.locRevision, neighbors.map(s => s?.locRevision), overrides, sceneLocUpdates]);
        const locAnimationOverrides = new Map(overrides
            .map(loc => [`${loc.x},${loc.y},${loc.level},${loc.shape},${loc.rotation}`, loc]));
        return {key, scene, level, plane, neighbors, edge, reads, variantKey, locAnimationOverrides, sceneLocUpdates, minimapVars: sceneryVars,
            borderScenery, layers, assignMaterial, textureIdIndexMap, textureSize, smoothTerrain,
            minimizeDrawCalls: !drawBackend.supportsMultiDraw, allPlanes: true, roofCutawayGeometry: renderer.roofCutawayGeometry};
    }

    function installLocAnimations(square, tracks, data) {
        const previous = new Map(square.sceneryAnimations.map(track => [track.geometryKey, track]));
        const now = performance.now();
        const animations = tracks.map(track => {
            const prior = previous.get(track.geometryKey);
            if (track.resident) return {...prior, ...track};
            // Older completed squares retain shape and source plane in the animation key.
            if (track.depthLayer === undefined) {
                const [, , , shape, , plane] = track.key.split(",");
                track.depthLayer = Number(plane) + (locPriority(Number(shape)) & 7);
            }
            const previousStart = square.sceneryStarts.get(track.key);
            const timeline = animationTrack(track.durations, track.loopStart, null, []);
            let phase = 0;
            if (previousStart === undefined && track.looping && track.randomStart) {
                const index = Math.floor(Math.random() * track.durations.length);
                phase = track.durations.slice(0, index).reduce((sum, duration) => sum + duration, 0) +
                    Math.random() * track.durations[index];
            }
            return {...track, timeline, started: previousStart ??
                (track.preparedOrigin ? undefined : now - phase)};
        });
        return data ? square.refreshLocGeometry(data, animations) : square.installSceneryAnimations(animations);
    }

    instanceHost.uploadHost = uploadHost;
    const mapLoadHost = {
        renderer, mapManager, uploadHost, squareBuildInput, worker, getSquareNpcBundles,
        uploadMaterials, loadVisibleNpcModels, installLocAnimations,
        locSourceUpdate: clientManifest.source === "cache" && assets.textureIds ?
            (mx, mz, locRevision) => ({locRevision, locUpdates: renderer.getLocUpdates(mx, mz),
                sceneryVars, loadedTextureIds: new Set(layers.keys())}) : undefined,
        loadNpcModel(type, model) {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            return loadNpc(type, entry, model);
        },
    };

    function installSquare(key, scene, current, signal, instance, onQueued) {
        return queueLoadMap(mapLoadHost, key, {scene, current, signal, instance, onQueued});
    }

    uploadActor(avatarBuffer, avatar);
    const entityTintUniform = gl.getUniformLocation(program, "entityTint");
    const viewUniform = gl.getUniformLocation(program, "viewMatrix");
    const projectionUniform = gl.getUniformLocation(program, "projectionMatrix");
    const actorKindUniform = gl.getUniformLocation(program, "actorKind");
    const actorPlaneUniform = gl.getUniformLocation(program, "actorPlane");
    const mapOriginUniform = gl.getUniformLocation(program, "mapOrigin");
    const cameraEyeUniform = gl.getUniformLocation(program, "cameraEye");
    renderer.brightnessUniform = gl.getUniformLocation(program, "u_brightness");
    renderer.colorBandingUniform = gl.getUniformLocation(program, "u_colorBanding");
    const footprintHalfUniform = gl.getUniformLocation(program, "actorFootprintHalf");
    const elevationUniform = gl.getUniformLocation(program, "actorElevation");
    gl.uniform1i(gl.getUniformLocation(program, "u_heightMap"), 2);
    const borderUniform = gl.getUniformLocation(program, "u_sceneBorderSize");
    const defaultModelInfoTexture = createModelInfoTexture(gl, new Uint16Array(64));
    const drawSceneryCommand = createSceneryDraw(gl, program, defaultModelInfoTexture, drawBackend);
    const locGroundLayer = gl.getUniformLocation(program, "locGroundLayer");
    const depthLayerUniform = gl.getUniformLocation(program, "sceneDepthLayer");
    let currentDepthLayer = 0;
    function setDepthLayer(layer) {
        if (layer === currentDepthLayer) return;
        gl.uniform1f(depthLayerUniform, layer);
        currentDepthLayer = layer;
    }
    const offsetUniform = gl.getUniformLocation(program, "offset");
    const facingUniform = gl.getUniformLocation(program, "facing");
    const projectilePitchUniform = gl.getUniformLocation(program, "projectilePitch");
    gl.uniform2f(projectilePitchUniform, 1, 0);
    const playerPoseRowUniform = gl.getUniformLocation(program, "playerPoseRow");
    const playerDrawBatch = createPlayerDrawBatch(gl, program);
    const actorAlphaPassUniform = gl.getUniformLocation(program, "actorAlphaPass");
    const textureScrollUniform = gl.getUniformLocation(program, "textureScrolls[0]");
    const texturePhaseUniform = gl.getUniformLocation(program, "texturePhase");

    function drawBuffer(target, count, start = 0) {
        gl.bindVertexArray(layouts.get(target));
        gl.drawArrays(gl.TRIANGLES, start / 9, count / 9);
    }

    const controls = installOrbit(canvas, scheduleDraw, renderer.osrsClient.cameraPitchRelaxed);
    let view;
    let local = receiveUpdate(undefined, position, performance.now(), renderer.playerRenderState);
    let disposed = false;
    let players = new Map();
    let npcs = new Map();
    const npcInstanceFlush = new NpcInstanceFlushController(worker);
    let npcInstances = [];
    let npcBundles = new WeakMap();
    let visibleNpcTypes = new Set();
    const npcMeshes = new Map();
    let nextNpcActor = 0;
    let loadingNpcModels = 0;
    const displayedNpcPoseOrders = new WeakMap();
    const completedNpcPoses = new WeakMap();
    const npcPoses = createNpcPoseCache({
        worker, isActive: () => !disposed && !signal.aborted,
        isVisible: type => visibleNpcTypes.has(type), getEntry: type => npcMeshes.get(type),
        uploadPose(geometry, opaqueEnd, type) {
            const buffer = gl.createBuffer();
            try {
                uploadActor(buffer, geometry, undefined, opaqueEnd, type);
            } catch (error) {
                gl.deleteBuffer(buffer);
                throw error;
            }
            return buffer;
        },
        releaseBuffer,
        onPoseReady(owner, track, buffer, order) {
            const npc = npcs.get(owner.id);
            if (!npc || npc.spawn !== owner.spawn || npc.type !== owner.type || npc.sequenceTrack?.delay === 0 ||
                npc.movementTrack?.seqId !== track.sequenceId) return;
            if ((displayedNpcPoseOrders.get(npc.spawn) ?? 0) >= order) return;
            completedNpcPoses.set(npc.spawn, { track, buffer, order });
        },
        onDraw: scheduleDraw,
    });

    function forgetActor(actor) {
        if (!disposed && !signal.aborted) void worker.queueLoad("forget-actor", actor).catch(() => {});
    }

    function releaseNpc(entry) {
        if (entry.buffer) releaseBuffer(entry.buffer);
        npcPoses.releaseEntry(entry);
        forgetActor(entry.actor);
    }

    const playerRenderer = createPlayerRenderer({
        worker, signal, seqTypeLoader, cacheAnimationLoaders, textureSize, defaultPlayer: { buffer: avatarBuffer, count: avatar.length },
        createBuffer: () => gl.createBuffer(), uploadActor, releaseBuffer,
        transparentTextures: new Set(clientManifest.transparentTextureIds),
        assignMaterial, uploadMaterials, poseTexture, scheduleDraw, getResidentNpcMovement: npcPoses.getResident,
    });
    const projectileManager = clientState?.projectileManager ?? new ProjectileManager();
    const gfxManager = clientState?.gfxManager ?? new GfxManager();
    const spotAnimCache = new SpotAnimGpuCache(worker, signal, textureSize,
        new Set(clientManifest.transparentTextureIds),
        { assign: assignMaterial, upload: uploadMaterials, layers },
        geometry => uploadHost.createBuffer(geometry), releaseBuffer, scheduleDraw);
    const groundItems = new GroundItemMeshes({worker, signal, textureSize, assignMaterial, uploadMaterials,
        upload: (geometry, faceBias) => uploadHost.createBuffer(geometry, false, faceBias), release: releaseBuffer, scheduleDraw});
    const headings = new HeadingIndicators(renderer.osrsClient, uploadHost);
    const projectileRenderer = new ProjectileRenderer(spotAnimCache);
    const gfxRenderer = new GfxRenderer(spotAnimCache);

    function placeActor(offset, heading, planes, first, second = first) {
        if (planes && !actorInFrustum(planes, offset, actorBufferBounds.get(first),
            actorBufferBounds.get(second))) return false;
        gl.uniform3f(offsetUniform, ...offset);
        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
        return true;
    }

    function actorGrounding(actor, offset, halfSize) {
        const tileX = Math.floor(offset[0] + baseX + 32), tileZ = Math.floor(offset[2] + baseZ + 32);
        const deck = actorDeck(actor);
        const key = !deck && instanceHost.instanceTerrain ? "instance" : `${tileX >> 6},${tileZ >> 6}`;
        const square = isDeckActor(actor) ? deck?.meshes?.get(key) : drawnMeshes().get(key);
        if (!square) return;
        const plane = resolveHeightSamplePlaneForLocal(square, actor.level, tileX - square.x, tileZ - square.z);
        return { square, plane, halfSize, elevation: actor.elevation ?? 0 };
    }

    function bindActorSquare(square) {
        gl.uniform1i(borderUniform, square.size ? 0 : SCENE_BORDER_SIZE);
        gl.activeTexture(gl.TEXTURE2);
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, square.heightMapTexture);
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform3f(mapOriginUniform, square.x - baseX - 32, TERRAIN_Y_ORIGIN, square.z - baseZ - 32);
    }

    let frameEye, activeTransform;
    function bindWorldEntity(id) {
        const transform = renderer.worldEntityAnimator.getTransform(id);
        if (activeTransform === transform) return;
        activeTransform = transform;
        const tint = transform?.sceneTintHsl;
        if (tint === undefined) gl.uniform4f(entityTintUniform, 0, 0, 0, 0);
        else gl.uniform4f(entityTintUniform, tint >> 10, (tint >> 7) & 7, tint & 127, 127);
        gl.uniformMatrix4fv(viewUniform, false, transform?.modelView ?? view.viewMatrix);
        gl.uniform3fv(cameraEyeUniform, transform?.eye ?? frameEye);
    }

    function drawActor(actor, now, buffer, count, offset, planes, npcMesh, translucentDraws,
        poseRow = -1, { slot, alphaOnly = false, faces } = {}) {
        const grounding = slot ?? actorGrounding(actor, offset,
            footprintHalf(npcMesh ? npcFootprint(actor) : playerFootprint(actor, now)));
        if (!grounding) return;
        const { square, plane, halfSize, elevation } = grounding;
        const lift = npcMesh ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS
            : playerActionLift(actor, square.worldViewId, ACTOR_GROUND_CLEARANCE_MODEL_UNITS);
        function drawGroundedPose(layout, start = 0, end = count, indices, alpha = false) {
            bindWorldEntity(square.worldViewId);
            bindActorSquare(square);
            gl.uniform1i(actorKindUniform, npcMesh ? 2 : faces ? 4 : 1);
            gl.uniform1i(playerPoseRowUniform, poseRow);
            gl.uniform1ui(actorPlaneUniform, plane);
            gl.uniform1f(footprintHalfUniform, halfSize);
            gl.uniform1f(elevationUniform, elevation + lift - ACTOR_GROUND_CLEARANCE_MODEL_UNITS);
            gl.bindVertexArray(layout);
            if (indices) {
                painterBuffer ??= gl.createBuffer();
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, painterBuffer);
                if (uploadedPainterIndices !== indices) {
                    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.DYNAMIC_DRAW);
                    uploadedPainterIndices = indices;
                }
                if (alpha) gl.drawElements(gl.TRIANGLES, indices.length, gl.UNSIGNED_INT, 0);
                else drawNpcPriorityPass(gl, indices.length);
            } else {
                gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);
            }
            gl.uniform1i(actorKindUniform, 0);
        }

        function drawPose(layout, first) {
            const bounds = actorBufferBounds.get(first);
            if (npcMesh) displayedNpcPoses.set(actor.spawn, first);
            const opaqueEnd = first === npcMesh?.buffer ? npcMesh.opaqueEnd : bounds.opaqueEnd;
            let playerIndices;
            if (faces) {
                const matrix = renderer.worldEntityAnimator.getTransform(square.worldViewId)?.matrix ?? view.matrix;
                const y = offset[1] + (elevation + lift - (halfSize > 0 ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS : 0)) / 128;
                playerIndices = playerFaceOrder(faces, matrix, heading, offset[0], y, offset[2]);
                if (!playerIndices.length) return;
            }
            const splitAlpha = opaqueEnd === undefined ? (faces?.hasAlpha ?? bounds.hasAlpha) : opaqueEnd < count;
            if (splitAlpha) {
                const matrix = renderer.worldEntityAnimator.getTransform(square.worldViewId)?.matrix ?? view.matrix;
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2] +
                    matrix[15] - view.matrix[15];
                translucentDraws.push({
                    depth, writeDepth: !!npcMesh,
                    draw() {
                        gl.uniform3f(offsetUniform, ...offset);
                        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
                        gl.uniform1i(actorAlphaPassUniform, opaqueEnd === undefined ? 2 : 3);
                        drawGroundedPose(layout, opaqueEnd ?? 0, count, playerIndices, true);
                        gl.uniform1i(actorAlphaPassUniform, 0);
                    },
                });
            }
            if (alphaOnly || opaqueEnd === 0) return;
            if (splitAlpha && opaqueEnd === undefined) gl.uniform1i(actorAlphaPassUniform, 1);
            const painter = npcMesh && usesNpcPriorityPass(actor.baseType ?? actor.modelType) &&
                (actor.worldViewId ?? -1) < 0 ? bounds.painter : undefined;
            const indices = painter ? getPainterIndices(painter, view.matrix, heading) : playerIndices;
            drawGroundedPose(layout, 0, opaqueEnd ?? count, indices);
            if (splitAlpha) gl.uniform1i(actorAlphaPassUniform, 0);
        }
        const heading = slot?.heading ?? actorHeading(actor, now);
        const name = actor.movementName;
        if (npcMesh && actor.sequenceTrack && !actor.sequenceTrack.delay) {
            const action = playerRenderer.npcActions.getFrameGeometry(actor, now);
            if (action && placeActor(offset, heading, planes, action.buffer)) {
                playerRenderer.npcActions.rememberActionShown(actor, action, now);
                npcPoses.touch(action.buffer);
                count = action.count;
                drawPose(layouts.get(action.buffer), action.buffer);
            } else if (!action && buffer && placeActor(offset, heading, planes, buffer)) {
                drawPose(layouts.get(buffer), buffer);
            }
            return;
        }
        const movement = npcMesh && resolveUnbatchedNpcGeometry(actor, npcMesh);
        if (!movement) {
            const fallback = npcMesh && playerRenderer.npcActions.getMovementFallback(actor, actor.movementTrack, now);
            if (fallback) {
                buffer = fallback.buffer;
                count = fallback.count;
                npcPoses.touch(buffer);
            }
            // A GPU pose can extend outside the rest geometry's CPU bounds.
            if (buffer && placeActor(offset, heading, poseRow >= 0 ? undefined : planes, buffer)) {
                drawPose(layouts.get(buffer), buffer);
            }
            return;
        }

        const { animation, sample: movementTime, current } = movement;
        const displayedOrder = displayedNpcPoseOrders.get(actor.spawn) ?? 0;
        const completed = completedNpcPoses.get(actor.spawn);
        const ready = completed?.track === animation && npcPoses.isResident(completed.buffer) &&
            completed.order > displayedOrder ? completed.buffer : undefined;
        const fallback = !current && !ready && playerRenderer.npcActions.getMovementFallback(actor, animation, now);
        const pose = current ?? ready ?? fallback?.buffer ?? buffer;
        if (pose && !placeActor(offset, heading, planes, pose)) return;
        npcPoses.queue(actor, npcMesh, name, animation, movementTime, now);
        if (!pose) return;
        if (current || ready) {
            playerRenderer.npcActions.rememberMovementShown(actor, animation, pose, now);
            displayedNpcPoseOrders.set(actor.spawn, npcPoses.markDisplayed(actor.spawn));
        }
        count = fallback?.count ?? npcPoses.getResident(pose)?.count ?? count;
        npcPoses.touch(pose);
        drawPose(layouts.get(pose), pose);
    }

    function drawNearbyPlayers(visiblePlayers, models, now, planes, translucentDraws, projectActorOverlay, icons) {
        const batches = new Map();
        for (const player of visiblePlayers) {
            const model = models.get(player);
            if (!model) continue;
            const at = actorPosition(player, now);
            const halfSize = footprintHalf(playerFootprint(player, now));
            const offset = [at.x - baseX - 31.5, groundY(at.x, at.z, halfSize, player.level, actorDeck(player)), at.z - baseZ - 31.5];
            if (!isDeckActor(player) && model.poseRow === undefined &&
                !actorInFrustum(planes, offset, actorBufferBounds.get(model.buffer))) continue;
            const grounding = actorGrounding(player, offset, halfSize);
            if (!grounding) continue;
            const { square } = grounding;
            appendPlayerPrayer(icons, player, h => projectActorOverlay(offset, h, square.worldViewId),
                actorBufferBounds.get(model.buffer)?.top ?? 200 / 128);
            if (model.faces) {
                drawActor(player, now, model.buffer, model.count, offset, undefined, undefined,
                    translucentDraws, model.poseRow, {faces: model.faces});
                continue;
            }
            let bySquare = batches.get(model);
            if (!bySquare) batches.set(model, bySquare = new Map());
            let slots = bySquare.get(square);
            if (!slots) bySquare.set(square, slots = []);
            slots.push({ player, offset, heading: actorHeading(player, now), ...grounding });
        }
        for (const [model, bySquare] of batches) {
            const { buffer, count, poseRow = -1 } = model;
            const { hasAlpha } = actorBufferBounds.get(buffer);
            for (const [square, slots] of bySquare) {
                if (slots.length === 1) {
                    const [slot] = slots;
                    drawActor(slot.player, now, buffer, count, slot.offset, undefined, undefined,
                        translucentDraws, poseRow, { slot });
                    continue;
                }
                bindWorldEntity(square.worldViewId);
                bindActorSquare(square);
                gl.uniform1i(actorKindUniform, 1);
                gl.uniform1i(playerPoseRowUniform, poseRow);
                if (hasAlpha) gl.uniform1i(actorAlphaPassUniform, 1);
                playerDrawBatch.drawPlayerSlots(playerBatchLayout(buffer), slots, count / 9);
                gl.uniform1i(actorKindUniform, 0);
                if (hasAlpha) {
                    gl.uniform1i(actorAlphaPassUniform, 0);
                    for (const slot of slots) {
                        // Preserve terrain and actor depth ordering in the shared alpha pass.
                        drawActor(slot.player, now, buffer, count, slot.offset, undefined, undefined,
                            translucentDraws, poseRow, { slot, alphaOnly: true });
                    }
                }
            }
        }
    }

    function getSquareNpcBundles(scene, worldViewId) {
        if (scene.farOnly) return [];
        let bundles = npcBundles.get(scene);
        if (!bundles) {
            const deckView = worldViewId === undefined ? undefined : worldViews().getWorldView(worldViewId);
            const instances = worldViewId === undefined ? squareNpcInstances(npcInstances, ...scene.square, renderer.getPlayerRawPlane()) :
                npcInstances.filter(npc => deckView && npc.worldViewId === worldViewId &&
                    ((npc.x + deckView.baseX) >> 6) === scene.square[0] &&
                    ((npc.z + deckView.baseY) >> 6) === scene.square[1]);
            bundles = createNpcRenderBundles(instances, npcMeshes);
            npcBundles.set(scene, bundles);
        }
        return bundles;
    }

    function* installedNpcBundles() {
        for (const [key, scene] of drawnSources()) {
            if (drawnMeshes().has(key)) yield* getSquareNpcBundles(scene);
        }
        for (const deck of renderer.worldEntityOverlays.values()) {
            for (const [key, square] of deck.meshes ?? []) yield* getSquareNpcBundles(deck.sources.get(key), square.worldViewId);
        }
    }

    function loadVisibleNpcModels(now = performance.now()) {
        if (disposed || signal.aborted) return;
        const nearest = new Map();
        for (const { template, instances } of installedNpcBundles()) {
            if (template.buffer || template.loading || template.missing || template.retryAt > now) continue;
            for (const npc of instances) {
                const distance = Math.max(Math.abs(npc.x - local.x), Math.abs(npc.z - local.z));
                nearest.set(npc.type, Math.min(distance, nearest.get(npc.type) ?? Infinity));
            }
        }
        const available = Math.max(0, MAX_NPC_MODEL_REQUESTS - loadingNpcModels);
        const ordered = [...nearest].sort((a, b) => a[1] - b[1]);
        for (const [type] of ordered.slice(0, available)) {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            void loadNpc(type, entry);
        }
    }

    async function loadNpc(type, entry, built) {
        const current = () => !disposed && !signal.aborted && npcMeshes.get(type) === entry;
        try {
            const model = await (built ?? worker.queueLoad("npc", { type, actor: entry.actor, textureSize, layers: textureIdIndexMap }, signal));
            if (model?.skipped) return;
            if (model?.error) throw new Error(model.error);
            if (!current()) return;
            if (!model) {
                entry.animationReady = false;
                entry.missing = true;
                return;
            }
            let frame = model;
            if (model.textures.length) {
                entry.layers = new Map();
                for (const [id] of model.textures) {
                    const layer = assignMaterial(id);
                    if (layer !== undefined) entry.layers.set(id, layer);
                }
                [frame] = await Promise.all([
                    model.geometry ? model : worker.queueLoad("npc-geometry", { type, actor: entry.actor, layers: entry.layers }, signal),
                    uploadMaterials(model.textures, model.textureScrolls, current),
                ]);
                if (!current()) return;
            }
            const { geometry, opaqueEnd } = frame;
            entry.opaqueEnd = opaqueEnd;
            entry.count = geometry.length;
            entry.materialsReady = true;
            entry.animationReady = model.animated;
            if (!built) {
                if (entry.animationReady) scheduleDraw();
                await nextUpload(visibleNpcTypes.has(type));
            }
            if (!current()) return;
            entry.buffer = gl.createBuffer();
            uploadActor(entry.buffer, geometry, undefined, opaqueEnd, type);
            globalThis.sceneProbe?.event("actorReady", {bundled: !!built, animated: !!entry.animationReady, bytes: geometry.byteLength});
            scheduleDraw();
        } catch (error) {
            if (current() && error.name !== "AbortError") {
                if (entry.buffer) {
                    releaseBuffer(entry.buffer);
                    entry.buffer = undefined;
                }
                entry.retryAt = performance.now() + NPC_MODEL_RETRY_MS;
                console.warn(`Could not load NPC model ${type}; will retry while visible`, error);
            }
        } finally {
            entry.loading = false;
            loadingNpcModels--;
            if (!current()) forgetActor(entry.actor);
            loadVisibleNpcModels();
        }
    }

    const heightSampler = {
        getHeightSamplePlaneForTile(x, z, plane) {
            const square = mapManager.getMapForWorldTile(x, z);
            return square ? resolveHeightSamplePlaneForLocal(square, plane, x - square.x, z - square.z) : plane;
        },
        getTileHeightAtPlane(x, z, plane) {
            const square = mapManager.getMapForWorldTile(x, z);
            return TERRAIN_Y_ORIGIN + sampleHeightAtExactPlane(square, x, z, plane);
        },
    };

    function groundY(x, z, halfSize, plane, deck) {
        const tileX = Math.floor(x + 0.5), tileZ = Math.floor(z + 0.5);
        const u = x + 0.5 - tileX, v = z + 0.5 - tileZ;
        const key = !deck && instanceHost.instanceTerrain ? "instance" : `${tileX >> 6},${tileZ >> 6}`;
        const square = (deck ? deck.sources : drawnSources())?.get(key);
        const mesh = (deck ? deck.meshes : drawnMeshes())?.get(key);
        const mapLevel = mesh ? resolveHeightSamplePlaneForLocal(mesh, plane, tileX - mesh.x, tileZ - mesh.z) : plane;
        if (mesh && square) {
            return TERRAIN_Y_ORIGIN + sampleActorStandingHeightForWorldTile(mesh, mapLevel,
                x + 0.5, z + 0.5, halfSize) + (halfSize > 0 ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS / 128 : 0);
        }
        if (deck) return TERRAIN_Y_ORIGIN;
        const fallback = square ?? center;
        if (!fallback) return TERRAIN_Y_ORIGIN;
        const south = heightAt(tileX, tileZ, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ, fallback, mapLevel) * u;
        const north = heightAt(tileX, tileZ + 1, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ + 1, fallback, mapLevel) * u;
        return south * (1 - v) + north * v - 1.5;
    }

    function advanceNpcs(now) {
        npcEcs.updateClient(local, players, now);
    }

    function playerById(id) {
        return local.serverId === id ? local : players.get(id);
    }

    const projectileEndpoints = {
        renderer, actorPosition, playerById, getNpc: id => npcs.get(id),
        ground(x, z, plane, id) {
            const deck = renderer.worldEntityOverlays.get(id);
            if (id !== undefined && !deck) return 0;
            return (TERRAIN_Y_ORIGIN - groundY(x, z, 0, plane, deck)) * 128;
        },
    };
    const projectileEndpoint = (endpoint, cycle, actorOnly) =>
        resolveProjectileEndpoint(projectileEndpoints, endpoint, cycle, actorOnly);

    function drawEffects(now, translucentDraws, level, target) {
        const gfxPlacement = {renderer, level, baseX, baseZ, groundY};
        function drawPass(visual, model, pose, offset, start, end, alphaPass, worldViewId) {
            bindWorldEntity(worldViewId);
            gl.uniform3f(offsetUniform, ...offset);
            gl.uniform2f(facingUniform, Math.cos(pose.yaw), -Math.sin(pose.yaw));
            gl.uniform2f(projectilePitchUniform, Math.cos(pose.pitch), Math.sin(pose.pitch));
            gl.uniform1i(actorKindUniform, 3);
            gl.uniform1i(actorAlphaPassUniform, alphaPass);
            drawBuffer(model.buffer, end - start, start);
            gl.uniform1i(actorKindUniform, 0);
            gl.uniform1i(actorAlphaPassUniform, 0);
            gl.uniform2f(projectilePitchUniform, 1, 0);
        }
        if (target) {
            const ground = heightSampler.getTileHeightAtPlane(target.x / 128, target.z / 128, level);
            headings.draw(now, target, ground, baseX, baseZ, view, translucentDraws, drawPass);
        }
        projectileRenderer.drawFrame(projectileManager, now, {
            resolve: projectileEndpoint, level, baseX, baseZ, heightOrigin: TERRAIN_Y_ORIGIN,
            matrix: view.matrix, translucentDraws, drawPass,
        });
        gfxRenderer.drawFrame(gfxManager, now, {
            actors: npcEcs.actors, matrix: view.matrix, translucentDraws, drawPass, playerById,
            worldPlacement({tile, height, worldViewId}) {
                return getGfxPlacement(gfxPlacement, tile.x, tile.y, tile.level, height, worldViewId);
            },
            playerPlacement(player, height) {
                const {x, z} = actorPosition(player, now);
                const deck = actorDeck(player);
                if (isDeckActor(player) && !deck) return;
                const result = getGfxPlacement(gfxPlacement, x, z, player.level, height, deck?.view.id,
                    footprintHalf(playerFootprint(player, now)));
                if (result) result.yaw = -actorHeading(player, now);
                return result;
            },
            npcPlacement(actor, height) {
                const npc = npcs.get(actor.id);
                if (!npc) return;
                const center = ((npc.size ?? 1) - 1) / 2;
                const at = actorPosition(npc, now);
                const deck = worldViews().getWorldView(npc.worldViewId);
                return getGfxPlacement(gfxPlacement, at.x + center + (deck?.baseX ?? 0), at.z + center + (deck?.baseY ?? 0),
                    npc.level, height, deck?.id);
            },
        });
    }

    let interactionTime;
    const frustum = new Frustum();
    function draw(now, level) {
        const frameCycle = now / 20;
        const cycle = Math.floor(frameCycle);
        const animator = renderer.worldEntityAnimator;
        ensureWorldEntityOverlaysLoaded(renderer, deckHost, now);
        tickWorldEntities(renderer, cycle, frameCycle % 1);
        advanceNpcs(now);
        interactionTime = now;
        const localTile = actorPosition(local, now);
        const localDeck = actorDeck(local);
        const viewId = local.worldViewId ?? localDeck?.view.id;
        const target = sailingCameraTarget(renderer.osrsClient, viewId);
        const projection = target ?? (localDeck && projectDeckToWorld(renderer, localDeck.view.id,
            (localTile.x + 0.5) * 128, (localTile.z + 0.5) * 128));
        const position = projection ? {x: projection.x / 128 - 0.5, z: projection.z / 128 - 0.5} :
            isDeckActor(local) ? (renderer.getRootPosition(local) ?? localTile) : localTile;
        const minimapPosition = projection && !target
            ? {x: Math.round(projection.x) / 128 - 0.5, z: Math.round(projection.z) / 128 - 0.5}
            : position;
        const placements = placeWorldEntities(renderer.osrsClient, {
            local, players, npcs, now, level, playerFraction: local.renderState?.fraction,
        });
        const presentMinimap = () => publishMinimapView(renderer, drawnMeshes(), minimapPosition, projection ? 0 : level, Math.PI - controls.orbit.yaw,
            players, npcs, now, instanceHost.instanceTerrain?.minimapMap, local, placements);
        const {cameraViewport, widgetManager} = renderer.osrsClient;
        const viewport = cameraViewport.scene(widgetManager, canvas);
        const height = resolveCameraFocusHeight({
            client: renderer.osrsClient, root: drawnMeshes(), rootPlane: level, viewId,
            deck: localDeck, player: local, position: localTile, target,
        }, cameraViewport.followHeight);
        const rootBase = isDeckActor(local) ? worldViews().rootBase : undefined;
        view = updateCameraFollow(renderer, controls.orbit, position, TERRAIN_Y_ORIGIN + height / 128, baseX, baseZ,
            viewport, frameCycle, target, {
                root: drawnMeshes(), plane: target ? level : local.level,
                baseX: rootBase?.[0] ?? clientState.baseX, baseZ: rootBase?.[1] ?? clientState.baseY,
                locTypes: renderer.osrsClient.locTypeLoader,
            });
        const eye = view.ray(0, 0).eye;
        let squareReady = instanceHost.instance
            ? instanceHost.instance.applied > 0
            : mapManager.isSquareDrawnAt(position.x + 0.5, position.z + 0.5);
        const frameDistance = updateMapStreaming(renderer, position, eye[0] + baseX + 32, eye[2] + baseZ + 32,
            !!instanceHost.instance || clientState?.inInstance, refreshMapGrid, isDeckActor(local));
        refreshMapGrid = false;
        if (!instanceHost.instance && mapManager.isWaitingForFullScene()) squareReady = false;
        if (beginSceneFrame(renderer, gl, canvas, program, squareReady, now, viewport)) {
            globalThis.sceneProbe?.draw(mapManager, squareReady, true);
            renderer.interactionView = undefined;
            renderer.osrsClient.sceneGeometry = undefined;
            renderer.osrsClient.runMouseFollowingTimers();
            if (renderer.worldImageMasked) maskWorldImage(gl);
            presentMinimap();
            return;
        }
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        const {cullTile, renderDistance, lodDistance} = prepareWorldFrame(renderer, gl, frameDistance);
        const {x: playerX, y: playerZ} = cullTile;
        gl.uniformMatrix4fv(projectionUniform, false, view.projectionMatrix);
        gl.uniformMatrix4fv(viewUniform, false, view.viewMatrix);
        gl.uniform3fv(cameraEyeUniform, eye);
        frameEye = eye;
        activeTransform = undefined;
        gl.uniform4f(entityTintUniform, 0, 0, 0, 0);
        animator.compose(view, eye, baseX + 32, baseZ + 32, TERRAIN_Y_ORIGIN, placements);
        gl.uniform1f(foliageLayerUniform, layers.get(TREE_FOLIAGE_TEXTURE) ?? -1);
        if (textureScrollsDirty) {
            gl.uniform4fv(textureScrollUniform, textureScrolls);
            textureScrollsDirty = false;
        }
        // One scroll unit per 20 ms, with 128 units per repeat.
        gl.uniform1f(texturePhaseUniform, (now % 2560) / 2560);
        gl.uniform2f(facingUniform, 1, 0);
        frustum.setPlanes(view.matrix);
        const planes = frustum.planes;
        mapManager.updateVisibleMaps(drawnSources(), drawnMeshes(), playerX, playerZ, renderDistance, !!instanceHost.instance,
            square => frustum.intersectsBox(square.bounds, square.x - baseX, square.z - baseZ));
        const cameraTile = {x: Math.floor(eye[0] + baseX + 32), y: Math.floor(eye[2] + baseZ + 32)};
        const playerTile = {x: Math.floor(position.x + 0.5), y: Math.floor(position.z + 0.5)};
        const roofPlaneLimit = renderer.roofPlaneLimit = computeFrameRoofPlaneLimit(renderer, mapManager, {
            playerRawPlane: level, cameraPitch: pitchAngle(view.pitch),
            cameraTile, playerTile, targetTile: playerTile,
            roofPlayerTile: isDeckActor(local) ? undefined : playerTile,
        });
        // gf.cj keeps the static scene on an overlap, but submits no child
        // actors, effects or interaction tags. Keep the resident geometry animated.
        const interactiveDeckSquares = [], deckSquares = [];
        for (const deck of renderer.worldEntityOverlays.values()) {
            const movement = animator.getMovement(deck.view.id);
            if (!movement || !isMapWithinRenderDistance({x: movement.x, z: movement.z}, playerX, playerZ, renderDistance)) continue;
            const placement = placements?.get(deck.view.id);
            for (const square of deck.meshes?.values() ?? []) {
                deckSquares.push(square);
                if (placement && !placement.hidden) interactiveDeckSquares.push(square);
            }
        }
        renderer.setInteractionView({view, baseX, baseZ, rawPlane: level, deckSquares: interactiveDeckSquares, placements,
            worldViewId: localDeck?.view.id});
        const overlayMatrix = view.matrix;
        const css = viewportRect(viewport, canvas.clientWidth, canvas.clientHeight);
        const output = viewportRect(viewport, canvas.width, canvas.height);
        renderer.updateSceneGeometry(
            (x, height, y) => {
                const point = projectOverlay(overlayMatrix, x - baseX - 32, height, y - baseZ - 32, css.width, css.height);
                if (point) return [point[0] + css.x, point[1] + css.y];
            },
            heightSampler,
        );
        updateAnimatedLocs(renderer, now, deckSquares);
        checkFrameInteractions(renderer);
        const translucentDraws = [];
        // Keep back-face culling enabled for terrain and actor draws.
        gl.enable(gl.CULL_FACE);
        const firstSquare = drawnMeshes().values().next().value;
        if (firstSquare) {
            bindActorSquare(firstSquare);
        }
        const area = visibleMapArea(renderer);
        for (const square of [...mapManager.visibleMaps, ...deckSquares]) {
            const moving = square.worldViewId !== undefined;
            if (!moving && !isGeometryMapVisible(mapManager, square, cullTile, renderDistance)) continue;
            const visibility = squareVisibility(square, area);
            if (visibility < 0) {
                // Maintain item model residency independently of the draw filter.
                groundItems.rebuildGroundItemsForMap(square, level);
                continue;
            }
            const mixedArea = visibility === 0 ? area : undefined;
            bindWorldEntity(square.worldViewId);
            const matrix = animator.getTransform(square.worldViewId)?.matrix ?? view.matrix;
            const alphaStart = translucentDraws.length;
            const offsetX = square.x - baseX, offsetZ = square.z - baseZ;
            const inFrustum = bounds => frustum.intersectsBox(bounds, offsetX, offsetZ);
            const batch = ranges => moving ? 0 : sceneryBatchVisibility(ranges, square, cullTile,
                renderDistance, frustum, offsetX, offsetZ);
            const visible = range => moving || sceneryRangeVisible(range, square, cullTile, renderDistance, inFrustum);
            const roofMask = moving ? undefined : renderer.roofCutaway.getMask(square);
            const planeLimit = moving ? 3 : roofPlaneLimit;
            const culling = {map: square, point: cullTile, lodDistance, moving, roofPlaneLimit: planeLimit, roofMask, area: mixedArea};
            for (const track of square.sceneryAnimations) {
                if (mixedArea !== undefined && !sceneryRangeInArea(track, square, mixedArea)) continue;
                if (!roofRangeVisible(track, track.planeCullLevel ?? 0, planeLimit, roofMask) || !visible(track)) continue;
                const index = track.frame;
                const frame = track.frames[index < 0 ? track.baseFrame : index];
                if (!frame) continue;
                const [[first, count], [alphaFirst, alphaCount]] = frame;
                const [dx, dy, dz] = track.offset;
                gl.uniform3f(offsetUniform, offsetX + dx, dy, offsetZ + dz);
                if (count) {
                    setDepthLayer(track.depthLayer);
                    if (track.groundPlane !== undefined) {
                        bindActorSquare(square);
                        gl.uniform1i(locGroundLayer, track.groundPlane + 1);
                    }
                    gl.bindVertexArray(layouts.get(track.buffer));
                    gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, first);
                    if (track.groundPlane !== undefined) gl.uniform1i(locGroundLayer, 0);
                }
                if (alphaCount) {
                    const center = track.bounds.min.map((v, axis) => (v + track.bounds.max[axis]) / 2);
                    translucentDraws.push({buffer: track.buffer, offsetX: offsetX + dx, offsetY: dy, offsetZ: offsetZ + dz,
                        start: alphaFirst, count: alphaCount, indexed: true, square, groundPlane: track.groundPlane, depthLayer: track.depthLayer,
                        depth: matrix[3] * (offsetX + center[0]) + matrix[7] * center[1] +
                            matrix[11] * (offsetZ + center[2])});
                }
            }
            gl.uniform3f(offsetUniform, offsetX, 0, offsetZ);
            const opaque = square.nativeScenery && filterSceneryRanges(square, visible, batch, culling);
            gl.bindVertexArray(layouts.get(square.terrainBuffer));
            if (square.indexCount) drawTerrain(gl, square, moving ? {x: square.x, y: square.z} : cullTile,
                moving ? Infinity : renderDistance, moving ? () => true : inFrustum,
                moving ? Infinity : lodDistance, planeLimit, roofMask, mixedArea, setDepthLayer, level);
            const drawNativeScenery = geometry => commands => {
                const {buffer, modelInfoTexture} = geometry.nativeScenery;
                if (commands.some(command => command.contoured)) bindActorSquare(square);
                drawSceneryCommand(layouts.get(buffer), modelInfoTexture, offsetX, offsetZ, commands);
            };
            for (const geometry of [square, square.doors]) {
                if (!geometry?.nativeScenery) continue;
                const drawNative = drawNativeScenery(geometry);
                const commands = geometry === square ? opaque : filterSceneryRanges(geometry, visible, batch, culling);
                if (commands.length) drawNative(commands);
                addLocAlphaDraws(geometry, matrix, offsetX, offsetZ, translucentDraws, visible, batch, culling, drawNative);
            }
            for (const track of square.locTracks) {
                if (mixedArea !== undefined && !sceneryRangeInArea(track, square, mixedArea)) continue;
                if (!roofRangeVisible(track, track.planeCullLevel, planeLimit, roofMask) || !visible(track)) continue;
                const frame = track.frames[track.frame < 0 ? track.baseFrame : track.frame];
                if (!frame) continue;
                const [x,y,z] = track.offset;
                const [[first,count],[alphaFirst,alphaCount]] = frame;
                gl.uniform3f(offsetUniform, offsetX+x, y, offsetZ+z);
                if (count) {
                    setDepthLayer(track.depthLayer);
                    drawBuffer(track.buffer, count*9, first*9);
                }
                if (alphaCount) translucentDraws.push({buffer:track.buffer, offsetX:offsetX+x, offsetY:y,
                    offsetZ:offsetZ+z, start:alphaFirst*9, count:alphaCount*9, depthLayer:track.depthLayer,
                    depth:matrix[3]*(offsetX+x)+matrix[7]*y+matrix[11]*(offsetZ+z)});
            }
            groundItems.rebuildGroundItemsForMap(square, level, (mesh, stack) => {
                const {x, y, level: rawPlane} = stack.tile;
                const deck = moving ? renderer.worldEntityOverlays.get(square.worldViewId) : undefined;
                const localX = x - square.x, localZ = y - square.z;
                const basePlane = deck ? square.interactionPlane : rawPlane;
                const plane = resolveHeightSamplePlaneForLocal(square, basePlane, localX, localZ);
                const surface = square.getObjSurfaceHeight(plane, localX, localZ);
                const ground = groundY(x, y, 0, basePlane, deck) + surface / 128;
                const offsetX = x - baseX - 31.5, offsetZ = y - baseZ - 31.5;
                gl.uniform3f(offsetUniform, offsetX, ground, offsetZ);
                // GroundItemMeshBuilder uses the height sample plane and model priority 10.
                const depthLayer = plane + (10 & 7);
                if (mesh.opaqueEnd) {
                    setDepthLayer(depthLayer);
                    drawBuffer(mesh.buffer, mesh.opaqueEnd);
                }
                if (mesh.opaqueEnd < mesh.count) {
                    translucentDraws.push({buffer: mesh.buffer, offsetX, offsetY: ground, offsetZ,
                        start: mesh.opaqueEnd, count: mesh.count - mesh.opaqueEnd, depthLayer,
                        depth: matrix[3] * offsetX + matrix[7] * ground + matrix[11] * offsetZ});
                }
            }, mixedArea);
            if (moving) {
                for (let i = alphaStart; i < translucentDraws.length; i++) {
                    translucentDraws[i].worldViewId = square.worldViewId;
                    translucentDraws[i].depth += matrix[15] - view.matrix[15];
                }
            }
        }
        const nearbyPlayers = [...players.values()].filter(player => {
            if (!isDeckActor(player)) return player.level === level;
            const deck = actorDeck(player);
            return deck?.meshes?.size && placements?.get(deck.view.id)?.hidden === false;
        });
        const visibleMaps = mapManager.collectRenderGridMapIds(eye[0] + baseX + 32, eye[2] + baseZ + 32, playerX, playerZ,
            instanceHost.instanceTerrain?.sources ?? mapManager.activeSquares, drawnMeshes(), renderDistance)
            .map(key => ({source: drawnSources().get(key)}));
        for (const square of interactiveDeckSquares) {
            const deck = renderer.worldEntityOverlays.get(square.worldViewId);
            visibleMaps.push({source: deck.sources.get(`${square.x >> 6},${square.z >> 6}`), deck});
        }
        const bundlesForMap = ({source, deck}) => getSquareNpcBundles(source, deck?.view.id);
        const selection = ensureActorTileSelectionForFrame(local, nearbyPlayers, npcs,
            visibleMaps.flatMap(bundlesForMap), now);
        const visiblePlayers = playerRenderer.selectRenderPlayers(
            nearbyPlayers.filter(player => shouldRenderPlayerIndex(selection, player)), local, now,
        );
        const playerModels = playerRenderer.preparePoses([local, ...visiblePlayers], now, players.size + 1, local);
        const npcTexts = [], overheadPrayers = [];
        const projectActorOverlay = (offset, height, id) => projectOverlay(animator.getTransform(id)?.matrix ?? view.matrix,
            offset[0], offset[1] + height, offset[2], output.width, output.height);
        const localModel = playerModels.get(local);
        if (localModel) {
            const localHalf = footprintHalf(playerFootprint(local, now));
            const ground = groundY(localTile.x, localTile.z, localHalf, local.level, localDeck);
            const offset = [localTile.x - baseX - 31.5, ground, localTile.z - baseZ - 31.5];
            drawActor(local, now, localModel.buffer, localModel.count,
                offset, undefined, undefined, translucentDraws, localModel.poseRow, {faces: localModel.faces});
            if (!isDeckActor(local) || localDeck?.meshes?.size) {
                appendPlayerPrayer(overheadPrayers, local, h => projectActorOverlay(offset, h, localDeck?.view.id),
                    actorBufferBounds.get(localModel.buffer)?.top ?? 200 / 128);
            }
        }
        drawNearbyPlayers(visiblePlayers, playerModels, now, planes, translucentDraws,
            projectActorOverlay, overheadPrayers);
        const npcTypeLoader = renderer.osrsClient.npcTypeLoader;
        for (const entry of visibleMaps) {
            const {source, deck} = entry;
            if (!deck && !isMapWithinRenderDistance(source.baseX === undefined ? source.square : source,
                playerX, playerZ, renderDistance)) continue;
            for (const { template: mesh, instances } of bundlesForMap(entry)) {
                if (!mesh?.buffer && !mesh?.animationReady) continue;
                for (const npc of instances) {
                    if (!shouldRenderNpcFromMap(selection, npc)) continue;
                    const center = (npc.size - 1) / 2;
                    const at = actorPosition(npc, now);
                    const x = at.x + center + (deck?.view.baseX ?? 0);
                    const z = at.z + center + (deck?.view.baseY ?? 0);
                    const offset = [x - baseX - 31.5, groundY(x, z, footprintHalf(npcFootprint(npc)), npc.level, deck), z - baseZ - 31.5];
                    drawActor(npc, now, mesh.buffer, mesh.count, offset, deck ? undefined : planes, mesh, translucentDraws);
                    const state = npcEcs.actors.get(npc.id);
                    if (state && state.spawn === npc.spawn) {
                        const pose = displayedNpcPoses.get(npc.spawn) ?? mesh.buffer;
                        const height = actorBufferBounds.get(pose)?.top ?? npc.size ?? 1;
                        appendNpcOverlays(combatOverlay, state, cycle,
                            h => projectActorOverlay(offset, h, deck?.view.id), height, npcEcs,
                            npcTypeLoader?.load(npc.modelType ?? npc.type), npcTexts, overheadPrayers);
                    }
                }
            }
        }
        bindWorldEntity(undefined);
        drawEffects(now, translucentDraws, level, target);
        if (translucentDraws.length) {
            translucentDraws.sort((a, b) => b.depth - a.depth);
            gl.enable(gl.BLEND);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            for (let i = 0; i < translucentDraws.length; i++) {
                const { buffer, offsetX, offsetY = 0, offsetZ, start, count, draw, writeDepth, indexed, square, groundPlane,
                    drawNative, nativeCommand, worldViewId, depthLayer } = translucentDraws[i];
                bindWorldEntity(worldViewId);
                if (drawNative) {
                    const commands = [nativeCommand];
                    while (translucentDraws[i + 1]?.drawNative === drawNative) {
                        commands.push(translucentDraws[++i].nativeCommand);
                    }
                    drawNative(commands);
                } else if (draw) {
                    gl.depthMask(!!writeDepth);
                    draw();
                    gl.depthMask(true);
                } else {
                    setDepthLayer(depthLayer);
                    gl.uniform2f(facingUniform, 1, 0);
                    gl.uniform3f(offsetUniform, offsetX, offsetY, offsetZ);
                    if (indexed) {
                        if (groundPlane !== undefined) {
                            bindActorSquare(square);
                            gl.uniform1i(locGroundLayer, groundPlane + 1);
                        }
                        gl.bindVertexArray(layouts.get(buffer));
                        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, start);
                        if (groundPlane !== undefined) gl.uniform1i(locGroundLayer, 0);
                    } else drawBuffer(buffer, count, start);
                }
            }
            gl.disable(gl.BLEND);
        }
        bindWorldEntity(undefined);
        renderer.overheadTextOverlay?.draw(combatOverlay, npcTexts);
        renderer.overheadPrayerOverlay?.draw(combatOverlay, overheadPrayers);
        finishSceneFrame(renderer, gl, program, squareReady, viewport, () => {
            combatOverlay.flush(program, output.width, output.height);
        });
        if (renderer.worldImageMasked) maskWorldImage(gl);
        presentMinimap();
        globalThis.sceneProbe?.draw(mapManager, squareReady, false, renderer.worldImageMasked, instanceHost.instance, level, controls, position, viewport.scale);
    }

    function clearMaps() {
        clearRendererMaps(mapLoadHost);
        mapManager.clearMaps();
        rebuildInstanceGeometry(instanceHost);
    }

    const frameHost = {renderer, draw, clearMaps, uploadHost, spotAnimCache, groundItems, playerRenderer};
    function npcCandidates() {
        const level = renderer.getPlayerRawPlane();
        const byMap = new Map();
        for (const npc of npcs.values()) {
            const active = npcEcs.actors.get(npc.id);
            if (active?.spawn !== npc.spawn) continue;
            const deck = actorDeck(npc);
            if (isDeckActor(npc) && !deck || !deck && npc.level !== level) continue;
            const at = actorPosition(npc, interactionTime);
            const center = (npc.size - 1) / 2;
            const worldX = at.x + center + 0.5 + (deck?.view.baseX ?? 0);
            const worldZ = at.z + center + 0.5 + (deck?.view.baseY ?? 0);
            const map = deck ? deck.meshes?.get(`${worldX >> 6},${worldZ >> 6}`) :
                mapManager.getMapForWorldTile(worldX, worldZ);
            if (!map) continue;
            const buffer = displayedNpcPoses.get(npc.spawn);
            const halfSize = footprintHalf(npcFootprint(npc));
            const ground = groundY(worldX - 0.5, worldZ - 0.5, halfSize, npc.level, deck) +
                ((halfSize > 0 ? 0 : ACTOR_GROUND_CLEARANCE_MODEL_UNITS) + (npc.elevation ?? 0)) / 128;
            const geometry = npcGeometry.get(buffer);
            const candidate = {npc, worldX, worldZ, ground,
                height: actorBufferBounds.get(npcMeshes.get(npc.type)?.buffer)?.top ?? 200 / 128,
                triangles: () => buildNpcModelHighlightTriangles(geometry, worldX, ground, worldZ,
                    actorHeading(npc, interactionTime))};
            const entries = byMap.get(map);
            if (entries) entries.push(candidate);
            else byMap.set(map, [candidate]);
        }
        return byMap;
    }

    function playerCandidates() {
        const visible = new Set([...mapManager.visibleMaps, ...(renderer.interactionView?.deckSquares ?? [])]);
        const candidates = [];
        for (const player of players.values()) {
            const at = actorPosition(player, interactionTime);
            const x = at.x + 0.5, z = at.z + 0.5;
            const deck = actorDeck(player);
            if (isDeckActor(player) && !deck) continue;
            const square = deck ? deck.meshes?.get(`${x >> 6},${z >> 6}`) : mapManager.getMapForWorldTile(x, z);
            if (!visible.has(square)) continue;
            const half = footprintHalf(playerFootprint(player, interactionTime));
            const lift = playerActionLift(player, square.worldViewId, ACTOR_GROUND_CLEARANCE_MODEL_UNITS);
            const ground = groundY(at.x, at.z, half, player.level, deck) +
                (lift - (half > 0 ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS : 0) + (player.elevation ?? 0)) / 128;
            candidates.push({player, x, z, ground, height: 1.8, square});
        }
        return candidates;
    }

    renderer.instanceHost = instanceHost;
    renderer.deckHost = deckHost;
    renderer.setMapManager(mapManager, scheduleDraw, npcCandidates, playerCandidates);
    renderer.mapLoadHost = mapLoadHost;
    renderer.cancelLocReload = key => cancelLocReload(mapLoadHost, key);
    renderer.beginLocReloadBatch = batch => {
        if (disposed) return;
        if (instanceHost.instance) {
            void scheduleInstanceLocUpdate(instanceHost, batch)
                .catch(error => console.warn("Could not refresh instance locs", error));
        } else {
            beginLocReloadBatch(mapLoadHost, batch);
        }
    };
    renderer.canvasResizeListeners.add(scheduleDraw);
    scheduleDraw();
    playerRenderer.update(local, players);
    let sceneChanged = Promise.withResolvers();
    function changeScene() {
        sceneChanged.resolve();
        sceneChanged = Promise.withResolvers();
    }
    return {
        get minimapView() { return renderer.minimapView; },
        getMinimapIcons: (mapX, mapY, level) => renderer.getMinimapIcons(mapX, mapY, level),
        getCameraAngles() { return controls.getCameraAngles(); },
        setPitchRelaxed(enabled) { controls.setPitchRelaxed(enabled); },
        setCameraAngles(pitch, yaw) { controls.setCameraAngles(pitch, yaw); },
        setNpcOwnerClient(client) {
            instanceHost.osrsClient = client;
        },
        instanceNpcOwner(x, z) {
            const square = instanceHost.instanceTerrain?.meshes.get("instance");
            return square && ((square.x >> 6) << 8 | (square.z >> 6));
        },
        refreshNpcOwners() {
            const visible = new Map();
            for (const [id, actor] of npcs) {
                const state = npcEcs.actors.get(id);
                if (state && state.spawn === actor.spawn) {
                    actor.ownerMapId = state.ownerMapId;
                    visible.set(id, actor);
                }
            }
            npcBundles = new WeakMap();
            this.updateNpcs(visible);
            npcInstanceFlush.scheduleFlush(npcInstances);
            scheduleDraw();
        },
        get instanceActive() {
            return Boolean(instanceHost.instance);
        },
        loadInstanceScene(templateChunks, regionX, regionY) {
            if (!instanceHost.instance) {
                clearRendererMaps(mapLoadHost);
                mapManager.suspend();
            }
            const loading = loadInstanceScene(instanceHost, templateChunks, regionX, regionY);
            changeScene();
            return loading;
        },
        clearInstance() {
            if (instanceHost.instance) clearRendererMaps(mapLoadHost);
            clearInstance(instanceHost);
            changeScene();
            queueMicrotask(() => {
                if (!disposed && !instanceHost.instance) refreshMapWindow();
            });
        },
        async waitForInitialWorld() {
            while (!disposed) {
                const changed = sceneChanged.promise;
                const ready = instanceHost.instance?.ready.promise ?? mapManager.initialWindowReady;
                const result = await Promise.race([ready, changed]);
                if (changed === sceneChanged.promise) return result;
            }
            return false;
        },
        get localPlayer() { return local; },
        update(next, now = performance.now()) {
            const updated = receiveUpdate(local, next, now, renderer.playerRenderState, collisionFlagAt);
            const planeChanged = updated.level !== local.level || updated.onWorldEntity !== local.onWorldEntity;
            local = updated;
            if (planeChanged) {
                npcBundles = new WeakMap();
                renderer.clearSceneInteractions();
                renderer.invalidateRoofState();
            }
            playerRenderer.update(local, players);
            scheduleDraw();
        },
        updateScenery(vars) {
            if (vars === sceneryVars) return;
            const previous = sceneryVars;
            sceneryVars = instanceHost.sceneryVars = vars;
            renderer.updateSceneryVars(previous, vars);
        },
        refreshGroundItemMeshes(store) {
            groundItems.updateGroundItemMeshes(store.getAllStacks(), store.types);
            scheduleDraw();
        },
        updatePlayers(visible, now = performance.now()) {
            const next = new Map(visible.map(player => {
                const previous = players.get(player.id);
                const same = previous?.name === player.name ? previous : undefined;
                return [player.id, receiveUpdate(same, player, now, renderer.playerRenderState, collisionFlagAt)];
            }));
            const changed = next.size !== players.size ||
                [...next].some(([id, actor]) => players.get(id) !== actor);
            players = next;
            playerRenderer.update(local, players);
            if (changed) scheduleDraw();
        },
        get playerActors() { return [local, ...players.values()]; },
        get playerInteractionTargets() { return npcs; },
        playerAnimController: playerRenderer.animationController,
        seqTypeLoader: playerRenderer.seqTypeLoader,
        advanceNpcs,
        resolveProjectileEndpoint: projectileEndpoint,
        requestProjectileDraw: scheduleDraw,
        requestEffectDraw: scheduleDraw,
        updateNpcs(visible, now = performance.now()) {
            const level = renderer.getPlayerRawPlane();
            const next = new Map();
            const types = new Set();
            let instancesChanged = false;
            for (const npc of visible.values()) {
                if (npc.level !== level && !isDeckActor(npc)) continue;
                const previous = npcs.get(npc.id);
                instancesChanged ||= !previous || previous.type !== npc.type || previous.x !== npc.x ||
                    previous.z !== npc.z || previous.ownerMapId !== npc.ownerMapId || previous.worldViewId !== npc.worldViewId;
                next.set(npc.id, npc);
                if (!types.has(npc.type)) {
                    types.add(npc.type);
                    const entry = npcMeshes.get(npc.type) ?? {
                        actor: ++nextNpcActor, animations: new Map(),
                        animationReady: npc.hasModel !== false && !!npc.movementSet?.size,
                    };
                    npcMeshes.delete(npc.type);
                    npcMeshes.set(npc.type, entry);
                }
            }
            const changed = next.size !== npcs.size ||
                [...next].some(([id, actor]) => npcs.get(id) !== actor);
            if (changed) {
                npcInstances = Array.from(next.values());
                npcBundles = new WeakMap();
            }
            if (instancesChanged || next.size !== npcs.size) {
                npcInstanceFlush.scheduleFlush(npcInstances);
            }
            for (const [id, previous] of npcs) {
                const replacement = next.get(id);
                if (replacement?.spawn !== previous.spawn || replacement?.type !== previous.type) {
                    npcPoses.forgetActor(previous.spawn ?? previous);
                    playerRenderer.npcActions.release(previous);
                    completedNpcPoses.delete(previous.spawn);
                    displayedNpcPoseOrders.delete(previous.spawn);
                }
            }
            npcs = next;
            playerRenderer.npcActions.update(npcs, now);
            visibleNpcTypes = types;
            for (const [type, entry] of npcMeshes) {
                if (npcMeshes.size <= 64) break;
                if (types.has(type)) continue;
                releaseNpc(entry);
                npcMeshes.delete(type);
            }
            if (changed) scheduleDraw();
            loadVisibleNpcModels();
        },
        tileAt(clientX, clientY) {
            const ray = renderer.screenToRay(clientX, clientY);
            const tile = ray && renderer.computeTileAt(ray);
            return tile && {x: tile.x, z: tile.y};
        },
        dispose() {
            disposed = true;
            disposeScene();
            changeScene();
            clearInstance(instanceHost);
            clearWorldEntityOverlays(renderer, deckHost);
            npcInstanceFlush.clearLocal();
            if (renderer.mapLoadHost === mapLoadHost) clearRendererMaps(mapLoadHost);
            else cancelPendingMapUploads(uploadHost);
            uploads.dispose();
            controls.dispose();
            frameScheduler.dispose();
            renderer.canvasResizeListeners.delete(scheduleDraw);
            if (renderer.mapManager === mapManager) {
                renderer.minimapView = undefined;
                renderer.osrsClient.sceneGeometry = undefined;
                renderer.beginLocReloadBatch = undefined;
                renderer.cancelLocReload = undefined;
                renderer.mapLoadHost = undefined;
                renderer.instanceHost = undefined;
                renderer.deckHost = undefined;
                renderer.setMapManager(undefined);
            }
            mapManager.dispose();
            combatOverlay.dispose();
            releaseBuffer(avatarBuffer);
            playerRenderer.dispose();
            headings.dispose();
            spotAnimCache.dispose();
            groundItems.dispose();
            poseTexture.dispose();
            playerDrawBatch.dispose();
            if (painterBuffer) gl.deleteBuffer(painterBuffer);
            for (const entry of npcMeshes.values()) releaseNpc(entry);
            npcMeshes.clear();
            gl.deleteSampler(repeatSampler);
            gl.deleteSampler(foliageSampler);
            gl.deleteTexture(defaultModelInfoTexture);
            gl.deleteTexture(texture);
            drawBackend.dispose();
            gl.deleteProgram(program);
        },
    };
}
