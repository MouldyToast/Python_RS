import { loadScene } from "./scene.js";

const form = document.querySelector("#login-form");
const titleActions = document.querySelector("#title-actions");
const play = document.querySelector("#play");
const progress = document.querySelector("#login-progress");
const cancel = document.querySelector("#login-cancel");
const usernameStorageKey = "python-rs:login-username";
const login = document.querySelector("#login");
const session = document.querySelector("#session");
const status = document.querySelector("#status");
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

try {
    const remembered = localStorage.getItem(usernameStorageKey);
    if (remembered) {
        form.elements.username.value = remembered;
        form.elements.remember.checked = true;
    }
} catch {
    // Sign-in still works when browser storage is unavailable.
}

function showLoginView(view, message = "") {
    titleActions.hidden = view !== "title";
    form.hidden = view !== "form";
    progress.hidden = view !== "progress";
    status.textContent = message;
    if (view === "title") play.focus();
    if (view === "form") {
        const field = form.elements.username.value ? form.elements.password : form.elements.username;
        field.focus();
    }
    if (view === "progress") cancel.focus();
}

play.addEventListener("click", () => showLoginView("form"));
document.querySelector("#login-back").addEventListener("click", () => {
    form.elements.password.value = "";
    showLoginView("title");
});
cancel.addEventListener("click", () => {
    returnToTitle = true;
    connection?.close();
});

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
let visibleNpcs = [];
let sceneryVars = {};
let walking = false;
let hasInitialNpcs = false;
let enteringScene;

async function enterWhenReady() {
    const scene = currentScene;
    const socket = connection;
    if (!session.hidden || !hasInitialNpcs || !scene || enteringScene === scene) return;
    enteringScene = scene;
    const ready = await scene.waitForInitialWorld();
    if (connection !== socket || currentScene !== scene || socket.readyState !== WebSocket.OPEN) return;
    if (!ready) {
        status.textContent = "Could not prepare the starting terrain.";
        socket.close();
        return;
    }
    login.hidden = true;
    session.hidden = false;
    status.textContent = "Connected to Python_RS.";
    character.focus();
}

function positionKey({ x, z, level }) {
    return `${x >> 6},${z >> 6},${level}`;
}

async function showPosition(next, receivedAt = performance.now()) {
    const previous = currentPosition;
    currentPosition = next;
    position.textContent = `${next.x}, ${next.z} · Plane ${next.level}`;
    const key = positionKey(next);
    if (currentScene?.covers(next) || key === sceneKey) {
        if (previous?.x !== next.x || previous?.z !== next.z) currentScene?.update(next, receivedAt);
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
            status.textContent = `Could not prepare the starting world. ${error.message}`;
            connection?.close();
        }
    }
}

canvas.addEventListener("click", (event) => {
    if (session.hidden || !walking || connection?.readyState !== WebSocket.OPEN) return;
    const tile = currentScene?.tileAt(event.clientX, event.clientY);
    if (tile) connection.send(JSON.stringify({ type: "walk", ...tile, ctrl: event.ctrlKey }));
});

form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (connection) return;

    const username = form.elements.username.value.trim();
    if (!username) {
        status.textContent = "Enter a username.";
        form.elements.username.focus();
        return;
    }
    let password = form.elements.password.value;
    form.elements.password.value = "";
    const remember = form.elements.remember.checked;
    returnToTitle = false;
    let failure = "";
    const endpoint = new URL("/game", window.location.href);
    endpoint.protocol = endpoint.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(endpoint);
    connection = socket;
    showLoginView("progress", "Connecting to Python_RS…");

    socket.addEventListener("message", (event) => {
        if (connection !== socket || socket.readyState !== WebSocket.OPEN) return;
        const message = JSON.parse(event.data);
        switch (message.type) {
            case "welcome":
                if (message.protocol !== 1 || message.revision !== 243) {
                    failure = "This server uses a different browser protocol or game revision.";
                    socket.close();
                    return;
                }
                socket.send(JSON.stringify({
                    type: "login",
                    username,
                    password,
                }));
                password = "";
                status.textContent = "Signing in…";
                break;
            case "login_ok":
                try {
                    if (remember) localStorage.setItem(usernameStorageKey, message.username);
                    else localStorage.removeItem(usernameStorageKey);
                } catch {
                    // The session can open without browser storage.
                }
                character.textContent = message.username;
                walking = message.walking === true;
                sceneryVars = message.sceneryVars ?? {};
                itemPanels.hidden = !walking;
                itemNotice.textContent = "";
                renderItems(groundItems, [], true);
                renderItems(backpack, [], false);
                ticks.textContent = "0";
                hasInitialNpcs = !walking;
                status.textContent = "Loading the starting world and NPCs…";
                void showPosition(message.position);
                break;
            case "tick": {
                const receivedAt = performance.now();
                ticks.textContent = message.tick;
                if (message.position) void showPosition(message.position, receivedAt);
                if (message.players) {
                    visiblePlayers = message.players;
                    currentScene?.updatePlayers(visiblePlayers, receivedAt);
                }
                if (message.npcs) {
                    visibleNpcs = message.npcs;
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
            case "login_error":
                failure = message.message;
                socket.close();
                break;
        }
    });

    socket.addEventListener("error", () => {
        failure = "Could not connect to Python_RS.";
    });

    socket.addEventListener("close", () => {
        if (connection !== socket) return;
        connection = undefined;
        password = "";
        const wasPlaying = !session.hidden;
        const sceneFailure = status.textContent.startsWith("Could not prepare") ? status.textContent : "";
        pendingScene?.abort();
        currentScene?.dispose();
        currentScene = undefined;
        currentPosition = undefined;
        visiblePlayers = [];
        visibleNpcs = [];
        sceneryVars = {};
        sceneKey = undefined;
        walking = false;
        hasInitialNpcs = false;
        enteringScene = undefined;
        session.hidden = true;
        login.hidden = false;
        if (returnToTitle) showLoginView("title");
        else showLoginView(wasPlaying ? "title" : "form",
            failure || sceneFailure || "Disconnected from Python_RS.");
    });
});

document.querySelector("#disconnect").addEventListener("click", () => {
    returnToTitle = true;
    connection?.close();
});
