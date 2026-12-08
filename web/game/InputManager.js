// World input comes from the scene canvas. The widget overlay owns pointer hits above it.
export class InputManager {
    constructor(canvas, client, getSocket, isWorldAvailable, closeMenu, requestFrame) {
        const capture = (event, picked) => {
            const socket = getSocket();
            if (!isWorldAvailable() || socket?.readyState !== WebSocket.OPEN) return;
            if (picked) event.preventDefault();
            this.clearInteraction();
            if (closeMenu() && !picked) return;
            const {clientX, clientY, ctrlKey} = event;
            this.interaction = {clientX, clientY, ctrlKey, client, socket, picked,
                selectedItem: client.clientState.selectedItem, selectedSpell: client.clientState.selectedSpell};
            requestFrame();
        };
        canvas.addEventListener("click", event => capture(event, false));
        canvas.addEventListener("contextmenu", event => capture(event, true));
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
