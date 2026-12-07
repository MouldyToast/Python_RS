const NO_VARBIT = 65535;
function firstMatch(conditional, vars) {
    if (!conditional || !vars) return undefined;
    for (const condition of conditional){
        const value = condition.varbitId !== NO_VARBIT ? vars.getVarbit(condition.varbitId) : vars.getVarp(condition.varpId);
        if (value >= condition.min && value <= condition.max) return condition.name;
    }
    return undefined;
}
export class EntityOps {
    conditional = new Map();
    subOps = new Map();
    get isEmpty() {
        return this.conditional.size === 0 && this.subOps.size === 0;
    }
    addConditionalOp(op, condition) {
        const list = this.conditional.get(op);
        if (list) list.push(condition);
        else this.conditional.set(op, [
            condition
        ]);
    }
    addSubOp(op, subOp, name) {
        this.subOp(op, subOp).name = name;
    }
    addConditionalSubOp(op, subOp, condition) {
        const entry = this.subOp(op, subOp);
        (entry.conditional ??= []).push(condition);
    }
    subOp(op, subOp) {
        let subs = this.subOps.get(op);
        if (!subs) this.subOps.set(op, subs = new Map());
        let entry = subs.get(subOp);
        if (!entry) subs.set(subOp, entry = {});
        return entry;
    }
    opName(op, baseName, vars) {
        if (baseName == null) return baseName;
        return firstMatch(this.conditional.get(op), vars) ?? baseName;
    }
    subOpNames(op, vars) {
        const subs = this.subOps.get(op);
        if (!subs) return [];
        const result = [];
        for (const subOp of [
            ...subs.keys()
        ].sort((a, b)=>a - b)){
            const entry = subs.get(subOp);
            const name = firstMatch(entry.conditional, vars) ?? entry.name;
            if (name) result.push({
                subOp,
                name
            });
        }
        return result;
    }
}
