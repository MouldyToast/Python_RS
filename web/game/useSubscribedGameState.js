import { GameState } from "./login/GameState.js";

export function isSidebarVisible(gameState, hideUi) {
    return !hideUi && gameState >= GameState.LOGIN_SCREEN;
}
