import { ImmersiveRoofsPlugin } from "../../../game/plugins/immersiveroofs/ImmersiveRoofsPlugin.js";
import { NotesPlugin } from "../../../game/plugins/notes/NotesPlugin.js";
import { PerformancePlugin } from "../../../game/performance/PerformancePlugin.js";
import { ConfigPlugin } from "./config/ConfigPlugin.js";

export const CORE_PLUGINS = [ConfigPlugin, NotesPlugin, ImmersiveRoofsPlugin, PerformancePlugin];
