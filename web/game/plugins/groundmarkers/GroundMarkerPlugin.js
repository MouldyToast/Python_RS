// Adapted from TSPS 88c79235cd. See web/runelite/LICENSE-TSPS.
import { ConfigManager } from "../../../runelite/client/config/ConfigManager.js";
import { Plugin } from "../../../runelite/client/plugins/Plugin.js";
import { CLIENT_TOKEN, inject } from "../../../runelite/client/plugins/PluginInjector.js";
import { GameState } from "../../login/GameState.js";
import { fromLocalInstance, fromRegion, regionIdOf, regionLocal, sceneRegionIds, toLocalInstance } from "../../scene/worldPoint.js";
import { GroundMarkerConfig } from "./GroundMarkerConfig.js";
import { GroundMarkerMinimapOverlay, GroundMarkerOverlay } from "./GroundMarkerOverlay.js";
import { REGION_PREFIX, parsePoints, samePoint, serializePoints } from "./groundMarkerPoints.js";
import { GroundMarkerSharingManager } from "./GroundMarkerSharingManager.js";

const GROUP = GroundMarkerConfig.group;

export class GroundMarkerPlugin extends Plugin {
    static descriptor = {
        name: "Ground Markers",
        description: "Enable marking of tiles using the Shift key",
        tags: ["overlay", "tiles"],
        configKey: "groundmarkerplugin",
    };
    static config = GroundMarkerConfig;

    constructor(client, configManager) {
        super();
        this.client = client ?? inject(CLIENT_TOKEN);
        this.configManager = configManager ?? inject(ConfigManager);
        this.config = this.configManager.getConfig(GroundMarkerConfig);
        this.sharingManager = new GroundMarkerSharingManager(this);
        this.overlays = [new GroundMarkerOverlay(this), new GroundMarkerMinimapOverlay(this)];
        this.points = [];
        this.deckPoints = new WeakMap();
    }

    getClient() { return this.client; }

    isLoggedIn() { return this.client.stateMachine.getState() === GameState.LOGGED_IN; }

    playerTile() {
        const player = this.client.renderer?.minimapView?.local;
        if (player) return {x: player.x, y: player.z, plane: player.level};
    }

    playerPlane() { return this.playerTile()?.plane ?? this.client.renderer?.minimapView?.level ?? 0; }

    widgetOverlays() { return this.isStarted() ? this.overlays : []; }

    startUp() { this.loadPoints(); }

    shutDown() {
        this.points = [];
        this.deckPoints = new WeakMap();
        this.sceneKey = undefined;
        this.sceneTemplates = undefined;
        this.client.onWidgetRender?.();
    }

    onGameTick() {
        const scene = this.instanceScene();
        if (this.sceneKey !== this.currentSceneKey(scene) || scene.templates !== this.sceneTemplates) this.loadPoints();
    }

    onConfigChanged(event) {
        if (event.getGroup() === GROUP) this.client.onWidgetRender?.();
    }

    instanceScene(view) {
        if (view) return {baseX: view.baseX, baseY: view.baseY, templates: view.templateChunks};
        const {baseX, baseY, inInstance, instanceTemplateChunks} = this.client.clientState;
        return {baseX, baseY, templates: inInstance ? instanceTemplateChunks : null};
    }

    getMapRegions() { return [...sceneRegionIds(this.instanceScene())]; }

    currentSceneKey({baseX, baseY, templates}) {
        if (!this.isLoggedIn() || baseX < 0 || baseY < 0) return "";
        if (templates) return `i${baseX},${baseY}`;
        return this.getMapRegions().sort((a, b) => a - b).join(",");
    }

    savePoints(regionId, points) {
        const key = REGION_PREFIX + regionId;
        if (points?.length) this.configManager.setConfiguration(GROUP, key, serializePoints(points));
        else this.configManager.unsetConfiguration(GROUP, key);
    }

    getPoints(regionId) {
        try {
            return parsePoints(this.configManager.getConfiguration(GROUP, REGION_PREFIX + regionId));
        } catch (error) {
            console.warn(`[ground-markers] region ${regionId} has malformed markers`, error);
            return [];
        }
    }

    loadPoints() {
        const scene = this.instanceScene();
        this.sceneKey = this.currentSceneKey(scene);
        this.sceneTemplates = scene.templates;
        this.deckPoints = new WeakMap();
        this.points = this.sceneKey ? this.translatePoints(scene, this.getMapRegions()) : [];
        this.client.onWidgetRender?.();
    }

    // REBUILD_WORLDENTITY replaces the view object, even for a reused id.
    pointsForDeck(view) {
        if (!this.deckPoints.has(view)) {
            const scene = this.instanceScene(view);
            this.deckPoints.set(view, this.translatePoints(scene, view.mapRegions ?? sceneRegionIds(scene)));
        }
        return this.deckPoints.get(view);
    }

