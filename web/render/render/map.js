import { getMapSquareId } from "../../rs/map/MapFileIndex.js";

export async function beginLocReloadBatch(maps, queueLoadMap, nextFrame) {
    const ordered = Array.from(maps, ([key, request]) => ({
        key, request, mapId: getMapSquareId(...key.split(",").map(Number)),
    })).sort((a, b) => a.mapId - b.mapId);
    const loads = ordered.map(({key, request}) => {
        const ready = Promise.withResolvers();
        const commit = Promise.withResolvers();
        const load = Promise.resolve().then(() => queueLoadMap(key, request, () => {
            ready.resolve(true);
            return commit.promise;
        }));
        load.then(() => ready.resolve(false), () => ready.resolve(false));
        return {load, ready: ready.promise, commit};
    });
    // A gate can straddle a square boundary. Publish the replacements in one frame.
    if ((await Promise.all(loads.map(({ready}) => ready))).some(Boolean)) await nextFrame();
    for (const {commit} of loads) commit.resolve();
    return Promise.all(loads.map(({load}) => load));
}

export function loadLocMap(square, data, group, instanceLocations, level, installLocAnimations) {
    if (group === "door") return square.refreshDoorGeometry(data);
    if (instanceLocations) return square.refreshLocGeometry(data, [], instanceLocations, level);
    return installLocAnimations(square, data.sceneryTracks ?? [], data);
}
