import { OsrsClient } from "./game/OsrsClient.js";
import { hasLoginMapSquare, loadClientManifest, loadScene, prepareSceneClient } from "./scene.js";

import { createLoginRenderer } from "./game/login/LoginRenderer.js";
import { saveRememberedUsername } from "./game/login/LoginState.js";
import { sendLogin } from "./network/serverConnection/login.js";

const session = document.querySelector("#session");
const character = document.querySelector("#character");
const position = document.querySelector("#position");
const ticks = document.querySelector("#ticks");
const canvas = document.querySelector("#map");
const sceneStatus = document.querySelector("#scene-status");
const itemPanels = document.querySelector("#items");
const groundItems = document.querySelector("#ground-items");
const backpack = document.querySelector("#backpack");
const itemNotice = document.querySelector("#item-notice");
const listKeys = new WeakMap();

function renderItems(list, entries, onGround) {
    const key = JSON.stringify(entries);
    if (listKeys.get(list) === key) return;
    listKeys.set(list, key);
    const rows = entries.map(item => {
        const row = document.createElement("li");
        const name = `${item.name}${item.count > 1 ? ` × ${item.count}` : ""}`;
        const label = document.createElement("span");
        label.textContent = onGround ? `${name} · ${item.x}, ${item.z}` : `${item.slot}. ${name}`;
        row.append(label);
        if (onGround && item.take) {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = "Take";
            button.setAttribute("aria-label", `Take ${item.name} at ${item.x}, ${item.z}`);
            button.addEventListener("click", () => {
                if (connection?.readyState !== WebSocket.OPEN) return;
                itemNotice.textContent = "";
                connection.send(JSON.stringify({ type: "take", uid: item.uid }));
            });
            row.append(button);
        }
        return row;
    });
    if (!rows.length) {
        const empty = document.createElement("li");
        empty.textContent = onGround ? "No ground items in view." : "Your backpack is empty.";
        rows.push(empty);
    }
    list.replaceChildren(...rows);
}

let connection;
let returnToTitle = false;
let pendingScene;
let startupAssets;
let currentScene;
let sceneKey;
let currentPosition;
let visiblePlayers = [];
let visibleNpcs = new Map();
let osrsClient = new OsrsClient();
let sceneryVars = {};
let walking = false;
let enteringScene;
let sceneFailure;

function returnToStart() {
    returnToTitle = true;
    connection?.close();
}

const manifestRequest = loadClientManifest();
const login = createLoginRenderer(document.querySelector("#login"), {
    onSubmit: startLogin,
    onCancel: returnToStart,
});

const loadingProgress = document.querySelector("#client-loading progress");
const loadingStatus = document.querySelector("#client-loading-status");
const clientLoading = document.querySelector("#client-loading");

async function prepareClient() {
    try {
        await osrsClient.runPhasedLoading(await manifestRequest, login);
        startupAssets = await prepareSceneClient(canvas, (step, message) => {
            loadingProgress.value = step;
            loadingStatus.textContent = message;
        }, osrsClient, manifestRequest);
        loadingProgress.value = 3;
        login.show("title");
    } catch (error) {
        loadingStatus.textContent = error.message;
        loadingProgress.hidden = true;
        clientLoading.classList.add("client-loading-failed");
    }
}

void prepareClient();

async function enterWhenReady() {
    const scene = currentScene;
    const socket = connection;
    if (!session.hidden || !scene || enteringScene === scene) return;
    enteringScene = scene;
    const ready = await scene.waitForInitialWorld();
    if (connection !== socket || currentScene !== scene || socket.readyState !== WebSocket.OPEN) return;
    if (!ready) {
        sceneFailure = "Could not prepare the starting terrain.";
        socket.close();
        return;
    }
    login.hide();
    session.hidden = false;
    character.focus();
}

function positionKey({ x, z, level }) {
    return `${x >> 6},${z >> 6},${level}`;
}

