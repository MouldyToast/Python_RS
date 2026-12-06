const doorNames = ["door", "gate", "trapdoor", "portcullis", "grill"];
const doorActions = new Set(["open", "close", "unlock", "lock"]);

export function isDoorLocType(locType) {
    if (locType.seqId !== -1) return false;
    const name = locType.name?.toLowerCase() ?? "";
    return doorNames.some(word => name.includes(word)) ||
        !!locType.actions?.some(action => action && doorActions.has(action.toLowerCase()));
}

export function isRoofLocModelType(modelType) {
    return modelType >= 12 && modelType <= 21;
}
