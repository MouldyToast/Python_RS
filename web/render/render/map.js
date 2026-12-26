import { getMapSquareId } from "../../rs/map/MapFileIndex.js";

export async function beginLocReloadBatch(maps, queueLoadMap, nextFrame) {
    const ordered = Array.from(maps, ([key, request]) => ({
        key, request, mapId: getMapSquareId(...key.split(",").map(Number)),
    })).sort((a, b) => a.mapId - b.mapId);
    const loads = ordered.map(({key, request}) => {
        const ready = Promise.withResolvers();
        const commit = Promise.withResolvers();
        const load = Promise.resolve().then(() => queueLoadMap(key, request, (valid = () => true) => {
            ready.resolve(valid);
            return commit.promise;
        }));
        // Nonresident members have no visible half to replace. A failed
        // preparation must veto publication of every ready member.
        load.then(result => ready.resolve(result === false ? () => false : undefined),
            () => ready.resolve(() => false));
        return {load, ready: ready.promise, commit};
    });
    // A gate can straddle a square boundary. Publish the replacements in one frame.
    const validators = (await Promise.all(loads.map(({ready}) => ready))).filter(Boolean);
    let publish = false;
    try {
        if (validators.length) await nextFrame();
        publish = validators.every(valid => valid());
    } finally {
        for (const {commit} of loads) commit.resolve(publish);
    }
    return Promise.all(loads.map(({load}) => load));
}

export function loadLocMap(square, data, group, instanceLocations, installLocAnimations) {
    if (group === "door") return square.refreshDoorGeometry(data);
    if (instanceLocations) return square.refreshLocGeometry(data, [], instanceLocations);
    return installLocAnimations(square, data.sceneryTracks ?? [], data);
}
