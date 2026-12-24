// Adapted from TSPS ab6c41827. See web/LICENSE-cache-model-reader.
// A quiet stop unwinds the whole script, including any INVOKE callers.
export class ScriptEndSignal extends Error {
    constructor() {
        super("script ended");
        this.name = "ScriptEndSignal";
    }
}

export function endScript() {
    throw new ScriptEndSignal();
}
