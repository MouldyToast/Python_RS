// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
const colours = ["yellow", "red", "green", "cyan", "purple", "white", "flash1", "flash2", "flash3",
    "glow1", "glow2", "glow3", "rainbow"];
const effects = ["wave", "wave2", "shake", "scroll", "slide"];

export function parseOutgoingPublicChat(raw) {
    let text = raw;
    let colorId = 0;
    let pattern;
    const lower = text.toLowerCase();
    const colour = colours.findIndex(prefix => lower.startsWith(prefix + ":"));
    if (colour !== -1) {
        colorId = colour;
        text = text.slice(colours[colour].length + 1);
    } else {
        const match = /^pattern([0-9a-z]{1,8}):/.exec(lower);
        if (match) {
            pattern = Array.from(match[1], digit => parseInt(digit, 36));
            colorId = pattern.length + 12;
            text = text.slice(match[0].length);
        }
    }
    const effect = effects.findIndex(prefix => text.toLowerCase().startsWith(prefix + ":"));
    if (effect !== -1) text = text.slice(effects[effect].length + 1);
    return {text: text.trim(), colorId, effectId: effect + 1, pattern};
}

export function sanitizeChatText(input) {
    return input.replace(/[^\x20-\x7e\xa0-\xff]/g, "").trim();
}