    translatePoints(scene, regions) {
        const points = [];
        for (const regionId of regions) {
            for (const point of this.getPoints(regionId)) {
                const template = fromRegion(point.regionId, point.regionX, point.regionY, point.z);
                for (const worldPoint of toLocalInstance(scene, template)) {
                    points.push({worldPoint, color: point.color, label: point.label});
                }
            }
        }
        return points;
    }

    transformMenuEntries(entries, context) {
        if (!this.isStarted()) return entries;
        if (context.surface === "widget") return this.sharingManager.transformMenuEntries(entries, context.widget);
        if (context.surface !== "world" || !context.shiftKey || context.ctrlKey) return entries;
        const index = entries.findIndex(entry => entry.option === "Walk here" && entry.tile);
        if (index < 0) return entries;
        const tile = entries[index].tile;
        const deck = tile.worldViewId >= 0 ? this.client.worldViewManager.getWorldView(tile.worldViewId) : undefined;
        if (tile.worldViewId >= 0 && !deck) return entries;
        const worldPoint = fromLocalInstance(this.instanceScene(deck), {x: tile.x, y: tile.y,
            plane: tile.level ?? deck?.level ?? this.playerPlane()});
        const point = this.toPoint(worldPoint);
        const regionPoints = this.getPoints(point.regionId);
        const existing = regionPoints.find(saved => samePoint(saved, point));
        const added = [{option: existing ? "Unmark" : "Mark", target: "Tile", onClick: () => this.markTile(worldPoint)}];
        if (existing) {
            added.push({option: "Label", target: "Tile", onClick: () => this.labelTile(existing)});
            const colors = new Set(this.points.map(point => point.color));
            const subEntries = [];
            if (regionPoints.length > 1) subEntries.push({option: "Reset all", onClick: () => this.promptResetAll(point.regionId)});
            subEntries.unshift({option: "Pick", onClick: () => this.pickColor(existing)});
            for (const color of colors) {
                if (color === undefined || color === existing.color) continue;
                const rgb = (color & 0xffffff).toString(16).padStart(6, "0");
                subEntries.unshift({option: `<col=${rgb}>Color</col>`, onClick: () => this.colorTile(existing, color)});
            }
            added.push({option: "Color", target: "Tile", subEntries});
        }
        return [...entries.slice(0, index), ...added, ...entries.slice(index)];
    }

    toPoint(point) {
        return {regionId: regionIdOf(point.x, point.y), regionX: regionLocal(point.x),
            regionY: regionLocal(point.y), z: point.plane};
    }

    markTile(worldPoint) {
        const point = {...this.toPoint(worldPoint), color: Number(this.config.markerColor()) >>> 0};
        const points = this.getPoints(point.regionId);
        const index = points.findIndex(saved => samePoint(saved, point));
        if (index >= 0) points.splice(index, 1);
        else points.push(point);
        this.savePoints(point.regionId, points);
        this.loadPoints();
    }

    labelTile(existing) {
        const label = globalThis.prompt("Tile label", existing.label ?? "");
        if (label !== null) this.replacePoint(existing, {label: label || undefined});
    }

    colorTile(existing, color) {
        this.replacePoint(existing, {color: color >>> 0});
    }

    replacePoint(existing, changes) {
        const points = this.getPoints(existing.regionId);
        if (!points.some(saved => samePoint(saved, existing))) return;
        this.savePoints(existing.regionId, points.map(saved => samePoint(saved, existing) ? {...saved, ...changes} : saved));
        this.loadPoints();
    }

    promptResetAll(regionId) {
        const points = this.getPoints(regionId);
        if (!globalThis.confirm(`Reset the color of ${points.length} ground markers?`)) return;
        const color = Number(this.config.markerColor()) >>> 0;
        this.savePoints(regionId, points.map(point => ({...point, color})));
        this.loadPoints();
    }

    pickColor(existing) {
        const input = document.createElement("input");
        input.type = "color";
        input.title = "Tile marker color";
        const current = existing.color ?? (Number(this.config.markerColor()) >>> 0);
        input.value = `#${(current & 0xffffff).toString(16).padStart(6, "0")}`;
        input.style.position = "fixed";
        input.style.left = "-100px";
        input.addEventListener("change", () => {
            this.colorTile(existing, (current & 0xff000000) | parseInt(input.value.slice(1), 16));
            input.remove();
        }, {once: true});
        input.addEventListener("cancel", () => input.remove(), {once: true});
        input.addEventListener("blur", () => setTimeout(() => input.remove(), 0), {once: true});
        document.body.appendChild(input);
        try { input.showPicker(); } catch { input.click(); }
    }
}
