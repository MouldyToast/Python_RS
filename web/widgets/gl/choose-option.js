// Widget menu placement and submenu hover follow TSPS Choose Option.
import { getWidgetTargetLabel } from "../menu/utils.js";
import { drawWrappedTextGL, measureParagraphWidth } from "../components/TextRenderer.js";

const ROW_HEIGHT = 15;
const HEADER_HEIGHT = 19;
const CLOSE_MARGIN = 10;
const SUBMENU_SWITCH_MOVING_MS = 40;
const SUBMENU_SWITCH_STATIONARY_MS = 160;

function entryText(entry, target) {
    const name = entry.target ?? target;
    const label = name?.startsWith("<col=") ? name : name && `<col=ff9040>${name}</col>`;
    return entry.option + (label ? ` ${label}` : "") +
        (entry.subEntries?.length ? " <gt>" : "");
}

function menuSize(canvas, header, entries, target, font, cancel) {
    const labels = [header, ...entries.map(entry => entryText(entry, target))];
    const width = Math.min(canvas.clientWidth, 8 + Math.max(...labels.map(label =>
        font ? measureParagraphWidth(label, font, Infinity) : label.replace(/<[^>]*>/g, ">").length * 7)));
    const rowCount = entries.length + Number(cancel);
    const visibleRows = Math.max(1, Math.floor((canvas.clientHeight - HEADER_HEIGHT - 2) / ROW_HEIGHT));
    return {
        width, height: HEADER_HEIGHT + Math.min(rowCount, visibleRows) * ROW_HEIGHT + 2,
        scroll: 0, scrollMax: Math.max(0, rowCount - visibleRows), hovered: -1,
    };
}

export function openWidgetMenu(canvas, widget, entries, font, x, y) {
    return {...openChooseOption(canvas, entries, font, x, y, getWidgetTargetLabel(widget), true), widget};
}

export function openChooseOption(canvas, entries, font, x, y, target = "", cancel = false) {
    const header = "Choose Option";
    const size = menuSize(canvas, header, entries, target, font, cancel);
    return {
        ...size, entries, target, header, cancel,
        x: Math.max(0, Math.min(canvas.clientWidth - size.width, Math.round(x - size.width / 2))),
        y: Math.max(0, Math.min(canvas.clientHeight - size.height, Math.round(y))),
    };
}

function openSubMenu(canvas, menu, row, font) {
    const parent = menu.entries[row];
    const entries = parent.subEntries;
    if (!entries?.length) return;
    const header = parent.target ?? menu.target;
    const size = menuSize(canvas, header, entries, "", font, false);
    const right = menu.x + menu.width;
    const top = menu.y + (row - menu.scroll) * ROW_HEIGHT;
    return {
        ...size, row, entries, header, target: "",
        x: right + size.width <= canvas.clientWidth ? right : Math.max(0, menu.x - size.width),
        y: Math.max(0, Math.min(top, canvas.clientHeight - size.height)),
    };
}

function contains(menu, x, y, margin = 0) {
    return menu && x >= menu.x - margin && x < menu.x + menu.width + margin &&
        y >= menu.y - margin && y < menu.y + menu.height + margin;
}

export function widgetMenuRow(menu, x, y) {
    if (!contains(menu, x, y) || y < menu.y + HEADER_HEIGHT || y >= menu.y + menu.height - 2) return -1;
    return menu.scroll + Math.floor((y - menu.y - HEADER_HEIGHT) / ROW_HEIGHT);
}

export function widgetMenuEntryAt(menu, x, y) {
    if (contains(menu.submenu, x, y)) return menu.submenu.entries[widgetMenuRow(menu.submenu, x, y)];
    return menu.entries[widgetMenuRow(menu, x, y)];
}

function isMovingTowardSubMenu(menu, x, y, previous) {
    if (!previous || !menu.submenu) return false;
    const sub = menu.submenu;
    const toRight = sub.x >= menu.x + menu.width;
    const edge = toRight ? sub.x : menu.x;
    if (toRight ? x <= previous.x : x >= previous.x) return false;
    const edgeY = previous.y + (y - previous.y) * (edge - previous.x) / (x - previous.x);
    return edgeY >= sub.y && edgeY <= sub.y + sub.height;
}

export function updateWidgetMenuHover(canvas, menu, font, x, y, now = performance.now()) {
    const previous = menu.pointer;
    menu.pointer = {x, y};
    if (contains(menu.submenu, x, y)) {
        menu.submenu.hovered = widgetMenuRow(menu.submenu, x, y);
        menu.pendingRow = undefined;
        return true;
    }
    if (!contains(menu, x, y, CLOSE_MARGIN) && !contains(menu.submenu, x, y, CLOSE_MARGIN)) return false;
    if (menu.submenu) menu.submenu.hovered = -1;
    const row = menu.hovered = widgetMenuRow(menu, x, y);
    if (row < 0 || row === menu.submenu?.row || isMovingTowardSubMenu(menu, x, y, previous)) {
        menu.pendingRow = undefined;
        return true;
    }
    if (menu.submenu && menu.pendingRow !== row) {
        menu.pendingRow = row;
        menu.openAt = now + (previous?.x === x && previous?.y === y
            ? SUBMENU_SWITCH_STATIONARY_MS : SUBMENU_SWITCH_MOVING_MS);
    }
    if (!menu.submenu || menu.openAt <= now) {
        menu.submenu = openSubMenu(canvas, menu, row, font);
        menu.pendingRow = undefined;
    }
    return true;
}

export function scrollWidgetMenu(menu, x, y, rotation) {
    const level = contains(menu.submenu, x, y) ? menu.submenu : menu;
    if (!contains(level, x, y) || !level.scrollMax) return false;
    level.scroll = Math.max(0, Math.min(level.scrollMax, level.scroll + rotation));
    level.hovered = widgetMenuRow(level, x, y);
    return true;
}

function drawMenuLevel(renderer, font, menu) {
    const {x, y, width, height} = menu;
    const rect = (dx, dy, w, h, color) => renderer.drawQuad(null, x + dx, y + dy, w, h, color, 1);
    const write = (text, row, color) => {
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
    write(menu.header, -1, 0x5d5447);
    const rows = menu.cancel ? [...menu.entries, {option: "Cancel", target: ""}] : menu.entries;
    for (let i = menu.scroll; i < rows.length && HEADER_HEIGHT + (i - menu.scroll + 1) * ROW_HEIGHT < height; i++) {
        write(entryText(rows[i], menu.target), i - menu.scroll,
            i === menu.hovered || i === menu.submenu?.row ? 0xffff00 : 0xffffff);
    }
}

export function drawWidgetMenu(renderer, textures, menu) {
    const font = textures.getFont(496);
    drawMenuLevel(renderer, font, menu);
    if (menu.submenu) drawMenuLevel(renderer, font, menu.submenu);
}
