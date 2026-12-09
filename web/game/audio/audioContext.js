const pendingResumes = new WeakSet();

export function resumeAudioContextIfNeeded(context) {
    if (!["suspended", "interrupted"].includes(context.state) || pendingResumes.has(context)) return;
    pendingResumes.add(context);
    void context.resume().catch(() => {}).finally(() => pendingResumes.delete(context));
}

let sharedMusicContext;
let sharedMusicWorkletPromise;

export function getMusicWorkletUnsupportedReason() {
    if (!(globalThis.AudioContext ?? globalThis.webkitAudioContext)) return "Web Audio is unavailable";
    if (typeof AudioWorkletNode === "undefined") return "Music requires AudioWorklet (HTTPS or localhost)";
    return null;
}

export async function ensureSharedMusicWorklet(url) {
    if (!sharedMusicContext || sharedMusicContext.state === "closed") {
        const Audio = globalThis.AudioContext ?? globalThis.webkitAudioContext;
        sharedMusicContext = new Audio();
        sharedMusicWorkletPromise = undefined;
    }
    const context = sharedMusicContext;
    sharedMusicWorkletPromise ??= context.audioWorklet.addModule(url).catch(error => {
        sharedMusicWorkletPromise = undefined;
        throw error;
    });
    await sharedMusicWorkletPromise;
    return context;
}
