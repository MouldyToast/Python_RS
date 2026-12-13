// Minimap hint state and blink cadence from TSPS game/HintArrow.ts.
export const hintArrow = {type: 0};

export function setHintArrowNpc(npcId) {
    Object.assign(hintArrow, {type: 1, npcId});
}

export function setHintArrowTile(x, y, height, position) {
    Object.assign(hintArrow, {type: 2, x, y, height, position});
}

export function hintArrowTileOffset(position) {
    switch (position) {
        case 3: return [0, 64];
        case 4: return [128, 64];
        case 5: return [64, 0];
        case 6: return [64, 128];
        default: return [64, 64];
    }
}

export function setHintArrowPlayer(playerId) {
    Object.assign(hintArrow, {type: 3, playerId});
}

export function setHintArrowWorldEntity(worldEntityIndex, height) {
    Object.assign(hintArrow, {type: 4, worldEntityIndex, height});
}

export function clearHintArrow() {
    hintArrow.type = 0;
}

export function isHintArrowBlinkOn(now = performance.now()) {
    return Math.floor(now / 20) % 20 < 10;
}
