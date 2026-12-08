// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class VarManager {
    constructor(varBitTypeLoader) {
        this.varBitTypeLoader = varBitTypeLoader;
        this.values = new Map();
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
    setVarcInt(id, value) { this.varcInts.set(id, value | 0); }
    getVarcString(id) { return this.varcStrings.get(id) ?? ""; }
    setVarcString(id, value) { this.varcStrings.set(id, value); }
}
