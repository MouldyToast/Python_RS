// Create the separate widget pass, as in TSPS.
import { GLRenderer } from "./renderer.js";
import { TextureCache } from "./texture-cache.js";
import { WidgetsOverlay } from "../../ui/devoverlay/WidgetsOverlay.js";
import { Model2DRenderer } from "../../ui/model/Model2DRenderer.js";
import { CacheIndex } from "../../rs/cache/CacheIndex.js";
import { IndexModelLoader } from "../../rs/model/ModelLoader.js";

export function createWidgetsOverlay(host, client, manifest) {
    const canvas = document.createElement("canvas");
    canvas.className = "widget-overlay";
    canvas.tabIndex = 0;
    canvas.hidden = true;
    canvas.setAttribute("aria-label", "Game interfaces");
    const renderer = new GLRenderer(canvas);
    const redraw = () => overlay.requestRender();
    const textures = new TextureCache(renderer, client.getSpriteCache(manifest), redraw);
    const modelLoader = new IndexModelLoader(new CacheIndex(7, manifest.indices[7]));
    const models = new Model2DRenderer(modelLoader, renderer, redraw);
    const overlay = new WidgetsOverlay(canvas, renderer, textures, models, client);
    host.append(canvas);
    new ResizeObserver(redraw).observe(canvas);
    return overlay;
}
