import { WebGLOsrsRenderer } from "../render/WebGLOsrsRenderer.js";

export const WEBGL = "webgl";

export function createRenderer(type, osrsClient) {
    switch (type) {
        case WEBGL:
            return new WebGLOsrsRenderer(osrsClient);
        default:
            throw new Error(`Unknown renderer type: ${type}`);
    }
}

export async function pickRendererType() {
    if (WebGLOsrsRenderer.isSupported()) return WEBGL;
    return undefined;
}
