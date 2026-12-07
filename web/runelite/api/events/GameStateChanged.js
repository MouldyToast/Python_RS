// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class GameStateChanged {
    gameState;
    constructor(gameState) {
        this.gameState = gameState;
    }
    getGameState() {
        return this.gameState;
    }
}
