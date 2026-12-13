import { widgetPoint } from "../ui/UiScale.js";
import { afkLogoutMinutes } from "./settings/allSettingsClient.js";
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

/** The wheel delta browsers report for one notch. */
export const WHEEL_NOTCH_DELTA = 100;

/** Wheel events further apart than this, or turning the other way, start a new gesture. */
export const WHEEL_GESTURE_GAP_MS = 200;

/**
 * Turns browser wheel events into whole notches, the unit the native client scrolls in.
 *
 * A mouse wheel reports about 100 per notch on Windows and a few pixels per notch on macOS; a
 * trackpad reports a stream of small pixel deltas, many per frame. Counting every frame that
 * had any movement as a notch made a trackpad scroll a list several rows per frame.
 *
 * A wheel's clicks are told from a pixel stream per event (see discreteWheelNotches) and count
 * as they come, however small their delta and however fast the spin. For a pixel stream the
 * travel of one gesture is added up: its first event is a notch at once, and each further 100
 * of travel is another.
 */
export class WheelNotchCounter {
    travel = 0;
    emitted = 0;
    lastEventMs = Number.NEGATIVE_INFINITY;

    /** The whole notches (signed) a wheel event adds. */
    addEvent(event, timeMs) {
        const clicks = discreteWheelNotches(event);
        if (clicks === undefined) return this.add(event.deltaY, timeMs);
        this.reset();
        return clicks;
    }

    /** The whole notches (signed) this much pixel travel adds. */
    add(deltaY, timeMs) {
        if (!deltaY || !Number.isFinite(deltaY)) return 0;
        const sign = Math.sign(deltaY);
        if (timeMs - this.lastEventMs > WHEEL_GESTURE_GAP_MS || sign !== Math.sign(this.travel)) {
            this.travel = 0;
            this.emitted = 0;
        }
        this.lastEventMs = timeMs;
        this.travel += deltaY;
        // Half a unit of slack: wheels report 100.0002 and the like.
        const due = Math.max(1, Math.ceil((Math.abs(this.travel) - 0.5) / WHEEL_NOTCH_DELTA));
        const notches = due - this.emitted;
        this.emitted = due;
        return notches === 0 ? 0 : notches * sign;
    }

    reset() {
        this.travel = 0;
        this.emitted = 0;
        this.lastEventMs = Number.NEGATIVE_INFINITY;
    }
}

/** The lines a wheel click scrolls by default where the browser reports lines (Firefox). */
const LINES_PER_WHEEL_CLICK = 3;
const LEGACY_WHEEL_CLICK = 120;

/**
 * The clicks (signed, down positive) of an event that comes from a wheel with detents, or
 * undefined for a pixel stream (a trackpad or a free-spinning wheel).
 *
 * - Lines or pages: a wheel; three lines a click, a page one.
 * - Pixels with a legacy delta that is a whole number of 120s: Chrome and Safari send that for a
 *   wheel click whatever the pixel delta (about 100 on Windows, a few on macOS). A trackpad's
 *   legacy delta is three times its pixels, which is left to the pixel count even when it
 *   happens to land on 120.
 */
export function discreteWheelNotches(event) {
    const { deltaY } = event;
    if (!deltaY || !Number.isFinite(deltaY)) return undefined;
    const sign = Math.sign(deltaY);
    if (event.deltaMode === 1) return sign * Math.max(1, Math.round(Math.abs(deltaY) / LINES_PER_WHEEL_CLICK));
    if (event.deltaMode === 2) return sign * Math.max(1, Math.round(Math.abs(deltaY)));
    const legacy = Math.abs(event.wheelDeltaY ?? 0);
    if (legacy === 0 || legacy % LEGACY_WHEEL_CLICK !== 0 || legacy === Math.abs(deltaY) * 3) return undefined;
    return sign * (legacy / LEGACY_WHEEL_CLICK);
}

// World input comes from the scene canvas. The widget overlay owns pointer hits above it.
export class InputManager {
    wheelNotchCounter = new WheelNotchCounter();
    idleLogoutMs = 300_000;
    lastInputTimeMs = performance.now();
    idleLogoutAtMs = -1;
    shiftDown = false;

    isShiftDown() {
        return this.shiftDown;
    }

    setShiftHeld(down) {
        if (this.shiftDown === down) return;
        this.shiftDown = down;
        this.onShiftChanged?.();
    }

    setIdleLogoutMinutes(minutes) {
        this.idleLogoutMs = afkLogoutMinutes(minutes) * 60_000;
    }

    resetIdleLogout() {
        this.lastInputTimeMs = performance.now();
        this.idleLogoutAtMs = -1;
    }

