import { inverseViewModelRay } from "../../game/math/Raycast.js";

export function getWorldEntityAdjustedTerrainRay(host, ray, square) {
    if (square.worldViewId === undefined) return ray;
    const transform = host.getWorldEntityTransformForMap(square);
    if (!transform) return;
    const {view, modelView, originX, originZ} = transform;
    return inverseViewModelRay(ray, view, modelView, originX, originZ);
}
