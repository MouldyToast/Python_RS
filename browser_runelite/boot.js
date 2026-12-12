const status = document.getElementById("status");
const progress = document.getElementById("startup-progress");
const startedAt = performance.now();
let phase = "Starting the browser launcher";
let phaseStartedAt = startedAt;
let startupError;

function renderProgress() {
    const elapsed = Math.floor((performance.now() - startedAt) / 1000);
    const stalled = performance.now() - phaseStartedAt >= 60_000;
    progress.textContent = startupError
        ? phase
        : `${phase} (${elapsed}s)${stalled ? ". This stage has been waiting for at least a minute." : ""}`;
}

function startupPhase(message, done = false) {
    if (startupError) return;
    phase = message;
    phaseStartedAt = performance.now();
    renderProgress();
    if (done) clearInterval(progressTimer);
}

function startupFailed(error) {
    if (startupError) return;
    startupError = error;
    phase = phase + " failed. " + error.message;
    renderProgress();
    clearInterval(progressTimer);
    console.error(error);
}

const progressTimer = setInterval(renderProgress, 1000);

async function start() {
    const query = new URLSearchParams(location.search);
    const profile = query.get("profile") === "1"
        ? (await import("/profile.js")).createProfile()
        : null;
    const webgl = query.get("renderer") === "webgl2";
    const fps = query.get("fps");
    let renderNatives;
    const display = document.getElementById("display");
    if (webgl) {
        const [{ createRenderBridge }, { createWebGL2, loadUiDiff }] = await Promise.all([
            import("/render-bridge.js"), import("/webgl2.js"),
        ]);
        const [uiDiff, modelDiff] = await Promise.all([
            query.get("uiUploads") === "partial" ? loadUiDiff() : null,
            loadUiDiff(),
        ]);
        renderNatives = createRenderBridge(createWebGL2(display, uiDiff, modelDiff), status, profile?.recordAssetFrame);
    }
    profile?.mark("boot-start");
    startupPhase("Starting the browser network adapter");
    navigator.serviceWorker.addEventListener("message", event => {
        if (event.source === navigator.serviceWorker.controller && event.data?.type === "runtime-error") {
            startupFailed(new Error(event.data.message));
        }
    });
    await navigator.serviceWorker.register("/runtime-worker.js");
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
        await new Promise(resolve => {
            navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true });
        });
    }
    profile?.mark("service-worker-ready");

    startupPhase("Downloading the CheerpJ launcher");
    const loader = document.createElement("script");
    loader.src = "https://cjrtnc.leaningtech.com/5.0/loader.js";
    await new Promise((resolve, reject) => {
        loader.onload = resolve;
        loader.onerror = () => reject(new Error("Could not load CheerpJ."));
        document.head.append(loader);
    });
    profile?.mark("runtime-loader-ready");

    startupPhase("Starting the CheerpJ Java runtime");
    await cheerpjInit({
        version: 11,
        wasmGC: false,
        javaProperties: [
            "jdk.net.usePlainSocketImpl=true",
            "pythonrs.browser.origin=" + location.origin,
            "runelite.pluginhub.version=1.12.32",
            ...(webgl && fps !== null && /^\d{1,3}$/.test(fps) ? ["pythonrs.browser.fps=" + Number(fps)] : []),
        ],
        natives: {
            ...profile?.natives,
            ...renderNatives,
            async Java_net_runelite_client_ui_SplashScreen_browserStage(_lib, message, done) {
                startupPhase(message, done);
            },
        },
    });
    profile?.mark("runtime-ready");
    cheerpjCreateDisplay(1060, 780, display);
    status.textContent = "Revision 239. Sign in when the RuneLite window is ready.";
    startupPhase("Opening the RuneLite JARs");
    profile?.mark("java-main-start");
    const result = await cheerpjRunMain(
        "BrowserBoot",
        "/app/bootstrap.jar:/app/runelite.jar",
        ...(profile ? ["--browser-profile"] : []),
        ...(webgl ? ["--browser-webgl"] : []),
        "--jav_config=" + location.origin + "/jav_config.ws",
        "--disable-telemetry",
    );
    status.textContent = "RuneLite exited (" + result + ").";
    startupPhase("RuneLite exited (" + result + ")", true);
}

start().catch(startupFailed);
