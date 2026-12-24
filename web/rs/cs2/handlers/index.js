// Adapted from TSPS 0f1cc4d6f. See web/LICENSE-cache-model-reader.
import { registerWorldMapOps } from "./WorldMapOps.js";
import { registerChatOps } from "./ChatOps.js";
import { registerClanOps } from "./ClanOps.js";
import { registerSocialOps } from "./SocialOps.js";
import { registerClientOps } from "./ClientOps.js";
import { registerConfigOps } from "./ConfigOps.js";
import { registerCoreOps } from "./CoreOps.js";
import { registerDbOps } from "./DbOps.js";
import { registerLongOps } from "./LongOps.js";
import { registerMathOps } from "./MathOps.js";
import { registerStringOps } from "./StringOps.js";
import { registerUnsupportedOps } from "./UnsupportedOps.js";
import { registerVarOps } from "./VarOps.js";
import { registerWidgetEventOps } from "./WidgetEventOps.js";
import { registerWidgetOps } from "./WidgetOps.js";

export { ExecutionState } from "./HandlerTypes.js";

export function createHandlerMap() {
    const handlers = new Map();
    registerCoreOps(handlers);
    registerMathOps(handlers);
    registerLongOps(handlers);
    registerStringOps(handlers);
    registerVarOps(handlers);
    registerWidgetOps(handlers);
    registerWidgetEventOps(handlers);
    registerClientOps(handlers);
    registerConfigOps(handlers);
    registerSocialOps(handlers);
    registerChatOps(handlers);
    registerClanOps(handlers);
    registerWorldMapOps(handlers);
    registerDbOps(handlers);
    registerUnsupportedOps(handlers);
    return handlers;
}