    pollIdleLogout(now) {
        if (!this.isWorldAvailable() || now - this.lastInputTimeMs < this.idleLogoutMs ||
            this.idleLogoutAtMs >= this.lastInputTimeMs) return;
        this.idleLogoutAtMs = now;
        this.onIdleLogout?.();
    }

    constructor(canvas, client, getSocket, isWorldAvailable, closeMenu, requestFrame) {
        this.isWorldAvailable = isWorldAvailable;
        this.onIdleLogout = () => client.requestLogout?.();
        const stage = canvas.parentElement ?? canvas;
        const recordInput = () => { this.lastInputTimeMs = performance.now(); };
        for (const event of ["pointerdown", "pointermove", "wheel"]) {
            stage.addEventListener(event, recordInput, {passive: true, capture: true});
        }
        // TSPS suppresses the native menu on its single canvas, which also receives
        // widget and title input. Python_RS layers those surfaces inside the viewport.
        const viewport = stage.closest?.(".game-viewport") ?? stage;
        viewport.addEventListener("contextmenu", this.onContextMenu, {capture: true});
        const keyboard = canvas.ownerDocument?.defaultView ?? viewport;
        const shiftKey = event => event.keyCode === 16 || event.key === "Shift";
        // Observe modifiers before chat, widget shortcuts or plugins can consume keyboard input.
        keyboard.addEventListener("keydown", event => {
            if (isWorldAvailable?.()) this.setShiftHeld(event.shiftKey === true || shiftKey(event));
        }, true);
        keyboard.addEventListener("keyup", event => {
            if (shiftKey(event)) this.setShiftHeld(false);
        }, true);
        keyboard.addEventListener("blur", () => this.setShiftHeld(false));
        viewport.addEventListener("focusout", event => {
            if (!viewport.contains?.(event.relatedTarget)) this.setShiftHeld(false);
        });
        const syncPointerShift = event => {
            if (isWorldAvailable?.() && event.pointerType !== "touch" && typeof event.shiftKey === "boolean") {
                this.setShiftHeld(event.shiftKey);
            }
        };
        for (const type of ["pointermove", "pointerover", "pointerdown", "pointerup", "wheel", "click", "contextmenu"]) {
            stage.addEventListener(type, syncPointerShift, {capture: true});
        }
        const setPointer = event => {
            if (!client || !isWorldAvailable?.() || event.pointerType === "touch") return;
            const {clientX, clientY} = event;
            const world = event.target === canvas;
            const previous = this.pointer;
            if (previous?.clientX === clientX && previous.clientY === clientY &&
                previous.world === world) return;
            this.pointer = {clientX, clientY, world};
            const viewport = client.getWidgetViewport?.();
            const [x, y] = widgetPoint(canvas, event, viewport?.cssScale);
            client.widgetPointer = {x, y};
            requestFrame();
        };
        stage.addEventListener("pointermove", setPointer);
        stage.addEventListener("pointerover", setPointer);
        stage.addEventListener("pointerleave", () => {
            this.pointer = undefined;
            if (client) client.widgetPointer = undefined;
            requestFrame();
        });
        this.getWorldPointer = () => {
            if (!isWorldAvailable?.() || !client?.widgetPointer || !this.pointer?.world) return;
            return this.pointer;
        };
        const capture = (event, picked) => {
            const socket = getSocket();
            if (!isWorldAvailable() || socket?.readyState !== WebSocket.OPEN) return;
            this.clearInteraction();
            if (closeMenu() && !picked) return;
            const {clientX, clientY, ctrlKey, shiftKey} = event;
            this.interaction = {clientX, clientY, ctrlKey, shiftKey, client, socket, picked,
                selectedItem: client.clientState.selectedItem, selectedSpell: client.clientState.selectedSpell};
            requestFrame();
        };
        canvas.addEventListener("click", event => capture(event, false));
        canvas.addEventListener("contextmenu", event => capture(event, true));
    }

    onContextMenu = event => {
        event.preventDefault();
    };

    keyDown(event) {
        if (event.isComposing || event.defaultPrevented ||
            (event.repeat && [16, 17, 18].includes(event.keyCode))) return [];
        this.lastInputTimeMs = performance.now();
        const key = toOsrsKeyCode(event.keyCode);
        const char = !event.ctrlKey && !event.altKey && !event.metaKey && event.key.length === 1
            ? event.key.charCodeAt(0) : 0;
        const events = [];
        if (key !== -1 && (key === 83 || char < 32)) events.push({keyTyped: key, keyPressed: 0, ctrlKey: event.ctrlKey});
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
