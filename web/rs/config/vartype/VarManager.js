// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class VarManager {
    constructor(varBitTypeLoader, varcIntTypeLoader) {
        this.varBitTypeLoader = varBitTypeLoader;
        this.varcIntTypeLoader = varcIntTypeLoader;
        this.values = new Map();
        this.varpLongs = new Map();
        this.varcInts = new Map();
        this.varcStrings = new Map();
    }

    static fromSceneryVars({varbits, varps}) {
        return {
            getVarbit: id => varbits?.[id] ?? 0,
            getVarp: id => varps?.[id] ?? 0,
        };
    }

    getVarp(id) {
        return this.values.get(id) ?? 0;
    }

    resetVarps() {
        this.values.clear();
        this.varpLongs.clear();
    }

    setVarpLong(id, value) {
        const old = this.varpLongs.get(id) ?? 0n;
        if (old === value) return false;
        this.varpLongs.set(id, value);
        this.onVarpChange?.(id, Number(BigInt.asIntN(32, old)), Number(BigInt.asIntN(32, value)));
        return true;
    }

    setVarp(id, value) {
        const old = this.getVarp(id);
        value |= 0;
        if (old === value) return false;
        this.values.set(id, value);
        this.onVarpChange?.(id, old, value);
        return true;
    }

    getVarbit(id) {
        const definition = this.varBitTypeLoader?.load(id);
        if (!definition) return 0;
        const {baseVar, startBit, endBit} = definition;
        const mask = (2 ** (endBit - startBit + 1) - 1) | 0;
        return (this.getVarp(baseVar) >> startBit) & mask;
    }

    setVarbit(id, value) {
        const definition = this.varBitTypeLoader?.load(id);
        if (!definition) return false;
        const {baseVar, startBit, endBit} = definition;
        const mask = (2 ** (endBit - startBit + 1) - 1) | 0;
        if (value < 0 || (mask !== -1 && value > mask)) value = 0;
        return this.setVarp(baseVar, (this.getVarp(baseVar) & ~(mask << startBit)) | (value << startBit));
    }

    getVarcInt(id) { return this.varcInts.get(id) ?? -1; }
    setVarcInt(id, value) {
        value |= 0;
        if (this.varcInts.get(id) === value) return;
        this.varcInts.set(id, value);
        this.onVarcChange?.(id);
    }
    getVarcString(id) { return this.varcStrings.get(id) ?? ""; }
    setVarcString(id, value) {
        if (this.varcStrings.get(id) === value) return;
        this.varcStrings.set(id, value);
        this.onVarcChange?.(id);
    }

    isPersistentVarc(id) {
        return this.varcIntTypeLoader?.load(id)?.persist === true;
    }

    restorePersistentVarcs(state) {
        for (const [id, value] of state?.ints ?? []) {
            if (this.isPersistentVarc(id)) this.varcInts.set(id, value);
        }
        for (const [id, value] of state?.strings ?? []) {
            if (this.isPersistentVarc(id)) this.varcStrings.set(id, value);
        }
    }

    snapshotPersistentVarcs() {
        return {
            ints: [...this.varcInts].filter(([id]) => this.isPersistentVarc(id)),
            strings: [...this.varcStrings].filter(([id]) => this.isPersistentVarc(id)),
        };
    }
}
