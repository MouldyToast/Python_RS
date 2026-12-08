import { ProjectileManager } from "../render/projectiles/ProjectileManager.js";

export class ClientState {
    inInstance = false;
    instanceTemplateChunks = null;
    projectileManager = new ProjectileManager();
}
