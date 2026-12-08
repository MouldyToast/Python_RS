// Inventory operations use the TSPS Choose Option colours and row spacing.
import { getWidgetTargetLabel } from "../menu/utils.js";
import { drawWrappedTextGL, measureParagraphWidth } from "../components/TextRenderer.js";

const ROW_HEIGHT = 15;
const HEADER_HEIGHT = 19;

export function openWidgetMenu(canvas, widget, entries, font, x, y) {
    const target = getWidgetTargetLabel(widget);
    const labels = ["Choose Option", ...entries.map(entry => `${entry.option} ${entry.target ?? target}`)];
    const width = Math.min(canvas.clientWidth,
        8 + Math.max(...labels.map(label => font ? measureParagraphWidth(label, font, Infinity) : label.length * 7)));
    const height = HEADER_HEIGHT + (entries.length + 1) * ROW_HEIGHT + 2;
    return {
        widget, entries, target, width, height, hovered: -1,
        x: Math.max(0, Math.min(canvas.clientWidth - width, Math.round(x - width / 2))),
        y: Math.max(0, Math.min(canvas.clientHeight - height, Math.round(y))),
    };
}

export function widgetMenuRow(menu, x, y) {
    if (x < menu.x || x >= menu.x + menu.width || y < menu.y + HEADER_HEIGHT ||
        y >= menu.y + menu.height - 2) return -1;
    return Math.floor((y - menu.y - HEADER_HEIGHT) / ROW_HEIGHT);
}

export function drawWidgetMenu(renderer, textures, menu) {
    const {x, y, width, height} = menu;
    const rect = (dx, dy, w, h, color) => renderer.drawQuad(null, x + dx, y + dy, w, h, color, 1);
    const write = (text, row, color) => {
        const font = textures.getFont(496);
        if (font) drawWrappedTextGL(renderer, font, {
            text, textColor: color, yTextAlignment: 1, textShadowed: row >= 0,
        }, x + 3, y + (row < 0 ? 1 : HEADER_HEIGHT + ROW_HEIGHT * row), width - 6, ROW_HEIGHT);
    };
    rect(0, 0, width, height, 0x5d5447);
    rect(1, 1, width - 2, 16, 0);
    rect(1, 18, width - 2, 1, 0);
    rect(1, 19, 1, height - 20, 0);
    rect(width - 2, 19, 1, height - 20, 0);
    rect(1, height - 2, width - 2, 1, 0);
    write("Choose Option", -1, 0x5d5447);
    menu.entries.forEach(({option, target = menu.target}, row) => {
        write(`${option} <col=ff9040>${target}</col>`, row, row === menu.hovered ? 0xffff00 : 0xffffff);
    });
    write("Cancel", menu.entries.length, menu.hovered === menu.entries.length ? 0xffff00 : 0xffffff);
}
