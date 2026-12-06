// Keep the current drawable scene until an instance is ready for installation.
export async function loadInstanceScene(host, templateChunks, regionX, regionY) {
    clearInstance(host);
    const build = new AbortController();
    host.instanceBuild = build;
    host.instance = {templateChunks, regionX, regionY};
    await new Promise(resolve => setTimeout(resolve, 0));
    if (build.signal.aborted) return;
    try {
        const terrain = await host.workerPool.queueLoad("instance-terrain", {
            instance: host.instance, sceneryVars: host.sceneryVars,
        }, build.signal);
        if (!build.signal.aborted) host.instanceTerrain = terrain;
    } catch (error) {
        if (!build.signal.aborted) throw error;
    }
}

export function clearInstance(host) {
    host.instanceBuild?.abort();
    host.instance = undefined;
    host.instanceBuild = undefined;
    host.instanceTerrain = undefined;
}
