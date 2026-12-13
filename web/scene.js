import { isInSceneLocBorder } from "./rs/scene/SceneNormals.js";
import { getMapSquareId } from "./rs/map/MapFileIndex.js";
import { Frustum } from "./game/Frustum.js";
import { ACTOR_GROUND_CLEARANCE_MODEL_UNITS } from "./render/render/init/shaders.js";
import { publishMinimapView, registerMinimapData } from "./render/render/minimap.js";
import { GroundItemMeshes } from "./render/render/draw3.js";
import { buildNpcModelHighlightTriangles } from "./render/render/interact/highlight2.js";
import { rebuildInstanceGeometry, loadInstanceScene, scheduleInstanceLocUpdate, clearInstance } from "./render/render/instance.js";
import {
    appendNpcOverlays, appendPlayerPrayer, beginSceneFrame, prepareWorldFrame, checkFrameInteractions, finishSceneFrame, maskWorldImage, updateMapStreaming,
} from "./render/render/frame/render.js";
import { isGeometryMapVisible, renderGeometryPass } from "./render/render/frame/render2.js";
import { NpcInstanceFlushController } from "./game/npc/NpcInstanceFlushController.js";
import { usesNpcPriorityPass, getNpcPriorityGeometry, getPainterIndices, drawNpcPriorityPass } from "./render/npc/NpcPriorityPass.js";
import { sceneryBatchVisibility, sceneryRangeVisible, selectSceneryRange } from "./render/SceneryVisibility.js";
import { addLocAlphaDraws, createSceneryDraw, drawTerrain, filterSceneryRanges, isMapWithinRenderDistance } from "./render/render/draw2.js";
import { createOverlay, projectOverlay } from "./ui/devoverlay/Overlay.js";
import { ensureActorTileSelectionForFrame } from "./render/render/overlays4.js";
import { updateAnimatedLocs } from "./render/render/tick.js";
import { shouldRenderNpcFromMap, shouldRenderPlayerIndex } from "./render/render/tick2.js";
import { resolveUnbatchedNpcGeometry } from "./render/render/anim/npc2.js";
import { createPlayerDrawBatch } from "./render/player/PlayerDrawBatch.js";
import { createPlayerRenderer } from "./render/player/PlayerRenderer.js";
import { ProjectileRenderer } from "./render/projectiles/ProjectileRenderer.js";
import { ProjectileManager } from "./render/projectiles/ProjectileManager.js";
import { GfxManager } from "./render/gfx/GfxManager.js";
import { GfxRenderer } from "./render/gfx/GfxRenderer.js";
import { SpotAnimGpuCache } from "./render/gfx/SpotAnimGpuCache.js";
import { sampleActorStandingHeightForWorldTile } from "./game/scene/BridgeHeightSampler.js";
import { footprintHalf, npcFootprint, playerFootprint } from "./game/scene/ActorFootprint.js";
import { resolveHeightSamplePlaneForLocal } from "./game/scene/PlaneResolver.js";
import { SCENE_BORDER_SIZE, squareNpcInstances, createNpcRenderBundles, applySquareLocs } from "./render/loader/SdMapDataLoader.js";
import { takeSceneResources } from "./render/render/init/cache.js";
import { createModelInfoTexture, WebGLMapSquare } from "./render/WebGLMapSquare.js";
import {
    actorHeading, actorPosition, animationTrack, movePlayer, updateInteractionRotation,
} from "./scene_actor.js";
import { createNpcPoseCache } from "./render/npc/AsyncNpcPoseCache.js";
import { computeFrameRoofPlaneLimit } from "./render/render/camera/roof.js";
import { roofRangeVisible } from "./render/RoofCutaway.js";
import { resolveScenery, squareHeight } from "./scene_geometry.js";
import { cancelPendingMapUploads, queueStreamMapData } from "./render/render/streaming.js";
import { mapNeighbors, needsBorderUpdate, queueLoadMap, readSquare } from "./render/render/streaming2.js";
import { beginLocReloadBatch, loadLocMap } from "./render/render/map.js";
import { MapManager } from "./game/MapManager.js";
import { cameraView, installOrbit } from "./camera.js";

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

