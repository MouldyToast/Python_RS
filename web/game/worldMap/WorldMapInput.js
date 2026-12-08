import { packWorldMapCoord } from "../../rs/map/WorldMapArea.js";

const CLICK_WINDOW_MS = 500;
const CLICK_SLOP = 5;

export function resolveWorldMapClickCoord(state, hit, mouseX, mouseY) {
    const {worldMapState} = state;
    const {widget, x, y, x0, y0, x1, y1} = hit;
    if (!worldMapState.isLoaded() || mouseX < x0 || mouseX >= x1 || mouseY < y0 || mouseY >= y1) return;
    const scale = worldMapState.getZoomScale();
    const displayX = Math.trunc((worldMapState.displayX | 0) + (mouseX - x - widget.width / 2) / scale);
    const displayY = Math.trunc((worldMapState.displayY | 0) - (mouseY - y - widget.height / 2) / scale);
    return worldMapState.currentArea?.coord(displayX, displayY);
}

export function finishWorldMapClick(state, hit, x, y, now, socket) {
    const previous = state.lastWorldMapClick;
    state.lastWorldMapClick = undefined;
    if (!hit || state.worldMapPressTime === undefined || now - state.worldMapPressTime > CLICK_WINDOW_MS ||
        Math.abs(x - state.worldMapDragStartMouseX) > CLICK_SLOP ||
        Math.abs(y - state.worldMapDragStartMouseY) > CLICK_SLOP) return;
    const coord = resolveWorldMapClickCoord(state, hit, x, y);
    if (!coord) return;
    if (!previous || previous.widget !== hit.widget || now - previous.time > CLICK_WINDOW_MS ||
        Math.abs(x - previous.x) > CLICK_SLOP || Math.abs(y - previous.y) > CLICK_SLOP) {
        state.lastWorldMapClick = {widget: hit.widget, time: now, x, y};
        return;
    }
    if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({type: "world_map_click", coordinate: packWorldMapCoord(coord)}));
    }
}

export function resetWorldMapDrag(state) {
    state.worldMapPressTime = undefined;
    state.worldMapDragStartMouseX = -1;
    state.worldMapDragStartMouseY = -1;
    state.worldMapDragStartDisplayX = 0;
    state.worldMapDragStartDisplayY = 0;
    state.worldMapDragPixelsPerTileX = 1;
    state.worldMapDragPixelsPerTileY = 1;
}

export function handleWorldMapDragInput(state, mouseX, mouseY, isNewClick, isHolding) {
    if (!isHolding) {
        resetWorldMapDrag(state);
        return;
    }
    if (isNewClick) {
        state.worldMapDragStartMouseX = mouseX | 0;
        state.worldMapDragStartMouseY = mouseY | 0;
        state.worldMapDragStartDisplayX = state.worldMapState.displayX | 0;
        state.worldMapDragStartDisplayY = state.worldMapState.displayY | 0;
        state.worldMapDragPixelsPerTileX = state.worldMapDragPixelsPerTileY = state.worldMapState.getTargetZoomScale();
        return;
    }
    const deltaX = (mouseX | 0) - state.worldMapDragStartMouseX;
    const deltaY = (mouseY | 0) - state.worldMapDragStartMouseY;
    if (Math.abs(deltaX) > CLICK_SLOP || Math.abs(deltaY) > CLICK_SLOP) {
        state.worldMapPressTime = state.lastWorldMapClick = undefined;
    }
    if (deltaX === 0 && deltaY === 0 && state.pendingWorldMapDragDisplayX === undefined &&
        state.worldMapState.displayX === state.worldMapDragStartDisplayX &&
        state.worldMapState.displayY === state.worldMapDragStartDisplayY) return;
    const x = state.worldMapDragStartDisplayX - Math.trunc(deltaX / state.worldMapDragPixelsPerTileX);
    const y = state.worldMapDragStartDisplayY + Math.trunc(deltaY / state.worldMapDragPixelsPerTileY);
    if (x === (state.pendingWorldMapDragDisplayX ?? state.worldMapState.displayX) &&
        y === (state.pendingWorldMapDragDisplayY ?? state.worldMapState.displayY)) return;
    state.pendingWorldMapDragDisplayX = x;
    state.pendingWorldMapDragDisplayY = y;
}

export function applyPendingWorldMapDrag(state, invalidateAllWidgets) {
    if (state.pendingWorldMapDragDisplayX === undefined) return false;
    const x = state.pendingWorldMapDragDisplayX;
    const y = state.pendingWorldMapDragDisplayY;
    state.pendingWorldMapDragDisplayX = state.pendingWorldMapDragDisplayY = undefined;
    if (x === state.worldMapState.displayX && y === state.worldMapState.displayY) return false;
    state.worldMapState.setDisplayPosition(x, y);
    invalidateAllWidgets();
    return true;
}
