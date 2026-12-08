// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { registerChatOps } from "./ChatOps.js";
import { registerClientOps } from "./ClientOps.js";
import { registerConfigOps } from "./ConfigOps.js";
import { registerCoreOps } from "./CoreOps.js";
import { registerDbOps } from "./DbOps.js";
import { registerMathOps } from "./MathOps.js";
import { registerStringOps } from "./StringOps.js";
import { registerVarOps } from "./VarOps.js";
import { registerWidgetEventOps } from "./WidgetEventOps.js";
import { registerWidgetOps } from "./WidgetOps.js";

export function createOpcodeHandlers() {
    const handlers = new Map();
    registerCoreOps(handlers);
    registerVarOps(handlers);
    registerMathOps(handlers);
    registerStringOps(handlers);
    registerConfigOps(handlers);
    registerDbOps(handlers);
    registerClientOps(handlers);
    registerChatOps(handlers);
    registerWidgetOps(handlers);
    registerWidgetEventOps(handlers);
    return handlers;
}
