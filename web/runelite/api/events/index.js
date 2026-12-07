import { ConfigChanged } from "./ConfigChanged.js";
import { GameStateChanged } from "./GameStateChanged.js";
import { GameTick } from "./GameTick.js";
import { PluginChanged } from "./PluginChanged.js";

export { ConfigChanged, GameStateChanged, GameTick, PluginChanged };
export const EVENT_CLASSES = { ConfigChanged, GameStateChanged, GameTick, PluginChanged };
