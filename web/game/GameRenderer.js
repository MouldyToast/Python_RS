// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { multiLocVariants, multiLocVarps } from "../render/loc/MultiLocVarps.js";
import { VarManager } from "../rs/config/vartype/VarManager.js";
import { varReadsMatch } from "./worker/MapSquareCache.js";
import { Renderer } from "./render/Renderer.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";

export class GameRenderer extends Renderer {
    constructor(osrsClient) {
        super();
        this.osrsClient = osrsClient;
        this.playerRenderState = {fraction: 1};
    }

    syncMapStreamingPolicy(settings) {
        // Stock renderer. There is no HD zone streaming or power controller.
        const trim = settings?.trimOffscreenScenery;
        this.mapManager.setStreamingPolicy(trim === true ? {
            concurrency: Infinity, waitForVisible: false, preloadOffscreen: false, retainOffscreen: false,
        } : undefined);
    }

    changedVarps = new Set();
    multiLocBuilds = new WeakMap();

    // Browser ticks carry sparse scenery selectors independently of the queued UI packets.
    updateSceneryVars(previous, next) {
        // Tile ids alone cannot reveal suppressed transforms or icon-only reads.
        const vars = VarManager.fromSceneryVars(next);
        if (!this.instanceHost?.instance) {
            for (const map of this.mapManager?.terrain?.values() ?? []) {
                if (map.selectorReads && !varReadsMatch(vars, map.selectorReads))
                    this.reloadMultiLocSquare(map.x >> 6, map.z >> 6, "full");
            }
        }
        const instanceMap = this.instanceHost?.instanceTerrain?.minimapMap;
        if (instanceMap?.reads && !varReadsMatch(vars, instanceMap.reads)) {
            this.reloadMultiLocSquare(instanceMap.x >> 6, instanceMap.z >> 6, "full");
        }
        const loader = this.osrsClient.cs2Vm?.varManager?.varBitTypeLoader;
        for (const kind of ["varps", "varbits"]) {
            const before = previous[kind] ?? {}, after = next[kind] ?? {};
            for (const key of new Set([...Object.keys(before), ...Object.keys(after)])) {
                if ((before[key] ?? 0) === (after[key] ?? 0)) continue;
                const id = kind === "varps" ? Number(key) : loader?.load(Number(key))?.baseVar;
                if (id !== undefined) this.onVarpChange(id);
            }
        }
    }

    onVarpChange(varpId) {
        if (!this.changedVarps.size) queueMicrotask(() => this.reloadMultiLocSquares());
        this.changedVarps.add(varpId);
    }

    reloadMultiLocSquares() {
        const changed = this.changedVarps;
        this.changedVarps = new Set();
        const {locTypeLoader, varManager, cs2Vm} = this.osrsClient;
        const varbitLoader = cs2Vm?.varManager?.varBitTypeLoader;
        if (!locTypeLoader || !varbitLoader || !this.mapManager) return;
        const reload = map => {
            const ids = map.tileLocIdsByLevel;
            const varps = multiLocVarps(ids, locTypeLoader, varbitLoader);
            const groups = [...changed].map(id => varps.get(id));
            const group = groups.includes("full") ? "full" : groups.includes("loc") ? "loc" : undefined;
            if (!group) return;
            const variants = multiLocVariants(ids, locTypeLoader, varManager);
            const built = this.multiLocBuilds.get(map);
            // The cache bridge keeps the exact snapshot used for the installed mesh.
            const previous = built?.ids === ids ? built.variants : map.sceneryVars &&
                multiLocVariants(ids, locTypeLoader, VarManager.fromSceneryVars(map.sceneryVars));
            if (previous === variants) return;
            this.multiLocBuilds.set(map, {ids, variants});
            if (map.worldViewId !== undefined) this.scheduleWorldEntityLocRebuild(map.worldViewId);
            else this.reloadMultiLocSquare(map.x >> 6, map.z >> 6, group);
        };
        for (const map of (this.instanceHost?.instanceTerrain?.meshes ?? this.mapManager.terrain).values()) reload(map);
        for (const overlay of this.worldEntityOverlays.values()) overlay.meshes?.forEach(reload);
    }

