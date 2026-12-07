// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export const SHIFT_DOWN_MASK = 64;
export const CTRL_DOWN_MASK = 128;
export const META_DOWN_MASK = 256;
export const ALT_DOWN_MASK = 512;
const MODIFIER_KEYS = {
    16: SHIFT_DOWN_MASK,
    17: CTRL_DOWN_MASK,
    18: ALT_DOWN_MASK,
    91: META_DOWN_MASK,
    93: META_DOWN_MASK,
    224: META_DOWN_MASK
};
export const VK_UNDEFINED = 0;
export class Keybind {
    keyCode;
    modifiers;
    static NOT_SET = new Keybind(VK_UNDEFINED, 0);
    static CTRL = new Keybind(VK_UNDEFINED, CTRL_DOWN_MASK);
    static ALT = new Keybind(VK_UNDEFINED, ALT_DOWN_MASK);
    static SHIFT = new Keybind(VK_UNDEFINED, SHIFT_DOWN_MASK);
    constructor(keyCode, modifiers) {
        this.keyCode = keyCode;
        this.modifiers = modifiers;
        const mask = MODIFIER_KEYS[keyCode];
        if (mask !== undefined) {
            this.keyCode = VK_UNDEFINED;
            this.modifiers = modifiers | mask;
        }
    }
    static parse(raw, fallback = Keybind.NOT_SET) {
        const match = /^(\d+):(\d+)$/.exec(String(raw ?? "").trim());
        return match ? new Keybind(Number(match[1]), Number(match[2])) : fallback;
    }
    static modifiersOf(event) {
        return (event.shiftKey ? SHIFT_DOWN_MASK : 0) | (event.ctrlKey ? CTRL_DOWN_MASK : 0) | (event.altKey ? ALT_DOWN_MASK : 0) | (event.metaKey ? META_DOWN_MASK : 0);
    }
    static fromEvent(event) {
        return new Keybind(event.keyCode, Keybind.modifiersOf(event));
    }
    toString() {
        return `${this.keyCode}:${this.modifiers}`;
    }
    equals(other) {
        return other.keyCode === this.keyCode && other.modifiers === this.modifiers;
    }
    matches(event) {
        if (this.equals(Keybind.NOT_SET)) return false;
        const pressed = Keybind.fromEvent(event);
        if (this.keyCode !== VK_UNDEFINED) return pressed.keyCode === this.keyCode && pressed.modifiers === this.modifiers;
        return pressed.keyCode === VK_UNDEFINED && pressed.modifiers === this.modifiers;
    }
    releasedBy(event) {
        if (this.equals(Keybind.NOT_SET)) return false;
        if (this.keyCode !== VK_UNDEFINED) return event.keyCode === this.keyCode;
        const mask = MODIFIER_KEYS[event.keyCode];
        return mask !== undefined && (this.modifiers & mask) !== 0;
    }
    describe() {
        if (this.equals(Keybind.NOT_SET)) return "Not set";
        const parts = [];
        if (this.modifiers & CTRL_DOWN_MASK) parts.push("Ctrl");
        if (this.modifiers & ALT_DOWN_MASK) parts.push("Alt");
        if (this.modifiers & SHIFT_DOWN_MASK) parts.push("Shift");
        if (this.modifiers & META_DOWN_MASK) parts.push("Meta");
        if (this.keyCode !== VK_UNDEFINED) {
            const code = this.keyCode;
            const name = code >= 48 && code <= 90 ? String.fromCharCode(code) : code >= 112 && code <= 123 ? `F${code - 111}` : `Key ${code}`;
            parts.push(name);
        }
        return parts.join("+");
    }
}
