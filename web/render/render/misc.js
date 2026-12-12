import { isWebGL2Supported } from "../../common/utils/DeviceUtil.js";

export function isSupported() {
    return isWebGL2Supported;
}

export function resolveEffectiveLodThresholdTiles(host, renderDistance) {
    return Math.max(0, Math.min(renderDistance, host.osrsClient.lodDistance | 0));
}
