import { stampPlayerUpdate } from "./ecs/PlayerEcs.js";
import { getUiRenderMetrics } from "../ui/UiScale.js";
import { DEVICE_OPTION_AFK_MINUTES } from "./settings/allSettingsClient.js";
import { handleInboundSync } from "../network/serverConnection/handlers/inboundSync.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";
import { RenderDataWorkerPool } from "./worker/RenderDataWorkerPool.js";
import { sendResumeCountDialog } from "../network/serverConnection/outgoing/bank.js";
import { sendCloseModal, sendIfTriggerOpLocal, sendResumeNameDialog, sendResumePauseButton, sendWidgetAction } from "../network/serverConnection/outgoing/widgets.js";
import { OsrsClient, RESIZABLE_GAMEFRAME_GROUP_ID, WELCOME_SCREEN_GROUP_ID } from "./OsrsClient.js";
import { pickRendererType } from "./GameRenderers.js";
import { GameContainer } from "./GameContainer.js";
import { GameState } from "./login/GameState.js";
import { hasLoginMapSquare } from "./MapManager.js";

import { loadCacheFilesAuto } from "./Caches.js";
import { createLoginRenderer } from "./login/LoginRenderer.js";
import { saveRememberedUsername } from "./login/LoginState.js";
import { sendLogin, sendLogout } from "../network/serverConnection/login.js";
import { notifyTick } from "../network/serverConnection/timing.js";
import { createWidgetsOverlay } from "../widgets/gl/widgetsOverlayFactory.js";
import { openChooseOption } from "../widgets/gl/choose-option.js";
import { CHATBOX_GROUP_ID, CHATBOX_PANE, PM_CHAT_GROUP_ID, PM_CHAT_PANE } from "../widgets/gl/chatbox.js";
import { sendChat, sendChatFilter } from "../network/serverConnection/outgoing/inventoryChat.js";
import { processWidgetKeyboardInput } from "./widgets/input/widgetKeyboardInput.js";
import { InputManager } from "./InputManager.js";
import { WidgetInputController } from "./widgets/WidgetInputController.js";

const loadingProgress = document.querySelector("#client-loading progress");
const loadingStatus = document.querySelector("#client-loading-status");
const clientLoading = document.querySelector("#client-loading");

function showLoadingError(error) {
    loadingStatus.textContent = error.message;
    loadingProgress.hidden = true;
    clientLoading.classList.add("client-loading-failed");
}

const rendererType = await pickRendererType();
if (rendererType === undefined) {
    const error = new Error("No renderers available");
    showLoadingError(error);
    throw error;
}

const session = document.querySelector("#session");
let worldReady = false;
const osrsClient = new OsrsClient(undefined, {
    rendererType,
    startRuneLite: true,
    getPlayerPosition: () => currentPosition,
    getWidgetViewport: () => getUiRenderMetrics(canvas.clientWidth || window.innerWidth,
        canvas.clientHeight || window.innerHeight, window.devicePixelRatio || 1,
        osrsClient.widgetManager?.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID),
    getOpenMenu: () => widgetsOverlay?.menu,
    onWidgetRootChanged: updateWidgetsOverlay,
    onWidgetRender: updateWidgetsOverlay,
    onMinimapRender: reason => widgetsOverlay?.requestMinimapRender(reason),
});
const renderer = osrsClient.worldRenderer;
const { canvas } = renderer;
canvas.id = "map";
canvas.setAttribute("aria-label", "Game view");
GameContainer(document.querySelector(".game-container-root"), osrsClient, renderer);

let connection;
let returnToTitle = false;
let pendingScene;
let startupAssets;
let currentScene;
let currentPosition;
let visiblePlayers = [];
let visibleNpcs = new Map();
let sceneryVars = {};
let walking = false;
let enteringScene;
let sceneFailure;
let clientManifest;
let widgetsOverlay;
let welcomePending = false;
osrsClient.onPaletteChanged = () => widgetsOverlay?.invalidatePaletteCaches();
osrsClient.onMapPaletteChanged = () => widgetsOverlay?.requestRender();
osrsClient.onInterfaceScalingChanged = () => {
    if (!widgetsOverlay) return;
    widgetsOverlay.menu = undefined;
    widgetsOverlay.invalidateSize();
};

function returnToStart() {
    returnToTitle = true;
    connection?.close();
}

