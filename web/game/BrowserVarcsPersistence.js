// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
const STORAGE_VERSION = 1;

export function getBrowserVarcsStorageKey(game) {
    return `osrs.varcs.${game}.v${STORAGE_VERSION}`;
}

export function loadBrowserVarcs(key) {
    try {
        const state = JSON.parse(globalThis.localStorage.getItem(key));
        if (state?.version !== STORAGE_VERSION) return;
        return {
            ints: (Array.isArray(state.ints) ? state.ints : []).filter(pair =>
                Array.isArray(pair) && Number.isInteger(pair[0]) && Number.isInteger(pair[1])),
            strings: (Array.isArray(state.strings) ? state.strings : []).filter(pair =>
                Array.isArray(pair) && Number.isInteger(pair[0]) && typeof pair[1] === "string"),
        };
    } catch {}
}

export function saveBrowserVarcs(key, state) {
    try {
        globalThis.localStorage.setItem(key, JSON.stringify({version: STORAGE_VERSION, ...state}));
    } catch {}
}
