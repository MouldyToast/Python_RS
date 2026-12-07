import { GameState } from "./login/GameState.js";

export function useSubscribedGameState(stateMachine, onChange) {
    const update = () => onChange(stateMachine.getState());
    const unsubscribe = stateMachine.subscribe(update);
    update();
    return unsubscribe;
}

export function isSidebarVisible(gameState, hideUi) {
    return !hideUi && gameState >= GameState.LOGIN_SCREEN;
}

export function useSidebarVisible(stateMachine, onChange) {
    return useSubscribedGameState(stateMachine, state => onChange(isSidebarVisible(state, false)));
}
