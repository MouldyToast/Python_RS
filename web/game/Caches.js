import { isIos, isSafari } from "../common/utils/DeviceUtil.js";

export function canUseSharedArrayBuffer() {
    if (isSafari || isIos) return false;
    return typeof SharedArrayBuffer !== "undefined" && globalThis.crossOriginIsolated === true;
}

export async function loadClientManifest() {
    const response = await fetch("/scene/manifest.json?indices");
    if (!response.ok) throw new Error("Scene assets are unavailable.");
    const manifest = await response.json();
    if (manifest.schema !== 5 || manifest.revision !== 243 || manifest.cache !== 2796) {
        throw new Error("Scene assets must use revision 243, OpenRS2 cache 2796.");
    }
    return manifest;
}
