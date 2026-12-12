const status = document.getElementById("status");

async function start() {
    const query = new URLSearchParams(location.search);
    const profile = query.get("profile") === "1"
        ? (await import("/profile.js")).createProfile()
        : null;
    const webgl = query.get("renderer") === "webgl2";
    let renderNatives;
    const display = document.getElementById("display");
    if (webgl) {
        const [{ createRenderBridge }, { createWebGL2 }] = await Promise.all([
            import("/render-bridge.js"), import("/webgl2.js"),
        ]);
        renderNatives = createRenderBridge(createWebGL2(display), status);
    }
    profile?.mark("boot-start");
    await navigator.serviceWorker.register("/runtime-worker.js");
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
        await new Promise(resolve => {
            navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true });
        });
    }
    profile?.mark("service-worker-ready");

    const loader = document.createElement("script");
    loader.src = "https://cjrtnc.leaningtech.com/5.0/loader.js";
    await new Promise((resolve, reject) => {
        loader.onload = resolve;
        loader.onerror = () => reject(new Error("Could not load CheerpJ."));
        document.head.append(loader);
    });
    profile?.mark("runtime-loader-ready");

    await cheerpjInit({
        version: 11,
        wasmGC: false,
        javaProperties: ["jdk.net.usePlainSocketImpl=true"],
        natives: { ...profile?.natives, ...renderNatives },
    });
    profile?.mark("runtime-ready");
    cheerpjCreateDisplay(1060, 780, display);
    status.textContent = "Revision 239. Sign in when the RuneLite window is ready.";
    profile?.mark("java-main-start");
    const result = await cheerpjRunMain(
        "BrowserBoot",
        "/app/bootstrap.jar:/app/runelite.jar",
        ...(profile ? ["--browser-profile"] : []),
        ...(webgl ? ["--browser-webgl"] : []),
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
