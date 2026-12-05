// Python_RS transports the twelve composition slots as raw item ids in a CSV key.
export function withSeqHandItems(appearance, seq) {
    if (!seq || ((seq.leftHandItem ?? -1) < 0 && (seq.rightHandItem ?? -1) < 0)) return appearance;
    const equip = appearance === "default" ? Array(12).fill(-1) : appearance.split(",").map(Number);
    function replace(slot, heldItem) {
        if (heldItem !== undefined && heldItem >= 0) equip[slot] = heldItem >= 512 ? heldItem - 512 : -1;
    }
    replace(5, seq.leftHandItem);
    replace(3, seq.rightHandItem);
    return equip.some(id => id >= 0) ? equip.join(",") : "default";
}

export function withActionSeqHandItems(appearance, action) {
    // The controller exposes only the accepted action after its delay and before completion.
    return withSeqHandItems(appearance, action?.sequence);
}
