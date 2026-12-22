// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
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

export function createOpcodeHandlers() {
    const handlers = new Map();
    registerCoreOps(handlers);
    registerVarOps(handlers);
    registerMathOps(handlers);
    registerLongOps(handlers);
    registerStringOps(handlers);
    registerConfigOps(handlers);
    registerDbOps(handlers);
    registerClientOps(handlers);
    registerWorldMapOps(handlers);
    registerChatOps(handlers);
    registerClanOps(handlers);
    registerSocialOps(handlers);
    registerWidgetOps(handlers);
    registerWidgetEventOps(handlers);
    registerUnsupportedOps(handlers);
    return handlers;
}