export function actorBounds(geometry) {
    let radiusSquared = 0, bottom = Infinity, top = -Infinity;
    let hasAlpha = false;
    for (let i = 0; i < geometry.length; i += 9) {
        const x = geometry[i], y = geometry[i + 1], z = geometry[i + 2];
        radiusSquared = Math.max(radiusSquared, x * x + z * z);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
        const material = geometry[i + 8];
        hasAlpha ||= ((material - Math.floor(material)) * 2048) % 256 !== 0;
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
    const frameScheduler = renderer.createFrameScheduler(animate);
    const scheduleDraw = frameScheduler.schedule;
    let refreshMapGrid = false;
    function refreshMapWindow() {
        refreshMapGrid = true;
        scheduleDraw();
    }
    const baseX = (position.x >> 6) * 64, baseZ = (position.z >> 6) * 64;
    const level = position.level;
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
    gl.uniform1i(gl.getUniformLocation(program, "foliageTextures"), 1);
    const foliageLayerUniform = gl.getUniformLocation(program, "foliageLayer");
    const mapManager = new MapManager(center, {
        clientState, client: renderer.osrsClient, signal, parallelism: worker.size, readSquare, installSquare, hasTerrain,
        releaseMesh: (mesh, replacement) => mesh.delete(replacement),
        onDraw: scheduleDraw,
        getLocRevision: key => renderer.locMapRevisions.get(key) ?? 0,
        canReuseMap: (key, source, mesh) => mesh.sceneryVars === sceneryVars &&
            mesh.locRevision === (source.locRevision ?? 0) &&
            mesh.reloadVersion === renderer.locReloadVersions?.get(key),
        needsBorderUpdate,
    });
    const { terrain, recentSquares } = mapManager;
    const instanceHost = { workerPool: worker, sceneryVars, installSquare, reloadLocGeometry, scheduleDraw,
        getLocUpdates: () => renderer.getLocUpdates(),
        onLocAnimationReady: overrides => renderer.onLocAnimationReady(overrides) };
    const drawnMeshes = () => instanceHost.instanceTerrain?.meshes ?? terrain;
    const drawnSources = () => instanceHost.instanceTerrain?.sources ?? mapManager.activeSquares;
    const borderScenery = new WeakMap();
    const layouts = new Map();
    const actorBufferBounds = new WeakMap();
    const npcGeometry = new WeakMap();
    const displayedNpcPoses = new WeakMap();
    const playerLabels = new Map();
    const playerBatchLayouts = new Map();
    const labelAttribute = gl.getAttribLocation(program, "vertexLabel");
    const attributes = [["point", 3, 0], ["color", 3, 12], ["texCoord", 2, 24], ["texLayer", 1, 32]]
        .map(([name, size, offset]) => [gl.getAttribLocation(program, name), size, offset]);

    function bindAttributes(buffer, descriptors) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        for (const [attribute, size, offset] of descriptors) {
            gl.enableVertexAttribArray(attribute);
            gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 36, offset);
        }
    }

    function upload(target, data, packed = false) {
        gl.bindBuffer(gl.ARRAY_BUFFER, target);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        if (!layouts.has(target)) {
            const layout = gl.createVertexArray();
            gl.bindVertexArray(layout);
            if (packed) {
                gl.enableVertexAttribArray(packedAttribute);
                gl.vertexAttribIPointer(packedAttribute, 3, gl.UNSIGNED_INT, 12, 0);
            } else bindAttributes(target, attributes);
            gl.bindVertexArray(null);
            layouts.set(target, layout);
        }
    }

    function bindPlayerLabels(labelBuffer) {
        gl.bindBuffer(gl.ARRAY_BUFFER, labelBuffer);
        gl.enableVertexAttribArray(labelAttribute);
        gl.vertexAttribPointer(labelAttribute, 1, gl.UNSIGNED_BYTE, false, 0, 0);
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
        actorBufferBounds.set(buffer, { ...actorBounds(geometry), opaqueEnd, painter });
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
        gl, mapManager, scheduleDraw, releaseBuffer, mapsToLoad: [], textureLayers: textureIdIndexMap,
        createBuffer(data, packed = false) {
            const buffer = gl.createBuffer();
            if (!buffer) throw new Error("Could not allocate map geometry");
            try {
                upload(buffer, data, packed);
                return buffer;
            } catch (error) {
                releaseBuffer(buffer);
                throw error;
            }
        },
        createIndexBuffer(buffer, indices) {
            const indexBuffer = gl.createBuffer();
            if (!indexBuffer) throw new Error("Could not allocate map indices.");
            gl.bindVertexArray(layouts.get(buffer));
            try {
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
                gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
                return indexBuffer;
            } catch (error) {
                gl.deleteBuffer(indexBuffer);
                throw error;
            } finally {
                gl.bindVertexArray(null);
            }
        },
        writeBuffer(buffer, bytes, offset) {
            gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
            gl.bufferSubData(gl.ARRAY_BUFFER, offset, bytes);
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
        for (const [mip, rgba] of levels.entries()) {
            const size = textureSize >> mip;
            gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, mip, 0, 0, layer, size, size, 1,
                gl.RGBA, gl.UNSIGNED_BYTE, rgba);
        }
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
        const [mx, mz] = scene.square;
        const cacheLocBorders = !instance && clientManifest.source === "cache" && !!scene.terrainBorderBridges;
        const neighbors = cacheLocBorders ? [] : mapNeighbors(scene.square, instance?.sources ?? recentSquares);
        let borderLocUpdates;
        if (cacheLocBorders) {
            const inBorder = ({x, y}) => isInSceneLocBorder(x - mx * 64, y - mz * 64);
            borderLocUpdates = Object.fromEntries(Object.entries(renderer.getLocUpdates())
                .map(([key, entries]) => [key, entries.filter(inBorder)]));
        }
        const edge = neighbors.reduce((mask, neighbor, index) => mask | (Number(!!neighbor) << index), 0);
        const overrides = instance
            ? (instance.locAnimationOverrides ?? []).filter(loc => (loc.x >> 6) === mx && (loc.y >> 6) === mz)
            : renderer.getLocUpdates(mx, mz).locAnimationOverrides;
        const { plane, variantKey: sceneryKey } = locSourceUpdate ? {plane: scene.planes[level]}
            : resolveScenery(scene, level, sceneryVars, instance ? [] : overrides, !instance);
        const variantKey = JSON.stringify([sceneryKey, scene.locRevision, neighbors.map(s => s?.locRevision), overrides, borderLocUpdates]);
        const locAnimationOverrides = new Map(overrides
            .map(loc => [`${loc.x},${loc.y},${loc.level},${loc.shape},${loc.rotation}`, loc]));
        return {key, scene, level, plane, neighbors, edge, variantKey, locAnimationOverrides, borderLocUpdates, minimapVars: sceneryVars,
            borderScenery, layers, assignMaterial, textureIdIndexMap, textureSize, smoothTerrain,
            minimizeDrawCalls: !drawBackend.supportsMultiDraw, allPlanes: true, roofCutawayGeometry: renderer.roofCutawayGeometry};
    }

    function installLocAnimations(square, tracks, data) {
        const previous = new Map(square.sceneryAnimations.map(track => [track.geometryKey, track]));
        const now = performance.now();
        const animations = tracks.map(track => {
            const prior = previous.get(track.geometryKey);
            if (track.resident) return {...prior, ...track};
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

    const nextMapFrame = () => new Promise(resolve => requestAnimationFrame(resolve));

    async function reloadLocGeometry(key, scene, current, signal, square, locUpdate, instance, beforeApply = nextMapFrame, locRevision = scene.locRevision) {
        let locSourceUpdate;
        if (!instance && scene.locRevision !== locRevision) {
            const [mx, mz] = scene.square;
            if (clientManifest.source === "cache" && assets.textureIds) {
                locSourceUpdate = {locRevision, locUpdates: renderer.getLocUpdates(mx, mz),
                    sceneryVars, loadedTextureIds: new Set(layers.keys())};
            } else {
                scene = await readSquare(mx, mz, true, signal);
                if (!current() || !scene) return;
            }
        }
        const reloadVersion = renderer.locReloadVersions?.get(key);
        const build = squareBuildInput(key, scene, instance, locSourceUpdate);
        const {result} = queueLoadMap(worker, {...build, locUpdate, locSourceUpdate, instance: !!instance, npcTypes: [],
            residentAnimations: new Set(square.sceneryAnimations.map(track => track.geometryKey))}, signal);
        const data = await result;
        if (!current()) return;
        await beforeApply();
        if (!current()) return;
        if (data.locSource) {
            scene = applySquareLocs(scene, data.locSource);
            build.variantKey = JSON.stringify([data.sceneryKey, scene.locRevision,
                build.neighbors.map(source => source?.locRevision), [...build.locAnimationOverrides.values()],
                build.borderLocUpdates]);
        }
        for (const [id, levels] of data.textures) uploadMaterial(id, levels, scene.textureScrolls);
        const bytes = loadLocMap(square, data, locUpdate, instance ? scene.locAnimations ?? [] : undefined,
            installLocAnimations);
        registerMinimapData(square, data);
        if (data.minimapIcons) renderer.osrsClient?.onWidgetRender?.();
        if (locUpdate !== "door") square.locGeometryRevision = (square.locGeometryRevision ?? 0) + 1;
        square.locAnimationOverrides = build.locAnimationOverrides;
        square.locRevision = scene.locRevision ?? 0;
        square.reloadVersion = reloadVersion;
        // Keep the resident terrain edge. A later terrain stream can install newly loaded borders.
        if (square.edge === build.edge) square.variantKey = build.variantKey;
        if (instance) square.bytes += bytes;
        else mapManager.addMeshBytes(key, square, bytes);
        renderer.onLocAnimationReady(build.locAnimationOverrides.values());
        scheduleDraw();
        return scene;
    }

    async function installSquare(key, scene, windowCurrent, windowSignal, instance) {
        const [mx, mz] = scene.square;
        const x = mx * 64, z = mz * 64;
        const existing = (instance?.meshes ?? terrain).get(key);
        const version = renderer.locReloadVersions?.get(key);
        const current = () => windowCurrent() && (instance || version === renderer.locReloadVersions?.get(key) &&
            (scene.locRevision ?? 0) === (renderer.locMapRevisions.get(key) ?? 0));
        if (!current()) {
            if (!instance && !existing && windowCurrent()) mapManager.refreshGrid();
            return;
        }
        const build = squareBuildInput(key, scene, instance);
        const {edge, variantKey, locAnimationOverrides} = build;
        // Face visibility can change in either direction as border squares enter or leave.
        if (existing?.variantKey === variantKey && existing.edge === edge) {
            existing.sceneryVars = sceneryVars;
            existing.reloadVersion = version;
            return;
        }

        const npcTypes = [];
        for (const { template, instances } of (instance ? [] : getSquareNpcBundles(scene))) {
            if (template && !template.buffer && !template.loading && !template.missing &&
                !(template.retryAt > performance.now())) npcTypes.push(instances[0].type);
        }
        const {result: built} = queueLoadMap(worker, {
            ...build, edgeChanged: existing?.edge !== edge, instance: !!instance, npcTypes,
        }, windowSignal);
        const staticFrames = npcTypes.map(type => {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            return loadNpc(type, entry, built.then(square => square.npcModels.get(type)));
        });
        const data = await built;
        try {
            await Promise.all([uploadMaterials(data.textures, scene.textureScrolls, current), ...staticFrames]);
        } catch (error) {
            if (current()) throw error;
        }
        if (!current()) {
            if (!instance && !existing && windowCurrent()) mapManager.refreshGrid();
            return;
        }
        let square;
        let installed = false;
        try {
            await queueStreamMapData(uploadHost, data, current, getMapSquareId(mx, mz), () => {
                square = new WebGLMapSquare(uploadHost, data, existing);
                Object.assign(square, { x, z, edge, variantKey, locAnimationOverrides,
                    sceneryVars: build.minimapVars, reloadVersion: version, locRevision: scene.locRevision ?? 0,
                    borderRevisions: build.neighbors.map(source => source ? source.locRevision ?? 0 : undefined),
                });
                registerMinimapData(square, data);
                if (data.sceneryTracks?.length) {
                    square.bytes += installLocAnimations(square, data.sceneryTracks);
                    square.updateLocBounds();
                }
                if (instance) {
                    square.bytes += square.installInstanceLocTracks(scene.locAnimations ?? []);
                    square.updateLocBounds();
                    instance.meshes.set(key, square);
                } else {
                    getSquareNpcBundles(scene);
                    mapManager.setMesh(key, square);
                }
                installed = true;
                if (!instance) loadVisibleNpcModels();
                if (!instance) renderer.onLocAnimationReady(locAnimationOverrides.values());
            });
        } finally {
            WebGLMapSquare.cancelPreparedLoad(data);
            if (!installed) square?.delete(existing);
            if (!installed && !instance && !existing && windowCurrent() && !current()) mapManager.refreshGrid();
        }
    }

    uploadActor(avatarBuffer, avatar);
    const cameraUniform = gl.getUniformLocation(program, "viewProjection");
    const actorKindUniform = gl.getUniformLocation(program, "actorKind");
    const actorPlaneUniform = gl.getUniformLocation(program, "actorPlane");
    const mapOriginUniform = gl.getUniformLocation(program, "mapOrigin");
    const cameraEyeUniform = gl.getUniformLocation(program, "cameraEye");
    renderer.colorBandingUniform = gl.getUniformLocation(program, "u_colorBanding");
    const footprintHalfUniform = gl.getUniformLocation(program, "actorFootprintHalf");
    const elevationUniform = gl.getUniformLocation(program, "actorElevation");
    gl.uniform1i(gl.getUniformLocation(program, "u_heightMap"), 2);
    gl.uniform1i(gl.getUniformLocation(program, "u_sceneBorderSize"), SCENE_BORDER_SIZE);
    const defaultModelInfoTexture = createModelInfoTexture(gl, new Uint16Array(64));
    const drawSceneryCommand = createSceneryDraw(gl, program, defaultModelInfoTexture, drawBackend);
    const locGroundLayer = gl.getUniformLocation(program, "locGroundLayer");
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

    const controls = installOrbit(canvas, scheduleDraw);
    let view;
    let local = movePlayer(undefined, position, performance.now());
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
        upload: geometry => uploadHost.createBuffer(geometry), release: releaseBuffer, scheduleDraw});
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
        const key = `${tileX >> 6},${tileZ >> 6}`;
        const square = drawnMeshes().get(key);
        const source = drawnSources().get(key);
        if (!square || !source) return;
        const plane = resolveHeightSamplePlaneForLocal(source, actor.level, tileX & 63, tileZ & 63);
        return { square, plane, halfSize, elevation: actor.elevation ?? 0 };
    }

    function bindActorSquare(square) {
        gl.activeTexture(gl.TEXTURE2);
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, square.heightMapTexture);
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform3f(mapOriginUniform, square.x - baseX - 32, TERRAIN_Y_ORIGIN, square.z - baseZ - 32);
    }

    function drawActor(actor, now, buffer, count, offset, planes, npcMesh, translucentDraws,
        poseRow = -1, { slot, alphaOnly = false } = {}) {
        const grounding = slot ?? actorGrounding(actor, offset,
            footprintHalf(npcMesh ? npcFootprint(actor) : playerFootprint(actor, now)));
        if (!grounding) return;
        const { square, plane, halfSize, elevation } = grounding;

        function drawGroundedPose(layout, start = 0, end = count, painter) {
            bindActorSquare(square);
            gl.uniform1i(actorKindUniform, npcMesh ? 2 : 1);
            gl.uniform1i(playerPoseRowUniform, poseRow);
            gl.uniform1ui(actorPlaneUniform, plane);
            gl.uniform1f(footprintHalfUniform, halfSize);
            gl.uniform1f(elevationUniform, elevation);
            gl.bindVertexArray(layout);
            if (painter) {
                const indices = getPainterIndices(painter, view.matrix, heading);
                painterBuffer ??= gl.createBuffer();
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, painterBuffer);
                if (uploadedPainterIndices !== indices) {
                    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.DYNAMIC_DRAW);
                    uploadedPainterIndices = indices;
                }
                drawNpcPriorityPass(gl, indices.length);
            } else {
                gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);
            }
            gl.uniform1i(actorKindUniform, 0);
        }

        function drawPose(layout, first) {
            const bounds = actorBufferBounds.get(first);
            if (npcMesh) displayedNpcPoses.set(actor.spawn, first);
            const opaqueEnd = first === npcMesh?.buffer ? npcMesh.opaqueEnd : bounds.opaqueEnd;
            const splitAlpha = opaqueEnd === undefined ? bounds.hasAlpha : opaqueEnd < count;
            if (splitAlpha) {
                const matrix = view.matrix;
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
                translucentDraws.push({
                    depth, writeDepth: !!npcMesh,
                    draw() {
                        gl.uniform3f(offsetUniform, ...offset);
                        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
                        gl.uniform1i(actorAlphaPassUniform, opaqueEnd === undefined ? 2 : 3);
                        drawGroundedPose(layout, opaqueEnd ?? 0);
                        gl.uniform1i(actorAlphaPassUniform, 0);
                    },
                });
            }
            if (alphaOnly || opaqueEnd === 0) return;
            if (splitAlpha && opaqueEnd === undefined) gl.uniform1i(actorAlphaPassUniform, 1);
            const painter = npcMesh && usesNpcPriorityPass(actor.baseType ?? actor.modelType) &&
                (actor.worldViewId ?? -1) < 0 ? bounds.painter : undefined;
            drawGroundedPose(layout, 0, opaqueEnd ?? count, painter);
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
            return true;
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
        return animation.durations.length > 1;
    }

    function drawNearbyPlayers(visiblePlayers, models, now, planes, translucentDraws, projectActorOverlay, icons) {
        const batches = new Map();
        for (const player of visiblePlayers) {
            const model = models.get(player);
            if (!model) continue;
            const at = actorPosition(player, now);
            const halfSize = footprintHalf(playerFootprint(player, now));
            const offset = [at.x - baseX - 31.5, groundY(at.x, at.z, halfSize), at.z - baseZ - 31.5];
            if (model.poseRow === undefined &&
                !actorInFrustum(planes, offset, actorBufferBounds.get(model.buffer))) continue;
            const grounding = actorGrounding(player, offset, halfSize);
            if (!grounding) continue;
            const { square } = grounding;
            appendPlayerPrayer(icons, player, h => projectActorOverlay(offset, h),
                actorBufferBounds.get(model.buffer)?.top ?? 200 / 128);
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

    function getSquareNpcBundles(scene) {
        let bundles = npcBundles.get(scene);
        if (!bundles) {
            const instances = squareNpcInstances(npcInstances, ...scene.square, level);
            bundles = createNpcRenderBundles(instances, npcMeshes);
            npcBundles.set(scene, bundles);
        }
        return bundles;
    }

    function* installedNpcBundles() {
        for (const [key, scene] of drawnSources()) {
            if (drawnMeshes().has(key)) yield* getSquareNpcBundles(scene);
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

    function groundY(x, z, halfSize, plane = level) {
        const tileX = Math.floor(x + 0.5), tileZ = Math.floor(z + 0.5);
        const u = x + 0.5 - tileX, v = z + 0.5 - tileZ;
        const square = drawnSources().get(`${tileX >> 6},${tileZ >> 6}`);
        const mapLevel = resolveHeightSamplePlaneForLocal(square, plane, tileX & 63, tileZ & 63);
        const mesh = drawnMeshes().get(`${tileX >> 6},${tileZ >> 6}`);
        if (mesh && square) {
            return TERRAIN_Y_ORIGIN + sampleActorStandingHeightForWorldTile(mesh, mapLevel,
                x + 0.5, z + 0.5, halfSize) + (halfSize > 0 ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS / 128 : 0);
        }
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

    function resolveProjectileEndpoint({ tileX, tileY, plane, actor }, cycle, actorOnly = false) {
        const entity = actor?.kind === "npc" ? npcs.get(actor.serverId) :
            actor && playerById(actor.serverId);
        if (entity) {
            const at = actorPosition(entity, cycle * 20);
            const center = ((entity.size ?? 1) - 1) / 2;
            tileX = at.x + center;
            tileY = at.z + center;
        } else if (actorOnly) {
            return undefined;
        }
        return {
            x: (tileX + 0.5) * 128, y: (tileY + 0.5) * 128,
            ground: (TERRAIN_Y_ORIGIN - groundY(tileX, tileY, 0, plane)) * 128,
        };
    }

    function drawEffects(now, translucentDraws) {
        function drawPass(visual, model, pose, offset, start, end, alphaPass) {
            gl.uniform3f(offsetUniform, ...offset);
            gl.uniform2f(facingUniform, Math.cos(pose.yaw), -Math.sin(pose.yaw));
            gl.uniform2f(projectilePitchUniform, Math.cos(pose.pitch), Math.sin(pose.pitch));
            gl.uniform1i(actorAlphaPassUniform, alphaPass);
            drawBuffer(model.buffer, end - start, start);
            gl.uniform1i(actorAlphaPassUniform, 0);
            gl.uniform2f(projectilePitchUniform, 1, 0);
        }
        projectileRenderer.drawFrame(projectileManager, now, {
            resolve: resolveProjectileEndpoint, level, baseX, baseZ, heightOrigin: TERRAIN_Y_ORIGIN,
            matrix: view.matrix, translucentDraws, drawPass,
        });
        gfxRenderer.drawFrame(gfxManager, now, {
            actors: npcEcs.actors, matrix: view.matrix, translucentDraws, drawPass, playerById,
            playerPlacement(player, height) {
                if (player.level !== level) return;
                const { x, z } = actorPosition(player, now);
                const ground = groundY(x, z, footprintHalf(playerFootprint(player, now)));
                return {
                    offset: [x - baseX - 31.5, ground + height / 128, z - baseZ - 31.5],
                    yaw: -actorHeading(player, now),
                };
            },
            position(actor, height) {
                const npc = npcs.get(actor.id);
                if (!npc || npc.level !== level) return;
                const center = ((npc.size ?? 1) - 1) / 2;
                const at = actorPosition(npc, now), x = at.x + center, z = at.z + center;
                return [x - baseX - 31.5, groundY(x, z, 0) + height / 128, z - baseZ - 31.5];
            },
        });
    }

    let interactionTime;
    const frustum = new Frustum();
    function draw(now) {
        const frameCycle = now / 20;
        const cycle = Math.floor(frameCycle);
        renderer.osrsClient.worldViewManager.interpolateEntities(cycle, frameCycle % 1);
        advanceNpcs(now);
        interactionTime = now;
        updateInteractionRotation(local, npcs, now);
        for (const player of players.values()) updateInteractionRotation(player, npcs, now);
        const position = actorPosition(local, now);
        publishMinimapView(renderer, drawnMeshes(), position, level, Math.PI - controls.orbit.yaw,
            players, npcEcs, now, instanceHost.instanceTerrain?.minimapMap);
        const x = position.x - baseX, z = position.z - baseZ;
        const y = groundY(position.x, position.z, footprintHalf(playerFootprint(local, now)));
        const target = [x - 31.5, y + 0.75, z - 31.5];
        view = cameraView(controls.orbit, target, canvas.width / canvas.height);
        const eye = view.ray(0, 0).eye;
        const frameDistance = updateMapStreaming(renderer, position, eye[0] + baseX + 32, eye[2] + baseZ + 32,
            !!instanceHost.instance || clientState?.inInstance, refreshMapGrid);
        refreshMapGrid = false;
        const squareReady = instanceHost.instance
            ? instanceHost.instance.applied > 0
            : mapManager.isSquareDrawnAt(position.x, position.z);
        if (beginSceneFrame(renderer, gl, canvas, program, squareReady, now)) {
            renderer.interactionView = undefined;
            renderer.osrsClient.runMouseFollowingTimers();
            if (renderer.worldImageMasked) maskWorldImage(gl);
            return { nextSceneryFrame: Infinity };
        }
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        const {cullTile, renderDistance, lodDistance} = prepareWorldFrame(renderer, gl, frameDistance);
        const {x: playerX, y: playerZ} = cullTile;
        gl.uniformMatrix4fv(cameraUniform, false, view.matrix);
        gl.uniform3fv(cameraEyeUniform, eye);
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
        renderer.interactionView = {view, baseX, baseZ, rawPlane: local.level};
        const roofPlaneLimit = renderer.roofPlaneLimit = computeFrameRoofPlaneLimit(renderer, mapManager, {
            playerRawPlane: local.level, cameraPitch: controls.getCameraAngles().pitch,
            cameraTile, playerTile, targetTile: playerTile,
            roofPlayerTile: (local.worldViewId ?? -1) < 0 ? playerTile : undefined,
        });
        const nextSceneryFrame = updateAnimatedLocs(renderer, now);
        checkFrameInteractions(renderer);
        let animatedTextureVisible = false;
        const translucentDraws = [];
        // Keep back-face culling enabled for terrain and actor draws.
        gl.enable(gl.CULL_FACE);
        const firstSquare = drawnMeshes().values().next().value;
        if (firstSquare) {
            gl.activeTexture(gl.TEXTURE2);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, firstSquare.heightMapTexture);
            gl.activeTexture(gl.TEXTURE0);
        }
        for (const square of mapManager.visibleMaps) {
            if (!isGeometryMapVisible(mapManager, square, cullTile, renderDistance)) continue;
            const offsetX = square.x - baseX, offsetZ = square.z - baseZ;
            const inFrustum = bounds => frustum.intersectsBox(bounds, offsetX, offsetZ);
            const moving = mapManager.worldEntityMapIds.has(square.id);
            const batch = ranges => moving ? 0 : sceneryBatchVisibility(ranges, square, cullTile,
                renderDistance, frustum, offsetX, offsetZ);
            const select = range => moving ? range : selectSceneryRange(range, square, cullTile, lodDistance);
            const visible = range => moving || sceneryRangeVisible(range, square, cullTile, renderDistance, inFrustum);
            const roofMask = renderer.roofCutaway.getMask(square);
            const culling = {map: square, point: cullTile, lodDistance, moving, roofPlaneLimit, roofMask};
            for (const track of square.sceneryAnimations) {
                if (!roofRangeVisible(track, track.planeCullLevel ?? 0, roofPlaneLimit, roofMask) || !visible(track)) continue;
                const index = track.frame;
                const frame = track.frames[index < 0 ? track.frames.length - 1 : track.poseIndices[index]];
                const [[first, count], [alphaFirst, alphaCount]] = frame;
                const [dx, dy, dz] = track.offset;
                gl.uniform3f(offsetUniform, offsetX + dx, dy, offsetZ + dz);
                if (count) {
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
                        start: alphaFirst, count: alphaCount, indexed: true, square, groundPlane: track.groundPlane,
                        depth: view.matrix[3] * (offsetX + center[0]) + view.matrix[7] * center[1] +
                            view.matrix[11] * (offsetZ + center[2])});
                }
            }
            gl.uniform3f(offsetUniform, offsetX, 0, offsetZ);
            gl.bindVertexArray(layouts.get(square.terrainBuffer));
            if (square.indexCount) drawTerrain(gl, square, cullTile, renderDistance,
                inFrustum, lodDistance, roofPlaneLimit, roofMask);
            const drawNativeScenery = geometry => commands => {
                const {buffer, modelInfoTexture} = geometry.nativeScenery;
                if (commands.some(command => command.contoured)) bindActorSquare(square);
                drawSceneryCommand(layouts.get(buffer), modelInfoTexture, offsetX, offsetZ, commands);
            };
            const drawNative = square.nativeScenery && drawNativeScenery(square);
            const opaqueRanges = filterSceneryRanges(square, visible, select, batch, culling, drawNative);
            renderGeometryPass(gl, drawBackend, layouts.get(square.buffer), opaqueRanges);
            addLocAlphaDraws(square, view.matrix, offsetX, offsetZ, translucentDraws, visible, select, batch, culling, drawNative);
            const doors = square.doors;
            if (doors?.buffer || doors?.nativeScenery) {
                const drawNativeDoors = doors.nativeScenery && drawNativeScenery(doors);
                renderGeometryPass(gl, drawBackend, layouts.get(doors.buffer),
                    filterSceneryRanges(doors, visible, select, batch, culling, drawNativeDoors));
                addLocAlphaDraws(doors, view.matrix, offsetX, offsetZ, translucentDraws, visible, select, batch, culling, drawNativeDoors);
            }
            for (const track of square.locTracks) {
                if (!roofRangeVisible(track, track.planeCullLevel, roofPlaneLimit, roofMask) || !visible(track)) continue;
                const frame = track.frames[track.frame < 0 ? track.baseFrame : track.frame];
                if (!frame) continue;
                const [x,y,z] = track.offset;
                const [[first,count],[alphaFirst,alphaCount]] = frame;
                gl.uniform3f(offsetUniform, offsetX+x, y, offsetZ+z);
                if (count) drawBuffer(track.buffer, count*9, first*9);
                if (alphaCount) translucentDraws.push({buffer:track.buffer, offsetX:offsetX+x, offsetY:y,
                    offsetZ:offsetZ+z, start:alphaFirst*9, count:alphaCount*9,
                    depth:view.matrix[3]*(offsetX+x)+view.matrix[7]*y+view.matrix[11]*(offsetZ+z)});
            }
            groundItems.rebuildGroundItemsForMap(square, local.level, (mesh, stack) => {
                const {x, y, level: rawPlane} = stack.tile;
                const localX = x - square.x, localZ = y - square.z;
                const plane = resolveHeightSamplePlaneForLocal(square, rawPlane, localX, localZ);
                const surface = square.getObjSurfaceHeight(plane, localX, localZ);
                const ground = groundY(x, y, 0, rawPlane) + surface / 128;
                const offsetX = x - baseX - 31.5, offsetZ = y - baseZ - 31.5;
                gl.uniform3f(offsetUniform, offsetX, ground, offsetZ);
                if (mesh.opaqueEnd) drawBuffer(mesh.buffer, mesh.opaqueEnd);
                if (mesh.opaqueEnd < mesh.count) {
                    translucentDraws.push({buffer: mesh.buffer, offsetX, offsetY: ground, offsetZ,
                        start: mesh.opaqueEnd, count: mesh.count - mesh.opaqueEnd,
                        depth: view.matrix[3] * offsetX + view.matrix[7] * ground + view.matrix[11] * offsetZ});
                }
            });
            animatedTextureVisible ||= square.scrollBounds !== null &&
                frustum.intersectsBox(square.scrollBounds, offsetX, offsetZ);
        }
        const nearbyPlayers = [...players.values()].filter(player => player.level === level);
        const visibleMaps = mapManager.collectRenderGridMapIds(eye[0] + baseX + 32, eye[2] + baseZ + 32, playerX, playerZ,
            instanceHost.instanceTerrain?.sources ?? mapManager.activeSquares, drawnMeshes(), renderDistance)
            .map(key => drawnSources().get(key));
        const selection = ensureActorTileSelectionForFrame(local, nearbyPlayers, npcs,
            visibleMaps.flatMap(getSquareNpcBundles), now);
        const visiblePlayers = playerRenderer.selectRenderPlayers(
            nearbyPlayers.filter(player => shouldRenderPlayerIndex(selection, player)), local, now,
        );
        const playerModels = playerRenderer.preparePoses([local, ...visiblePlayers], now, players.size + 1, local);
        const npcTexts = [], overheadPrayers = [];
        const projectActorOverlay = (offset, height) => projectOverlay(view.matrix,
            offset[0], offset[1] + height, offset[2], canvas.width, canvas.height);
        const localModel = playerModels.get(local);
        if (localModel) {
            const offset = [target[0], y, target[2]];
            drawActor(local, now, localModel.buffer, localModel.count,
                offset, undefined, undefined, translucentDraws, localModel.poseRow);
            appendPlayerPrayer(overheadPrayers, local, h => projectActorOverlay(offset, h),
                actorBufferBounds.get(localModel.buffer)?.top ?? 200 / 128);
        }
        drawNearbyPlayers(visiblePlayers, playerModels, now, planes, translucentDraws,
            projectActorOverlay, overheadPrayers);
        const npcTypeLoader = renderer.osrsClient.npcTypeLoader;
        let interpolatingNpc = false;
        for (const square of visibleMaps) {
            if (!isMapWithinRenderDistance(square.square, playerX, playerZ, renderDistance)) continue;
            for (const { template: mesh, instances } of getSquareNpcBundles(square)) {
                if (!mesh?.buffer && !mesh?.animationReady) continue;
                for (const npc of instances) {
                    if (!shouldRenderNpcFromMap(selection, npc)) continue;
                    const center = (npc.size - 1) / 2;
                    const at = actorPosition(npc, now);
                    const x = at.x + center, z = at.z + center;
                    const offset = [x - baseX - 31.5, groundY(x, z, footprintHalf(npcFootprint(npc))), z - baseZ - 31.5];
                    if (drawActor(npc, now, mesh.buffer, mesh.count, offset, planes, mesh, translucentDraws)) {
                        interpolatingNpc = true;
                    }
                    const state = npcEcs.actors.get(npc.id);
                    if (state && state.spawn === npc.spawn) {
                        const pose = displayedNpcPoses.get(npc.spawn) ?? mesh.buffer;
                        const height = actorBufferBounds.get(pose)?.top ?? npc.size ?? 1;
                        appendNpcOverlays(combatOverlay, state, cycle,
                            h => projectActorOverlay(offset, h), height, npcEcs,
                            npcTypeLoader?.load(npc.modelType ?? npc.type), npcTexts, overheadPrayers);
                    }
                }
            }
        }
        drawEffects(now, translucentDraws);
        if (translucentDraws.length) {
            translucentDraws.sort((a, b) => b.depth - a.depth);
            gl.enable(gl.BLEND);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            for (let i = 0; i < translucentDraws.length; i++) {
                const { buffer, offsetX, offsetY = 0, offsetZ, start, count, draw, writeDepth, indexed, square, groundPlane,
                    drawNative, nativeCommand } = translucentDraws[i];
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
        renderer.overheadTextOverlay?.draw(combatOverlay, npcTexts);
        renderer.overheadPrayerOverlay?.draw(combatOverlay, overheadPrayers);
        finishSceneFrame(renderer, gl, program, squareReady, () => {
            combatOverlay.flush(program, canvas.width, canvas.height);
        });
        if (renderer.worldImageMasked) maskWorldImage(gl);
        return { animatedTextureVisible, interpolatingNpc, nextSceneryFrame };
    }

    function clearMaps() {
        cancelPendingMapUploads(uploadHost);
        mapManager.clearMaps();
        rebuildInstanceGeometry(instanceHost);
    }

    const frameHost = {renderer, draw, clearMaps, uploadHost, spotAnimCache, groundItems, playerRenderer};
    function animate(now) {
        const { animatedTextureVisible, interpolatingNpc, nextSceneryFrame } = renderer.render(frameHost, now);
        if (interpolatingNpc || animatedTextureVisible || projectileManager.projectiles.size || gfxManager.npcs.size || gfxManager.players.size || now <= local.ends ||
            [...players.values(), ...npcs.values()].some(actor => now <= actor.ends || now < actor.turnEnds)) {
            return now;
        }
        return Math.min(nextSceneryFrame, now + 20);
    }

    function npcCandidates() {
        const byMap = new Map();
        for (const npc of npcs.values()) {
            const active = npcEcs.actors.get(npc.id);
            if (active?.spawn !== npc.spawn || npc.level !== local.level || (npc.worldViewId ?? -1) >= 0) continue;
            const at = actorPosition(npc, interactionTime);
            const center = (npc.size - 1) / 2;
            const worldX = at.x + center + 0.5, worldZ = at.z + center + 0.5;
            const map = mapManager.getMapForWorldTile(worldX, worldZ);
            if (!map) continue;
            const buffer = displayedNpcPoses.get(npc.spawn);
            const halfSize = footprintHalf(npcFootprint(npc));
            const ground = groundY(worldX - 0.5, worldZ - 0.5, halfSize, npc.level) +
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
        const visible = new Set(mapManager.visibleMaps);
        const candidates = [];
        for (const player of players.values()) {
            const at = actorPosition(player, interactionTime);
            const x = at.x + 0.5, z = at.z + 0.5;
            if (!visible.has(mapManager.getMapForWorldTile(x, z))) continue;
            const half = footprintHalf(playerFootprint(player, interactionTime));
            const ground = groundY(at.x, at.z, half, player.level) +
                ((half > 0 ? 0 : ACTOR_GROUND_CLEARANCE_MODEL_UNITS) + (player.elevation ?? 0)) / 128;
            candidates.push({player, x, z, ground, height: 1.8});
        }
        return candidates;
    }

    renderer.setMapManager(mapManager, scheduleDraw, npcCandidates, playerCandidates);
    renderer.refreshLocGeometry = batch => {
        if (disposed) return;
        if (instanceHost.instance) {
            void scheduleInstanceLocUpdate(instanceHost, batch)
                .catch(error => console.warn("Could not refresh instance locs", error));
        } else {
            void beginLocReloadBatch(batch, (key, request, beforeApply) =>
                mapManager.reloadLocGeometry(key, request, key => renderer.locReloadVersions.get(key),
                    (id, source, current, signal, square, group, locRevision) =>
                        reloadLocGeometry(id, source, current, signal, square, group, undefined, beforeApply, locRevision), local).catch(error => {
                    console.warn("Could not refresh loc geometry", error);
                }), nextMapFrame);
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
        getCameraAngles() { return controls.getCameraAngles(); },
        setCameraAngles(pitch, yaw) { controls.setCameraAngles(pitch, yaw); },
        setNpcOwnerClient(client) {
            instanceHost.osrsClient = client;
        },
        instanceNpcOwner(x, z) {
            const meshes = instanceHost.instanceTerrain?.meshes;
            if (!meshes?.size) return undefined;
            const square = meshes.get([x >> 6,z >> 6].join(",")) ??
                (meshes.size === 1 ? meshes.values().next().value : undefined);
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
            if (!instanceHost.instance) mapManager.suspend();
            const loading = loadInstanceScene(instanceHost, templateChunks, regionX, regionY);
            changeScene();
            return loading;
        },
        clearInstance() {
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
        covers(next) {
            return next.level === level;
        },
        update(next, now = performance.now()) {
            const updated = movePlayer(local, next, now);
            const changed = updated !== local;
            local = updated;
            playerRenderer.update(local, players);
            if (!changed) return;
            scheduleDraw();
        },
        updateScenery(vars) {
            if (vars === sceneryVars) return;
            sceneryVars = instanceHost.sceneryVars = vars;
            if (instanceHost.instance) {
                const {templateChunks, regionX, regionY} = instanceHost.instance;
                void loadInstanceScene(instanceHost, templateChunks, regionX, regionY)
                    .catch(error => console.warn("Could not refresh instance scenery", error));
            } else refreshMapWindow();
        },
        refreshGroundItemMeshes(store) {
            groundItems.updateGroundItemMeshes(store.getAllStacks(), store.types);
            scheduleDraw();
        },
        updatePlayers(visible, now = performance.now()) {
            const next = new Map(visible.map(player => {
                const previous = players.get(player.id);
                const same = previous?.name === player.name ? previous : undefined;
                return [player.id, movePlayer(same, player, now)];
            }));
            const changed = next.size !== players.size ||
                [...next].some(([id, actor]) => players.get(id) !== actor);
            players = next;
            playerRenderer.update(local, players);
            if (changed) scheduleDraw();
        },
        seqTypeLoader: playerRenderer.seqTypeLoader,
        advanceNpcs,
        resolveProjectileEndpoint,
        requestProjectileDraw: scheduleDraw,
        requestEffectDraw: scheduleDraw,
        updateNpcs(visible, now = performance.now()) {
            const next = new Map();
            const types = new Set();
            let instancesChanged = false;
            for (const npc of visible.values()) {
                if (npc.level !== level) continue;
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
            npcInstanceFlush.clearLocal();
            cancelPendingMapUploads(uploadHost);
            uploads.dispose();
            controls.dispose();
            frameScheduler.dispose();
            renderer.canvasResizeListeners.delete(scheduleDraw);
            if (renderer.mapManager === mapManager) {
                renderer.minimapView = undefined;
                renderer.refreshLocGeometry = undefined;
                renderer.setMapManager(undefined);
            }
            mapManager.dispose();
            combatOverlay.dispose();
            releaseBuffer(avatarBuffer);
            playerRenderer.dispose();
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
