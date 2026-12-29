import { CameraPlugin } from "../../../game/plugins/camera/CameraPlugin.js";
import { GpuPlugin } from "../../../game/plugins/gpu/GpuPlugin.js";
import { GroundMarkerPlugin } from "../../../game/plugins/groundmarkers/GroundMarkerPlugin.js";
import { ImmersiveRoofsPlugin } from "../../../game/plugins/immersiveroofs/ImmersiveRoofsPlugin.js";
import { NotesPlugin } from "../../../game/plugins/notes/NotesPlugin.js";
import { PerformancePlugin } from "../../../game/performance/PerformancePlugin.js";
import { ConfigPlugin } from "./config/ConfigPlugin.js";

export const CORE_PLUGINS = [ConfigPlugin, CameraPlugin, GpuPlugin, GroundMarkerPlugin, NotesPlugin, ImmersiveRoofsPlugin, PerformancePlugin];
