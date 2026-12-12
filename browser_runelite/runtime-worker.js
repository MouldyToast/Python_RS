const runtimeScript = "https://cjrtnc.leaningtech.com/5.0/cheerpOS.js";

self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", event => {
    if (event.request.url === runtimeScript) {
        event.respondWith(patchRuntime().catch(async error => {
            const client = await self.clients.get(event.clientId);
            client?.postMessage({ type: "runtime-error", message: error.message });
            return Response.error();
        }));
    }
});

async function patchRuntime() {
    const [runtime, socket] = await Promise.all([
        fetch(runtimeScript, { mode: "cors" }),
        fetch("/game-socket.js"),
    ]);
    if (!runtime.ok || !socket.ok) {
        throw new Error("Could not load the CheerpJ socket adapter.");
    }

    const original = await runtime.text();
    const connect = "function httpSocketConnect(fileData, ipAddr, ipPort)\n{";
    const canRead = "canReadPromise = fileData.net.canRead(fileData);";
    if (!original.includes(connect) || !original.includes(canRead)) {
        throw new Error("CheerpJ changed its socket implementation.");
    }

    const patched = original
        .replace(connect, connect + `
    if (ipPort === 43594 || ipPort === 40001 || ipPort === 50001) {
        return browserGameSocket(fileData);
    }`)
        .replace(canRead, `canReadPromise = fileData.net.canRead(fileData) ?? new Promise(resolve => {
            const timer = setInterval(() => {
                if (fileData.chunks.length || fileData.currData === null) {
                    clearInterval(timer);
                    resolve(0);
                }
            }, 10);
        });`);
    return new Response(patched + "\n" + await socket.text(), {
        headers: { "Content-Type": "text/javascript" },
    });
}
