// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { isMobileMode } from "../../common/utils/DeviceUtil.js";

const DESKTOP_ROOT_INTERFACES = new Set([161, 164, 165, 548]);
export const MOBILE_ROOT_INTERFACE = 601;
export const CLIENT_TYPE_MOBILE = 7;
export const CLIENT_TYPE_ENHANCED = 10;

export function isMobileClient(rootInterface) {
    if (DESKTOP_ROOT_INTERFACES.has(rootInterface)) return false;
    return rootInterface === MOBILE_ROOT_INTERFACE || isMobileMode;
}

export function reportedClientType(rootInterface) {
    return isMobileClient(rootInterface) ? CLIENT_TYPE_MOBILE : CLIENT_TYPE_ENHANCED;
}