const workerPool = RenderDataWorkerPool.create(getPerformancePolicy().workerCount);
globalThis.sceneProbe?.event("policy", {preset: getPerformancePolicy().preset, resolution: getPerformancePolicy().sceneResolution});
const cacheRequest = loadCacheFilesAuto();
const login = createLoginRenderer(document.querySelector("#login"), {
    onSubmit: startLogin,
    onCancel: returnToStart,
    onTitleMusicChange: disabled => osrsClient.setTitleMusicDisabled(disabled),
});

osrsClient.prepareLoginScreen(login);
const unlockTitleMusic = () => osrsClient.musicSystem?.unlock();
window.addEventListener("pointerdown", unlockTitleMusic);
window.addEventListener("keydown", unlockTitleMusic);

async function prepareClient() {
    try {
        const loadedCache = await cacheRequest;
        clientManifest = loadedCache.manifest;
        startupAssets = await osrsClient.initCache(clientManifest, workerPool, {
            loadedCache,
            prepareWidgets: getWidgetsOverlay,
            async showPhase(percent, message) {
                loadingProgress.value = percent;
                loadingStatus.textContent = message;
                await new Promise(resolve => setTimeout(resolve, 1));
            },
        });
    } catch (error) {
        workerPool.terminate();
        showLoadingError(error);
    }
}

void prepareClient();

async function enterWhenReady() {
    const scene = currentScene;
    const socket = connection;
    if (worldReady || !scene || enteringScene === scene) return;
    enteringScene = scene;
    const ready = await scene.waitForInitialWorld();
    if (connection !== socket || currentScene !== scene || socket.readyState !== WebSocket.OPEN) return;
    if (!ready) {
        sceneFailure = "Could not prepare the starting terrain.";
        socket.close();
        return;
    }
    worldReady = true;
    updateWidgetsOverlay();
}

function presentGame() {
    if (osrsClient.stateMachine.getState() !== GameState.LOGGED_IN) {
        login.hide();
        session.hidden = false;
        osrsClient.stateMachine.transition(GameState.LOGGED_IN);
        osrsClient.startSparsePrefetchWhenSceneReady();
    }
}

function getWidgetsOverlay() {
    if (!widgetsOverlay) {
        widgetsOverlay = createWidgetsOverlay(session.querySelector(".game-canvas-stage"), osrsClient, clientManifest);
        renderer.widgetsOverlay = widgetsOverlay;
        osrsClient.widgetInputController = new WidgetInputController(osrsClient, widgetsOverlay,
            () => connection, renderer.inputManager);
    }
    return widgetsOverlay;
}

function updateWidgetsOverlay() {
    if (!worldReady) return;
    const manager = osrsClient.widgetManager;
    const loggedIn = osrsClient.stateMachine.getState() === GameState.LOGGED_IN;
    if (manager?.rootInterface === WELCOME_SCREEN_GROUP_ID) {
        try {
            const overlay = getWidgetsOverlay();
            presentGame();
            overlay.setVisible(true, !loggedIn);
        } catch (error) {
            sceneFailure = `Could not open the welcome screen. ${error.message}`;
            connection?.close();
        }
        return;
    }

    const hasGameframe = manager?.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID;
    if (welcomePending && !loggedIn) return; // Wait for the server's Welcome root.
    if (welcomePending || !loggedIn) {
        const mounts = manager?.interfaceParents;
        if (!hasGameframe || mounts?.get(CHATBOX_PANE)?.group !== CHATBOX_GROUP_ID ||
            mounts?.get(PM_CHAT_PANE)?.group !== PM_CHAT_GROUP_ID) {
            widgetsOverlay?.setVisible(false);
            return;
        }
        // The restored gameframe mounts arrive asynchronously. Keep the same
        // game surface and masked scene until the bootstrap can be presented.
        welcomePending = false;
        renderer.worldImageMasked = false;
        currentScene?.requestEffectDraw();
        presentGame();
        canvas.focus();
    }
    if (manager?.root || widgetsOverlay?.menu) getWidgetsOverlay().setVisible(true);
    else widgetsOverlay?.setVisible(false);
}

