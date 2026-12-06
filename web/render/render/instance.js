// Keep the current drawable scene until an instance is ready for installation.
export async function loadInstanceScene(host, templateChunks, regionX, regionY) {
    host.instanceBuild?.abort();
    const build = new AbortController();
    host.instanceBuild = build;
    host.instance = {templateChunks, regionX, regionY};
    await new Promise(resolve => setTimeout(resolve, 0));
    if (build.signal.aborted) return;
    try {
        const terrain = await host.workerPool.queueLoad("instance-terrain", {
            instance: host.instance, sceneryVars: host.sceneryVars,
        }, build.signal);
        if (build.signal.aborted) return;
        const meshes = new Map();
        let installed = false;
        try {
            for (const [key, square] of terrain) {
                if (!square.hasTemplate) continue;
                await host.installSquare(key, square, () => !build.signal.aborted, build.signal, true,
                    {sources: terrain, meshes});
                build.signal.throwIfAborted();
            }
            releaseMeshes(host.instanceTerrain?.meshes);
            host.instanceTerrain = {sources: terrain, meshes};
            installed = true;
            host.scheduleDraw();
        } finally {
            if (!installed) releaseMeshes(meshes);
        }
    } catch (error) {
        if (!build.signal.aborted) throw error;
    }
}

function releaseMeshes(meshes) {
    if (meshes) for (const mesh of meshes.values()) mesh.delete();
}

export function clearInstance(host) {
    host.instanceBuild?.abort();
    host.instance = undefined;
    host.instanceBuild = undefined;
    releaseMeshes(host.instanceTerrain?.meshes);
    host.instanceTerrain = undefined;
    host.scheduleDraw?.();
}
