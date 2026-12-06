export class LocType {
    constructor(id, fields) {
        this.id = id;
        this.sizeX = this.sizeY = 1;
        this.seqId = this.transformVarbit = this.transformVarp = -1;
        this.seqRandomStart = true;
        Object.assign(this, fields);
    }

    transform(vars, loader) {
        if (!this.transforms) return;
        let index = -1;
        if (this.transformVarbit !== -1) index = vars.varbits?.[this.transformVarbit] ?? 0;
        else if (this.transformVarp !== -1) index = vars.varps?.[this.transformVarp] ?? 0;
        const last = this.transforms.length - 1;
        const id = index >= 0 && index < last && this.transforms[index] !== -1
            ? this.transforms[index] : this.transforms[last];
        if (id !== -1) return loader.load(id);
    }
}
