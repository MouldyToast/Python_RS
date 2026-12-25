// The HTTP-backed cache resolves groups inside the loader. This is the TSPS
// resident-cache branch. IndexedDB square reads and writes sit outside a pass.
export async function runWithSparseRetry(workerState, task, signal) {
    signal.throwIfAborted();
    workerState.scenePasses++;
    globalThis.sceneProbe?.count("scene.pass");
    try {
        const result = await task();
        signal.throwIfAborted();
        return result;
    } finally {
        workerState.scenePasses--;
    }
}
