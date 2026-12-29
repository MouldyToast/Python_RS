import { viewportRect } from "../../../game/CameraViewport.js";
import { pickSceneTerrain } from "../terrain/pick.js";

export function screenToRay(host, mouseX, mouseY) {
    const {canvas, interactionView} = host;
    if (!interactionView) return;
    const bounds = canvas.getBoundingClientRect();
    const {view, baseX, baseZ} = interactionView;
    const rect = viewportRect(view.viewport, bounds.width, bounds.height);
    const {width, height} = rect;
    const x = mouseX - bounds.left - rect.x, y = mouseY - bounds.top - rect.y;
    if (!width || !height || !view.viewport.scale || x < 0 || y < 0 || x >= width || y >= height) return;
    const ray = view.ray(2 * x / width - 1, 1 - 2 * y / height);
    const eye = [ray.eye[0] + baseX + 32, ray.eye[1], ray.eye[2] + baseZ + 32];
    return {...ray, eye, focalPx: view.viewport.scale * height / view.viewport.height};
}

export function computeTileAt(host, ray) {
    const tile = pickSceneTerrain(host, ray);
    if (!tile) return;
    if (tile.worldViewId === undefined) return {x: tile.tileX, y: tile.tileY, plane: host.getPlayerRawPlane()};
    return {x: tile.tileX, y: tile.tileY, plane: tile.plane, worldViewId: tile.worldViewId};
}
