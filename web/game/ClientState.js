import { ProjectileManager } from "../render/projectiles/ProjectileManager.js";
import { GfxManager } from "../render/gfx/GfxManager.js";

export class ClientState {
    baseX = -1;
    baseY = -1;
    inInstance = false;
    instanceTemplateChunks = null;
    projectileManager = new ProjectileManager();
    gfxManager = new GfxManager();
    shiftClickDrop = false;
    playerOptions = new Map();

    clearItemSelection() {
        this.selectedItem = undefined;
    }
}
