const status = document.getElementById("status");

async function start() {
    await navigator.serviceWorker.register("/runtime-worker.js");
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
        await new Promise(resolve => {
            navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true });
        });
    }

    const loader = document.createElement("script");
    loader.src = "https://cjrtnc.leaningtech.com/5.0/loader.js";
    await new Promise((resolve, reject) => {
        loader.onload = resolve;
        loader.onerror = () => reject(new Error("Could not load CheerpJ."));
        document.head.append(loader);
    });

    await cheerpjInit({
        version: 11,
        wasmGC: false,
        javaProperties: ["jdk.net.usePlainSocketImpl=true"],
    });
    cheerpjCreateDisplay(1060, 780);
    status.textContent = "Revision 239. Sign in when the RuneLite window is ready.";
    const result = await cheerpjRunMain(
        "BrowserBoot",
        "/app/bootstrap.jar:/app/runelite.jar",
        "--jav_config=" + location.origin + "/jav_config.ws",
        "--safe-mode",
        "--disable-telemetry",
    );
    status.textContent = "RuneLite exited (" + result + ").";
}

start().catch(error => {
    status.textContent = error.message || String(error);
    console.error(error);
});
