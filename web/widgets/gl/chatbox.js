import { countTextLines, drawWrappedTextGL } from "../components/TextRenderer.js";

export const CHATBOX_GROUP_ID = 162;
export const CHATBOX_PANE = (161 << 16) | 96;
const CHAT_SCROLLAREA = (CHATBOX_GROUP_ID << 16) | 59;
const CHAT_LINE = (CHATBOX_GROUP_ID << 16) | 60;

// The native rebuildchatbox script stack is not loaded yet. Use the cache's
// scrollarea and line metrics for server game messages until it is available.
export function drawGameMessages(renderer, manager, textures, history, clip) {
    const messages = history.getMessagesOfType(0);
    if (!messages.length) return;
    const pane = manager.getWidgetByUid(CHATBOX_PANE);
    const area = manager.getWidgetByUid(CHAT_SCROLLAREA);
    const line = manager.getWidgetByUid(CHAT_LINE);
    if (!pane || !area || !line || manager.isEffectivelyHidden(area.uid)) return;
    const font = textures.getFont(line.fontId);
    if (!font) return;

    const {x: parentX, y: parentY} = manager.getWidgetOffset(area);
    const {x: mountX, y: mountY} = manager.getWidgetOffset(pane);
    const x = mountX + pane.x + parentX + area.x;
    const y = mountY + pane.y + parentY + area.y;
    const bounds = {x0: Math.max(x, clip.x0), y0: Math.max(y, clip.y0),
        x1: Math.min(x + area.width, clip.x1), y1: Math.min(y + area.height, clip.y1)};
    if (bounds.x1 <= bounds.x0 || bounds.y1 <= bounds.y0) return;
    const width = area.width - line.rawWidth - line.rawX;
    if (width <= 0) return;
    renderer.clip(bounds);
    let bottom = y + area.height;
    for (let i = messages.length - 1; i >= 0 && bottom > bounds.y0; i--) {
        const {text, sender} = messages[i];
        const label = sender ? `${sender}: ${text}` : text;
        const height = Math.max(1, countTextLines(label, font, width)) * line.rawHeight;
        bottom -= height;
        drawWrappedTextGL(renderer, font, {...line, text: label, textColor: 0xffffff,
            textShadowed: true, lineHeight: line.rawHeight}, x + line.rawX, bottom, width, height);
    }
    renderer.clip(clip);
}