async function showPosition(next, receivedAt = performance.now()) {
    currentPosition = next;
    const root = renderer.getRootPosition(next);
    if (!root) return;
    // MapManager streams the current build area. A floor change only updates
    // the controlled player, including while the initial scene is loading.
    if (currentScene) {
        currentScene.update(next, receivedAt);
        return;
    }
    if (pendingScene) return;
    const controller = new AbortController();
    pendingScene = controller;
    try {
        const loaded = await renderer.loadScene(root, controller.signal, sceneryVars);
        if (controller.signal.aborted) {
            loaded.dispose();
            return;
        }
        currentScene = loaded;
        osrsClient.setRenderer(loaded);
        loaded.update(currentPosition);
        loaded.updatePlayers(visiblePlayers);
        loaded.updateNpcs(visibleNpcs);
        loaded.refreshGroundItemMeshes(osrsClient.groundItems);
        loaded.updateScenery(sceneryVars);
        void enterWhenReady();
    } catch (error) {
        if (controller.signal.aborted) return;
        sceneFailure = `Could not prepare the world. ${error.message}`;
        connection?.close();
    } finally {
        if (pendingScene === controller) pendingScene = undefined;
    }
}

renderer.closeWorldMenu = () => {
    if (!widgetsOverlay?.menu || widgetsOverlay.menu.widget) return false;
    widgetsOverlay.menu = undefined;
    updateWidgetsOverlay();
    return true;
};
renderer.openWorldMenu = (entries, click) => {
    const overlay = getWidgetsOverlay();
    overlay.setVisible(true);
    overlay.menu = openChooseOption(overlay.layoutViewport, entries, overlay.textures.getFont(496), ...overlay.point(click));
    overlay.requestRender();
};

renderer.inputManager = new InputManager(canvas, osrsClient, () => connection,
    () => !session.hidden && !welcomePending && walking, renderer.closeWorldMenu,
    () => renderer.scheduleInteractionFrame?.());
renderer.inputManager.onShiftChanged = () => osrsClient.onShiftChanged();
renderer.inputManager.setIdleLogoutMinutes(osrsClient.deviceOptions.get(DEVICE_OPTION_AFK_MINUTES));
osrsClient.bindFullscreen();

osrsClient.sendChatFilter = (...args) => sendChatFilter(connection, ...args);
osrsClient.sendChat = (...args) => sendChat(connection, ...args);
osrsClient.sendWidgetAction = ({widgetId, opId, slot, itemId}, mountId) =>
    sendWidgetAction(connection, widgetId, opId, slot, itemId, 0, mountId);
osrsClient.closeModal = () => sendCloseModal(connection);
osrsClient.sendIfTriggerOpLocal = (...args) => sendIfTriggerOpLocal(connection, ...args);
osrsClient.sendResumeCountDialog = (amount, promptId) => sendResumeCountDialog(connection, amount, promptId);
osrsClient.sendResumeNameDialog = name => sendResumeNameDialog(connection, name);
osrsClient.sendResumePauseButton = (uid, slot) => sendResumePauseButton(connection, uid, slot);
osrsClient.requestLogout = () => sendLogout(connection);

session.addEventListener("keydown", event => {
    if (event.key === "Escape" && renderer.closeWorldMenu()) return;
    if (event.defaultPrevented || session.hidden || welcomePending || !worldReady) return;
    osrsClient.handleSidePanelHotkey(event);
    if (event.target !== canvas && event.target !== widgetsOverlay?.canvas) return;
    const keyEvents = renderer.inputManager.keyDown(event);
    if (keyEvents.length) {
        void osrsClient.enqueueWidgetWork(() => processWidgetKeyboardInput(osrsClient, keyEvents)).catch(() => {});
    }
});

function startLogin(credentials, remember) {
    osrsClient.soundEffectSystem?.unlock();
    if (connection) return;
    returnToTitle = false;
    sceneFailure = "";
    const socket = sendLogin(credentials, {
        hasNpcArchive: !!startupAssets?.hasNpcModel,
        onMessage: message => handleGameMessage(message, remember),
        onStatus: login.setStatus,
        onClose: failure => closeSession(socket, failure),
    });
    connection = socket;
    osrsClient.stateMachine.transition(GameState.CONNECTING);
    login.show("connecting", "Connecting to server…");
}

