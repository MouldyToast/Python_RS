// An instance owns its destination meshes as a unit until the next scene installs.
export async function loadInstanceScene(host, templateChunks, regionX, regionY) {
    let instance = host.instance;
    if (!instance || instance.templateChunks !== templateChunks ||
        instance.regionX !== regionX || instance.regionY !== regionY) {
        instance?.controller.abort();
        instance?.ready.resolve(false);
        instance = {templateChunks, regionX, regionY, controller: new AbortController(),
            started: 0, applied: 0, pending: 0, ready: Promise.withResolvers()};
        host.instance = instance;
    }
    const build = ++instance.started;
    instance.pending++;
    const signal = instance.controller.signal;
    const current = () => !signal.aborted && build > instance.applied;
    const meshes = new Map();
    let installed = false;
    try {
        await new Promise(resolve => setTimeout(resolve, 0));
        if (!current()) return;
        const locUpdates = host.getLocUpdates?.();
        instance.sampledLocUpdates = true;
        const sources = await host.workerPool.queueLoad("instance-terrain", {
            instance: {templateChunks, regionX, regionY}, sceneryVars: host.sceneryVars, locUpdates,
        }, signal);
        for (const [key, square] of sources) {
            if (!current()) return;
            if (square.hasTemplate) await host.installSquare(key, square, current, signal, true, {sources, meshes, locAnimationOverrides: locUpdates?.locAnimationOverrides});
        }
        if (!current()) return;
        replaceSceneWithInstance(host, instance, build, sources, meshes);
        installed = true;
    } catch (error) {
        if (current()) throw error;
    } finally {
        if (!installed) releaseMeshes(meshes);
        if (--instance.pending === 0 && !instance.applied) instance.ready.resolve(false);
    }
}

function replaceSceneWithInstance(host, instance, build, sources, meshes) {
    for (const [key, square] of meshes) {
        const previous = host.instanceTerrain?.meshes.get(key);
        if (!previous?.locTracks?.length) continue;
        const starts = new Map(previous.locTracks.map(track => [track.key, track.started]));
        for (const track of square.locTracks) track.started = starts.get(track.key) ?? track.started;
    }
    releaseMeshes(host.instanceTerrain?.meshes);
    host.instanceTerrain = {sources, meshes};
    if (host.onLocAnimationReady) {
        for (const square of meshes.values()) host.onLocAnimationReady(square.locAnimationOverrides.values());
    }
    host.osrsClient?.rehomeNpcs();
    instance.applied = build;
    instance.ready.resolve(true);
    host.scheduleDraw();
}

function releaseMeshes(meshes) {
    if (meshes) for (const mesh of meshes.values()) mesh.delete();
}

export function clearInstance(host) {
    host.instance?.controller.abort();
    host.instance?.ready.resolve(false);
    host.instance = undefined;
    releaseMeshes(host.instanceTerrain?.meshes);
    const installed = host.instanceTerrain;
    host.instanceTerrain = undefined;
    if (installed) host.osrsClient?.rehomeNpcs();
    host.scheduleDraw?.();
}
