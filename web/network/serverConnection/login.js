import gameCache from "../../game-cache.json" with { type: "json" };
import { isMobileMode } from "../../common/utils/DeviceUtil.js";

export function sendLogout(socket) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "logout", payload: {}}));
}

export function sendLogin({ username, password }, { onMessage, onStatus, onClose, hasNpcArchive }) {
    const endpoint = new URL("/game", window.location.href);
    endpoint.protocol = endpoint.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(endpoint);
    let failure = "";

    socket.addEventListener("message", event => {
        if (socket.readyState !== WebSocket.OPEN) return;
        const message = JSON.parse(event.data);
        switch (message.type) {
            case "welcome":
                if (message.protocol !== 1 || message.revision !== gameCache.revision) {
                    failure = "This server uses a different browser protocol or game revision.";
                    socket.close();
                    return;
                }
                socket.send(JSON.stringify({ type: "login", username, password, hasNpcArchive, mobile: isMobileMode }));
                password = "";
                onStatus("Signing in…");
                break;
            case "login_error":
                failure = message.message;
                socket.close();
                break;
            default:
                onMessage(message);
        }
    });
    socket.addEventListener("error", () => {
        failure ||= "Could not connect to Python_RS.";
    });
    socket.addEventListener("close", () => {
        password = "";
        onClose(failure);
    });
    return socket;
}
