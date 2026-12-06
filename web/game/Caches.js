import { isIos, isSafari } from "../common/utils/DeviceUtil.js";

export function canUseSharedArrayBuffer() {
    if (isSafari || isIos) return false;
    return typeof SharedArrayBuffer !== "undefined" && globalThis.crossOriginIsolated === true;
}
