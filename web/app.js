import { moveNpc, updateNpcClient } from "./game/movement/NpcClientTick.js";
import { NpcEcs } from "./game/ecs/NpcEcs.js";
import { NpcUpdateDecoder } from "./game/sync/NpcUpdateDecoder.js";
import { loadScene, prepareSceneClient } from "./scene.js";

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
let currentScene;
let sceneKey;
let currentPosition;
let visiblePlayers = [];
let visibleNpcs = new Map();
const npcDecoder = new NpcUpdateDecoder();
let npcEcs = new NpcEcs();
let sceneryVars = {};
let walking = false;
let hasInitialNpcs = false;
let enteringScene;
let sceneFailure;

function returnToStart() {
    returnToTitle = true;
    connection?.close();
}

const login = createLoginRenderer(document.querySelector("#login"), {
    onSubmit: startLogin,
    onCancel: returnToStart,
});

const loadingProgress = document.querySelector("#client-loading progress");
const loadingStatus = document.querySelector("#client-loading-status");
const clientLoading = document.querySelector("#client-loading");

async function prepareClient() {
    try {
        await login.ready;
        await prepareSceneClient(canvas, (step, message) => {
            loadingProgress.value = step;
            loadingStatus.textContent = message;
        });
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
    if (!session.hidden || !hasInitialNpcs || !scene || enteringScene === scene) return;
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
    currentScene?.dispose();
    currentScene = undefined;
    sceneKey = key;
    const controller = new AbortController();
    pendingScene = controller;
    canvas.hidden = false;
    sceneStatus.textContent = "Loading terrain…";
    try {
        const loaded = await loadScene(canvas, next, controller.signal, sceneryVars);
        if (controller.signal.aborted) {
            loaded.dispose();
            return;
        }
        currentScene = loaded;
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
            npcDecoder.reset();
            npcEcs = new NpcEcs();
            saveRememberedUsername(message.username, remember);
            character.textContent = message.username;
            walking = message.walking === true;
            sceneryVars = message.sceneryVars ?? {};
            itemPanels.hidden = !walking;
            itemNotice.textContent = "";
            renderItems(groundItems, [], true);
            renderItems(backpack, [], false);
            ticks.textContent = "0";
            hasInitialNpcs = !walking;
            login.setStatus("Entering the world…");
            void showPosition(message.position);
            break;
        case "tick": {
            const receivedAt = performance.now();
            ticks.textContent = message.tick;
            if (message.position) void showPosition(stampForcedMovement(message.position, receivedAt), receivedAt);
            if (message.players) {
                visiblePlayers = message.players.map(player => stampForcedMovement(player, receivedAt));
                currentScene?.updatePlayers(visiblePlayers, receivedAt);
            }
            for (const [id, definition] of Object.entries(message.npcSequences ?? {})) {
                npcEcs.seqTypes.set(Number(id), definition);
            }
            for (const [type, set] of Object.entries(message.npcMovementSets ?? {})) {
                npcEcs.movementSets.set(type, new Map(Object.entries(set)));
            }
            for (const packet of message.npcPackets ?? []) {
                const bytes = Uint8Array.from(atob(packet.bytes), ch => ch.charCodeAt(0));
                npcEcs.applyNpcInfoFrame(npcDecoder.decode(bytes, packet), receivedAt, message.tick);
            }
            if (message.npcs) {
                if (currentScene) {
                    currentScene.advanceNpcs(receivedAt);
                } else {
                    const players = new Map(visiblePlayers.map(player => [player.id, player]));
                    for (const npc of visibleNpcs.values()) {
                        updateNpcClient(npc, currentPosition, players, visibleNpcs, receivedAt);
                    }
                }
                const actors = new Map();
                for (const snapshot of npcEcs.visibleNpcs(message.npcs, receivedAt)) {
                    const npc = { ...snapshot, modelType: snapshot.type, type: snapshot.assetType ?? snapshot.type };
                    if (npc.action?.seqId >= 0 && !npc.seqType) {
                        npc.seqType = currentScene?.seqTypeLoader.load(npc.action.seqId);
                    }
                    actors.set(npc.id, moveNpc(visibleNpcs.get(npc.id), npc, receivedAt));
                }
                visibleNpcs = actors;
                hasInitialNpcs = true;
                currentScene?.updateNpcs(visibleNpcs, receivedAt);
                void enterWhenReady();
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
    currentScene?.dispose();
    currentScene = undefined;
    currentPosition = undefined;
    visiblePlayers = [];
    visibleNpcs = new Map();
    sceneryVars = {};
    sceneKey = undefined;
    walking = false;
    hasInitialNpcs = false;
    enteringScene = undefined;
    session.hidden = true;
    if (returnToTitle) login.show("title");
    else login.show(wasPlaying ? "title" : "form", failure || sceneFailure || "Disconnected from Python_RS.");
}

document.querySelector("#disconnect").addEventListener("click", returnToStart);
