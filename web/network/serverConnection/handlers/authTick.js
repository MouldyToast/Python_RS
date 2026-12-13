import {
    clearHintArrow, setHintArrowNpc, setHintArrowPlayer, setHintArrowTile, setHintArrowWorldEntity,
} from "../../../game/HintArrow.js";

export function handleHintArrow(client, payload) {
    switch (payload.arrowType) {
        case 1: setHintArrowNpc(payload.index); break;
        case 2: setHintArrowTile(payload.x, payload.y, payload.height, payload.position); break;
        case 3: setHintArrowPlayer(payload.index); break;
        case 4: setHintArrowWorldEntity(payload.index, payload.height); break;
        default: clearHintArrow();
    }
    client.onMinimapRender?.();
}
