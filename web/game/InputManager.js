// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
const OSRS_KEY_MAP = [
    -1, -1, -1, -1, -1, -1, -1, -1, 85, 80, 84, -1, 91, 84, -1, -1, // 0-15 (8=backspace->85, 9=tab->80, 10=enter->84, 13=enter->84)
    81, 82, 86, -1, -1, -1, -1, -1, -1, -1, -1, 13, -1, -1, -1, -1, // 16-31 (16=shift->81, 17=ctrl->82, 18=alt->86, 27=escape->13)
    83, 104, 105, 103, 102, 96, 98, 97, 99, -1, -1, -1, -1, -1, -1, -1, // 32-47 (32=space->83, 33=pgup->104, 34=pgdn->105, 35=end->103, 36=home->102, 37=left->96, 38=up->98, 39=right->97, 40=down->99)
    25, 16, 17, 18, 19, 20, 21, 22, 23, 24, -1, -1, -1, -1, -1, -1, // 48-63 (48-57 = digits 0-9 -> 25, 16-24)
    -1, 48, 68, 66, 50, 34, 51, 52, 53, 39, 54, 55, 56, 70, 69, 40, // 64-79 (65-90 = A-Z letters)
    41, 32, 35, 49, 36, 38, 67, 33, 65, 37, 64, -1, -1, -1, -1, -1, // 80-95
    228, 231, 227, 233, 224, 219, 225, 230, 226, 232, 89, 87, -1, 88, 229, 90, // 96-111 (numpad)
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, -1, -1, -1, 101, // 112-127 (F1-F12 -> 1-12, 127=delete->101)
];

/**
 * Convert DOM keyCode to OSRS internal key code.
 */
function toOsrsKeyCode(domKeyCode) {
    if (domKeyCode >= 0 && domKeyCode < OSRS_KEY_MAP.length) {
        return OSRS_KEY_MAP[domKeyCode];
    }
    return -1;
}

// World input comes from the scene canvas. The widget overlay owns pointer hits above it.
export class InputManager {
    constructor(canvas, client, getSocket, isWorldAvailable, closeMenu, requestFrame) {
        const capture = (event, picked) => {
            const socket = getSocket();
            if (!isWorldAvailable() || socket?.readyState !== WebSocket.OPEN) return;
            if (picked) event.preventDefault();
            this.clearInteraction();
            if (closeMenu() && !picked) return;
            const {clientX, clientY, ctrlKey} = event;
            this.interaction = {clientX, clientY, ctrlKey, client, socket, picked,
                selectedItem: client.clientState.selectedItem, selectedSpell: client.clientState.selectedSpell};
            requestFrame();
        };
        canvas.addEventListener("click", event => capture(event, false));
        canvas.addEventListener("contextmenu", event => capture(event, true));
    }

    keyDown(event) {
        if (event.isComposing || event.defaultPrevented ||
            (event.repeat && [16, 17, 18].includes(event.keyCode))) return [];
        const key = toOsrsKeyCode(event.keyCode);
        const char = !event.ctrlKey && !event.altKey && !event.metaKey && event.key.length === 1
            ? event.key.charCodeAt(0) : 0;
        const events = [];
        if (key !== -1 && (key === 83 || char < 32)) events.push({keyTyped: key, keyPressed: 0});
        if (char >= 32) events.push({keyTyped: -1, keyPressed: char});
        if (events.length) event.preventDefault();
        return events;
    }

    consumeInteraction() {
        if (this.consumed) return undefined;
        this.consumed = true;
        return this.interaction;
    }

    clearInteraction() {
        this.interaction = undefined;
        this.consumed = false;
    }
}
