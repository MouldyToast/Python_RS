export function resetWorldMapDrag(state) {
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