async function showPosition(next, receivedAt = performance.now()) {
    currentPosition = next;
    position.textContent = `${next.x}, ${next.z} · Plane ${next.level}`;
    const key = positionKey(next);
    if (currentScene?.covers(next) || key === sceneKey) {
        currentScene?.update(next, receivedAt);
        return;
    }

    pendingScene?.abort();
    osrsClient.setRenderer(undefined);
    currentScene?.dispose();
    currentScene = undefined;
    sceneKey = key;
    const controller = new AbortController();
    pendingScene = controller;
    canvas.hidden = false;
    sceneStatus.textContent = "Loading terrain…";
    try {
        const loaded = await loadScene(canvas, next, controller.signal, sceneryVars, osrsClient.npcEcs, osrsClient.clientState);
        if (controller.signal.aborted) {
            loaded.dispose();
            return;
        }
        currentScene = loaded;
        osrsClient.setRenderer(loaded);
        loaded.update(currentPosition);
        loaded.updatePlayers(visiblePlayers);
        loaded.updateNpcs(visibleNpcs);
        loaded.updateScenery(sceneryVars);
        void enterWhenReady();
        sceneStatus.textContent = walking ? "Click the ground to walk." : "Terrain and static models from cache 2777.";
    } catch (error) {
        if (controller.signal.aborted) return;
        canvas.hidden = true;
        sceneStatus.textContent = error.message;
        if (session.hidden) {
            sceneFailure = `Could not prepare the starting world. ${error.message}`;
            connection?.close();
        }
    }
}

canvas.addEventListener("click", (event) => {
    if (session.hidden || !walking || connection?.readyState !== WebSocket.OPEN) return;
    const tile = currentScene?.tileAt(event.clientX, event.clientY);
    if (tile) connection.send(JSON.stringify({ type: "walk", ...tile, ctrl: event.ctrlKey }));
});

function startLogin(credentials, remember) {
    if (connection) return;
    returnToTitle = false;
    sceneFailure = "";
    const socket = sendLogin(credentials, {
        hasSequenceArchive: !!startupAssets?.seqTypeLoader,
        hasNpcArchive: !!startupAssets?.hasNpcModel,
        hasNpcMovementArchive: !!(startupAssets?.npcTypeLoader && startupAssets?.seqTypeLoader),
        onMessage: message => handleGameMessage(message, remember),
        onStatus: login.setStatus,
        onClose: failure => closeSession(socket, failure),
    });
    connection = socket;
    login.show("connecting", "Connecting to server…");
}

function stampForcedMovement(position, receivedAt) {
    if (position.forcedMovement) position.forcedMovement.receivedAt = receivedAt;
    return position;
}

function handleGameMessage(message, remember) {
    switch (message.type) {
        case "login_ok":
            osrsClient = new OsrsClient();
            osrsClient.npcEcs.hasNpcModel = startupAssets?.hasNpcModel;
            osrsClient.npcEcs.npcTypeLoader = startupAssets?.npcTypeLoader;
            saveRememberedUsername(message.username, remember);
            character.textContent = message.username;
            walking = message.walking === true;
            sceneryVars = message.sceneryVars ?? {};
            itemPanels.hidden = !walking;
            itemNotice.textContent = "";
            renderItems(groundItems, [], true);
            renderItems(backpack, [], false);
            ticks.textContent = "0";
            login.setStatus("Entering the world…");
            currentPosition = message.position;
            if (hasLoginMapSquare(currentPosition)) void showPosition(currentPosition);
            break;
        case "tick": {
            const receivedAt = performance.now();
            ticks.textContent = message.tick;
            if (message.position) currentPosition = stampForcedMovement(message.position, receivedAt);
            if (message.players) {
                visiblePlayers = message.players.map(player => stampForcedMovement(player, receivedAt));
                currentScene?.updatePlayers(visiblePlayers, receivedAt);
            }
            const npcEcs = osrsClient.npcEcs;
            npcEcs.seqTypeLoader = startupAssets?.seqTypeLoader ?? currentScene?.seqTypeLoader;
            for (const [id, definition] of Object.entries(message.npcSequences ?? {})) {
                npcEcs.seqTypes.set(Number(id), definition);
            }
            for (const [type, set] of Object.entries(message.npcMovementSets ?? {})) {
                npcEcs.setMovementSet(type, set);
            }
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
                currentScene?.updateScenery(sceneryVars);
            }
            if (message.groundItems) renderItems(groundItems, message.groundItems, true);
            if (message.inventory) renderItems(backpack, message.inventory, false);
            break;
        }
        case "item_notice":
            itemNotice.textContent = message.message;
            break;
    }
}

function closeSession(socket, failure) {
    if (connection !== socket) return;
    connection = undefined;
    const wasPlaying = !session.hidden;
    pendingScene?.abort();
    osrsClient.setRenderer(undefined);
    currentScene?.dispose();
    currentScene = undefined;
    currentPosition = undefined;
    visiblePlayers = [];
    visibleNpcs = new Map();
    sceneryVars = {};
    sceneKey = undefined;
    walking = false;
    enteringScene = undefined;
    session.hidden = true;
    if (returnToTitle) login.show("title");
    else login.show(wasPlaying ? "title" : "form", failure || sceneFailure || "Disconnected from Python_RS.");
}

document.querySelector("#disconnect").addEventListener("click", returnToStart);
