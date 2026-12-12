const status = document.getElementById("status");

async function start() {
    const profile = new URLSearchParams(location.search).get("profile") === "1"
        ? (await import("/profile.js")).createProfile()
        : null;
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
        ...(profile && { natives: profile.natives }),
    });
    profile?.mark("runtime-ready");
    cheerpjCreateDisplay(1060, 780);
    status.textContent = "Revision 239. Sign in when the RuneLite window is ready.";
    profile?.mark("java-main-start");
    const result = await cheerpjRunMain(
        "BrowserBoot",
        "/app/bootstrap.jar:/app/runelite.jar",
        ...(profile ? ["--browser-profile"] : []),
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
