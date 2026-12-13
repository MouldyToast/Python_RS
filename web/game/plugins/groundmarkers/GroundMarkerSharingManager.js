// Adapted from TSPS 88c79235cd. See web/runelite/LICENSE-TSPS.
import { byRegion, mergeImported, parsePoints, serializePoints } from "./groundMarkerPoints.js";

const ORBS_WORLDMAP = (160 << 16) | 55;
const ORBS_NOMAP_WORLDMAP = (895 << 16) | 53;

export class GroundMarkerSharingManager {
    constructor(plugin) { this.plugin = plugin; }

    transformMenuEntries(entries, widget) {
        if (!this.plugin.config.showImportExport() ||
            (widget?.uid !== ORBS_WORLDMAP && widget?.uid !== ORBS_NOMAP_WORLDMAP)) return entries;
        return [...entries,
            {option: "Export", target: "Ground Markers", onClick: () => void this.exportGroundMarkers()},
            {option: "Import", target: "Ground Markers", onClick: () => void this.promptForImport()},
            {option: "Clear", target: "Ground Markers", onClick: () => this.promptForClear()}];
    }

    sendChatMessage(message) { this.plugin.getClient().addGameMessage(message); }

    async exportGroundMarkers() {
        const points = this.plugin.getMapRegions().flatMap(id => this.plugin.getPoints(id));
        if (!points.length) return this.sendChatMessage("You have no ground markers to export.");
        try {
            await navigator.clipboard.writeText(serializePoints(points));
        } catch {
            return this.sendChatMessage("Unable to write to the system clipboard.");
        }
        this.sendChatMessage(`${points.length} ground markers were copied to your clipboard.`);
    }

    async promptForImport() {
        let text;
        try {
            text = await navigator.clipboard.readText();
        } catch {
            return this.sendChatMessage("Unable to read system clipboard.");
        }
        let points;
        try { points = parsePoints(text); } catch { points = []; }
        if (!points.length) return this.sendChatMessage("You do not have any ground markers copied in your clipboard.");
        if (!globalThis.confirm(`Import ${points.length} ground markers?`)) return;
        for (const [id, imported] of byRegion(points)) {
            this.plugin.savePoints(id, mergeImported(this.plugin.getPoints(id), imported));
        }
        this.plugin.loadPoints();
        this.sendChatMessage(`${points.length} ground markers were imported from the clipboard.`);
    }

    promptForClear() {
        const regions = this.plugin.getMapRegions();
        const count = regions.reduce((total, id) => total + this.plugin.getPoints(id).length, 0);
        if (!count) return this.sendChatMessage("You have no ground markers to clear.");
        if (!globalThis.confirm(`Clear the ${count} currently loaded ground markers?`)) return;
        for (const id of regions) this.plugin.savePoints(id, null);
        this.plugin.loadPoints();
        this.sendChatMessage(`${count} ground marker${count === 1 ? " was" : "s were"} cleared.`);
    }
}
