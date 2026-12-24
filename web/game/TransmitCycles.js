// Adapted from TSPS game/TransmitCycles. See web/LICENSE-cache-model-reader.
// Each browser client owns its session's counters.
export function createTransmitCycles() {
    return {
        cycleCntr: 1, lastTransmitProcessCycle: -1,
        chatCycle: -1, miscCycle: -1, varCycle: -1, invCycle: -1, statCycle: -1,
        changedVarpCount: 0, changedVarps: new Int32Array(32),
        changedInvCount: 0, changedInvsBuffer: new Int32Array(32),
        changedStatCount: 0, changedStatsBuffer: new Int32Array(32),
        transmitDirty: false, widgetsLoadedDirty: false,
    };
}

function getEventCycle(cycles) {
    const current = cycles.cycleCntr;
    return cycles.lastTransmitProcessCycle === current ? current + 1 : current;
}

export function markChatTransmit(cycles) {
    cycles.chatCycle = getEventCycle(cycles);
    cycles.transmitDirty = true;
}

export function markMiscTransmit(cycles) {
    cycles.miscCycle = getEventCycle(cycles);
    cycles.transmitDirty = true;
}

export function markStatTransmit(cycles, id) {
    cycles.statCycle = getEventCycle(cycles);
    cycles.transmitDirty = true;
    cycles.changedStatsBuffer[cycles.changedStatCount++ & 31] = id;
}

export function markVarTransmit(cycles, id) {
    cycles.varCycle = getEventCycle(cycles);
    cycles.transmitDirty = true;
    cycles.changedVarps[cycles.changedVarpCount++ & 31] = id;
}

export function markInvTransmit(cycles, id) {
    cycles.invCycle = getEventCycle(cycles);
    cycles.transmitDirty = true;
    cycles.changedInvsBuffer[cycles.changedInvCount++ & 31] = id;
}

export function markWidgetsLoaded(cycles) {
    cycles.widgetsLoadedDirty = true;
}

export function isTransmitProcessingNeeded(cycles) {
    return cycles.transmitDirty || cycles.widgetsLoadedDirty;
}

export function resetTransmitDirtyFlags(cycles) {
    cycles.transmitDirty = cycles.widgetsLoadedDirty = false;
}
