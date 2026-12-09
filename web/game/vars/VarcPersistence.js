// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { getBrowserVarcsStorageKey, loadBrowserVarcs, saveBrowserVarcs } from "../BrowserVarcsPersistence.js";

export class VarcPersistence {
    constructor(getVarManager) {
        this.getVarManager = getVarManager;
        this.storageKey = getBrowserVarcsStorageKey("oldschool");
        this.unwrittenChanges = false;
        this.lastWriteTime = 0;
    }

    bindPageLifecycle() {
        if (this.pageLifecycleBound) return;
        this.pageLifecycleBound = true;
        globalThis.addEventListener?.("pagehide", () => this.writeVarcs());
        globalThis.addEventListener?.("beforeunload", () => this.writeVarcs());
    }

    restoreFromBrowser(manager = this.getVarManager()) {
        manager?.restorePersistentVarcs(loadBrowserVarcs(this.storageKey));
    }

    markVarcsChanged() {
        this.unwrittenChanges = true;
    }

    writeVarcs() {
        const manager = this.getVarManager();
        if (!this.unwrittenChanges || !manager) return;
        saveBrowserVarcs(this.storageKey, manager.snapshotPersistentVarcs());
        this.unwrittenChanges = false;
        this.lastWriteTime = Date.now();
    }

    tryWriteVarcs() {
        if (Date.now() - this.lastWriteTime >= 60000) this.writeVarcs();
    }
}