    minimapSources = new WeakMap();
    minimapRequests = new WeakMap();

    registerMinimapSource(square, input) {
        this.minimapSources.set(square, input);
        if (globalThis.sceneProbe) globalThis.sceneProbe.owners.set(input.scene, square);
        this.minimapRequests.delete(square);
    }

    clearMinimapSources() {
        this.minimapRequests = new WeakMap();
    }

    async requestMinimapImage(mapX, mapY, level) {
        if (!Number.isInteger(level) || level < 0 || level >= 4) return;
        const manager = this.mapManager;
        if (!manager) return;
        const key = `${mapX},${mapY}`;
        const instance = this.minimapView?.instanceMap;
        const square = instance ?? manager.terrain.get(key);
        if (!square || (square.x >> 6) !== mapX || (square.z >> 6) !== mapY) return;
        const input = instance ? {scene: instance.source, minimapVars: this.instanceHost?.sceneryVars} : this.minimapSources.get(square);
        if (!input) return;
        const attached = () => instance ? this.minimapView?.instanceMap === instance :
            !this.minimapView?.instanceMap && manager.terrain.get(key) === square;
        let requests = this.minimapRequests.get(square);
        if (!requests) this.minimapRequests.set(square, requests = new Map());
        if ((requests.get(level) ?? 0) > Date.now()) {
            globalThis.sceneProbe?.count("minimap.suppressed");
            return;
        }
        requests.set(level, Infinity);
        const client = this.osrsClient;
        const floorKey = client.getMinimapImageKey(mapX, mapY, level);
        const previous = client.minimapImageUrls.get(floorKey);
        const isCurrent = () => !manager.signal.aborted && this.mapManager === manager &&
            client.minimapImageUrls.get(floorKey) === previous &&
            this.minimapRequests.get(square) === requests && attached();
        try {
            const result = await this.osrsClient.workerPool.queueMinimap(input, level, manager.signal);
            if (!isCurrent()) {
                globalThis.sceneProbe?.upload(result, "floorDiscard", {key, level});
                return;
            }
            if (result?.blob && result.brightness === this.osrsClient.brightness) {
                const textures = this.widgetsOverlay?.textures;
                // Decode terrain replacements before retiring the visible floor.
                const image = textures?.urlTextures.has(previous) && typeof createImageBitmap === "function"
                    ? await createImageBitmap(result.blob) : undefined;
                try {
                    if (!isCurrent() || result.brightness !== client.brightness) return;
                    globalThis.sceneProbe?.upload(result, "floorReady", {key, level});
                    const url = URL.createObjectURL(result.blob);
                    if (image) textures.urlTextures.set(url, textures.renderer.texture(image));
                    client.setMinimapImageUrl(mapX, mapY, url, level, result.layer);
                } finally {
                    image?.close();
                }
                this.osrsClient.onMinimapRender?.(true);
                return;
            }
        } catch (error) {
            if (!isCurrent() || error.name === "AbortError") return;
            console.warn("Could not load minimap floor", level, error);
        } finally {
            requests.set(level, Date.now() + 1000);
        }
        setTimeout(() => {
            if (isCurrent() && this.osrsClient.renderer?.minimapView?.level === level) {
                this.osrsClient.onMinimapRender?.(true);
            }
        }, 1000);
    }

    onRenderStart(now) {
        const lastCycle = this.osrsClient.playerClientTickAt;
        this.playerRenderState.fraction = lastCycle === undefined ? 1 :
            Math.min(1, Math.max(0, (now - lastCycle) / 20));
    }

    onRenderEnd() {
        this.playerRenderState.fraction = 1;
    }

    getEffectiveFpsLimit() {
        let limit = getPerformancePolicy().fpsLimit ?? super.getEffectiveFpsLimit();
        const target = Number(this.osrsClient.targetFps) | 0;
        if (target > 0) limit = limit > 0 ? Math.min(limit, target) : target;
        if (globalThis.document?.hidden) {
            const background = this.osrsClient.backgroundFpsLimit ?? 30;
            if (background > 0) limit = limit > 0 ? Math.min(limit, background) : background;
        }
        return limit > 0 ? limit : 0;
    }
}