function handleGameMessage(message, remember) {
    switch (message.type) {
        case "logout_response":
            if (message.payload.success) returnToTitle = true;
            break;
        case "login_ok":
            osrsClient.resetSession();
            osrsClient.optionChatVarp = message.optionChatVarp;
            renderer.inputManager.resetIdleLogout();
            handleInboundSync(message, osrsClient.clientState);
            osrsClient.localPlayerName = message.username;
            osrsClient.stateMachine.transition(GameState.LOADING_GAME);
            osrsClient.npcEcs.hasNpcModel = startupAssets?.hasNpcModel;
            osrsClient.npcEcs.npcTypeLoader = startupAssets?.npcTypeLoader;
            saveRememberedUsername(message.username, remember);
            walking = message.walking === true;
            welcomePending = message.welcomeScreen === true;
            renderer.worldImageMasked = welcomePending;
            sceneryVars = message.sceneryVars ?? {};
            osrsClient.setSceneryVars(sceneryVars);
            login.setStatus("Entering the world…");
            currentPosition = message.position;
            if (hasLoginMapSquare(currentPosition, osrsClient.mapFileIndex)) void showPosition(currentPosition);
            break;
        case "tick": {
            handleInboundSync(message, osrsClient.clientState);
            const receivedAt = performance.now();
            if (message.chatContacts) osrsClient.setChatContacts(message.chatContacts);
            if (message.position) currentPosition = stampPlayerUpdate(message.position, receivedAt, currentPosition);
            if (message.players) {
                visiblePlayers = message.players.map(player =>
                    stampPlayerUpdate(player, receivedAt, osrsClient.visiblePlayers.get(player.id)));
                osrsClient.visiblePlayers = new Map(visiblePlayers.map(player => [player.id, player]));
            }
            const npcEcs = osrsClient.npcEcs;
            npcEcs.seqTypeLoader = startupAssets?.seqTypeLoader ?? currentScene?.seqTypeLoader;
            if (message.npcs) {
                if (currentScene) {
                    currentScene.advanceNpcs(receivedAt);
                } else {
                    const players = new Map(visiblePlayers.map(player => [player.id, player]));
                    npcEcs.updateClient(currentPosition, players, receivedAt);
                }
            }
            for (const entry of message.npcs ?? []) osrsClient.npcTypes.set(entry.baseType, entry);
            for (const [id, type] of Object.entries(message.npcBaseTypes ?? {})) osrsClient.npcTypes.set(Number(id), type);
            for (const packet of message.serverPackets ?? []) osrsClient.applyServerPacket(packet, receivedAt, message.tick);
            if (message.players) currentScene?.updatePlayers(visiblePlayers, receivedAt);
            if (message.position || (!currentScene && !pendingScene && currentPosition)) {
                void showPosition(currentPosition, receivedAt);
            }
            if (message.npcs) {
                const actors = new Map();
                for (const npc of npcEcs.visibleNpcs(message.npcs, receivedAt)) {
                    npc.modelType = npc.type;
                    npc.type = npc.assetType ?? npc.type;
                    actors.set(npc.id, npc);
                }
                visibleNpcs = actors;
                currentScene?.updateNpcs(visibleNpcs, receivedAt);
            }
            if (message.sceneryVars) {
                sceneryVars = message.sceneryVars;
                osrsClient.setSceneryVars(sceneryVars);
                currentScene?.updateScenery(sceneryVars);
            }
            if (message.groundItems) osrsClient.updateGroundItems(message.groundItems);
            notifyTick(message.tick, receivedAt);
            break;
        }
    }
}

function closeSession(socket, failure) {
    if (connection !== socket) return;
    osrsClient.clientState.cameraTarget = osrsClient.clientState.helmHeading = undefined;
    osrsClient.soundEffectSystem?.clear();
    osrsClient.clearMinimapFloors();
    osrsClient.resetWidgetSession();
    osrsClient.clearLocUpdates();
    widgetsOverlay?.setVisible(false);
    renderer.worldImageMasked = false;
    welcomePending = worldReady = false;
    connection = undefined;
    const wasPlaying = osrsClient.stateMachine.getState() === GameState.LOGGED_IN;
    pendingScene?.abort();
    pendingScene = undefined;
    osrsClient.setRenderer(undefined);
    currentScene?.dispose();
    currentScene = undefined;
    renderer.clearSceneFrame();
    renderer.resetFollowFocal();
    currentPosition = undefined;
    visiblePlayers = [];
    osrsClient.visiblePlayers.clear();
    osrsClient.chatContacts = undefined;
    visibleNpcs = new Map();
    sceneryVars = {};
    walking = false;
    enteringScene = undefined;
    session.hidden = true;
    osrsClient.stateMachine.transition(GameState.LOGIN_SCREEN);
    if (returnToTitle) login.show("title");
    else login.show(wasPlaying ? "title" : "form", failure || sceneFailure || "Disconnected from Python_RS.");
}
